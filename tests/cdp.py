"""Minimal Chrome DevTools Protocol driver over --remote-debugging-pipe (stdlib only).

Used by the click-through tests: real mouse events (Input.dispatchMouseEvent), a real file input
(DOM.setFileInputFiles), a real drop (Input.dispatchDragEvent), screenshots, request interception.
Chrome is started by this module and stopped only by its own PID.
"""
import base64
import json
import os
import select
import shutil
import subprocess
import tempfile
import time

from harness import CHROME


class CDPError(RuntimeError):
    pass


class Browser:
    def __init__(self, width=1440, height=1000):
        self.profile = tempfile.mkdtemp(prefix="cw-cdp-")
        r_cmd, self._w = os.pipe()
        self._r, w_out = os.pipe()

        def child():
            os.dup2(r_cmd, 3)
            os.dup2(w_out, 4)
        self.proc = subprocess.Popen(
            [CHROME, "--headless", "--remote-debugging-pipe", "--no-first-run", "--no-default-browser-check",
             "--disable-extensions", "--disable-sync", "--disable-background-networking", "--mute-audio",
             "--autoplay-policy=no-user-gesture-required", f"--user-data-dir={self.profile}",
             f"--window-size={width},{height}", "about:blank"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            preexec_fn=child, close_fds=False)
        os.close(r_cmd)
        os.close(w_out)
        self._buf, self._id, self.events, self.session = b"", 0, [], None
        tid = self.send("Target.createTarget", {"url": "about:blank"}, top=True)["targetId"]
        self.session = self.send("Target.attachToTarget", {"targetId": tid, "flatten": True}, top=True)["sessionId"]
        for d in ("Page.enable", "Runtime.enable", "DOM.enable", "Network.enable"):
            self.send(d)
        self.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})

    # ---- transport ----
    def _read_msg(self, timeout):
        end = time.time() + timeout
        while b"\0" not in self._buf:
            left = end - time.time()
            if left <= 0:
                raise CDPError("timeout waiting for Chrome")
            r, _, _ = select.select([self._r], [], [], left)
            if r:
                chunk = os.read(self._r, 1 << 16)
                if not chunk:
                    raise CDPError("Chrome closed the pipe")
                self._buf += chunk
        raw, self._buf = self._buf.split(b"\0", 1)
        return json.loads(raw)

    def send(self, method, params=None, top=False, timeout=30):
        self._id += 1
        msg = {"id": self._id, "method": method, "params": params or {}}
        if self.session and not top:
            msg["sessionId"] = self.session
        os.write(self._w, json.dumps(msg).encode() + b"\0")
        while True:
            m = self._read_msg(timeout)
            if m.get("id") == self._id:
                if "error" in m:
                    raise CDPError(f"{method}: {m['error']}")
                return m.get("result", {})
            self.events.append(m)

    def pump(self, seconds):
        end = time.time() + seconds
        while time.time() < end:
            try:
                self.events.append(self._read_msg(max(0.01, end - time.time())))
            except CDPError as e:
                if "timeout" not in str(e):
                    raise

    # ---- page helpers ----
    def eval(self, expr, timeout=30):
        r = self.send("Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, timeout=timeout)
        if "exceptionDetails" in r:
            raise CDPError(f"JS error: {r['exceptionDetails'].get('exception', {}).get('description') or r['exceptionDetails']}")
        return r["result"].get("value")

    def navigate(self, url):
        self.send("Page.navigate", {"url": url})

    def wait(self, expr, timeout=30, interval=0.1):
        end = time.time() + timeout
        last = None
        while time.time() < end:
            try:
                last = self.eval(expr)
                if last not in (None, False, 0, ""):  # a DOM element serialises as {}
                    return last
            except CDPError:
                pass
            self.pump(interval)
        try:
            where = self.eval("location.hash + ' | ' + (document.querySelector('main') || document.body).innerText.slice(0, 300)")
        except CDPError:
            where = "?"
        raise CDPError(f"condition not met within {timeout}s: {expr} (last {last!r}); page: {where}")

    def wait_route(self, hash_, timeout=30):
        """Wait until the app's route for `hash_` has drawn the page. Waiting for an element alone can match the PREVIOUS
        route's page (same page type, e.g. partner -> partner): a click then lands just before the new route re-renders and
        scrolls to the top (root cause of the W1b/W1d/W1e/W1f-D flakes, docs/W3B_ACCEPTANCE.md closeout)."""
        h = json.dumps(hash_)
        self.wait(f"location.hash === {h} && state.shownHash === {h} && document.querySelector('main').dataset.nav === String(state.nav)",
                  timeout)

    def box(self, selector):
        b = self.eval(f"""(() => {{ const el = document.querySelector({json.dumps(selector)});
            if (!el) return null; el.scrollIntoView({{block: 'center', inline: 'center'}});
            const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.height]; }})()""")
        if not b:
            raise CDPError(f"no element {selector}")
        return b

    def click(self, selector, attempts=20):
        """A real mouse click at the element's centre, sent only once hit-testing confirms the
        element (or a descendant) is what lies under that point."""
        sel = json.dumps(selector)
        for _ in range(attempts):
            x, y, _, _ = self.box(selector)
            self.pump(0.05)
            if self.eval(f"(() => {{ const el = document.querySelector({sel}); const r = el && el.getBoundingClientRect();"
                         f" if (!el) return false; const hit = document.elementFromPoint({x}, {y});"
                         f" return Math.abs(r.left + r.width / 2 - {x}) < 1 && Math.abs(r.top + r.height / 2 - {y}) < 1 && !!hit && (hit === el || el.contains(hit)); }})()"):
                break
        else:
            raise CDPError(f"{selector} is not clickable (covered or moving)")
        for t in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.send("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1})

    def set_files(self, selector, paths):
        root = self.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
        node = self.send("DOM.querySelector", {"nodeId": root, "selector": selector})["nodeId"]
        if not node:
            raise CDPError(f"no element {selector}")
        self.send("DOM.setFileInputFiles", {"nodeId": node, "files": [str(p) for p in paths]})

    def drop_file(self, selector, path):
        x, y, _, _ = self.box(selector)
        data = {"items": [], "files": [str(path)], "dragOperationsMask": 1}
        for t in ("dragEnter", "dragOver", "drop"):
            self.send("Input.dispatchDragEvent", {"type": t, "x": x, "y": y, "data": data})

    def screenshot(self, path, full=False):
        params = {"format": "png"}
        if full:
            m = self.send("Page.getLayoutMetrics")
            w, h = m["cssContentSize"]["width"], m["cssContentSize"]["height"]
            params.update({"captureBeyondViewport": True, "clip": {"x": 0, "y": 0, "width": w, "height": min(h, 6000), "scale": 1}})
        data = base64.b64decode(self.send("Page.captureScreenshot", params, timeout=60)["data"])
        with open(path, "wb") as f:
            f.write(data)
        return path

    def shot(self, selector):
        """PNG bytes of the element's on-screen box (W1c: before/after comparisons)."""
        x, y, w, h = self.box(selector)
        self.pump(0.15)
        x, y, w, h = self.box(selector)
        sx, sy = self.eval("[window.scrollX, window.scrollY]")  # CDP clips are in page, not viewport, coordinates
        clip = {"x": x - w / 2 + sx, "y": y - h / 2 + sy, "width": w, "height": h, "scale": 1}
        return base64.b64decode(self.send("Page.captureScreenshot", {"format": "png", "clip": clip}, timeout=60)["data"])

    def type_into(self, selector, text, replace=True):
        """Focus by a real click, select existing text, then insert text as keyboard input."""
        self.click(selector)
        if replace:
            self.eval(f"document.querySelector({json.dumps(selector)}).select()")
        self.send("Input.insertText", {"text": text})

    def close(self):
        try:
            self.send("Browser.close", top=True, timeout=5)
        except Exception:
            pass
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()  # our own child, by its Popen handle (exact PID)
            self.proc.wait()
        for fd in (self._r, self._w):
            try:
                os.close(fd)
            except OSError:
                pass
        shutil.rmtree(self.profile, ignore_errors=True)

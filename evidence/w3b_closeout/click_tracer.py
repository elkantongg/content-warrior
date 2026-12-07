"""Generic click tracer: for every cdp click, record route nav, the element actually hit, and renders after the click."""
import sys, unittest, json, importlib
sys.path.insert(0, "tests")
import cdp
LOG = []
orig = cdp.Browser.click
INSTALL = """(() => { if (!window.__tr) { window.__tr = 1; const r = window.render; window.render = function(...a){ (window.__rl = window.__rl || []).push([performance.now()|0, state.nav]); return r.apply(this, a); };
  document.addEventListener('mousedown', e => { window.__hit = [performance.now()|0, e.target.id || (e.target.dataset && e.target.dataset.testid) || e.target.tagName]; }, true); }
  window.__rl = []; window.__hit = null; return [state.nav, (state.shownHash||'').slice(0,30), performance.now()|0]; })()"""
def click(self, selector, attempts=20):
    if os.environ.get("RACE") and "link-toggle" in selector:
        x, y, _, _ = self.box(selector)
        before = self.eval("document.querySelector(" + json.dumps(selector) + ").getBoundingClientRect().top")
        for t0, r in list(PAUSED):
            PAUSED.remove((t0, r)); _send(self, "Fetch.continueRequest", {"requestId": r})
        self.wait("[...document.querySelectorAll('.pl-frame img')].every(i => i.complete)")
        after = self.eval("document.querySelector(" + json.dumps(selector) + ").getBoundingClientRect().top")
        self.eval("window.__hit=null; document.addEventListener('mousedown', e => { window.__hit = e.target.id || e.target.tagName; }, {capture: true, once: true}); 1")
        for t in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.send("Input.dispatchMouseEvent", {"type": t, "x": x, "y": y, "button": "left", "clickCount": 1})
        print("IMGATTR", self.eval("JSON.stringify([...document.querySelectorAll('.pl-frame img')].slice(0,2).map(i=>[i.getAttribute('width'), i.getAttribute('height'), i.getBoundingClientRect().height]))"))
        print("RACE toggle top before/after images", before, after, "hit", self.eval("window.__hit"), "checked", self.eval("document.querySelector(" + json.dumps(selector) + ").checked"))
        return
    try:
        pre = self.eval(INSTALL)
    except Exception:
        pre = None
    orig(self, selector, attempts)
    try:
        self.pump(0.4)
        post = self.eval("JSON.stringify([window.__hit, window.__rl, state.nav, scrollY])")
    except Exception as e:
        post = str(e)
    if "link-toggle" in selector:
        try:
            post += " | checked=" + json.dumps(self.eval("document.querySelector(" + json.dumps(selector) + ").checked")) + " imgs_incomplete=" + json.dumps(self.eval("[...document.images].filter(i=>!i.complete).length"))
        except Exception as e:
            post += str(e)
        print("LINKCLICK", pre, post)
        print("IMGS", self.eval("JSON.stringify([...document.querySelectorAll('.pl-frame img')].map(i=>[i.complete, i.naturalHeight]))"))
    LOG.append((selector, pre, post))
cdp.Browser.click = click
import os
_nav = cdp.Browser.navigate
def navigate(self, url):
    _nav(self, url)
    if os.environ.get("NETLAT") and not getattr(self, "_lat", False):
        self._lat = True
        self.send("Network.enable", {})
        self.send("Network.setCacheDisabled", {"cacheDisabled": True})
        self.send("Network.emulateNetworkConditions", {"offline": False, "latency": float(os.environ["NETLAT"]), "downloadThroughput": -1, "uploadThroughput": -1})
    if os.environ.get("DELAYIMG") and not getattr(self, "_fetch", False):
        self._fetch = True
        self.send("Network.enable", {}); self.send("Network.setCacheDisabled", {"cacheDisabled": True})
        self.send("Fetch.enable", {"patterns": [{"urlPattern": os.environ.get("DELAYPAT", "*/frames/*")}]})
    if os.environ.get("THROTTLE"):
        self.send("Emulation.setCPUThrottlingRate", {"rate": float(os.environ["THROTTLE"])})
cdp.Browser.navigate = navigate
import time as _t
PAUSED = []
_send = cdp.Browser.send
def send(self, method, params=None, top=False, timeout=30):
    r = _send(self, method, params, top, timeout)
    if os.environ.get("DELAYIMG") and not method.startswith("Fetch."):
        for m in list(self.events):
            if m.get("method") == "Fetch.requestPaused":
                self.events.remove(m)
                PAUSED.append((_t.time(), m["params"]["requestId"]))
        due = [x for x in PAUSED if _t.time() - x[0] > float(os.environ["DELAYIMG"])]
        for x in due:
            PAUSED.remove(x)
            _send(self, "Fetch.continueRequest", {"requestId": x[1]})
    return r
cdp.Browser.send = send
_eval = cdp.Browser.eval
def eval_(self, expr, timeout=30):
    if os.environ.get("HOLDAFTERGO") and expr.startswith("location.hash =") and not getattr(self, "_held", False):
        self._held = True
        os.environ["DELAYIMG"] = os.environ["HOLDAFTERGO"]
        _send(self, "Fetch.enable", {"patterns": [{"urlPattern": "*/api/*"}]})
    return _eval(self, expr, timeout)
cdp.Browser.eval = eval_
_tab = None
mod, cls, test = sys.argv[1:4]
M = importlib.import_module(mod)
r = unittest.TextTestRunner(verbosity=0).run(unittest.TestSuite([getattr(M, cls)(test)]))
if not r.wasSuccessful() or os.environ.get("SHOWCLICKS"):
    for x in (LOG[:4] if r.wasSuccessful() else LOG[-3:]):
        print("CLICK", x)
    for f in (r.errors + r.failures):
        print("ERR", [l for l in f[1].splitlines() if "line" in l and mod in l][-1:], f[1].splitlines()[-1][:250])
print("RESULT", "OK" if r.wasSuccessful() else "FAIL")

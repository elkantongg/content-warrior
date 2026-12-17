"""F4-C.2 in a real headless Chrome (docs/F4C2_ACCEPTANCE.md M12-M18, U1-U11, U14). Real mouse, real drags, real key events, a real file input and a
real file drop. Values of lists (select) are set by script with a change event. Pictures are synthetic, workspaces fictional.
With CW_CAPTURE=1 screenshots are written to evidence/f4c2/screenshots/."""
import json
import os
import re
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from cw import moodboards  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests.harness import CHROME, REPO, Client, Server  # noqa: E402
from test_w1b_browser import new_link  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser, CDPError  # noqa: E402

OUT = REPO / "evidence/f4c2"
KEYS = {"ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40, "Enter": 13, "Escape": 27, "Tab": 9}
XSS = "<img src=x onerror=window.__pwned=1><b>bold</b>"


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


def noisy(w, h, seed):
    """A picture that does not compress to nothing."""
    import random
    r = random.Random(seed)
    base = [r.randrange(40, 215) for _ in range(3)]
    return T.png(w, h, lambda x, y: tuple(max(0, min(255, c + r.randrange(-30, 30))) for c in base))


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not Path(CHROME).exists():
            raise unittest.SkipTest("Google Chrome not installed")
        cls.a = a = T.App().seed()
        cls.link = a.reference(a.A, a.pA, summary={"duration_s": 2, "frame_count": 60, "warnings": [], "extracted": {"0": {"jpg": "f000001.jpg"}}})
        cls.dir = Path(tempfile.mkdtemp(prefix="cw-f4c2-"))
        cls.server = Server(a.root)
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()
        cls.br = Browser()
        cls.br.navigate(new_link(a.root))
        cls.br.wait("document.querySelector('#nav a') && document.body.dataset.workspace")

    @classmethod
    def tearDownClass(cls):
        hosts = {re.sub(r"^(\w+://[^/]*).*", r"\1", e["params"]["request"]["url"]) for e in cls.br.events if e.get("method") == "Network.requestWillBeSent"}
        cls.br.close()
        cls.server.stop()
        cls.a.close()
        shutil.rmtree(cls.dir, ignore_errors=True)
        if {x for x in hosts if not x.startswith(("http://127.0.0.1:", "data:"))}:
            raise AssertionError(f"U15: requests to other places: {hosts}")

    def tearDown(self):
        """A failed test must not fail the next one through its unsaved page."""
        self.js("(() => { state.leave = null; document.querySelectorAll('.cw-dialog').forEach(d => d.closest('dialog') ? d.closest('dialog').close() : 0); location.hash = '#/projects'; })()")
        self.br.wait_route("#/projects")

    # ---- helpers
    def base(self, p="pA", b=None):
        return f"/api/brands/{b or self.a.A}" + (f"/projects/{getattr(self.a, p)}" if p else "")

    def js(self, x):
        return self.br.eval(x)

    def go(self, extra="", p="pA", b=None):
        h = f"#/moodboards?brand={b or self.a.A}" + (f"&project={getattr(self.a, p)}" if p else "&scope=workspace") + extra
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)

    def open(self, mid, extra="", p="pA"):
        self.go(f"&board={mid}{extra}", p)
        self.br.wait("document.querySelector('[data-testid=mb-root]')")

    def upload(self, data, name="x.png", p="pA", b=None):
        st, _, out = self.c.raw("POST", self.base(p, b) + "/board-images", data, {"Origin": self.server.origin, "X-CW-CSRF": self.c.csrf, "Content-Type": "application/octet-stream", "X-CW-Filename": name, "X-CW-Authorisation": "confirmed"})
        self.assertIn(st, (200, 201), out)
        return json.loads(out)

    def make(self, *items, p="pA", **k):
        st, m = self.c.call("POST", self.base(p) + "/moodboards", T.board(*items, **k))
        self.assertEqual(st, 201, m)
        return m

    def stored(self, mid, p="pA", rev=""):
        return self.c.call("GET", f"{self.base(p)}/moodboards/{mid}{rev}")[1]

    def save(self, mid, p="pA", **k):
        m = self.stored(mid, p)
        st, out = self.c.call("PUT", f"{self.base(p)}/moodboards/{mid}", {"revision": m["current_revision"], "content": {**m["content"], **k}})
        self.assertEqual(st, 200, out)
        return out

    def click(self, sel):
        self.br.click(sel)

    def text(self, sel="#main"):
        return self.js(f"(document.querySelector({json.dumps(sel)}) || {{innerText: ''}}).innerText")

    def choose(self, sel, val):
        self.js(f"(() => {{ const e = document.querySelector({json.dumps(sel)}); e.value = {json.dumps(val)}; e.dispatchEvent(new Event('change', {{bubbles: true}})); }})()")

    def key(self, name, shift=False):
        p = {"key": name, "code": name, "windowsVirtualKeyCode": KEYS[name], "modifiers": 8 if shift else 0}
        self.br.send("Input.dispatchKeyEvent", {"type": "keyDown", **p, **({"text": "\r"} if name == "Enter" else {})})
        self.br.send("Input.dispatchKeyEvent", {"type": "keyUp", **p})

    def mouse(self, kind, x, y, down=True):
        self.br.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1 if down else 0, "clickCount": 1})

    def drag(self, start, end, cancel=False, hold=False):
        """start, end = (selector, fx, fy): a point inside an element, as parts of its size."""
        q = lambda p: self.js(f"(() => {{ const r = document.querySelector({json.dumps(p[0])}).getBoundingClientRect(); return [r.left + r.width * {p[1]}, r.top + r.height * {p[2]}]; }})()")  # noqa: E731
        self.js("window.scrollTo(0, 0)")
        mid = (q(start)[1] + q(end)[1]) / 2
        self.js(f"window.scrollTo(0, Math.max(0, {mid} - innerHeight / 2))")  # both ends in view, away from the edges that scroll the page during a drag
        self.br.pump(0.05)
        (x0, y0), (x1, y1) = q(start), q(end)
        hit = self.js(f"(() => {{ const e = document.elementFromPoint({x0}, {y0}), t = document.querySelector({json.dumps(start[0])}); return !!e && (t.contains(e) || e.contains(t)); }})()")
        self.assertTrue(hit and 70 <= y1 <= self.js('innerHeight') - 70, f"the drag would not start or end where it says: {(x0, y0, x1, y1, hit)}")
        self.br.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x0, "y": y0})
        self.mouse("mousePressed", x0, y0)
        for i in range(1, 9):
            self.mouse("mouseMoved", x0 + (x1 - x0) * i / 8, y0 + (y1 - y0) * i / 8)
        self.br.pump(0.05)
        if cancel:
            self.key("Escape")
        self.mouse("mouseReleased", x1, y1, False)
        self.br.pump(0.1)

    def order(self):
        return self.js("[...document.querySelectorAll('[data-group]')].map(g => [g.dataset.group, [...g.querySelectorAll('.mb-tile')].map(t => t.dataset.item)])")

    def saved(self, rev):
        self.click("#mb-save")
        self.br.wait(f"(document.querySelector('[data-testid=mb-saved]') || {{}}).textContent === 'Saved as revision {rev}.'")

    def requests(self, since=0):
        return [e["params"]["request"]["url"] for e in self.br.events[since:] if e.get("method") == "Network.requestWillBeSent"]

    def shot(self, name):
        if os.environ.get("CW_CAPTURE") == "1":
            (OUT / "screenshots").mkdir(parents=True, exist_ok=True)
            self.br.pump(0.4)
            self.br.screenshot(OUT / "screenshots" / f"{name}.png")

    def reload(self):
        self.js("window.__old = true; location.reload()")
        self.br.wait("!window.__old && document.querySelector('[data-testid=mb-root], [data-testid=mb-index]')")


class Build(Base):
    def test_m12_every_kind(self):
        br, a = self.br, self.a
        br.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1700, "deviceScaleFactor": 1, "mobile": False})  # the whole board in view
        self.addCleanup(br.send, "Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
        good, good2, bad = (self.dir / n for n in ("clay.png", "light.png", "notes.png"))
        good.write_bytes(noisy(320, 200, 1))
        good2.write_bytes(noisy(200, 300, 2))
        bad.write_bytes(b"this is not a picture")
        self.go()
        self.assertIn("No boards here yet", self.text())
        self.click("#mb-create")
        self.assertIn("title", self.text("[data-testid=mb-index]"))
        br.type_into("#mb-new-title", "Warm and slow")
        self.click("#mb-create")
        br.wait("document.querySelector('[data-testid=mb-root]')")
        mid = re.search(r"mb_[0-9a-f]{16}", self.js("location.hash")).group(0)
        br.type_into("#mb-intent", "Quiet, low light, hands at work")
        self.click("[data-add-language=lighting]")
        br.type_into("#mb-lang-lighting", "One window, from the left")
        for n, name in ((1, "Opening"), (2, "Product")):
            self.click("#mb-add-section")
            br.send("Input.insertText", {"text": name})
        # U2: one refused file between two good ones
        self.click("#mb-add-upload")
        br.set_files("#mb-files", [good, bad, good2])
        self.click("#mb-upload")
        self.assertIn("authorised", self.text("[data-testid=mb-upload-results]"))
        self.click("#mb-auth")
        self.click("#mb-upload")
        br.wait("document.querySelectorAll('[data-testid=mb-upload-results] li[data-result]').length === 3")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=mb-upload-results] li')].map(x => [x.dataset.file, x.dataset.result])"), [["clay.png", "ok"], ["notes.png", "refused"], ["light.png", "ok"]])
        self.assertIn("only PNG and JPEG", self.text("[data-file='notes.png']"))
        self.click("#mb-panel-close")
        # a reference frame
        self.click("#mb-add-frame")
        br.wait("document.querySelector('[data-frame=fr_1]')")
        self.click("[data-frame=fr_1]")
        self.click("#mb-panel-close")
        # words
        self.click("#mb-add-text")
        br.send("Input.insertText", {"text": "Slow is a decision"})
        # colours: own, brand, measured
        self.click("#mb-add-palette")
        br.type_into("#mb-hex", "#0a7b3c")
        self.click("#mb-add-colour")
        self.click("[data-brand-colour='#B5533C']")
        self.click("#mb-measured")
        br.wait("document.querySelector('[data-shot=sh_1]')")
        self.click("[data-shot=sh_1]")
        ids = self.js("[...document.querySelectorAll('.mb-tile')].map(t => [t.dataset.kind, t.dataset.item])")
        self.assertEqual([k for k, _ in ids], ["image", "image", "frame", "text", "palette"])
        pic, pic2, fr, txt, pal = (i for _, i in ids)
        # picked from the picture with the pointer, put on the open palette
        self.click(f"[data-item={pic}] .mb-open")
        br.wait("(() => { const i = document.querySelector('.mb-stage img'); return i && i.complete && i.naturalWidth; })()")
        self.click("#mb-pick")
        self.click(".mb-pen")
        br.wait("document.querySelector('[data-testid=mb-picked]')")
        # an area with the pointer, a point with the keyboard
        if self.js("!!document.querySelector('.mb-pen')"):
            self.key("Escape")
        self.click("#mb-annotate")
        self.drag((".mb-pen", 0.2, 0.25), (".mb-pen", 0.6, 0.75))
        br.wait("document.querySelector('#mb-note-text')")
        br.send("Input.insertText", {"text": "This soft edge"})
        self.click("#mb-note-add")
        self.click("#mb-annotate")
        for k in ("ArrowRight", "ArrowRight", "ArrowUp"):
            self.key(k)
        self.key("Enter")
        br.send("Input.insertText", {"text": "Not this shadow"})
        self.click("#mb-note-add")
        br.type_into("#mb-reason", "The side light, not the styling")
        self.click("[data-stance=take]")
        self.click("#mb-arrange")
        self.click("[data-aspect=lighting]")
        # regroup: pointer into a section and into an empty one, then order by keyboard
        secs = [g for g, _ in self.order() if g]
        self.drag((f"[data-item={pic}] .mb-open", 0.5, 0.5), (f"[data-group={secs[0]}]", 0.5, 0.8))
        self.drag((f"[data-item={fr}] .mb-handle", 0.5, 0.5), (f"[data-group={secs[1]}]", 0.5, 0.8))
        self.drag((f"[data-item={pic2}] .mb-open", 0.5, 0.5), (f"[data-item={pic}]", 0.1, 0.5))
        self.assertEqual(self.order(), [["", [txt, pal]], [secs[0], [pic2, pic]], [secs[1], [fr]]])
        self.js(f"document.querySelector('[data-item={pal}] .mb-handle').focus()")
        self.key("ArrowLeft")
        self.assertEqual(self.order()[0][1], [pal, txt])
        self.assertEqual(self.js("document.activeElement.dataset.k"), f"move-{pal}")
        self.assertIn("position 1 of 2", self.text("[data-testid=mb-live]"))
        self.drag((f"[data-item={pic2}] .mb-grip", 0.5, 0.5), (f"[data-item={pic2}] .mb-grip", 20, 0.5))
        self.shot("01_board_being_built")
        screen = self.order()
        self.saved(2)
        one = self.stored(mid)["content"]
        I = {i["id"]: i for i in one["items"]}
        self.assertEqual((one["title"], one["intent"], one["language"], [s["name"] for s in one["sections"]]), ("Warm and slow", "Quiet, low light, hands at work", {"lighting": {"text": "One window, from the left"}}, ["Opening", "Product"]))
        self.assertEqual((I[pic]["reason"], I[pic]["stance"], I[pic]["aspects"], I[pic2]["size"]), ("The side light, not the styling", "take", ["lighting"], "L"))
        self.assertEqual([c["source"]["kind"] for c in I[pal]["colours"]], ["founder", "brand", "measured", "picked"])
        n1, n2 = I[pic]["annotations"]
        for k, want in (("x", 0.2), ("y", 0.25), ("w", 0.4), ("h", 0.5)):
            self.assertAlmostEqual(n1["area"][k], want, delta=0.02)
        self.assertEqual((n1["text"], n2["area"], n2["text"]), ("This soft edge", {"x": 0.54, "y": 0.48}, "Not this shadow"))
        # the picked colour is the one of the preview at that place
        src = I[pal]["colours"][3]["source"]
        prev = T.pixels(self.c.raw("GET", f"{self.base()}/board-images/{src['image_id']}?copy=preview")[2])
        near = T.at(prev, src["x"], src["y"])
        got = tuple(int(I[pal]["colours"][3]["hex"][i:i + 2], 16) for i in (1, 3, 5))
        self.assertLessEqual(max(abs(x - y) for x, y in zip(near, got)), 12, (near, got))
        self.reload()
        self.assertEqual(self.order(), screen)
        self.assertEqual(self.js("document.querySelector('[data-testid=mb-unsaved]').textContent"), "")
        self.assertEqual(self.js(f"document.querySelectorAll('[data-item={pic}] .mb-mark').length"), 2)
        self.assertEqual(self.stored(mid)["content"], one)
        # M13: every picture has its label; the four colour sources are told apart
        self.assertEqual(self.js("[...document.querySelectorAll('.mb-tile[data-kind=image], .mb-tile[data-kind=frame]')].filter(t => !t.querySelector('[data-source-label]').textContent).length"), 0)
        self.click(f"[data-item={pal}] .mb-open")
        self.assertEqual(self.js("[...document.querySelectorAll('.mb-colours li')].map(x => x.querySelector('.muted').textContent)"),
                         ["Chosen by you", "Brand record, version 1", "Measured: mean colour of a reference shot", "Picked by you from a picture, not measured"])
        # U3: a cancelled drag changes nothing
        self.drag((f"[data-item={pic}] .mb-open", 0.5, 0.5), (f"[data-group={secs[1]}]", 0.5, 0.9), cancel=True)
        self.assertEqual((self.order(), self.js("document.querySelector('[data-testid=mb-unsaved]').textContent")), (screen, ""))
        # U2: a dropped file lands in the section it is dropped on (the tick from before is not asked twice on one page)
        dropped = self.dir / "dropped.png"
        dropped.write_bytes(noisy(120, 90, 3))
        br.drop_file(f"[data-group={secs[1]}]", dropped)
        br.wait("document.querySelector('#mb-upload')")
        self.assertIn("dropped.png", self.text("[data-testid=mb-chosen]"))
        self.click("#mb-auth")
        self.choose("#mb-origin", "third_party")
        self.click("#mb-upload")
        br.wait("document.querySelector('[data-file=\"dropped.png\"][data-result=ok]')")
        self.assertEqual(len(self.order()[2][1]), 2)
        self.assertIn("Third-party reference", self.text(f"[data-group={secs[1]}]"))
        self.saved(3)
        # U7: the old revision is read only and equals what was stored
        self.open(mid, "&revision=2")
        self.assertIn("Read only", self.text("[data-testid=mb-readonly]"))
        self.assertEqual(self.order(), screen)
        self.assertEqual(self.js("document.querySelectorAll('.mb-handle, #mb-save, .mb-group input').length"), 0)
        self.shot("02_earlier_revision")

    def test_u4_keyboard_only(self):
        """Every step by key events on focused controls; no pointer."""
        br = self.br
        i = self.upload(T.flat(160, 90, (9, 90, 160)), "kb.png")["id"]
        m = self.make(T.item(1, image_id=i), T.item(2, "text", text="two"), T.item(3, "text", text="three"), sections=[{"id": "ms_aaaaaa", "name": "Opening"}])
        self.open(m["id"])
        focus = lambda s: self.js(f"document.querySelector({json.dumps(s)}).focus()")  # noqa: E731
        focus("[data-item=mi_000001] .mb-handle")
        self.key("ArrowRight")
        self.key("ArrowRight")
        self.assertEqual(self.order()[0][1], ["mi_000002", "mi_000003", "mi_000001"])
        self.key("ArrowRight")  # already last
        self.assertIn("already last", self.text("[data-testid=mb-live]"))
        focus("[data-item=mi_000001] .mb-grip")
        self.key("ArrowRight")
        self.assertTrue(self.js("document.querySelector('[data-item=mi_000001]').classList.contains('size-L') && document.activeElement.dataset.k === 'size-mi_000001'"))
        focus("[data-item=mi_000001] .mb-open")
        self.key("Enter")
        br.wait("document.querySelector('#mb-annotate')")
        focus("#mb-annotate")
        self.key("Enter")
        self.assertTrue(self.js("document.activeElement.classList.contains('mb-pen')"))
        self.key("ArrowLeft")
        for k in ("ArrowRight", "ArrowRight", "ArrowDown"):
            self.key(k, shift=True)
        self.assertIn("by", self.text("[data-testid=mb-live]"))
        self.key("Enter")
        br.send("Input.insertText", {"text": "area by keyboard"})
        focus("#mb-note-add")
        self.key("Enter")
        focus("#mb-arrange")
        self.key("Enter")
        br.wait("document.querySelector('.mb-arrange').open")
        focus("#mb-section")
        self.choose("#mb-section", "ms_aaaaaa")
        self.assertEqual(self.order()[1][1], ["mi_000001"])
        self.assertEqual(self.js("document.activeElement.id"), "mb-section")
        focus("[data-item=mi_000002] .mb-open")
        self.key("Enter")
        br.wait("document.querySelector('[data-item=mi_000002]').classList.contains('on')")
        focus("#mb-remove")
        self.key("Enter")
        self.assertEqual([x for _, g in self.order() for x in g], ["mi_000003", "mi_000001"])
        self.assertTrue(self.js("document.activeElement.classList.contains('mb-open')"))
        focus("#mb-save")
        self.key("Enter")
        br.wait("document.querySelector('[data-testid=mb-saved]')")
        ct = self.stored(m["id"])["content"]
        it = next(x for x in ct["items"] if x["id"] == "mi_000001")
        self.assertEqual((it["size"], it["section"], it["annotations"][0]["area"], it["annotations"][0]["text"]), ("L", "ms_aaaaaa", {"x": 0.48, "y": 0.5, "w": 0.1, "h": 0.1}, "area by keyboard"))

    def test_u1_places(self):
        a, br = self.a, self.br
        _, b = self.c.call("POST", "/api/brands", {"name": "No projects (fictional)"})
        self.js("brands(true)")
        self.go("", p=None, b=b["id"])
        br.type_into("#mb-new-title", "Board without a project")
        self.click("#mb-create")
        br.wait("document.querySelector('[data-testid=mb-root]')")
        self.click("#mb-add-text")
        br.send("Input.insertText", {"text": "free idea"})
        self.saved(2)
        self.assertFalse(self.js("!!document.querySelector('#mb-add-frame')"))
        self.reload()
        self.assertIn("free idea", self.text("[data-testid=mb-canvas]"))
        self.assertEqual(self.c.call("GET", f"/api/brands/{b['id']}/projects")[1]["projects"], [])
        ws, pr = self.make(p=None, title="Only workspace"), self.make(title="Only project")
        self.go("", p=None)
        t = self.text()
        self.assertTrue("Only workspace" in t and "Only project" not in t and "Board without a project" not in t, t)
        self.go("")
        t = self.text()
        self.assertTrue("Only project" in t and "Only workspace" not in t, t)
        # a workspace board goes into a project as an alternative
        self.open(ws["id"], p=None)
        self.click("#mb-more")
        self.click("#mb-duplicate")
        self.choose("#mb-dup-place", a.pA2)
        self.click("#dialog-confirm")
        br.wait(f"location.hash.includes('{a.pA2}') && document.querySelector('[data-testid=mb-root]')")
        self.assertEqual(self.c.call("GET", self.base("pA2") + "/moodboards")[1]["boards"][0]["derived_from"], {"board": ws["id"], "revision": 1})
        self.assertTrue(pr["id"])

    def test_u14_markup_is_text(self):
        i = self.upload(T.flat(50, 40, (7, 7, 7)), "x.png")["id"]
        self.c.call("POST", f"{self.base()}/board-images/{i}/source", {"base": 1, "creator": XSS, "origin": "third_party"})
        m = self.make(T.item(1, image_id=i, reason=XSS, aspects=[XSS[:40]], annotations=[{"id": "mn_000001", "area": {"x": 0, "y": 0}, "text": XSS, "aspect": XSS[:40]}]), T.item(2, "text", text=XSS, section="ms_aaaaaa"),
                      T.item(3, "palette", text=XSS, colours=[{"hex": "#010101", "name": XSS[:60], "source": {"kind": "founder"}}]), title=XSS, intent=XSS, language={"colour": {"text": XSS}}, sections=[{"id": "ms_aaaaaa", "name": XSS}])
        m2 = self.make(T.item(1, "text", text="plain"))
        for extra in ("", f"&board={m['id']}", f"&board={m['id']}&revision=1", f"&compare={m['id']}-{m2['id']}"):
            self.go(extra)
            for s in ("[data-item=mi_000001] .mb-open", "[data-item=mi_000003] .mb-open"):
                if "board" in extra:
                    self.click(s)
            self.br.pump(0.2)
            self.assertEqual(self.js("[window.__pwned || 0, document.querySelectorAll('#main img[src=x], #main b:not(.mb-mark b)').length]"), [0, 0], extra)
        self.open(m["id"])
        self.click("[data-item=mi_000001] .mb-open")
        self.assertIn("certainty not stated", self.text("[data-testid=mb-source]"))
        self.assertIn("uploaded by you", self.text("[data-testid=mb-source]"))


class Keep(Base):
    def test_u5_two_open_pages(self):
        br = self.br
        m = self.make(T.item(1, "text", text="one"), T.item(2, "text", text="two"), T.item(3, "text", text="three"), title="Shared")
        tabs = [br.session]
        tid = br.send("Target.createTarget", {"url": "about:blank"}, top=True)["targetId"]
        tabs.append(br.send("Target.attachToTarget", {"targetId": tid, "flatten": True}, top=True)["sessionId"])

        def use(i):
            br.session = tabs[i]
        try:
            use(1)
            for d in ("Page.enable", "Runtime.enable", "DOM.enable", "Network.enable"):
                br.send(d)
            br.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
            br.navigate(f"{self.server.origin}/#/moodboards?brand={self.a.A}&project={self.a.pA}&board={m['id']}")
            br.wait("document.querySelector('[data-testid=mb-root]')")
            use(0)
            self.open(m["id"])

            def edit(n, t):
                self.click(f"[data-item=mi_00000{n}] .mb-open")
                br.type_into("#mb-reason", t)

            def collide(rev, mine):
                """Tab 1 stores revision `rev` (item 2), tab 0 has unsaved work on item 2 and 3 made on the revision before."""
                use(0)
                edit(3, mine)
                edit(2, mine + " two")
                use(1)
                edit(2, f"theirs {rev}")
                self.saved(rev)
                use(0)
                self.click("#mb-save")
                br.wait("document.querySelector('[data-testid=mb-conflict]')")
            # (a) on top
            collide(2, "mine A")
            t = self.text("[data-testid=mb-conflict]")
            self.assertIn("Revision 2 was saved elsewhere while you worked on revision 1", t)
            self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=mb-differences] li')].map(x => x.textContent)"), ["Changed: “two” (reason)"])
            self.assertIn("You also changed: “two”", t)
            self.assertIn("mine A", self.text("[data-testid=mb-canvas]"))
            self.assertEqual(self.stored(m["id"])["current_revision"], 2)
            self.shot("03_conflict")
            self.click("#mb-save-on-top")
            br.wait("document.querySelector('[data-testid=mb-saved]')")
            self.assertEqual([i["reason"] for i in self.stored(m["id"])["content"]["items"]], ["", "mine A two", "mine A"])
            self.assertEqual([i["reason"] for i in self.stored(m["id"], rev="?revision=2")["content"]["items"]], ["", "theirs 2", ""])
            # (b) as an alternative. Tab 1 is behind now: it takes the stored one first (c)
            use(1)
            edit(1, "will be dropped")
            self.click("#mb-save")
            br.wait("document.querySelector('[data-testid=mb-conflict]')")
            self.click("#mb-take-theirs")
            self.assertIn("lost", self.text(".cw-dialog"))
            self.click("#dialog-cancel")
            self.assertIn("will be dropped", self.text("[data-testid=mb-canvas]"))
            self.click("#mb-take-theirs")
            self.click("#dialog-confirm")
            br.wait("!document.querySelector('.cw-dialog') && !document.querySelector('[data-testid=mb-conflict]')")
            self.assertNotIn("will be dropped", self.text("[data-testid=mb-canvas]"))
            self.assertEqual(self.stored(m["id"])["current_revision"], 3)
            collide(4, "mine B")
            self.click("#mb-keep-alternative")
            self.click("#dialog-confirm")
            br.wait(f"location.hash.includes('board=') && !location.hash.includes('{m['id']}') && document.querySelector('[data-testid=mb-root]')")
            alt = self.stored(re.search(r"mb_[0-9a-f]{16}", self.js("location.hash")).group(0))
            self.assertEqual(([i["reason"] for i in alt["content"]["items"]], alt["derived_from"], alt["content"]["title"]), (["", "mine B two", "mine B"], {"board": m["id"], "revision": 3}, "Shared (alternative)"))
            self.assertEqual(self.stored(m["id"])["current_revision"], 4)
        finally:
            br.session = tabs[0]
            br.send("Target.closeTarget", {"targetId": tid}, top=True)

    def test_u6_failures_keep_work(self):
        br, a = self.br, self.a
        i = self.upload(T.flat(60, 40, (77, 1, 1)), "gone.png")["id"]
        m = self.make(T.item(1, "text", text="start"), title="Fragile")
        self.open(m["id"])
        self.click("[data-item=mi_000001] .mb-open")
        br.type_into("#mb-reason", "typed while the app is gone")
        port = self.server.port
        self.server.stop()
        self.click("#mb-save")
        br.wait("(document.querySelector('[data-testid=mb-msg]') || {}).innerText.includes('did not answer')")
        self.assertIn("still on this page", self.text("[data-testid=mb-kept]"))
        self.assertIn("typed while the app is gone", self.text("[data-testid=mb-canvas]"))
        type(self).server = self.c.server = Server(a.root, port=port)
        self.saved(2)
        self.assertEqual(self.stored(m["id"])["content"]["items"][0]["reason"], "typed while the app is gone")
        # a picture withdrawn between choosing it and saving
        self.click("#mb-add-library")
        br.wait(f"document.querySelector('[data-library={i}]')")
        self.click(f"[data-library={i}] button")
        self.c.call("POST", f"{self.base()}/board-images/{i}/source", {"base": 1, "state": "withdrawn"})
        self.click("#mb-save")
        br.wait("document.querySelector('[data-testid=mb-kept]')")
        self.assertIn("withdrawn", self.text("[data-testid=mb-msg]"))
        self.assertEqual((len(self.order()[0][1]), self.stored(m["id"])["current_revision"]), (2, 2))
        self.click("#mb-panel-close")
        self.click("[data-kind=image] .mb-open")
        self.click("#mb-remove")
        # refused by the page itself: an empty item is named, nothing is dropped silently
        self.click("#mb-add-palette")
        self.click("#mb-save")
        self.assertIn("no colours yet", self.text("[data-testid=mb-msg]"))
        self.assertEqual(len(self.order()[0][1]), 2)
        # leaving: another page, another workspace, and the browser itself
        here = self.js("location.hash")
        self.js("location.hash = '#/projects'")
        br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        self.assertIn("Fragile", self.text("[data-testid=unsaved-warning]"))
        self.click("#dialog-cancel")
        br.wait("!document.querySelector('.cw-dialog')")
        self.assertEqual((self.js("location.hash"), len(self.order()[0][1])), (here, 2))
        self.js(f"void switchWorkspace('{a.B}')")
        br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        self.click("#dialog-cancel")
        br.wait("!document.querySelector('.cw-dialog')")
        self.assertEqual(len(self.order()[0][1]), 2)
        n = len(br.events)
        br.send("Runtime.evaluate", {"expression": "setTimeout(() => location.reload(), 10)"})
        for _ in range(40):
            br.pump(0.1)
            if any(e.get("method") == "Page.javascriptDialogOpening" for e in br.events[n:]):
                break
        self.assertEqual([e["params"]["type"] for e in br.events[n:] if e.get("method") == "Page.javascriptDialogOpening"], ["beforeunload"])
        br.send("Page.handleJavaScriptDialog", {"accept": False})
        self.assertEqual(len(self.order()[0][1]), 2)
        self.js("location.hash = '#/projects'")
        br.wait("document.querySelector('[data-testid=unsaved-warning]')")
        self.click("#dialog-confirm")
        br.wait_route("#/projects")
        self.assertEqual(self.stored(m["id"])["current_revision"], 2)

    def test_u7_u8_m14_revisions_locks(self):
        br = self.br
        m = self.make(T.item(1, "text", text="locked words", locked=True, reason="r1"), T.item(2, "text", text="two"), title="Locks", language={"lighting": {"text": "low", "locked": True}}, sections=[{"id": "ms_aaaaaa", "name": "S"}])
        u = f"{self.base()}/moodboards/{m['id']}"
        self.open(m["id"])
        self.click("[data-item=mi_000001] .mb-open")
        self.click("#mb-arrange")
        self.assertEqual(self.js("['#mb-text', '#mb-reason', '[data-stance=take]', '#mb-section', '#mb-size', '#mb-remove', '#mb-lang-lighting'].map(s => document.querySelector(s).disabled)"), [True] * 7)
        self.drag(("[data-item=mi_000001] .mb-open", 0.5, 0.5), ("[data-group=ms_aaaaaa]", 0.5, 0.9))
        self.assertEqual(self.order()[0][1][-1], "mi_000001")  # its place in the order may change, its section not
        self.click("#mb-approve") if self.js("!document.querySelector('#mb-approve').disabled") else self.saved(2)
        self.assertEqual(self.stored(m["id"])["current_revision"], 2)
        for ct in ({**m["content"], "items": m["content"]["items"][1:]}, {**m["content"], "language": {}}):
            st, out = self.c.call("PUT", u, {"revision": 2, "content": ct})
            self.assertEqual((st, "locked" in out["error"]), (409, True))
        # unlocking is its own saved step
        self.click("[data-lock=mi_000001]")
        br.wait("(document.querySelector('[data-testid=mb-saved]') || {}).textContent === 'Saved as revision 3.'")
        self.assertNotIn("locked", self.stored(m["id"])["content"]["items"][1])
        br.type_into("#mb-reason", "r4")
        self.saved(4)
        # approve what is on screen; a newer one in between is refused
        self.click("#mb-approve")
        br.wait("document.querySelector('[data-testid=approval-preview][data-state=ready]')")  # F4-D.4 I4
        self.save(m["id"], intent="from elsewhere")
        self.click("#dialog-confirm")
        br.wait("document.querySelector('.cw-dialog .error')")
        self.assertIn("changed since revision 4", self.text(".cw-dialog"))
        self.click("#dialog-cancel")
        self.go("")
        self.open(m["id"])
        self.click("#mb-approve")
        br.wait("document.querySelector('[data-testid=approval-preview][data-state=ready]')")  # F4-D.4 I4
        br.type_into("#mb-decision-note", "good")
        self.click("#dialog-confirm")
        br.wait("document.querySelector('[data-testid=mb-state]').dataset.state === 'approved'")
        br.type_into("#mb-intent", "edited later")
        self.saved(6)
        self.assertEqual(self.js("document.querySelector('[data-testid=mb-state]').textContent"), "Approved at revision 5, edited since (now 6)")
        self.click("#mb-see-approved")
        br.wait("document.querySelector('[data-testid=mb-readonly]')")
        self.assertIn("from elsewhere", self.text())
        # M14: restore names the locked parts first
        before = self.a.q("SELECT revision, action, content, detail FROM moodboard_revisions WHERE board_id=? ORDER BY revision", m["id"])
        ct = self.stored(m["id"])["content"]
        self.save(m["id"], items=[{**ct["items"][0], "text": "two, later", "locked": True}, ct["items"][1]])
        before = self.a.q("SELECT revision, action, content, detail FROM moodboard_revisions WHERE board_id=? ORDER BY revision", m["id"])
        self.open(m["id"], "&revision=1")
        self.click("#mb-restore")
        br.wait("document.querySelector('[data-testid=mb-locked-changes]')")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-locked]')].map(x => x.dataset.locked)"), ["mi_000002"])
        self.assertEqual(self.stored(m["id"])["current_revision"], 7)
        self.click("#dialog-confirm")
        br.wait("document.querySelector('#mb-save')")
        now = self.stored(m["id"])
        self.assertEqual((now["current_revision"], now["action"], now["content"]), (8, "restored", m["content"]))
        self.assertEqual(self.a.q("SELECT revision, action, content, detail FROM moodboard_revisions WHERE board_id=? AND revision<8 ORDER BY revision", m["id"]), before)
        self.click("#mb-history")
        br.wait("document.querySelector('[data-testid=mb-history-list]')")
        self.assertEqual(self.js("document.querySelectorAll('[data-revision]').length"), 8)
        self.assertIn("(“good”)", self.text("[data-revision='5']"))
        # bring one removed item back
        self.save(m["id"], items=[x for x in m["content"]["items"] if x["id"] == "mi_000001"])
        self.open(m["id"], "&revision=8")
        self.click("[data-item=mi_000002] .mb-open")
        self.click("#mb-bring-back")
        br.wait("document.querySelector('#mb-save') && document.querySelector('[data-item=mi_000002]')")
        self.saved(10)
        # set aside: nothing can be changed until it is opened again
        self.click("#mb-more")
        self.click("#mb-aside")
        self.click("#dialog-confirm")
        br.wait("document.querySelector('#mb-reopen')")
        self.assertEqual(self.js("document.querySelectorAll('.mb-handle, #mb-add-text').length"), 0)
        self.click("#mb-reopen")
        self.click("#dialog-confirm")
        br.wait("document.querySelector('#mb-add-text')")


class Compare(Base):
    def test_m15_m16_compare_and_copy(self):
        br = self.br
        x, y, z = (self.upload(noisy(90, 60, s), f"p{s}.png")["id"] for s in (11, 12, 13))
        m1 = self.make(T.item(1, image_id=x, reason="warm"), T.item(2, image_id=y, locked=True), T.item(3, "palette", colours=[{"hex": "#111111", "source": {"kind": "founder"}}]), title="Warm and slow", intent="near")
        m2 = self.make(T.item(4, image_id=x), T.item(5, image_id=z), title="Cold and precise", intent="far")
        self.go("")
        self.click(f"[data-compare={m1['id']}]")
        self.assertTrue(self.js("document.querySelector('#mb-compare').disabled"))
        self.click(f"[data-compare={m2['id']}]")
        self.click("#mb-compare")
        br.wait("document.querySelector('[data-testid=mb-compare-page]')")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=mb-differences] li')].map(x => x.textContent)"),
                         ["Different: title, intent", "On more than one board: picture p11.png", "Only on “Warm and slow”: 2 items", "Only on “Cold and precise”: 1 item", "Colours only in “Warm and slow”: #111111"])
        self.assertEqual(self.js("[...document.querySelectorAll('[data-where]')].map(x => x.textContent)"), ["Also on “Cold and precise”", "Only here", "Only here", "Also on “Warm and slow”", "Only here"])
        self.assertNotRegex(self.text().lower(), r"\bbest\b|\bbetter\b|score:|rank|\d+ ?%")
        self.shot("04_side_by_side")
        src = self.a.q("SELECT content FROM moodboard_revisions WHERE board_id=?", m1["id"])
        self.click("[data-side='0'] [data-copy-item=mi_000002]")
        self.click("[data-side='0'] [data-copy-item=mi_000003]")
        self.click("#mb-copy")
        br.wait("document.querySelector('#mb-copied-open')")
        out = self.stored(m2["id"])
        self.assertEqual([(i["kind"], (i.get("copied_from") or {}).get("item")) for i in out["content"]["items"]], [("image", None), ("image", None), ("image", "mi_000002"), ("palette", "mi_000003")])
        self.click("#mb-copied-open")
        br.wait("document.querySelector('[data-testid=mb-root]')")
        new = out["content"]["items"][2]["id"]
        self.click(f"[data-item={new}] .mb-open")
        self.assertIn("another board, revision 1", self.text("[data-testid=mb-origin]"))
        br.type_into("#mb-reason", "changed copy")
        self.saved(3)
        self.assertEqual(self.a.q("SELECT content FROM moodboard_revisions WHERE board_id=?", m1["id"]), src)
        # duplicate as alternative
        self.open(m1["id"])
        self.click("#mb-more")
        self.click("#mb-duplicate")
        self.click("#dialog-confirm")
        br.wait(f"!location.hash.includes('{m1['id']}') && document.querySelector('[data-testid=mb-root]')")
        self.go("")
        self.assertIn("Alternative of Warm and slow, revision 1", self.text())
        self.shot("05_boards")
        # two revisions
        self.go(f"&compare={m2['id']}.1-{m2['id']}")
        self.assertEqual(self.js("document.querySelector('[data-diff=added]').textContent"), "Added: picture p12.png; colours #111111")


class Permission(Base):
    def test_u2_u10_reuse_and_withdrawal(self):
        br, a = self.br, self.a
        i = self.upload(noisy(90, 60, 21), "shared.png", p="pA2")
        m = self.make(title="Permissions")
        self.open(m["id"])
        files = a.files()
        self.click("#mb-add-library")
        br.wait(f"document.querySelector('[data-library={i['id']}]')")
        self.assertIn("from Autumn", self.text(f"[data-library={i['id']}]"))
        self.click(f"[data-library={i['id']}] button")
        br.wait("document.querySelector('.mb-tile')")
        self.click("#mb-panel-close")
        self.click(".mb-tile .mb-open")
        br.type_into("#mb-reason", "stays readable")
        self.saved(2)
        use = self.stored(m["id"])["content"]["items"][0]["image_id"]
        self.assertTrue(use != i["id"] and a.files() == files)
        self.assertIn("left out of exports", self.text("[data-testid=mb-source]"))
        self.assertIn("1 picture will be left out", self.js("document.querySelector('[data-testid=mb-export-note]').textContent"))
        self.click("#mb-source-edit")
        br.wait("document.querySelector('[data-testid=source-dialog]')")
        self.choose("[data-src=share]", "yes")
        self.choose("[data-src=origin]", "third_party")
        self.click("#dialog-confirm")
        br.wait("!document.querySelector('.cw-dialog')")
        self.assertIn("shown in exports", self.text("[data-testid=mb-source]"))
        rec = [self.c.call("GET", f"{self.base(p)}/board-images/{x}/record")[1] for p, x in (("pA", use), ("pA2", i["id"]))]
        self.assertEqual((rec[0]["history"], len(rec[0]["history"]), len(rec[0]["uses"])), (rec[1]["history"], 2, 2))
        self.assertEqual(len(T.embedded(self.c.raw("GET", f"{self.base()}/moodboards/{m['id']}/export.html")[2])), 1)
        self.save(m["id"], intent="three")
        # withdrawn in the OTHER project
        self.c.call("POST", f"{self.base('pA2')}/board-images/{i['id']}/source", {"base": 2, "state": "withdrawn"})
        m2 = self.make(T.item(1, "text", text="t"))
        for extra in ("", f"&board={m['id']}", f"&board={m['id']}&revision=2", f"&compare={m['id']}-{m2['id']}"):
            n = len(br.events)
            self.go(extra)
            br.pump(0.3)
            self.assertEqual([u for u in self.requests(n) if use in u], [], extra)
            if extra:
                self.assertIn("Permission withdrawn: picture hidden", self.text(), extra)
                self.assertIn("stays readable", self.text(), extra)
        self.assertEqual(T.embedded(self.c.raw("GET", f"{self.base()}/moodboards/{m['id']}/export.html?revision=2")[2]), [])
        self.open(m["id"])
        self.click("#mb-add-library")
        br.wait("document.querySelector('[data-testid=mb-library]')")
        self.assertNotIn("shared.png", self.text("[data-testid=mb-library]"))
        self.click("#mb-panel-close")
        # only a new entry brings it back
        self.click(".mb-tile .mb-open")
        self.click("#mb-source-edit")
        br.wait("document.querySelector('[data-testid=source-dialog]')")
        self.choose("[data-src=state]", "active")
        self.click("#dialog-confirm")
        br.wait("!document.querySelector('.cw-dialog') && document.querySelector('.mb-tile .mb-pic img')")

    def test_u11_permanent_deletion(self):
        br = self.br
        i = self.upload(noisy(90, 60, 31), "delete me.png")["id"]
        self.c.call("POST", self.base("pA2") + "/board-images/reuse", {"image_id": i})
        pl = self.c.call("POST", self.base() + "/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["storyboard"]["cards"] = [{"id": "sb_card001", "scene_id": None, "caption": "", "image": T.up(i), "origin": "founder"}]
        self.assertEqual(self.c.call("PUT", f"{self.base()}/planning/plans/{pl['id']}", {"revision": 1, "deliverables": [], "content": ct})[0], 200)
        m = self.make(T.item(1, image_id=i, reason="kept words"), title="Holds it")
        old = self.make(T.item(1, image_id=i), T.item(2, "text", text="x"), title="Held it")
        self.save(old["id"], items=[T.item(2, "text", text="x")])
        url = f"{self.base()}/board-images/{i}/deletion"
        self.open(m["id"])
        self.click("[data-item=mi_000001] .mb-open")
        self.click("#mb-source-edit")
        br.wait("document.querySelector('#mb-delete')")
        self.click("#mb-delete")
        br.wait("document.querySelector('[data-testid=mb-deletion] [data-impact=files]')")

        def listed():
            return self.js("Object.fromEntries([...document.querySelectorAll('[data-impact]')].map(x => [x.dataset.impact, [...x.querySelectorAll('li')].map(y => y.dataset.id)]))")
        im = self.c.call("GET", url)[1]["impact"]
        want = lambda im: {k: [x.get("id") or x["name"] for x in im[k]] for k in ("boards", "plans", "cards", "uses", "files")}  # noqa: E731
        self.assertEqual(listed(), want(im))
        self.assertEqual({k: len(x) for k, x in listed().items()}, {"boards": 2, "plans": 1, "cards": 1, "uses": 2, "files": 3})
        t = self.text("[data-testid=mb-deletion]")
        self.assertNotRegex(t, r"\b(null|undefined)\b")
        for s in ("Holds it (project Spring): revision 1, shown now", "Held it (project Spring): revision 1, only in earlier revisions", "on 1 card now", "project Autumn", "Card sb_card001", "cannot be undone", "recalled"):
            self.assertIn(s, t)
        self.shot("06_deletion_impact")
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        br.type_into("#mb-delete-phrase", "delete")
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        third = self.make(T.item(1, image_id=i), title="Came in between")
        br.type_into("#mb-delete-phrase", "delete-permanently")
        self.click("#dialog-confirm")
        br.wait("document.querySelector('.cw-dialog .error')")
        self.assertIn("nothing was deleted", self.text(".cw-dialog"))
        self.assertIn("Came in between", self.text("[data-testid=mb-deletion]"))
        br.pump(0.1)
        self.assertTrue(self.js("document.querySelector('#dialog-confirm').disabled"))
        self.assertFalse(self.c.call("GET", url)[1]["deleted"])
        br.type_into("#mb-delete-phrase", "delete-permanently")
        self.click("#dialog-confirm")
        br.wait("!document.querySelector('.cw-dialog')")
        self.assertTrue(self.c.call("GET", url)[1]["finished"])
        for extra in (f"&board={m['id']}", f"&board={old['id']}&revision=1", f"&compare={m['id']}-{third['id']}"):
            self.go(extra)
            self.assertIn("Picture permanently deleted", self.text(), extra)
        self.open(m["id"])
        self.assertIn("kept words", self.text("[data-testid=mb-canvas]"))


class Sixty(Base):
    def test_m18_previews_only(self):
        br = self.br
        ids, originals = [], 0
        for n in range(60):
            d = noisy(700, 467, 100 + n) if n < 3 else noisy(160, 107, 100 + n)
            originals += len(d)
            ids.append(self.upload(d, f"n{n}.png")["id"])
        m = self.make(*[T.item(n, image_id=i) for n, i in enumerate(ids, 1)], title="Sixty")
        self.js("location.hash = '#/projects'")
        br.wait_route("#/projects")
        br.send("Network.setCacheDisabled", {"cacheDisabled": True})
        self.js(f"location.hash = '#/moodboards?brand={self.a.A}&project={self.a.pA}&board={m['id']}'")
        br.wait("document.querySelector('[data-testid=mb-root]')")
        n = len(br.events)
        self.js("window.__old = true; location.reload()")
        br.wait("!window.__old && document.querySelectorAll('.mb-tile').length === 60")
        for y in range(0, 12000, 600):  # look at every picture
            self.js(f"window.scrollTo(0, {y})")
            br.pump(0.05)
        br.wait("[...document.querySelectorAll('.mb-tile img')].every(i => i.complete && i.naturalWidth)", timeout=30)
        br.pump(0.3)
        urls = self.requests(n)
        pics = [u for u in urls if "/board-images/" in u]
        total = sum(e["params"]["encodedDataLength"] for e in br.events[n:] if e.get("method") == "Network.loadingFinished")
        self.assertEqual((len(pics), len(set(pics)), [u for u in pics if not u.endswith("?copy=preview")]), (60, 60, []))
        self.assertLess(total, 12 << 20)
        # changing, moving and resizing ask for no picture again
        n = len(br.events)
        self.js("document.querySelector('[data-item=mi_000001] .mb-handle').focus()")
        for _ in range(3):
            self.key("ArrowRight")
        self.js("document.querySelector('[data-item=mi_000001] .mb-grip').focus()")
        self.key("ArrowRight")
        self.drag(("[data-item=mi_000002] .mb-open", 0.5, 0.5), ("[data-item=mi_000005]", 0.9, 0.5))
        self.assertEqual([x[-1] for x in self.order()[0][1][:6]], list("341526"))  # U3: within one section, by pointer
        br.pump(0.4)
        self.assertEqual([u for u in self.requests(n) if "/board-images/" in u], [])
        t0 = time.monotonic()
        self.saved(2)
        took = time.monotonic() - t0
        br.pump(0.3)
        self.assertEqual([u for u in self.requests(n) if "/board-images/" in u], [])
        # a sixty-first item is refused and nothing is lost
        self.click("#mb-add-text")
        self.assertIn("at most 60", self.text("[data-testid=mb-msg]"))
        self.assertEqual(self.js("document.querySelectorAll('.mb-tile').length"), moodboards.MAX_ITEMS)
        self.js("window.scrollTo(0, 0)")
        self.shot("07_sixty_pictures")
        n = len(br.events)
        br.pump(2)
        self.assertEqual(self.requests(n), [])  # an idle page asks for nothing
        note("m18_sixty.json", {"picture_requests": len(pics), "all_previews": True, "page_bytes_with_code_and_records": total, "limit_bytes": 12 << 20, "originals_bytes": originals, "save_seconds": round(took, 2), "requests_while_idle_2s": 0})


if __name__ == "__main__":
    unittest.main()

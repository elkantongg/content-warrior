"""W1c click-through tests in headless Google Chrome (tests/cdp.py): K3–K7, K13, K14, R4, R6.

Real mouse clicks and keyboard text input on the running app. Select and range controls are set by
script with a dispatched change/input event (as in W1b C2); this is stated in the results.
"Visibly changes" = a clipped screenshot of the preview differs in >= 1 % of pixels AND the relevant
style/attribute equals the chosen value (criteria fixed in docs/W1C_ACCEPTANCE.md).
Brands are FICTIONAL; media is SYNTHETIC.
"""
import json
import math
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from png import diff_fraction  # noqa: E402
from test_w1b import ff  # noqa: E402
from test_w1b_browser import fmt, new_link  # noqa: E402
from test_w1c import Seeded  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

VISIBLE = 0.01


# ---- independent Python re-implementations of the page's rules (K6) ----
def _lin(v):
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def contrast(a, b):
    la, lb = (0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(bb) for r, g, bb in (_rgb(a), _rgb(b)))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def lab(h):
    r, g, b = (_lin(x) for x in _rgb(h))
    x = (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883
    f = lambda t: t ** (1 / 3) if t > 216 / 24389 else (24389 / 27 * t + 16) / 116  # noqa: E731
    return 116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))


def de2000(h1, h2):
    (L1, a1, b1), (L2, a2, b2) = lab(h1), lab(h2)
    cb = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    G = 0.5 * (1 - math.sqrt(cb ** 7 / (cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    c1, c2 = math.hypot(a1p, b1), math.hypot(a2p, b2)
    def hue(b, a):
        if a == 0 and b == 0:
            return 0.0
        return math.degrees(math.atan2(b, a)) % 360
    h1p, h2p = hue(b1, a1p), hue(b2, a2p)
    dh = 0.0
    if c1 * c2:
        dh = h2p - h1p
        dh = dh - 360 if dh > 180 else dh + 360 if dh < -180 else dh
    dL, dC, dH = L2 - L1, c2 - c1, 2 * math.sqrt(c1 * c2) * math.sin(math.radians(dh) / 2)
    Lb, Cb = (L1 + L2) / 2, (c1 + c2) / 2
    if not c1 * c2:
        hb = h1p + h2p
    elif abs(h1p - h2p) > 180:
        hb = (h1p + h2p + 360) / 2 if h1p + h2p < 360 else (h1p + h2p - 360) / 2
    else:
        hb = (h1p + h2p) / 2
    T = (1 - 0.17 * math.cos(math.radians(hb - 30)) + 0.24 * math.cos(math.radians(2 * hb))
         + 0.32 * math.cos(math.radians(3 * hb + 6)) - 0.20 * math.cos(math.radians(4 * hb - 63)))
    dth = 30 * math.exp(-(((hb - 275) / 25) ** 2))
    Rc = 2 * math.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lb - 50) ** 2 / math.sqrt(20 + (Lb - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cb, 1 + 0.015 * Cb * T
    Rt = -math.sin(math.radians(2 * dth)) * Rc
    return math.sqrt((dL / Sl) ** 2 + (dC / Sc) ** 2 + (dH / Sh) ** 2 + Rt * (dC / Sc) * (dH / Sh))


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ConsultationClickThrough(unittest.TestCase, Seeded):
    @classmethod
    def setUpClass(cls):
        cls.seed()
        cls.mdir = Path(tempfile.mkdtemp(prefix="cw-w1c-ui-media-"))
        cls.mp4v = cls.mdir / "synthetic_mpeg4_part2.mp4"  # a codec the app accepts but Chrome cannot play
        ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=3", "-c:v", "mpeg4", "-q:v", "5", cls.mp4v)
        st, r = cls.upload(cls.c, cls.A, cls.pA2, cls.mp4v)
        assert st == 201, r
        cls.wait_job(cls.c, cls.A, cls.pA2, r["job"]["id"])
        cls.mp4v_asset = r["asset"]["id"]
        cls.br = Browser()
        cls.br.navigate(new_link(cls.tmp))
        cls.br.wait("document.querySelector('#nav a')")
        cls.timings = {}

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)
        shutil.rmtree(cls.mdir, ignore_errors=True)

    # ---- helpers ----
    def go(self, hash_):
        self.br.eval(f"location.hash = {json.dumps(hash_)}")
        self.br.wait_route(hash_)  # W3-B closeout: the current route has drawn the page

    def reload(self, ready):
        self.br.eval("window.__cwOld = true; location.reload()")
        self.br.wait(f"!window.__cwOld && ({ready})")

    def set_control(self, sel, value, event="input"):
        """Select/range: value set by script plus a dispatched event (stated in the results)."""
        self.br.eval(f"(() => {{ const el = document.querySelector({json.dumps(sel)}); el.value = {json.dumps(value)};"
                     f" el.dispatchEvent(new Event({json.dumps(event)}, {{bubbles: true}})); }})()")

    def assert_visible_change(self, action, check=None, sel="#preview-stage", label=""):
        before = self.br.shot(sel)
        action()
        self.br.pump(0.3)
        after = self.br.shot(sel)
        frac = diff_fraction(before, after)
        self.assertGreaterEqual(frac, VISIBLE, f"{label}: only {frac:.4f} of pixels changed; check={check and self.br.eval(check[0])!r}; size={len(before)}")
        if check:
            got = self.br.eval(check[0])
            self.assertEqual(got, check[1], label)
        self.changes.append((label, round(frac, 4)))

    def tab(self, k, ready):
        self.br.click(f"[data-tab={k}]")
        self.br.wait(ready)

    def check_measurements(self):
        """K6: every [data-ev] element equals its evidence value; every [data-rule] equals a Python
        re-computation; every evidence link names existing evidence of this brand and project."""
        ev = {}
        for R in self.ref.values():
            for e in R["view"]["analysis"]["evidence"]:
                ev[(R["job"], e["ref"])] = (R["asset"], e)
        items = self.br.eval("""[...document.querySelectorAll('[data-ev]')].map(e => [e.dataset.job || '', e.dataset.ev, e.dataset.path, e.dataset.fmt, e.textContent])""")
        n = 0
        for job, ref, path, kind, text in items:
            self.assertTrue(job, f"{ref} has no data-job")
            _, e = ev[(job, ref)]
            val = e
            for k in path.split("."):
                val = val[k]
            self.assertEqual(text, fmt(kind, val), (ref, path))
            n += 1
        rules = self.br.eval("""[...document.querySelectorAll('[data-rule]')].map(e => [e.dataset.rule, e.dataset.a || null, e.dataset.b || null, e.dataset.num || null, e.dataset.den || null, e.textContent])""")
        for rule, a, b, num, den, text in rules:
            if rule == "contrast":
                self.assertEqual(text, f"{contrast(a, b):.2f}:1")
            elif rule == "de2000":
                self.assertAlmostEqual(float(text), de2000(a, b), delta=0.051, msg=(a, b))
            elif rule == "ratio":
                self.assertAlmostEqual(float(text.rstrip("×")), float(num) / float(den), delta=0.0051)
        links = self.br.eval("""[...document.querySelectorAll('[data-link-ref]')].map(e => [e.dataset.linkAsset, e.dataset.linkJob, e.dataset.linkRef, e.getAttribute('href')])""")
        for asset, job, ref, href in links:
            self.assertIn((job, ref), ev, f"broken evidence link {ref}")
            self.assertEqual(ev[(job, ref)][0], asset)
            self.assertTrue(href.endswith(f"/asset/{asset}"))
            self.assertIn(f"/brand/{self.A}/project/{self.pA}/", href)
        return n, len(rules), len(links)

    # ---- the complete workflow (K14), with K3–K7 checks along the way ----
    def test_a_complete_consultation_workflow(self):
        b, A, pA, R = self.br, self.A, self.pA, self.ref["A"]
        self.changes, self.k6 = [], []
        self.go(f"#/partner?brand={A}&project={pA}")
        b.wait("document.querySelector('#brief-form')")
        b.type_into("#brief-objective", "Announce three new glazes; drive spring pre-orders (fictional, edited in the browser).")
        b.click("#brief-save")
        b.wait("document.querySelector('.ok') && document.querySelector('.ok').textContent.includes('version 2')")
        b.click("[data-testid=open-references]")
        b.wait("document.querySelector('[data-testid=ref-library]')")
        b.click("[data-testid=refs-to-consult]")
        b.wait("document.querySelector('#start-draft')")
        b.click("#start-draft")
        b.wait("document.querySelector('[data-dir-status=draft]') && document.querySelector('#preview-stage .stage-head').textContent.length > 5")
        
        # Reference evidence: pick a shot, annotate it (K7)
        self.tab("evidence", "document.querySelector('.cs-shots .shot-card')")
        b.click(".cs-shots [data-shot-index='2']")
        b.wait("document.querySelector('#cs-video').readyState >= 1")
        t3 = R["shots"][2]["t_start"]
        b.wait(f"Math.abs(document.querySelector('#cs-video').currentTime - {t3}) < 0.05")
        b.click("#ann-kind")
        self.set_control("#ann-kind", "keep", "change")
        b.type_into("#ann-text", "Keep this steady hold before the cut (fictional test note).")
        b.click("#ann-save")
        b.wait("document.querySelector('[data-testid=annotations] [data-annotation]')")
        anns = self.c.call("GET", f"/api/brands/{A}/projects/{pA}/assets/{R['asset']}/annotations")[1]["annotations"]
        mine = [a for a in anns if a["text"].startswith("Keep this steady hold")]
        self.assertEqual(len(mine), 1)
        self.assertEqual((mine[0]["kind"], mine[0]["shot_ref"], mine[0]["source"]), ("keep", R["shots"][2]["ref"], "founder"))
        self.assertTrue(R["shots"][2]["t_start"] - 0.001 <= mine[0]["t_s"] <= R["shots"][2]["t_end"])
        b.click("#link-shot")
        self.k6.append(("evidence", self.check_measurements()))

        # Typography (K3)
        self.tab("typography", "document.querySelector('#ty-headline-family')")
        pick = lambda role: b.eval(f"[...document.querySelectorAll('#ty-{role}-family optgroup:last-child option')].map(o => o.value).filter(v => v !== document.querySelector('#ty-{role}-family').value)[0]")
        fam_h = pick("headline")
        self.assertTrue(fam_h, "no installed font detected as a built-in option")
        self.assert_visible_change(lambda: self.set_control("#ty-headline-family", fam_h, "change"),
                                   ("getComputedStyle(document.querySelector('.stage-head')).fontFamily", f'"{fam_h}", serif'), label="headline family")
        self.assert_visible_change(lambda: self.set_control("#ty-headline-weight", "700", "change"),
                                   ("getComputedStyle(document.querySelector('.stage-head')).fontWeight", "700"), label="headline weight")
        self.assert_visible_change(lambda: self.set_control("#ty-headline-size", "90"),
                                   ("document.querySelector('.stage-head').style.fontSize", "calc(7.03125cqw)"), label="headline size")
        self.assert_visible_change(lambda: self.set_control("#ty-headline-tracking", "0.2"),
                                   ("document.querySelector('.stage-head').style.letterSpacing", "0.2em"), label="headline tracking")
        self.assert_visible_change(lambda: self.set_control("#ty-headline-leading", "1.6"),
                                   ("document.querySelector('.stage-head').style.lineHeight", "1.6"), label="headline leading")
        self.assert_visible_change(lambda: b.type_into("#ty-headline-text", "Shoreline glazes, made slowly"),
                                   ("document.querySelector('.stage-head').textContent", "Shoreline glazes, made slowly"), label="headline text")
        self.assert_visible_change(lambda: b.type_into("#ty-body-text", "Three coastal glazes, thrown and fired in one small studio by the sea. Each piece is glazed by hand, so no two are alike. Pre-orders open in March and ship in April."),
                                   ("document.querySelector('.stage-body').textContent.startsWith('Three coastal')", True), label="supporting text")
        fam_b = pick("body")
        self.assert_visible_change(lambda: self.set_control("#ty-body-family", fam_b, "change"),
                                   ("getComputedStyle(document.querySelector('.stage-body')).fontFamily", f'"{fam_b}", serif'), label="body family")
        notes = b.eval("document.querySelector('[data-testid=font-note-headline]').textContent")
        self.assertEqual(notes, f"Headline: {fam_h} 700 (installed)")
        # an unavailable family is disclosed, never silently substituted
        b.eval("""(() => { const s = document.querySelector('#ty-body-family'); const o = document.createElement('option');
                 o.value = 'CW Missing Font Test'; o.textContent = 'CW Missing Font Test'; s.append(o); })()""")
        self.set_control("#ty-body-family", "CW Missing Font Test", "change")
        b.pump(0.2)
        self.assertIn("is not installed on this Mac; the preview shows the browser's default serif instead",
                      b.eval("document.querySelector('[data-testid=font-note-body]').textContent"))
        self.set_control("#ty-body-family", fam_b, "change")

        # Colour (K4): brand palette, measured reference swatch, founder alternative palette
        self.tab("colour", "document.querySelector('[data-testid=ref-swatches]')")
        b.click("[data-role=background]")
        self.assert_visible_change(lambda: b.click("[data-source=brand][data-hex='#4F6B6A']"),
                                   ("document.querySelector('#preview-stage').style.backgroundColor", "rgb(79, 107, 106)"), label="background from brand")
        b.click("[data-role=text]")
        self.assert_visible_change(lambda: b.click("[data-source=brand][data-hex='#E9E4DA']"),
                                   ("document.querySelector('.stage-head').style.color", "rgb(233, 228, 218)"), label="text from brand")
        b.click("[data-role=accent]")
        s9 = R["shots"][8]
        hex9 = fmt("hex", s9["value"]["mean_rgb"])
        self.assert_visible_change(lambda: b.click(f"[data-testid=ref-swatches] [data-hex='{hex9}']"),
                                   ("document.querySelector('.stage-rule').style.backgroundColor !== ''", True), label="accent from reference")
        b.type_into("#alt-name", "Winter shore (founder, fictional)")
        b.type_into("#alt-hex", "#2E3B44")
        b.click("#alt-add-colour")
        b.type_into("#alt-hex", "#D9C9A3")
        b.click("#alt-add-colour")
        b.click("#alt-save")
        b.wait("document.querySelector('[data-source=alternative][data-hex=\"#2E3B44\"]')")
        b.click("[data-role=background]")
        self.assert_visible_change(lambda: b.click("[data-source=alternative][data-hex='#2E3B44']"),
                                   ("document.querySelector('#preview-stage').style.backgroundColor", "rgb(46, 59, 68)"), label="background from alternative")
        self.k6.append(("colour", self.check_measurements()))

        # Composition (K5)
        self.tab("composition", "document.querySelector('[data-testid=frame-pick] .fp')")
        self.assert_visible_change(lambda: b.click("[data-testid=frame-pick] .fp"),
                                   ("!!document.querySelector('.stage-img').src && !document.querySelector('.stage-img').hidden", True), label="reference frame")
        b.wait("document.querySelector('[data-layout=centre].mini')")
        self.assert_visible_change(lambda: b.click("[data-layout=centre].mini"), ("document.querySelector('#preview-stage').dataset.layout", "centre"), label="layout centre")
        self.assert_visible_change(lambda: self.set_control("#cp-scale", "1.8"), ("document.querySelector('.stage-img').style.transform", "scale(1.8)"), label="framing scale")
        self.assert_visible_change(lambda: b.click(".seg [data-value='9:16']"), ("document.querySelector('#preview-stage').dataset.aspect", "9:16"), label="aspect 9:16")
        b.wait("document.querySelector('.seg [data-value=\"16:9\"]')")
        b.click(".seg [data-value='16:9']")
        self.assertIn("not a video transformation", b.eval("document.querySelector('.stage-wrap').textContent"))

        # Rhythm (K5): target beside measured, same scale; illustrative sequence plays real frames
        self.tab("rhythm", "document.querySelector('[data-testid=rhythm] svg.measured')")
        self.assert_visible_change(lambda: self.set_control("#rh-median", "3.5"), ("!!document.querySelector('svg.target')", True),
                                   sel="[data-testid=rhythm]", label="target pacing appears")
        n1 = b.eval("Number(document.querySelector('svg.target').dataset.shots)")
        self.assert_visible_change(lambda: self.set_control("#rh-median", "1.0"), ("Number(document.querySelector('svg.target').dataset.shots) > " + str(n1), True),
                                   sel="[data-testid=rhythm]", label="shorter target = more shots")
        self.assert_visible_change(lambda: self.set_control("#rh-pattern", "accelerating", "change"), None, sel="[data-testid=rhythm]", label="accelerating pattern")
        b.click("#rh-use-ref")
        b.click("#play-measured")
        b.wait("Number(document.querySelector('[data-testid=seq-player]').dataset.index) >= 2", timeout=10)
        self.assertIn("footage has not been edited", b.eval("document.querySelector('.seq').textContent"))
        self.k6.append(("rhythm", self.check_measurements()))

        # Transitions (K5): each built-in kind plays; preferences are founder choices
        self.tab("transitions", "document.querySelector('[data-testid=transitions] [data-play]')")
        self.set_control("#tx-duration", "0.4")
        for kind in ("hard_cut", "dissolve", "fade_black", "dip_white", "wipe", "push"):
            b.click(f"[data-play={kind}]")
            b.pump(0.6)
            st = b.eval(f"""(() => {{ const t = document.querySelector('.tx[data-kind={kind}] .tx-tile'); const bl = t.querySelector('.tx-b');
                return [t.dataset.played, getComputedStyle(bl).opacity, getComputedStyle(bl).transform, getComputedStyle(bl).clipPath]; }})()""")
            self.assertEqual(st[0], kind)
            self.assertEqual(st[1], "1", (kind, st))
            self.assertIn(st[2], ("none", "matrix(1, 0, 0, 1, 0, 0)"), (kind, st))
        b.click(".tx[data-kind=dissolve] [data-value=prefer]")
        b.wait("document.querySelector('.tx[data-kind=dissolve].prefer')")
        b.click(".tx[data-kind=wipe] [data-value=avoid]")
        b.wait("document.querySelector('.tx[data-kind=wipe].avoid')")
        det = b.eval("document.querySelector('[data-testid=detected-transitions]').textContent")
        self.assertIn("type not determined", det)
        self.k6.append(("transitions", self.check_measurements()))

        # Atmosphere: founder words and frames
        self.tab("atmosphere", "document.querySelector('#atmo-word')")
        b.type_into("#atmo-word", "unhurried")
        b.click("#atmo-add")
        b.click(".frame-pick .fp")
        b.wait("document.querySelector('[data-testid=atmo-board] .board-frames img')")
        b.type_into("#dir-note", "Fictional test direction: slow, tactile, coastal.")

        # Save, reload, persistence (K8)
        b.click("#save-draft")
        b.wait("document.querySelector('[data-testid=saved]')")
        api = self.c.call("GET", self.cbase())[1]
        draft = next(d for d in api["directions"] if d["status"] == "draft")
        ch = draft["choices"]
        self.assertEqual(ch["typography"]["headline"]["weight"], 700)
        self.assertNotEqual(ch["typography"]["headline"]["family"], "Iowan Old Style")
        self.assertEqual(ch["colour"]["background"], "#2E3B44")
        self.assertEqual(ch["colour"]["sources"]["accent"]["link"]["ref"], s9["ref"])
        self.assertEqual(ch["composition"]["layout"], "centre")
        self.assertEqual(ch["rhythm"]["pattern"], "accelerating")
        self.assertEqual(ch["transitions"]["preferred"], ["dissolve"])
        self.assertEqual(ch["atmosphere"]["words"], ["unhurried"])
        self.assertIn(R["shots"][2]["ref"], [l["ref"] for l in draft["evidence_links"]])
        self.reload("document.querySelector('[data-dir-status=draft]') && document.querySelector('.stage-head') && document.querySelector('.stage-head').textContent.length > 0")
        self.assertEqual(b.eval("document.querySelector('.stage-head').textContent"), "Shoreline glazes, made slowly")
        self.assertEqual(b.eval("document.querySelector('#preview-stage').style.backgroundColor"), "rgb(46, 59, 68)")
        self.assertEqual(self.c.call("GET", self.cbase())[1]["directions"], api["directions"])

        # K13: a stale save shows the reason and keeps the founder's edits
        self.tab("typography", "document.querySelector('#ty-headline-text')")
        b.type_into("#ty-headline-text", "Unsaved edit kept on the page")
        cur = next(d for d in self.c.call("GET", self.cbase())[1]["directions"] if d["status"] == "draft")
        self.assertEqual(self.c.call("PUT", f"{self.cbase()}/directions/{cur['id']}", {"revision": cur["revision"], "choices": cur["choices"], "note": cur["note"], "evidence_links": cur["evidence_links"]})[0], 200)
        b.click("#save-draft")
        b.wait("document.querySelector('.cs-msg .error')")
        self.assertIn("Not saved", b.eval("document.querySelector('.cs-msg .error').textContent"))
        self.assertTrue(b.eval("!!document.querySelector('[data-testid=unsaved]')"))
        self.assertEqual(b.eval("document.querySelector('#ty-headline-text').value"), "Unsaved edit kept on the page")
        self.reload("document.querySelector('[data-dir-status=draft]')")

        # Approve (K9 in the UI) and see it on the creative partner page (K14)
        b.wait("!document.querySelector('#approve-direction').disabled")
        b.click("#approve-direction")
        b.wait("document.querySelector('[data-testid=approval-preview][data-state=ready]')")  # F4-D.4 I4: Confirm is bound to the loaded approval preview
        b.click("#dialog-confirm")
        b.wait("document.querySelector('[data-dir-status=approved]')")
        b.click("[data-cap=partner]")
        self.go(f"#/partner?brand={A}&project={pA}")
        b.wait("document.querySelector('[data-testid=direction-summary]')")
        ev_links = b.eval("[...document.querySelectorAll('[data-testid=direction-evidence] [data-link-ref]')].map(e => e.dataset.linkRef)")
        self.assertIn(R["shots"][2]["ref"], ev_links)
        self.assertIn("Approved direction", b.eval("document.querySelector('[data-testid=flow]').textContent"))
        self.check_measurements()
        type(self).summary = {"visible_changes": self.changes, "k6_checked": self.k6}

    def test_b_promotion_dialog_needs_explicit_approval(self):
        b = self.br
        brand0 = self.c.call("GET", f"/api/brands/{self.A}")[1]
        self.go(f"#/consult?brand={self.A}&project={self.pA}")
        b.wait("document.querySelector('#promote')")
        b.click("#promote")
        b.wait("document.querySelector('#promote-submit')")
        b.click("[data-item=palette]")
        b.click("#promote-submit")
        b.wait("document.querySelector('.cw-dialog .error')")
        self.assertEqual(self.c.call("GET", f"/api/brands/{self.A}")[1], brand0)  # nothing changed without the tick
        b.click("#promote-confirm")
        b.click("#promote-submit")
        b.wait("!document.querySelector('.cw-dialog')")
        brand1 = self.c.call("GET", f"/api/brands/{self.A}")[1]
        self.assertEqual(brand1["version"], brand0["version"] + 1)
        self.assertGreater(len(brand1["palette"]), len(brand0["palette"]))
        self.assertEqual(brand1["typography"], brand0["typography"])

    def test_c_unplayable_codec_and_failed_frame_are_disclosed(self):
        b = self.br
        self.go(f"#/brand/{self.A}/project/{self.pA2}/asset/{self.mp4v_asset}")
        b.wait("document.querySelector('[data-testid=playback-unsupported]') && !document.querySelector('[data-testid=playback-unsupported]').hidden", timeout=15)
        txt = b.eval("document.querySelector('[data-testid=playback-unsupported]').textContent")
        self.assertIn("cannot play this file", txt)
        self.assertIn("mpeg4", txt)
        self.assertIn("measurements and the extracted frames are unaffected", txt)
        self.assertEqual(b.eval("document.querySelector('[data-testid=full-decode-state]').dataset.state"), "verified")
        self.assertIn("Not a full decode", b.eval("document.querySelector('[data-testid=ingest-state]').textContent"))
        # the app-wide handler replaces an image that fails to load (injected missing frame URL)
        b.eval(f"""document.querySelector('main').append(Object.assign(document.createElement('img'),
                 {{src: '/api/brands/{self.A}/projects/{self.pA2}/assets/{self.mp4v_asset}/jobs/jb_0000000000000000/frames/f000001.jpg'}}))""")
        b.wait("document.querySelector('[data-testid=img-failed]')")

    def test_d_storage_view(self):
        b = self.br
        b.click("#storage-link")
        b.wait("document.querySelector('[data-testid=storage-total]')")
        # W1.5 contract change: per-reference rows are shown for the active workspace only.
        s = self.c.call("GET", "/api/storage?workspace=" + b.eval("document.body.dataset.workspace"))[1]
        self.assertEqual(b.eval("document.querySelectorAll('[data-storage-asset]').length"),
                         sum(len(p["assets"]) for br in s["brands"] for p in br["projects"]))
        self.assertIn("Nothing is deleted automatically", b.eval("document.querySelector('[data-testid=no-delete]').textContent"))

    def test_e_no_page_errors_and_heap_bounded(self):
        heap = self.br.eval("performance.memory ? performance.memory.usedJSHeapSize : null")
        type(self).heap = heap
        if heap is not None:
            self.assertLess(heap, 50 << 20)
        errors = [e for e in self.br.events if e.get("method") == "Runtime.exceptionThrown"]
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

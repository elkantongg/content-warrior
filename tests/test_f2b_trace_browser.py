"""CW-PARALLEL-GROUNDING-TRACE-VIEW-01 GT1-GT12 (docs/F2B_GROUNDING_TRACE_ACCEPTANCE.md) in headless Chrome.

The full-page case uses the real server, the TEST FIXTURE structured runtime (NOT AI) and the actual producer (cw/grounding.py
check_reply / premises via conversations.py). The other cases call groundingLine in the page with synthetic, fictional records
shaped like that producer's output (isolated renderer checks, not full-page evidence). Display only.
AUTHORED, NOT RUN (source-only task; 0 executions). Expected values are predictions until a run is recorded.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f3e import F3eBase  # noqa: E402
from test_f3i import f31  # noqa: E402
from test_f3i_browser import _Page  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402


def flag(i, typ="S1", cls="factual", spec=None, label="stated as fact, not in your records", text=None):
    spec = spec or f"£{i + 1}"
    return {"unit": i, "class": cls, "type": typ, "specific": spec, "label": label, "text": text or f"It costs {spec} (fictional)."}


def G(flags=(), count=None, units=None, assumptions=(), **kw):
    flags = list(flags)
    return {"version": "f2b-1", "units": units if units is not None else max([f.get("unit", 0) for f in flags if isinstance(f, dict)
                                                                              and isinstance(f.get("unit"), int)] + [0]) + 5,
            "flags": flags, "flag_count": len(flags) if count is None else count, "assumptions": list(assumptions), **kw}


def M(g, **kw):
    return {"role": "assistant", "assistance": "discuss", "status": "ok", "reply_state": None, "text": "A fictional reply.",
            "grounding": g, **kw}


def legacy(g):
    """The pre-task R8 summary text for a well-formed check (copied from groundingLine at main 92b59e4)."""
    n = g.get("flag_count") or 0
    shown = [f"“{f['specific']}” — {f['label']}" for f in (g.get("flags") or [])[:5]]
    if not n:
        return "Grounding check (fixed rules, not AI): no unrecorded specifics found. This does not verify the reply."
    return (f"Grounding check (fixed rules, not AI; a flag is not a verdict): {n} specific{'' if n == 1 else 's'} not found in your "
            f"records or messages: {'; '.join(shown)}{f'; and {n - 5} more' if n > 5 else ''}.")


class _Render:
    def setup_page(self):
        self.js("window.__calls = 0; const f0 = window.fetch; window.fetch = (...a) => { window.__calls++; return f0(...a); };")

    def render(self, m):
        """Renders groundingLine(m) off-page with every <details> open; returns a DOM summary (or null)."""
        return self.js(f"""(() => {{
          let n;
          try {{ n = groundingLine({json.dumps(m)}); }} catch (e) {{ return {{ threw: String(e) }}; }}
          if (!n) return null;
          document.body.append(n);
          const q = s => n.querySelector(s) || (n.matches(s) ? n : null);
          const closed = q('[data-testid=grounding-trace-partial]') || q('[data-testid=premise-trace-partial]');
          const warnVisible = !!closed && closed.offsetParent !== null;
          n.querySelectorAll('details').forEach(x => {{ x.open = true; }});
          const line = q('[data-testid=msg-grounding]'), tr = q('[data-testid=grounding-trace]'), pt = q('[data-testid=premise-trace]');
          const out = {{ threw: null, text: n.textContent, warnVisible,
            line: line ? line.textContent : null, flags: line ? line.dataset.flags || null : null,
            lineTrace: line ? line.dataset.trace || null : null, state: line ? line.dataset.state || null : null,
            trace: tr ? tr.dataset.trace : null, traceSummary: tr ? tr.querySelector('summary').textContent : null,
            rows: [...n.querySelectorAll('[data-flag-index]')].map(x => [x.dataset.row, x.dataset.type || null, x.dataset.unit || null, x.textContent]),
            assumptions: [...n.querySelectorAll('[data-assumption-index]')].map(x => [x.dataset.row, x.textContent]),
            premises: (q('[data-testid=msg-premises]') || {{}}).textContent || null,
            premiseTrace: pt ? pt.dataset.trace : null,
            premiseRows: [...n.querySelectorAll('[data-premise-index]')].map(x => [x.dataset.status, x.dataset.row, x.textContent]),
            holdNote: (q('[data-testid=grounding-hold-note]') || {{}}).textContent || null,
            checkedPart: !!q('[data-testid=grounding-checked-part]'),
            coverage: (q('[data-testid=grounding-checked-part]') || {{dataset: {{}}}}).dataset.coverage || null,
            recordedTotal: line ? (line.dataset.recordedTotal === undefined ? null : line.dataset.recordedTotal) : null,
            warn: (q('[data-testid=grounding-trace-partial]') || q('[data-testid=premise-trace-partial]') || {{}}).textContent || null,
            warnCount: n.querySelectorAll('[data-testid=grounding-trace-partial]').length,
            html: n.innerHTML,
            active: n.querySelectorAll('script, img, iframe, button, a, form, input, select, textarea').length }};
          n.remove(); return out; }})()""")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class FixtureTrace(_Page, _Render, F3eBase, unittest.TestCase):
    """Actual producer through the real server, TEST FIXTURE structured runtime (NOT AI)."""

    def setUp(self):
        super().setUp()
        br = type(self).br = Browser(width=1400, height=1000)
        self.addCleanup(br.close)
        self.b = self.ws()
        self.p = self.proj(self.b)
        self.cid = self.conv(self.b, self.p)

    def test_gt1_gt3_gt9_producer_full_page(self):
        prices = ", ".join(f"£{k}" for k in range(1, 61))
        self.queue(f31(f"The fictional price list is {prices}. We assume parking is free. Imagine a sunrise opening shot.", [], []))
        self.say(self.cid, "Write about our Lantern Room tasting for the reel (fictional).", self.b)
        self.show(self.b, self.p, self.cid)
        self.setup_page()
        d = self.js("""(() => { const el = document.querySelector('[data-testid=msg-grounding]'), tr = document.querySelector('[data-testid=grounding-trace]');
          tr.open = true; return { flags: el.dataset.flags, trace: el.dataset.trace, text: el.textContent,
            summary: tr.querySelector('summary').textContent, rows: tr.querySelectorAll('[data-flag-index]').length,
            ok: tr.querySelectorAll('[data-flag-index][data-row=ok]').length, assume: tr.querySelectorAll('[data-assumption-index]').length,
            assumeOk: tr.querySelectorAll('[data-assumption-index][data-row=ok]').length,
            premises: (document.querySelector('[data-testid=msg-premises]') || {}).textContent || null,
            ptrace: !!document.querySelector('[data-testid=premise-trace]') }; })()""")
        # Predictions: 60 distinct S1 prices (> cap 50), 50 stored; one assumption unit; premise "Lantern Room" not in records.
        self.assertGreaterEqual(int(d["flags"]), 60, d)
        self.assertEqual(d["trace"], "limited", d)
        self.assertEqual(d["rows"], 50, d)
        self.assertEqual(d["ok"], 50, d)
        self.assertIn("only the first 50 are stored", d["summary"])
        self.assertIn("; and ", d["text"])
        self.assertGreaterEqual(d["assume"], 1, d)
        self.assertEqual(d["assumeOk"], d["assume"], d)  # GA10: assumption rows asserted separately from flag rows
        self.assertTrue(d["ptrace"], d)
        self.assertEqual(self.js("window.__calls"), 0)


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class RendererTrace(_Page, _Render, F3eBase, unittest.TestCase):
    """Isolated groundingLine calls with fictional producer-shaped records (not full-page evidence)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.br = Browser(width=1400, height=1000)

    @classmethod
    def tearDownClass(cls):
        cls.br.close()
        super().tearDownClass()

    def setUp(self):
        super().setUp()
        b = self.ws()
        p = self.proj(b)
        cid = self.conv(b, p)
        self.queue(f31("A fictional reply.", [], []))
        self.say(cid, "Draft a caption (fictional).", b)
        self.show(b, p, cid)
        self.setup_page()

    def test_gt1_legacy_summary_and_selectors(self):
        for g in (G([flag(0)]), G([flag(i) for i in range(3)]), G([flag(i) for i in range(8)]), G([])):
            r = self.render(M(g))
            self.assertIsNone(r["threw"])
            self.assertEqual(r["line"], legacy(g))
            self.assertEqual(r["flags"], str(g["flag_count"]))
            self.assertEqual(r["lineTrace"], "complete")
        self.assertEqual(self.render(M(None))["state"], "not_checked")

    def test_gt2_every_stored_row_in_order(self):
        fl = [flag(0, "S5", "creative", "Mira Okafor", "detail inside a creative idea, not a recorded fact"),
              flag(1, "T", "factual", "1/50", "shutter is not 180 degrees for 24 fps (fictional)"),
              flag(2, "S7", "factual", "lantern", "about something your request names but your records do not describe")] + \
             [flag(i) for i in range(3, 9)]
        r = self.render(M(G(fl)))
        self.assertEqual(len(r["rows"]), 9)
        self.assertEqual([x[1] for x in r["rows"][:3]], ["S5", "T", "S7"])
        self.assertTrue(all(x[0] == "ok" for x in r["rows"]))
        self.assertIn("Excerpt of the checked text", r["rows"][0][3])
        self.assertIn("not verified", r["rows"][0][3])
        self.assertIn("“£9”", r["rows"][8][3])  # beyond the first five
        self.assertEqual(r["active"], 0)

    def test_gt3_cap_vs_mismatch(self):
        r = self.render(M(G([flag(i) for i in range(50)], count=73)))
        self.assertEqual((r["trace"], r["flags"], len(r["rows"])), ("limited", "73", 50))
        self.assertIn("the other 23 are not available", r["traceSummary"])
        for g in (G([flag(i) for i in range(4)], count=9), G([flag(i) for i in range(6)], count=2), G([flag(i) for i in range(49)], count=80)):
            r = self.render(M(g))
            self.assertEqual(r["trace"], "partial")
            self.assertIn("does not match", r["text"])
            self.assertTrue(r["warnVisible"])

    def test_gt4_no_fake_zero(self):
        for g in ({"version": "f2b-1", "units": 3, "flags": [], "assumptions": []},
                  G([], count="0"), G([], count=-1), G([], count=1.5),
                  {"version": "f2b-1", "units": 3, "flag_count": 0, "assumptions": []},
                  {"version": "f2b-1", "units": 3, "flags": "none", "flag_count": 0, "assumptions": []}):
            r = self.render(M(g))
            self.assertIsNone(r["threw"])
            self.assertNotIn("no unrecorded specifics", r["text"])
            self.assertEqual(r["trace"], "partial")
            self.assertTrue(r["warnVisible"])
        self.assertEqual(self.render(M(G([], count="0")))["flags"], "unknown")

    def test_gt5_unknown_and_invalid_rows(self):
        bad = [flag(0, typ="S9"), flag(1, cls="opinion"), {**flag(2), "unit": -1}, {**flag(3), "unit": 99}, {**flag(4), "unit": 1.5},
               {**flag(5), "specific": {"toString": 1}}, None, "row", {**flag(6), "type": {"valueOf": 1}}]
        r = self.render(M(G(bad, units=10)))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["trace"], "partial")
        self.assertTrue(r["warnVisible"])
        self.assertEqual(len(r["rows"]), len(bad))
        self.assertTrue(all(x[0] in ("partial", "unreadable") for x in r["rows"]))
        self.assertIn("unknown “S9”", r["rows"][0][3])
        self.assertNotIn("[object Object]", r["text"])
        r = self.render(M({**G([flag(0)]), "version": "f9-9"}))
        self.assertEqual(r["trace"], "partial")
        for g in ("text", [1, 2], 7):
            self.assertEqual(self.render(M(g))["trace"], "partial")

    def test_gt6_assumptions(self):
        r = self.render(M(G([], assumptions=[{"unit": 0, "text": "We assume the café opens at 7 (fictional)."}])))
        self.assertEqual(len(r["assumptions"]), 1)
        self.assertIn("Not counted as flags; not approved facts", r["text"])
        r = self.render(M(G([], assumptions=[{"unit": i, "text": f"assume {i}"} for i in range(20)], units=25)))
        self.assertIn("more may exist", r["text"])
        r = self.render(M(G([flag(0)], assumptions=[None, {"unit": "x", "text": "assume"}])))
        self.assertEqual(r["trace"], "partial")
        self.assertEqual(r["lineTrace"], "partial")
        g = G([flag(0)])
        del g["assumptions"]
        self.assertEqual(self.render(M(g))["trace"], "partial")

    def test_gt7_holds_and_guards(self):
        g = G([flag(0, spec="£4,000 SECRET-SPEC", text="Discarded content (fictional).")])
        r = self.render(M(g, hold={"state": "discarded"}))
        self.assertEqual(r["state"], "discarded")
        self.assertNotIn("SECRET-SPEC", r["text"])
        self.assertNotIn("Discarded content", r["text"])
        for st, word in (("held", "hold"), ("placeholder", "placeholder")):
            r = self.render(M(g, hold={"state": st}))
            self.assertIn(word, r["holdNote"])
            self.assertEqual(len(r["rows"]), 1)
        for m in (M(g, assistance="propose"), M(g, status="failed"), M(g, status="not_sent"),
                  M(g, reply_state="invalid_schema"), M(g, reply_state="envelope_broken")):
            self.assertIsNone(self.render(m))

    def test_gt8_checked_part(self):
        self.assertTrue(self.render(M(G([]), text="x" * (64 * 1024 + 1)))["checkedPart"])
        self.assertFalse(self.render(M(G([]), text="x" * 100))["checkedPart"])

    def test_gt9_user_premises(self):
        U = lambda g: {"role": "user", "assistance": "discuss", "status": "stored", "text": "Fictional.", "grounding": g}  # noqa: E731
        ps = [{"phrase": "our Lantern Room", "head": "lantern", "status": "not in records"},
              {"phrase": "my Harbour menu", "head": "harbour", "status": "details given by you"}]
        r = self.render(U({"version": "f2b-1", "premises": ps}))
        self.assertEqual(r["premises"], "Grounding check (fixed rules, not AI): your records do not describe “our Lantern Room”. "
                                        "Add it under Workspace facts, or give the details in your message.")
        self.assertEqual([x[0] for x in r["premiseRows"]], ["not in records", "details given by you"])
        self.assertIn("this message only; not a recorded fact, not verified", r["premiseRows"][1][2])
        self.assertEqual(r["premiseTrace"], "complete")
        self.assertIsNone(self.render(U(None)))
        self.assertIsNone(self.render(U({"version": "f2b-1", "premises": []})))
        for g in ({"version": "f2b-1"}, {"version": "f2b-1", "premises": "x"}, "text"):
            r = self.render(U(g))
            self.assertTrue(r["warnVisible"], g)
        r = self.render(U({"version": "f2b-1", "premises": [*ps, {"phrase": "our Pier", "status": "cleared"}, None]}))
        self.assertEqual(r["premiseTrace"], "partial")
        self.assertEqual([x[1] for x in r["premiseRows"]][2:], ["partial", "partial"])
        self.assertIn("unknown “cleared”", r["text"])

    def test_gt10_escaping_and_no_controls(self):
        evil = '<img src=x onerror="window.__pwn=1"><script>window.__pwn=1</script>'
        r = self.render(M(G([flag(0, spec=evil, text=evil, label=evil)], assumptions=[{"unit": 1, "text": evil}])))
        self.assertEqual(r["active"], 0)
        self.assertIn("&lt;img", r["html"])
        self.assertIsNone(self.js("window.__pwn || null"))
        self.assertEqual(self.js("window.__calls"), 0)


    # --- Amendment 1 (CW-PARALLEL-GROUNDING-TRACE-VIEW-02, GA1-GA10); authored, 0 executed ---
    def test_ga2_nonarray_flags_numeric_zero(self):
        for g in ({"version": "f2b-1", "units": 3, "flag_count": 0, "assumptions": []},
                  {"version": "f2b-1", "units": 3, "flags": {"0": 1}, "flag_count": 0, "assumptions": []}):
            r = self.render(M(g))
            self.assertEqual((r["flags"], r["lineTrace"], r["recordedTotal"]), ("unknown", "partial", "0"))
            self.assertNotIn("no unrecorded specifics", r["text"])
            self.assertIn("recorded total 0 (not confirmed)", r["traceSummary"])
        r = self.render(M(G([flag(i) for i in range(4)], count=9)))
        self.assertEqual(r["flags"], "unknown")

    def test_ga3_malformed_falsy_check(self):
        for g in (False, 0, "", []):
            r = self.render(M(g))
            self.assertIsNone(r["threw"])
            self.assertNotEqual(r["state"], "not_checked", g)
            self.assertEqual((r["lineTrace"], r["flags"]), ("partial", "unknown"))
            self.assertIn("check unreadable", r["warn"])
        r = self.render(M(None))
        self.assertEqual(r["state"], "not_checked")
        m = M(None)
        del m["grounding"]
        self.assertEqual(self.render(m)["state"], "not_checked")

    def test_ga1_ga5_units_and_single_warning(self):
        g = G([flag(0), flag(1)])
        del g["units"]
        r = self.render(M(g))
        self.assertEqual(r["lineTrace"], "partial")
        self.assertTrue(all(x[0] == "partial" and x[2] is None for x in r["rows"]))
        self.assertIn("stored index 0; attribution uncertain", r["rows"][0][3])
        r = self.render(M(G([{**flag(0), "unit": 7}], units=3)))
        self.assertIn("unit unknown (invalid stored index)", r["rows"][0][3])
        # assumption-only partial: one warning, flags well formed
        r = self.render(M(G([flag(0)], assumptions=[{"unit": 2}])))
        self.assertEqual((r["lineTrace"], r["flags"], r["warnCount"]), ("partial", "unknown", 1))
        self.assertIn("assumption row", r["warn"])
        # both partial: flag mismatch and assumption problem in the same visible warning
        r = self.render(M(G([flag(0)], count=4, assumptions="x")))
        self.assertEqual(r["warnCount"], 1)
        self.assertIn("does not match", r["warn"])
        self.assertIn("assumptions unreadable", r["warn"])
        self.assertTrue(r["warnVisible"])

    def test_ga4_cap_violations_and_legitimate_cap(self):
        r = self.render(M(G([flag(i) for i in range(53)], count=53, units=60)))
        self.assertEqual((r["lineTrace"], r["flags"], len(r["rows"])), ("partial", "unknown", 50))
        self.assertIn("more than the producer stores (50)", r["warn"])
        self.assertIn("3 stored rows beyond the producer limit not shown", r["traceSummary"])
        r = self.render(M(G([], units=30, assumptions=[{"unit": i, "text": f"assume {i}"} for i in range(22)])))
        self.assertEqual(r["lineTrace"], "partial")
        self.assertEqual(len(r["assumptions"]), 20)
        self.assertIn("2 further stored rows beyond the producer limit not shown", r["text"])
        r = self.render(M(G([flag(i) for i in range(50)], count=51)))
        self.assertEqual((r["trace"], r["flags"]), ("limited", "51"))

    def test_ga6_overlap_and_duplicate_assumptions(self):
        r = self.render(M(G([flag(0, spec="£1"), flag(0, spec="£2"), flag(1)])))
        self.assertEqual(r["lineTrace"], "complete")  # several flags on one unit are valid
        r = self.render(M(G([flag(0), flag(1)], assumptions=[{"unit": 1, "text": "We assume (fictional)."}])))
        self.assertEqual(r["lineTrace"], "partial")
        self.assertEqual([x[0] for x in r["rows"]], ["ok", "contradictory"])
        self.assertEqual(r["assumptions"][0][0], "contradictory")
        self.assertIn("has both a flag and an assumption", r["warn"])
        r = self.render(M(G([], assumptions=[{"unit": 2, "text": "a"}, {"unit": 2, "text": "b"}])))
        self.assertIn("more than one assumption on stored index 2", r["warn"])
        self.assertEqual([x[0] for x in r["assumptions"]], ["contradictory", "contradictory"])

    def test_ga7_discarded_without_valid_check_and_guards(self):
        for g in (None, False, "x", G([flag(0, spec="SECRET-SPEC")])):
            r = self.render(M(g, hold={"state": "discarded"}))
            self.assertEqual(r["state"], "discarded")
            self.assertNotIn("SECRET-SPEC", r["text"])
            self.assertEqual(r["rows"], [])
        self.assertIn("No stored check is shown", self.render(M(None, hold={"state": "discarded"}))["text"])
        for m in (M(None, reply_state="invalid_schema"), M(G([flag(0)]), role="system"), M(G([flag(0)]), status="refused")):
            self.assertIsNone(self.render(m))

    def test_ga8_unicode_boundary(self):
        astral = "\U0001F600"
        self.assertFalse(self.render(M(G([]), text=astral * (64 * 1024)))["checkedPart"])  # 65,536 code points, 131,072 UTF-16 units
        r = self.render(M(G([]), text=astral * (64 * 1024 + 1)))
        self.assertEqual(r["coverage"], "prefix")
        self.assertIn("65,536 characters", r["text"])
        self.assertNotIn("KiB", r["text"])
        self.assertEqual(self.render(M(G([]), text=None))["coverage"], "unknown")

    def test_ga9_premise_head_version(self):
        U = lambda g: {"role": "user", "assistance": "discuss", "status": "stored", "text": "Fictional.", "grounding": g}  # noqa: E731
        ok = {"phrase": "our Lantern Room", "head": "lantern", "status": "not in records"}
        r = self.render(U({"version": "f2b-1", "premises": [{"phrase": "our Lantern Room", "status": "not in records"}]}))
        self.assertIsNone(r["premises"])
        self.assertEqual(r["premiseTrace"], "partial")
        self.assertIn("head missing", r["text"])
        for v in ({"version": "f0-0"}, {}):
            r = self.render(U({**v, "premises": [ok]}))
            self.assertIsNone(r["premises"])  # no ordinary advice from untrusted rows
            self.assertEqual(r["premiseTrace"], "untrusted")
            self.assertIn("untrusted historical data", r["text"])
        for g in (False, 0, "", []):
            self.assertTrue(self.render(U(g))["warnVisible"], g)
        self.assertIsNone(self.render(U({"version": "f2b-1", "premises": []})))
        self.assertIsNotNone(self.render(U({"version": "f0-0", "premises": []})))
        self.assertEqual(self.js("window.__calls"), 0)


if __name__ == "__main__":
    unittest.main()

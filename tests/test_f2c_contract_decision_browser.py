"""CW-PARALLEL-CONTRACT-DECISION-INSPECTION-01 C1-C10 (docs/F2C_CONTRACT_DECISION_ACCEPTANCE.md) in headless Chrome.

One real fictional conversation (TEST FIXTURE, NOT AI) goes through the actual f3-1 producer; the remaining cases call
contractBlock in the page with synthetic, fictional contract records shaped like cw/reasoning.py, cw/holds.py and
cw/conversations.py output. Display only. AUTHORED, NOT RUN (source-only task).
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


def F(i, **kw):
    return {"type": "unsourced_fact", "text": f"Fictional claim {i}", "why": f"fictional reason {i}", **kw}


def cap(key, status, target=None, deliverable=None, code="", reason="a shot list", **kw):
    return {"key": key, "target": target, "reason": reason, "deliverable": deliverable, "status": status, "code": code, **kw}


def msg(con, **kw):
    return {"role": "assistant", "status": "ok", "grounding": {"contract": con}, **kw}


def f3(flags=(), caps=(), **kw):
    fl = list(flags)
    return {"version": "f3-1", "status": "valid", "errors": [], "needs": [], "claims": [], "specialists": [], "flags": fl,
            "flag_count": len(fl), "notes": [], "capabilities": list(caps), "deliverables": [], **kw}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class ContractDecisions(_Page, F3eBase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        br = type(self).br = Browser(width=1400, height=1000)
        self.addCleanup(br.close)
        self.b = self.ws()
        self.p = self.proj(self.b)
        self.cid = self.conv(self.b, self.p)
        caps = [{"key": "plan:shot_list", "target": None, "reason_from_user_words": "shot list", "deliverable": None},
                {"key": "fictional:not_a_capability", "target": None, "reason_from_user_words": "shot list", "deliverable": None},
                {"key": "plan:shot_list", "target": None, "reason_from_user_words": "shot list", "deliverable": None}]
        self.queue(f31("A fictional reply.", [], [], caps, level="options"))
        self.say(self.cid, "Give me options for a shot list.", self.b)
        self.show(self.b, self.p, self.cid)
        self.js("window.__calls = 0; const f0 = window.fetch; window.fetch = (...a) => { window.__calls++; return f0(...a); };")

    def render(self, m):
        """Renders contractBlock(m) off-page, opens every <details>, returns a DOM summary (or null)."""
        return self.js(f"""(() => {{
          let n;
          try {{ n = contractBlock({json.dumps(m)}); }} catch (e) {{ return {{ threw: String(e) }}; }}
          if (!n) return null;
          document.body.append(n); n.querySelectorAll('details').forEach(x => {{ x.open = true; }});
          const q = s => n.querySelector(s);
          const out = {{ threw: null, contract: n.dataset.contract, flags: n.dataset.flags, text: n.textContent,
            line: (q('[data-testid=msg-contract-line]') || {{}}).textContent || null,
            panel: q('[data-testid=msg-contract-flags]') ? q('[data-testid=msg-contract-flags]').dataset.evidence : null,
            count: q('[data-testid=contract-flag-count]') ? q('[data-testid=contract-flag-count]').dataset.count : null,
            panelRows: [...n.querySelectorAll('[data-testid=msg-contract-flags] li')].map(x => [x.dataset.flag, x.textContent]),
            dec: q('[data-testid=msg-contract-decisions]') ? q('[data-testid=msg-contract-decisions]').dataset.evidence : null,
            rows: [...n.querySelectorAll('[data-testid=contract-decision]')].map(x => ({{ i: x.dataset.index, s: x.dataset.status,
              dup: x.dataset.duplicate || null, t: x.textContent }})),
            spec: q('[data-testid=msg-contract-specialists]') ? q('[data-testid=msg-contract-specialists]').dataset.evidence : null,
            specRows: [...n.querySelectorAll('[data-testid=contract-specialist]')].map(x => [x.dataset.status, x.textContent]),
            unusable: (q('[data-testid=contract-decisions-unusable]') || {{}}).textContent || null,
            active: n.querySelectorAll('script, img, iframe, button, a, form, input').length }};
          n.remove(); return out; }})()""")

    def test_c4_real_producer_message(self):
        """C4/C1 against the actual f3-1 producer: original order, exact codes, duplicates kept separate."""
        self.js("document.querySelectorAll('[data-testid=msg-contract] details').forEach(x => { x.open = true; })")
        rows = self.js("[...document.querySelectorAll('[data-testid=contract-decision]')].map(x => [x.dataset.status, x.dataset.duplicate || '', x.textContent])")
        self.assertEqual(len(rows), 3, rows)
        self.assertIn(rows[0][0], ("offered", "needs_first"))
        self.assertIn("plan:shot_list", rows[0][2])
        self.assertEqual(rows[1][0], "dropped")
        self.assertIn("(unknown_key)", rows[1][2])
        self.assertEqual(rows[2][0], "dropped")
        self.assertIn("(duplicate)", rows[2][2])
        self.assertEqual([r[1] for r in rows], ["true", "", "true"])
        self.assertIn("not current eligibility or approval", self.text("msg-contract-decisions"))
        self.assertIn("no flag does not mean verified", self.text("msg-contract-line"))
        flags = self.js("[...document.querySelectorAll('[data-testid=msg-contract-flags] li')].map(x => x.dataset.flag)")
        self.assertEqual(flags.count("capability_dropped"), 2, flags)
        self.assertEqual(self.js("document.querySelector('[data-testid=msg-contract-flags]').dataset.evidence"), "all")
        self.assertEqual(self.js("window.__calls"), 0)

    def test_c1_c2_more_than_five_flags_full_inspection(self):
        fl = [F(i) for i in range(1, 8)] + [{"type": "premise_undeclared", "text": "d1 / p2", "why": "deliverable uses a premise it does not declare",
                                             "deliverable": "d1", "premise": "p2"},
                                            {"type": "capability_dropped", "text": "plan:x: y", "why": "you excluded or declined it",
                                             "code": "restricted_exclusion", "sources": ["code", "model"]}, F(10, claim=0)]
        r = self.render(msg(f3(fl)))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["flags"], "10")
        self.assertIn(": 10 flags: unsourced fact — fictional reason 1;", r["line"])
        self.assertTrue(r["line"].endswith("; and 5 more"))
        self.assertEqual(r["panel"], "all")
        self.assertEqual(len(r["panelRows"]), 10)
        self.assertIn("deliverable d1 · premise p2", r["panelRows"][7][1])
        self.assertIn("code restricted_exclusion · found by code and model", r["panelRows"][8][1])
        self.assertIn("claim 1", r["panelRows"][9][1])
        self.assertIsNone(r["count"])

    def test_c2_c3_zero_vs_missing_vs_malformed(self):
        self.assertEqual(self.render(msg(f3()))["panel"], "none")
        r = self.render(msg(f3(flag_count=3)))
        self.assertEqual((r["panel"], r["count"]), ("partial", "3"))
        self.assertIn("3 not available", r["text"])
        self.assertNotIn("No flags stored", r["text"])
        con = f3([F(1)]); del con["flag_count"]
        r = self.render(msg(con))
        self.assertEqual((r["panel"], r["count"]), ("partial", "unrecorded"))
        r = self.render(msg(f3([F(1), None, "x", {"type": 5, "text": "t", "why": "w"}], flag_count=4)))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["panel"], "partial")
        self.assertEqual([x[0] for x in r["panelRows"]], ["unsourced_fact", "unreadable", "unreadable", "unreadable"])
        self.assertIn("unreadable flag", r["line"])
        r = self.render(msg(f3() | {"flags": "oops"}))
        self.assertIsNone(r["threw"])
        self.assertEqual((r["panel"], r["flags"]), ("unavailable", "0"))

    def test_c4_c5_decisions_mixed_duplicate_unknown_malformed(self):
        caps = [cap("plan:shot_list", "offered", max_ai_state="proposed"),
                cap("plan:shot_list", "needs_first", needs=["brief", "upstream:plan:script"]),
                cap("plan:shot_list", "offered", target="scene-2"),
                cap("plan:shot_list", "dropped", code="outside_requested_scope", sources=["code"]),
                cap("office:editing", "dropped", code="held_deliverable", deliverable="d1"),
                cap("office:sound", "dropped", code="fictional_new_code"),
                cap("office:sound", "dropped"),
                cap("plan:x", "approved"),
                {"key": 7, "status": "offered", "reason": "r"}, None]
        r = self.render(msg(f3(caps=caps)))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["dec"], "partial")
        self.assertEqual([x["s"] for x in r["rows"]], ["offered", "needs_first", "offered", "dropped", "dropped", "dropped", "dropped",
                                                      "unrecognised", "unreadable", "unreadable"])
        self.assertEqual([x["i"] for x in r["rows"]], [str(i) for i in range(10)])
        t = [x["t"] for x in r["rows"]]
        self.assertIn("highest AI state allowed: proposed", t[0])
        self.assertIn("needs first: brief, upstream:plan:script", t[1])
        self.assertIn("target scene-2", t[2])
        self.assertIn("outside what you asked to change (outside_requested_scope) · restriction found by code", t[3])
        self.assertIn("deliverable d1", t[4]); self.assertIn("it cites a held deliverable (held_deliverable)", t[4])
        self.assertIn("reason: (fictional_new_code)", t[5])
        self.assertIn("reason: not recorded", t[6])
        self.assertIn("not an offer", t[7]); self.assertNotIn("offered", t[7].split("·")[0])
        self.assertEqual([x["dup"] for x in r["rows"][:4]], ["true", "true", None, "true"])
        self.assertEqual(r["active"], 0)
        self.assertEqual(self.render(msg(f3(caps=[])))["dec"], "none")
        self.assertEqual(self.render(msg(f3() | {"capabilities": {"a": 1}}))["dec"], "unavailable")

    def test_c6_legacy_f2c1_specialists(self):
        con = {"version": "f2c-1", "status": "valid", "errors": [], "needs": [], "claims": [], "flags": [], "flag_count": 0, "notes": [],
               "specialists": [{"key": "script", "reason": "rewrite the script", "status": "suggested", "why": ""},
                               {"key": "sound", "reason": "music", "status": "dropped", "why": "negated in your words"},
                               {"key": "editing", "reason": "cut", "status": "dropped", "why": "you excluded or declined it",
                                "code": "restricted_exclusion", "sources": ["code"]}, {"key": 1}]}
        r = self.render(msg(con))
        self.assertIsNone(r["dec"])
        self.assertEqual(r["spec"], "partial")
        self.assertEqual([x[0] for x in r["specRows"]], ["suggested", "dropped", "dropped", "unreadable"])
        self.assertIn("AI specialist suggestions not offered: sound (negated in your words), editing (you excluded or declined it)", r["text"])
        self.assertIn("older contract format", r["text"])
        self.assertNotIn("needs something first", r["text"])
        self.assertIsNone(self.render(msg(f3(caps=[cap("plan:a", "offered")])))["spec"])

    def test_c7_refused_invalid_absent_unreadable(self):
        r = self.render(msg({"status": "refused", "errors": ["plan:a targets d9, which is locked"], "flags": [], "code": "locked_target"}))
        self.assertIn("reply refused — plan:a targets d9, which is locked", r["text"])
        self.assertEqual((r["dec"], r["panel"], r["spec"]), (None, None, None))
        r = self.render(msg({"status": "refused", "errors": None, "flags": []}))
        self.assertIsNone(r["threw"]); self.assertIn("no reason recorded", r["text"])
        r = self.render(msg({"status": "invalid", "errors": 3, "flags": [], "capabilities": [cap("plan:a", "offered")],
                             "bridge_note": "unbound plain text", "binding": "none"}))
        self.assertIsNone(r["threw"])
        self.assertIn("Structured reply invalid (no reason recorded)", r["text"])
        self.assertEqual((r["dec"], r["rows"]), (None, []))
        self.assertIn("Bridge: unbound plain text", r["text"])
        self.assertIn("Not a structured reply", self.render(msg({"status": "absent", "flags": []}))["text"])
        self.assertIsNone(self.render(msg(f3(caps=[cap("plan:a", "offered")]), reply_state="invalid_schema")))
        self.assertIsNone(self.render(msg(f3(caps=[cap("plan:a", "offered")]), reply_state="envelope_broken")))

    def test_c8_held_discarded_not_actionable(self):
        for hold, extra, word in (({"state": "held"}, {}, "held"), ({"state": "discarded"}, {}, "discarded"), (None, {"actionable": False}, "not actionable")):
            m = msg(f3(caps=[cap("plan:a", "offered")], **extra), **({"hold": hold} if hold else {}))
            r = self.render(m)
            self.assertIn(word, r["unusable"])
            self.assertIn("nothing recorded here is usable", r["unusable"])
        self.assertIsNone(self.render(msg(f3(caps=[cap("plan:a", "offered")]), hold={"state": "resolved"}))["unusable"])

    def test_c9_c10_escaping_and_no_network(self):
        evil = "<img src=x onerror=window.__pwn=1><script>window.__pwn=1</script>"
        caps = [cap(evil, "dropped", code=evil, target=evil, deliverable=evil, reason=evil, needs=[evil], sources=[evil])]
        con = f3([{"type": evil, "text": evil, "why": evil, "code": evil, "sources": [evil]}], caps, notes=[evil], needs=[evil],
                 claims=[{"text": evil, "kind": evil, "source": evil, "check": evil}])
        before = self.db().execute("SELECT count(*) FROM messages").fetchone()[0]
        r = self.render(msg(con))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["active"], 0)
        self.assertIn("<script>", r["text"])
        self.assertIsNone(self.js("window.__pwn || null"))
        self.assertEqual(self.js("window.__calls"), 0)
        self.assertEqual(self.db().execute("SELECT count(*) FROM messages").fetchone()[0], before)


if __name__ == "__main__":
    unittest.main()

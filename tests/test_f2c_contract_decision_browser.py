"""CW-PARALLEL-CONTRACT-DECISION-INSPECTION-01 C1-C10 and -02 A1-A9 (docs/F2C_CONTRACT_DECISION_ACCEPTANCE.md) in headless Chrome.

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
            lineEv: q('[data-testid=msg-contract-line]') ? q('[data-testid=msg-contract-line]').dataset.evidence : null,
            amb: q('[data-testid=msg-contract-decisions]') ? (q('[data-testid=msg-contract-decisions]').dataset.ambiguous || null) : null,
            flagPartial: [...n.querySelectorAll('[data-testid=msg-contract-flags] li')].map(x => x.dataset.partial || null),
            claimKinds: [...n.querySelectorAll('[data-testid=msg-claims] li')].map(x => [x.dataset.kind, x.textContent]),
            ids: [...n.querySelectorAll('[data-testid]')].map(x => x.dataset.testid),
            panel: q('[data-testid=msg-contract-flags]') ? q('[data-testid=msg-contract-flags]').dataset.evidence : null,
            count: q('[data-testid=contract-flag-count]') ? q('[data-testid=contract-flag-count]').dataset.count : null,
            panelRows: [...n.querySelectorAll('[data-testid=msg-contract-flags] li')].map(x => [x.dataset.flag, x.textContent]),
            dec: q('[data-testid=msg-contract-decisions]') ? q('[data-testid=msg-contract-decisions]').dataset.evidence : null,
            rows: [...n.querySelectorAll('[data-testid=contract-decision]')].map(x => ({{ i: x.dataset.index, s: x.dataset.status,
              dup: x.dataset.duplicate || null, amb: x.dataset.ambiguous || null, p: x.dataset.partial || null, t: x.textContent }})),
            specPartial: [...n.querySelectorAll('[data-testid=contract-specialist]')].map(x => x.dataset.partial || null),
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
        self.assertEqual((r["panel"], r["flags"]), ("unavailable", "unavailable"))  # -02 A2: no numeric zero for unreadable flags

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
        self.assertIn("reason: not recognised (fictional_new_code)", t[5])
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

    # ---- CW-PARALLEL-CONTRACT-DECISION-INSPECTION-02, amendment A1-A9 (authored, not run) ----
    def test_a1_a2_headline_never_reports_clean_zero(self):
        r = self.render(msg(f3()))  # genuine zero: K11 unchanged
        self.assertEqual((r["flags"], r["panel"], r["lineEv"]), ("0", "none", "none"))
        self.assertTrue(r["line"].endswith("): 0 flags."), r["line"])
        r = self.render(msg(f3([F(1), F(2)])))
        self.assertEqual((r["flags"], r["panel"]), ("2", "all"))
        self.assertNotIn("not a clean result", r["line"])
        for con, cnt in ((f3(flag_count=3), "3"), (f3() | {"flag_count": "3"}, "invalid"), (f3() | {"flag_count": -1}, "invalid"),
                         (f3() | {"flag_count": 1.5}, "invalid"), ({k: v for k, v in f3().items() if k != "flag_count"}, "unrecorded")):
            r = self.render(msg(con))
            self.assertIsNone(r["threw"])
            self.assertEqual((r["flags"], r["panel"], r["lineEv"], r["count"]), ("partial", "partial", "partial", cnt), con)
            self.assertNotIn("0 flags.", r["line"])
            self.assertIn("This is not a clean result.", r["line"])
            self.assertNotIn("No flags stored", r["text"])
        r = self.render(msg(f3([F(1)], flag_count=4)))
        self.assertEqual(r["flags"], "partial")
        self.assertIn("stored flag count is 4 but 1 is listed", r["line"])
        for bad in (None, "x", {"a": 1}):
            r = self.render(msg(f3() | {"flags": bad}))
            self.assertEqual((r["flags"], r["panel"], r["lineEv"]), ("unavailable", "unavailable", "unavailable"))
            self.assertIn("flags not available", r["line"])

    def test_a3_flag_with_unreadable_details(self):
        r = self.render(msg(f3([F(1, code=5, claim="x", sources=["code", 2]), F(2, unit=3, deliverable="d1")])))
        self.assertIsNone(r["threw"])
        self.assertEqual((r["panel"], r["flags"]), ("partial", "partial"))
        self.assertEqual(r["flagPartial"], ["true", None])
        self.assertIn("unreadable stored details not shown: code, sources, claim", r["panelRows"][0][1])
        self.assertNotIn("claim x", r["panelRows"][0][1])
        self.assertIn("unit 3 · deliverable d1", r["panelRows"][1][1])

    def test_a4_missing_vs_empty_and_notices_everywhere(self):
        held = {"hold": {"state": "held"}}
        con = f3(); del con["capabilities"]
        r = self.render(msg(con, **held))
        self.assertEqual(r["dec"], "unavailable"); self.assertIn("not recorded", r["text"])
        self.assertIn("not current eligibility or approval", r["text"]); self.assertIn("held", r["unusable"])
        r = self.render(msg(f3() | {"capabilities": "x"}, **held))
        self.assertEqual(r["dec"], "unavailable"); self.assertIn("stored record unreadable", r["text"]); self.assertIn("held", r["unusable"])
        r = self.render(msg(f3(caps=[]), hold={"state": "discarded"}))
        self.assertEqual(r["dec"], "none"); self.assertIn("discarded", r["unusable"])
        r = self.render(msg(f3(caps=[None], actionable=False)))
        self.assertEqual((r["dec"], [x["s"] for x in r["rows"]]), ("partial", ["unreadable"]))
        self.assertIn("not actionable", r["unusable"]); self.assertIn("not current eligibility or approval", r["text"])
        r = self.render(msg(f3(caps=[cap("plan:a", "offered", needs=[], max_ai_state="proposed")]) | {"version": "f9-9"}, **held))
        self.assertEqual((r["dec"], r["spec"], r["rows"]), (None, None, []))
        self.assertIn("contract version not recognised", r["text"]); self.assertIn("not current eligibility or approval", r["text"])
        self.assertIn("held", r["unusable"]); self.assertNotIn("plan:a", r["text"])
        con = {"version": "f2c-1", "status": "valid", "errors": [], "needs": [], "claims": [], "flags": [], "flag_count": 0, "notes": []}
        r = self.render(msg(con, **held))
        self.assertEqual(r["spec"], "unavailable"); self.assertIn("held", r["unusable"])
        self.assertEqual(self.render(msg(con | {"specialists": []}))["spec"], "none")
        for st in ({"status": "refused", "errors": ["x"], "flags": [], "capabilities": [cap("plan:a", "offered")]},
                   {"status": "invalid", "errors": ["x"], "flags": [], "capabilities": [cap("plan:a", "offered")]}):
            r = self.render(msg(st, **held))
            self.assertIn("held", r["unusable"]); self.assertEqual((r["dec"], r["rows"]), (None, [])); self.assertNotIn("plan:a", r["text"])

    def test_a5_producer_shapes_and_contradictions(self):
        good = [cap("plan:a", "offered", needs=[], max_ai_state="proposed"),
                cap("plan:b", "needs_first", needs=["brief"], max_ai_state="proposed"),
                cap("fictional:x", "dropped", code="unknown_key", needs=[]),
                {k: v for k, v in cap("plan:c", "dropped", code="consultation_only", sources=["code"]).items()},
                cap("plan:d", "dropped", code="held_deliverable", deliverable="d1", max_ai_state="proposed")]
        r = self.render(msg(f3(caps=good)))
        self.assertEqual((r["dec"], [x["p"] for x in r["rows"]]), ("all", [None] * 5))
        bad = [cap("plan:a", "offered", needs=["brief"], max_ai_state="proposed"),
               cap("plan:b", "needs_first", needs=[], max_ai_state="proposed"),
               cap("plan:c", "offered", code="duplicate", needs=[], max_ai_state="proposed"),
               cap("plan:d", "dropped", needs=[]),
               cap("plan:e", "dropped", code="unknown_key", needs=["brief"]),
               {k: v for k, v in cap("plan:f", "dropped", code="unknown_key", needs=[]).items() if k != "target"},
               cap("plan:g", "dropped", code="unknown_key", target=5, needs="brief"),
               cap("plan:h", "offered", needs=[], max_ai_state=3),
               cap("plan:i", "offered", needs=[], max_ai_state="proposed", sources=["code"]),
               cap("plan:j", "offered", needs=[]),
               cap("plan:k", "dropped", code="fictional_new_code", needs=[]),
               cap("plan:l", "dropped", code=7, needs=[])]
        r = self.render(msg(f3(caps=bad)))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["dec"], "partial")
        self.assertEqual([x["p"] for x in r["rows"]], ["true"] * len(bad))
        t = [x["t"] for x in r["rows"]]
        for i, want in enumerate(("offered but lists needs", "needs something first but lists no needs", "offered but has code duplicate",
                                  "reason not recorded", "not offered but lists needs", "target not recorded", "target unreadable",
                                  "highest AI state unreadable", "offered but has restriction sources", "highest AI state not recorded",
                                  "code fictional_new_code not recognised", "code unreadable")):
            self.assertIn("incomplete or contradictory record:", t[i]); self.assertIn(want, t[i])
        self.assertIn("needs unreadable", t[6])
        self.assertIn("reason: not recognised (fictional_new_code)", t[10])
        self.assertNotIn("you excluded", t[3])  # no invented reason
        self.assertEqual(r["active"], 0)

    def test_a6_duplicates_ambiguous_not_coalesced(self):
        caps = [cap("plan:a", "offered", needs=[], max_ai_state="proposed"), cap("plan:a", "dropped", code="duplicate", needs=[]),
                cap("plan:a", "offered", target="scene-2", needs=[], max_ai_state="proposed")]
        r = self.render(msg(f3(caps=caps)))
        self.assertEqual((r["dec"], r["amb"]), ("all", "true"))
        self.assertEqual([x["amb"] for x in r["rows"]], ["true", "true", None])
        self.assertIn("which one an offer refers to is not determined here", r["rows"][0]["t"])
        self.assertIsNone(self.render(msg(f3(caps=caps[2:])))["amb"])

    def test_a7_legacy_specialist_contradictions(self):
        con = {"version": "f2c-1", "status": "valid", "errors": [], "needs": [], "claims": [], "flags": [], "flag_count": 0, "notes": [],
               "specialists": [{"key": "script", "reason": "r", "status": "suggested", "why": ""},
                               {"key": "sound", "reason": "r", "status": "suggested", "why": "negated in your words"},
                               {"key": "edit", "reason": "r", "status": "dropped", "why": ""},
                               {"key": "grade", "reason": "r", "status": "dropped", "why": "w", "code": 3, "sources": []},
                               {"key": "mix", "reason": "r", "status": "approved", "why": ""}]}
        r = self.render(msg(con))
        self.assertIsNone(r["threw"])
        self.assertEqual(r["spec"], "partial")
        self.assertEqual(r["specPartial"], [None, "true", "true", "true", "true"])
        self.assertEqual([x[0] for x in r["specRows"]], ["suggested", "suggested", "dropped", "dropped", "unrecognised"])
        self.assertIn("suggested but has a drop reason", r["specRows"][1][1])
        self.assertIn("reason not recorded", r["specRows"][2][1])
        self.assertIn("code unreadable", r["specRows"][3][1]); self.assertIn("restriction sources unreadable", r["specRows"][3][1])

    def test_a8_claims_needs_notes_kept_visible(self):
        claims = [{"text": "t1", "kind": "creative", "source": None, "check": "listed"},
                  {"text": "t2", "kind": ["workspace_fact"], "source": None, "check": "listed"},
                  {"text": "t3", "kind": "constructor", "source": None, "check": "listed"},
                  {"text": 4, "kind": "creative", "source": None, "check": "listed"}, None]
        r = self.render(msg(f3(claims=claims, needs=["Which glaze?", 5, None], notes=["n1", {"x": 1}])))
        self.assertIsNone(r["threw"])
        self.assertEqual([k for k, _ in r["claimKinds"]], ["creative", "unreadable", "constructor", "unreadable", "unreadable"])
        self.assertIn("unrecognised kind", r["claimKinds"][2][1]); self.assertNotIn("recorded fact", r["text"])
        self.assertIn("Claims declared by the reply (5; 3 unreadable)", r["text"])
        self.assertIn("Which glaze?", r["text"]); self.assertIn("2 unreadable questions (not shown)", r["text"])
        self.assertIn("Note: n1; 1 unreadable note (not shown)", r["text"])
        r = self.render(msg(f3(claims={"a": 1}, needs="q", notes=3)))
        self.assertIsNone(r["threw"])
        for tid in ("msg-claims-unavailable", "msg-needs-unavailable", "msg-contract-notes-unavailable"):
            self.assertIn(tid, r["ids"])
        r = self.render(msg(f3()))  # genuine empty lists stay silent (K11 unchanged)
        for tid in ("msg-claims", "msg-needs", "msg-claims-unavailable", "msg-needs-unavailable", "msg-contract-notes-unavailable"):
            self.assertNotIn(tid, r["ids"])


if __name__ == "__main__":
    unittest.main()

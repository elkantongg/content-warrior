"""CW-PARALLEL-DELIVERABLE-EVIDENCE-VIEW-01 E1-E10 (docs/F3I_DELIVERABLE_EVIDENCE_ACCEPTANCE.md) in headless Chrome.

The page is loaded once through a real fictional conversation (TEST FIXTURE, NOT AI); the view helpers are then called in the
page with synthetic, fictional message objects shaped like cw/provenance.py and cw/conversations.py output. Display only.
AUTHORED, NOT RUN (source-only task).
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

LABELS = {"user_statement": "u", "computed_value": "c", "creative_suggestion": "creative idea", "assumption": "an assumption",
          "external_unverified": "e", "model_assertion": "m", "question": "q", "undeclared": "not declared"}


def flag(i):
    return {"specific": f"Fictional detail {i}", "label": f"rule {i}"}


def msg(deliverables, units=None, total=None, checks=None, hold=None, statements=True):
    m = {"role": "assistant", "status": "ok", "grounding": {"contract": {"status": "valid", "deliverables": deliverables}}}
    if checks is not None:
        m["grounding"]["deliverable_checks"] = checks
    if statements:
        units = units or []
        m["statements"] = {"units": units, "total": len(units) if total is None else total, "labels": LABELS,
                           "reply": {"total": 0, "undeclared": 0}, "counts": {}, "note": "n"}
    if hold:
        m["hold"] = hold
    return m


def D(i, title="Same title", text="Same fictional text."):
    return {"id": i, "kind": "copy", "title": title, "text": text, "depends_on": []}


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class DeliverableEvidence(_Page, F3eBase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        br = type(self).br = Browser(width=1400, height=1000)
        self.addCleanup(br.close)
        b = self.ws()
        p = self.proj(b)
        cid = self.conv(b, p)
        self.queue(f31("A fictional reply.", [], [D("d1")], level="draft"))
        self.say(cid, "Draft a caption for this.", b)
        self.show(b, p, cid)
        self.js("window.__calls = 0; const f0 = window.fetch; window.fetch = (...a) => { window.__calls++; return f0(...a); };")

    def render(self, m):
        """Renders deliverablesBlock(m) off-page and opens every <details>; returns a summary of the DOM."""
        return self.js(f"""(() => {{
          const n = deliverablesBlock({json.dumps(m)});
          if (!n) return null;
          document.body.append(n); n.querySelectorAll('details').forEach(x => {{ x.open = true; }});
          const cards = [...n.querySelectorAll('[data-deliverable]')].map(a => ({{
            id: a.dataset.deliverable, text: a.innerText,
            ev: (a.querySelector('[data-testid=deliverable-evidence]') || {{dataset: {{}}}}).dataset.evidence || null,
            origins: [...a.querySelectorAll('[data-unit-origin]')].map(x => x.dataset.unitOrigin),
            check: (a.querySelector('[data-testid=deliverable-check]') || {{dataset: {{}}}}).dataset.check || null,
            flagsAll: [...a.querySelectorAll('[data-testid=deliverable-flags-all] li')].map(x => x.textContent),
            summary: (a.querySelector('[data-testid=deliverable-flags]') || {{}}).textContent || null,
            hold: (a.querySelector('[data-testid=deliverable-hold]') || {{}}).textContent || null }}));
          const un = n.querySelector('[data-testid=deliverable-unassigned]');
          const out = {{ cards, unassigned: un ? {{reply: un.dataset.reply, other: un.dataset.other}} : null,
                         scripts: n.querySelectorAll('script, img, iframe').length, buttons: n.querySelectorAll('button, form, a').length }};
          n.remove(); return out; }})()""")

    def test_e1_e3_exact_id_grouping_overlapping_text(self):
        u = [{"part": "reply", "text": "Hi.", "origin": "undeclared"},
             {"part": "d1", "text": "Same fictional text.", "origin": "assumption"},
             {"part": "d2", "text": "Same fictional text.", "origin": "creative_suggestion"},
             {"part": "d2", "text": "Extra.", "origin": "undeclared"},
             {"part": "d9", "text": "Stray.", "origin": "undeclared"}]
        r = self.render(msg([D("d1"), D("d2")], u, checks=[]))
        c = {x["id"]: x for x in r["cards"]}
        self.assertEqual(c["d1"]["origins"], ["assumption"])
        self.assertEqual(c["d2"]["origins"], ["creative_suggestion", "undeclared"])
        self.assertEqual(r["unassigned"], {"reply": "1", "other": "1"})
        self.assertIn("not verified", c["d2"]["text"])

    def test_e2_unknown_origin_not_counted_as_known(self):
        r = self.render(msg([D("d1")], [{"part": "d1", "text": "X.", "origin": "verified_fact"}]))
        self.assertEqual(r["cards"][0]["origins"], ["unrecognised"])
        self.assertNotIn("verified fact", r["cards"][0]["text"])

    def test_e4_missing_partial_and_empty(self):
        self.assertEqual(self.render(msg([D("d1")], statements=False))["cards"][0]["ev"], "unavailable")
        r = self.render(msg([D("d1")], [{"part": "reply", "text": "A.", "origin": "undeclared"}], total=250))
        self.assertEqual(r["cards"][0]["ev"], "partial")
        self.assertIn("may have more", r["cards"][0]["text"])
        r = self.render(msg([D("d1")], [{"part": "reply", "text": "A.", "origin": "undeclared"}]))
        self.assertEqual(r["cards"][0]["ev"], "available")
        self.assertIn("none recorded for this draft", r["cards"][0]["text"])

    def test_e5_duplicate_and_malformed_ids_ambiguous_text_kept(self):
        u = [{"part": "d1", "text": "A.", "origin": "assumption"}]
        r = self.render(msg([D("d1", text="First draft."), D("d1", text="Second draft."), D("x7", text="Third draft.")], u,
                            checks=[{"id": "d1", "flags": [flag(1)], "flag_count": 1}]))
        self.assertEqual([x["ev"] for x in r["cards"]], ["ambiguous"] * 3)
        self.assertEqual([x["origins"] for x in r["cards"]], [[], [], []])
        for t in ("First draft.", "Second draft.", "Third draft."):
            self.assertTrue(any(t in x["text"] for x in r["cards"]))
        self.assertEqual(r["unassigned"]["other"], "1")

    def test_e6_more_than_five_flags_inspectable(self):
        fl = [flag(i) for i in range(8)]
        r = self.render(msg([D("d1")], [], checks=[{"id": "d1", "flags": fl, "flag_count": 60}]))
        c = r["cards"][0]
        self.assertTrue(c["summary"].startswith("8 details to check (fixed rules; a flag is not a verdict): "))
        self.assertNotIn("Fictional detail 5", c["summary"])  # summary unchanged: first five
        self.assertEqual(c["flagsAll"], [f"“Fictional detail {i}” — rule {i}" for i in range(8)])
        self.assertIn("52 more were found but not stored", c["text"])

    def test_e7_no_flags_vs_missing_vs_duplicate_check(self):
        self.assertEqual(self.render(msg([D("d1")], [], checks=[{"id": "d1", "flags": [], "flag_count": 0}]))["cards"][0]["check"], "none")
        self.assertEqual(self.render(msg([D("d1")], []))["cards"][0]["check"], "unavailable")
        dup = [{"id": "d1", "flags": [], "flag_count": 0}, {"id": "d1", "flags": [flag(1)], "flag_count": 1}]
        self.assertEqual(self.render(msg([D("d1")], [], checks=dup))["cards"][0]["check"], "ambiguous")

    def test_e8_hold_context(self):
        base = {"premises": [{"hold_id": "ph1", "id": "p1", "phrase": "Fictional Hall", "state": "held"}], "flags": []}
        r = self.render(msg([D("d1"), D("d2")], [], hold={**base, "state": "held", "whole_reply": False,
                                                          "deliverables": [{"id": "d2", "title": "t", "depends_on": ["p1"]}]}))
        c = {x["id"]: x for x in r["cards"]}
        self.assertIn("declares p1", c["d2"]["hold"])
        self.assertIn("hold notice still applies", c["d1"]["hold"])
        for x in r["cards"]:
            self.assertIn("Not approved", x["hold"])
            self.assertNotIn("eligible", x["hold"].lower())
        r = self.render(msg([D("d1")], [], hold={**base, "state": "placeholder", "whole_reply": True, "deliverables": []}))
        self.assertIn("whole reply is a placeholder draft", r["cards"][0]["hold"])
        self.assertIsNone(self.render(msg([D("d1")], [], hold={**base, "state": "discarded", "whole_reply": True, "deliverables": []})))
        r = self.render(msg([D("d1")], [], hold={**base, "state": "clear", "whole_reply": True, "deliverables": []}))
        self.assertIsNone(r["cards"][0]["hold"])

    def test_e9_e10_escaping_no_fetch_no_controls(self):
        evil = "<img src=x onerror=alert(1)><script>x()</script>"
        r = self.render(msg([D("d1", title=evil)], [{"part": "d1", "text": evil, "origin": "undeclared"}],
                            checks=[{"id": "d1", "flags": [{"specific": evil, "label": evil}], "flag_count": 1}]))
        self.assertEqual(r["scripts"], 0)
        self.assertEqual(r["buttons"], 0)
        self.assertIn("<script>", r["cards"][0]["text"])
        self.assertEqual(self.js("window.__calls"), 0)

    def test_e9_live_reply_keeps_i15_selectors(self):
        self.assertTrue(self.js("!!document.querySelector('[data-testid=msg-deliverables] [data-deliverable=d1]')"))
        self.assertIn("AI draft, not approved, not saved to any record", self.text("msg-deliverables"))
        self.assertTrue(self.js("!!document.querySelector('[data-testid=msg-deliverables] [data-testid=deliverable-evidence]')"))


if __name__ == "__main__":
    unittest.main()

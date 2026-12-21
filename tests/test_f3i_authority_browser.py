"""CW-PARALLEL-CURRENT-AUTHORITY-VIEW-01 V1-V12 (docs/F3I_CURRENT_AUTHORITY_ACCEPTANCE.md) in headless Chrome.

Full-page cases use the real server and the actual producers (cw/eligibility.py view, runtime.py status, provenance.py records_now)
with the TEST FIXTURE runtime or the existing local stub (NOT AI). The remaining cases call eligibilityLine / runtimeBox /
recordsPanel in the page with synthetic, fictional records shaped like that producer output. Display only.
AUTHORED, NOT RUN (source-only task; 0 executions).
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import CHROME  # noqa: E402
from test_f3e import F3eBase  # noqa: E402
from test_f3i import GateBase, f31  # noqa: E402
from test_f3i_browser import _Page  # noqa: E402

if Path(CHROME).exists():
    from cdp import Browser  # noqa: E402

ROUTES = ["conversation", "retry", "more_context", "proposal", "specialist_run"]
NS = "; nothing was sent"


def ok(code="development_only", reason="development only, not qualified"):
    return {"allowed": True, "code": code, "reason": reason}


def no(code, reason):
    return {"allowed": False, "code": code, "reason": reason + NS}


def E(state="independently_qualified", qual=None, routes=None, avail=None, **kw):
    text = {"unconfigured": "no AI runtime is authorised", "unavailable": "the runtime is not available",
            "configured_unqualified": "configured, not qualified", "public_screening_rejected": "rejected by independent review",
            "development_only": "development only, not qualified",
            "independently_qualified": "independently qualified for the listed work"}
    q = qual or state
    return {"state": state, "text": text.get(state, "?"), "qualification": q, "qualification_text": text.get(q, "?"),
            "availability": avail or {"state": "not_checked", "detail": ""}, "record": {"model": "fictional-model", "evidence": "SECRET-RECORD"},
            "config_fingerprint": "f" * 64, "routes": routes if routes is not None else {r: ok(state, text.get(state, "?")) for r in ROUTES},
            "note": "Fixed rules and recorded decisions, not AI.", **kw}


class _Render:
    def setup_page(self):
        self.js("window.__calls = 0; const f0 = window.fetch; window.fetch = (...a) => { window.__calls++; return f0(...a); };")

    def render(self, fn, arg):
        """Renders fn(arg) off-page, opens every <details>, returns a DOM summary (or null)."""
        return self.js(f"""(() => {{
          let n;
          try {{ n = {fn}({json.dumps(arg)}); }} catch (e) {{ return {{ threw: String(e) }}; }}
          if (!n) return null;
          document.body.append(n); n.querySelectorAll('details').forEach(x => {{ x.open = true; }});
          const q = s => n.querySelector(s);
          const el = q('[data-testid=runtime-eligibility]') || (n.dataset.testid === 'runtime-eligibility' ? n : null);
          const out = {{ threw: null, text: n.textContent, ev: n.dataset.evidence || null,
            line: el ? el.textContent : null, state: el ? el.dataset.state : null, qual: el ? el.dataset.qualification : null,
            lineEv: el ? el.dataset.evidence : null,
            routes: Object.fromEntries([...n.querySelectorAll('[data-route]')].map(x => [x.dataset.route, [x.dataset.allowed, x.textContent]])),
            avail: q('[data-testid=runtime-availability]') ? q('[data-testid=runtime-availability]').dataset.availability : null,
            qualLine: (q('[data-testid=runtime-qualification]') || {{}}).textContent || null,
            limits: (q('[data-testid=conv-limits]') || {{}}).textContent || null,
            plans: [...n.querySelectorAll('li')].map(x => [x.dataset.planStatus || null, x.dataset.locked || null, x.dataset.partial || null,
              x.dataset.planUnreadable || null, x.dataset.playUnreadable || null, x.textContent]),
            html: n.innerHTML,
            active: n.querySelectorAll('script, img, iframe, button, a, form, input, select, textarea').length }};
          n.remove(); return out; }})()""")


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class FixtureAuthority(_Page, _Render, F3eBase, unittest.TestCase):
    """Actual producers with the TEST FIXTURE runtime (development_only; every route allowed by decide())."""

    def setUp(self):
        super().setUp()
        br = type(self).br = Browser(width=1400, height=1000)
        self.addCleanup(br.close)
        self.b = self.ws()
        self.p = self.proj(self.b)
        self.cid = self.conv(self.b, self.p)
        self.queue(f31("A fictional reply.", [], [], level="draft"))
        self.say(self.cid, "Draft a caption for this.", self.b)
        self.show(self.b, self.p, self.cid)
        self.setup_page()

    def test_v1_v4_fixture_full_page(self):
        q = "document.querySelector('[data-testid=runtime-eligibility]').dataset"
        self.assertEqual((self.js(q + ".state"), self.js(q + ".qualification"), self.js(q + ".evidence")),
                         ("development_only", "development_only", "all"))
        self.assertIn("Proposals and specialist runs: allowed", self.text("runtime-eligibility"))
        self.js("document.querySelector('[data-testid=runtime-routes]').open = true")
        routes = self.js("Object.fromEntries([...document.querySelectorAll('[data-route]')].map(x => [x.dataset.route, x.dataset.allowed]))")
        self.assertEqual(routes, {r: "true" for r in ROUTES})
        self.assertIn("not qualified, not live", self.text("runtime-qualification"))
        self.assertIn(self.js("document.querySelector('[data-testid=runtime-availability]').dataset.availability"), ("not_checked", "answered"))
        self.assertIn("not a qualification", self.text("runtime-availability"))
        self.assertIn("test fixture · not ai", self.js("document.querySelector('[data-testid=conv-runtime]').innerText.toLowerCase()"))
        self.assertNotIn("undefined", self.text("conv-limits"))
        self.assertEqual(self.js("window.__calls"), 0)

    def test_v1_v7_records_full_page(self):
        self.assertEqual(self.js("document.querySelector('[data-testid=records-now] [data-plan-status]').dataset.planStatus"), "draft")
        self.assertIn("these records are right", self.text("records-now"))
        self.assertIn("not refreshed", self.text("records-snapshot"))
        self.assertEqual(self.js("document.querySelector('[data-testid=records-now]').dataset.evidence"), "all")
        self.assertEqual(self.js("window.__calls"), 0)

    def test_v2_v3_proposal_vs_specialist_both_directions(self):
        base = {r: ok("independently_qualified", "independently qualified for the listed work") for r in ROUTES}
        for allowed, denied in (("proposal", "specialist_run"), ("specialist_run", "proposal")):
            rt = dict(base, **{denied: no("not_qualified", "fictional-model is not qualified for this kind of work")})
            r = self.render("eligibilityLine", E(routes=rt))
            self.assertIsNone(r["threw"])
            self.assertNotIn("Proposals and specialist runs", r["line"])
            self.assertIn("Proposals: " + ("allowed" if allowed == "proposal" else "off (fictional-model is not qualified"), r["line"])
            self.assertIn("Specialist runs: " + ("allowed" if allowed == "specialist_run" else "off (fictional-model is not qualified"), r["line"])
            self.assertEqual(r["routes"][allowed][0], "true")
            self.assertEqual(r["routes"][denied][0], "false")
            self.assertIn("(code not_qualified)", r["routes"][denied][1])
            self.assertEqual(r["ev"], "all")
        same_allowed_diff_reason = dict(base, specialist_run=ok("independently_qualified", "another fictional reason"))
        self.assertNotIn("Proposals and specialist runs", self.render("eligibilityLine", E(routes=same_allowed_diff_reason))["line"])

    def test_v3_retry_more_context_independent(self):
        rt = {r: ok() for r in ROUTES}
        rt["retry"] = no("unavailable", "the environment variable FICTIONAL_KEY is not set")
        r = self.render("eligibilityLine", E("development_only", routes=rt))
        self.assertIn("Discussion: allowed, unverified", r["line"])
        self.assertIn("Retry of a reply: off (the environment variable FICTIONAL_KEY is not set)", r["line"])
        self.assertNotIn("Reply with more context:", r["line"])  # same decision as discussion
        self.assertEqual(r["routes"]["more_context"][0], "true")
        rt["more_context"] = {"allowed": "yes", "code": "x", "reason": "fictional"}
        r = self.render("eligibilityLine", E("development_only", routes=rt))
        self.assertEqual(r["routes"]["more_context"][0], "unknown")
        self.assertIn("Reply with more context: unknown", r["line"])
        self.assertEqual(r["ev"], "partial")

    def test_v4_v5_six_states_and_availability(self):
        for st in ("unconfigured", "unavailable", "configured_unqualified", "public_screening_rejected", "development_only",
                   "independently_qualified"):
            qual = "configured_unqualified" if st == "unavailable" else st
            r = self.render("eligibilityLine", E(st, qual=qual))
            self.assertIsNone(r["threw"], st)
            self.assertEqual((r["state"], r["qual"]), (st, qual))
            self.assertEqual(len(r["routes"]), 5)
            if st == "unconfigured":
                self.assertNotIn("Discussion:", r["line"])
            if qual == "development_only":
                self.assertIn("not qualified, not live", r["qualLine"])
            self.assertNotIn("SECRET-RECORD", r["text"])
            self.assertNotIn("f" * 64, r["text"])
        for av, want in (({"state": "not_checked", "detail": ""}, "not checked"),
                         ({"state": "answered", "detail": "", "at": "2026-12-21T00:00:00Z"}, "not a qualification"),
                         ({"state": "failed", "detail": "fictional timeout", "at": "2026-12-21T00:00:00Z"}, "the last request failed (fictional timeout)"),
                         ({"state": "unavailable", "detail": "FICTIONAL_KEY is not set"}, "unavailable at the last check")):
            r = self.render("eligibilityLine", E("configured_unqualified", avail=av))
            self.assertEqual(r["avail"], av["state"])
            self.assertIn(want, r["text"])
            self.assertNotIn("successful", r["text"].replace("not a successful call", ""))
        r = self.render("eligibilityLine", E(avail={"state": "online"}))
        self.assertEqual((r["avail"], r["ev"]), ("unknown", "partial"))

    def test_v2_v5_missing_and_malformed(self):
        rt = {r: ok() for r in ROUTES}
        del rt["specialist_run"]
        rt["proposal"] = {"allowed": True, "code": "x"}  # no reason
        r = self.render("eligibilityLine", E("development_only", routes=rt))
        self.assertEqual(r["routes"]["specialist_run"][0], "unknown")
        self.assertIn("no decision was returned", r["routes"]["specialist_run"][1])
        self.assertEqual(r["routes"]["proposal"][0], "unknown")
        self.assertIn("Proposals: unknown", r["line"])
        self.assertEqual(r["ev"], "partial")
        for bad in ({"state": "fictional_state", "text": "x", "routes": {r: ok() for r in ROUTES}},
                    {"state": "development_only", "text": "x", "qualification": "nope", "routes": {r: ok() for r in ROUTES}}):
            r = self.render("eligibilityLine", bad)
            self.assertIsNone(r["threw"])
            self.assertEqual(r["ev"], "partial")
            self.assertIn("unknown", r["text"])
            self.assertNotIn("undefined", r["text"])
        r = self.render("eligibilityLine", E(routes="all allowed"))
        self.assertEqual(r["ev"], "unavailable")
        self.assertEqual(set(v[0] for v in r["routes"].values()), {"unknown"})
        self.assertNotIn("allowed, unverified", r["line"])
        for nonobj in ("x", 7, [1]):
            r = self.render("eligibilityLine", nonobj)
            self.assertIsNone(r["threw"])
            self.assertEqual(r["lineEv"], "unavailable")
            self.assertEqual(r["routes"], {})
        self.assertIsNone(self.render("eligibilityLine", None))
        rt = {r: ok() for r in ROUTES}
        rt["fictional_extra"] = ok()
        r = self.render("eligibilityLine", E("development_only", routes=rt))
        self.assertIn("1 unrecognised route entry not shown", r["text"])
        self.assertEqual(r["ev"], "partial")

    def test_v6_limits_and_runtime_box(self):
        R = {"mode": "integrated", "label": "fictional · model", "detail": "Local model", "limits": {"timeout_s": "slow", "retries": 1},
             "cost": None, "eligibility": E()}
        r = self.render("runtimeBox", R)
        self.assertIsNone(r["threw"])
        self.assertIn("time per reply not recorded", r["limits"])
        self.assertIn("output tokens not recorded", r["limits"])
        self.assertIn("1 retries", r["limits"])
        self.assertIn("Cost not recorded.", r["limits"])
        self.assertNotIn("undefined", r["text"])
        self.assertNotIn("SECRET-RECORD", r["text"])
        r = self.render("runtimeBox", None)
        self.assertIsNone(r["threw"])
        self.assertEqual(r["ev"], "unavailable")

    def test_v7_v8_plans(self):
        rec = lambda plans, play=("Script: drafted — fictional",): {"plans": plans, "state_of_play": list(play), "note": "fictional note"}  # noqa: E731
        good = {"id": "p1", "number": 2, "status": "draft", "revision": 3, "items": 5, "locked_items": 2}
        r = self.render("recordsPanel", rec([good]))
        self.assertEqual(r["ev"], "all")
        self.assertEqual(r["plans"][0][:3], ["draft", "2", None])
        self.assertIn("Plan 2: draft, revision 3, 2 of 5 items locked", r["text"])
        self.assertIn("not refreshed", r["text"])
        r = self.render("recordsPanel", rec([]))
        self.assertIn("No draft or approved plan.", r["text"])
        self.assertEqual(r["ev"], "all")
        for plans in (None, "x", {"number": 1}):
            r = self.render("recordsPanel", rec(plans))
            self.assertNotIn("No draft or approved plan.", r["text"])
            self.assertIn("Plan records unavailable", r["text"])
            self.assertEqual(r["ev"], "partial")
        r = self.render("recordsPanel", rec(["junk", {"number": "2"}, dict(good, locked_items=9), dict(good, number=4, status="archived"),
                                             dict(good, number=5, locked_items=1.5)]))
        self.assertEqual(r["ev"], "partial")
        self.assertEqual([p[3] for p in r["plans"][:2]], ["1", "2"])
        self.assertEqual([p[0] for p in r["plans"][:2]], [None, None])
        self.assertIn("lock count unreadable", r["plans"][2][5])
        self.assertIsNone(r["plans"][2][1])
        self.assertIsNone(r["plans"][3][0])
        self.assertIn("unrecognised status “archived”", r["plans"][3][5])
        self.assertIn("lock count unreadable", r["plans"][4][5])
        r = self.render("recordsPanel", rec([good, dict(good, id="p2")]))
        self.assertIn("same plan number", r["text"])
        self.assertIn("more than one draft plan", r["text"])
        self.assertEqual(r["ev"], "partial")

    def test_v9_v10_state_of_play_and_absence(self):
        r = self.render("recordsPanel", {"plans": [], "state_of_play": ["ok line", 7, None], "note": "n"})
        self.assertEqual([p[4] for p in r["plans"]][1:], [None, "2", "3"])
        self.assertIn("ok line", r["text"])
        self.assertEqual(r["ev"], "partial")
        r = self.render("recordsPanel", {"plans": [], "state_of_play": [], "note": "n"})
        self.assertIn("No tracked state of play.", r["text"])
        r = self.render("recordsPanel", {"plans": []})
        self.assertIn("State of play unavailable", r["text"])
        self.assertIsNone(self.render("recordsPanel", None))
        r = self.render("recordsPanel", "corrupt")
        self.assertIsNone(r["threw"])
        self.assertEqual(r["ev"], "unavailable")
        self.assertNotIn("No draft or approved plan.", r["text"])

    def test_v11_escaping_and_no_controls(self):
        evil = "<img src=x onerror=alert(1)><a href='javascript:x'>x</a>"
        rt = {r: no("fictional", evil) for r in ROUTES}
        for fn, arg in (("eligibilityLine", E(routes=rt, avail={"state": "failed", "detail": evil})),
                        ("runtimeBox", {"mode": evil, "label": evil, "detail": evil, "cost": evil, "data": evil, "problem": evil,
                                        "limits": {}, "eligibility": E(routes=rt)}),
                        ("recordsPanel", {"plans": [{"number": 1, "status": evil, "revision": 1, "items": 1, "locked_items": 0}],
                                          "state_of_play": [evil], "note": evil})):
            r = self.render(fn, arg)
            self.assertIsNone(r["threw"], fn)
            self.assertEqual(r["active"], 0, fn)
            self.assertIn("<img", r["text"])
            self.assertNotIn("<img", r["html"])
        self.assertEqual(self.js("window.__calls"), 0)


@unittest.skipUnless(Path(CHROME).exists(), "Google Chrome not installed")
class StubAuthority(_Page, GateBase, unittest.TestCase):
    """Actual producers with a local stub (NOT AI): configured_unqualified then public_screening_rejected."""

    def test_v1_v2_unqualified_and_rejected_full_page(self):
        br = type(self).br = Browser(width=1400, height=1000)
        self.addCleanup(br.close)
        self.boot({"model": "new-model", "structured_reply": True})
        cid = self.conv(project=self.pA)
        self.stub.queue.append(("ok", f31("A fictional reply.", level="draft")))
        self.say(cid, "Please look at the script.")
        self.show(self.A, self.pA, cid)
        q = "document.querySelector('[data-testid=runtime-eligibility]').dataset"
        self.assertEqual((self.js(q + ".state"), self.js(q + ".qualification")), ("configured_unqualified",) * 2)
        self.assertIn("Proposals and specialist runs: off", self.text("runtime-eligibility"))
        self.assertIn("Discussion: allowed, unverified", self.text("runtime-eligibility"))
        self.js("document.querySelector('[data-testid=runtime-routes]').open = true")
        routes = self.js("Object.fromEntries([...document.querySelectorAll('[data-route]')].map(x => [x.dataset.route, x.dataset.allowed]))")
        self.assertEqual(routes, {"conversation": "true", "retry": "true", "more_context": "true", "proposal": "false", "specialist_run": "false"})
        self.assertEqual(self.js("document.querySelector('[data-testid=runtime-availability]').dataset.availability"), "answered")
        self.boot({"model": "qwen3-vl:4b-instruct"})
        self.show(self.A, self.pA, cid)
        self.assertEqual(self.js(q + ".state"), "public_screening_rejected")
        self.assertIn("Discussion: off", self.text("runtime-eligibility"))
        self.js("document.querySelector('[data-testid=runtime-routes]').open = true")
        self.assertEqual(set(self.js("[...document.querySelectorAll('[data-route]')].map(x => x.dataset.allowed)")), {"false"})


if __name__ == "__main__":
    unittest.main()

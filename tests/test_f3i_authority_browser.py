"""CW-PARALLEL-CURRENT-AUTHORITY-VIEW-01 V1-V12 and -02 amendment 1 (docs/F3I_CURRENT_AUTHORITY_ACCEPTANCE.md) in headless Chrome.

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


TEXT = {"unconfigured": "no AI runtime is authorised", "unavailable": "the runtime is not available",
        "configured_unqualified": "configured, not qualified", "public_screening_rejected": "rejected by independent review",
        "development_only": "development only, not qualified",
        "independently_qualified": "independently qualified for the listed work"}
PID, PID2 = "pl_" + "0123456789abcdef", "pl_" + "fedcba9876543210"


def routes_for(state, qual):
    """A route set decide() can actually return for this summary state and qualification (amendment 1 producer facts)."""
    if state == "unconfigured":
        return {r: no("unconfigured", "no AI runtime is authorised") for r in ROUTES}
    if state == "public_screening_rejected":
        return {r: no(state, "fictional-model was rejected by independent review (fictional evidence)") for r in ROUTES}
    if state == "unavailable":
        return {r: no("unavailable", "the environment variable FICTIONAL_KEY is not set") for r in ROUTES}
    if qual == "configured_unqualified":
        return {r: ok(qual, TEXT[qual]) if r in ROUTES[:3] else
                no("not_qualified", "fictional-model is configured, not qualified, and work that changes the project needs an "
                   "independently qualified runtime. The manual bridge is the reference route") for r in ROUTES}
    return {r: ok(qual, TEXT.get(qual, "?")) for r in ROUTES}


def E(state="independently_qualified", qual=None, routes=None, avail=None, **kw):
    q = qual or state
    return {"state": state, "text": TEXT.get(state, "?"), "qualification": q, "qualification_text": TEXT.get(q, "?"),
            "availability": avail or {"state": "not_checked", "detail": ""}, "record": {"model": "fictional-model", "evidence": "SECRET-RECORD"},
            "config_fingerprint": "f" * 64, "routes": routes if routes is not None else routes_for(state, q),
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
            inc: (q('[data-testid=runtime-incomplete]') || {{}}).textContent || null,
            incVisible: q('[data-testid=runtime-incomplete]') ? !q('[data-testid=runtime-incomplete]').closest('details') : null,
            boxInc: (q('[data-testid=runtime-box-incomplete]') || {{}}).textContent || null,
            mode: n.dataset.mode || null,
            issues: Object.fromEntries([...n.querySelectorAll('[data-route]')].map(x => [x.dataset.route, x.dataset.routeIssue || null])),
            routes: Object.fromEntries([...n.querySelectorAll('[data-route]')].map(x => [x.dataset.route, [x.dataset.allowed, x.textContent]])),
            avail: q('[data-testid=runtime-availability]') ? q('[data-testid=runtime-availability]').dataset.availability : null,
            qualLine: (q('[data-testid=runtime-qualification]') || {{}}).textContent || null,
            limits: (q('[data-testid=conv-limits]') || {{}}).textContent || null,
            plans: [...n.querySelectorAll('li')].map(x => [x.dataset.planStatus || null, x.dataset.locked || null, x.dataset.partial || null,
              x.dataset.planUnreadable || null, x.dataset.playUnreadable || null, x.textContent, x.dataset.planIdentity || null]),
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
            av = {"state": "unavailable", "detail": "FICTIONAL_KEY is not set"} if st == "unavailable" else None
            r = self.render("eligibilityLine", E(st, qual=qual, avail=av))
            self.assertIsNone(r["threw"], st)
            self.assertEqual((r["state"], r["qual"]), (st, qual))
            self.assertEqual(len(r["routes"]), 5)
            self.assertEqual(r["ev"], "all", st)  # producer-consistent route set: no warning
            self.assertIsNone(r["inc"], st)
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
            self.assertEqual(r["ev"], "all")
            self.assertIn(want, r["text"])
            self.assertNotIn("successful", r["text"].replace("not a successful call", ""))
        r = self.render("eligibilityLine", E(avail={"state": "online"}))
        self.assertEqual((r["avail"], r["ev"]), ("unknown", "partial"))
        self.assertIn("“online”", r["inc"])
        self.assertTrue(r["incVisible"])
        # V5c: malformed availability variants are partial and visible; coercion-shaped objects are never stringified
        for av in ({"state": "answered", "detail": ""}, {"state": "failed", "detail": "x", "at": "yesterday"},
                   {"state": "unavailable", "detail": 7}, {"state": "not_checked"},
                   {"state": {"toString": "boom", "valueOf": "boom"}, "detail": ""}):
            r = self.render("eligibilityLine", E(avail=av))
            self.assertIsNone(r["threw"], av)
            self.assertEqual(r["ev"], "partial", av)
            self.assertTrue(r["incVisible"], av)
            self.assertNotIn("[object", r["text"])
            self.assertNotIn("boom", r["text"])
        e = dict(E(), state={"toString": "boom"}, qualification={"valueOf": "boom"})
        r = self.render("eligibilityLine", e)
        self.assertIsNone(r["threw"])
        self.assertEqual((r["state"], r["qual"], r["ev"]), ("unknown", "unknown", "partial"))
        self.assertIn("(not readable)", r["inc"])
        for drop in ("text", "qualification_text", "note"):
            e = E("development_only")
            del e[drop]
            r = self.render("eligibilityLine", e)
            self.assertEqual(r["ev"], "partial", drop)
            self.assertTrue(r["incVisible"], drop)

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
        self.assertTrue(r["incVisible"])
        self.assertEqual(set(v[0] for v in r["routes"].values()), {"unknown"})
        self.assertNotIn("allowed, unverified", r["line"])
        for nonobj in ("x", 7, [1]):
            r = self.render("eligibilityLine", nonobj)
            self.assertIsNone(r["threw"])
            self.assertEqual(r["lineEv"], "unavailable")
            self.assertEqual(r["routes"], {})
            self.assertIn("not readable", r["inc"])
        for absent in (None,):  # V5a: runtime.status always supplies E; absence is explicit, never silent
            r = self.render("eligibilityLine", absent)
            self.assertIsNotNone(r)
            self.assertEqual((r["lineEv"], r["state"]), ("unavailable", "unknown"))
            self.assertIn("no eligibility record was returned", r["inc"])
            self.assertTrue(r["incVisible"])
            self.assertNotIn("allowed,", r["text"])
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
        self.assertIn("time per reply not valid", r["limits"])
        self.assertIn("output tokens not recorded", r["limits"])
        self.assertIn("1 retries", r["limits"])
        self.assertIn("Cost not recorded.", r["limits"])
        self.assertNotIn("undefined", r["text"])
        self.assertNotIn("SECRET-RECORD", r["text"])
        self.assertIn("Runtime record incomplete", r["boxInc"])
        self.assertEqual(r["mode"], "integrated")
        r = self.render("runtimeBox", None)
        self.assertIsNone(r["threw"])
        self.assertEqual(r["ev"], "unavailable")

    def test_v5a_v6a_runtime_box_amendment(self):
        good = {"mode": "test_fixture", "label": "Test fixture runtime", "detail": "fictional", "cost": "None (no model).",
                "data": "Nothing leaves this computer.", "eligibility": E("development_only"),
                "limits": {"timeout_s": 60, "max_output_tokens": 1200, "retries": 0, "daily_request_cap": 50, "max_context_kib": 32}}
        r = self.render("runtimeBox", good)
        self.assertIn("0 retries", r["limits"])  # a valid zero is kept
        self.assertIsNone(r["boxInc"])
        self.assertIsNone(r["inc"])
        for lim, want in (({"timeout_s": -5}, "time per reply not valid"), ({"max_output_tokens": 1.5}, "output tokens not valid"),
                          ({"retries": -1}, "retries not valid"), ({"daily_request_cap": 0}, "daily request cap not valid"),
                          ({"retries": None}, "retries not recorded")):
            r = self.render("runtimeBox", dict(good, limits=dict(good["limits"], **lim)))
            self.assertIn(want, r["limits"], lim)
            self.assertIn("Runtime record incomplete", r["boxInc"], lim)
            self.assertNotIn("undefined", r["text"])
        for elig in ("missing", None):  # V5a: runtime.status always includes eligibility
            R = {k: v for k, v in good.items() if k != "eligibility"} if elig == "missing" else dict(good, eligibility=None)
            r = self.render("runtimeBox", R)
            self.assertIsNone(r["threw"])
            self.assertEqual(r["lineEv"], "unavailable")
            self.assertIn("no eligibility record was returned", r["inc"])
            self.assertTrue(r["incVisible"])
        for mode, want in (("fictional_mode", "“fictional_mode”"), ({"toString": "boom"}, "(not readable)")):
            r = self.render("runtimeBox", dict(good, mode=mode))
            self.assertIsNone(r["threw"])
            self.assertEqual(r["mode"], "unknown")
            self.assertIn(want, r["boxInc"])
            self.assertNotIn("test fixture · not AI", r["text"])

    def test_v2a_v2b_route_codes_and_contradictions(self):
        iq = "independently_qualified"
        cases = [  # (route record for proposal, expected data-allowed, expected issue)
            (ok(iq, TEXT[iq]), "true", None),
            ({"allowed": True, "code": "fictional_code", "reason": "fictional"}, "unknown", "unknown"),
            ({"allowed": False, "code": "fictional_code", "reason": "fictional" + NS}, "unknown", "unknown"),
            ({"allowed": True, "code": "not_qualified", "reason": "fictional"}, "unknown", "contradictory"),
            ({"allowed": False, "code": iq, "reason": "fictional" + NS}, "unknown", "contradictory"),
            ({"allowed": True, "code": iq, "reason": ""}, "unknown", "unknown"),
            ({"allowed": True, "code": "development_only", "reason": TEXT["development_only"]}, "unknown", "contradictory"),
            ({"allowed": 1, "code": iq, "reason": TEXT[iq]}, "unknown", "unknown"),
        ]
        for rec, want, issue in cases:
            r = self.render("eligibilityLine", E(routes=dict(routes_for(iq, iq), proposal=rec)))
            self.assertIsNone(r["threw"], rec)
            self.assertEqual((r["routes"]["proposal"][0], r["issues"]["proposal"]), (want, issue), rec)
            self.assertEqual(r["routes"]["specialist_run"][0], "true", rec)  # never inherits from or leaks to another route
            if want == "unknown":
                self.assertEqual(r["ev"], "partial", rec)
                self.assertTrue(r["incVisible"], rec)
                self.assertNotIn("Proposals and specialist runs", r["line"])
                self.assertNotIn("Proposals: allowed", r["line"])
        # V2b: impossible producer combinations are shown as uncertain, with the summary visible
        for st in ("unconfigured", "public_screening_rejected"):
            rt = dict(routes_for(st, st), conversation=ok(st, TEXT[st]), proposal={"allowed": True, "code": "development_only",
                                                                                      "reason": TEXT["development_only"]})
            r = self.render("eligibilityLine", E(st, routes=rt))
            self.assertEqual(r["routes"]["conversation"][0], "unknown", st)
            self.assertEqual(r["routes"]["proposal"][0], "unknown", st)
            self.assertEqual(r["issues"]["proposal"], "contradictory", st)
            self.assertIn("Discussion: uncertain", r["line"])
            self.assertIn("contradictory", r["inc"])
            self.assertNotIn("allowed", r["line"].replace("nothing is assumed", ""))
            self.assertEqual(r["routes"]["retry"][0], "false", st)
        # legitimate: allowed decisions with a last observed unavailable or failed request (state unavailable from observation)
        for av in ({"state": "unavailable", "detail": "fictional timeout", "at": "2026-12-21T00:00:00Z"},
                   {"state": "failed", "detail": "fictional error", "at": "2026-12-21T00:00:00Z"}):
            st = "unavailable" if av["state"] == "unavailable" else "development_only"
            r = self.render("eligibilityLine", E(st, qual="development_only", routes=routes_for("development_only", "development_only"), avail=av))
            self.assertEqual(r["ev"], "all", av)
            self.assertIsNone(r["inc"], av)
            self.assertEqual({v[0] for v in r["routes"].values()}, {"true"}, av)
            self.assertIn("Proposals and specialist runs: allowed", r["line"])

    def test_v7_v8_plans(self):
        rec = lambda plans, play=("Script: drafted — fictional",): {"plans": plans, "state_of_play": list(play), "note": "fictional note"}  # noqa: E731
        good = {"id": PID, "number": 2, "status": "draft", "revision": 3, "items": 5, "locked_items": 2}
        r = self.render("recordsPanel", rec([good]))
        self.assertEqual(r["ev"], "all")
        self.assertEqual(r["plans"][0][:3], ["draft", "2", None])
        self.assertIsNone(r["plans"][0][6])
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
        r = self.render("recordsPanel", rec(["junk", {"number": "2"}, dict(good, locked_items=9), dict(good, id="pl_" + "1" * 16, number=4, status="archived"),
                                             dict(good, id="pl_" + "2" * 16, number=5, locked_items=1.5)]))
        self.assertEqual(r["ev"], "partial")
        self.assertEqual([p[3] for p in r["plans"][:2]], ["1", "2"])
        self.assertEqual([p[0] for p in r["plans"][:2]], [None, None])
        self.assertIn("lock count unreadable", r["plans"][2][5])
        self.assertIsNone(r["plans"][2][1])
        self.assertIsNone(r["plans"][3][0])
        self.assertIn("unrecognised status “archived”", r["plans"][3][5])
        self.assertIn("lock count unreadable", r["plans"][4][5])
        r = self.render("recordsPanel", rec([good, dict(good, id=PID2)]))
        self.assertIn("same plan number", r["text"])
        self.assertIn("more than one draft plan", r["text"])
        self.assertEqual(r["ev"], "partial")

    def test_v8a_plan_identity_numbers_and_note(self):
        rec = lambda plans, **kw: dict({"plans": plans, "state_of_play": [], "note": "fictional note"}, **kw)  # noqa: E731
        good = {"id": PID, "number": 2, "status": "approved", "revision": 1, "items": 3, "locked_items": 0}
        r = self.render("recordsPanel", rec([good, dict(good, id=PID2, number=1, status="draft")]))
        self.assertEqual(r["ev"], "all")  # genuine producer shape
        self.assertEqual([p[0] for p in r["plans"][:2]], ["approved", "draft"])
        # duplicate id with different numbers: neither row is trustworthy
        r = self.render("recordsPanel", rec([good, dict(good, number=3)]))
        self.assertEqual(r["ev"], "partial")
        self.assertEqual([(p[0], p[1], p[6]) for p in r["plans"][:2]], [(None, None, "unverified")] * 2)
        self.assertIn("another record has the same id", r["text"])
        for bad_id in (None, "p1", "pl_XYZ", 7):
            row = dict(good) if bad_id is None else dict(good, id=bad_id)
            if bad_id is None:
                del row["id"]
            r = self.render("recordsPanel", rec([row]))
            self.assertEqual(r["ev"], "partial", bad_id)
            self.assertEqual((r["plans"][0][0], r["plans"][0][6]), (None, "unverified"), bad_id)
            self.assertIn("record id missing or malformed", r["plans"][0][5])
        for num in (0, -1, 1.5):
            r = self.render("recordsPanel", rec([dict(good, number=num)]))
            self.assertEqual(r["plans"][0][3], "1", num)
            self.assertEqual(r["ev"], "partial")
        for revn in (0, -2, 1.5, "3"):
            r = self.render("recordsPanel", rec([dict(good, revision=revn)]))
            self.assertIn("revision unreadable", r["plans"][0][5], revn)
            self.assertEqual(r["ev"], "partial")
        for note in ("missing", None, 7):
            R = rec([good])
            if note == "missing":
                del R["note"]
            else:
                R["note"] = note
            r = self.render("recordsPanel", R)
            self.assertEqual(r["ev"], "partial", note)
            self.assertIn("records note is missing", r["text"])
            self.assertEqual(r["active"], 0)
        self.assertEqual(self.js("window.__calls"), 0)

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

"""F3-E specialist execution E0-E6 (docs/F3E_ACCEPTANCE.md; criteria, rules X1-X14 and fixtures committed in a91ed78 before code).

Real server process with the TEST FIXTURE runtime (NOT AI) and pasted bridge text (NOT AI); all data FICTIONAL. Passing proves
Content Warrior's run gating, accounting and isolation only: nothing here is evidence of model behaviour or creative quality.
"""
import copy
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fictional import HALDEN, HALDEN_BRIEF  # noqa: E402
from harness import REPO  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402
from test_f3c import MENU, f2c  # noqa: E402
from test_w1f import FixtureEnv  # noqa: E402
from test_w2a import SCENES, TASKS  # noqa: E402

from cw import capabilities, runs  # noqa: E402
from cw.conversations import PROPOSE_RULES  # noqa: E402

FIX_PATH = REPO / "tests" / "fixtures" / "f3e_fixtures.json"
FIX = json.loads(FIX_PATH.read_text())
FIX_SHA = "dc528c31f965e7981277973bd432e13b3a4ce3688e364c41e5fc5a56f55ed3b6"
EVID = REPO / "evidence" / "f3e"
CANARY = FIX["canaries"]["other_workspace"]
UNAPPROVED = FIX["canaries"]["unapproved_draft"]
REJECTED = FIX["canaries"]["rejected_draft"]
DECL = "fixture chat (fictional test, NOT AI)"
RESULTS = {}


def rep(key):
    r = FIX["replies"][key]
    return r if isinstance(r, str) else json.dumps(r)


class F3eBase(StructuredEnv):
    _k = 0

    @classmethod
    def tearDownClass(cls):
        EVID.mkdir(parents=True, exist_ok=True)
        if RESULTS:
            (EVID / "e_cases.json").write_text(json.dumps(RESULTS, indent=1, sort_keys=True) + "\n")
        super().tearDownClass()

    # ---------------------------------------------------------------- helpers
    def ws(self):
        F3eBase._k += 1
        return self.call("POST", "/api/brands", dict(copy.deepcopy(HALDEN), name=f"Halden Studio {F3eBase._k} (fictional)"))[1]["id"]

    def proj(self, b, scenes=True, plan=True, brief=True):
        p = self.call("POST", f"/api/brands/{b}/projects", {"name": "Run reel (fictional)"})[1]["id"]
        if brief:
            st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/briefs", {**HALDEN_BRIEF, "base_version": 0})
            self.assertEqual(st, 201, d)
        if plan:
            pl = self.call("POST", f"/api/brands/{b}/projects/{p}/planning/plans", {"from": "new"})[1]
            ct = pl["content"]
            ct["script"]["scenes"] = json.loads(json.dumps(SCENES)) if scenes else []
            ct["schedule"]["tasks"] = json.loads(json.dumps(TASKS))
            st, d = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
            self.assertEqual(st, 200, d)
        return p

    def draft(self, b, p):
        pid = self.db().execute("SELECT id FROM plans WHERE brand_id=? AND project_id=? AND status='draft'", (b, p)).fetchone()[0]
        return self.call("GET", f"/api/brands/{b}/projects/{p}/planning/plans/{pid}")[1]

    def route(self, b, p, resps, text="Prepare the winter reel work (fictional).", skip=None):
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/agency/requests",
                          {"text": text, "responsibilities": resps, **({"skip_upstream": skip} if skip else {})})
        self.assertEqual(st, 201, d)
        return {t["responsibility"]: t["id"] for t in d["tasks"]}

    def otask(self, b, p, tid):
        return self.call("GET", f"/api/brands/{b}/projects/{p}/office/tasks/{tid}")[1]

    def preview(self, b, p, tids, transport="integrated", code=200):
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/preview", {"transport": transport, "task_ids": tids})
        self.assertEqual(st, code, d)
        return d

    def confirm(self, b, p, pv, tids, transport="integrated", code=201, calls=None):
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs",
                          {"transport": transport, "task_ids": tids, "preview_digest": pv["digest"],
                           "expected_calls": pv["calls"] if calls is None else calls})
        self.assertEqual(st, code, d)
        return d

    def go(self, b, p, tids, replies, transport="integrated"):
        """Preview, confirm and (bridge) paste each reply in turn. Returns (preview, final batch, packages seen)."""
        pv = self.preview(b, p, tids, transport)
        self.assertTrue(pv["eligible"], pv)
        packages = []
        if transport == "integrated":
            self.queue(*[rep(r) for r in replies])
            return pv, self.confirm(b, p, pv, tids), packages
        bt = self.confirm(b, p, pv, tids, transport="bridge")
        for k, r in enumerate(replies):
            run = bt["runs"][k]
            self.assertEqual(run["state"], "awaiting_reply", bt)
            packages.append(run["package"])
            text = rep(r)
            if run["kind"] == "proposal":
                text = text.replace("{request_id}", run["request_id"])
            st, bt = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/import",
                               {"run_id": run["id"], "text": text, "declared_runtime": DECL})
            self.assertEqual(st, 201, bt)
            st, bt = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/next", {"batch_id": bt["id"]})
            self.assertEqual(st, 200, bt)
        return pv, bt, packages

    def proposal(self, b, p, pid):
        return self.call("GET", f"/api/brands/{b}/projects/{p}/proposals/{pid}")[1]

    def accept(self, b, p, pid):
        pp = self.proposal(b, p, pid)
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/{pid}/accept",
                          {"plan_revision": pp["request"]["plan_revision"] if "request" in pp else self.req_rev(pid),
                           "selected": [{"op": o["id"]} for o in pp["parsed"]["ops"]]})
        self.assertEqual(st, 200, d)

    def req_rev(self, pid):
        return self.db().execute("SELECT q.plan_revision FROM proposals pp JOIN ai_requests q ON q.id=pp.request_id WHERE pp.id=?",
                                 (pid,)).fetchone()[0]

    def reject(self, b, p, pid):
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/{pid}/reject", {})
        self.assertEqual(st, 200, d)

    def code(self, pv, i=0):
        return (pv["runs"][i]["refused"] or {}).get("code")

    def n(self, table):
        return self.db().execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def sent(self, n0):
        return self.payloads()[n0:]


class F3e(F3eBase, unittest.TestCase):
    # ---------------------------------------------------------------- E0
    def test_e0_preserved(self):
        self.assertEqual(hashlib.sha256(FIX_PATH.read_bytes()).hexdigest(), FIX_SHA)
        self.assertEqual((capabilities.VERSION, len(capabilities.KEYS)), ("f3a1-31", 31))
        self.assertEqual(hashlib.sha256((REPO / "tests" / "q2_validate.py").read_bytes()).hexdigest(),
                         (REPO / "evidence" / "f3" / "q2_validator.sha256").read_text().split()[0])
        self.assertEqual(runs.ADVICE_RULES, FIX["advice_rules"])
        self.assertEqual(runs.ADVICE_LABEL, FIX["advice_label"])

    # ---------------------------------------------------------------- E1 (both transports)
    def test_e1_runs_produce_only_proposals_or_advice(self):
        out = {}
        for tr in ("integrated", "bridge"):
            b = self.ws()
            p = self.proj(b)
            # E1a supported: a proposal linked to the task, nothing applied
            t = self.route(b, p, ["script"])["script"]
            rev0, st0, acc0, n0 = self.draft(b, p)["revision"], self.otask(b, p, t)["status"], self.n("proposals WHERE status='accepted'"), len(self.payloads())
            pv, bt, pk = self.go(b, p, [t], ["script_update"], tr)
            r = bt["runs"][0]
            self.assertEqual((r["kind"], r["state"], r["proposal"]["status"]), ("proposal", "done", "proposed"), bt)
            sel = json.loads(self.db().execute("SELECT selection FROM ai_requests WHERE id=?", (r["request_id"],)).fetchone()[0])
            self.assertEqual(sel["office_task"]["id"], t)
            self.assertEqual((self.draft(b, p)["revision"], self.otask(b, p, t)["status"], self.n("proposals WHERE status='accepted'")),
                             (rev0, st0, acc0))
            calls = len(self.sent(n0))
            self.assertEqual(calls, 1 if tr == "integrated" else 0)
            if tr == "integrated":
                m = self.sent(n0)[0]
                self.assertEqual([x["role"] for x in m], ["system", "user"])
                self.assertEqual(m[0]["content"], PROPOSE_RULES)
            out[f"E1a/{tr}"] = {"state": r["state"], "proposal": r["proposal"]["status"], "calls": calls}
            # E1b unsupported: labelled advice, no proposal or request
            t2 = self.route(b, p, ["sound"])["sound"]
            np0, nq0, n0 = self.n("proposals"), self.n("ai_requests"), len(self.payloads())
            pv, bt, pk = self.go(b, p, [t2], ["advice_plain"], tr)
            r = bt["runs"][0]
            self.assertEqual((r["kind"], r["state"], r["advice"], r["advice_label"]),
                             ("advice", "done", FIX["replies"]["advice_plain"], FIX["advice_label"]), bt)
            self.assertEqual((self.n("proposals"), self.n("ai_requests")), (np0, nq0))
            if tr == "integrated":
                self.assertEqual(self.sent(n0)[0][0]["content"], FIX["advice_rules"])
            else:
                self.assertTrue(pk[0].startswith(FIX["advice_rules"]))
            out[f"E1b/{tr}"] = {"state": r["state"], "proposals_delta": 0}
            # E1c advice JSON: refused output, never shown
            t3 = self.route(b, p, ["sound"], text="Sound for the second cut (fictional).")["sound"]
            pv, bt, pk = self.go(b, p, [t3], ["advice_with_ops"], tr)
            r = bt["runs"][0]
            self.assertEqual((r["state"], "advice" in r), ("output_refused", False), bt)
            self.assertEqual(self.n("proposals"), np0)
            out[f"E1c/{tr}"] = {"state": r["state"]}
            # E1d locked target: the existing validator stores the proposal as invalid; plan unchanged
            t4 = self.route(b, p, ["script"], text="Rework the script for spring (fictional).")["script"]
            pv, bt, pk = self.go(b, p, [t4], ["script_locked"], tr)
            r = bt["runs"][0]
            self.assertEqual(r["proposal"]["status"], "invalid", bt)
            self.assertEqual(self.draft(b, p)["revision"], rev0)
            out[f"E1d/{tr}"] = {"proposal": r["proposal"]["status"]}
        RESULTS["E1"] = out

    # ---------------------------------------------------------------- E2 dependencies
    def test_e2_dependent_runs(self):
        out = {}
        for tr in ("integrated", "bridge"):
            b = self.ws()
            p = self.proj(b, scenes=False)
            ts = self.route(b, p, ["script", "storyboard"])
            self.assertEqual(self.otask(b, p, ts["storyboard"])["depends_on"], [ts["script"]])
            n0 = len(self.payloads())
            pv = self.preview(b, p, [ts["storyboard"]], tr)
            self.assertEqual((self.code(pv), pv["eligible"]), ("dependency_unsatisfied", False))
            self.confirm(b, p, pv, [ts["storyboard"]], tr, code=409)
            out[f"E2a/{tr}"] = self.code(pv)
            _, bt, _ = self.go(b, p, [ts["script"]], ["script_add_unapproved"], tr)
            draft = bt["runs"][0]["proposal"]["id"]
            pv = self.preview(b, p, [ts["storyboard"]], tr)
            self.assertEqual(self.code(pv), "upstream_unapproved")
            out[f"E2b1/{tr}"] = self.code(pv)
            # E2d: reject the draft, run again, accept: approved upstream satisfies
            self.reject(b, p, draft)
            pv = self.preview(b, p, [ts["storyboard"]], tr)
            self.assertEqual(self.code(pv), "upstream_rejected")
            out[f"E2c/{tr}"] = self.code(pv)
            _, bt, _ = self.go(b, p, [ts["script"]], ["script_add"], tr)
            self.accept(b, p, bt["runs"][0]["proposal"]["id"])
            n1 = len(self.payloads())
            pv, bt, pk = self.go(b, p, [ts["storyboard"]], ["storyboard_add"], tr)
            self.assertEqual(pv["runs"][0]["dependencies"][0]["satisfied_by"], "approved_upstream")
            self.assertEqual(bt["runs"][0]["proposal"]["status"], "proposed", bt)
            blob = json.dumps(self.sent(n1)) + json.dumps(pk)
            self.assertNotIn(UNAPPROVED, blob)
            self.assertIn("Morning light on the studio", blob)  # the approved upstream work does reach it
            out[f"E2d/{tr}"] = {"satisfied_by": "approved_upstream", "unapproved_hits": blob.count(UNAPPROVED)}
            # E2e: run-without, recorded; the unapproved draft stays proposed and is never sent
            p3 = self.proj(b, scenes=False)
            ts3 = self.route(b, p3, ["script", "storyboard"])
            _, bt, _ = self.go(b, p3, [ts3["script"]], ["script_add_unapproved"], tr)
            draft3 = bt["runs"][0]["proposal"]["id"]
            self.assertEqual(self.code(self.preview(b, p3, [ts3["storyboard"]], tr)), "upstream_unapproved")
            st, rw = self.call("POST", f"/api/brands/{b}/projects/{p3}/office/tasks/{ts3['storyboard']}/run-without",
                               {"upstream_task_id": ts3["script"]})
            self.assertEqual((st, rw["actor"]), (201, "founder"), rw)
            n2 = len(self.payloads())
            pv, bt, pk = self.go(b, p3, [ts3["storyboard"]], ["storyboard_add"], tr)
            self.assertEqual(pv["runs"][0]["dependencies"][0]["satisfied_by"], "run_without")
            blob = json.dumps(self.sent(n2)) + json.dumps(pk)
            self.assertNotIn(UNAPPROVED, blob)
            self.assertEqual(self.proposal(b, p3, draft3)["status"], "proposed")
            out[f"E2e/{tr}"] = {"satisfied_by": "run_without", "unapproved_hits": blob.count(UNAPPROVED)}
            self.assertNotIn(REJECTED, blob)
            self.assertGreaterEqual(len(self.payloads()), n0)
        # E2c with the rejected canary: never in any later package
        b = self.ws()
        p = self.proj(b, scenes=False)
        ts = self.route(b, p, ["script", "storyboard"])
        _, bt, _ = self.go(b, p, [ts["script"]], ["script_add_rejected"])
        self.reject(b, p, bt["runs"][0]["proposal"]["id"])
        self.assertEqual(self.code(self.preview(b, p, [ts["storyboard"]])), "upstream_rejected")
        self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks/{ts['storyboard']}/run-without", {"upstream_task_id": ts["script"]})
        n0 = len(self.payloads())
        self.go(b, p, [ts["storyboard"]], ["storyboard_add"])
        self.assertNotIn(REJECTED, json.dumps(self.sent(n0)))
        # E2f founder records satisfy: founder scenes exist, the script task is still open
        p2 = self.proj(b)
        st, scr = self.call("POST", f"/api/brands/{b}/projects/{p2}/office/tasks", {"responsibility": "script", "title": "Script (fictional)"})
        st, sb = self.call("POST", f"/api/brands/{b}/projects/{p2}/office/tasks",
                           {"responsibility": "storyboard", "title": "Storyboard (fictional)", "depends_on": [scr["id"]]})
        self.assertEqual(st, 201, sb)
        pv, bt, _ = self.go(b, p2, [sb["id"]], ["storyboard_add"])
        self.assertEqual(pv["runs"][0]["dependencies"][0]["satisfied_by"], "founder_records")
        out["E2f"] = "founder_records"
        RESULTS["E2"] = out

    # ---------------------------------------------------------------- E2b independent tasks, any order
    def test_e2b_independent_any_order(self):
        out = {}
        for tr in ("integrated", "bridge"):
            b = self.ws()
            for order, replies in ((["shot_list", "storyboard"], ["shot_list_add", "storyboard_add"]),
                                   (["storyboard", "shot_list"], ["storyboard_add", "shot_list_add"])):
                p = self.proj(b)
                ts = self.route(b, p, ["storyboard", "shot_list"])
                self.assertEqual([self.otask(b, p, ts[k])["depends_on"] for k in ("storyboard", "shot_list")], [[], []])
                n0 = len(self.payloads())
                pv, bt, pk = self.go(b, p, [ts[k] for k in order], replies, tr)
                self.assertEqual([r["responsibility"] for r in bt["runs"]], order)
                self.assertEqual([r["state"] for r in bt["runs"]], ["done", "done"], bt)
                self.assertEqual([r["proposal"]["status"] for r in bt["runs"]], ["proposed", "proposed"])
                if tr == "integrated":
                    sent = self.sent(n0)
                    self.assertEqual(len(sent), 2)
                    self.assertEqual([re.search(r'"responsibility":"(\w+)","responsibility_label"', m[1]["content"]).group(1) for m in sent], order)
                out[f"{'-'.join(order)}/{tr}"] = [r["state"] for r in bt["runs"]]
        b = self.ws()
        p = self.proj(b, scenes=False)  # setup correction (disclosed): a new plan pre-fills the treatment from brand and brief, so
        # the case uses storyboard with no script recorded and none chosen (W4-C records a missing-information marker)
        ts = self.route(b, p, ["storyboard"])
        t = self.otask(b, p, ts["storyboard"])
        self.assertEqual(t["depends_on"], [])
        self.assertEqual(t["work_request"]["wiring"]["script"]["decision"], "blocker")
        pv, bt, _ = self.go(b, p, [ts["storyboard"]], ["storyboard_add"])
        self.assertTrue(pv["runs"][0]["missing_info"], pv)
        self.assertEqual(bt["runs"][0]["state"], "done")
        out["E2b-3"] = {"depends_on": [], "missing_info": pv["runs"][0]["missing_info"]}
        RESULTS["E2b"] = out

    # ---------------------------------------------------------------- E3 stale, held, locked, out of scope, placeholder
    def test_e3_stale_and_refusals(self):
        out = {}
        for tr in ("integrated", "bridge"):
            b = self.ws()
            p = self.proj(b)
            t = self.route(b, p, ["script"])["script"]
            pv = self.preview(b, p, [t], tr)
            pl = self.draft(b, p)
            ct = pl["content"]
            ct["script"]["scenes"][2]["voiceover"] = "Edited by the founder (fictional)."
            st, d = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
            self.assertEqual(st, 200, d)
            n0, nq, nb = len(self.payloads()), self.n("ai_requests"), self.n("specialist_batches")
            e = self.confirm(b, p, pv, [t], tr, code=409)
            self.assertIn("stale", e["error"])
            self.assertEqual((len(self.payloads()), self.n("ai_requests"), self.n("specialist_batches")), (n0, nq, nb))
            out[f"E3a/{tr}"] = "stale"
        # E3b mid-batch (bridge): the brief changes after run 1; run 2 is refused stale, no second package
        b = self.ws()
        p = self.proj(b)
        ts = self.route(b, p, ["script", "sound"])
        pv = self.preview(b, p, [ts["script"], ts["sound"]], "bridge")
        bt = self.confirm(b, p, pv, [ts["script"], ts["sound"]], "bridge")
        r1 = bt["runs"][0]
        st, bt = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/import",
                           {"run_id": r1["id"], "text": rep("script_update").replace("{request_id}", r1["request_id"]), "declared_runtime": DECL})
        self.assertEqual(st, 201, bt)
        st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/briefs", {**HALDEN_BRIEF, "objective": "Changed (fictional).", "base_version": 1})
        self.assertEqual(st, 201, d)
        st, bt = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/next", {"batch_id": bt["id"]})
        self.assertEqual(st, 200, bt)
        self.assertEqual((bt["runs"][1]["state"], bt["status"]), ("refused", "stopped"), bt)
        self.assertTrue(bt["runs"][1]["reason"].startswith("stale"), bt)
        self.assertNotIn("package", bt["runs"][1])
        out["E3b"] = bt["runs"][1]["reason"]
        # E3c held (mark placed directly: no route creates one), E3d placeholder propagates
        p2 = self.proj(b)
        cid = self.conv(b, project=p2)
        self.queue(f2c(specialists=[("script", "Instagram caption")]))
        d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": MENU, "assistance": "discuss"})[1]
        m = [x for x in d["messages"] if x["role"] == "assistant"][-1]
        um = [x for x in d["messages"] if x["role"] == "user"][-1]["id"]
        self.assertEqual(self.call("POST", f"/api/brands/{b}/premise-holds/{m['hold']['premises'][0]['hold_id']}/resolve",
                                   {"action": "placeholder"})[0], 200)
        st, wr = self.call("POST", f"/api/brands/{b}/projects/{p2}/agency/requests",
                           {"conversation_id": cid, "message_id": um, "responsibilities": ["script"]})
        self.assertEqual(st, 201, wr)
        tp = wr["tasks"][0]["id"]
        pv, bt, _ = self.go(b, p2, [tp], ["script_update"])
        pid = bt["runs"][0]["proposal"]["id"]
        mk = self.db().execute("SELECT count(*) FROM premise_marks WHERE ref_table='proposals' AND ref_id=?", (pid,)).fetchone()[0]
        self.assertEqual(mk, 1)
        self.assertEqual(bt["runs"][0]["premise_marks"][0]["state"], "placeholder")
        out["E3d"] = "placeholder mark on the proposal"
        cid2 = self.conv(b, project=p2)
        self.queue(f2c())
        d = self.call("POST", f"/api/brands/{b}/conversations/{cid2}/messages",
                      {"text": "Draft a reel script announcing our weekend pottery workshop.", "assistance": "discuss"})[1]
        m2 = [x for x in d["messages"] if x["role"] == "assistant"][-1]
        th = self.route(b, p2, ["script"], text="Script for the workshop reel (fictional).")["script"]
        db = self.db()
        db.execute("INSERT INTO premise_marks (id, brand_id, project_id, hold_id, ref_table, ref_id, created_at) VALUES (?,?,?,?,?,?,?)",
                   ("pm_" + "e" * 16, b, p2, m2["hold"]["premises"][0]["hold_id"], "office_tasks", th, "2026-12-13T00:00:00.000+00:00"))
        db.close()
        self.assertEqual(self.code(self.preview(b, p2, [th])), "held")
        out["E3c"] = "held"
        # E3e locked (task completed = approved), E3f narrow words, E3g no draft plan
        tl = self.route(b, p2, ["script"], text="Script for the market stall (fictional).")["script"]
        for a in ("start", "complete"):
            cur = self.otask(b, p2, tl)
            st, d = self.call("POST", f"/api/brands/{b}/projects/{p2}/office/tasks/{tl}/action", {"action": a, "version": cur["version"]})
            self.assertEqual(st, 200, d)
        self.assertEqual(self.code(self.preview(b, p2, [tl])), "locked")
        tn = self.route(b, p2, ["script"], text="Only tighten scene 2 (fictional).")["script"]
        self.assertEqual(self.code(self.preview(b, p2, [tn])), "out_of_scope")
        p3 = self.proj(b, plan=False)
        tt = self.route(b, p3, ["treatment"])["treatment"]
        self.assertEqual(self.code(self.preview(b, p3, [tt])), "no_draft_plan")
        out.update(E3e="locked", E3f="out_of_scope", E3g="no_draft_plan")
        RESULTS["E3"] = out

    # ---------------------------------------------------------------- E4 batch cap and accounting
    def test_e4_batch_and_accounting(self):
        b = self.ws()
        p = self.proj(b)
        resps = ["treatment", "script", "storyboard", "shot_list", "sound", "colour", "graphics"]
        made = [self.route(b, p, [r], text=f"Work on {r} for the reel (fictional).")[r] for r in resps]
        nb, nr, n0 = self.n("specialist_batches"), self.n("specialist_runs"), len(self.payloads())
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/preview", {"transport": "integrated", "task_ids": made})
        self.assertEqual(st, 422, e)
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs",
                          {"transport": "integrated", "task_ids": made, "preview_digest": "x", "expected_calls": 7})
        self.assertEqual(st, 422, e)
        self.assertEqual((self.n("specialist_batches"), self.n("specialist_runs"), len(self.payloads())), (nb, nr, n0))
        trio = [made[4], made[1], made[5]]  # sound, script, colour: the founder's order
        pv = self.preview(b, p, trio)
        self.assertEqual(pv["calls"], 3)
        self.confirm(b, p, pv, trio, calls=2, code=409)
        self.assertEqual(len(self.payloads()), n0)
        self.queue(rep("advice_plain"), rep("script_update"), rep("advice_plain"))
        bt = self.confirm(b, p, pv, trio)
        self.assertEqual((len(self.payloads()) - n0, bt["calls_made"], bt["calls_previewed"]), (3, 3, 3))
        self.assertEqual([r["task_id"] for r in bt["runs"]], trio)
        pvb = self.preview(b, p, [made[0], made[6]], "bridge")
        self.assertEqual((pvb["calls"], pvb["packages"]), (0, 2))
        n1 = len(self.payloads())
        _, btb, _ = self.go(b, p, [made[0], made[6]], ["treatment_set", "advice_plain"], "bridge")
        self.assertEqual((len(self.payloads()), btb["calls_made"], [r["state"] for r in btb["runs"]]), (n1, 0, ["done", "done"]))
        # an ineligible member refuses the whole batch
        tl = self.route(b, p, ["storyboard"], text="Another storyboard pass (fictional).")["storyboard"]
        cur = self.otask(b, p, tl)
        self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks/{tl}/action", {"action": "cancel", "version": cur["version"]})
        pv = self.preview(b, p, [made[2], tl])
        self.assertFalse(pv["eligible"])
        nb = self.n("specialist_batches")
        self.confirm(b, p, pv, [made[2], tl], code=409)
        self.assertEqual((self.n("specialist_batches"), len(self.payloads())), (nb, n1))
        RESULTS["E4"] = {"seven": 422, "integrated": {"previewed": 3, "made": 3, "fixture_calls": 3},
                         "bridge": {"previewed": 0, "packages": 2, "fixture_calls": 0}, "mismatch": 409, "ineligible_member": 409}

    # ---------------------------------------------------------------- E5 isolation
    def test_e5_isolation(self):
        a, bb = self.ws(), self.ws()
        st, f = self.call("POST", f"/api/brands/{bb}/facts", {"category": "offering", "subject": "Canary product", "statement": f"{CANARY} kiln tour"})
        self.assertEqual(st, 201, f)
        pb = self.proj(bb)
        self.call("POST", f"/api/brands/{bb}/projects/{pb}/briefs", {**HALDEN_BRIEF, "objective": CANARY, "base_version": 1})
        tb = self.route(bb, pb, ["script", "sound"], text=f"{CANARY} script and sound (fictional).")
        pa = self.proj(a)
        n0 = len(self.payloads())
        pkgs = []
        for tr in ("integrated", "bridge"):
            ta = self.route(a, pa, ["script", "sound"], text=f"Script and sound, {tr} pass (fictional).")
            _, bt, pk = self.go(a, pa, [ta["script"], ta["sound"]], ["script_update", "advice_plain"], tr)
            pkgs += pk
            self.assertEqual([r["state"] for r in bt["runs"]], ["done", "done"])
        blob = json.dumps(self.sent(n0)) + json.dumps(pkgs)
        self.assertEqual(blob.count(CANARY), 0)
        # cross-workspace ids: B's task under A's project, A's project under B
        self.assertEqual(self.call("POST", f"/api/brands/{a}/projects/{pa}/specialist-runs/preview",
                                   {"transport": "integrated", "task_ids": [tb["script"]]})[0], 404)
        self.assertEqual(self.call("POST", f"/api/brands/{bb}/projects/{pa}/specialist-runs/preview",
                                   {"transport": "integrated", "task_ids": [tb["script"]]})[0], 404)
        self.assertEqual(self.call("GET", f"/api/brands/{bb}/projects/{pa}/specialist-runs")[0], 404)
        self.assertEqual(self.call("POST", f"/api/brands/{a}/projects/{pa}/office/tasks/{tb['script']}/run-without",
                                   {"upstream_task_id": tb["sound"]})[0], 404)
        bid = self.call("GET", f"/api/brands/{a}/projects/{pa}/specialist-runs")[1]["batches"][0]["id"]
        self.assertEqual(self.call("POST", f"/api/brands/{bb}/projects/{pb}/specialist-runs/next", {"batch_id": bid})[0], 404)
        RESULTS["E5"] = {"canary_hits": 0, "payloads": len(self.sent(n0)), "bridge_packages": len(pkgs), "cross_ids": 404}

    # ---------------------------------------------------------------- E6 no chaining, no self-approval
    def test_e6_no_chaining_no_self_approval(self):
        b = self.ws()
        p = self.proj(b, scenes=False)
        ts = self.route(b, p, ["script", "storyboard"])
        _, bt, _ = self.go(b, p, [ts["script"]], ["script_add"])
        nr, n0 = self.n("specialist_runs"), len(self.payloads())
        self.accept(b, p, bt["runs"][0]["proposal"]["id"])
        self.assertEqual((self.n("specialist_runs"), len(self.payloads())), (nr, n0))  # the eligible downstream did not start
        self.assertTrue(self.preview(b, p, [ts["storyboard"]])["eligible"])
        src = (REPO / "cw" / "runs.py").read_text()
        for bad in (".accept(", "UPDATE plans", "UPDATE office_tasks", "status='accepted'", "UPDATE facts", "UPDATE delegations",
                    "threading", "Thread(", "asyncio"):
            self.assertNotIn(bad, src)
        RESULTS["E6"] = {"runs_after_accept_delta": 0, "static": "pass"}


class F3eNoRuntime(F3eBase, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        FixtureEnv.start.__func__(cls, fixture=False)
        cls.seed()

    def test_e4f_no_runtime(self):
        b = self.ws()
        p = self.proj(b)
        t = self.route(b, p, ["script"])["script"]
        pv = self.preview(b, p, [t])
        self.assertEqual(self.code(pv), "no_runtime")
        self.assertTrue(self.preview(b, p, [t], "bridge")["eligible"])
        RESULTS["E4f"] = "no_runtime"


if __name__ == "__main__":
    unittest.main()

"""F3-E.1 execution integrity G0-G5 (docs/F3E1_ACCEPTANCE.md; criteria, rules R1-R8 and controls committed in f8d1651 before code).

Real server process with the TEST FIXTURE runtime (NOT AI) and pasted bridge text (NOT AI); all data FICTIONAL. Passing proves
Content Warrior's accounting, import parity and replay handling only: nothing here is evidence of model behaviour.
"""
import hashlib
import json
import sys
import threading
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import REPO  # noqa: E402
from test_f3c import MENU, f2c  # noqa: E402
from test_f3d import f31  # noqa: E402
from test_f3e import DECL, FIX as F3E_FIX, FIX_PATH as F3E_FIX_PATH, FIX_SHA as F3E_FIX_SHA, REJECTED, UNAPPROVED, F3eBase, rep  # noqa: E402

from cw import capabilities, runs  # noqa: E402
from cw.conversations import PROPOSE_RULES  # noqa: E402
from cw.runtime import DAILY_CAP  # noqa: E402

CTRL_PATH = REPO / "tests" / "fixtures" / "f3e1_controls.json"
CTRL = json.loads(CTRL_PATH.read_text())
CTRL_SHA = "a873863d9fa32028c6f9c2a3b22163d43ceabc992e985e611c8ff7755a2f0497"
FAIL, UNAVAILABLE = CTRL["sentinels"]["failed"], CTRL["sentinels"]["unavailable"]
EVID = REPO / "evidence" / "f3e1"
OUT = {}
S3 = "sc_w2a00003"


def mc_spec(needs):
    return {"intent": "general", "help_level": "discuss", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
            "needs": needs, "reply": "Which scene do you mean? (fixture, not AI)", "deliverables": [], "capabilities": []}


class Base(F3eBase):
    _fill = 0

    @classmethod
    def tearDownClass(cls):
        EVID.mkdir(parents=True, exist_ok=True)
        p = EVID / "controls_results.json"
        old = json.loads(p.read_text()) if p.exists() else {}
        old.update(OUT)
        p.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")
        super().tearDownClass()

    # ---------------------------------------------------------------- ledger helpers
    def ledger(self):
        out = {}
        for r in self.db().execute("SELECT route, state, count(*) n FROM ai_calls GROUP BY route, state"):
            out.setdefault(r["route"], {})[r["state"]] = r["n"]
        return out

    def delta(self, before):
        now, d = self.ledger(), {}
        for route, st in now.items():
            for s, n in st.items():
                k = n - before.get(route, {}).get(s, 0)
                if k:
                    d.setdefault(route, {})[s] = k
        return d

    def counted(self):
        day = datetime.now(timezone.utc).date().isoformat()
        return self.db().execute("SELECT count(*) FROM ai_calls WHERE day=? AND state IN ('reserved','sent','failed')", (day,)).fetchone()[0]

    def fill_to(self, n):
        """Synthetic ledger rows standing for earlier calls today (fictional)."""
        day = datetime.now(timezone.utc).date().isoformat()
        db = self.db()
        for _ in range(n - self.counted()):
            Base._fill += 1
            db.execute("INSERT INTO ai_calls (id, brand_id, route, ref_id, day, state, created_at) VALUES (?,?,?,?,?,?,?)",
                       (f"ac_{Base._fill:016x}", "b_" + "f" * 16, "conversation", None, day, "sent", "2026-12-13T00:00:00.000+00:00"))
        self.assertEqual(self.counted(), n)

    def check_batches(self):
        """G5: calls_made = the ledger's counted rows for that batch's runs, for every batch so far."""
        db = self.db()
        for bt in db.execute("SELECT id, transport, calls_made FROM specialist_batches"):
            n = db.execute("SELECT count(*) FROM ai_calls a JOIN specialist_runs r ON r.id=a.ref_id WHERE a.route='specialist_run'"
                           " AND r.batch_id=? AND a.state IN ('reserved','sent','failed')", (bt["id"],)).fetchone()[0]
            self.assertEqual(n, bt["calls_made"], dict(bt))

    def say(self, b, cid, text, reply, assistance="discuss", task=None):
        self.queue(reply)
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages",
                          {"text": text, "assistance": assistance, **({"task": task} if task else {})})
        return st, d

    def last(self, d):
        return [m for m in d["messages"] if m["role"] == "assistant"][-1]

    def confirm_key(self, b, p, pv, tids, transport, key):
        return self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs",
                         {"transport": transport, "task_ids": tids, "preview_digest": pv["digest"], "expected_calls": pv["calls"],
                          "request_key": key})

    def pair(self, b):
        p = self.proj(b)
        ts = self.route(b, p, ["storyboard", "shot_list"], text="Cards and shots for the reel (fictional).")
        return p, [ts["storyboard"], ts["shot_list"]]


class F3e1(Base, unittest.TestCase):
    # ---------------------------------------------------------------- G0
    def test_g0_preserved(self):
        self.assertEqual(hashlib.sha256(CTRL_PATH.read_bytes()).hexdigest(), CTRL_SHA)
        self.assertEqual(hashlib.sha256(F3E_FIX_PATH.read_bytes()).hexdigest(), F3E_FIX_SHA)
        self.assertEqual((capabilities.VERSION, len(capabilities.KEYS)), ("f3a1-31", 31))
        self.assertEqual(hashlib.sha256((REPO / "tests" / "q2_validate.py").read_bytes()).hexdigest(),
                         (REPO / "evidence" / "f3" / "q2_validator.sha256").read_text().split()[0])
        self.assertEqual((runs.ADVICE_RULES, runs.ADVICE_LABEL), (F3E_FIX["advice_rules"], F3E_FIX["advice_label"]))
        self.assertTrue(PROPOSE_RULES)
        self.assertEqual(len(CTRL["controls"]), 27)

    # ---------------------------------------------------------------- G1 routes and failure counting
    def test_g1_one_row_per_call(self):
        b = self.ws()
        p = self.proj(b)
        cid = self.conv(b)
        # A1 conversation
        l0, n0 = self.ledger(), len(self.payloads())
        st, d = self.say(b, cid, "Give me one reel idea (fictional).", f2c("Film the glaze pour (fictional)."))
        self.assertEqual(st, 201, d)
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"conversation": {"sent": 1}}, 1))
        OUT["A1"] = self.delta(l0)
        # A3 retry of an unreadable reply (its first call is a conversation call)
        st, d = self.say(b, cid, "Another idea (fictional).", f2c() + "\nHope this helps.")
        m = self.last(d)
        self.assertEqual(m["reply_state"], "envelope_broken", m)
        self.queue(f2c("Film the kiln door (fictional)."))
        l0, n0 = self.ledger(), len(self.payloads())
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages/{m['id']}/retry", {})
        self.assertEqual(st, 201, d)
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"retry": {"sent": 1}}, 1))
        OUT["A3"] = self.delta(l0)
        # A2 proposal (structured, integrated)
        cp = self.conv(b, project=p)
        l0, n0 = self.ledger(), len(self.payloads())
        st, d = self.say(b, cp, "Tighten the wheel voiceover (fictional).", rep("script_update"), "propose", "script")
        self.assertIn(st, (200, 201), d)
        self.assertTrue(self.last(d).get("proposal_id"), self.last(d))
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"proposal": {"sent": 1}}, 1))
        OUT["A2"] = self.delta(l0)
        # A4 more-context
        cm = self.conv(b, project=p)
        st, d = self.say(b, cm, "Is the pacing of the coffee scene right? (fictional)", f31(mc_spec(["Need " + S3])))
        a = self.last(d)
        self.assertEqual(a["grounding"]["contract"]["context_requests"], [S3], a)
        self.queue(f31(mc_spec([])))
        l0, n0 = self.ledger(), len(self.payloads())
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cm}/messages/{a['id']}/more-context", {"refs": [S3]})
        self.assertEqual(st, 201, d)
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"more_context": {"sent": 1}}, 1))
        OUT["A4"] = self.delta(l0)
        # A5 specialist batch of 2
        p2, tids = self.pair(b)
        l0, n0 = self.ledger(), len(self.payloads())
        pv, bt, _ = self.go(b, p2, tids, ["storyboard_add", "shot_list_add"])
        self.assertEqual((bt["status"], bt["calls_made"]), ("finished", 2), bt)
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"specialist_run": {"sent": 2}}, 2))
        OUT["A5"] = self.delta(l0)
        # bridge: never counted
        p3, t3 = self.pair(b)
        l0 = self.ledger()
        self.go(b, p3, t3, ["storyboard_add", "shot_list_add"], "bridge")
        self.assertEqual(self.delta(l0), {})
        self.check_batches()

    def test_g1_failures(self):
        b = self.ws()
        cid = self.conv(b)
        # A6a transport failure: counted, one attempted call
        l0, n0 = self.ledger(), len(self.payloads())
        st, d = self.say(b, cid, "One idea (fictional).", FAIL)
        self.assertEqual(st, 201, d)
        self.assertEqual(self.last(d)["status"], "failed")
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"conversation": {"failed": 1}}, 1))
        OUT["A6a"] = self.delta(l0)
        # A7a unavailable: released, nothing sent
        l0, n0 = self.ledger(), len(self.payloads())
        st, d = self.say(b, cid, "Another idea (fictional).", UNAVAILABLE)
        self.assertEqual(self.last(d)["status"], "failed")
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"conversation": {"released": 1}}, 0))
        OUT["A7a"] = self.delta(l0)
        # A6b batch of 2, run 1 fails in transport
        p, tids = self.pair(b)
        pv = self.preview(b, p, tids)
        self.queue(FAIL, rep("shot_list_add"))
        l0, n0 = self.ledger(), len(self.payloads())
        bt = self.confirm(b, p, pv, tids)
        self.assertEqual(([r["state"] for r in bt["runs"]], bt["status"], bt["calls_made"]), (["failed", "not_run"], "stopped", 1), bt)
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"specialist_run": {"failed": 1, "released": 1}}, 1))
        OUT["A6b"] = self.delta(l0)
        # D4 identities unchanged; next refused; a fresh preview has the same identity and finishes
        ids0 = [r["identity"] for r in self.db().execute("SELECT identity FROM specialist_runs WHERE batch_id=? ORDER BY position", (bt["id"],))]
        self.assertEqual(ids0, [r["identity"] for r in pv["runs"]])
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/next", {"batch_id": bt["id"]})
        self.assertEqual(st, 409, e)
        pv2 = self.preview(b, p, tids)
        self.assertEqual([r["identity"] for r in pv2["runs"]], ids0)
        self.queue(rep("storyboard_add"), rep("shot_list_add"))
        bt2 = self.confirm(b, p, pv2, tids)
        self.assertEqual((bt2["status"], bt2["calls_made"]), ("finished", 2), bt2)
        ids1 = [r["identity"] for r in self.db().execute("SELECT identity FROM specialist_runs WHERE batch_id=? ORDER BY position", (bt["id"],))]
        self.assertEqual(ids1, ids0)
        OUT["D4"] = {"identities_unchanged": True, "next_http": st, "fresh_batch": bt2["status"]}
        # A7b batch of 1, runtime unavailable
        p2, t2 = self.pair(b)
        pv = self.preview(b, p2, t2[:1])
        self.queue(UNAVAILABLE)
        l0, n0 = self.ledger(), len(self.payloads())
        bt = self.confirm(b, p2, pv, t2[:1])
        self.assertEqual((bt["calls_made"], bt["runs"][0]["state"]), (0, "failed"), bt)
        self.assertEqual((self.delta(l0), len(self.payloads()) - n0), ({"specialist_run": {"released": 1}}, 0))
        OUT["A7b"] = self.delta(l0)
        self.check_batches()

    # ---------------------------------------------------------------- G3 import parity
    def placeholder_task(self, b, p):
        cid = self.conv(b, project=p)
        self.queue(f2c(specialists=[("script", "Instagram caption")]))
        d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": MENU, "assistance": "discuss"})[1]
        m = self.last(d)
        um = [x for x in d["messages"] if x["role"] == "user"][-1]["id"]
        st, r = self.call("POST", f"/api/brands/{b}/premise-holds/{m['hold']['premises'][0]['hold_id']}/resolve", {"action": "placeholder"})
        self.assertEqual(st, 200, r)
        st, wr = self.call("POST", f"/api/brands/{b}/projects/{p}/agency/requests", {"conversation_id": cid, "message_id": um, "responsibilities": ["script"]})
        self.assertEqual(st, 201, wr)
        return wr["tasks"][0]["id"]

    def held_mark(self, b, p, tid):
        """No route places a held mark on an existing task: placed directly (a fictional pending hold of this workspace)."""
        cid = self.conv(b, project=p)
        self.queue(f2c())
        d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages",
                      {"text": "Draft a reel script announcing our weekend pottery workshop.", "assistance": "discuss"})[1]
        hid = self.last(d)["hold"]["premises"][0]["hold_id"]
        Base._fill += 1
        self.db().execute("INSERT INTO premise_marks (id, brand_id, project_id, hold_id, ref_table, ref_id, created_at) VALUES (?,?,?,?,?,?,?)",
                          (f"pm_{Base._fill:016x}", b, p, hid, "office_tasks", tid, "2026-12-13T00:00:00.000+00:00"))

    def marks(self, pid):
        return self.db().execute("SELECT count(*) FROM premise_marks WHERE ref_table='proposals' AND ref_id=?", (pid,)).fetchone()[0]

    def bridge_run(self, b, p, tid):
        pv = self.preview(b, p, [tid], "bridge")
        self.assertTrue(pv["eligible"], pv)
        return self.confirm(b, p, pv, [tid], "bridge")["runs"][0]

    def import_on(self, route, b, p, run, key):
        text = rep(key).replace("{request_id}", run["request_id"])
        if route == "ordinary":
            st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests/{run['request_id']}/import",
                              {"text": text, "declared_runtime": DECL})
        else:
            st, d = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/import",
                              {"run_id": run["id"], "text": text, "declared_runtime": DECL})
        pp = self.db().execute("SELECT id, status, errors FROM proposals WHERE request_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1",
                               (run["request_id"],)).fetchone()
        return st, dict(pp) if pp else None

    def test_g3_import_parity(self):
        b = self.ws()
        res = {}
        for route in ("ordinary", "run"):
            # B1 placeholder
            p = self.proj(b)
            t = self.placeholder_task(b, p)
            run = self.bridge_run(b, p, t)
            st, pp = self.import_on(route, b, p, run, "script_update")
            self.assertEqual((st, pp["status"]), (201, "proposed"), pp)
            self.assertGreater(self.marks(pp["id"]), 0, route)
            res.setdefault("B1", {})[route] = "placeholder"
            # B2 held after the package
            p = self.proj(b)
            t = self.route(b, p, ["script"])["script"]
            run = self.bridge_run(b, p, t)
            self.held_mark(b, p, t)
            rev = self.draft(b, p)["revision"]
            st, pp = self.import_on(route, b, p, run, "script_update")
            self.assertEqual(pp["status"], "invalid", pp)
            self.assertIn("held", pp["errors"])
            self.assertEqual(self.draft(b, p)["revision"], rev)
            res.setdefault("B2", {})[route] = pp["status"]
            # B3 stale: the founder edits the plan after the package
            p = self.proj(b)
            t = self.route(b, p, ["script"])["script"]
            run = self.bridge_run(b, p, t)
            pl = self.draft(b, p)
            ct = pl["content"]
            ct["script"]["scenes"][2]["visual"] = "A slower pour (fictional founder edit)."
            st, d = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                              {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
            self.assertEqual(st, 200, d)
            st, pp = self.import_on(route, b, p, run, "script_update")
            self.assertEqual((st, pp["status"]), (409, "invalid"), (route, pp))
            res.setdefault("B3", {})[route] = [st, pp["status"]]
            # B4 locked scene
            p = self.proj(b)
            t = self.route(b, p, ["script"])["script"]
            run = self.bridge_run(b, p, t)
            st, pp = self.import_on(route, b, p, run, "script_locked")
            self.assertEqual(pp["status"], "invalid", pp)
            res.setdefault("B4", {})[route] = pp["status"]
        # B5a W2-B (non-run) request for a held task: refused, nothing created
        p = self.proj(b)
        t = self.route(b, p, ["script"])["script"]
        self.held_mark(b, p, t)
        pl = self.draft(b, p)
        n0 = self.n("ai_requests")
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests",
                          {"task": "script", "request": "Revise (fictional).", "plan_id": pl["id"], "plan_revision": pl["revision"],
                           "include": {"brand": False, "brief": False, "direction": False, "annotations": False}, "references": [],
                           "office_task_id": t})
        self.assertEqual((st, self.n("ai_requests")), (409, n0), e)
        self.assertIn("held", e["error"])
        res["B5a"] = st
        # B5b W2-B (non-run) request for a placeholder task, under a role delegation: the imported proposal is marked
        p = self.proj(b)
        t = self.placeholder_task(b, p)
        st, dl = self.call("POST", f"/api/brands/{b}/delegations",
                           {"responsibility": "script", "mode": "delegated", "task": "script work (fictional)", "assignee_kind": "role",
                            "assignee": "copywriting", "operations": ["update"], "project_id": p})
        self.assertEqual(st, 201, dl)
        pl = self.draft(b, p)
        st, rq = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests",
                           {"task": "script", "request": "Revise (fictional).", "plan_id": pl["id"], "plan_revision": pl["revision"],
                            "include": {"brand": False, "brief": False, "direction": False, "annotations": False}, "references": [],
                            "office_task_id": t})
        self.assertEqual(st, 201, rq)
        st, pp = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/requests/{rq['id']}/import",
                           {"text": rep("script_update").replace("{request_id}", rq["id"]), "declared_runtime": DECL})
        self.assertEqual((st, pp["status"]), (201, "proposed"), pp)
        self.assertGreater(self.marks(pp["id"]), 0)
        res["B5b"] = "placeholder"
        OUT.update(res)
        self.check_batches()

    # ---------------------------------------------------------------- G4 drafts
    def test_g4_drafts(self):
        res = {}
        for tr in ("integrated", "bridge"):
            b = self.ws()
            p = self.proj(b)
            t = self.route(b, p, ["script"])["script"]
            _, bt, _ = self.go(b, p, [t], ["script_update"], tr)
            self.reject(b, p, bt["runs"][0]["proposal"]["id"])
            # C1 identical op again: refused by fingerprint
            t2 = self.route(b, p, ["script"], text="Another pass on the script (fictional).")["script"]
            _, bt, _ = self.go(b, p, [t2], ["script_update"], tr)
            pp = self.proposal(b, p, bt["runs"][0]["proposal"]["id"])
            self.assertEqual(pp["status"], "invalid", pp)
            self.assertIn("repeats a change you rejected", json.dumps(pp["errors"]))
            res[f"C1/{tr}"] = pp["status"]
            # C3 a reworded repeat is not detected (documented limitation)
            t3 = self.route(b, p, ["script"], text="A third pass on the script (fictional).")["script"]
            pv = self.preview(b, p, [t3], tr)
            reworded = json.loads(rep("script_update"))
            reworded["ops"][0]["changes"]["voiceover"] = "Slowly shaped by hand (fictional)."
            if tr == "integrated":
                self.queue(json.dumps(reworded))
                bt = self.confirm(b, p, pv, [t3])
            else:
                bt = self.confirm(b, p, pv, [t3], "bridge")
                run = bt["runs"][0]
                st, bt = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs/import",
                                   {"run_id": run["id"], "text": json.dumps(reworded).replace("{request_id}", run["request_id"]),
                                    "declared_runtime": DECL})
                self.assertEqual(st, 201, bt)
            self.assertEqual(bt["runs"][0]["proposal"]["status"], "proposed", bt)
            res[f"C3/{tr}"] = "proposed (limitation: semantic repeats are not detected)"
            # C2 canaries: rejected and unapproved drafts upstream, downstream run-without, nothing in any payload or package
            p2 = self.proj(b, scenes=False)
            ts = self.route(b, p2, ["script", "storyboard"])
            _, bt, _ = self.go(b, p2, [ts["script"]], ["script_add_rejected"], tr)
            self.reject(b, p2, bt["runs"][0]["proposal"]["id"])
            t5 = self.route(b, p2, ["script"], text="Script again (fictional).")["script"]
            self.go(b, p2, [t5], ["script_add_unapproved"], tr)
            st, rw = self.call("POST", f"/api/brands/{b}/projects/{p2}/office/tasks/{ts['storyboard']}/run-without",
                               {"upstream_task_id": ts["script"]})
            self.assertEqual(st, 201, rw)
            n0 = len(self.payloads())
            _, bt, pk = self.go(b, p2, [ts["storyboard"]], ["storyboard_add"], tr)
            blob = json.dumps(self.sent(n0)) + json.dumps(pk)
            self.assertEqual((blob.count(REJECTED), blob.count(UNAPPROVED)), (0, 0))
            res[f"C2/{tr}"] = 0
        OUT.update(res)
        self.check_batches()

    # ---------------------------------------------------------------- G5 replays
    def test_g5_replays(self):
        b = self.ws()
        res = {}
        # D1 same key twice: one batch, no new calls
        p, tids = self.pair(b)
        pv = self.preview(b, p, tids)
        self.queue(rep("storyboard_add"), rep("shot_list_add"))
        st, bt = self.confirm_key(b, p, pv, tids, "integrated", "key-d1-0001")
        self.assertEqual(st, 201, bt)
        n0, l0 = len(self.payloads()), self.ledger()
        st, bt2 = self.confirm_key(b, p, pv, tids, "integrated", "key-d1-0001")
        self.assertEqual((st, bt2["id"], bt2.get("replayed"), len(self.payloads()) - n0, self.delta(l0)), (200, bt["id"], True, 0, {}))
        res["D1"] = {"second_http": st, "replayed": True, "new_calls": 0}
        # D2 same key, different body
        st, e = self.confirm_key(b, p, pv, tids[:1], "integrated", "key-d1-0001")
        self.assertEqual((st, len(self.payloads()) - n0), (409, 0), e)
        res["D2"] = st
        # D3 four concurrent confirms with one key
        p2, t2 = self.pair(b)
        pv = self.preview(b, p2, t2)
        self.queue(*[rep(k) for k in ("storyboard_add", "shot_list_add")] * 4)
        n0 = len(self.payloads())
        got = []

        def hit():
            got.append(self.confirm_key(b, p2, pv, t2, "integrated", "key-d3-0001"))
        ths = [threading.Thread(target=hit) for _ in range(4)]
        for th in ths:
            th.start()
        for th in ths:
            th.join()
        self.assertEqual(sorted(st for st, _ in got), [200, 200, 200, 201], got)
        self.assertEqual(len({d["id"] for _, d in got}), 1)
        nb = self.db().execute("SELECT count(*) FROM specialist_batches WHERE project_id=?", (p2,)).fetchone()[0]
        self.assertEqual((nb, len(self.payloads()) - n0), (1, 2))
        res["D3"] = {"batches": nb, "fixture_calls": 2}
        # D5 a bridge reply imported twice through the run route
        p3 = self.proj(b)
        t3 = self.route(b, p3, ["script"])["script"]
        pv = self.preview(b, p3, [t3], "bridge")
        run = self.confirm(b, p3, pv, [t3], "bridge")["runs"][0]
        body = {"run_id": run["id"], "text": rep("script_update").replace("{request_id}", run["request_id"]), "declared_runtime": DECL}
        st1, _ = self.call("POST", f"/api/brands/{b}/projects/{p3}/specialist-runs/import", body)
        st2, e = self.call("POST", f"/api/brands/{b}/projects/{p3}/specialist-runs/import", body)
        n = self.db().execute("SELECT count(*) FROM proposals WHERE request_id=?", (run["request_id"],)).fetchone()[0]
        self.assertEqual((st1, st2, n), (201, 409, 1), e)
        res["D5"] = {"second_http": st2, "proposals_for_request": n}
        OUT.update(res)
        self.check_batches()


# ---------------------------------------------------------------- G2 the cap (each in its own server: the ledger is append-only)
class CapA9a(Base, unittest.TestCase):
    def test_a9a_batch_over_cap(self):
        b = self.ws()
        p = self.proj(b)
        ts = self.route(b, p, ["storyboard", "shot_list", "sound"], text="Three jobs (fictional).")
        tids = [ts["storyboard"], ts["shot_list"], ts["sound"]]
        self.fill_to(DAILY_CAP - 2)
        pv = self.preview(b, p, tids)
        self.assertEqual((pv["refused"] or {}).get("code"), "daily_cap", pv)
        n0, nb = len(self.payloads()), self.n("specialist_batches")
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs",
                          {"transport": "integrated", "task_ids": tids, "preview_digest": pv["digest"], "expected_calls": pv["calls"]})
        self.assertEqual((st, self.n("specialist_batches"), len(self.payloads()) - n0, self.counted()), (409, nb, 0, DAILY_CAP - 2), e)
        OUT["A9a"] = {"http": st, "created": 0, "fixture_calls": 0}


class CapA9b(Base, unittest.TestCase):
    def test_a9b_mixed_routes_stop_at_cap(self):
        b = self.ws()
        p = self.proj(b)
        cid = self.conv(b)
        st, d = self.say(b, cid, "One idea (fictional).", f2c() + "\nHope this helps.")
        unread = self.last(d)
        cm = self.conv(b, project=p)
        st, d = self.say(b, cm, "Is the coffee scene paced right? (fictional)", f31(mc_spec(["Need " + S3])))
        mc = self.last(d)
        p2, tids = self.pair(b)
        p3, t3 = self.pair(b)
        self.fill_to(DAILY_CAP - 2)
        n0 = len(self.payloads())
        _, bt, _ = self.go(b, p2, tids, ["storyboard_add", "shot_list_add"])
        self.assertEqual((bt["status"], self.counted()), ("finished", DAILY_CAP), bt)
        self.queue(f2c(), f2c(), f31(mc_spec([])), rep("storyboard_add"))
        codes = [self.say(b, cid, "More (fictional).", f2c())[0],
                 self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages/{unread['id']}/retry", {})[0],
                 self.call("POST", f"/api/brands/{b}/conversations/{cm}/messages/{mc['id']}/more-context", {"refs": [S3]})[0]]
        pv = self.preview(b, p3, t3[:1])
        self.assertEqual((pv["refused"] or {}).get("code"), "daily_cap", pv)
        codes.append(self.call("POST", f"/api/brands/{b}/projects/{p3}/specialist-runs",
                               {"transport": "integrated", "task_ids": t3[:1], "preview_digest": pv["digest"], "expected_calls": 1})[0])
        self.assertEqual((codes, len(self.payloads()) - n0, self.counted()), ([429, 429, 429, 409], 2, DAILY_CAP))
        OUT["A9b"] = {"then_http": codes, "fixture_calls": 2, "counted": DAILY_CAP}
        self.check_batches()


class CapA10a(Base, unittest.TestCase):
    def test_a10a_concurrent_messages(self):
        b = self.ws()
        cids = [self.conv(b) for _ in range(6)]
        self.fill_to(DAILY_CAP - 1)
        self.queue(*[f2c("Idea (fictional).")] * 6)
        n0, got = len(self.payloads()), []
        ths = [threading.Thread(target=lambda c=c: got.append(self.call("POST", f"/api/brands/{b}/conversations/{c}/messages",
                                                                         {"text": "Idea? (fictional)", "assistance": "discuss"})[0]))
               for c in cids]
        for th in ths:
            th.start()
        for th in ths:
            th.join()
        self.assertEqual((len(self.payloads()) - n0, self.counted()), (1, DAILY_CAP), got)
        OUT["A10a"] = {"statuses": sorted(got), "fixture_calls": 1, "counted": self.counted()}


class CapA10b(Base, unittest.TestCase):
    def test_a10b_batch_and_messages_concurrently(self):
        b = self.ws()
        p, tids = self.pair(b)
        pv = self.preview(b, p, tids[:1])
        cids = [self.conv(b) for _ in range(4)]
        self.fill_to(DAILY_CAP - 1)
        self.queue(*[rep("storyboard_add")] * 5)
        n0, got = len(self.payloads()), []
        jobs = [lambda: got.append(("batch", self.call("POST", f"/api/brands/{b}/projects/{p}/specialist-runs",
                                                       {"transport": "integrated", "task_ids": tids[:1], "preview_digest": pv["digest"],
                                                        "expected_calls": 1})[0]))]
        jobs += [lambda c=c: got.append(("msg", self.call("POST", f"/api/brands/{b}/conversations/{c}/messages",
                                                          {"text": "Idea? (fictional)", "assistance": "discuss"})[0])) for c in cids]
        ths = [threading.Thread(target=j) for j in jobs]
        for th in ths:
            th.start()
        for th in ths:
            th.join()
        self.assertEqual((len(self.payloads()) - n0, self.counted()), (1, DAILY_CAP), got)
        OUT["A10b"] = {"statuses": sorted(got), "fixture_calls": 1, "counted": self.counted()}
        self.check_batches()


if __name__ == "__main__":
    unittest.main()

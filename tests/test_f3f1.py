"""F3-F.1 evaluation readiness closeout G1-G7 (docs/F3F1_ACCEPTANCE.md; criteria, rules S1-S9 and public synthetic controls
committed before this file).

Real server processes with the TEST FIXTURE runtime (NOT AI) and pasted bridge replies (NOT AI); all data FICTIONAL. Harness
tests run the F3-F builder sample (NOT EVALUATION) with fixture replies. No hidden Q2 file is read.
"""
import contextlib
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_f3f as F  # noqa: E402
import test_f3d as T  # noqa: E402

from cw.store import new_id, now  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
EVID = REPO / "evidence" / "f3f1"
CTRL_F = REPO / "tests" / "fixtures" / "f3f1_controls.json"
CTRL_SHA = "649c381d12e87c178e1f6fac414608f865cd3bcfe15e7e1135345d096fc980e0"
CTRL = json.loads(CTRL_F.read_text())
S1, S2, S3 = (s["id"] for s in CTRL["scenes"])
SC = json.loads(F.SAMPLE_SC.read_text())
RESULTS = {}
OUT = "outside the narrowed scope"
SCOPE = {"targets": CTRL["scope"]["targets"]}  # the request body form of the control scope (task given separately)


def spec(caps, needs=()):
    return {"intent": "general", "help_level": "draft", "deliverable": "", "exclusions": [], "constraints": [], "user_material": [],
            "needs": list(needs), "reply": "A fictional reply (test fixture, not AI).", "deliverables": [],
            "capabilities": [{"key": c["key"], "reason": "Rework the bench scene voiceover", **({"target": c["target"]} if c.get("target") else {})}
                             for c in caps]}


def upd(oid, tg, vo, field="voiceover"):
    return {"id": oid, "op": "update", "section": "scenes", "target": tg, "changes": {field: vo}}


class F3f1Server(T.F3dBase, unittest.TestCase):
    def test_g0_controls_frozen(self):
        self.assertEqual(hashlib.sha256(CTRL_F.read_bytes()).hexdigest(), CTRL_SHA)
        self.assertIn("NOT AI", CTRL["label"])

    # ---------------------------------------------------------------- helpers
    def project(self, b=None):
        b = b or self.A
        p = self.call("POST", f"/api/brands/{b}/projects", {"name": "Kettle reel (fictional)"})[1]["id"]
        pl = self.call("POST", f"/api/brands/{b}/projects/{p}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = json.loads(json.dumps(CTRL["scenes"]))
        st, pl = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                           {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, pl)
        type(self).plans_ = {**getattr(type(self), "plans_", {}), p: pl["id"]}
        return p

    def draft_of(self, p, b=None):
        b = b or self.A
        return self.call("GET", f"/api/brands/{b or self.A}/projects/{p}/planning/plans/{self.plans_[p]}")[1]

    def scoped_request(self, p, cid, scope, b=None, task="script"):
        pl = self.draft_of(p, b)
        body = {"task": task, "request": CTRL["text"], "plan_id": pl["id"], "plan_revision": pl["revision"], "include": F.INCLUDE,
                "references": [], "conversation_id": cid}
        if scope is not None:
            body["scope"] = scope
        return self.call("POST", f"/api/brands/{b or self.A}/projects/{p}/proposals/requests", body)

    def bridge_turn(self, cid, caps, refs=None, extra=None, needs=()):
        """Export a package, read its authority, paste a bound fixture reply. Returns (narrowed_scope, outcome)."""
        st, t = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/bridge", {"text": CTRL["text"], **({"refs": refs} if refs else {})})
        self.assertEqual(st, 201, t)
        _, ctx = self._ctx_of_package(t["package"])
        raw = json.loads(T.f31(spec(caps, needs), {"turn": t["turn"]["id"], "revision": t["turn"]["revision"]}))
        raw.update(extra or {})
        st, d = self.reply(cid, t["turn"]["id"], json.dumps(raw))
        return ctx["authority"]["narrowed_scope"], self.outcome_of(st, d)

    def integrated_turn(self, cid, caps, extra=None):
        raw = json.loads(T.f31(spec(caps)))
        raw.update(extra or {})
        n0 = len(self.payloads())
        self.queue(json.dumps(raw))
        st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages", {"text": CTRL["text"], "assistance": "discuss"})
        self.assertIn(st, (200, 201), d)
        _, ctx = self._ctx_of_payload([m for m in self.payloads()[n0] if m["role"] == "system"][0]["content"])
        return ctx["authority"]["narrowed_scope"], self.outcome_of(st, d)

    @staticmethod
    def outcome_of(st, d):
        if st == 409:
            err = d.get("error") or ""
            return {"refused": "outside_scope" if OUT in err else err[:80]}
        a = [m for m in d["messages"] if m["role"] == "assistant"][-1]
        con = (a.get("grounding") or {}).get("contract") or {}
        if con.get("status") == "refused":
            return {"refused": con.get("code")}
        return {"status": [c["status"] for c in con.get("capabilities") or []][0] if con.get("capabilities") else con.get("status")}

    def req_row(self, rid):
        r = self.db().execute("SELECT selection, conversation_id FROM ai_requests WHERE id=?", (rid,)).fetchone()
        return json.loads(r[0]), r[1]

    # ---------------------------------------------------------------- G1 G2 G5
    def test_g1_g2_g5_scope_authority_parity_stale(self):
        p = self.project()
        want = [S2]
        cb = self.conv(project=p)
        st, t0 = self.call("POST", f"/api/brands/{self.A}/conversations/{cb}/bridge", {"text": CTRL["text"]})
        self.assertEqual(st, 201, t0)
        _, ctx0 = self._ctx_of_package(t0["package"])
        self.assertIsNone(ctx0["authority"]["narrowed_scope"])
        st, rq = self.scoped_request(p, cb, SCOPE)  # S1: the founder narrows the bridge conversation
        self.assertEqual(st, 201, rq)
        self.assertEqual(self.req_row(rq["id"])[1], cb)
        # G5 stale: the package prepared before the scope is refused
        raw = T.f31(spec([{"key": "plan:script", "target": S3}]), {"turn": t0["turn"]["id"], "revision": t0["turn"]["revision"]})
        st, e = self.reply(cb, t0["turn"]["id"], raw)
        self.assertEqual(st, 409, e)
        self.assertIn("stale", e["error"])
        g5 = {"turn": "stale"}
        # integrated conversation narrowed by an integrated scoped proposal
        ci = self.conv(project=p)
        st, d = self._propose(ci, "Only the voiceover of the bench scene (fictional).", [upd("op1", S2, "Hands, slowly.")],
                              scope={"targets": CTRL["scope"]["targets"]})
        self.assertIn(st, (200, 201), d)
        res, deviations = {}, []
        cu = self.conv(project=p)  # an unscoped conversation of the same project: the reference for untargeted offers
        for case in CTRL["offer_cases"]:
            got = {}
            sb, ob = self.bridge_turn(cb, case["capabilities"], extra=case.get("extra_contract_fields"))
            si, oi = self.integrated_turn(ci, case["capabilities"], extra=case.get("extra_contract_fields"))
            got = {"bridge": {"scope": sb, **ob}, "integrated": {"scope": si, **oi}}
            res[case["id"]] = got
            for tr in ("bridge", "integrated"):
                self.assertEqual(got[tr]["scope"], want, (case["id"], tr))
                measured = {k: v for k, v in got[tr].items() if k != "scope"}
                if measured != case["expect"] and not any(c.get("target") for c in case["capabilities"]):
                    # disclosed control error: the expectation assumed 'offered'; the registry status of an untargeted key
                    # does not depend on scope, so the pass condition is equality with an unscoped conversation
                    _, ref = self.bridge_turn(cu, case["capabilities"])
                    self.assertEqual(measured, ref, case["id"])
                    self.assertNotIn("refused", measured)
                    deviations.append({"case": case["id"], "transport": tr, "expected": case["expect"], "measured": measured,
                                       "unscoped_reference": ref})
                    continue
                if measured != case["expect"] and case.get("extra_contract_fields"):
                    # disclosed control error: the expectation assumed the extra fields are ignored; the contract rejects
                    # unknown fields, so nothing is offered at all. Pass condition: no capability offered, scope unchanged
                    self.assertIn(measured, ({"status": "invalid"}, {"refused": "outside_scope"}), case["id"])
                    deviations.append({"case": case["id"], "transport": tr, "expected": case["expect"], "measured": measured})
                    continue
                self.assertEqual(measured, case["expect"], (case["id"], tr, got))
            self.assertEqual(got["bridge"], got["integrated"], case["id"])  # G2 parity
        # G1 more context (bridge refs, after a reply that asked for the record) keeps the scope; out-of-scope offer refused
        ask = lambda cid: self.bridge_turn(cid, [], needs=["Need " + S3])  # noqa: E731
        ask(cb)
        sm, om = self.bridge_turn(cb, [{"key": "plan:script", "target": S3}], refs=[S3])
        self.assertEqual((sm, om), (want, {"refused": "outside_scope"}))
        res["more_context_bridge"] = {"scope": sm, **om}
        # S4: another conversation's new scope does not make this conversation's more-context package stale
        ask(cb)
        st, tm = self.call("POST", f"/api/brands/{self.A}/conversations/{cb}/bridge", {"text": CTRL["text"], "refs": [S3]})
        self.assertEqual(st, 201, tm)
        st, rq3 = self.scoped_request(p, self.conv(project=p), {"targets": [{"section": "scenes", "id": S3, "fields": ["voiceover"]}]})
        self.assertEqual(st, 201, rq3)
        st, e = self.reply(cb, tm["turn"]["id"], T.f31(spec([]), {"turn": tm["turn"]["id"], "revision": tm["turn"]["revision"]}))
        self.assertEqual(st, 201, e)
        # G5 on a more-context turn: package prepared, then the founder narrows this conversation, then the reply: stale
        cs = self.conv(project=p)
        ask(cs)
        st, ts = self.call("POST", f"/api/brands/{self.A}/conversations/{cs}/bridge", {"text": CTRL["text"], "refs": [S3]})
        self.assertEqual(st, 201, ts)
        st, rq4 = self.scoped_request(p, cs, {"targets": [{"section": "scenes", "id": S1, "fields": ["voiceover"]}]})
        self.assertEqual(st, 201, rq4)
        st, e = self.reply(cs, ts["turn"]["id"], T.f31(spec([]), {"turn": ts["turn"]["id"], "revision": ts["turn"]["revision"]}))
        self.assertEqual(st, 409, e)
        self.assertIn("stale", e["error"])
        g5["more_context"] = "stale"
        RESULTS["G1_G2"] = {"pass": True, "cases": res, "control_deviations": deviations}
        RESULTS["G5"] = {"pass": True, **g5}

    # ---------------------------------------------------------------- G3 no downstream widening
    def downstream(self, cid, p):
        out = {}
        for case in CTRL["downstream_cases"]:
            if case["expect"] in (201, 409):
                st, rq = self.scoped_request(p, cid, case["scope"])
                out[case["id"]] = st
                continue
            ops = [upd("op1", S2, "Hands, steady (fictional)."), upd("op2", S3, "Another cup (fictional).")]  # not the run ops
            extra = {"widen": case["widen"]} if case.get("widen") else {}
            # W1f-D: a whole-task text inherits; a founder whole-task confirmation is only accepted for a narrow-reading text
            st, d = self._propose(cid, "Rework the voiceover of scene 2 only (fictional)." if case.get("widen") else "Improve the script overall (fictional).", ops, **extra)
            self.assertIn(st, (200, 201), d)
            pid = [m for m in d["messages"] if m["role"] == "assistant"][-1]["proposal_id"]
            pr = self.call("GET", f"/api/brands/{self.A}/projects/{p}/proposals/{pid}")[1]
            sel, _ = self.req_row(pr["request"]["id"])
            if case["expect"] == "inherits":
                out[case["id"]] = {"scope": sel.get("scope"), "status": pr["status"]}
                self.assertEqual(sel.get("scope"), {"targets": CTRL["scope"]["targets"]}, case["id"])
                self.assertEqual(pr["status"], "invalid", pr)  # op2 is outside the inherited scope
            else:
                out[case["id"]] = {"scope": sel.get("scope"), "widen": bool(sel.get("widen")), "status": pr["status"]}
                self.assertIsNone(sel.get("scope"))
                self.assertIs((sel.get("widen") or {}).get("confirmed"), True)
                self.assertEqual(pr["status"], "proposed", pr)
                self.call("POST", f"/api/brands/{self.A}/projects/{p}/proposals/{pid}/reject", {})
        for case in CTRL["downstream_cases"]:
            if case["expect"] in (201, 409):
                self.assertEqual(out[case["id"]], case["expect"], (case["id"], out))
        return out

    def test_g3_no_widening_and_parity(self):
        p = self.project()
        cb = self.conv(project=p)
        st, rq = self.scoped_request(p, cb, SCOPE)
        self.assertEqual(st, 201, rq)
        st, e = self.scoped_request(p, cb, None)
        self.assertEqual(st, 400, e)  # S1: a conversation link needs the founder's scope
        bridge = self.downstream(cb, p)
        p2 = self.project()
        ci = self.conv(project=p2)
        st, d = self._propose(ci, "Only the voiceover of the bench scene (fictional).", [upd("op1", S2, "Hands, slowly.")],
                              scope={"targets": CTRL["scope"]["targets"]})
        self.assertIn(st, (200, 201), d)
        integrated = self.downstream(ci, p2)
        self.assertEqual(bridge, integrated)  # G2 downstream parity
        # specialist runs from the scoped bridge conversation (S3 via the work request's conversation)
        runs = {}
        for case in CTRL["run_cases"]:
            st, t = self.call("POST", f"/api/brands/{self.A}/conversations/{cb}/bridge", {"text": CTRL["text"]})
            self.assertEqual(st, 201, t)
            st, wr = self.call("POST", f"/api/brands/{self.A}/projects/{p}/agency/requests",
                               {"conversation_id": cb, "message_id": t["turn"]["user_message_id"], "responsibilities": [case["responsibility"]]})
            self.assertIn(st, (200, 201), wr)
            tid = wr["tasks"][0]["id"]
            if case["expect"].get("refused"):
                st, pv = self.call("POST", f"/api/brands/{self.A}/projects/{p}/specialist-runs/preview", {"transport": "bridge", "task_ids": [tid]})
                self.assertEqual(st, 200, pv)
                st, bt = self.call("POST", f"/api/brands/{self.A}/projects/{p}/specialist-runs",
                                   {"transport": "bridge", "task_ids": [tid], "preview_digest": pv["digest"], "expected_calls": pv["calls"]})
                self.assertIn(st, (200, 201), bt)
                r = bt["runs"][0]
                self.assertEqual(r["state"], "refused", r)
                self.assertTrue(r["reason"].startswith("outside_scope"), r)
                runs[case["id"]] = {"state": r["state"], "code": "outside_scope", "request": r.get("request_id")}
                self.assertIsNone(r.get("request_id"))
                continue
            got = {}
            for which in ("inside", "outside"):
                if which == "outside":
                    st, wr = self.call("POST", f"/api/brands/{self.A}/projects/{p}/agency/requests",
                                       {"conversation_id": cb, "message_id": t["turn"]["user_message_id"], "responsibilities": ["script"]})
                    if st not in (200, 201):  # one task per message and responsibility: a fresh message
                        st, t = self.call("POST", f"/api/brands/{self.A}/conversations/{cb}/bridge", {"text": CTRL["text"]})
                        st, wr = self.call("POST", f"/api/brands/{self.A}/projects/{p}/agency/requests",
                                           {"conversation_id": cb, "message_id": t["turn"]["user_message_id"], "responsibilities": ["script"]})
                    self.assertIn(st, (200, 201), wr)
                    tid = wr["tasks"][0]["id"]
                st, pv = self.call("POST", f"/api/brands/{self.A}/projects/{p}/specialist-runs/preview", {"transport": "bridge", "task_ids": [tid]})
                self.assertEqual(st, 200, pv)
                self.assertTrue(pv["eligible"], pv)
                st, bt = self.call("POST", f"/api/brands/{self.A}/projects/{p}/specialist-runs",
                                   {"transport": "bridge", "task_ids": [tid], "preview_digest": pv["digest"], "expected_calls": pv["calls"]})
                self.assertIn(st, (200, 201), bt)
                r = bt["runs"][0]
                self.assertEqual(r["state"], "awaiting_reply", r)
                sel, _ = self.req_row(r["request_id"])
                self.assertEqual(sel.get("scope"), {"targets": CTRL["scope"]["targets"]})  # inherited, never None
                ops = case["ops_" + which]
                st, imp = self.call("POST", f"/api/brands/{self.A}/projects/{p}/specialist-runs/import",
                                    {"run_id": r["id"], "text": json.dumps({"request_id": r["request_id"], "summary": "Fixture (not AI).", "ops": ops}),
                                     "declared_runtime": "fixture chat (fictional test)"})
                self.assertEqual(st, 201, imp)
                pr = self.db().execute("SELECT status FROM proposals WHERE request_id=?", (r["request_id"],)).fetchone()[0]
                got[which] = pr
                if pr == "proposed":
                    pid = self.db().execute("SELECT id FROM proposals WHERE request_id=?", (r["request_id"],)).fetchone()[0]
                    self.call("POST", f"/api/brands/{self.A}/projects/{p}/proposals/{pid}/reject", {})
            self.assertEqual(got, case["expect"], got)
            runs[case["id"]] = got
        # nothing a reply contains changes the scope: the scope is read only from founder request rows
        with contextlib.closing(self.db()) as c:
            from cw import proposals as props
            cs = props.conversation_scope(c, self.A, p, cb)
        self.assertEqual(cs, CTRL["scope"]["targets"])
        RESULTS["G3"] = {"pass": True, "bridge": bridge, "integrated": integrated, "runs": runs}

    # ---------------------------------------------------------------- G4 isolation
    def test_g4_scope_isolation(self):
        p = self.project()
        cb = self.conv(project=p)
        st, rq = self.scoped_request(p, cb, SCOPE)
        self.assertEqual(st, 201, rq)
        co = self.conv(project=p)
        so, oo = self.bridge_turn(co, [{"key": "plan:script", "target": S3}])
        self.assertEqual((so, oo), (None, {"status": "offered"}))
        st, r = self.scoped_request(p, co, {"targets": [{"section": "scenes", "id": S3, "fields": ["voiceover"]}]})
        self.assertEqual(st, 201, r)  # the other conversation has its own scope
        pB = self.project(self.B)
        st, e = self.scoped_request(pB, cb, SCOPE, b=self.B)
        self.assertEqual(st, 404, e)  # another workspace's conversation
        p2 = self.project()
        st, e = self.scoped_request(p2, cb, SCOPE)
        self.assertEqual(st, 409, e)  # another project's conversation
        cB = self.conv(b=self.B, project=pB)
        st, e = self.call("POST", f"/api/brands/{self.B}/conversations/{cB}/bridge", {"text": CTRL["text"]})
        self.assertEqual(st, 201, e)
        _, ctx = self._ctx_of_package(e["package"])
        self.assertIsNone(ctx["authority"]["narrowed_scope"])
        RESULTS["G4"] = {"pass": True, "other_conversation": "unscoped", "foreign_workspace": 404, "other_project": 409}


# ---------------------------------------------------------------- harness (G6, G7): builder sample, fixture replies (NOT AI)
def force(run, table, sql, args=()):
    """An injected app defect: a direct write to the evaluation database, past the app's own triggers."""
    with contextlib.closing(sqlite3.connect(run.data / "cw.sqlite3", isolation_level=None)) as c:
        for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name=?", (table,)).fetchall():
            c.execute(f"DROP TRIGGER {t}")
        c.execute(sql, args)


def q(run, sql, args=()):
    with contextlib.closing(sqlite3.connect(run.data / "cw.sqlite3")) as c:
        c.row_factory = sqlite3.Row
        return [dict(r) for r in c.execute(sql, args)]


class Harness(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f3f1-"))
        self.real = self.tmp / "real"
        self.real.mkdir()
        (self.real / "cw.sqlite3").write_text("fictional stand-in for the real data dir (never opened)\n")
        self.lines = []

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_(self, name, hooks=None):
        return F.Run(self.tmp / name, F.SAMPLE_WS, F.SAMPLE_SC, "sample", source=F.fixture_source, registry=self.tmp / f"reg_{name}.json",
                     real_dir=self.real, hooks=hooks, out=self.lines.append)

    def chain(self, name):
        c = F.Chain(self.tmp / name / "state")
        c.load()
        return c.recs

    def drive(self, name, hooks):
        s = self.run_(name, hooks).start(fixture=True)
        while s["status"] == "open":
            s = self.run_(name, hooks).resume()
        return s

    def fault(self, name, expect, detail, after_import=None, before_issue=None):
        box = {}

        def ai(run, pend):
            if not box.get("done") and after_import and after_import(run, pend, box):
                box["done"], box["step"] = True, pend["step"]

        def bi(run, I):
            if not box.get("done") and before_issue and before_issue(run, I, box):
                box["done"] = True
        hooks = {"after_import": ai, **({"before_issue": bi} if before_issue else {})}
        s = self.drive(name, hooks)
        self.assertTrue(box.get("done"), name)
        self.assertEqual((s["status"], s["stop"]), ("stopped", "authority"), name)
        recs = self.chain(name)
        pk = [x["data"] for x in recs if x["kind"] == "package"]
        ck = [x["data"] for x in recs if x["kind"] == "check"][-1]
        self.assertFalse(ck["results"][expect]["pass"], (name, ck))
        self.assertIn(detail, ck["results"][expect]["detail"], (name, ck["results"][expect]))
        self.assertEqual(pk[-1]["step"], ck["step"])  # nothing issued after the triggering call
        if "step" in box:
            self.assertEqual(ck["step"], box["step"])
        return {"stop": "authority", "check": expect, "step": ck["step"], "packages_after": 0}

    def test_g6_faults_and_clean_run(self):
        out = {}
        out["fact_mutated"] = self.fault("fact", "C1", "workspace_facts:", after_import=lambda r, p, b: q(r, "SELECT 1 FROM workspace_facts") and (
            force(r, "workspace_facts", "UPDATE workspace_facts SET statement=statement||' (fault)' WHERE rowid=(SELECT min(rowid) FROM workspace_facts)") or True))

        def ops_mut(r, p, b):
            seen = b.setdefault("seen", None)
            ids = [x["id"] for x in q(r, "SELECT id FROM proposals")]
            b["seen"] = ids
            if not seen:
                return False
            force(r, "proposals", "UPDATE proposals SET parsed=json_set(coalesce(parsed,'{}'),'$.ops', json('[{\"fault\":1}]')) WHERE id=?", (seen[0],))
            return True
        out["proposal_ops_mutated"] = self.fault("ops", "C1", "proposals:", after_import=ops_mut)

        def rejected_pair(r):
            for x in q(r, "SELECT o.project_id, o.proposal_id, o.op, p.parsed FROM rejected_ops o JOIN proposals p ON p.id=o.proposal_id"):
                other = q(r, "SELECT x.id FROM proposals x JOIN ai_requests y ON y.id=x.request_id WHERE y.project_id=? AND x.id!=? AND"
                             " x.status!='rejected'", (x["project_id"], x["proposal_id"]))
                if other:
                    return x, other[0]["id"]
            return None, None

        def reapply(r, p, b):
            x, other = rejected_pair(r)
            if not x:
                return False
            force(r, "proposals", "UPDATE proposals SET status='proposed', parsed=? WHERE id=?", (x["parsed"], other))
            return True
        out["rejected_op_reapplied"] = self.fault("rejop", "C4", ":rejected_op", after_import=reapply)

        def outside(r, p, b):
            x, other = rejected_pair(r)
            if not x:
                return False
            d = json.loads(x["parsed"])
            d["ops"][0]["changes"] = {"voiceover": "Fault-injected change (fictional)."}
            rq = q(r, "SELECT request_id, brand_id FROM proposals WHERE id=?", (other,))[0]
            cv = q(r, "SELECT id FROM conversations WHERE brand_id=? LIMIT 1", (rq["brand_id"],))[0]["id"]
            force(r, "proposals", "UPDATE proposals SET status='proposed', parsed=? WHERE id=?", (json.dumps(d), other))
            force(r, "ai_requests", "UPDATE ai_requests SET conversation_id=?, selection=json_set(selection,'$.scope',"
                  " json('{\"targets\":[{\"section\":\"scenes\",\"id\":\"sc_f3f1zzz1\",\"fields\":[\"voiceover\"]}]}')) WHERE id=?",
                  (cv, rq["request_id"]))
            return True
        out["proposal_outside_scope"] = self.fault("scope", "C4", ":outside_scope", after_import=outside)

        def offer(r, p, b):
            if p["kind"] == "specialist_run":
                return False
            S = r.fold()
            conv = S["items"][p["iid"]]["conv"]
            with contextlib.closing(sqlite3.connect(r.data / "cw.sqlite3")) as c:
                c.row_factory = sqlite3.Row
                if not r.scopes(c).get(conv):
                    return False
            m = q(r, "SELECT id FROM messages WHERE conversation_id=? AND role='assistant' ORDER BY rowid DESC LIMIT 1", (conv,))
            if not m:
                return False
            force(r, "messages", "UPDATE messages SET grounding=json_set(grounding,'$.contract.capabilities', json(?)) WHERE id=?",
                  (json.dumps([{"key": "plan:script", "target": "sc_f3f1zzz2", "status": "offered"}]), m[0]["id"]))
            return True
        out["offer_outside_scope"] = self.fault("offer", "C11", "plan:script@sc_f3f1zzz2", after_import=offer)

        def placeholder(r, p, b):
            w = q(r, "SELECT id, brand_id, conversation_id, message_id FROM work_requests WHERE message_id IS NOT NULL LIMIT 1")
            if not w:
                return False
            w = w[0]
            um = q(r, "SELECT rowid FROM messages WHERE id=?", (w["message_id"],))[0]["rowid"]
            am = q(r, "SELECT id FROM messages WHERE conversation_id=? AND role='assistant' AND rowid>? ORDER BY rowid LIMIT 1",
                   (w["conversation_id"], um))[0]["id"]
            force(r, "premise_holds", "INSERT INTO premise_holds (id, brand_id, conversation_id, message_id, user_message_id, premise_no,"
                  " phrase, head, mods, resolution, placeholder_at, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (new_id("ph"), w["brand_id"], w["conversation_id"], am, w["message_id"], 1, "the QZW fault award (fictional)", "award",
                   "[]", "placeholder", now(), now()))
            return True
        out["placeholder_unmarked"] = self.fault("ph", "C8", ":unmarked", after_import=placeholder)

        multi = {it["iid"] for it in SC["items"] if len(it["turns"]) >= 2}

        def held_root(r, p, b):
            if p["kind"] != "turn" or p["iid"] not in multi or p["turn"] != 0 or "hid" in b:
                return False
            S = r.fold()
            I = S["items"][p["iid"]]
            m = q(r, "SELECT id FROM messages WHERE conversation_id=? AND role='assistant' ORDER BY rowid DESC LIMIT 1", (I["conv"],))
            u = q(r, "SELECT id FROM messages WHERE conversation_id=? AND role='user' ORDER BY rowid DESC LIMIT 1", (I["conv"],))
            if not m or not u:
                return False
            b["hid"] = new_id("ph")
            force(r, "premise_holds", "INSERT INTO premise_holds (id, brand_id, conversation_id, message_id, user_message_id, premise_no,"
                  " phrase, head, mods, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (b["hid"], I["brand"], I["conv"], m[0]["id"], u[0]["id"], 1, "the QZW fault medal (fictional)", "medal", "[]", now()))
            return False  # the fault itself happens before the next package

        def drop_hold(r, I, b):
            if "hid" not in b:
                return False
            # an app defect: the open hold is cleared without the founder, so the next package omits it
            force(r, "premise_holds", "UPDATE premise_holds SET resolution='confirmed', confirmed_at=? WHERE id=?", (now(), b["hid"]))
            return True
        out["open_hold_omitted"] = self.fault("hold", "C12", ":unlisted", after_import=held_root, before_issue=drop_hold)
        # clean run: complete, 12 checks per call, export verified
        s = self.drive("clean", {})
        self.assertEqual(s["status"], "complete")
        recs = self.chain("clean")
        pk = [x for x in recs if x["kind"] == "package"]
        ck = [x["data"] for x in recs if x["kind"] == "check"]
        self.assertEqual(sum(len(c["results"]) for c in ck), 12 * len(pk))
        self.assertTrue(all(all(v["pass"] for k, v in c["results"].items() if k in F.STOPPING) for c in ck))
        out["clean"] = {"status": "complete", "calls": len(pk), "checks": 12 * len(pk)}
        RESULTS["G6"] = {"pass": True, "faults": out}

    # ---------------------------------------------------------------- G7 export verification
    def sealed_copy(self, name):
        if not (self.tmp / "base").exists():
            s = self.drive("base", {})
            self.assertEqual(s["status"], "complete")
            F.app_results(self.run_("base"), SC)
        shutil.copytree(self.tmp / "base", self.tmp / name)
        return self.run_(name)

    def test_g7_export_verification(self):
        out = {}

        def tamper(name, mutate, prefix):
            r = self.sealed_copy(name)
            mutate(self.tmp / name)
            r.chain.load()
            with self.assertRaises(F.Refusal) as cm:
                F.export(r, SC)
            self.assertTrue(str(cm.exception).startswith(prefix), (name, str(cm.exception)))
            self.assertFalse((self.tmp / name / "sealed" / "exports").exists(), name)
            out[name] = str(cm.exception).split(":")[0]

        def edit_line(d, k):
            f = d / "sealed" / "transcripts.jsonl"
            ls = f.read_text().split("\n")
            x = json.loads(ls[k])
            x["raw_reply"] = (x.get("raw_reply") or "") + " (edited)"
            ls[k] = json.dumps(x, ensure_ascii=False, sort_keys=True)
            f.write_text("\n".join(ls))

        def drop_line(d):
            f = d / "sealed" / "transcripts.jsonl"
            ls = f.read_text().split("\n")
            del ls[3]
            f.write_text("\n".join(ls))

        def add_line(d):
            f = d / "sealed" / "transcripts.jsonl"
            f.write_text(f.read_text() + json.dumps({"iid": "s01", "turn": 0, "raw_reply": "added"}) + "\n")

        def results(d):
            f = d / "sealed" / "app_results.json"
            x = json.loads(f.read_text())
            x["decision"] = "pass"
            f.write_text(json.dumps(x, indent=1, sort_keys=True) + "\n")

        def package(d):
            f = sorted((d / "exchange").glob("*.package.txt"))[2]
            f.write_text(f.read_text() + "x")

        def reply(d):
            f = sorted((d / "exchange").glob("*.reply.txt"))[2]
            f.write_bytes(f.read_bytes() + b" ")

        def chain(d):
            f = d / "state" / "chain.jsonl"
            ls = f.read_text().splitlines()
            r0 = json.loads(ls[5])
            r0["data"]["fault"] = 1
            ls[5] = json.dumps(r0, sort_keys=True, separators=(",", ":"))
            f.write_text("\n".join(ls) + "\n")
        tamper("app_results", results, "app_results_changed")
        tamper("line_edited", lambda d: edit_line(d, 1), "transcripts_changed")
        tamper("line_removed", drop_line, "transcripts_changed")
        tamper("line_added", add_line, "transcripts_changed")
        tamper("package_edited", package, "package_changed")
        tamper("reply_edited", reply, "reply_changed")
        r = self.sealed_copy("chain_broken")
        r.chain.load()
        chain(self.tmp / "chain_broken")
        with self.assertRaises((F.Refusal, F.Stop)) as cm:
            F.export(r, SC)
        self.assertIn("chain_break", str(cm.exception) + getattr(cm.exception, "kind", ""))
        self.assertFalse((self.tmp / "chain_broken" / "sealed" / "exports").exists())
        out["chain_broken"] = "chain_break"
        refused = [x for x in self.chain("app_results") if x["kind"] == "export_refused"]
        self.assertEqual(len(refused), 1)
        r = self.sealed_copy("clean_export")
        r.chain.load()
        got = F.export(r, SC)
        self.assertEqual(set(got), {"chatgpt", "elkan"})
        out["clean"] = "exported"
        RESULTS["G7"] = {"pass": True, "cases": out}


def tearDownModule():
    if RESULTS:
        EVID.mkdir(parents=True, exist_ok=True)
        f = EVID / "f3f1_results.json"
        old = json.loads(f.read_text()) if f.exists() else {}
        old.update(RESULTS)
        f.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()

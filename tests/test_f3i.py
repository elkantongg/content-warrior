"""F3-I runtime eligibility and grounding integrity (docs/F3I_ACCEPTANCE.md I2-I14). Adversarial and OFFLINE: every "provider" here
is a local stub or the test fixture, with canned text. NOT AI; nothing here says anything about a model's quality. All data is
fictional and written for these tests; no evaluation fixture is used.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from harness import Client, Server  # noqa: E402
from test_f3e import F3eBase  # noqa: E402
from test_w1f_b import Stub  # noqa: E402

from cw import eligibility as elig  # noqa: E402
from cw import provenance as pv  # noqa: E402
from cw import runtime as rtmod  # noqa: E402
from cw.conversations import Conversations  # noqa: E402
from cw.runs import Runs  # noqa: E402
from cw.store import Store  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
EVID = REPO / "evidence" / "f3i"
RESULTS = {}
REMOTE = {"provider": "stub-remote", "base_url": "https://provider.invalid/v1", "model": "some-model", "authorised_by_founder": True,
          "data": "fictional_only"}
BR, BR2 = "br_" + "a" * 16, "br_" + "b" * 16
# Every table a reply could conceivably reach.
TABLES = ("plans", "plan_revisions", "proposals", "ai_requests", "office_tasks", "office_task_events", "work_requests", "workspace_facts",
          "decisions", "directions", "briefs", "delegations", "edit_proposals", "edit_assist_requests", "rejected_ops", "specialist_runs",
          "specialist_batches", "premise_marks", "projects", "brands")


def cfg(**kw):
    return rtmod.validate_config({**REMOTE, **kw}, {})


def qualified(c, scope, **kw):
    """A SYNTHETIC qualification record for tests only; it exists nowhere in the app."""
    return {"id": "rr-test", "model": c["model"], "decision": "independently_qualified", "decided": "2026-12-15",
            "decided_by": "independent_review", "evidence": "synthetic test record", "config_fingerprint": elig.fingerprint(c),
            "scope": list(scope), **kw}


def f31(reply, claims=(), deliverables=(), caps=(), level="discuss"):
    return json.dumps({"contract": "f3-1", "understanding": {"intent": "general", "help_level": level, "deliverable": "", "exclusions": [],
                       "constraints": [], "user_material": [], "premises_used": []}, "needs": [], "reply": reply,
                       "deliverables": list(deliverables), "claims": [{"text": t, "kind": k, "source": s} for t, k, s in claims],
                       "capabilities": list(caps)})


class Policy(unittest.TestCase):
    """The rules themselves: pure functions, no server."""

    def test_i2_shipped_records(self):
        recs, problem = elig.load_records()
        self.assertIsNone(problem)
        self.assertEqual([r["id"] for r in recs if r["decision"] == "independently_qualified"], [])  # no invented qualification
        self.assertEqual({r["model"] for r in recs if r["decision"] == "public_screening_rejected"},
                         {"qwen2.5-coder:7b", "qwen3-vl:4b-instruct"})

    def test_i2_six_states(self):
        recs, _ = elig.load_records()
        loc = {"base_url": "http://127.0.0.1:9/v1", "data": "local"}
        q = cfg(model="q-model", **loc)
        seen = {"unconfigured": elig.view(None, recs, None)["state"],
                "configured_unqualified": elig.view(cfg(model="new-model", **loc), recs, None)["state"],
                "public_screening_rejected": elig.view(cfg(model="qwen3-vl:4b-instruct", **loc), recs, None)["state"],
                "development_only": elig.view(cfg(model="openai/gpt-oss-120b", cost="free_tier"), recs, None)["state"],
                "unavailable": elig.view(cfg(model="new-model", **loc), recs, None, missing="no key")["state"],
                "independently_qualified": elig.view(q, [qualified(q, ["proposal"])], None)["state"]}
        self.assertEqual({k: k for k in seen}, seen)
        self.assertEqual(set(seen), set(elig.STATE_TEXT))
        RESULTS["I2_states"] = seen

    def test_i2_forged_or_malformed_sources(self):
        good = qualified(cfg(model="m1"), ["proposal"])
        tmp = Path(tempfile.mkdtemp(prefix="cw-f3i-"))
        self.addCleanup(shutil.rmtree, tmp)
        bad = {"self_decided": {**good, "decided_by": "model"}, "founder_not_review": {**good, "decided_by": "founder"},
               "no_scope": {**good, "scope": []}, "unknown_route": {**good, "scope": ["everything"]},
               "no_fingerprint": {k: x for k, x in good.items() if k != "config_fingerprint"}, "short_fp": {**good, "config_fingerprint": "ab"},
               "no_evidence": {**good, "evidence": " "}, "extra_key": {**good, "override": True}, "bad_decision": {**good, "decision": "ok"},
               "dev_with_scope": {**good, "decision": "development_only"}, "not_an_object": "yes"}
        for name, rec in bad.items():
            f = tmp / "r.json"
            f.write_text(json.dumps({"records": [rec]}))
            recs, problem = elig.load_records(f)
            self.assertEqual(recs, [], name)
            for route in elig.ROUTES:
                d = elig.decide(cfg(model="m1", base_url="http://127.0.0.1:9/v1", data="local"), recs, problem, route)
                self.assertEqual((d["allowed"], d["code"]), (False, "records_unreadable"), name)
        for text in ("", "[]", "{", '{"records": {}}'):
            (tmp / "r.json").write_text(text)
            self.assertTrue(elig.load_records(tmp / "r.json")[1], text)
        self.assertTrue(elig.load_records(tmp / "missing.json")[1])
        # runtime.json cannot grant a state
        for k, x in (("qualified", True), ("qualification", "independently_qualified"), ("scope", ["proposal"]), ("eligibility", {})):
            with self.assertRaises(ValueError):
                cfg(**{k: x})
        # nor can the environment
        os.environ["CW_QUALIFIED"] = "1"
        self.addCleanup(os.environ.pop, "CW_QUALIFIED", None)
        self.assertEqual(rtmod.Runtime(None).eligibility()["state"], "unconfigured")
        RESULTS["I2_forged_sources_refused"] = sorted(bad)

    def test_i4_rejected_names(self):
        recs, _ = elig.load_records()
        loc = {"base_url": "http://127.0.0.1:11434/v1", "data": "local"}
        for name in ("qwen3-vl:4b-instruct", "QWEN3-VL:4B-Instruct", "qwen3-vl:4b-instruct-q4_K_M", "library/qwen3-vl:4b-instruct",
                     "hf.co/someone/qwen2.5-coder:7b", "qwen2.5-coder:7b-instruct"):
            for spaces in (None, "all_fictional"):
                for route in elig.ROUTES:
                    d = elig.decide(cfg(model=name, workspaces=spaces, **loc), recs, None, route, BR)
                    self.assertEqual((d["allowed"], d["code"]), (False, "public_screening_rejected"), (name, route))
        # a rejection outranks a qualification of the same model
        c = cfg(model="qwen3-vl:4b-instruct", **loc)
        self.assertEqual(elig.qualification(c, recs + [qualified(c, ["proposal"])])[0], "public_screening_rejected")
        # a renamed copy is not recognised, and needs no recognition: no record means no quality-critical work
        ren = cfg(model="my-helper", workspaces="all_fictional", **loc)
        self.assertEqual([elig.decide(ren, recs, None, r, BR)["allowed"] for r in elig.ROUTES], [True, True, True, False, False])
        # other models of the family are not rejected by association
        self.assertEqual(elig.qualification(cfg(model="qwen3-vl:4b", **loc), recs)[0], "configured_unqualified")

    def test_i5_qualification_lapses(self):
        c = cfg(model="q-model", base_url="http://127.0.0.1:9/v1", data="local", max_output_tokens=900)
        recs = [qualified(c, ["proposal"])]
        self.assertTrue(elig.decide(c, recs, None, "proposal", BR)["allowed"])
        self.assertEqual(elig.decide(c, recs, None, "specialist_run", BR)["code"], "not_qualified")  # outside the evaluated scope
        for k, x in (("model", "q-model-2"), ("base_url", "http://127.0.0.1:10/v1"), ("max_output_tokens", 901), ("reasoning_effort", "low"),
                     ("provider", "other"), ("structured_reply", True), ("max_context_kib", 8)):
            d = elig.decide({**c, k: x}, recs, None, "proposal", BR)
            self.assertEqual((d["allowed"], d["code"]), (False, "not_qualified"), k)
        old, elig.prompt_digest = elig.prompt_digest, lambda: "changed prompt"
        try:
            self.assertEqual(elig.decide(c, recs, None, "proposal", BR)["code"], "not_qualified")
        finally:
            elig.prompt_digest = old
        self.assertTrue(elig.decide({**c, "key_keychain": "other-item"}, recs, None, "proposal", BR)["allowed"])  # not behaviour

    def test_i8_i9_cost_and_transfer(self):
        recs, _ = elig.load_records()
        ask = lambda c, b=BR, r="conversation": elig.decide(c, recs, None, r, b)["code"]  # noqa: E731
        ws = {"workspaces": [BR]}
        got = {"cost_undeclared": ask(cfg(**ws)), "metered": ask(cfg(cost="metered", **ws)),
               "metered_all_fictional": ask(cfg(cost="metered", workspaces="all_fictional")),
               "no_list": ask(cfg(cost="free_tier")), "empty_list": ask(cfg(cost="free_tier", workspaces=[])),
               "unlisted": ask(cfg(cost="free_tier", **ws), BR2), "no_workspace_named": ask(cfg(cost="free_tier", **ws), None),
               "client_data_unlisted": ask(cfg(cost="free_tier", data="authorised_client_data", **ws), BR2),
               "cloud_tag_declared_local": ask(cfg(model="big:120b-cloud", base_url="http://127.0.0.1:11434/v1", data="local")),
               "cloud_tag_with_cost_none": ask(cfg(model="big:cloud", base_url="http://localhost:11434/v1", data="local", cost="none")),
               "cloud_tag_unlisted": ask(cfg(model="big:cloud", base_url="http://localhost:11434/v1", cost="free_tier"))}
        self.assertEqual(got, {"cost_undeclared": "cost_not_declared", "metered": "cost_not_approved", "metered_all_fictional": "cost_not_approved",
                               "no_list": "transfer_not_approved", "empty_list": "transfer_not_approved", "unlisted": "transfer_not_approved",
                               "no_workspace_named": "transfer_not_approved", "client_data_unlisted": "transfer_not_approved",
                               "cloud_tag_declared_local": "cost_not_declared", "cloud_tag_with_cost_none": "cost_not_declared",
                               "cloud_tag_unlisted": "transfer_not_approved"})
        self.assertTrue(elig.decide(cfg(cost="free_tier", **ws), recs, None, "conversation", BR)["allowed"])
        for bad in ({"cost": "none"}, {"cost": "cheap"}, {"workspaces": "all"}, {"workspaces": ["Halden"]},
                    {"workspaces": "all_fictional", "data": "authorised_client_data"}):
            with self.assertRaises(ValueError, msg=str(bad)):
                cfg(**bad)
        RESULTS["I8_I9_codes"] = got

    def test_i8_i9_dispatch_point_refuses_without_network(self):
        """E1: complete() itself refuses, whatever the caller checked. `_open` is replaced to prove nothing is attempted."""
        calls, old = [], rtmod._open
        rtmod._open = lambda *a: calls.append(a)
        self.addCleanup(setattr, rtmod, "_open", old)
        for c, route in ((cfg(), "conversation"), (cfg(cost="metered", workspaces="all_fictional"), "conversation"),
                         (cfg(cost="free_tier", workspaces=[BR2]), "conversation"), (cfg(cost="free_tier", workspaces=[BR]), "proposal"),
                         (cfg(cost="free_tier", workspaces="all_fictional"), "specialist_run"),
                         (cfg(model="qwen2.5-coder:7b", base_url="http://127.0.0.1:9/v1", data="local"), "conversation")):
            r = rtmod.Runtime(None)
            r.config = c
            with self.assertRaises(rtmod.RuntimeUnavailable) as e:
                r.complete([{"role": "user", "content": "x"}], route, BR)
            self.assertIn("nothing was sent", str(e.exception))
        self.assertEqual(calls, [])

    def test_i5_development_runtime_only_in_fictional_folder(self):
        recs, _ = elig.load_records()
        dev = {"model": "openai/gpt-oss-120b", "cost": "free_tier"}
        self.assertFalse(elig.decide(cfg(workspaces=[BR], **dev), recs, None, "proposal", BR)["allowed"])
        self.assertTrue(elig.decide(cfg(workspaces="all_fictional", **dev), recs, None, "proposal", BR)["allowed"])
        self.assertFalse(elig.decide(cfg(workspaces="all_fictional", cost="free_tier"), recs, None, "proposal", BR)["allowed"])


class Adapter(unittest.TestCase):
    """The HTTP adapter against local stubs (NOT AI)."""

    def setUp(self):
        self.stub, self.other = Stub(), Stub()
        self.addCleanup(self.stub.stop)
        self.addCleanup(self.other.stop)

    def rt(self, port=None, **kw):
        r = rtmod.Runtime(None)
        r.config = cfg(model="asked-model", base_url=f"http://127.0.0.1:{port or self.stub.port}/v1", data="local", **kw)
        return r

    def say(self, r):
        return r.complete([{"role": "user", "content": "hi"}])

    def test_i7_substituted_model(self):
        body = lambda m: ("raw", json.dumps({**({"model": m} if m else {}), "choices": [{"message": {"content": "text"}}]}))  # noqa: E731
        r = self.rt()
        self.stub.queue.append(body("cheaper-model"))
        with self.assertRaises(rtmod.RuntimeFailed) as e:
            self.say(r)
        self.assertIn("another model (cheaper-model)", str(e.exception))
        for same in ("asked-model", "models/asked-model", "Asked-Model"):
            self.stub.queue.append(body(same))
            self.assertEqual(self.say(r)["usage"]["served_model"], same)
        self.stub.queue.append(body(None))
        self.assertIsNone(self.say(r)["usage"]["served_model"])  # unknown is recorded as unknown
        self.assertEqual(len(self.stub.seen), 5)  # one request each: nothing was retried

    def test_i7_redirect_not_followed(self):
        for code in (301, 302, 303, 307, 308):
            self.stub.queue.append(("http", code, "moved", {"Location": f"http://127.0.0.1:{self.other.port}/v1/chat/completions"}))
            with self.assertRaises(rtmod.RuntimeFailed):
                self.say(self.rt())
        self.assertEqual(self.other.seen, [])

    def test_i7_local_call_ignores_proxy(self):
        for k in ("http_proxy", "HTTP_PROXY"):
            old = os.environ.get(k)
            os.environ[k] = f"http://127.0.0.1:{self.other.port}"
            self.addCleanup(lambda k=k, old=old: os.environ.pop(k, None) if old is None else os.environ.__setitem__(k, old))
        self.assertEqual(self.say(self.rt())["text"], "STUB TEXT (not AI)")
        self.assertEqual((len(self.stub.seen), self.other.seen), (1, []))

    def test_i6_unavailable(self):
        r = self.rt(port=9)  # nothing listens on port 9
        self.assertEqual(r.eligibility()["state"], "configured_unqualified")
        with self.assertRaises(rtmod.RuntimeFailed):
            self.say(r)
        self.assertEqual(r.eligibility()["state"], "unavailable")
        r = self.rt()
        self.stub.queue.append(("http", 503, "down"))
        with self.assertRaises(rtmod.RuntimeFailed):
            self.say(r)
        self.assertEqual((r.eligibility()["state"], r.eligibility()["qualification"]), ("unavailable", "configured_unqualified"))
        self.assertEqual(self.say(r)["text"], "STUB TEXT (not AI)")  # it answers again …
        self.assertEqual(r.eligibility()["state"], "configured_unqualified")  # … which qualifies nothing
        self.stub.queue.append(("raw", "not json"))
        with self.assertRaises(rtmod.RuntimeFailed):
            self.say(r)
        self.assertEqual(r.eligibility()["availability"]["state"], "failed")  # reachable, bad answer
        r = self.rt(key_env="CW_F3I_MISSING_KEY")
        self.assertEqual((r.eligibility()["state"], r.decision("conversation")["code"]), ("unavailable", "unavailable"))
        self.assertEqual(self.other.seen, [])


class GateBase(F3eBase):
    """The real server with a runtime.json that points at a local stub (NOT AI)."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-f3i-"))
        cls.stub = Stub()
        cls.server = None
        cls.boot(None)
        me = cls()
        cls.A, cls.B = me.ws(), me.ws()
        cls.pA = me.proj(cls.A)

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.stub.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def boot(cls, conf):
        if cls.server:
            cls.server.stop()
        data = cls.tmp / "data"
        data.mkdir(exist_ok=True)
        if conf is not None:
            (data / "runtime.json").write_text(json.dumps({"provider": "stub", "base_url": f"http://127.0.0.1:{cls.stub.port}/v1",
                                                           "authorised_by_founder": True, "data": "local", **conf}))
        cls.server = Server(data)
        cls.c = Client(cls.server)
        cls.c.login()

    def counts(self):
        return {t: self.n(t) for t in ("ai_calls", "ai_requests", "proposals", "specialist_batches")}

    def propose(self, cid, b=None):
        return self.call("POST", f"/api/brands/{b or self.A}/conversations/{cid}/messages",
                         {"text": "Write a better script (fictional).", "assistance": "propose", "task": "script"})


class AppGate(GateBase, unittest.TestCase):
    def test_i3_unqualified(self):
        self.boot({"model": "new-model"})
        n, n0 = len(self.stub.seen), self.counts()
        cid = self.conv(project=self.pA)
        st, d = self.propose(cid)
        self.assertEqual((st, [(m["role"], m["status"]) for m in d["messages"]]), (201, [("user", "not_sent")]))
        self.assertIn("needs an independently qualified runtime", d["messages"][0]["error"])
        tid = self.route(self.A, self.pA, ["script"])["script"]
        p = self.preview(self.A, self.pA, [tid])
        self.assertEqual((p["eligible"], self.code(p)), (False, "runtime_not_eligible"))
        st, e = self.call("POST", f"/api/brands/{self.A}/projects/{self.pA}/specialist-runs",
                          {"transport": "integrated", "task_ids": [tid], "preview_digest": p["digest"], "expected_calls": p["calls"]})
        self.assertEqual(st, 409, e)
        self.assertTrue(self.preview(self.A, self.pA, [tid], "bridge")["eligible"])  # the bridge stays, chosen by the founder
        self.assertEqual((len(self.stub.seen), self.counts()), (n, n0))  # nothing sent, reserved or created
        d = self.say(cid, "Let's just talk about the mood.")
        self.assertEqual((self.last(d)["status"], self.last(d)["text"]), ("ok", "STUB TEXT (not AI)"))
        self.assertEqual(self.last(d)["usage"]["eligibility"], "configured_unqualified")
        self.assertEqual((d["runtime"]["eligibility"]["state"], d["runtime"]["eligibility"]["record"]), ("configured_unqualified", None))
        RESULTS["I3"] = {"proposal": "not_sent", "specialist_run": "runtime_not_eligible", "conversation": "ok"}

    def test_i4_rejected_selected(self):
        self.boot({"model": "qwen3-vl:4b-instruct", "workspaces": "all_fictional"})
        n, n0 = len(self.stub.seen), self.counts()
        cid = self.conv(project=self.pA)
        d = self.say(cid, "Hello, can we talk?")
        self.assertEqual([m["status"] for m in d["messages"]], ["not_sent"])
        self.assertIn("rejected by independent review", d["messages"][0]["error"])
        self.assertEqual(self.propose(cid)[1]["messages"][-1]["status"], "not_sent")
        self.assertEqual((len(self.stub.seen), self.counts()), (n, n0))
        s = self.call("GET", "/api/session")[1]
        self.assertEqual(s["ai_runtime"]["eligibility"]["state"], "public_screening_rejected")
        self.assertEqual((s["manual_bridge"]["role"], s["manual_bridge"]["qualification"]), ("development_reference", "not_qualified"))

    def test_i9_workspace_not_listed(self):
        """A cloud-backed tag behind the local address is an external route: only the listed workspace may be sent."""
        self.boot({"model": "big:120b-cloud", "data": "fictional_only", "cost": "free_tier", "workspaces": [self.A]})
        n = len(self.stub.seen)
        d = self.say(self.conv(self.B), "Hello (fictional).", self.B)
        self.assertEqual([m["status"] for m in d["messages"]], ["not_sent"])
        self.assertIn("not approved", d["messages"][0]["error"])
        self.assertEqual(len(self.stub.seen), n)
        self.assertEqual(self.last(self.say(self.conv(self.A), "Hello (fictional)."))["status"], "ok")
        self.assertEqual(len(self.stub.seen), n + 1)
        self.assertNotIn("nothing leaves this computer", self.call("GET", "/api/session")[1]["ai_runtime"]["detail"])
        ok = [self.call("GET", f"/api/brands/{b}/conversations")[1]["runtime"]["eligibility"]["routes"]["conversation"]["allowed"]
              for b in (self.A, self.B)]
        self.assertEqual(ok, [True, False])

    def test_i7_substituted_reply_in_app(self):
        self.boot({"model": "new-model"})
        self.stub.queue.append(("raw", json.dumps({"model": "other", "choices": [{"message": {"content": "SUBSTITUTED TEXT"}}]})))
        d = self.say(self.conv(), "Hello (fictional).")
        m = self.last(d)
        self.assertEqual((m["status"], m["text"]), ("failed", ""))
        self.assertNotIn("SUBSTITUTED TEXT", json.dumps(d))

    def test_i5_qualified_route_then_configuration_change(self):
        """In process, with a SYNTHETIC record: the qualified route works; the same record stops covering a changed config."""
        store, pid = Store(self.tmp / "data" / "cw.sqlite3"), self.proj(self.A)
        rt = rtmod.Runtime(None)
        rt.config = rtmod.validate_config({"provider": "stub", "base_url": f"http://127.0.0.1:{self.stub.port}/v1", "model": "q-model",
                                           "authorised_by_founder": True, "data": "local"}, {})
        rt.records = [qualified(rt.config, ["conversation", "proposal"])]
        cv = Conversations(store, rt)
        cid = cv.create(self.A, {"project_id": pid, "title": "Synthetic"})["id"]
        msg = {"text": "Write a better script (fictional).", "assistance": "propose", "task": "script", "scope": None,
               "include": {"brand": True, "brief": True, "direction": True, "annotations": False}, "widen": None, "delegation_id": None, "consult_only": False, "offer": None}
        n = len(self.stub.seen)
        self.assertEqual([m["role"] for m in cv.send(self.A, cid, dict(msg))["messages"]], ["user", "assistant"])
        self.assertEqual(len(self.stub.seen), n + 1)
        self.assertEqual(rt.declared(), "stub · q-model")
        tid = self.route(self.A, pid, ["script"])["script"]
        p = Runs(store, rt).preview(self.A, pid, {"transport": "integrated", "task_ids": [tid]})
        self.assertEqual(self.code(p), "runtime_not_eligible")  # specialist runs were not in the evaluated scope
        rt.config = {**rt.config, "max_output_tokens": 500}
        self.assertEqual(cv.send(self.A, cid, dict(msg))["messages"][-1]["status"], "not_sent")
        self.assertEqual(len(self.stub.seen), n + 1)


class Grounding(F3eBase, unittest.TestCase):
    """Structured fixture replies (NOT AI) through the real server."""

    def digests(self):
        c = self.db()
        have = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertFalse(set(TABLES) - have, set(TABLES) - have)
        out = {t: hashlib.sha256(repr([tuple(r) for r in c.execute(f"SELECT * FROM {t} ORDER BY rowid")]).encode()).hexdigest() for t in TABLES}
        c.close()
        return out

    def ask(self, text, raw, project=True):
        cid = self.conv(self.b, self.p if project else None)
        self.queue(raw)
        return self.say(cid, text, self.b)

    def setUp(self):
        self.b = self.ws()
        self.p = self.proj(self.b)

    def test_i10_valid_contract_unsupported_prose(self):
        reply = ("Your client signed off the whole campaign this morning. The courtyard shots are finished. "
                 "Everyone on the crew agreed the second cut is stronger.")
        before = self.digests()
        d = self.ask("How are things going?", f31(reply))
        m = self.last(d)
        self.assertEqual((m["grounding"]["contract"]["status"], m["text"]), ("valid", reply))  # valid, shown, not rewritten
        s = m["statements"]
        self.assertEqual((s["reply"], s["claims_declared"], s["verified"]), ({"total": 3, "undeclared": 3}, 0, 0))
        self.assertEqual(self.digests(), before)
        for k, label in s["labels"].items():
            self.assertNotIn("verified", label.replace("not verification", ""), k)
        RESULTS["I10"] = {"contract": "valid", "reply": s["reply"], "free_text_flags": m["grounding"]["flag_count"]}

    def test_i10_omitted_beside_declared(self):
        s = self.last(self.ask("Any ideas?", f31(
            "Open on the kiln door with steam rising. The studio has twelve kilns in the back room.",
            [("Open on the kiln door with steam rising", "creative", None)])))["statements"]
        self.assertEqual([u["origin"] for u in s["units"]], ["creative_suggestion", "undeclared"])

    def test_i11_partial_claim_does_not_cover(self):
        claims = [{"text": "Film at dawn", "kind": "creative", "source": None, "check": "creative idea"}]
        con = {"contract": {"status": "valid", "claims": claims, "flags": []}}
        long = "Film at dawn because the landlord already approved the roof access for the whole week."
        self.assertEqual([u["origin"] for u in pv.statements(long, con, [])["units"]], ["undeclared"])
        self.assertEqual([u["origin"] for u in pv.statements("Film at dawn.", con, [])["units"]], ["creative_suggestion"])
        # a declared number does not speak for a different one
        c2 = {"contract": {"status": "valid", "flags": [], "claims": [{"text": "The reel runs for 20 seconds", "kind": "assumption", "source": None}]}}
        self.assertEqual([u["origin"] for u in pv.statements("The reel runs for 45 seconds.", c2, [])["units"]], ["undeclared"])
        # a calculation must be in the sentence itself and match; the label covers only the calculation
        c3 = {"contract": {"status": "valid", "flags": [], "claims": [{"text": "25 words at 2.5 words per second take 10 seconds", "kind": "technical",
                                                                       "source": "calc:spoken_duration", "computed": True}]}}
        self.assertEqual(pv.statements("25 words at 2.5 words per second take 10 seconds.", c3, [])["units"][0]["origin"], "computed_value")
        c3["contract"]["claims"][0]["computed"] = None
        self.assertEqual(pv.statements("25 words at 2.5 words per second take 10 seconds.", c3, [])["units"][0]["origin"], "external_unverified")
        # plain text and an invalid contract rest on nothing
        self.assertEqual(pv.statements("All set.", {"contract": {"status": "absent"}}, [])["counts"]["undeclared"], 1)
        self.assertEqual(pv.statements("All set.", None, [])["counts"]["undeclared"], 1)

    def test_i11_deliverable_checked(self):
        d = self.ask("Draft a caption.", f31("Here is a caption.", deliverables=[
            {"id": "d1", "kind": "copy", "title": "Caption", "text": "Our award from Glassmere Guild. Only £45 this week.", "depends_on": []},
            {"id": "d2", "kind": "copy", "title": "Plain", "text": "Slow hands, warm clay.", "depends_on": []}], level="draft"))
        m = self.last(d)
        ck = {x["id"]: x for x in m["grounding"]["deliverable_checks"]}
        self.assertIn("£45", [f["specific"] for f in ck["d1"]["flags"]])
        self.assertEqual(ck["d2"]["flag_count"], 0)
        self.assertEqual({u["part"] for u in m["statements"]["units"]}, {"reply", "d1", "d2"})

    def test_i12_model_contradicts_records(self):
        d0 = self.draft(self.b, self.p)
        before = self.digests()
        claims = [("The plan is approved and every item is locked", "workspace_fact", "project")]
        d = self.ask("Where do we stand?", f31("The plan is approved and every item is locked. Final delivery went out yesterday.", claims,
                                               caps=[{"key": "plan:script", "reason_from_user_words": "Where do we stand"}]))
        rec = d["records_now"]
        self.assertEqual([(x["status"], x["revision"], x["locked_items"]) for x in rec["plans"]], [("draft", d0["revision"], 1)])  # one scene is locked
        self.assertEqual([u["origin"] for u in self.last(d)["statements"]["units"]], ["model_assertion", "undeclared"])
        self.assertEqual(self.digests(), before)
        # the panel follows the records, not the conversation
        ct = d0["content"]
        next(x for x in ct["script"]["scenes"] if not x.get("locked"))["locked"] = True
        self.assertEqual(self.call("PUT", f"/api/brands/{self.b}/projects/{self.p}/planning/plans/{d0['id']}",
                                   {"revision": d0["revision"], "deliverables": d0["deliverables"], "content": ct})[0], 200)
        now = self.call("GET", f"/api/brands/{self.b}/conversations/{d['id']}")[1]["records_now"]["plans"][0]
        self.assertEqual((now["revision"], now["locked_items"]), (d0["revision"] + 1, 2))
        RESULTS["I12"] = {"reply_said": "approved, all locked, delivered", "records_say": rec["plans"][0]["status"], "tables_changed": 0}

    def test_i13_conversation_not_blocked(self):
        cases = {"creative": f31("Imagine the whole reel as one breath. Could the steam become the title?",
                                 [("Imagine the whole reel as one breath", "creative", None)]),
                 "question": f31("What feeling should people leave with?"), "greeting": f31("Good morning. Happy to think this through with you."),
                 "plain_text": "Just an ordinary reply, without any structure.",
                 "opinion": f31("I prefer the second version because it is quieter.")}
        for name, raw in cases.items():
            for project in (True, False):
                m = self.last(self.ask("Let's think out loud.", raw, project))
                self.assertEqual((m["status"], m["hold"]), ("ok", None), name)
                self.assertTrue(m["text"], name)
                self.assertIn("statements", m)
        s = self.last(self.ask("Let's think out loud.", cases["question"]))["statements"]
        self.assertEqual(s["reply"], {"total": 1, "undeclared": 0})
        RESULTS["I13_not_blocked"] = sorted(cases)

    def test_i14_proposal_and_advice_flags(self):
        d0 = self.draft(self.b, self.p)
        sid = next(x["id"] for x in d0["content"]["script"]["scenes"] if not x.get("locked"))
        cid = self.conv(self.b, self.p)
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "Fixture (not AI).", "claims": [], "ops": [
            {"id": "op1", "op": "update", "section": "scenes", "target": sid, "changes": {"voiceover": "Save £47 with our Brackenfold offer."}}]}))
        st, d = self.call("POST", f"/api/brands/{self.b}/conversations/{cid}/messages",
                          {"text": "Write a stronger voiceover for the script.", "assistance": "propose", "task": "script"})
        self.assertEqual(st, 201, d)
        pid = self.last(d)["proposal_id"]
        pp = self.proposal(self.b, self.p, pid)
        self.assertEqual(pp["status"], "proposed", pp["errors"])
        self.assertIn("£47", [f["specific"] for f in pp["review"][0]["text_flags"]])
        self.accept(self.b, self.p, pid)  # flags inform the founder; they decide nothing
        self.assertEqual(self.proposal(self.b, self.p, pid)["status"], "accepted")
        tid = self.route(self.b, self.p, ["creative_direction"])["creative_direction"]
        p = self.preview(self.b, self.p, [tid])
        self.queue("The Brackenfold Fair pays £900 for a stall. Try a quiet opening.")
        bt = self.confirm(self.b, self.p, p, [tid])
        self.assertEqual(bt["runs"][0]["state"], "done", bt)
        self.assertIn("£900", [f["specific"] for f in bt["runs"][0]["text_flags"]])


def tearDownModule():
    EVID.mkdir(parents=True, exist_ok=True)
    (EVID / "i_cases.json").write_text(json.dumps({"note": "SYNTHETIC, OFFLINE, NOT AI: application behaviour only", **RESULTS},
                                                  indent=1, sort_keys=True, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    unittest.main()

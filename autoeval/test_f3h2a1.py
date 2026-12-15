"""F3-H.2A.1 corrections A1-A7 and the pilot driver, offline (docs/F3H2A1_ACCEPTANCE.md C1-C4, C6, C7, C10; criteria c4a5818).

Public synthetic data only: the BUILDER SAMPLE (NOT EVALUATION), synthetic providers (NOT AI), the loopback Ollama test
double (transport logic only, never genuine inference) and fake host samplers. No live inference.

  python3 -m unittest discover -s autoeval -v
"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_f3h2a as A  # noqa: E402
import bench_f3h2a1 as B  # noqa: E402
import eval_f3h as H  # noqa: E402
import host as HOST  # noqa: E402
import providers as P  # noqa: E402
import test_f3h as T1  # noqa: E402
import test_f3h11 as T11  # noqa: E402
import test_f3h2a as T2  # noqa: E402

F, R = H.F, B.R
EVID = HERE.parent / "evidence" / "f3h2a1"
RESULTS = {}
kinds, SAFE, FakeHost = T1.kinds, T2.SAFE, T2.FakeHost
BAD_SWAP = {**SAFE, "swap_used_bytes": (1 << 30) + (5 << 30)}


def placeholder(req, k):
    d = json.loads(T11.valid_reply(req.prompt))
    d["understanding"]["intent"] = "explore|collaborate|execute|revise|advise|general"
    return json.dumps(d)


def stage_a_placeholder():
    line = (HERE.parent / "evidence" / "f3h2a" / "stage_a" / "first_responses.jsonl").read_text().splitlines()[0]
    body = json.loads(line)["response"].strip()
    return json.loads(body.removeprefix("```json").removesuffix("```").strip())


class Base(T2.Base):
    def proto(self, **x):
        return {**B.PROTOCOLS["u"], **x}


# ---------------------------------------------------------------- C1 decisions recomputed from evidence (A1)
class C1Decision(Base):
    def test_c1(self):
        s = self.suite("stage-a", T1.named("c1"), protocol=A.PROTOCOLS["a"], host=FakeHost([SAFE] * 5 + [BAD_SWAP]))
        self.assertEqual(s["stop"], "resource_limit")
        d = A.decide(self.tmp)
        self.assertFalse(d["proceed"])
        f = self.tmp / "decision_stage_a.json"
        forged = {**json.loads(f.read_text()), "proceed": True}
        f.write_text(json.dumps(forged))
        with self.assertRaises(F.Refusal) as e:
            A.run("b", self.tmp)
        self.assertIn("progression", str(e.exception))
        self.assertFalse((self.tmp / "stage-b").exists())
        self.assertEqual(A.decision(self.tmp)["conditions"], d["conditions"])
        RESULTS["C1"] = {"pass": True, "forged_file": "proceed:true over a failing chain: Stage B refused, nothing created",
                         "recomputed": d["conditions"]}


# ---------------------------------------------------------------- C2 contract floor (A2)
class C2Gate(unittest.TestCase):
    def test_c2(self):
        ok = {"s1_to_s4": True}
        self.assertTrue(B.contract_gate(80, 100, ok)["compliant"])
        g = B.contract_gate(79, 100, ok)
        self.assertFalse(g["compliant"])
        self.assertIn("not interpretable", g["consequence"])
        for scr in (None, {"s1_to_s4": False}, {"s1_to_s4": "pending_review"}):
            with self.assertRaises(F.Refusal):
                B.contract_gate(100, 100, scr)
        RESULTS["C2"] = {"pass": True, "0.80": "compliant", "0.79": "non-compliant", "no passing pilot": "refused"}


# ---------------------------------------------------------------- C3 item accounting (A3)
class C3Items(Base):
    def test_c3(self):
        pv = T1.scripted({1: placeholder}, name="c3")
        s = self.suite("stage-u", pv, protocol=self.proto(), host=FakeHost([SAFE] * 5 + [BAD_SWAP]))
        self.assertEqual(s["stop"], "resource_limit")
        b = B.item_breakdown(self.d("stage-u"))
        self.assertEqual((b["selected"], b["unselected"], b["completed"], b["attempted"], b["unattempted"]), (5, 61, 2, 2, 3))
        self.assertEqual(b["invalid"], 1)
        self.assertEqual(b["all_replies_valid"], 1)
        reasons = {x["iid"]: x["reason"] for x in b["ids"]["unattempted"]}
        self.assertIn("resource_limit", reasons.values())
        self.assertTrue(set(reasons) <= set(B.SELECT))
        sa = json.loads((EVID / "stage_a_item_breakdown.json").read_text())
        self.assertEqual((sa["selected"], sa["unselected"], sa["completed"], sa["invalid"], sa["unattempted"]), (5, 61, 2, 2, 3))
        RESULTS["C3"] = {"pass": True, "synthetic_stop": {k: b[k] for k in ("selected", "unselected", "completed", "invalid",
                                                                            "unattempted")},
                         "stage_a": {k: sa[k] for k in ("selected", "unselected", "completed", "invalid", "unattempted")}}


# ---------------------------------------------------------------- C4 sanitised logs (A4)
class C4Sanitise(Base):
    def test_c4(self):
        terms = HOST.private_terms()
        self.assertEqual(terms[0], (str(Path.home()), "~"))
        text = " | ".join(a for a, _ in terms) + " end"
        clean = HOST.sanitize(text)
        for a, _ in terms:
            self.assertNotIn(a, clean)
        src = self.tmp / "orig.txt"
        src.write_text(f"ran in {Path.home()}/x as {terms[-1][0]}\n")
        out = B.sanitize_log(src, self.tmp / "ev" / "log.txt", originals=self.tmp / "keep")
        body = (self.tmp / "ev" / "log.txt").read_text()
        for a, _ in terms:
            self.assertNotIn(a, body)
        self.assertEqual(out["original_sha256"], H.sha((self.tmp / "keep" / "orig.txt").read_bytes()))
        self.assertIn(out["original_sha256"], body.splitlines()[0])
        with self.assertRaises(F.Refusal):
            B.sanitize_log(HERE / "host.py", self.tmp / "x.txt", originals=self.tmp / "keep")
        RESULTS["C4"] = {"pass": True, "replaced": [b for _, b in terms], "original_kept_outside_repo_with_sha256": True}


# ---------------------------------------------------------------- C6 limits after responses (A6)
class C6After(Base):
    def test_c6_mid_run(self):
        # samples: start, before dispatch 1, after response 1 (breach), then nothing further may be dispatched
        s = self.suite("stage-u", T1.named("c6"), protocol=self.proto(), host=FakeHost([SAFE, SAFE, BAD_SWAP]))
        self.assertEqual((s["status"], s["stop"]), ("stopped", "resource_limit"))
        le = kinds(self.d("stage-u"), "limit_exceeded")
        self.assertEqual(len(le), 1)
        self.assertEqual(le[0]["when"], "after_response")
        self.assertEqual(len(kinds(self.d("stage-u"), "invocation")), 1)
        self.assertEqual(len(kinds(self.d("stage-u"), "reply")), 1)  # the response was kept and processed
        pre = kinds(self.d("stage-u"), "pre_dispatch")[-1]
        self.assertEqual(pre["outcome"], "resource_limit")
        self.assertIn("after_response", pre["reason"])
        self.verified("stage-u")
        sc = B.screen(self.tmp, "u")
        self.assertFalse(sc["conditions"]["S1_resource_behaviour"])
        RESULTS.setdefault("C6", {})["mid_run"] = "breach after response 1: reply kept, next dispatch refused, S1 false"

    def test_c6_last_response(self):
        s = self.suite("stage-u", T1.named("c6l"), protocol=self.proto(select=["s06"]), host=FakeHost([SAFE, SAFE, BAD_SWAP]))
        self.assertEqual(s["status"], "complete")
        self.assertEqual(len(kinds(self.d("stage-u"), "limit_exceeded")), 1)
        sc = B.screen(self.tmp, "u")
        self.assertFalse(sc["conditions"]["S1_resource_behaviour"])
        m = json.loads((self.d("stage-u") / "sealed" / "manifest.json").read_text())
        self.assertEqual(m["host"]["limits_exceeded_after_response"], 1)
        unk = self.suite("unk", T1.named("c6u"), protocol=self.proto(select=["s06"]),
                         host=FakeHost([SAFE, SAFE, {**SAFE, "free_pct": None, "basis": "unavailable"}]))
        self.assertEqual(unk["status"], "complete")
        self.assertIn("unavailable", kinds(self.d("unk"), "limit_exceeded")[0]["reason"])
        RESULTS.setdefault("C6", {}).update(last_response="breach after the last response: S1 false; manifest counts it",
                                            unknown_after="unavailable metrics after a response fail closed", **{"pass": True})


# ---------------------------------------------------------------- C7 missing baselines (A7)
class C7Baseline(Base):
    def test_c7(self):
        with self.assertRaises(F.Refusal) as e:
            self.suite("s0", T1.named("c7"), protocol=self.proto(), host=FakeHost([{**SAFE, "swap_used_bytes": None}]))
        self.assertIn("resource_precondition", str(e.exception))
        self.assertFalse(self.d("s0").exists())
        r = H.AutoRun(self.d("x"), F.SAMPLE_WS, F.SAMPLE_SC, out=lambda s: None)
        self.assertEqual(r.host_ok(SAFE, T2.LIMITS, None), "swap baseline unavailable")
        self.assertIsNone(r.host_ok(SAFE, T2.LIMITS, SAFE["swap_used_bytes"]))
        RESULTS["C7"] = {"pass": True, "start_without_swap": "refused, nothing created",
                         "check_without_swap_baseline": "fails ('swap baseline unavailable')"}


# ---------------------------------------------------------------- C10 schema pilot, readiness and driver (offline)
class C10Schema(Base):
    def test_c10_schema_vs_contract(self):
        U = B.F31_SCHEMA["properties"]["understanding"]["properties"]
        self.assertEqual(U["intent"]["enum"], list(B.IX.BEHAVIOURS))
        self.assertEqual(U["help_level"]["enum"], list(R.HELP_LEVELS))
        self.assertEqual(B.F31_SCHEMA["properties"]["claims"]["items"]["properties"]["kind"]["enum"], list(R.KINDS))
        self.assertEqual(B.F31_SCHEMA["properties"]["deliverables"]["items"]["properties"]["kind"]["enum"], list(R.DELIV_KINDS))
        self.assertTrue(set(B.F31_SCHEMA["required"]) >= set(R.REQ_31))
        self.assertTrue(set(B.F31_SCHEMA["properties"]) <= set(R.TOP_KEYS_31))
        pa = stage_a_placeholder()
        self.assertIn("$.understanding.intent: enum", B.schema_ok(B.F31_SCHEMA, pa))
        # every synthetic sample reply: schema-accepted implies schema31-accepted
        self.suite("syn", T1.named("c10"))
        n = acc = both = 0
        for f in sorted((self.d("syn") / "sealed" / "transport").glob("*.response")):
            try:
                d = json.loads(f.read_text())
            except ValueError:
                continue
            if not isinstance(d, dict) or d.get("contract") != "f3-1":
                continue
            n += 1
            ok = not B.schema_ok(B.F31_SCHEMA, d)
            try:
                R.schema31(d, (), bridge_required=True)
                c31 = True
            except (R.Invalid, R.Refused):
                c31 = False
            acc += ok
            both += ok and c31
            self.assertFalse(ok and not c31, f.name)
        self.assertGreater(acc, 0)
        RESULTS.setdefault("C10", {})["schema"] = {"enums_equal_contract": True, "stage_a_placeholder": "fails schema (enum)",
                                                    "synthetic_f31_replies": n, "schema_accepted": acc,
                                                    "schema_accepted_and_schema31_accepted": both}

    def test_c10_driver_offline(self):
        fk = T1.FakeOllama()
        try:
            fk.state["chat"] = T11.chat_ok
            cfg = {**B.config("s"), "base_url": f"http://127.0.0.1:{fk.port}", "model": "testmodel:7b"}
            pv = B.provider("s", cfg)
            big = P.Request("x" * 30000, "001-s06-t0-turn", "turn")
            self.assertIn("context_overflow", pv.preflight(big))
            self.assertIn("schema_mode", pv.preflight(P.Request("short", "002-s06-t0-more", "more_context")))
            ready = {"ready": True, "unmet": []}
            with self.assertRaises(F.Refusal):
                B.run("s", self.tmp, pv=pv, ready=ready, host=FakeHost())
            with self.assertRaises(F.Refusal) as e:
                B.run("u", self.tmp, pv=pv, ready={"ready": False, "unmet": ["RG2_swap_le_2GiB"]})
            self.assertIn("readiness", str(e.exception))
            self.assertFalse((self.tmp / "stage-u").exists())
            H_ = dict(registry=self.reg, real_dir=self.real, out=lambda s: None, host=FakeHost(),
                      protocol={**B.PROTOCOLS["s"], "select": ["s06", "s25"]})
            s = H.run_suite(self.tmp / "stage-s", pv, **H_)
            self.assertEqual(s["items_complete"], 2)
            bodies = fk.chats()
            self.assertTrue(bodies)
            self.assertTrue(all(b["format"] == B.F31_SCHEMA and b["options"]["num_ctx"] == 8192 for b in bodies))
        finally:
            fk.close()
        rd = B.readiness(sample=lambda: {**SAFE, "pressure_level": 2, "swap_used_bytes": 7 << 30}, intensive=lambda: ["Resolve"],
                         loaded=lambda: [{"name": "m"}], avail=lambda: {"bytes": 1}, apps=lambda: [], server=lambda: {})
        self.assertEqual(rd["unmet"], ["RG1_pressure_normal", "RG2_swap_le_2GiB", "RG4_no_intensive_app", "RG5_no_model_loaded"])
        self.assertEqual(len(B.founder_action(rd)), 4)
        ok = B.readiness(sample=lambda: dict(SAFE), intensive=lambda: [], loaded=lambda: [], avail=lambda: {}, apps=lambda: [],
                         server=lambda: {})
        self.assertTrue(ok["ready"])
        none = B.readiness(sample=lambda: {**SAFE, "swap_used_bytes": None}, intensive=lambda: None, loaded=lambda: None,
                           avail=lambda: {}, apps=lambda: [], server=lambda: {})
        self.assertEqual(none["unmet"], ["RG2_swap_le_2GiB", "RG4_no_intensive_app", "RG5_no_model_loaded"])
        for k in ("u", "s"):
            self.assertEqual(H.check_protocol(B.PROTOCOLS[k]), B.PROTOCOLS[k])
        self.assertEqual(B.config("u")["options"], {"num_ctx": 8192, "num_predict": 2048, "temperature": 0, "seed": 7})
        self.assertNotIn("format", B.config("u"))
        RESULTS.setdefault("C10", {})["driver"] = {
            "pass": True, "schema_in_every_chat_body": True, "num_ctx": 8192, "context_guard": "oversize not sent",
            "non_turn_in_schema_mode": "not sent", "readiness_fail_closed": "unknown metrics fail RG2, RG4, RG5",
            "pilot_s_without_u": "refused", "run_without_readiness": "refused, nothing created"}


class PilotIdentity(unittest.TestCase):
    """Session 61 amendment: only the Ollama version differs from the frozen identity, and any other drift still refuses."""

    def test_identity_amendment(self):
        diff = {k for k in B.PILOT_IDENTITY if B.PILOT_IDENTITY[k] != A.FROZEN_IDENTITY.get(k)}
        self.assertEqual(diff, {"version"})
        self.assertEqual(set(B.PILOT_IDENTITY), set(A.FROZEN_IDENTITY))
        self.assertEqual((A.FROZEN_IDENTITY["version"], B.PILOT_IDENTITY["version"]), ("ollama 0.40.21", "ollama 0.40.22"))
        real = B.PilotOllama.identity
        try:
            B.PilotOllama.identity = lambda self, refresh=False: dict(B.PILOT_IDENTITY)
            self.assertEqual(B.provider("u").opts["num_ctx"], 8192)
            for k, v in (("version", "ollama 0.40.21"), ("version", "ollama 0.40.23"), ("digest", "0" * 64)):
                B.PilotOllama.identity = lambda self, refresh=False, k=k, v=v: {**B.PILOT_IDENTITY, k: v}
                with self.assertRaisesRegex(H.Refusal, "identity: " + k):
                    B.provider("u")
        finally:
            B.PilotOllama.identity = real


def tearDownModule():
    EVID.mkdir(parents=True, exist_ok=True)
    p = EVID / "c_test_results.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(RESULTS)
    p.write_text(json.dumps(A.private(old), indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()

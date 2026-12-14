"""F3-H.2A preflight PF1-PF4 (docs/F3H2A_ACCEPTANCE.md B1, B2, B4; criteria committed in eb8acb2 before code).

Public synthetic data only: the BUILDER SAMPLE (NOT EVALUATION), synthetic providers (NOT AI), the loopback Ollama test
double (transport logic only, never genuine inference) and a fake host sampler. No live inference.

  python3 -m unittest discover -s autoeval -v
"""
import fcntl
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_f3h as H  # noqa: E402
import providers as P  # noqa: E402
import test_f3h as T1  # noqa: E402
import test_f3h11 as T11  # noqa: E402

F = H.F
EVID = HERE.parent / "evidence" / "f3h"
RESULTS = {}
chain, kinds, calls, FakeOllama = T1.chain, T1.kinds, T1.calls, T1.FakeOllama
SAFE = {"free_pct": 60, "pressure_level": 1, "swap_total_bytes": 8 << 30, "swap_used_bytes": 1 << 30, "basis": "fake"}
LIMITS = {"critical_pressure_level": 4, "min_free_pct": 10, "max_swap_growth_bytes": 4 << 30, "start_min_free_pct": 30}


class FakeHost:
    def __init__(self, seq=None):
        self.seq, self.n = list(seq or []), 0

    def __call__(self):
        self.n += 1
        return dict(self.seq.pop(0)) if self.seq else dict(SAFE)


def cli_verify(d):
    p = subprocess.run([sys.executable, "-I", str(HERE / "eval_f3h.py"), "verify", "--run-dir", str(d)], capture_output=True, text=True,
                       timeout=120)
    return p.returncode, json.loads(p.stdout)


class Base(T11.Base):
    def copy(self, name, new):
        shutil.copytree(self.d(name), self.d(new))
        return self.d(new)

    def broken(self, d, needle):
        v = H.verify_run(d)
        self.assertFalse(v["verified"], v)
        self.assertTrue(any(needle in x for x in v["problems"]), (needle, v["problems"]))


# ---------------------------------------------------------------- B1 capture verification for every outcome
class B1Captures(Base):
    def test_b1_response_and_unreferenced(self):
        self.suite("r", T1.named("b1r"))
        self.verified("r")
        T = lambda d: d / "sealed" / "transport"  # noqa: E731
        d = self.copy("r", "r1")
        j = sorted(T(d).glob("*.response"))[0]
        j.write_bytes(j.read_bytes() + b" ")
        self.broken(d, "response_file")
        d = self.copy("r", "r2")
        sorted(T(d).glob("*.response"))[0].unlink()
        self.broken(d, "response_file")
        d = self.copy("r", "r3")
        (T(d) / "999-s99-t0-turn.a1.response").write_bytes(b"planted")
        rc, v = cli_verify(d)
        self.assertEqual((rc, v["verified"]), (1, False))
        self.assertTrue(any("unreferenced transport file" in x for x in v["problems"]), v)
        RESULTS.setdefault("B1", {})["response"] = "altered / deleted staged response, planted file: verify fails (CLI exit 1)"

    def test_b1_uncertain_staged(self):
        def boom(run, pend):
            if pend["step"].startswith("003-"):
                raise KeyboardInterrupt()
        pv = T1.scripted({8: T1.once(P.NotDispatched("pause"))}, name="b1u")
        with self.assertRaises(KeyboardInterrupt):
            self.suite("u", pv, hooks={"after_stage": boom})
        s = self.resume("u", pv)
        self.assertEqual(s["paused"], "not_dispatched")
        un = [d for d in calls(self.d("u")) if d["outcome"] == "uncertain"]
        self.assertEqual(len(un), 1)
        self.assertEqual(set(un[0]["staged"]), {"response"})  # synthetic: no raw transport body
        st = self.d("u") / "sealed" / "transport" / f"{un[0]['step']}.a1.response"
        st.write_bytes(st.read_bytes() + b"x")
        with self.assertRaises(F.Refusal) as e:
            self.resume("u", pv)
        self.assertIn("staged", str(e.exception))
        self.broken(self.d("u"), "staged")
        RESULTS.setdefault("B1", {})["uncertain"] = "altered staged response of an uncertain result: resume refused, verify fails"

    def test_b1_mismatch_and_transport_failure(self):
        fk = FakeOllama()
        try:
            n = [0]

            def chat(body):
                n[0] += 1
                if n[0] == 1:
                    return 500, b"server exploded"
                out = T11.chat_ok(body)
                if n[0] == 3:
                    out = T11.chat_ok(body, model="othermodel:7b")
                return out
            fk.state["chat"] = chat
            s = self.suite("m", P.OllamaProvider(fk.cfg()))
            self.assertEqual((s["status"], s["stop"]), ("stopped", "model_mismatch"))
            res = calls(self.d("m"))
            tf = [d for d in res if d["outcome"] == "transport_failure"][0]
            mm = [d for d in res if d["outcome"] == "model_mismatch"][0]
            self.assertTrue(tf["error_file"] and mm["response_file"] and mm["transport_file"])
            self.verified("m")
            T = lambda d: d / "sealed" / "transport"  # noqa: E731
            d = self.copy("m", "m1")
            (T(d) / mm["response_file"]).write_bytes(b"swapped")
            self.broken(d, "response_file")
            d = self.copy("m", "m2")
            (T(d) / mm["transport_file"]).unlink()
            self.broken(d, "transport_file")
            d = self.copy("m", "m3")
            (T(d) / tf["error_file"]).write_bytes(b"other")
            self.broken(d, "error_file")
        finally:
            fk.close()
        RESULTS.setdefault("B1", {})["model_mismatch_transport_failure"] = "altered/deleted staged files: verify fails"
        RESULTS["B1"]["pass"] = True


# ---------------------------------------------------------------- B2 durable before dispatch
class B2Durable(Base):
    def test_b2(self):
        orig, log, bad = H.fsync_fd, [], []

        def spy(fd, full=False):
            log.append((os.path.realpath(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).rstrip(b"\0").decode()), full))
            return orig(fd, full)

        def script(req):
            run = req.context["run"]
            last = json.loads(run.chain.f.read_text().splitlines()[-1])
            want = [(os.path.realpath(p), True) for p in (run.chain.f, run.chain.headf, run.chain.d)]
            if last["kind"] != "invocation" or log[-3:] != want:
                bad.append(req.step)
            return H.sample_script(req)
        H.fsync_fd = spy
        try:
            s = self.suite("f", P.SyntheticProvider(script, name="b2"))
        finally:
            H.fsync_fd = orig
        self.assertEqual(s["items_complete"], 66)
        self.assertEqual(bad, [])
        n = len(kinds(self.d("f"), "invocation"))
        self.assertGreater(n, 60)
        RESULTS["B2"] = {"pass": True, "invocations_checked": n,
                         "order": "invocation record on disk, then F_FULLFSYNC of chain, head, state dir, then generate()"}


# ---------------------------------------------------------------- B4 registered protocol
class B4Protocol(Base):
    def proto(self, **x):
        return {"name": "test-pilot", "select": ["s51", "s06"], "attempt_caps": {"calls": 5}, "resource_limits": dict(LIMITS),
                "time_limit_s": 3600, **x}

    def test_b4_selection_and_registration(self):
        fh = FakeHost()
        s = self.suite("p", T1.named("b4"), protocol=self.proto(), host=fh)
        self.assertEqual((s["status"], s["items_complete"], s["items_incomplete"]), ("complete", 2, 64))
        start = chain(self.d("p"))[0]["data"]
        self.assertEqual(start["protocol"]["name"], "test-pilot")
        self.assertEqual(start["protocol_sha256"], H.sha(H.canon(self.proto())))
        self.assertEqual({p["iid"] for p in kinds(self.d("p"), "package")}, {"s51", "s06"})
        ns = [d for d in kinds(self.d("p"), "item_end") if d["reason"] == "not_selected"]
        self.assertEqual(len(ns), 64)
        hs = kinds(self.d("p"), "host_sample")
        self.assertEqual(len(hs), len(kinds(self.d("p"), "invocation")))
        self.assertTrue(all("host" in t for t in kinds(self.d("p"), "telemetry")))
        m = json.loads((self.d("p") / "sealed" / "manifest.json").read_text())
        self.assertEqual((m["items"]["not_selected"], m["protocol"]["name"]), (64, "test-pilot"))
        self.verified("p")
        # same set, code, model and config without a protocol is a different registration
        self.suite("p0", T1.named("b4"))
        regs = json.loads(self.reg.read_text())["runs"]
        self.assertEqual(len({r["registration"] for r in regs}), 2)
        with self.assertRaises(F.Refusal) as e:
            self.suite("p2", T1.named("b4"), protocol=self.proto(), host=FakeHost())
        self.assertIn("one_shot", str(e.exception))
        with self.assertRaises(F.Refusal):
            H.check_protocol(self.proto(attempt_caps={"calls": 500}))
        with self.assertRaises(F.Refusal):
            H.check_protocol(self.proto(extra=1))
        with self.assertRaises(F.Refusal):
            self.suite("p3", T1.named("b4x"), protocol=self.proto(select=["s51", "zz9"]), host=FakeHost())
        self.assertFalse(self.d("p3").exists())
        RESULTS.setdefault("B4", {})["selection_registration"] = ("2 selected run, 64 not_selected without packages; protocol "
                                                                  "in registration; raised cap / unknown key / unknown item refused")

    def test_b4_resume_mismatch(self):
        pv = T1.scripted({1: T1.once(P.NotDispatched("pause"))}, name="b4r")
        s = self.suite("r", pv, protocol=self.proto(), host=FakeHost())
        self.assertEqual(s["paused"], "not_dispatched")
        with self.assertRaises(F.Refusal) as e:
            self.resume("r", pv, protocol=self.proto(time_limit_s=7200), host=FakeHost())
        self.assertIn("protocol_mismatch", str(e.exception))
        s = self.resume("r", pv, host=FakeHost())  # no protocol passed: the registered one applies
        self.assertEqual(s["items_complete"], 2)
        RESULTS.setdefault("B4", {})["resume"] = "different protocol refused; registered protocol applies on resume"

    def test_b4_limits(self):
        out = {}
        ok3 = [SAFE] * 3  # start, before the first dispatch, after its response; the 4th sample precedes the second dispatch
        for name, bad, why in (("crit", {**SAFE, "pressure_level": 4}, "pressure"), ("free", {**SAFE, "free_pct": 5}, "free memory"),
                               ("swap", {**SAFE, "swap_used_bytes": (1 << 30) + (5 << 30)}, "swap grew"),
                               ("unk", {**SAFE, "pressure_level": None, "basis": "unavailable"}, "unavailable")):
            fh = FakeHost(ok3 + [bad])
            s = self.suite(name, T1.named("b4" + name), protocol=self.proto(select=None, attempt_caps={}), host=fh)
            self.assertEqual((s["status"], s["stop"]), ("stopped", "resource_limit"), name)
            pre = kinds(self.d(name), "pre_dispatch")[-1]
            self.assertEqual(pre["outcome"], "resource_limit")
            self.assertIn(why, pre["reason"])
            self.assertFalse([d for d in kinds(self.d(name), "invocation") if d["step"] == pre["step"]])
            self.verified(name)
            out[name] = pre["reason"]
        with self.assertRaises(F.Refusal) as e:
            self.suite("pre", T1.named("b4pre"), protocol=self.proto(), host=FakeHost([{**SAFE, "free_pct": 20}]))
        self.assertIn("resource_precondition", str(e.exception))
        self.assertFalse(self.d("pre").exists())
        off = [timedelta(0)]

        def jump(run, pend):
            off[0] = timedelta(hours=2)
        s = self.suite("t", T1.named("b4t"), protocol=self.proto(select=None, attempt_caps={}), host=FakeHost(),
                       clock=lambda: F.utc_now() + off[0], hooks={"after_capture": jump})
        self.assertEqual(s["stop"], "time_limit")
        self.assertEqual(len(kinds(self.d("t"), "invocation")), 1)
        RESULTS.setdefault("B4", {}).update(limits=out, start_precondition="free 20% < 30%: refused, nothing created",
                                            time_limit="stop before the second dispatch", **{"pass": True})


# ---------------------------------------------------------------- the benchmark driver, offline (synthetic, NOT AI)
class BenchOffline(Base):
    def test_bench_offline(self):
        import bench_f3h2a as B
        self.assertEqual(json.loads(B.CONFIG_FILE.read_text()), B.FROZEN_CONFIG)
        for k in ("a", "b"):
            self.assertEqual(H.check_protocol(B.PROTOCOLS[k]), B.PROTOCOLS[k])
        self.suite("stage-a", T1.named("bench"), protocol=B.PROTOCOLS["a"], host=FakeHost())
        m = B.measurements(self.d("stage-a"))
        self.assertEqual((m["infrastructure"]["invocations"], m["application"]["items"]["not_selected"]), (5, 61))
        self.assertEqual({c["iid"] for c in m["calls"]}, set(B.PROTOCOLS["a"]["select"]))
        dec = B.decide(self.tmp)
        self.assertFalse(dec["conditions"]["e_median_latency_x83_le_8h"] is None)
        self.assertTrue(dec["conditions"]["b_verify_exit_0"])
        out = self.tmp / "ev"
        v = B.summary("a", self.tmp, out)
        self.assertTrue(v["verified"])
        home = str(Path.home()).encode()
        for f in out.iterdir():
            self.assertNotIn(home, f.read_bytes(), f.name)
        self.assertEqual(len((out / "first_responses.jsonl").read_text().splitlines()), 5)
        with self.assertRaises(F.Refusal):
            B.run("b", self.tmp / "nowhere")
        RESULTS["bench_offline"] = {"pass": True, "stage_a_protocol_synthetic": "5 invocations, 61 not_selected, verified",
                                    "evidence_home_paths": 0, "stage_b_without_decision": "refused"}


def tearDownModule():
    EVID.mkdir(parents=True, exist_ok=True)
    p = EVID / "f3h2a_preflight_results.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(RESULTS)
    p.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()

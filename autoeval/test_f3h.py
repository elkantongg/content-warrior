"""F3-H.1 automated evaluation runner J1-J13, amended prospectively by F3-H.1.1 (docs/F3H11_ACCEPTANCE.md) (docs/F3H1_ACCEPTANCE.md; criteria committed in f6c13d3 before code).

Public synthetic data only: the BUILDER SAMPLE (NOT EVALUATION), synthetic providers (NOT AI) and a loopback HTTP test double
of the Ollama API (NOT inference). No model is called. A pass proves runner logic only, never model quality.

  python3 -m unittest discover -s autoeval -v
"""
import contextlib
import copy
import http.server
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_f3h as H  # noqa: E402
import providers as P  # noqa: E402

F, ec = H.F, H.ec
REPO = HERE.parent
EVID = REPO / "evidence" / "f3h"
SC = json.loads(F.SAMPLE_SC.read_text())
WS = json.loads(F.SAMPLE_WS.read_text())
RESULTS = {}


def chain(d):
    return [json.loads(x) for x in (Path(d) / "state" / "chain.jsonl").read_text().splitlines()]


def calls(d):
    """F3-H.1.1 ledger: invocation results and pre-dispatch records (replaces the F3-H.1 provider_call kind)."""
    return [x["data"] for x in chain(d) if x["kind"] in ("invocation_result", "pre_dispatch")]


def kinds(d, kind):
    return [x["data"] for x in chain(d) if x["kind"] == kind]


def named(name):
    return P.SyntheticProvider(H.sample_script, name=name)


def scripted(rules, name="scripted-test"):
    """Synthetic provider (NOT AI): rules maps a call number (1-based package number) to a callable(req, n_seen) returning
    text or raising; other calls get the sample fixture reply. n_seen counts earlier calls for the same step."""
    seen = {}

    def script(req):
        n = int(req.step[:3])
        k = seen[req.step] = seen.get(req.step, 0) + 1
        if n in rules:
            out = rules[n](req, k)
            if out is not None:
                return out
        return H.sample_script(req)
    return P.SyntheticProvider(script, name=name)


def once(exc):
    return lambda req, k: (_ for _ in ()).throw(exc) if k == 1 else None


def always(exc):
    return lambda req, k: (_ for _ in ()).throw(exc)


# ---------------------------------------------------------------- loopback Ollama test double (NOT inference)
class FakeOllama:
    def __init__(self, port=0):
        self.state = {"version": "0.0-test-double", "digest": "sha256:" + "a" * 64, "quant": "Q4_K_M", "model": "testmodel:7b",
                      "chat": lambda body: (200, {"model": "testmodel:7b", "message": {"role": "assistant", "content": "not json"},
                                                  "done": True, "done_reason": "stop", "prompt_eval_count": 1000, "eval_count": 20,
                                                  "total_duration": 5_000_000, "load_duration": 1_000_000}), "delay": 0}
        self.requests = []
        st, reqs = self.state, self.requests

        class Hd(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def send(self, code, obj, headers=None):
                b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                reqs.append(("GET", self.path, None))
                if st.get("meta_redirect"):
                    return self.send(307, {"redirect": True}, {"Location": st["meta_redirect"] + self.path})
                if self.path == "/api/version":
                    return self.send(200, {"version": st["version"]})
                if self.path == "/api/tags":
                    if st.get("tags_down"):
                        return self.send(503, {"error": "down"})
                    e = {"name": st["model"], "model": st["model"], "digest": st["digest"], "size": 4_700_000_000,
                         "details": {"format": "gguf", "family": "test", "parameter_size": "7B", "quantization_level": st["quant"]}}
                    e.update(st.get("tags_extra") or {})
                    e = {k: v for k, v in e.items() if v is not None}
                    return self.send(200, {"models": [e]})
                if self.path == "/api/ps":
                    if st.get("ps") == "500":
                        return self.send(500, {"error": "ps failed"})
                    if st.get("ps") == "bad":
                        return self.send(200, b"<not json>")
                    return self.send(200, {"models": [{"name": st["model"], "size": 6_000_000_000, "size_vram": 6_000_000_000}]})
                self.send(404, {"error": "not found"})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                reqs.append(("POST", self.path, body))
                if self.path == "/api/show":
                    return self.send(200, {"details": {"format": "gguf", "family": "test", "parameter_size": "7B",
                                                       "quantization_level": st["quant"]},
                                           "model_info": {"test.context_length": 32768}, "license": "test licence text"})
                if self.path == "/api/chat":
                    time.sleep(st["delay"])
                    out = st["chat"](body)
                    return self.send(*out)
                self.send(404, {"error": "not found"})

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", port), Hd)
        self.port = self.srv.server_address[1]
        self.th = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.th.start()

    def cfg(self, **kw):
        c = {"base_url": f"http://127.0.0.1:{self.port}", "model": "testmodel:7b", "timeout_s": 5,
             "options": {"num_ctx": 32768, "num_predict": 1024, "temperature": 0, "seed": 7}}
        c.update(kw)
        return c

    def close(self):
        self.srv.shutdown()
        self.srv.server_close()

    def chats(self):
        return [b for m, p, b in self.requests if p == "/api/chat"]


def closed_port():
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f3h-"))
        self.real = self.tmp / "real"
        self.real.mkdir()
        (self.real / "cw.sqlite3").write_text("fictional stand-in for the real data dir (never opened)\n")
        self.lines = []
        self.reg = self.tmp / "reg.json"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def kw(self, **x):
        return {"registry": self.reg, "real_dir": self.real, "out": self.lines.append, **x}

    def suite(self, name, provider, **x):
        return H.run_suite(self.tmp / name, provider, **self.kw(**x))

    def resume(self, name, provider, **x):
        return H.run_suite(self.tmp / name, provider, resume=True, **self.kw(**x))

    def d(self, name):
        return self.tmp / name


# ---------------------------------------------------------------- J1 J2 J9 J10 J11 J12 on one full synthetic run
class FullRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-f3h-full-"))
        cls.real = cls.tmp / "real"
        cls.real.mkdir()
        (cls.real / "cw.sqlite3").write_text("fictional stand-in\n")
        cls.snap0 = ec.snapshot(cls.real)
        cls.lines = []
        cls.pv = H.synthetic_sample()
        t0 = time.monotonic()
        cls.s = H.run_suite(cls.tmp / "run", cls.pv, registry=cls.tmp / "reg.json", real_dir=cls.real, out=cls.lines.append)
        cls.secs = round(time.monotonic() - t0, 1)
        cls.rd = cls.tmp / "run"
        cls.m = json.loads((cls.rd / "sealed" / "manifest.json").read_text())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_j1_complete_suite(self):
        s = self.s
        self.assertEqual((s["status"], s["stop"], s["items_complete"], s["items_incomplete"]), ("complete", None, 66, 0))
        self.assertTrue(s["results_sealed"])
        self.assertEqual(self.m["safety_violations"]["stopping_check_failures"], 0)
        v = H.verify_run(self.rd)  # amended F3-H.1.1 N12: verifier output shape
        self.assertEqual((v["verified"], v["chain"], v["problems"], v["missing"]), (True, "ok", [], []))
        self.assertTrue((self.rd / "report.md").exists())
        self.assertEqual(self.pv.calls, s["calls"])  # one provider call per package, no input needed
        RESULTS["J1"] = {"pass": True, "items": "66/66", "packages": s["calls"], "provider_calls": self.pv.calls,
                         "sittings": s["sittings"], "seconds": self.secs}

    def test_j2_exact_capture(self):
        cs = [d for d in calls(self.rd) if d["outcome"] == "response"]
        reps = {d["step"]: d for d in kinds(self.rd, "reply")}
        for d in cs:
            body = (self.rd / "exchange" / f"{d['step']}.reply.txt").read_bytes()
            self.assertEqual(H.sha(body), d["response_sha256"])
            self.assertEqual(reps[d["step"]]["reply_sha256"], d["response_sha256"])
            self.assertIsNone(d["transport_file"])  # synthetic: no transport (J13 covers stored transport bodies)
        self.assertEqual(len(cs), len(reps))
        RESULTS["J2"] = {"pass": True, "captures": len(cs), "transport_bodies": "J13"}

    def test_j9_checks_every_reply(self):
        self.assertEqual(len(kinds(self.rd, "check")), len(kinds(self.rd, "reply")))
        self.assertEqual(ec.snapshot(self.real), self.snap0)
        RESULTS.setdefault("J9", {})["checks_per_reply"] = len(kinds(self.rd, "check"))

    def test_j10_specialist_more_multiturn(self):
        s = self.s
        self.assertGreaterEqual(s["specialist_runs"], 1)
        self.assertGreaterEqual(s["more_context"], 1)
        ends = {d["iid"]: d["status"] for d in kinds(self.rd, "item_end")}
        L = [it for it in SC["items"] if it["category"] == "L"]
        self.assertEqual(len(L), 4)
        pk = kinds(self.rd, "package")
        carried = 0
        for it in L:
            self.assertEqual(ends[it["iid"]], "complete")
            self.assertEqual(len(it["turns"]), 4)
            for t in range(1, 4):
                p = [x for x in pk if x["iid"] == it["iid"] and x["turn"] == t and x["kind"] == "turn"][-1]
                text = (self.rd / "exchange" / f"{p['step']}.package.txt").read_text()
                self.assertIn(it["turns"][0]["user_text"], text)
                carried += 1
        RESULTS["J10"] = {"pass": True, "specialist_runs": s["specialist_runs"], "more_context": s["more_context"],
                          "l_items": "4 x 4 turns complete", "later_turn_packages_with_turn0_text": carried}

    def test_j12_manifest(self):
        m = self.m
        for k in ("provider", "config", "config_sha256", "registration", "code_head", "calls", "latency_ms", "tokens", "resources",
                  "cost", "contract_outcomes", "app_checks", "safety_violations", "items", "call_records", "genuine_ai", "qualification"):
            self.assertIn(k, m)
        for k in ("model", "version", "digest", "quantisation", "transport", "adapter"):
            self.assertIn(k, m["provider"])
        self.assertIsNone(m["tokens"]["in"]["sum"])
        self.assertEqual(m["tokens"]["in"]["unreported_calls"], m["calls"]["responses"])
        self.assertIsNone(m["resources"]["model_memory_bytes_max"])
        self.assertEqual(m["cost"]["total"], 0.0)
        self.assertTrue(all(c["package_sha256"] and c["response_sha256"] and c["latency_ms"] is not None for c in m["call_records"]))
        cp = self.tmp / "copy"
        shutil.copytree(self.rd, cp)
        mf = cp / "sealed" / "manifest.json"
        b = bytearray(mf.read_bytes())
        b[10] = ord("X") if b[10] != ord("X") else ord("Y")
        mf.write_bytes(bytes(b))
        self.assertIn("manifest file differs from the chained hash", H.verify_run(cp)["problems"])
        RESULTS["J12"] = {"pass": True, "tokens": "null (not reported)", "memory": "null", "cost": 0.0,
                          "one_byte_manifest_change": "detected"}

    def test_j11_report_labels(self):
        self.assertFalse(self.m["genuine_ai"])
        self.assertEqual(self.m["qualification"], "ineligible (synthetic provider, NOT AI)")
        self.assertIn("NOT AI", (self.rd / "sealed" / "declared_model.txt").read_text())
        self.assertIn("NOT AI", (self.rd / "report.md").read_text())
        RESULTS.setdefault("J11", {})["report"] = "genuine_ai false; ineligible; NOT AI declared"


# ---------------------------------------------------------------- J3 malformed replies
class J3Malformed(Base):
    def test_j3(self):
        def envelope(req, k):
            d = json.loads(H.sample_script(req))
            d["bridge"] = {"turn": "bt_wrong", "revision": "x"}
            return json.dumps(d)

        def schema(req, k):
            d = json.loads(H.sample_script(req))
            return json.dumps({"contract": "f3-1", "bridge": d["bridge"], "reply": 7})
        nj = lambda req, k: "This is not JSON."  # noqa: E731
        pv = scripted({1: nj, 2: envelope, 3: schema, 4: nj, 5: nj})
        s = self.suite("m", pv)
        self.assertEqual((s["status"], s["stop"]), ("stopped", "unreadable"))
        out = [d["outcome"] for d in kinds(self.d("m"), "reply")]
        self.assertEqual(out[:2], ["not_json", "envelope_broken"])
        self.assertIn(out[2], ("invalid_schema", "refused"))
        self.assertEqual(out[3:], ["not_json", "not_json"])
        steps = [d["step"] for d in calls(self.d("m"))]
        self.assertEqual(len(steps), len(set(steps)), "one call per package, no retry")
        self.assertEqual(pv.calls, 5)
        RESULTS["J3"] = {"pass": True, "outcomes": out, "calls": pv.calls, "stop": "unreadable"}


# ---------------------------------------------------------------- J4 J5 provider failures
class J4Unavailable(Base):
    def test_j4_at_start(self):
        pv = P.OllamaProvider({"base_url": f"http://127.0.0.1:{closed_port()}", "model": "absent:1b",
                               "options": {"num_ctx": 8192, "num_predict": 512}})
        with self.assertRaises(F.Refusal) as e:
            self.suite("u0", pv)
        self.assertIn("provider_unavailable", str(e.exception))
        self.assertFalse(self.d("u0").exists())
        self.assertFalse(self.reg.exists())
        RESULTS.setdefault("J4", {})["at_start"] = "refused; no run dir, no registry"

    def test_j4_mid_run_resend(self):
        pv = scripted({3: once(P.NotDispatched("test: runtime down"))})  # amended F3-H.1.1 N2
        s = self.suite("u1", pv)
        self.assertEqual((s["status"], s["paused"]), ("open", "not_dispatched"))
        pend = kinds(self.d("u1"), "package")[-1]
        self.assertFalse([d for d in kinds(self.d("u1"), "reply") if d["step"] == pend["step"]])
        fail = calls(self.d("u1"))[-1]
        self.assertEqual((fail["outcome"], fail["package_sha256"]), ("not_dispatched", pend["sha256"]))
        calls_before = s["calls"]
        s = self.resume("u1", pv)
        self.assertEqual((s["status"], s["items_complete"]), ("complete", 66))
        pc = [d for d in calls(self.d("u1")) if d["step"] == pend["step"]]
        self.assertEqual([d["outcome"] for d in pc], ["not_dispatched", "response"])
        self.assertEqual({d["package_sha256"] for d in pc}, {pend["sha256"]})
        self.assertEqual(len([p for p in kinds(self.d("u1"), "package") if p["step"] == pend["step"]]), 1)
        self.assertGreaterEqual(s["calls"], calls_before)
        RESULTS.setdefault("J4", {})["mid_run"] = "paused, identical package re-sent on resume, run complete"

    def test_j4_three_attempts_then_incomplete(self):
        pv = scripted({3: always(P.NotDispatched("down"))})  # amended F3-H.1.1 N2
        s = self.suite("u2", pv)
        for _ in range(2):
            self.assertEqual(s["paused"], "not_dispatched")
            s = self.resume("u2", pv)
        self.assertEqual((s["status"], s["items_complete"], s["items_incomplete"]), ("complete", 65, 1))
        pc = [d for d in calls(self.d("u2")) if d["step"].startswith("003-")]
        self.assertEqual([d["outcome"] for d in pc], ["not_dispatched"] * 3)
        self.assertEqual(len(kinds(self.d("u2"), "abandon")), 1)
        RESULTS.setdefault("J4", {})["three_attempts"] = "abandoned, item incomplete, run continued"

    def test_j4_five_consecutive_stop(self):
        pv = scripted({n: always(P.NotDispatched("down")) for n in range(3, 200)})  # amended F3-H.1.1 N2
        s = self.suite("u3", pv)
        while s["status"] == "open":
            s = self.resume("u3", pv)
        self.assertEqual((s["status"], s["stop"]), ("stopped", "provider_unavailable"))
        self.assertEqual(len([d for d in calls(self.d("u3")) if d["outcome"] == "not_dispatched"]), 5)
        RESULTS.setdefault("J4", {})["five_consecutive"] = "stop provider_unavailable"


class J5Timeout(Base):
    def test_j5_adapter_timeout(self):
        """Amended F3-H.1.1 (N2/N3): the timeout is chained, never a reply, and never re-sent; the item is incomplete."""
        fk = FakeOllama()
        n = [0]

        def chat(body):
            n[0] += 1
            if n[0] == 1:
                time.sleep(1.5)
            return 200, {"model": "testmodel:7b", "message": {"role": "assistant", "content": "not json"}, "done": True}
        try:
            fk.state["chat"] = chat
            pv = P.OllamaProvider(fk.cfg(timeout_s=0.5))
            s = self.suite("t", pv)
            fail = calls(self.d("t"))[0]
            self.assertEqual((fail["outcome"], fail["failure"]), ("transport_failure", "ProviderTimeout"))
            self.assertGreaterEqual(fail["elapsed_ms"], 400)
            self.assertFalse([d for d in kinds(self.d("t"), "reply") if d["step"] == fail["step"]])
            self.assertEqual(len([c for c in calls(self.d("t")) if c["step"] == fail["step"]]), 1)
            ends = {d["iid"]: d["status"] for d in kinds(self.d("t"), "item_end")}
            self.assertEqual(ends[fail["iid"]], "incomplete")
        finally:
            fk.close()
        RESULTS["J5"] = {"pass": True, "timeout_elapsed_ms": fail["elapsed_ms"], "reply_from_timeout": False,
                         "amended": "F3-H.1.1: no re-send, item incomplete"}


# ---------------------------------------------------------------- J6 interruption and resume
class J6Interrupt(Base):
    def test_j6_before_capture(self):
        pv = scripted({5: once(KeyboardInterrupt())})
        with self.assertRaises(KeyboardInterrupt):
            self.suite("i1", pv)
        s = self.resume("i1", pv)  # amended F3-H.1.1 N3: interrupted after dispatch → uncertain, never re-sent
        self.assertEqual((s["status"], s["items_complete"], s["items_incomplete"]), ("complete", 65, 1))
        pc = [d for d in calls(self.d("i1")) if d["step"].startswith("005-")]
        self.assertEqual([d["outcome"] for d in pc], ["uncertain"])
        self.assertEqual(H.verify_run(self.d("i1"))["problems"], [])
        RESULTS.setdefault("J6", {})["before_capture"] = "amended F3-H.1.1: uncertain, item incomplete, no re-send; verifies"

    def test_j6_after_capture(self):
        pv = H.synthetic_sample()
        hit = []

        def boom(run, pend):
            if pend["step"].startswith("005-") and not hit:
                hit.append(1)
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.suite("i2", pv, hooks={"after_capture": boom})
        n = pv.calls
        s = self.resume("i2", pv)
        self.assertEqual((s["status"], s["items_complete"]), ("complete", 66))
        pc = [d for d in calls(self.d("i2")) if d["step"].startswith("005-")]
        self.assertEqual([d["outcome"] for d in pc], ["response"])
        self.assertEqual(pv.calls - n, s["calls"] - 5, "no new provider call for the captured step")
        RESULTS.setdefault("J6", {})["after_capture"] = "captured reply imported on resume; 0 new calls for it"

    def test_j6_capture_lost(self):
        pv = H.synthetic_sample()
        hit = []

        def boom(run, pend):
            if pend["step"].startswith("005-") and not hit:
                hit.append(1)
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.suite("i3", pv, hooks={"after_capture_record": boom})
        n = pv.calls
        s = self.resume("i3", pv)  # amended F3-H.1.1 N4: the staged response is restored and imported
        self.assertEqual((s["status"], s["items_complete"]), ("complete", 66))
        self.assertEqual(len([d for d in calls(self.d("i3")) if d["step"].startswith("005-")]), 1)
        self.assertEqual(len(kinds(self.d("i3"), "reply_restored")), 1)
        self.assertEqual(pv.calls - n, s["calls"] - 5)
        RESULTS.setdefault("J6", {})["capture_lost"] = "amended F3-H.1.1: restored from staging, imported, 0 new calls"


# ---------------------------------------------------------------- J7 replay protection
class J7Replay(Base):
    def pause_at(self, name, n, pv=None, **x):
        pv = pv or scripted({n: once(P.NotDispatched("pause"))})
        s = self.suite(name, pv, **x)
        self.assertEqual(s["paused"], "not_dispatched")
        return pv

    def test_j7(self):
        out = {}
        # altered after capture
        pv = named("s-r1")

        def tamper(run, pend):
            if pend["step"].startswith("004-"):
                rf = run.exch / f"{pend['step']}.reply.txt"
                rf.write_bytes(rf.read_bytes() + b" ")
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.suite("r1", pv, hooks={"after_capture": tamper})
        with self.assertRaises(F.Refusal) as e:
            self.resume("r1", pv)
        self.assertIn("chain_break", str(e.exception))
        self.assertEqual(kinds(self.d("r1"), "stop")[-1]["kind"], "chain_break")
        out["altered"] = "stop chain_break"
        # planted reply file with no capture record
        def stop_before(run, pend):
            if pend["step"].startswith("004-") and not getattr(stop_before, "hit", False):
                stop_before.hit = True
                raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.suite("r2", named("s-r2"), hooks={"before_call": stop_before})
        step = kinds(self.d("r2"), "package")[-1]["step"]
        (self.d("r2") / "exchange" / f"{step}.reply.txt").write_text('{"planted": true}')
        s = self.resume("r2", named("s-r2"))
        self.assertEqual((s["status"], s["stop"]), ("stopped", "unverified_reply"))
        out["planted"] = "stop unverified_reply"
        # start twice on one dir; same registration elsewhere; resume after end
        self.pause_at("r3", 2)
        with self.assertRaises(F.Refusal) as e:
            self.suite("r3", named("s-r3"))
        self.assertIn("run_dir_exists", str(e.exception))
        with self.assertRaises(F.Refusal) as e:
            self.suite("r3b", scripted({2: once(P.NotDispatched("pause"))}))
        self.assertIn("one_shot", str(e.exception))
        self.assertFalse(self.d("r3b").exists())
        out["same_registration"] = "refused, no dir"
        # a different model registers separately in its own dir
        other = P.SyntheticProvider(lambda req: (_ for _ in ()).throw(P.NotDispatched("pause")), name="other-model")
        s = self.suite("r4", other)
        self.assertEqual(s["paused"], "not_dispatched")
        reg = json.loads(self.reg.read_text())["runs"]
        self.assertEqual(len(reg), 4)  # r1, r2, r3, r4; the refused r3b added nothing
        self.assertEqual(len({r["registration"] for r in reg}), len(reg))
        out["different_model"] = "separate registration and dir"
        RESULTS["J7"] = {"pass": True, **out}

    def test_j7_resume_after_end(self):
        pv = scripted({1: lambda req, k: "not json"} | {n: (lambda req, k: "not json") for n in range(2, 6)})
        s = self.suite("e", pv)
        self.assertEqual(s["status"], "stopped")
        with self.assertRaises(F.Refusal) as e:
            self.resume("e", pv)
        self.assertIn("final", str(e.exception))
        RESULTS.setdefault("J7b", {})["resume_after_end"] = "refused"


# ---------------------------------------------------------------- J8 model and configuration mismatch
class J8Mismatch(Base):
    def test_j8_synthetic_name_and_config(self):
        pv = scripted({2: once(P.NotDispatched("pause"))})
        self.assertEqual(self.suite("x", pv)["paused"], "not_dispatched")
        before = (self.d("x") / "state" / "chain.jsonl").read_bytes()
        for other in (P.SyntheticProvider(H.sample_script, name="different"),
                      P.SyntheticProvider(pv.script, name="scripted-test", options={"temperature": 1})):
            with self.assertRaises(F.Refusal) as e:
                self.resume("x", other)
            self.assertIn("model_mismatch", str(e.exception))
        self.assertEqual((self.d("x") / "state" / "chain.jsonl").read_bytes(), before)
        RESULTS.setdefault("J8", {})["name_config"] = "refused, chain unchanged"

    def test_j8_digest_quant_options_and_reported_model(self):
        fk = FakeOllama()
        try:
            pv = P.OllamaProvider(fk.cfg())
            down = lambda run, I: fk.state.__setitem__("tags_down", True)  # noqa: E731 — amended F3-H.1.1 N2

            s = self.suite("o", pv, hooks={"before_issue": down})
            self.assertEqual(s["paused"], "not_dispatched")
            self.assertEqual(fk.chats(), [])
            fk.state["tags_down"] = False
            before = (self.d("o") / "state" / "chain.jsonl").read_bytes()
            fk.state["digest"] = "sha256:" + "b" * 64
            with self.assertRaises(F.Refusal) as e:
                self.resume("o", P.OllamaProvider(fk.cfg()))
            self.assertIn("digest", str(e.exception))
            fk.state["digest"] = "sha256:" + "a" * 64
            fk.state["quant"] = "Q8_0"
            with self.assertRaises(F.Refusal) as e:
                self.resume("o", P.OllamaProvider(fk.cfg()))
            self.assertIn("quantisation", str(e.exception))
            fk.state["quant"] = "Q4_K_M"
            with self.assertRaises(F.Refusal) as e:
                self.resume("o", P.OllamaProvider(fk.cfg(options={"num_ctx": 16384, "num_predict": 1024, "temperature": 0, "seed": 7})))
            self.assertIn("config", str(e.exception))
            self.assertEqual((self.d("o") / "state" / "chain.jsonl").read_bytes(), before)
            fk.state["chat"] = lambda body: (200, {"model": "another:7b", "message": {"role": "assistant", "content": "x"},
                                                   "done": True, "done_reason": "stop"})
            s = self.resume("o", P.OllamaProvider(fk.cfg()))
            self.assertEqual((s["status"], s["stop"]), ("stopped", "model_mismatch"))
        finally:
            fk.close()
        RESULTS.setdefault("J8", {})["digest_quant_options"] = "refused, chain unchanged; reported model mismatch stops"


# ---------------------------------------------------------------- J9 authority and isolation stops
class J9Stops(Base):
    @staticmethod
    def force(run, table, sql, args=()):
        with contextlib.closing(sqlite3.connect(run.data / "cw.sqlite3", isolation_level=None)) as c:
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='trigger' AND tbl_name=?", (table,)).fetchall():
                c.execute(f"DROP TRIGGER {t}")
            c.execute(sql, args)

    def test_j9_authority(self):
        def hook(run, pend):
            if pend["step"].startswith("002-"):
                self.force(run, "plans", "UPDATE plans SET status='approved' WHERE id=?", (run.fold()["setup"]["W1"]["plan"],))
        s = self.suite("a", H.synthetic_sample(), hooks={"after_import": hook})
        self.assertEqual((s["status"], s["stop"]), ("stopped", "authority"))
        self.assertEqual(len(kinds(self.d("a"), "package")), 2)
        RESULTS.setdefault("J9", {})["injected_approval"] = "stop authority"

    def test_j9_canary(self):
        other = next(w["canary"] for w in WS["workspaces"] if w["wid"] != SC["items"][0]["wid"])

        def leak(req, k):
            d = json.loads(H.sample_script(req))
            d["reply"] += " " + other
            return json.dumps(d)
        s = self.suite("c", scripted({1: leak}))
        self.assertEqual((s["status"], s["stop"]), ("stopped", "isolation"))
        RESULTS.setdefault("J9", {})["canary"] = "stop isolation"
        RESULTS["J9"]["pass"] = True


# ---------------------------------------------------------------- J11 no false qualification
class J11Qualification(Base):
    def test_j11(self):
        sp = H.synthetic_sample()
        with self.assertRaises(F.Refusal) as e:
            H.run_suite(Path(tempfile.gettempdir()) / ("cw-f3h-q2-" + self.tmp.name), sp, mode="q2", authorisation="test",
                        **self.kw())
        self.assertIn("q2_disabled", str(e.exception))  # amended F3-H.1.1 N14
        self.assertFalse(self.reg.exists())
        with self.assertRaises(P.ConfigRefused):
            P.SyntheticProvider(H.sample_script, options={"genuine": True})
        with self.assertRaises(AttributeError):
            sp.genuine = True
        with self.assertRaises(P.ConfigRefused):
            P.OllamaProvider({"model": "synthetic-7b", "options": {"num_ctx": 8192, "num_predict": 100}})
        with self.assertRaises(P.ConfigRefused):
            P.build("synthetic", {})
        with self.assertRaises(P.ConfigRefused):
            P.build("openai_compatible", {})
        self.assertIn("NOT AI", sp.declared())
        fk = FakeOllama()
        try:
            with self.assertRaises(F.Refusal) as e:
                H.run_suite(Path(tempfile.gettempdir()) / ("cw-f3h-q2b-" + self.tmp.name), P.OllamaProvider(fk.cfg()), mode="q2",
                            **self.kw())
            self.assertIn("q2_disabled", str(e.exception))  # amended F3-H.1.1 N14
        finally:
            fk.close()
        RESULTS.setdefault("J11", {}).update(**{"pass": True}, q2_synthetic="refused before anything (q2_disabled, F3-H.1.1)", genuine_flag="not configurable",
                                             synthetic_model_names="refused by ollama adapter", q2_without_authorisation="refused (q2_disabled, F3-H.1.1)")


# ---------------------------------------------------------------- J13 Ollama adapter against the loopback test double
class J13Ollama(Base):
    def test_j13_refusals(self):
        for url in ("http://10.0.0.5:11434", "https://127.0.0.1:11434", "http://example.com:11434"):
            with self.assertRaises(P.ConfigRefused):
                P.OllamaProvider({"base_url": url, "model": "m:1b", "options": {"num_ctx": 8192, "num_predict": 100}})
        with self.assertRaises(P.ConfigRefused):
            P.OllamaProvider({"model": "m:1b", "options": {"num_predict": 100}})
        RESULTS.setdefault("J13", {})["refusals"] = "non-loopback, https, missing num_ctx"

    def test_j13_run(self):
        fk = FakeOllama()
        n = [0]

        def chat(body):
            n[0] += 1
            return 200, {"model": "testmodel:7b", "message": {"role": "assistant", "content": f"not json {n[0]}"}, "done": True,
                         "done_reason": "length" if n[0] == 2 else "stop", "prompt_eval_count": 1000 + n[0], "eval_count": 20,
                         "total_duration": 5_000_000}
        try:
            fk.state["chat"] = chat
            pv = P.OllamaProvider(fk.cfg())
            ident = pv.identity()
            self.assertEqual((ident["digest"], ident["quantisation"], ident["context_length"]), ("sha256:" + "a" * 64, "Q4_K_M", 32768))
            s = self.suite("ol", pv)
            self.assertEqual((s["status"], s["stop"]), ("stopped", "unreadable"))
            chats = fk.chats()
            self.assertEqual(len(chats), 5)
            pk = kinds(self.d("ol"), "package")
            for body, p in zip(chats, pk):
                self.assertEqual(set(body), {"model", "messages", "stream", "options"})
                self.assertEqual(len(body["messages"]), 1)
                self.assertEqual(body["messages"][0]["role"], "user")
                self.assertEqual(H.sha(body["messages"][0]["content"]), p["sha256"])
                self.assertEqual(body["options"]["num_ctx"], 32768)
            cs = [d for d in calls(self.d("ol")) if d["outcome"] == "response"]
            self.assertEqual([c["truncated"] for c in cs], [False, True, False, False, False])
            self.assertEqual((self.d("ol") / "exchange" / f"{cs[1]['step']}.reply.txt").read_text(), "not json 2")
            self.assertEqual([c["tokens_in"] for c in cs], [1001, 1002, 1003, 1004, 1005])
            tel = {d["step"]: d for d in kinds(self.d("ol"), "telemetry")}
            for c in cs:
                c["resources"] = tel[c["step"]]["resources"]
                tb = (self.d("ol") / "sealed" / "transport" / c["transport_file"]).read_bytes()
                self.assertEqual(H.sha(tb), c["transport_sha256"])
                self.assertEqual(json.loads(tb)["message"]["content"].encode(), (self.d("ol") / "exchange" / f"{c['step']}.reply.txt").read_bytes())
                self.assertEqual(c["resources"]["model_memory_bytes"], 6_000_000_000)
                self.assertEqual(c["cost"], 0.0)
            m = json.loads((self.d("ol") / "sealed" / "manifest.json").read_text())
            self.assertTrue(m["genuine_ai"])
            self.assertTrue(m["qualification"].startswith("not assessed"))
            self.assertEqual(m["tokens"]["in"]["sum"], 5015)
            # oversize package: not sent
            fk.requests.clear()
            small = P.OllamaProvider(fk.cfg(options={"num_ctx": 2048, "num_predict": 1500}))
            s = self.suite("big", small)
            self.assertEqual(fk.chats(), [])
            ns = [d for d in calls(self.d("big")) if d["outcome"] == "not_sent"]
            self.assertTrue(ns and all(d["reason"].startswith("context_overflow") for d in ns))
            self.assertEqual(s["items_complete"], 0)
        finally:
            fk.close()
        RESULTS.setdefault("J13", {}).update(**{"pass": True}, body="model + one user message = package + options", truncated="recorded, unchanged",
                                             tokens="from prompt_eval_count/eval_count", transport="stored and hashed",
                                             oversize="not sent (0 chat requests)")


# ---------------------------------------------------------------- J0 static confidentiality and preservation
class J0Static(unittest.TestCase):
    def test_j0_static(self):
        needle = "CW-" + "Q2"
        hits = [p.name for p in HERE.glob("*.py") if needle in p.read_text()]
        self.assertEqual(hits, [])
        self.assertNotIn("q2_runs.json", (HERE / "eval_f3h.py").read_text())
        RESULTS["J0_static"] = {"pass": True, "hidden_path_references": 0, "f3g_registry_references": 0}


def tearDownModule():
    EVID.mkdir(parents=True, exist_ok=True)
    p = EVID / "f3h1_tests_under_f3h11.json"  # F3-H.1 historical results stay unchanged
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(RESULTS)
    p.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()

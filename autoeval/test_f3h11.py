"""F3-H.1.1 integrity closeout K0-K11 (docs/F3H11_ACCEPTANCE.md; criteria committed in 09c864c before code).

Public synthetic data only: the BUILDER SAMPLE (NOT EVALUATION), synthetic providers (NOT AI) and a loopback HTTP test double
of the Ollama API. The double proves transport logic only, never genuine local inference (N15). Abrupt termination uses real
subprocesses killed with SIGKILL (by their own exact PID or by the test, by exact PID).

  python3 -m unittest discover -s autoeval -v
"""
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import eval_f3h as H  # noqa: E402
import providers as P  # noqa: E402
import test_f3h as T1  # noqa: E402  (shared helpers: FakeOllama, chain readers)

F, ec = H.F, H.ec
REPO = HERE.parent
EVID = REPO / "evidence" / "f3h"
SC = json.loads(F.SAMPLE_SC.read_text())
RESULTS = {}
chain, kinds, calls, FakeOllama = T1.chain, T1.kinds, T1.calls, T1.FakeOllama
BIND = re.compile(r'"bridge": \{"turn": "([^"]+)", "revision": "([^"]+)"\}')

DRIVER = r'''
import json, os, signal, sys, time
cfg = json.loads(sys.argv[1])
sys.path.insert(0, cfg["autoeval"])
import eval_f3h as H, providers as P
hooks = {}
k = cfg.get("kill")
if k:
    def hook(run, pend=None, *rest):
        if pend is None or (isinstance(pend, dict) and pend["step"].startswith(k["step"])):
            os.kill(os.getpid(), signal.SIGKILL)
    hooks[k["hook"]] = hook
pc = cfg["provider"]
if pc["kind"] == "ollama":
    pv = P.OllamaProvider(pc["cfg"])
else:
    def script(req):
        if pc.get("sleep_step") and req.step.startswith(pc["sleep_step"]):
            if pc.get("marker"):
                open(pc["marker"], "w").write("x")
            time.sleep(pc["sleep"])
            if pc.get("then") == "not_dispatched":
                raise P.NotDispatched("test pause")
        return H.sample_script(req)
    pv = P.SyntheticProvider(script, name=pc.get("name", "sub"))
kw = dict(registry=cfg["registry"], real_dir=cfg["real"], out=lambda s: None, hooks=hooks)
try:
    if cfg["op"] == "start":
        s = H.run_suite(cfg["run_dir"], pv, **kw)
    elif cfg["op"] == "resume":
        s = H.run_suite(cfg["run_dir"], pv, resume=True, **kw)
    else:
        s = H.finalize_dir(cfg["run_dir"], **kw)
    print(json.dumps({"status": "ok", "run": {x: s.get(x) for x in ("status", "stop", "paused")}}))
except H.Refusal as e:
    print(json.dumps({"status": "refused", "reason": str(e)}))
'''


def valid_reply(prompt):
    """A well-formed f3-1 reply bound to the package (test double, NOT AI): no offers, no needs."""
    m = BIND.search(prompt)
    return json.dumps({"contract": "f3-1", "bridge": {"turn": m.group(1), "revision": m.group(2)},
                       "understanding": {"intent": "general", "help_level": "discuss", "deliverable": "", "exclusions": [],
                                         "constraints": [], "user_material": [], "premises_used": []},
                       "needs": [], "reply": "[TEST DOUBLE, NOT AI] reply.", "deliverables": [], "claims": [], "capabilities": []})


def chat_ok(body, model="testmodel:7b"):
    return 200, {"model": model, "message": {"role": "assistant", "content": valid_reply(body["messages"][0]["content"])},
                 "done": True, "done_reason": "stop", "prompt_eval_count": 100, "eval_count": 10}


def chats_for(fk, package_sha):
    return [b for b in fk.chats() if H.sha(b["messages"][0]["content"]) == package_sha]


class Tracker(P.SyntheticProvider):
    """Synthetic sample provider (NOT AI) that records which steps reached generate()."""

    def __init__(self, name, script=None):
        self.steps = []
        inner = script or H.sample_script

        def s(req):
            self.steps.append(req.step)
            return inner(req)
        super().__init__(s, name=name)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-f3h11-"))
        self.real = self.tmp / "real"
        self.real.mkdir()
        (self.real / "cw.sqlite3").write_text("fictional stand-in for the real data dir (never opened)\n")
        self.reg = self.tmp / "reg.json"
        self.procs = []

    def tearDown(self):
        for p in self.procs:  # only processes this test started, by exact PID
            if p.poll() is None:
                os.kill(p.pid, signal.SIGKILL)
                p.wait()
            for f in (p.stdout, p.stderr):  # PF3: a killed child's pipes are closed here
                if f and not f.closed:
                    f.close()
        for c in self.tmp.glob("*/state/chain.jsonl"):
            self.reap(c.parent.parent)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def reap(self, run_dir):
        """Stop an app server left by a runner this test SIGKILLed: exact PID from the chain, command verified first."""
        r = H.AutoRun(run_dir, F.SAMPLE_WS, F.SAMPLE_SC, out=lambda s: None)
        try:
            r.chain.load()
        except F.Stop:
            return None
        pid = r.orphan_server()
        if pid:
            os.kill(pid, signal.SIGTERM)
            t0 = time.monotonic()
            while time.monotonic() - t0 < 15:
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.05)
        return pid

    def kw(self, **x):
        return {"registry": self.reg, "real_dir": self.real, "out": lambda s: None, **x}

    def d(self, name):
        return self.tmp / name

    def suite(self, name, pv, **x):
        return H.run_suite(self.d(name), pv, **self.kw(**x))

    def resume(self, name, pv, **x):
        return H.run_suite(self.d(name), pv, resume=True, **self.kw(**x))

    def spawn(self, name, op, provider, kill=None, registry=None):
        cfg = {"autoeval": str(HERE), "run_dir": str(self.d(name)), "registry": str(registry or self.reg), "real": str(self.real),
               "op": op, "provider": provider, "kill": kill}
        drv = self.tmp / "driver.py"
        if not drv.exists():
            drv.write_text(DRIVER)
        p = subprocess.Popen([sys.executable, "-I", str(drv), json.dumps(cfg)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             text=True)
        self.procs.append(p)
        return p

    def finish(self, p, timeout=120):
        out, err = p.communicate(timeout=timeout)
        return p.returncode, out, err

    def ends(self, name):
        return {d["iid"]: d["status"] for d in kinds(self.d(name), "item_end")}

    def verified(self, name):
        v = H.verify_run(self.d(name))
        self.assertTrue(v["verified"], v)
        return v


# ---------------------------------------------------------------- K1 abrupt termination after dispatch (external SIGKILL)
class K1Kill(Base):
    def test_k1(self):
        fk = FakeOllama()
        gate, seen = threading.Event(), []

        def chat(body):
            if not seen:
                seen.append(H.sha(body["messages"][0]["content"]))
                gate.wait(20)
            return chat_ok(body)
        try:
            fk.state["chat"] = chat
            cfg = fk.cfg(timeout_s=60)
            p = self.spawn("k1", "start", {"kind": "ollama", "cfg": cfg})
            t0 = time.monotonic()
            while not seen and time.monotonic() - t0 < 60:
                time.sleep(0.05)
            self.assertTrue(seen, "the double never received the request")
            os.kill(p.pid, signal.SIGKILL)  # exact PID of the process this test started
            p.wait()
            gate.set()
            pkg_sha = seen[0]
            before = (self.d("k1") / "state" / "chain.jsonl").read_bytes()
            with self.assertRaises(F.Refusal) as e:
                self.resume("k1", P.OllamaProvider(cfg))
            self.assertIn("orphan_server", str(e.exception))
            self.assertEqual((self.d("k1") / "state" / "chain.jsonl").read_bytes(), before)
            self.assertTrue(self.reap(self.d("k1")))
            s = self.resume("k1", P.OllamaProvider(cfg))
            res = [d for d in calls(self.d("k1")) if d.get("package_sha256") == pkg_sha]
            self.assertEqual([d["outcome"] for d in res], ["uncertain"])
            self.assertEqual(len(chats_for(fk, pkg_sha)), 1)
            self.assertEqual(self.ends("k1")[res[0]["iid"]], "incomplete")
            self.assertEqual((s["status"], s["items_complete"], s["items_incomplete"]), ("complete", 65, 1))
            self.verified("k1")
        finally:
            gate.set()
            fk.close()
        RESULTS["K1"] = {"pass": True, "orphan_app_server": "resume refused until stopped by exact PID", "killed_after_receipt": "uncertain", "re_sends": 0, "run": "complete 65/66, verified"}


# ---------------------------------------------------------------- K2 timeout after receipt
class K2Timeout(Base):
    def test_k2(self):
        fk = FakeOllama()
        n = [0]

        def chat(body):
            n[0] += 1
            if n[0] == 2:
                time.sleep(1.5)
            return chat_ok(body)
        try:
            fk.state["chat"] = chat
            pv = P.OllamaProvider(fk.cfg(timeout_s=0.5))
            s = self.suite("k2", pv)
            tf = [d for d in calls(self.d("k2")) if d["outcome"] == "transport_failure"]
            self.assertEqual(len(tf), 1)
            self.assertEqual(tf[0]["failure"], "ProviderTimeout")
            self.assertEqual(len(chats_for(fk, tf[0]["package_sha256"])), 1)
            self.assertEqual((s["status"], s["items_incomplete"]), ("complete", 1))
            self.verified("k2")
            # K7 (transport body): a stored transport body changed after the run
            cp = self.tmp / "k2copy"
            shutil.copytree(self.d("k2"), cp)
            tb = sorted((cp / "sealed" / "transport").glob("*.json"))[0]
            tb.write_bytes(tb.read_bytes() + b" ")
            v = H.verify_run(cp)
            self.assertFalse(v["verified"])
            self.assertTrue(any("transport_file" in x for x in v["problems"]), v)
        finally:
            fk.close()
        RESULTS["K2"] = {"pass": True, "timeout": "transport_failure ProviderTimeout", "re_sends": 0, "item": "incomplete"}


# ---------------------------------------------------------------- K3 crash windows (self-SIGKILL in a subprocess)
class K3Windows(Base):
    def window(self, name, hook, step="004-"):
        rc, out, err = self.finish(self.spawn(name, "start", {"kind": "synthetic", "name": "k3"}, kill={"hook": hook, "step": step},
                                              registry=self.tmp / f"reg_{name}.json"))
        self.assertEqual(rc, -signal.SIGKILL, (out, err[-500:]))
        self.reap(self.d(name))
        tr = Tracker("k3")
        s = self.resume(name, tr, registry=self.tmp / f"reg_{name}.json")
        return s, tr

    def test_k3(self):
        out = {}
        s, tr = self.window("a", "after_receive")
        r = [d for d in calls(self.d("a")) if d["step"].startswith("004-")]
        self.assertEqual(([d["outcome"] for d in r], r[0]["staged"]), (["uncertain"], {}))
        self.assertFalse([x for x in tr.steps if x.startswith("004-")])
        self.assertEqual((s["status"], s["items_incomplete"]), ("complete", 1))
        self.verified("a")
        out["a_after_receive"] = "uncertain, no staged evidence, incomplete, 0 re-calls"
        s, tr = self.window("b", "after_stage")
        r = [d for d in calls(self.d("b")) if d["step"].startswith("004-")]
        self.assertEqual([d["outcome"] for d in r], ["uncertain"])
        self.assertIn("response", r[0]["staged"])
        self.assertFalse([x for x in tr.steps if x.startswith("004-")])
        self.assertEqual(s["items_incomplete"], 1)
        self.verified("b")
        out["b_after_stage"] = "uncertain with staged hash recorded, incomplete, 0 re-calls"
        s, tr = self.window("c", "after_capture_record")
        self.assertEqual(len(kinds(self.d("c"), "reply_restored")), 1)
        self.assertFalse([x for x in tr.steps if x.startswith("004-")])
        self.assertEqual((s["status"], s["items_complete"]), ("complete", 66))
        self.verified("c")
        out["c_after_capture_record"] = "restored from staging, imported, 0 re-calls"
        s, tr = self.window("d", "after_import_started")
        self.assertFalse([x for x in tr.steps if x.startswith("004-")])
        self.assertEqual(s["items_incomplete"], 1)
        ab = [x for x in kinds(self.d("d"), "abandon") if x["step"].startswith("004-")]
        self.assertTrue(ab and ab[0]["tainted"] and ab[0]["reason"].startswith("import_uncertain"))
        self.verified("d")
        out["d_after_import_started"] = "import_uncertain, incomplete, 0 re-calls"
        s, tr = self.window("e", "after_checks")
        pk = kinds(self.d("e"), "package")
        sub = [p for p in pk if p["step"].startswith("004-")][0]["sub"]
        self.assertEqual(len([p for p in pk if p["sub"] == sub]), 1)
        self.assertFalse([x for x in tr.steps if x.startswith("004-")])
        self.assertEqual((s["status"], s["items_incomplete"]), ("complete", 1))  # its app checks were never recorded
        self.verified("e")
        out["e_after_reply_before_checks"] = "no new package; item incomplete (import without a check record)"
        RESULTS["K3"] = {"pass": True, **out}


# ---------------------------------------------------------------- K4 dispatched failures are never retried
class K4NoRetry(Base):
    def test_k4(self):
        pv = T1.scripted({3: T1.always(P.ProviderUnavailable("down after send"))}, name="k4")
        s = self.suite("k4", pv)
        r = [d for d in calls(self.d("k4")) if d["step"].startswith("003-")]
        self.assertEqual([d["outcome"] for d in r], ["transport_failure"])
        self.assertEqual((s["status"], s["items_incomplete"], s["paused"]), ("complete", 1, None))
        RESULTS["K4"] = {"pass": True, "dispatched_failure": "transport_failure, 1 attempt, incomplete",
                         "not_dispatched_retry": "J4 (amended): paused, identical re-send, limits 3/5"}


# ---------------------------------------------------------------- K5 attempt caps and expiry after dispatch
class K5Caps(Base):
    def setUp(self):
        super().setUp()
        self.saved = dict(H.ATTEMPT_CAPS)

    def tearDown(self):
        H.ATTEMPT_CAPS.clear()
        H.ATTEMPT_CAPS.update(self.saved)
        super().tearDown()

    def test_k5_total_and_not_dispatched(self):
        H.ATTEMPT_CAPS["calls"] = 3
        pv = T1.scripted({1: T1.once(P.NotDispatched("pause"))}, name="k5a")
        s = self.suite("t", pv)
        self.assertEqual(s["paused"], "not_dispatched")
        s = self.resume("t", pv)
        self.assertEqual((s["status"], s["stop"]), ("stopped", "attempt_cap"))
        inv = kinds(self.d("t"), "invocation")
        self.assertEqual(len(inv), 4)
        self.assertEqual(len([d for d in calls(self.d("t")) if d["outcome"] == "response"]), 3)
        RESULTS.setdefault("K5", {})["total"] = "stop attempt_cap at 3 counted; the not-dispatched attempt not counted"

    def test_k5_sitting(self):
        H.ATTEMPT_CAPS["sitting"] = 2
        s = self.suite("s", T1.named("k5s"))
        recs = chain(self.d("s"))
        per, cur = [], None
        for r in recs:
            if r["kind"] == "sitting_start":
                per.append(0)
            elif r["kind"] == "invocation":
                per[-1] += 1
        self.assertTrue(per and max(per) <= 2, per)
        self.assertEqual((s["status"], s["stop"]), ("stopped", "sitting_cap"))
        RESULTS.setdefault("K5", {})["sitting"] = f"≤2 invocations per sitting {per}; F3-F sitting cap then stops"

    def test_k5_more_and_specialist(self):
        H.ATTEMPT_CAPS["more"] = 0
        H.ATTEMPT_CAPS["spec"] = 0
        self.suite("m", T1.named("k5m"))
        inv = kinds(self.d("m"), "invocation")
        self.assertFalse([d for d in inv if d["kind"] in ("more_context", "specialist_run")])
        caps = [d for d in kinds(self.d("m"), "pre_dispatch") if d["outcome"] == "cap"]
        self.assertEqual({d["kind"] for d in caps}, {"more_context", "specialist_run"})
        RESULTS.setdefault("K5", {})["more_specialist"] = f"{len(caps)} packages abandoned undispatched at the cap"

    def test_k5_expiry_after_dispatch(self):
        off = [timedelta(0)]
        clock = lambda: F.utc_now() + off[0]  # noqa: E731

        def jump(run, pend):
            if pend["step"].startswith("003-"):
                off[0] = timedelta(days=2)
        s = self.suite("x", T1.named("k5x"), clock=clock, hooks={"after_capture": jump})
        rep = [d for d in kinds(self.d("x"), "reply") if d["step"].startswith("003-")]
        self.assertEqual(rep[0]["outcome"], "expired")
        sub = rep[0]["sub"]
        self.assertEqual(len([p for p in kinds(self.d("x"), "package") if p["sub"] == sub]), 1)
        self.assertFalse(kinds(self.d("x"), "reexport"))
        self.assertEqual(self.ends("x")[rep[0]["iid"]], "incomplete")
        self.assertEqual(s["status"], "complete")
        RESULTS.setdefault("K5", {})["expiry_after_dispatch"] = "expired, item incomplete, no re-export"
        RESULTS["K5"]["pass"] = True


# ---------------------------------------------------------------- K6 concurrency
class K6Concurrency(Base):
    def test_k6_same_dir(self):
        prov = {"kind": "synthetic", "name": "k6", "sleep_step": "001-", "sleep": 2, "then": "not_dispatched"}
        a, b = self.spawn("c", "start", prov), self.spawn("c", "start", prov)
        ra, rb = json.loads(self.finish(a)[1]), json.loads(self.finish(b)[1])
        self.assertEqual(sorted([ra["status"], rb["status"]]), ["ok", "refused"], (ra, rb))
        self.assertEqual(len(json.loads(self.reg.read_text())["runs"]), 1)
        self.verified_chain("c")
        RESULTS.setdefault("K6", {})["same_dir"] = "one run, one refused"

    def verified_chain(self, name):
        F.Chain(self.d(name) / "state").load()
        inv = kinds(self.d(name), "invocation")
        res = {(d["step"], d["attempt"]): d["outcome"] for d in kinds(self.d(name), "invocation_result")}
        disp = [d["step"] for d in inv if res.get((d["step"], d["attempt"])) != "not_dispatched"]
        self.assertEqual(len(disp), len(set(disp)))

    def test_k6_same_registration(self):
        prov = {"kind": "synthetic", "name": "k6r", "sleep_step": "001-", "sleep": 1, "then": "not_dispatched"}
        a, b = self.spawn("r1", "start", prov), self.spawn("r2", "start", prov)
        ra, rb = json.loads(self.finish(a)[1]), json.loads(self.finish(b)[1])
        self.assertEqual(sorted([ra["status"], rb["status"]]), ["ok", "refused"], (ra, rb))
        self.assertIn("one_shot", (ra if ra["status"] == "refused" else rb)["reason"])
        self.assertEqual(len(json.loads(self.reg.read_text())["runs"]), 1)
        RESULTS.setdefault("K6", {})["same_registration"] = "one run, other refused one_shot"

    def test_k6_resume_busy(self):
        mk = self.tmp / "marker"
        prov = {"kind": "synthetic", "name": "k6b", "sleep_step": "002-", "sleep": 3, "then": "not_dispatched", "marker": str(mk)}
        a = self.spawn("b", "start", prov)
        t0 = time.monotonic()
        while not mk.exists() and time.monotonic() - t0 < 60:
            time.sleep(0.05)
        self.assertTrue(mk.exists())
        with self.assertRaises(F.Refusal) as e:
            self.resume("b", T1.named("k6b"))
        self.assertIn("busy", str(e.exception))
        with self.assertRaises(F.Refusal) as e:
            H.finalize_dir(self.d("b"), **self.kw())
        self.assertIn("busy", str(e.exception))
        ra = json.loads(self.finish(a)[1])
        self.assertEqual(ra["run"]["paused"], "not_dispatched")
        self.verified_chain("b")
        RESULTS.setdefault("K6", {})["resume_while_held"] = "refused busy (resume and finalize)"
        RESULTS["K6"]["pass"] = True


# ---------------------------------------------------------------- K7 evidence verification (CLI exit status)
class K7Verify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-f3h11-k7-"))
        (cls.tmp / "real").mkdir()
        H.run_suite(cls.tmp / "run", T1.named("k7"), registry=cls.tmp / "reg.json", real_dir=cls.tmp / "real", out=lambda s: None)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def cli(self, d):
        p = subprocess.run([sys.executable, "-I", str(HERE / "eval_f3h.py"), "verify", "--run-dir", str(d)], capture_output=True,
                           text=True, timeout=120)
        return p.returncode, json.loads(p.stdout)

    def tamper(self, name, fn):
        cp = self.tmp / name
        shutil.copytree(self.tmp / "run", cp)
        fn(cp)
        rc, v = self.cli(cp)
        self.assertNotEqual(rc, 0, name)
        self.assertFalse(v["verified"], name)
        self.assertTrue(v["problems"] or v["missing"], name)
        return (v["problems"] + v["missing"])[0][:60]

    @staticmethod
    def flip(p):
        b = bytearray(p.read_bytes())
        b[len(b) // 2] = ord("#") if b[len(b) // 2] != ord("#") else ord("%")
        p.write_bytes(bytes(b))

    def test_k7(self):
        rc, v = self.cli(self.tmp / "run")
        self.assertEqual((rc, v["verified"]), (0, True), v)
        ex = lambda d: d / "sealed" / "exports"  # noqa: E731
        out = {}
        out["transcript"] = self.tamper("t1", lambda d: self.flip(d / "sealed" / "transcripts.jsonl"))
        out["app_results"] = self.tamper("t2", lambda d: self.flip(d / "sealed" / "app_results.json"))
        out["export_file"] = self.tamper("t3", lambda d: self.flip(sorted(ex(d).glob("*/score_sheet.md"))[0]))

        def swap(d):
            kf = sorted(ex(d).glob("key_*.json"))[0]
            k = json.loads(kf.read_text())
            labs = sorted(k["labels"])
            k["labels"][labs[0]], k["labels"][labs[1]] = k["labels"][labs[1]], k["labels"][labs[0]]
            kf.write_text(json.dumps(k, indent=1, sort_keys=True) + "\n")
        out["label_mapping"] = self.tamper("t4", swap)
        out["staged_response"] = self.tamper("t5", lambda d: self.flip(sorted((d / "sealed" / "transport").glob("*.response"))[0]))
        out["reply_file"] = self.tamper("t6", lambda d: self.flip(sorted((d / "exchange").glob("*.reply.txt"))[0]))
        out["manifest"] = self.tamper("t7", lambda d: self.flip(d / "sealed" / "manifest.json"))
        out["report"] = self.tamper("t8", lambda d: self.flip(d / "report.md"))
        out["manifest_missing"] = self.tamper("t9", lambda d: (d / "sealed" / "manifest.json").unlink())
        # an unfinished run
        u = self.tmp / "u"
        (self.tmp / "ureal").mkdir()
        H.run_suite(u, T1.scripted({2: T1.once(P.NotDispatched("pause"))}, name="k7u"), registry=self.tmp / "ureg.json",
                    real_dir=self.tmp / "ureal", out=lambda s: None)
        rc, v = self.cli(u)
        self.assertNotEqual(rc, 0)
        self.assertEqual((v["verified"], v["complete"]), (False, False))
        self.assertIn("run not ended", v["missing"])
        out["unfinished"] = "verified false, missing: run not ended"
        RESULTS["K7"] = {"pass": True, "clean": "exit 0 verified", **out}


# ---------------------------------------------------------------- K8 interrupted finalization
class K8Finalize(Base):
    def test_k8(self):
        pv = T1.named("k8")
        r = H.AutoRun(self.d("f"), F.SAMPLE_WS, F.SAMPLE_SC, "sample", provider=pv, **self.kw())
        s = r.start()
        while s["status"] == "open":
            s = H.AutoRun(self.d("f"), F.SAMPLE_WS, F.SAMPLE_SC, provider=pv, **self.kw()).resume()
        n = pv.calls
        (self.d("f") / "sealed" / "app_results.json").write_text('{"partial": true}\n')  # crash between write and chain

        def boom(*a):
            raise KeyboardInterrupt()
        for hook in ("after_export_stage", "after_export_rename", "after_manifest_write"):
            with self.assertRaises(KeyboardInterrupt):
                H.finalize_dir(self.d("f"), **self.kw(hooks={hook: boom}))
        rc, out, err = self.finish(self.spawn("f", "finalize", {"kind": "synthetic"}, kill=None))
        self.assertEqual(json.loads(out)["status"], "ok", err[-400:])
        self.assertEqual(pv.calls, n)
        rec = kinds(self.d("f"), "finalize_recovery")
        self.assertEqual([x["what"] for x in rec], ["app_results_unchained", "exports_staging", "exports_staging", "exports_unchained"])
        for x in rec:
            self.assertTrue((self.d("f") / "sealed" / x["moved_to"]).exists())
        self.assertEqual(len(kinds(self.d("f"), "manifest")), 1)
        self.verified("f")
        # SIGKILL during finalization (separate run)
        r = H.AutoRun(self.d("g"), F.SAMPLE_WS, F.SAMPLE_SC, "sample", provider=T1.named("k8g"), **self.kw())
        s = r.start()
        while s["status"] == "open":
            s = H.AutoRun(self.d("g"), F.SAMPLE_WS, F.SAMPLE_SC, provider=T1.named("k8g"), **self.kw()).resume()
        rc, out, err = self.finish(self.spawn("g", "finalize", {"kind": "synthetic"}, kill={"hook": "after_export_rename", "step": ""}))
        self.assertEqual(rc, -signal.SIGKILL)
        self.assertFalse(H.verify_run(self.d("g"))["verified"])
        H.finalize_dir(self.d("g"), **self.kw())
        self.verified("g")
        RESULTS["K8"] = {"pass": True, "recoveries": [x["what"] for x in rec], "provider_calls_during_finalize": 0,
                         "sigkill_during_finalize": "unverified until finalize recovered, then verified"}


# ---------------------------------------------------------------- K9 transport hostility
class K9Transport(Base):
    def test_k9_redirects_and_proxies(self):
        fk, bad = FakeOllama(), FakeOllama()
        saved = {k: os.environ.get(k) for k in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy", "NO_PROXY", "no_proxy")}
        try:
            hostile = f"http://127.0.0.1:{bad.port}"
            for k in ("HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
                os.environ[k] = hostile
            for k in ("NO_PROXY", "no_proxy"):
                os.environ.pop(k, None)
            n = [0]

            def chat(body):
                n[0] += 1
                if n[0] == 1:
                    return 307, b"redirected elsewhere", {"Location": hostile + "/api/chat"}
                return 200, {"model": "testmodel:7b", "message": {"role": "assistant", "content": "not json"}, "done": True}
            fk.state["chat"] = chat
            s = self.suite("rd", P.OllamaProvider(fk.cfg()))
            r = calls(self.d("rd"))[0]
            self.assertEqual((r["outcome"], r["status"]), ("transport_failure", 307))
            eb = (self.d("rd") / "sealed" / "transport" / r["error_file"]).read_bytes()
            self.assertEqual(eb, b"redirected elsewhere")
            self.assertEqual(bad.requests, [])
            self.assertTrue(fk.chats())
            fk.state["meta_redirect"] = hostile
            with self.assertRaises(F.Refusal) as e:
                self.suite("rm", P.OllamaProvider(fk.cfg()))
            self.assertIn("provider_unavailable", str(e.exception))
            self.assertEqual(bad.requests, [])
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            fk.close()
            bad.close()
        RESULTS.setdefault("K9", {}).update(chat_redirect="transport_failure 307, body preserved, hostile 0 requests",
                                            metadata_redirect="start refused", proxy_env="ignored, hostile 0 requests")

    def test_k9_malformed(self):
        fk = FakeOllama()
        try:
            n = [0]

            def chat(body):
                n[0] += 1
                if n[0] == 1:
                    return 200, b"<html>not json</html>"
                if n[0] == 2:
                    return 200, {"model": "testmodel:7b", "done": True}
                return 200, {"model": "testmodel:7b", "message": {"role": "assistant", "content": "not json"}, "done": True}
            fk.state["chat"] = chat
            self.suite("mf", P.OllamaProvider(fk.cfg()))
            r = calls(self.d("mf"))[:2]
            self.assertEqual([x["outcome"] for x in r], ["transport_failure"] * 2)
            self.assertEqual((self.d("mf") / "sealed" / "transport" / r[0]["error_file"]).read_bytes(), b"<html>not json</html>")
            self.assertIn(b'"done"', (self.d("mf") / "sealed" / "transport" / r[1]["error_file"]).read_bytes())
            for extra, name in (({"digest": None}, "nd"), ({"remote_host": "https://remote.example"}, "rh")):
                fk.state["tags_extra"] = extra
                with self.assertRaises(F.Refusal):
                    self.suite(name, P.OllamaProvider(fk.cfg()))
                self.assertFalse(self.d(name).exists())
            fk.state["tags_extra"] = None
            for m in ("gpt-oss:120b-cloud", "model:cloud"):
                with self.assertRaises(P.ConfigRefused):
                    P.OllamaProvider(fk.cfg(model=m))
        finally:
            fk.close()
        RESULTS.setdefault("K9", {}).update(**{"pass": True}, malformed_bodies="transport_failure, raw preserved",
                                            missing_digest="refused", remote_host="refused", cloud_names="refused")


# ---------------------------------------------------------------- K10 identity boundaries
class K10Identity(Base):
    def test_k10(self):
        out = {}
        for name, field, value in (("dg", "digest", "sha256:" + "c" * 64), ("qt", "quant", "Q8_0")):
            fk = FakeOllama()
            try:
                fk.state["chat"] = chat_ok
                orig = fk.state[field]

                def flip(run, pend, fk=fk, field=field, value=value):
                    if pend["step"].startswith("002-"):
                        fk.state[field] = value
                s = self.suite(name, P.OllamaProvider(fk.cfg()), hooks={"after_capture": flip}, registry=self.tmp / f"reg_{name}.json")
                self.assertEqual((s["status"], s["stop"]), ("stopped", "model_mismatch"))
                self.assertEqual(len(fk.chats()), 2)
                self.assertEqual(kinds(self.d(name), "pre_dispatch")[-1]["outcome"], "model_mismatch")
                fk.state[field] = orig
            finally:
                fk.close()
            out[f"{field}_between_calls"] = "stop before the next chat"
        fk = FakeOllama()
        try:
            n = [0]

            def chat(body):
                n[0] += 1
                if n[0] == 2:
                    fk.state["digest"] = "sha256:" + "d" * 64
                return chat_ok(body)
            fk.state["chat"] = chat
            s = self.suite("dc", P.OllamaProvider(fk.cfg()), registry=self.tmp / "reg_dc.json")
            self.assertEqual((s["status"], s["stop"]), ("stopped", "model_mismatch"))
            r = calls(self.d("dc"))[-1]
            self.assertEqual(r["outcome"], "model_mismatch")
            self.assertTrue((self.d("dc") / "sealed" / "transport" / r["response_file"]).exists())
            self.assertFalse([x for x in kinds(self.d("dc"), "reply") if x["step"] == r["step"]])
        finally:
            fk.close()
        out["digest_during_call"] = "response preserved, not imported, stop"
        RESULTS["K10"] = {"pass": True, **out, "limitation": "a swap and swap-back inside one call is undetectable"}


# ---------------------------------------------------------------- K11 fingerprint, telemetry, registry, q2
class K11Misc(Base):
    def test_k11_fingerprint(self):
        src = self.tmp / "src"
        src.mkdir()
        (src / "m.py").write_text("x = 1\n")
        saved = list(H.CODE_ROOTS)
        try:
            H.CODE_ROOTS[:] = [(src, "*.py")]
            pv = T1.scripted({2: T1.once(P.NotDispatched("pause"))}, name="k11")
            self.assertEqual(self.suite("fp", pv)["paused"], "not_dispatched")
            (src / "m.py").write_text("x = 2\n")
            with self.assertRaises(F.Refusal) as e:
                self.resume("fp", pv)
            self.assertIn("code_changed", str(e.exception))
        finally:
            H.CODE_ROOTS[:] = saved
        RESULTS.setdefault("K11", {})["fingerprint"] = "uncommitted content change refused (code_changed)"

    def test_k11_telemetry(self):
        for mode in ("500", "bad"):
            fk = FakeOllama()
            try:
                fk.state["chat"] = chat_ok
                fk.state["ps"] = mode
                s = self.suite("tl" + mode, P.OllamaProvider(fk.cfg()), registry=self.tmp / f"reg_tl{mode}.json")
                self.assertEqual((s["status"], s["items_complete"]), ("complete", 66))
                tel = kinds(self.d("tl" + mode), "telemetry")[0]["resources"]
                self.assertIsNone(tel["model_memory_bytes"])
                self.assertTrue(tel["basis"].startswith("telemetry unavailable"))
            finally:
                fk.close()

        class Broken(P.SyntheticProvider):
            def resources(self):
                raise RuntimeError("telemetry exploded")
        s = self.suite("tlx", Broken(H.sample_script, name="k11t"))
        self.assertEqual(s["items_complete"], 66)
        self.assertTrue(kinds(self.d("tlx"), "telemetry")[0]["resources"]["basis"].startswith("telemetry failed"))
        RESULTS.setdefault("K11", {})["telemetry"] = "ps 500 / malformed / raising: responses imported, telemetry null with reason"

    def test_k11_repo_and_q2(self):
        inrepo = REPO / "autoeval" / "_k11_should_not_exist"
        with self.assertRaises(F.Refusal) as e:
            H.run_suite(inrepo, T1.named("k11r"), **self.kw())
        self.assertIn("run_dir_in_repo", str(e.exception))
        self.assertFalse(inrepo.exists())
        reg = REPO / "autoeval" / "_k11_registry.json"
        with self.assertRaises(F.Refusal) as e:
            H.run_suite(self.d("rr"), T1.named("k11r"), **self.kw(registry=reg))
        self.assertIn("registry_in_repo", str(e.exception))
        self.assertFalse(reg.exists())
        self.assertFalse(self.d("rr").exists())
        with self.assertRaises(F.Refusal) as e:
            H.run_suite(self.d("q2"), T1.named("k11q"), mode="q2", authorisation="founder approved, honest", **self.kw())
        self.assertIn("q2_disabled", str(e.exception))
        RESULTS.setdefault("K11", {}).update(**{"pass": True}, repo="run dir and registry inside the repo refused",
                                             q2="refused even with an authorisation string")


# ---------------------------------------------------------------- K0 static
class K0Static(unittest.TestCase):
    def test_k0_static(self):
        needle = "CW-" + "Q2"
        self.assertEqual([p.name for p in HERE.glob("*.py") if needle in p.read_text()], [])
        RESULTS["K0_static"] = {"pass": True, "hidden_path_references": 0}


def tearDownModule():
    EVID.mkdir(parents=True, exist_ok=True)
    p = EVID / "f3h11_results.json"
    old = json.loads(p.read_text()) if p.exists() else {}
    old.update(RESULTS)
    p.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()

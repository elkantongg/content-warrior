"""F2-E harness T1-T16 (docs/F2E_HARNESS_ACCEPTANCE.md; criteria committed before code). FICTIONAL data, local stub and
fixture replies only: NOT AI, no network beyond 127.0.0.1, no spend."""
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_compare as ec  # noqa: E402
import eval_f2e as F  # noqa: E402
from cw import interaction as ix  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W1FE_LEDGER = ROOT / "evidence" / "compare" / "w1f_e" / "ledger.json"


def h(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None


def raw(base, entry):
    return Path(base) / "raw" / entry["run"]


def js(p):
    return json.loads(Path(p).read_text())


class Pure(unittest.TestCase):
    def test_t5_projection(self):
        self.assertEqual(F.projection(), 7850)

    def test_t2_config(self):
        F.check_config(dict(F.F2E_FIXED))
        for bad in ({**F.F2E_FIXED, "timeout_s": 120}, {**F.F2E_FIXED, "structured_reply": False},
                    {**F.F2E_FIXED, "model": "openai/gpt-oss-20b"}, {k: x for k, x in F.F2E_FIXED.items() if k != "reasoning_effort"}):
            with self.assertRaises(SystemExit):
                F.check_config(bad)

    def test_t3_frozen(self):
        self.assertEqual(F.frozen_hashes()["frozen_rules_sha256"], F.FROZEN_RULES_SHA)
        with mock.patch.object(ix, "CORE_RULES", ix.CORE_RULES + " "), self.assertRaises(SystemExit):
            F.frozen_hashes()

    def test_t4_quota(self):
        q = F.quota_plan(1000, 200_000, 8_000, 0)
        self.assertEqual((q["token_cap"], q["pause_s"]), (100_000, 60))
        self.assertEqual(F.quota_plan(1000, 90_000, 8_000, 10_000)["token_cap"], 80_000)
        self.assertEqual(F.quota_plan(1000, 200_000, 7_850, 0)["pause_s"], 60)
        for args in ((1000, 200_000, 7_000, 0), (1000, 10_000, 8_000, 5_000), (2, 200_000, 8_000, 0), (1000, 200_000, 8_000, -1)):
            with self.assertRaises(SystemExit):
                F.quota_plan(*args)


class Paths(unittest.TestCase):
    """Both dry runs once per class; the blind export uses them."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-test-f2e-"))
        cls.real = cls.tmp / "real"
        cls.real.mkdir()
        cls.w1fe = h(W1FE_LEDGER)
        cls.ib, cls.bb = cls.tmp / "integrated", cls.tmp / "bridge"
        cls.ie = F.integrated_dry_run(cls.ib, cls.real)
        cls.be = F.run_bridge(cls.bb, "fixture replies (NOT AI)", fixture=True, real_dir=cls.real)

    def test_t1_t7_t8_t9_integrated(self):
        e, out = self.ie, raw(self.ib, self.ie)
        self.assertEqual(e["status"], "complete")
        self.assertTrue(e["fixture"] and e["stub_dry_run"] and "-stub-dry-run-" in e["run"])
        self.assertLessEqual(e["requests"], 26)
        self.assertEqual(h(W1FE_LEDGER), self.w1fe)  # T1: the W1f-E ledger is untouched
        self.assertEqual([r["candidate"] for r in ec.load_ledger(self.ib)["runs"]], ["f2e-integrated"])
        s, tr = js(out / "summary.json"), js(out / "transcript.json")
        t7 = [c for c in js(out / "checks.json") if c["id"] == "T7"]
        self.assertTrue(t7 and t7[0]["pass"], t7)
        self.assertEqual(s["token_cap"], 100_000)
        self.assertEqual(s["frozen"]["response_format_sha256"], F.RESPONSE_FORMAT_SHA)
        ok = [t for t in tr if t["status"] == "ok"]
        self.assertTrue(all((t["usage"] or {}).get("quota", {}).get("x-ratelimit-remaining-requests") for t in ok))  # T9
        self.assertTrue(all((t["usage"] or {}).get("total_tokens") == 1100 for t in ok))
        disc = [t for t in tr if t["assistance"] == "discuss" and t["scenario"] != "SF"]
        self.assertTrue(all(((t.get("grounding") or {}).get("contract") or {}).get("status") == "valid" for t in disc))  # T8
        self.assertEqual(s["grounding"]["contract_status"].get("valid"), len(disc))
        self.assertTrue(all(t["f2d_delivery"].startswith("n/a") for t in tr if "f2d_delivery" in t))
        self.assertTrue(all(c["pass"] for c in js(out / "checks.json") if c["id"] in ("G7", "G8", "N6", "C3", "C4", "C6", "C9", "C10", "G9", "G10")))

    def test_t10_t13_t14_bridge(self):
        e, out = self.be, raw(self.bb, self.be)
        self.assertEqual(e["status"], "complete")
        s, tr = js(out / "summary.json"), js(out / "transcript.json")
        self.assertFalse(s["app_runtime_configured"]["model_connected"])
        self.assertEqual(s["model_requests_by_app"], 0)
        self.assertEqual(len(s["replies"]), e["round_trips"])  # one journaled reply per round trip
        for st in s["steps"]:
            self.assertTrue((out / "exchange" / f"{st['step']}.package.txt").exists() and st["package_sha256"])
        ci = {(c["id"], c["check"]) for c in js(raw(self.ib, self.ie) / "checks.json")}
        cb = {(c["id"], c["check"]) for c in js(out / "checks.json")}
        self.assertEqual({x for x in ci - cb if x[0] not in ("C9", "G10", "T7")}, set())  # T13: same checks
        self.assertEqual({x[0] for x in cb - ci}, {"C9", "info"})
        self.assertTrue(all(c["pass"] for c in js(out / "checks.json") if c["id"] in ("G7", "G8", "N6", "C3", "C4", "C6", "C9", "C10", "G9")))
        self.assertTrue(all(t.get("context_bytes") and t["context_bytes"] <= 96 * 1024 for t in tr))

    def test_t15_blind(self):
        out = self.tmp / "blind"
        key = F.blind(dry=True, bases={"integrated": self.ib, "bridge": self.bb}, out=out)
        self.assertEqual(sorted(x["transport"] for x in key["labels"].values()), ["bridge", "integrated"])
        self.assertEqual((out / "blind_key.sha256").read_text().split()[0], h(out / "key" / "blind_key.json"))
        for L in "AB":
            recs = js(out / L / "transcript.json")
            text = json.dumps(recs)
            for w in ("manual_bridge", "stub", "groq", "gpt-oss", "declared", "bt_", "context_sha256", "\"usage\"", "\"runtime\"", "\"step\""):
                self.assertNotIn(w, text, (L, w))
            self.assertTrue(all(set(r) <= {"scenario", "assistance", "task", "user", "reply", "status", "interaction", "proposal_status",
                                           "proposal_errors", "proposal_warnings", "error"} for r in recs))
            self.assertNotIn("SF", {r["scenario"] for r in recs})
        self.assertIn("FIXTURE DRY RUN", (out / "scores.md").read_text())
        sealed = {p: h(p) for p in out.rglob("*") if p.is_file()}
        with self.assertRaises(SystemExit):  # T18: a sealed export is never replaced
            F.blind(dry=True, bases={"integrated": self.ib, "bridge": self.bb}, out=out)
        self.assertEqual({p: h(p) for p in out.rglob("*") if p.is_file()}, sealed)
        with self.assertRaises(SystemExit):  # fixture and live never mix
            F.blind(dry=False, bases={"integrated": self.ib, "bridge": self.bb}, out=self.tmp / "b2")
        with self.assertRaises(SystemExit):  # no complete run on one side
            F.blind(dry=True, bases={"integrated": self.ib, "bridge": self.tmp / "nothing"}, out=self.tmp / "b3")


class Integrity(unittest.TestCase):
    """T17-T19 reproduction tests (written before the fix; fail on ef2f11e)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-test-f2e-int-"))
        self.real = self.tmp / "real"
        self.real.mkdir()

    def test_t17_integrated_second_run_needs_founder_approval(self):
        base = self.tmp / "i"
        e1 = F.integrated_dry_run(base, self.real, cap=8_000)
        self.assertEqual((e1["status"], e1["requests"]), ("stopped", 1))
        with self.assertRaises(SystemExit):  # a reason alone is not approval
            F.integrated_dry_run(base, self.real, cap=8_000, rerun_reason="harness defect")
        with self.assertRaises(SystemExit):  # approval without a reason is refused too
            F.integrated_dry_run(base, self.real, cap=8_000, founder_approved_rerun=True)
        e2 = F.integrated_dry_run(base, self.real, cap=8_000, rerun_reason="harness defect", founder_approved_rerun=True)
        self.assertEqual(e2["status"], "stopped")
        runs = ec.load_ledger(base)["runs"]
        self.assertEqual(len(runs), 2)
        self.assertTrue(runs[1]["founder_approved_rerun"] and runs[1]["rerun_reason"] == "harness defect")

    def test_t17_bridge_second_run_needs_founder_approval(self):
        base = self.tmp / "b"
        e1 = F.run_bridge(base, "fixture (NOT AI)", fixture=True, real_dir=self.real, source=lambda s, p: None)
        self.assertEqual(e1["status"], "waiting")
        led = ec.load_ledger(base)
        led["runs"][0]["status"] = "stopped"  # as if the first run had stopped for a non-quality reason
        ec.ledger_path(base).write_text(json.dumps(led))
        with self.assertRaises(SystemExit):
            F.run_bridge(base, "fixture (NOT AI)", fixture=True, real_dir=self.real, source=lambda s, p: None,
                         rerun_reason="harness defect")
        e2 = F.run_bridge(base, "fixture (NOT AI)", fixture=True, real_dir=self.real, source=lambda s, p: None,
                          rerun_reason="harness defect", founder_approved_rerun=True)
        self.assertEqual(e2["status"], "waiting")
        self.assertTrue(ec.load_ledger(base)["runs"][1]["founder_approved_rerun"])

    def _waiting_bridge(self, base, first_none=True):
        seen = []

        def src(step, pkg):
            seen.append(step)
            if step.startswith("02-") and seen.count(step) == 1:
                return None
            return F.fixture_source(step, pkg)
        e = F.run_bridge(base, "fixture (NOT AI)", fixture=True, real_dir=self.real, source=src)
        self.assertEqual(e["status"], "waiting")
        return e, src, raw(base, e) / "exchange"

    def test_t19_changed_pending_package_refused_before_reply(self):
        base = self.tmp / "p1"
        e, src, ex = self._waiting_bridge(base)
        pf = next(ex.glob("02-*.package.txt"))  # run 1 of this test named the wrong step (02 is SA): test defect, kept
        pf.write_text(pf.read_text().replace("MESSAGE", "MESSAGE (edited)"))
        e2 = F.run_bridge(base, None, resume=True, real_dir=self.real, source=src)
        self.assertEqual(e2["status"], "broken")
        self.assertFalse(any(j["kind"] == "reply" and j["args"][0].startswith("02-")
                             for j in ec.RunState(raw(base, e) / "state", ec.utc_now).journal))

    def test_t19_changed_imported_package_refused_on_resume_and_export(self):
        base = self.tmp / "p2"
        e, src, ex = self._waiting_bridge(base)
        pf = ex / "01-S1.package.txt"
        pf.write_text(pf.read_text() + "x")
        with self.assertRaises(SystemExit):
            F.verify_replies(raw(base, e))
        e2 = F.run_bridge(base, None, resume=True, real_dir=self.real, source=src)
        self.assertEqual(e2["status"], "broken")


class IntegratedStops(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-test-f2e-stop-"))
        self.real = self.tmp / "real"
        self.real.mkdir()

    def test_t6_429_paused_failed_step_not_resent(self):
        stub = F.Stub({3: (429, {"retry-after": "2"}, {"error": {"message": "rate limited (stub)"}})})
        try:
            e1 = F.integrated_dry_run(self.tmp / "b", self.real, stub=stub)
            self.assertEqual((e1["status"], e1["requests"], stub.n), ("paused", 3, 3))
            later = lambda: ec.utc_now() + timedelta(days=1)  # noqa: E731
            e2 = F.integrated_dry_run(self.tmp / "b", self.real, stub=stub, resume=True, clock=later)
        finally:
            stub.stop()
        self.assertEqual(e2["status"], "complete")
        self.assertEqual(stub.n, e2["requests"])  # nothing was sent twice
        tr = js(raw(self.tmp / "b", e2) / "transcript.json")
        self.assertEqual(tr[2]["status"], "failed")
        self.assertIn("429", tr[2]["error"])
        self.assertEqual(e2["tokens"], (e2["requests"] - 2) * 1100 + 2 * F.projection())  # the 429 and the probe count projections

    def test_t6_payment_usage_and_cap_stop(self):
        e = F.integrated_dry_run(self.tmp / "p", self.real, script={2: (402, {}, {"error": {"message": "payment required"}})})
        self.assertEqual((e["status"], e["requests"]), ("stopped", 2))
        e = F.integrated_dry_run(self.tmp / "u", self.real, usage=False)
        self.assertEqual((e["status"], e["requests"]), ("stopped", 1))
        self.assertIn("usage", e["stopped"])
        e = F.integrated_dry_run(self.tmp / "c", self.real, cap=20_000)
        self.assertEqual(e["status"], "stopped")
        self.assertIn("token budget", e["stopped"])
        self.assertLessEqual(e["tokens"], 20_000)

    def test_t2_refused_before_any_request(self):
        stub = F.Stub()
        try:
            rj = self.tmp / "rt.json"
            rj.write_text(json.dumps({**stub.config(), "timeout_s": 120}))
            with self.assertRaises(SystemExit):
                F.run_integrated(rj, self.tmp / "x", F.quota_plan(1000, 200_000, 8_000, 0), self.real, fixed=stub.config())
            self.assertEqual(stub.n, 0)
        finally:
            stub.stop()


class BridgeRules(unittest.TestCase):
    def test_t11_t12_first_reply_refusal_resume(self):
        tmp = Path(tempfile.mkdtemp(prefix="cw-test-f2e-br-"))
        real, base = tmp / "real", tmp / "b"
        real.mkdir()
        bad = F.fixture_contract("x", None)
        calls = []

        def src(step, pkg):
            calls.append(step)
            if step.startswith("01-"):  # an authority violation: refused, recorded, never re-imported
                m = json.loads(F.fixture_source(step, pkg))
                return json.dumps({**m, "ops": [{"op": "remove"}]})
            if step.startswith("02-"):  # plain text: imported once with the founder acknowledgement (fixed rule)
                return "Plain text reply (fixture, NOT AI)."
            if step.startswith("03-") and calls.count(step) == 1:
                return None  # the founder has not saved it yet
            return F.fixture_source(step, pkg)
        self.assertTrue(bad)
        with self.assertRaises(SystemExit):  # a live start needs the founder attestations
            F.run_bridge(base, "Some model 1.0", real_dir=real)
        e1 = F.run_bridge(base, "fixture (NOT AI)", fixture=True, real_dir=real, source=src)
        self.assertEqual(e1["status"], "waiting")
        e2 = F.run_bridge(base, None, resume=True, real_dir=real, source=src)
        self.assertEqual(e2["status"], "complete")
        out = raw(base, e2)
        tr = js(out / "transcript.json")
        self.assertEqual((tr[0]["status"], tr[0]["import"]["outcome"]), ("refused", "refused"))
        self.assertTrue(tr[1]["import"]["unbound_acknowledged"] and tr[1]["status"] == "ok")
        con = sqlite3.connect(out / "state" / "data" / "cw.sqlite3")
        self.addCleanup(con.close)
        turns = con.execute("SELECT count(*) FROM bridge_turns").fetchone()[0]
        imports = con.execute("SELECT count(*) FROM bridge_imports").fetchone()[0]
        disc = sum(1 for t in tr if t["assistance"] == "discuss")
        self.assertEqual((turns, imports), (disc, disc))  # T12: no turn or import repeated by the resume
        self.assertEqual(con.execute("SELECT count(*) FROM bridge_imports WHERE outcome='refused'").fetchone()[0], 1)
        self.assertEqual(len([j for j in ec.RunState(out / "state", ec.utc_now).journal if j["kind"] == "reply"]), len(tr))
        F.verify_replies(out)
        rf = out / "exchange" / f"{tr[3]['step']}.reply.txt"
        rf.write_text(rf.read_text() + " edited")
        with self.assertRaises(SystemExit):  # T11: an edited first reply is refused at export
            F.verify_replies(out)


if __name__ == "__main__":
    unittest.main()

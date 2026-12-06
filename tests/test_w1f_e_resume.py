"""W1f-E Part 3 (docs/W1F_E_ACCEPTANCE.md R1–R8): quota-aware checkpoint and resume of the comparison runner.

Deterministic: the TEST FIXTURE runtime (canned text, NOT AI) through `python3 -m cw`, a fake clock, a fixed "git HEAD"
and a fake real data dir in a temp folder. A run paused and resumed must match an uninterrupted run exactly.
"""
import json
import shutil
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_compare as cmp  # noqa: E402


class Clock:
    def __init__(self):
        self.t = datetime(2026, 12, 7, 20, 0, tzinfo=timezone.utc)  # 12:00 Pacific

    def __call__(self):
        return self.t

    def next_day(self):
        self.t += timedelta(days=1)


def summary_of(base, entry):
    run = Path(base) / "raw" / entry["run"]
    tr = json.loads((run / "transcript.json").read_text())
    checks = [(c["id"], c["check"], c["pass"]) for c in json.loads((run / "checks.json").read_text())]
    log = run / "state" / "fixture_requests.jsonl"
    payloads = log.read_text().splitlines() if log.exists() else []
    return {"seq": [(t["scenario"], t["status"], t["user"], t["reply"]) for t in tr], "checks": checks,
            "requests": entry["requests"], "payloads": len(payloads)}


class ResumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1fe-resume-"))
        cls.real = cls.tmp / "fake-real"
        cls.real.mkdir()
        (cls.real / "cw.sqlite3").write_bytes(b"fictional placeholder")
        clock = Clock()
        cls.base0 = cls.tmp / "uninterrupted"
        e = cls.go(cls.base0, clock, rpd=1000)
        assert e["status"] == "complete", e
        cls.ref = summary_of(cls.base0, e)
        assert cls.ref["payloads"] == 22, cls.ref["payloads"]  # the probe goes to a server without a runtime: nothing sent

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    @classmethod
    def go(cls, base, clock, rpd=None, reserve=2, external=0, resume=False, verified=True, head="h1", cand="challenger"):
        return cmp.run_candidate(cand, None, None, base, cls.real, 0, rpd, reserve, external, fixture=True, resume=resume,
                                 quota_verified=verified, clock=clock, head=lambda: head, probe=True)

    def resume_to_end(self, base, clock, limit=40):
        sessions = 1
        e = None
        while sessions < limit:
            clock.next_day()
            e = self.go(base, clock, resume=True)
            sessions += 1
            if e["status"] != "paused":
                break
        return e, sessions

    def test_r4_single_and_repeated_pauses_match_uninterrupted(self):
        self.assertEqual(self.ref["requests"], 23)  # 22 scenario messages + the unknown-model probe
        for rpd, reserve, want_sessions in ((10, 2, 3), (4, 1, 8)):
            base, clock = self.tmp / f"paused-{rpd}", Clock()
            e = self.go(base, clock, rpd=rpd, reserve=reserve)
            self.assertEqual(e["status"], "paused")
            ck = json.loads((base / "raw" / e["run"] / "state" / "checkpoint.json").read_text())
            self.assertEqual((ck["quota"], ck["pending"]), ({"2026-12-07": rpd - reserve}, None))
            self.assertEqual(e["requests"], rpd - reserve)
            e, sessions = self.resume_to_end(base, clock)
            self.assertEqual((e["status"], sessions), ("complete", want_sessions))
            got = summary_of(base, e)
            self.assertEqual(got, self.ref, f"rpd {rpd}")  # same sequence, replies, checks, requests, model calls
            ck = json.loads((base / "raw" / e["run"] / "state" / "checkpoint.json").read_text())
            self.assertTrue(all(n <= rpd - reserve for n in ck["quota"].values()), ck["quota"])
            self.assertEqual(sum(ck["quota"].values()), 23)
            self.assertEqual(len(ck["sessions"]), want_sessions)

    def test_r3_resume_refusals(self):
        base, clock = self.tmp / "refusals", Clock()
        e = self.go(base, clock, rpd=10)
        self.assertEqual(e["status"], "paused")
        with self.assertRaisesRegex(SystemExit, "not reset"):
            self.go(base, clock, resume=True)  # same Pacific day
        clock.next_day()
        with self.assertRaisesRegex(SystemExit, "quota-verified"):
            self.go(base, clock, resume=True, verified=False)
        with self.assertRaisesRegex(SystemExit, "HEAD"):
            self.go(base, clock, resume=True, head="h2")
        with self.assertRaisesRegex(SystemExit, "paused run"):
            self.go(base, clock, rpd=10)  # no new run while one is paused (R6)
        ckp = base / "raw" / e["run"] / "state" / "checkpoint.json"
        ck = json.loads(ckp.read_text())
        ck["pending"] = {"kind": "call", "args": ["POST", "/x", None]}
        ckp.write_text(json.dumps(ck))
        with self.assertRaisesRegex(SystemExit, "in flight"):
            self.go(base, clock, resume=True)

    def test_r5_divergence_stops_before_any_live_call(self):
        base, clock = self.tmp / "diverge", Clock()
        e = self.go(base, clock, rpd=10)
        state = base / "raw" / e["run"] / "state"
        lines = (state / "journal.jsonl").read_text().splitlines()
        j = json.loads(lines[3])
        j["args"][1] += "-tampered"
        lines[3] = json.dumps(j)
        (state / "journal.jsonl").write_text("\n".join(lines) + "\n")
        n_payloads = len((state / "fixture_requests.jsonl").read_text().splitlines())
        clock.next_day()
        e2 = self.go(base, clock, resume=True)
        self.assertEqual(e2["status"], "broken")
        self.assertIn("journal divergence", e2["stopped"])
        self.assertEqual(len((state / "fixture_requests.jsonl").read_text().splitlines()), n_payloads, "no model call")
        ck = json.loads((state / "checkpoint.json").read_text())
        self.assertEqual(sum(ck["quota"].values()), 8)

    def test_r2_external_usage_counts(self):
        base, clock = self.tmp / "external", Clock()
        e = self.go(base, clock, rpd=10, external=5)
        self.assertEqual((e["status"], e["requests"]), ("paused", 3))

    def test_r8_blind_export_refuses_paused(self):
        base, clock = self.tmp / "blind", Clock()
        self.assertEqual(self.go(base, clock, rpd=1000, cand="control")["status"], "complete")
        self.assertEqual(self.go(base, clock, rpd=10)["status"], "paused")
        with self.assertRaises(SystemExit):
            cmp.blind_export(base)
        e, _ = self.resume_to_end(base, clock)
        self.assertEqual(e["status"], "complete")
        labels, key = cmp.blind_export(base)
        self.assertEqual(sorted(v["candidate"] for v in key["labels"].values()), ["challenger", "control"])

    def test_harness_error_is_never_complete_and_quota_carries_to_the_rerun(self):
        base, clock = self.tmp / "error", Clock()

        def crash(e, args, log):  # one real (fixture) request, then a harness failure mid-scenario
            X = e.ws({"name": "Crash probe (fictional)", "description": "FICTIONAL."})
            e.say("S1", X, e.conv(X), "Hello.")
            raise TimeoutError("timed out")
        with mock.patch.object(cmp.d4, "scenarios", side_effect=crash), self.assertRaises(TimeoutError):
            self.go(base, clock, rpd=10)
        self.assertGreater(cmp.CompareEval.last.c.timeout, 60)  # client waits longer than the adapter
        led = cmp.load_ledger(base)["runs"]
        self.assertEqual((led[0]["status"], led[0]["requests"]), ("error", 1))
        self.assertIn("TimeoutError", led[0]["stopped"])
        with self.assertRaisesRegex(SystemExit, "no paused run"):
            self.go(base, clock, resume=True)
        with self.assertRaisesRegex(SystemExit, "rerun-reason"):
            self.go(base, clock, rpd=10)
        e = cmp.run_candidate("challenger", None, None, base, self.real, 0, 10, 2, 0, rerun_reason="harness defect (test)",
                              fixture=True, clock=clock, head=lambda: "h1", probe=True)
        self.assertEqual((e["status"], e["requests"]), ("paused", 7))  # 10 - 2 - 1 attempt of the earlier run today
        self.assertEqual(e["external"], {"2026-12-07": 1})


if __name__ == "__main__":
    unittest.main()

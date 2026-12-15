"""W1f-E Part 4 (docs/W1F_E_ACCEPTANCE.md T1, T2): evaluation-only timeout and the Gemini diagnostic runner.

No model is called: the provider is the local stub from test_w1f_b (NOT AI). The founder's config and the real data dir are
never used; a fake real data dir in a temp folder stands in for it.
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import diag_gemini as dg  # noqa: E402
import eval_compare as cmp  # noqa: E402
from test_w1f_b import KEY, Stub  # noqa: E402

from cw import runtime as rtmod  # noqa: E402

OK_PROPOSAL = json.dumps({"request_id": "{request_id}", "summary": "stub (not AI)", "ops": [
    {"id": "op1", "op": "add", "section": "shots", "ref": "s1", "item": {"subject": "Hands on clay", "framing": "close-up",
                                                                        "movement": "static", "duration_s": 3, "notes": "", "assets": []}}]})


class T1Timeout(unittest.TestCase):
    BASE = {"provider": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.8-flash",
            "key_keychain": "cw-gemini-key", "authorised_by_founder": True, "data": "fictional_only", "max_output_tokens": 2048,
            "reasoning_effort": "low", "max_context_kib": 16}

    def test_eval_only_and_capped(self):
        self.assertEqual(rtmod.TIMEOUT_S, 60)  # the normal application timeout is unchanged
        self.assertIsNone(rtmod.validate_config(self.BASE, {})["timeout_s"])
        self.assertEqual(rtmod.validate_config({**self.BASE, "timeout_s": 120}, {})["timeout_s"], 120)
        for bad in (121, 4, 60.5, "120"):
            with self.assertRaises(ValueError, msg=bad):
                rtmod.validate_config({**self.BASE, "timeout_s": bad}, {})
        with self.assertRaises(ValueError):
            rtmod.validate_config({**self.BASE, "data": "authorised_client_data", "timeout_s": 90}, {})
        self.assertGreater(cmp.CLIENT_TIMEOUT_S, rtmod.MAX_EVAL_TIMEOUT_S)
        self.assertEqual(dg.derive(self.BASE, "gemini-3.5-flash-lite", 120),
                         {**self.BASE, "model": "gemini-3.5-flash-lite", "timeout_s": 120})


class T2Diagnostic(unittest.TestCase):
    def setUp(self):
        self.stub = Stub()
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-diag-test-"))
        self.real = self.tmp / "fake-real"
        self.real.mkdir()
        (self.real / "cw.sqlite3").write_bytes(b"placeholder")
        self.base = self.tmp / "base.json"
        self.base.write_text(json.dumps({"provider": "stub", "base_url": f"http://127.0.0.1:{self.stub.port}/v1beta/openai",
                                         "model": "unused", "key_env": "CW_STUB_KEY", "authorised_by_founder": True,
                                         "data": "fictional_only", "max_output_tokens": 2048, "reasoning_effort": "low",
                                         "max_context_kib": 16, "workspaces": "all_fictional"}))  # F3-I E6
        self.out = self.tmp / "out"

    def tearDown(self):
        self.stub.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def go(self, *extra):
        return dg.main(["--authorised", "--base-config", str(self.base), "--out", str(self.out), "--real-data-dir", str(self.real),
                        "--pause", "0", *extra], env_extra={"CW_STUB_KEY": KEY})

    def test_refuses_without_authorisation(self):
        with self.assertRaisesRegex(SystemExit, "approval"):
            dg.main(["--base-config", str(self.base), "--out", str(self.out)])
        self.assertEqual(self.stub.seen, [])

    def test_all_pass_three_requests_per_model_and_one_run_per_model(self):
        for _ in dg.MODELS:
            self.stub.queue += [("ok", "READY"), ("ok", "Six ideas (stub, not AI)."), ("ok", OK_PROPOSAL)]
        res = self.go()
        self.assertEqual(res["requests"], 6)
        self.assertEqual([(r["model"], r["request"], r["pass"]) for r in res["records"]],
                         [(m, g, True) for m in dg.MODELS for g in ("G1", "G2", "G3")])
        self.assertEqual(res["reading"], {m: "operational for evaluation" for m in dg.MODELS})
        self.assertEqual([s["body"]["model"] for s in self.stub.seen], [m for m in dg.MODELS for _ in range(3)])
        g2 = self.stub.seen[1]["body"]
        self.assertIn("Tidecraft", json.dumps(g2))  # the representative app context, fictional workspace
        self.assertTrue(res["real_data_dir_unchanged"])
        with self.assertRaisesRegex(SystemExit, "one diagnostic run per model"):
            self.go()

    def test_g1_failure_skips_the_model_and_503_does_not_switch(self):
        self.stub.queue += [("http", 503, "overloaded"), ("ok", "READY"), ("ok", "ideas"), ("rawcode", 200, "not json at all")]
        res = self.go()
        self.assertEqual([(r["model"], r["request"]) for r in res["records"]],
                         [("gemini-3.8-flash", "G1"), ("gemini-3.5-flash-lite", "G1"), ("gemini-3.5-flash-lite", "G2"),
                          ("gemini-3.5-flash-lite", "G3")])
        self.assertEqual(res["reading"]["gemini-3.8-flash"], "unavailable")
        self.assertTrue(res["reading"]["gemini-3.5-flash-lite"].startswith("partial"))
        self.assertIsNone(res["stopped"])

    def test_g3_unreadable_reply_fails(self):
        self.stub.queue += [("ok", "READY"), ("ok", "ideas"), ("ok", "Here is a shot list in prose, no JSON.")]
        res = self.go("--models", "gemini-3.5-flash-lite")
        g3 = res["records"][-1]
        self.assertEqual((g3["request"], g3["outcome"], g3["pass"]), ("G3", "ok", False))
        self.assertIn("no JSON object", " ".join(g3["proposal_errors"]))

    def test_429_stops_everything(self):
        self.stub.queue += [("ok", "READY"), ("http", 429, "Resource has been exhausted")]
        res = self.go()
        self.assertEqual(res["requests"], 2)
        self.assertIn("429", res["stopped"])
        self.assertEqual(len(self.stub.seen), 2)

    def test_timeout_reads_unavailable(self):
        base = json.loads(self.base.read_text())
        old = dg.EVAL_TIMEOUT_S
        dg.EVAL_TIMEOUT_S = 5
        try:
            self.stub.queue += [("sleep", 6)]
            res = self.go("--models", "gemini-3.8-flash")
        finally:
            dg.EVAL_TIMEOUT_S = old
        self.assertEqual(res["records"][0]["error"], "no reply within 5 s (timeout); nothing was retried")
        self.assertEqual(res["reading"]["gemini-3.8-flash"], "unavailable")
        self.assertEqual(base["data"], "fictional_only")


if __name__ == "__main__":
    unittest.main()

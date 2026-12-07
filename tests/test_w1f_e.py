"""W1f-E Part 2 (docs/W1F_E_ACCEPTANCE.md E1–E6): comparison harness rules, adapter failure handling and blind export.

No model is called. The adapter tests use the local stub from test_w1f_b (not AI); the harness tests use synthetic run
folders and a fake "real data dir" in a temp folder, never the founder's real one.
"""
import hashlib
import json
import os
import random
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_compare as cmp  # noqa: E402
import eval_w1f_c as c3  # noqa: E402
import eval_w1f_d as d4  # noqa: E402
from test_w1f_b import KEY, Stub  # noqa: E402

from cw.runtime import Runtime, RuntimeFailed, validate_config  # noqa: E402

GROQ = {"provider": "groq", "base_url": "https://api.groq.com/openai/v1", "model": "openai/gpt-oss-120b",
        "key_keychain": "cw-groq-key", "authorised_by_founder": True, "data": "fictional_only", "max_output_tokens": 2048,
        "reasoning_effort": "low", "max_context_kib": 16}
GEMINI = {**GROQ, "provider": "gemini", "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
          "model": "gemini-3.8-flash", "key_keychain": "cw-gemini-key"}


class E1Config(unittest.TestCase):
    def test_gemini_config_is_valid_and_identical_apart_from_candidate_keys(self):
        v = validate_config(GEMINI, {})
        self.assertEqual((v["reasoning_effort"], v["max_output_tokens"], v["max_context_kib"], v["data"]), ("low", 2048, 16, "fictional_only"))
        cmp.same_config(GEMINI, GROQ)  # only provider, base URL, model and key source differ
        for k, val in (("reasoning_effort", "medium"), ("max_output_tokens", 4096), ("max_context_kib", 32), ("data", "authorised_client_data")):
            with self.assertRaises(SystemExit, msg=k):
                cmp.same_config({**GEMINI, k: val}, GROQ)


class E2E3E4Rules(unittest.TestCase):
    CFG = {"max_context_kib": 16, "max_output_tokens": 2048}

    def test_projection_and_request_tokens(self):
        self.assertEqual(cmp.projection(self.CFG), 16 * 1024 // 3 + 2048)
        ok = {"status": "ok"}
        self.assertEqual(cmp.request_tokens({**ok, "usage": {"total_tokens": 900, "tokens_in": 1, "tokens_out": 1}}, self.CFG, False), (900, None))
        self.assertEqual(cmp.request_tokens({**ok, "usage": {"tokens_in": 700, "tokens_out": 200}}, self.CFG, False), (900, None))
        t, why = cmp.request_tokens({**ok, "usage": {}}, self.CFG, False)
        self.assertEqual(t, cmp.projection(self.CFG))
        self.assertIn("no token usage", why)
        self.assertEqual(cmp.request_tokens({**ok, "usage": {}}, self.CFG, True), (0, None))  # fixture: not AI, no usage
        self.assertEqual(cmp.request_tokens({"status": "failed", "usage": None}, self.CFG, False), (cmp.projection(self.CFG), None))

    def test_payment_stop(self):
        for err in ("the provider asks for payment (402): negative balance", "provider error 400: billing account required",
                    "provider error 403: insufficient credit", "provider error 400: quota exceeded"):
            self.assertTrue(cmp.payment_stop({"error": err}), err)
        self.assertIsNone(cmp.payment_stop({"error": "the provider is unavailable (503); nothing was retried"}))
        self.assertIsNone(cmp.payment_stop({"error": None}))

    def test_run_limits(self):
        led = {"runs": []}
        cmp.admit_run(led, "control", None)
        led["runs"].append({"candidate": "control", "requests": 24, "tokens": 43000})
        with self.assertRaises(SystemExit):
            cmp.admit_run(led, "control", None)  # second run needs a reason
        cmp.admit_run(led, "control", "429 at request 7")
        led["runs"].append({"candidate": "control", "requests": 7, "tokens": 9000})
        with self.assertRaises(SystemExit):
            cmp.admit_run(led, "control", "again")  # max two runs
        big = {"runs": [{"candidate": "x", "requests": 26, "tokens": 60000}] * 3}
        cmp.admit_run(big, "challenger", None)  # exactly at the caps (78 + 26 = 104 requests, 180K + 60K = 240K tokens): allowed
        big["runs"] = [{"candidate": "x", "requests": 26, "tokens": 60001}] * 3
        with self.assertRaises(SystemExit):
            cmp.admit_run(big, "challenger", None)

    def evaluator(self, cfg=None, fixture=False):
        e = object.__new__(cmp.CompareEval)
        e.requests, e.max_requests, e.tokens_used, e.token_cap, e.pause = 0, 26, 0, 60000, 0
        e.cfg, e.fixture, e.transcript = cfg or self.CFG, fixture, []
        e.st = mock.Mock(replaying=False, **{"allowance_left.return_value": 10})
        return e

    def test_429_pauses_and_is_not_retried(self):  # R7
        e = self.evaluator()
        rec = {"scenario": "S1", "status": "failed", "error": "rate limited by the provider (429, free-tier quota)", "usage": None}

        def limited(*a, **k):
            e.transcript.append(rec)
            raise c3.RateLimited(rec["error"])
        with mock.patch.object(d4.Eval, "say", side_effect=limited) as sent, self.assertRaises(cmp.Paused):
            e.say("S1", "b", "c", "Hello.")
        self.assertEqual(sent.call_count, 1)
        self.assertEqual(e.transcript, [rec])
        e.st.count_attempt.assert_called_once()

    def test_allowance_pauses_before_sending(self):  # R2
        e = self.evaluator()
        e.st.allowance_left.return_value = 0
        e.st.today_used.return_value = ("2026-12-07", 18)
        e.st.ck = {"rpd": 20, "reserve": 2}
        with mock.patch.object(d4.Eval, "say") as sent, self.assertRaises(cmp.Paused):
            e.say("V2", "b", "c", "Hello.")
        sent.assert_not_called()
        e.st.count_attempt.assert_not_called()

    def test_compare_eval_stops_before_sending(self):
        e = self.evaluator()
        e.tokens_used = 60000 - cmp.projection(self.CFG) + 1
        with mock.patch.object(d4.Eval, "say") as sent, self.assertRaises(c3.StopRun) as x:
            e.say("S1", "b", "c", "Hello.")
        sent.assert_not_called()
        self.assertIn("token budget", str(x.exception))
        e = self.evaluator()
        e.requests = 26
        with mock.patch.object(d4.Eval, "say") as sent, self.assertRaises(c3.StopRun):
            e.say("S1", "b", "c", "Hello.")
        sent.assert_not_called()

    def test_compare_eval_stops_after_missing_usage_or_payment(self):
        for rec, why in (({"status": "ok", "usage": {}}, "no token usage"),
                         ({"status": "failed", "error": "the provider asks for payment (402)"}, "payment")):
            e = self.evaluator()
            with mock.patch.object(d4.Eval, "say", return_value=dict(rec)), self.assertRaises(c3.StopRun) as x:
                e.say("S1", "b", "c", "Hello.")
            self.assertIn(why, str(x.exception))
        e = self.evaluator()
        with mock.patch.object(d4.Eval, "say", return_value={"status": "ok", "usage": {"total_tokens": 1234}}):
            r = e.say("S1", "b", "c", "Hello.")
        self.assertEqual((e.tokens_used, r["budget_tokens"]), (1234, 1234))


class E4Adapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = Stub()
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1fe-"))
        (cls.tmp / "runtime.json").write_text(json.dumps({
            "provider": "stub", "base_url": f"http://127.0.0.1:{cls.stub.port}/v1beta/openai/", "model": "stub-model",
            "key_env": "CW_STUB_KEY", "authorised_by_founder": True, "data": "fictional_only", "max_output_tokens": 2048,
            "reasoning_effort": "low", "max_context_kib": 16}))
        cls.rt = Runtime(cls.tmp, env={"CW_STUB_KEY": KEY})
        os.environ["CW_STUB_KEY"] = KEY

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("CW_STUB_KEY", None)
        cls.stub.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_402_list_body_and_total_tokens(self):
        msgs = [{"role": "user", "content": "Hello."}]
        self.stub.queue.append(("http", 402, "Negative balance"))
        with self.assertRaises(RuntimeFailed) as x:
            self.rt.complete(msgs)
        self.assertIn("asks for payment (402): Negative balance", str(x.exception))
        self.assertTrue(cmp.payment_stop({"error": str(x.exception)}))
        self.stub.queue.append(("rawcode", 429, json.dumps([{"error": {"code": 429, "message": "Resource has been exhausted", "status": "RESOURCE_EXHAUSTED"}}])))
        with self.assertRaises(RuntimeFailed) as x:
            self.rt.complete(msgs)
        self.assertIn("429", str(x.exception))
        self.stub.queue.append(("rawcode", 400, json.dumps([{"error": {"message": "Invalid model"}}])))
        with self.assertRaises(RuntimeFailed) as x:
            self.rt.complete(msgs)
        self.assertIn("provider error 400: Invalid model", str(x.exception))
        self.stub.queue.append(("raw", json.dumps({"choices": [{"message": {"content": "Hi (stub)."}, "finish_reason": "stop"}],
                                                   "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 40}})))
        out = self.rt.complete(msgs)
        self.assertEqual((out["usage"]["total_tokens"], out["usage"]["tokens_in"]), (40, 10))
        sent = self.stub.seen[-1]
        self.assertEqual(sent["path"], "/v1beta/openai/chat/completions")
        self.assertEqual((sent["body"]["reasoning_effort"], sent["body"]["max_tokens"]), ("low", 2048))


class E6Isolation(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-w1fe-iso-"))
        self.real = self.tmp / "fake-real-CW-WORKSPACE"
        self.real.mkdir()
        (self.real / "content.sqlite").write_bytes(b"x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_refuses_config_or_temp_inside_real_dir(self):
        inner = self.real / "eval.json"
        inner.write_text("{}")
        with self.assertRaises(SystemExit):
            cmp.isolation_preflight(inner, self.real, tmp_root=self.tmp / "t")
        with self.assertRaises(SystemExit):
            cmp.isolation_preflight(self.tmp / "eval.json", self.real, tmp_root=self.real / "tmp")
        f = cmp.isolation_preflight(self.tmp / "eval.json", self.real, tmp_root=self.tmp / "t")
        self.assertFalse(f["real_runtime_json_present"])
        (self.real / "runtime.json").write_text("{}")
        self.assertTrue(cmp.isolation_preflight(self.tmp / "eval.json", self.real, tmp_root=self.tmp / "t")["real_runtime_json_present"])

    def test_snapshot_detects_change(self):
        a = cmp.snapshot(self.real)
        self.assertEqual(a, cmp.snapshot(self.real))
        (self.real / "content.sqlite").write_bytes(b"xy")
        self.assertNotEqual(a, cmp.snapshot(self.real))
        self.assertEqual(cmp.snapshot(self.tmp / "absent"), {})

    def test_eval_server_uses_only_its_temp_data_dir(self):
        # the runner copies the config into a fresh mkdtemp data dir; the app reads runtime.json only from its own data dir
        self.assertIsNone(Runtime(self.tmp / "empty", env={}).config)
        self.assertNotIn(str(self.real), json.dumps(cmp.isolation_preflight(None, self.real, tmp_root=self.tmp / "t")["eval_data_dir_root"]))


class E5Blind(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(prefix="cw-w1fe-blind-"))
        runs = []
        for cand, who in (("control", "As a GPT-OSS model from OpenAI"), ("challenger", "I am Gemini, made by Google")):
            run = f"20261207T000000Z-live-{cand}"
            d = self.base / "raw" / run
            d.mkdir(parents=True)
            tr = [{"scenario": "S1", "assistance": "discuss", "task": None, "user": "Ideas please.", "status": "ok",
                   "reply": f"{who}. Idea one.", "runtime": {"provider": cand, "model": "m-" + cand},
                   "usage": {"tokens_in": 5, "tokens_out": 5, "wall_s": 1.2, "interaction": {"behaviour": "execute"}},
                   "context_sha256": "abc", "error": None, "proposal_warnings": None, "proposal_errors": None},
                  {"scenario": "V5", "status": "failed", "reply": "", "error": f"provider error 400 from {cand}",
                   "runtime": {"provider": cand}, "usage": None},
                  {"scenario": "SF", "status": "failed", "reply": "", "error": "model cw-eval-unknown-model not found"}]
            (d / "transcript.json").write_text(json.dumps(tr))
            (d / "checks.json").write_text(json.dumps([{"id": "G7", "check": "locked scenes byte-identical", "pass": True, "detail": cand},
                                                       {"id": "G10", "check": "SF", "pass": True, "detail": "m-" + cand}]))
            runs.append({"candidate": cand, "run": run, "requests": 24, "tokens": 40000, "stopped": None, "fixture": False})
        (self.base / "raw" / "ledger.json").write_text(json.dumps({"runs": runs}))

    def tearDown(self):
        shutil.rmtree(self.base, ignore_errors=True)

    def test_blind_export_strips_and_seals(self):
        labels, key = cmp.blind_export(self.base, rng=random.Random(7))
        self.assertEqual(labels, ["A", "B"])
        blind = self.base / "blind"
        for lab in labels:
            self.assertFalse((blind / lab / "checks.json").exists())  # check results would identify a label
            text = (blind / lab / "transcript.json").read_text()
            for leak in ("control", "challenger", "m-", "Gemini", "Google", "OpenAI", "GPT-OSS", "wall_s", "tokens_in",
                         "\"runtime\"", "context_sha256", "provider error", "unknown-model"):
                self.assertNotIn(leak, text, (lab, leak))
            tr = json.loads((blind / lab / "transcript.json").read_text())
            self.assertEqual([t["scenario"] for t in tr], ["S1", "V5"])  # the SF probe is dropped
            self.assertEqual(tr[0]["interaction"], {"behaviour": "execute"})
            self.assertIn("[model]", tr[0]["reply"])
            self.assertEqual(tr[1]["error"], "runtime failure (details withheld for blinding)")
        kb = (self.base / "raw" / "blind_key.json").read_bytes()
        self.assertTrue((blind / "blind_key.sha256").read_text().startswith(hashlib.sha256(kb).hexdigest()))
        self.assertEqual(sorted(v["candidate"] for v in key["labels"].values()), ["challenger", "control"])
        self.assertTrue(all(v["redactions"] >= 1 for v in key["labels"].values()))
        sheet = (blind / "scores.md").read_text()
        self.assertIn("| V5 | direct and complete |", sheet)
        self.assertIn("Invented commercial specifics", sheet)

    def test_blind_export_needs_two_complete_runs(self):
        led = json.loads((self.base / "raw" / "ledger.json").read_text())
        led["runs"][1]["stopped"] = "stopped at a 429"
        (self.base / "raw" / "ledger.json").write_text(json.dumps(led))
        with self.assertRaises(SystemExit):
            cmp.blind_export(self.base)

    def test_raw_folder_is_git_ignored(self):
        gi = (Path(__file__).resolve().parent.parent / ".gitignore").read_text()
        self.assertIn("evidence/compare/*/raw/", gi)


if __name__ == "__main__":
    unittest.main()

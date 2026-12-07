"""W1f-B acceptance (docs/W1F_B_ACCEPTANCE.md): the REAL OpenAI-compatible adapter path, against a local stub.

The stub is a tiny HTTP server on 127.0.0.1 inside this test process. It returns scripted responses (success, 429,
401, 503, malformed, empty, slow). It is NOT a model and its text is NOT AI; it exercises the adapter's HTTP,
error and key handling end to end through `python3 -m cw`. Brands are FICTIONAL.
"""
import json
import re
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fictional import HALDEN, NORTHBOUND  # noqa: E402
from harness import Client, Server  # noqa: E402

from cw import runtime as rtmod  # noqa: E402

KEY = "gsk_TESTONLY_" + "x" * 40  # fake key: proves the key never leaks into storage, logs or responses


class Stub:
    def __init__(self):
        self.queue, self.seen = [], []
        stub = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                stub.seen.append({"path": self.path, "auth": self.headers.get("Authorization"),
                                  "ua": self.headers.get("User-Agent"), "body": body})
                kind = stub.queue.pop(0) if stub.queue else ("ok", "STUB TEXT (not AI)")
                code, headers, out = 200, {}, None
                if kind[0] == "ok":
                    if "{request_id}" in kind[1]:  # W1f-E Part 4 (test helper): echo the package's request id, as the fixture does
                        m = re.search(r"Request id: (rq_[0-9a-f]{16})", json.dumps(body))
                        kind = ("ok", kind[1].replace("{request_id}", m.group(1) if m else ""))
                    out = json.dumps({"choices": [{"message": {"content": kind[1]}, "finish_reason": "stop"}],
                                      "usage": {"prompt_tokens": 11, "completion_tokens": 7}})
                elif kind[0] == "http":
                    code, out = kind[1], json.dumps({"error": {"message": kind[2]}})
                    headers = kind[3] if len(kind) > 3 else {}
                elif kind[0] == "rawcode":
                    code, out = kind[1], kind[2]
                elif kind[0] == "raw":
                    out = kind[1]
                elif kind[0] == "length":
                    out = json.dumps({"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
                elif kind[0] == "sleep":
                    time.sleep(kind[1])
                    out = json.dumps({"choices": [{"message": {"content": "late"}}]})
                self.send_response(code)
                for k, val in headers.items():
                    self.send_header(k, val)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                try:
                    self.wfile.write(out.encode())
                except OSError:
                    pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()  # W2-B B17: shutdown() stops serving but leaves the listening socket open


class W1fBAdapter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stub = Stub()
        cls.tmp = Path(tempfile.mkdtemp(prefix="cw-w1fb-"))
        data = cls.tmp / "data"
        data.mkdir()
        (data / "runtime.json").write_text(json.dumps({
            "provider": "stub", "base_url": f"http://127.0.0.1:{cls.stub.port}/openai/v1", "model": "stub-model",
            "key_env": "CW_STUB_KEY", "authorised_by_founder": True, "data": "fictional_only", "max_output_tokens": 900,
            "reasoning_effort": "low", "max_context_kib": 8}))
        # W1f-C: was 4 KiB. The W1f-C rules plus this full fictional brand need about 4.2 KB, and the app now refuses to
        # send above the budget (C9) instead of exceeding it, so this adapter test uses 8 KiB. The 4 KiB refusal itself is
        # tested in test_w1f_c.py.
        os.environ["CW_STUB_KEY"] = KEY
        try:
            cls.server = Server(data)
        finally:
            os.environ.pop("CW_STUB_KEY", None)
        cls.c = Client(cls.server)
        cls.c.login()
        cls.A = cls.c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.B = cls.c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.stub.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def conv(self, b):
        st, d = self.c.call("POST", f"/api/brands/{b}/conversations", {})
        self.assertEqual(st, 201, d)
        return d["id"]

    def send(self, b, cid, text):
        return self.c.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": text, "assistance": "discuss"})

    def test_a_success_scoped_payload_and_label(self):
        cid = self.conv(self.A)
        self.stub.queue.append(("ok", "Here are three ideas (stub)."))
        n = len(self.stub.seen)
        st, d = self.send(self.A, cid, "Brainstorm three ideas.")
        self.assertEqual(st, 201, d)
        last = d["messages"][-1]
        self.assertEqual((last["role"], last["status"], last["text"]), ("assistant", "ok", "Here are three ideas (stub)."))
        self.assertEqual(last["runtime"], {"provider": "stub", "model": "stub-model", "mode": "integrated"})
        self.assertEqual(len(self.stub.seen), n + 1)
        req = self.stub.seen[-1]
        self.assertEqual(req["path"], "/openai/v1/chat/completions")
        self.assertEqual(req["auth"], "Bearer " + KEY)
        self.assertEqual(req["ua"], "content-warrior/w1f-b")  # not Python-urllib (Groq edge returns 403/1010)
        self.assertEqual((req["body"]["max_tokens"], req["body"]["reasoning_effort"]), (900, "low"))
        blob = json.dumps(req["body"])
        self.assertIn(HALDEN["name"], blob)
        self.assertNotIn(NORTHBOUND["name"], blob)  # workspace isolation on the real adapter path
        s = self.c.call("GET", "/api/session")[1]["ai_runtime"]
        self.assertEqual((s["mode"], s["limits"]["max_output_tokens"], s["limits"]["max_context_kib"]), ("integrated", 900, 8))  # W1f-C: config 8 KiB (see setUpClass)

    def test_b_failures_are_honest_and_not_retried(self):
        cid = self.conv(self.A)
        cases = [(("http", 429, "Rate limit reached", {"retry-after": "7"}), ["429", "retry after 7 s", "Nothing is charged"]),
                 (("http", 401, "Invalid API Key " + KEY), ["refused the key (401)"]),
                 (("rawcode", 403, "error code: 1010"), ["refused the request (403): error code: 1010"]),
                 (("http", 503, "over capacity"), ["unavailable (503)"]),
                 (("http", 400, "The model `x` has been decommissioned"), ["provider error 400", "decommissioned"]),
                 (("http", 413, "too large"), ["413"]),
                 (("raw", "<html>not json</html>"), ["malformed"]),
                 (("length",), ["output limit", "finish_reason=length"])]
        for kind, expect in cases:
            n = len(self.stub.seen)
            self.stub.queue.append(kind)
            st, d = self.send(self.A, cid, "Hello")
            self.assertEqual(st, 201, d)
            last = d["messages"][-1]
            self.assertEqual((last["role"], last["status"], last["text"]), ("assistant", "failed", ""), kind)
            for e in expect:
                self.assertIn(e, last["error"], kind)
            self.assertNotIn(KEY, last["error"])
            self.assertEqual(len(self.stub.seen), n + 1, "0 retries")
        # failed replies are not fed back as history
        self.stub.queue.append(("ok", "fine"))
        self.send(self.A, cid, "Again")
        hist = [m["content"] for m in self.stub.seen[-1]["body"]["messages"] if m["role"] == "assistant"]
        self.assertEqual(hist, [])

    def test_c_context_cap_from_config(self):
        cid = self.conv(self.B)
        for i in range(6):
            self.stub.queue.append(("ok", f"reply {i} " + "y" * 900))
            self.send(self.B, cid, f"message {i} " + "z" * 900)
        body = self.stub.seen[-1]["body"]
        size = len(json.dumps(body["messages"], ensure_ascii=False).encode())
        self.assertLessEqual(size, 8192, size)  # history trimmed to the 8 KiB config cap (W1f-C: exact, JSON included)
        self.assertLess(len(body["messages"]), 12)

    def test_d_no_key_in_storage_logs_or_api(self):
        self.stub.queue.append(("http", 401, "bad key " + KEY))
        self.send(self.A, self.conv(self.A), "x")
        self.server.stop()
        for f in (self.tmp / "data").rglob("*"):
            if f.is_file():
                self.assertNotIn(KEY.encode(), f.read_bytes(), str(f))
        logs = "".join(self.server._out["stdout"] + self.server._out["stderr"] + self.server.lines)
        self.assertNotIn(KEY, logs)
        os.environ["CW_STUB_KEY"] = KEY
        try:
            type(self).server = Server(self.tmp / "data")
        finally:
            os.environ.pop("CW_STUB_KEY", None)
        type(self).c = Client(self.server)
        self.c.login()


class W1fBRuntimeUnit(unittest.TestCase):
    """In-process checks of paths a subprocess test cannot reach quickly (timeout, keychain, config)."""

    def test_timeout(self):
        stub = Stub()
        old = rtmod.TIMEOUT_S
        rtmod.TIMEOUT_S = 1
        try:
            r = rtmod.Runtime(env={})
            r.config = rtmod.validate_config({"provider": "stub", "base_url": f"http://127.0.0.1:{stub.port}/v1",
                                              "model": "m", "authorised_by_founder": True}, {})
            stub.queue.append(("sleep", 3))
            with self.assertRaises(rtmod.RuntimeFailed) as e:
                r.complete([{"role": "user", "content": "hi"}])
            self.assertIn("timeout", str(e.exception))
        finally:
            rtmod.TIMEOUT_S = old
            stub.stop()

    def test_unreachable(self):
        r = rtmod.Runtime(env={})
        r.config = rtmod.validate_config({"provider": "stub", "base_url": "http://127.0.0.1:9/v1", "model": "m",
                                          "authorised_by_founder": True}, {})
        with self.assertRaises(rtmod.RuntimeFailed) as e:
            r.complete([{"role": "user", "content": "hi"}])
        self.assertIn("could not be reached", str(e.exception))

    def test_keychain_missing_sends_nothing(self):
        old = rtmod.KEYCHAIN_TOOL
        rtmod.KEYCHAIN_TOOL = "/usr/bin/false"
        try:
            r = rtmod.Runtime(env={})
            r.config = rtmod.validate_config({"provider": "groq", "base_url": "https://api.groq.com/openai/v1",
                                              "model": "openai/gpt-oss-120b", "key_keychain": "cw-groq-key",
                                              "authorised_by_founder": True, "data": "fictional_only"}, {})
            with self.assertRaises(rtmod.RuntimeUnavailable) as e:
                r.complete([{"role": "user", "content": "hi"}])
            self.assertIn("nothing was sent", str(e.exception))
        finally:
            rtmod.KEYCHAIN_TOOL = old

    def test_config_refuses_keys_and_bad_values(self):
        base = {"provider": "groq", "base_url": "https://api.groq.com/openai/v1", "model": "m", "authorised_by_founder": True}
        for bad in ({"key_env": KEY}, {"key_keychain": "gsk_abc def/ghi"}, {"max_output_tokens": 99999},
                    {"reasoning_effort": "max"}, {"max_context_kib": 64}, {"authorised_by_founder": False},
                    {"base_url": "http://api.groq.com/openai/v1"}, {"data": "local"}, {"api_key": "x"}):
            with self.assertRaises(ValueError, msg=bad):
                rtmod.validate_config({**base, **bad}, {})
        ok = rtmod.validate_config({**base, "key_keychain": "cw-groq-key", "reasoning_effort": "low",
                                    "max_output_tokens": 2048, "max_context_kib": 16}, {})
        self.assertEqual(ok["data"], "fictional_only")


if __name__ == "__main__":
    unittest.main()

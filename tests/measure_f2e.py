"""F2-E readiness (session 46): measure what would actually leave the machine, without inference. FICTIONAL data only.

Part A (payloads): the unchanged W1f-D scenarios through the real app and its real runtime adapter at the F2-E config
(structured_reply on, max_output_tokens 2048, max_context_kib 16, reasoning low, model string openai/gpt-oss-120b), with
the provider replaced by a local stub on 127.0.0.1 inside this process. The stub is NOT AI: it returns a fixed filler text
of a chosen length, so creative output, contract validity and the probe (G10) are meaningless here; only request bytes
are measured. Two reply lengths bound the history share: `short` (~400 chars) and `long` (~7,000 chars, near the 2,048
output-token cap). Bytes are the exact HTTP bodies the adapter wrote (CW_EVAL_PAYLOAD_LOG), compared with the app's
`context_bytes` (which the C9 check uses). Tokens are NOT measured (no tokenizer, no new dependency): bytes/4 and
bytes/3 are shown as estimates only; real token counts come only from a live reply's usage field.

Part B (rendered Office package): the F2-D.1 X1 oversized fixture's compact AI-facing package (the 12 KiB measure) versus
`package_text` (indented JSON plus header), which is what a person pastes into a chat.

  python3 tests/measure_f2e.py           # writes evidence/f2e/payload_measure.json and office_rendered.json
"""
import argparse
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evidence" / "f2e"
KEY_ENV = "CW_F2E_STUB_KEY"  # a dummy value for the stub; no real key is read
FILLER = "Stub filler text, not AI output. "


class Stub:
    def __init__(self, reply_chars):
        text = (FILLER * (reply_chars // len(FILLER) + 1))[:reply_chars]
        self.seen = []
        seen = self.seen

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("Content-Length") or 0)
                seen.append(n)
                self.rfile.read(n)
                body = json.dumps({"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *a):
                pass
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.port = self.httpd.server_address[1]
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def part_a(variant, reply_chars):
    import eval_w1f_c as c3
    import eval_w1f_d as d4
    stub = Stub(reply_chars)
    tmp = Path(tempfile.mkdtemp(prefix="cw-f2e-measure-"))
    cfg = {"provider": "stub", "base_url": f"http://127.0.0.1:{stub.port}/openai/v1", "model": "openai/gpt-oss-120b",
           "key_env": KEY_ENV, "authorised_by_founder": True, "data": "fictional_only", "max_output_tokens": 2048,
           "reasoning_effort": "low", "max_context_kib": 16, "structured_reply": True}
    rj = tmp / "stub-runtime.json"
    rj.write_text(json.dumps(cfg))
    os.environ[KEY_ENV] = "stub-not-a-key"
    c3.EVAL_DIR = tmp / "eval"
    c3.MAX_REQUESTS, c3.Eval, c3.scenarios, c3.score_sheet = d4.MAX_REQUESTS, d4.Eval, d4.scenarios, d4.score_sheet
    try:
        c3.run(argparse.Namespace(runtime_json=str(rj), fixture_dry_run=False, pause=0.0, tag=f"stub-{variant}"))
    finally:
        stub.stop()
    run = next((tmp / "eval").iterdir())
    tr = json.loads((run / "transcript.json").read_text())
    hashes = json.loads((run / "payload_hashes.json").read_text())
    by = {h["messages_sha256"]: h["bytes"] for h in hashes}
    rows = []
    for t in tr:
        if t.get("context_sha256") in by:
            rows.append({"scenario": t["scenario"], "assistance": t["assistance"], "context_bytes": t["context_bytes"],
                         "http_body_bytes": by[t["context_sha256"]], "status": t["status"]})
    hb = [r["http_body_bytes"] for r in rows]
    return {"variant": variant, "stub_reply_chars": reply_chars, "requests_sent": len(stub.seen),
            "stub_content_lengths": stub.seen, "per_request": rows,
            "max_http_body_bytes": max(hb or [0]), "sum_http_body_bytes": sum(hb),
            "max_context_bytes": max([r["context_bytes"] or 0 for r in rows] or [0]),
            "bodies_over_16KiB": sum(b > 16 * 1024 for b in hb),
            "max_body_minus_context": max([r["http_body_bytes"] - (r["context_bytes"] or 0) for r in rows] or [0]),
            "estimated_input_tokens_bytes_div4": sum(hb) // 4, "estimated_input_tokens_bytes_div3": sum(hb) // 3,
            "note": "Stub is not AI; bytes are exact adapter bodies; token figures are estimates only."}


def part_b():
    import test_f2d1 as T
    from cw import office as om

    class M(T.F2d1Office):
        result = None

        def test_rendered(self):
            p, t, _ = self.oversized()
            pk = self.pkg(p, t)
            ai = {k: x for k, x in pk.items() if k != "delivery_record"}
            compact = len(T.canon(ai).encode())
            rendered = len(om.package_text(pk).encode())
            M.result = {"fixture": "F2-D.1 X1 oversized (fictional)", "package_limit": om.PACKAGE_LIMIT,
                        "compact_measured_bytes": compact, "margin_bytes": om.PACKAGE_LIMIT - compact,
                        "package_text_bytes": rendered, "package_text_over_limit_by": rendered - om.PACKAGE_LIMIT,
                        "note": "The 12 KiB limit is enforced on the compact object; package_text (indent 2 + header) is what is pasted."}
    s = unittest.TestSuite([M("test_rendered")])
    r = unittest.TextTestRunner(verbosity=0).run(s)
    if not r.wasSuccessful():
        raise SystemExit("part B failed")
    return M.result


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"measured": "F2-E readiness, no inference, fictional only", "parts": [part_a("short", 400), part_a("long", 7000)]}
    (OUT / "payload_measure.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    (OUT / "office_rendered.json").write_text(json.dumps(part_b(), indent=1))
    for p in res["parts"]:
        print(p["variant"], p["requests_sent"], "requests; max body", p["max_http_body_bytes"], "B; max context",
              p["max_context_bytes"], "B; sum", p["sum_http_body_bytes"], "B; over 16 KiB:", p["bodies_over_16KiB"])
    print(json.loads((OUT / "office_rendered.json").read_text()))

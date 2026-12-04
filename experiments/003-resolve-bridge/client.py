"""External client for cw_bridge (stdlib only). Usage: client.py <op> '<json args>' [--token X]
Prints the JSON response and appends it to out/<run>/calls.jsonl when CW_RUN_DIR is set."""
import json
import os
import sys
import time
import urllib.error
import urllib.request

CFG = "/Users/elkantongg/Movies/CW-EXP003/bridge.json"


def call(op, args=None, token=None, timeout=600):
    cfg = json.load(open(CFG))
    body = json.dumps({"token": cfg["token"] if token is None else token, "op": op,
                       "args": args or {}}).encode()
    req = urllib.request.Request("http://127.0.0.1:%d/" % cfg["port"], data=body, method="POST",
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            code, data = r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        code, data = e.code, json.loads(e.read() or b"{}")
    rec = {"t": time.strftime("%H:%M:%S"), "op": op, "args": args, "http": code,
           "client_seconds": round(time.time() - t0, 2), "response": data}
    if os.environ.get("CW_RUN_DIR"):
        with open(os.path.join(os.environ["CW_RUN_DIR"], "calls.jsonl"), "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
    return rec


if __name__ == "__main__":
    tok = sys.argv[sys.argv.index("--token") + 1] if "--token" in sys.argv else None
    print(json.dumps(call(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else {}, tok), indent=1, default=str)[:6000])

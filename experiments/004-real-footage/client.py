"""External stdlib client for cw_bridge v2. Usage: client.py <op> '<json args>'
Every call is appended to $CW_RUN_DIR/calls.jsonl when set. Root: $CW_BRIDGE_ROOT or ~/Movies/CW-EXP004."""
import http.client
import json
import os
import sys
import time

ROOT = os.environ.get("CW_BRIDGE_ROOT") or os.path.expanduser("~/Movies/CW-EXP004")


def cfg():
    with open(os.path.join(ROOT, "bridge.json")) as f:
        return json.load(f)


def raw(body, headers=None, method="POST", path="/", timeout=900):
    """Send raw bytes. Returns (status, parsed-json-or-text). Used by negative tests."""
    c = cfg()
    conn = http.client.HTTPConnection("127.0.0.1", c["port"], timeout=timeout)
    h = {"X-CW-Token": c["token"], "Content-Type": "application/json"}
    h.update(headers or {})
    conn.putrequest(method, path, skip_accept_encoding=True)
    for k, v in h.items():
        if v is not None:
            conn.putheader(k, v)
    if body is not None and "Content-Length" not in h:
        conn.putheader("Content-Length", str(len(body)))
    conn.endheaders()
    if body:
        conn.send(body)
    r = conn.getresponse()
    data = r.read()
    conn.close()
    try:
        return r.status, json.loads(data)
    except ValueError:
        return r.status, data.decode(errors="replace")


def call(op, args=None, note=None, **kw):
    t0 = time.time()
    body = json.dumps({"op": op, "args": args if args is not None else {}}).encode()
    code, data = raw(body, **kw)
    rec = {"t": time.strftime("%H:%M:%S"), "op": op, "note": note, "args": args, "http": code,
           "client_seconds": round(time.time() - t0, 3), "response": data}
    if os.environ.get("CW_RUN_DIR"):
        with open(os.path.join(os.environ["CW_RUN_DIR"], "calls.jsonl"), "a") as f:
            f.write(json.dumps(rec, default=str) + "\n")
    return rec


if __name__ == "__main__":
    print(json.dumps(call(sys.argv[1], json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}), indent=1)[:8000])

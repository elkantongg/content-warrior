"""Test harness: runs the real server process and talks to it over HTTP (stdlib only)."""
import http.client
import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parent.parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


class Server:
    """`python3 -m cw` as a child process. Stopped only by its own PID."""

    def __init__(self, data_dir, port=0, extra=()):
        self.cmd = [sys.executable, "-m", "cw", "--data-dir", str(data_dir), "--port", str(port), *extra]
        self.proc = subprocess.Popen(self.cmd, cwd=REPO, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.lines, self.url = [], None
        t0 = time.time()
        while time.time() - t0 < 5:
            line = self.proc.stdout.readline()
            if not line:
                break
            self.lines.append(line)
            m = re.search(r"(http://127\.0\.0\.1:\d+/launch\?code=\S+)", line)
            if m:
                self.url = m.group(1)
            if line.startswith("Process id"):
                break
        self.startup_seconds = time.time() - t0
        if not self.url:
            self.proc.kill()
            raise RuntimeError("server did not start: " + "".join(self.lines) + self.proc.stderr.read())
        self.port = urlsplit(self.url).port
        self.origin = f"http://127.0.0.1:{self.port}"
        # W1d: drain the server's output continuously. Undrained, the 64 KB pipe filled after ~530
        # logged requests and the server blocked on its own log write (found by the W1d F2 fuzz test).
        import threading
        self._out = {"stdout": [], "stderr": []}
        self._drains = [threading.Thread(target=self._drain, args=(f, self._out[k]), daemon=True)
                        for k, f in (("stdout", self.proc.stdout), ("stderr", self.proc.stderr))]
        for t in self._drains:
            t.start()

    @staticmethod
    def _drain(f, sink):
        for line in iter(f.readline, ""):
            sink.append(line)

    @property
    def pid(self):
        return self.proc.pid

    def stop(self, sig=signal.SIGINT, timeout=5):
        if self.proc.poll() is None:
            os.kill(self.proc.pid, sig)
        try:
            code = self.proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            code = None
        for t in self._drains:
            t.join(timeout=5)
        self.tail = getattr(self, "tail", "") + "".join(self._out["stdout"]) + "".join(self._out["stderr"])
        self._out = {"stdout": [], "stderr": []}
        for f in (self.proc.stdout, self.proc.stderr):
            if f and not f.closed:
                f.close()
        return code


class Client:
    def __init__(self, server):
        self.server = server
        self.cookie = None
        self.csrf = None
        self.timeout = 10  # W1f-E: the comparison runner raises it above the adapter's 60 s model timeout

    def raw(self, method, path, body=None, headers=None, host=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=self.timeout)
        h = {"Host": host or f"127.0.0.1:{self.server.port}"}
        if self.cookie:
            h["Cookie"] = f"cw_session={self.cookie}"
        h.update(headers or {})
        h = {k: val for k, val in h.items() if val is not None}
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for k, val in h.items():
            conn.putheader(k, val)
        if body is not None and "Content-Length" not in h:
            conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        r = conn.getresponse()
        data = r.read()
        hdrs = dict(r.getheaders())
        conn.close()
        return r.status, hdrs, data

    def login(self):
        u = urlsplit(self.server.url)
        status, hdrs, _ = self.raw("GET", f"{u.path}?{u.query}")
        assert status == 303, status
        self.cookie = re.search(r"cw_session=([^;]+)", hdrs["Set-Cookie"]).group(1)
        self.csrf = self.call("GET", "/api/session")[1]["csrf"]
        return hdrs

    def call(self, method, path, body=None, headers=None, raw_body=None):
        hdr = {}
        if method in ("POST", "PUT"):
            hdr = {"Origin": self.server.origin, "X-CW-CSRF": self.csrf, "Content-Type": "application/json"}
        hdr.update(headers or {})
        data = raw_body if raw_body is not None else (json.dumps(body).encode() if body is not None else
                                                       (b"{}" if method in ("POST", "PUT") else None))
        status, _, out = self.raw(method, path, data, hdr)
        try:
            return status, json.loads(out) if out else None
        except json.JSONDecodeError:
            return status, out


def chrome(profile, url, *args, timeout=60):
    cmd = [CHROME, "--headless", "--disable-gpu", "--no-first-run", "--no-default-browser-check",
           "--disable-extensions", "--disable-sync", "--disable-background-networking",
           f"--user-data-dir={profile}", "--virtual-time-budget=4000", *args, url]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"chrome exit {r.returncode}: {r.stderr[-800:]}")
    return r.stdout


def approve_via_preview(call, path, body):
    """F4-D.4 amendment 1 I5d: an approval made over HTTP as the founder's UI makes it: the read-only preview first, then the approval carrying that
    preview's fingerprint. A refused preview returns its own status and answer, and nothing is approved. Expected outcomes are never changed."""
    base = path[: -len("/decisions")] if path.endswith("/decisions") else path[: -len("/approve")]
    st, pv = call("GET", f"{base}/approval-preview?revision={body.get('revision')}")
    if st != 200:
        return st, pv
    return call("POST", path, {**body, "impact_fingerprint": pv["fingerprint"]})

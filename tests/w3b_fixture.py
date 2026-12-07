"""W3-B fixture plumbing: a bridge v2.3 served over the FAKE Resolve (experiments/009-editing-studio/fake_live.py) in a thread
of the test process, synthetic media made with ffmpeg, and a CW server pointed at that bridge root.

FAKE Resolve: everything these tests show is the CW app's and the bridge's own logic, never Resolve's behaviour.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import REPO, Client, Server  # noqa: E402

EXP9 = REPO / "experiments" / "009-editing-studio"
BRIDGE = EXP9 / "cw_bridge.py"
sys.path.insert(0, str(EXP9))
import fake_live as FL  # noqa: E402

F = FL.F  # exp 008 fake_resolve module (FAULT, P, ...)


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True, capture_output=True)


def make_clip(path, frames=200, audio=True, size="320x240", rate=25):
    """Synthetic test pattern (ffmpeg testsrc2 + sine). No real footage."""
    a = ["-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={frames / rate}"] if audio else []
    ffmpeg("-f", "lavfi", "-i", f"testsrc2=size={size}:rate={rate}", *a, "-frames:v", frames, "-c:v", "libx264", "-pix_fmt",
           "yuv420p", *(["-c:a", "aac", "-shortest"] if audio else []), path)


def rid():
    return "er_" + secrets.token_hex(8)


class FakeBridge:
    """Bridge v2.3 over the fake Resolve, served in a daemon thread until its `stop` op."""

    def __init__(self, root, bridge_file=BRIDGE):
        self.root = Path(root)
        self.ns = FL.load(str(bridge_file), str(root))
        F.reset()
        self.ns["R"] = F.Res()
        self.t = threading.Thread(target=self.ns["main"], daemon=True)
        self.t.start()
        t0 = time.time()
        while not (self.root / "bridge.json").exists():
            if time.time() - t0 > 10:
                raise RuntimeError("fake bridge did not start")
            time.sleep(0.05)

    @property
    def requests(self):
        return self.ns["RUN"]["requests"]

    def stop(self):
        if self.t.is_alive():
            self.ns["RUN"]["stop"] = True
            self.t.join(5)


class Studio:
    """CW server + fake bridge + two fictional workspaces, for one test class."""

    def __init__(self, prefix="cw-w3b-"):
        self.tmp = Path(tempfile.mkdtemp(prefix=prefix))
        self.root = self.tmp / "bridge"
        self.root.mkdir()
        self.bridge = FakeBridge(self.root)
        self.server = Server(self.tmp / "data", extra=("--bridge-root", str(self.root)))
        self.c = Client(self.server)
        self.c.login()
        self.A = self.c.call("POST", "/api/brands", {"name": "Halden Ceramics (fictional)"})[1]["id"]
        self.B = self.c.call("POST", "/api/brands", {"name": "Northbound Outfitters (fictional)"})[1]["id"]
        self.n = 0

    def close(self):
        self.bridge.stop()
        self.server.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def media(self, brand, names=("a.mp4", "b.mp4", "s.mp4")):
        d = self.root / "media" / brand
        d.mkdir(parents=True, exist_ok=True)
        for n in names:
            if not (d / n).exists():
                make_clip(d / n, audio=not n.startswith("s"))
        return d

    def base(self, brand, proj):
        return f"/api/brands/{brand}/projects/{proj}/editing"

    def project(self, brand=None, name=None):
        brand = brand or self.A
        self.n += 1
        return self.c.call("POST", f"/api/brands/{brand}/projects", {"name": name or f"Edit film {self.n} (fictional)"})[1]["id"]

    def studio(self, brand=None, files=("a.mp4", "b.mp4", "s.mp4"), segments=(("a", 0, 50), ("b", 0, 50))):
        """A bound project with imported synthetic media and a built timeline `main`. Returns (brand, project, base, assets)."""
        brand = brand or self.A
        p = self.project(brand)
        self.media(brand, files)
        b = self.base(brand, p)
        st, bind = self.c.call("POST", f"{b}/bind", {"create": {"label": f"t{self.n}-{secrets.token_hex(3)}", "fps": "25",
                                                                "width": 1920, "height": 1080}, "request_id": rid()})
        assert st == 201, bind
        st, op = self.c.call("POST", f"{b}/ops", {"request_id": rid(), "op": "import_assets", "args": {"files": list(files)}})
        assert st == 200 and op["status"] == "done", op
        st, m = self.c.call("GET", f"{b}/media")
        assets = {a["file"].split("/")[-1][0]: a["asset_id"] for a in m["assets"]}
        st, op = self.c.call("POST", f"{b}/ops", {"request_id": rid(), "op": "build_timeline", "args": {
            "timeline": "main", "segments": [{"asset_id": assets[k], "src_in": i, "src_out": o} for k, i, o in segments]}})
        assert st == 200 and op["status"] == "done", op
        return brand, p, b, assets

    def snap(self, b):
        return self.c.call("GET", b)[1]["snapshot"]

    def items(self, b, track=None):
        s = self.snap(b)
        out = []
        for key, tr in s["tracks"].items():
            for uid, d in zip(s["item_unique_ids"].get(key, []), tr["items"]):
                if track in (None, key):
                    out.append(dict(d, uid=uid))
        return out

    def op(self, b, op, args, rev=None, **kw):
        body = {"request_id": kw.pop("request_id", None) or rid(), "op": op, "args": args, **kw}
        if rev is not False and op not in ("import_assets", "build_timeline"):
            body["expected_revision"] = rev or self.snap(b)["revision"]
        return self.c.call("POST", f"{b}/ops", body)

    def wait_op(self, b, oid, timeout=60):
        t0 = time.time()
        while time.time() - t0 < timeout:
            o = self.c.call("GET", f"{b}/ops/{oid}")[1]
            if o["status"] != "pending":
                return o
            time.sleep(0.2)
        raise AssertionError("op still pending")


def json_dump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=1, default=str))

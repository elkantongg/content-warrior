"""F4-C.1 criteria M1-M11, S1-S16 (docs/F4C1_ACCEPTANCE.md). Synthetic pictures and fictional workspaces only.
Processes: ffmpeg, and the app's own server in the route tests. No Resolve, model, network or real photo."""
import base64
import hashlib
import itertools
import json
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import media, moodboards, pictures as P, planning, planning_export  # noqa: E402
from cw import store as SM  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound, Store  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4c1"
GOOD = {"pressure": 1, "thermal": 0, "swap": 0, "free": 200 << 30}
STARTED = []
_popen = subprocess.Popen


class Recorder(_popen):  # S15: every process this test file starts
    def __init__(self, args, *a, **k):
        STARTED.append([str(x) for x in args])
        super().__init__(args, *a, **k)


def setUpModule():
    subprocess.Popen = Recorder


def tearDownModule():
    subprocess.Popen = _popen
    OUT.mkdir(parents=True, exist_ok=True)
    kinds = {}
    for a in STARTED:
        k = "ffmpeg" if Path(a[0]).name == "ffmpeg" else "server" if a[1:3] == ["-m", "cw"] else " ".join(a[:3])
        kinds[k] = kinds.get(k, 0) + 1
    (OUT / "s15_processes.json").write_text(json.dumps(kinds, indent=1))
    if set(kinds) - {"ffmpeg", "server"}:
        raise AssertionError(f"S15: other processes were started: {kinds}")


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


# ---------------------------------------------------------------- synthetic pictures
def png(w, h, px, ct=2, depth=8, extra=(), tail=b"", after=()):
    """px(x, y) -> tuple of samples, or bytes of one row repeated."""
    row = (lambda y: px) if isinstance(px, bytes) else (lambda y: b"".join(bytes(px(x, y)) for x in range(w)))
    z = zlib.compressobj(6)
    raw = b"".join(z.compress(b"\0" + row(y)) for y in range(h)) + z.flush()
    return (P.PNG_SIG + P._chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, depth, ct, 0, 0, 0)) + b"".join(P._chunk(*e) for e in extra) + P._chunk(b"IDAT", raw)
            + b"".join(P._chunk(*e) for e in after) + P._chunk(b"IEND", b"") + tail)


def flat(w=64, h=36, rgb=(200, 120, 60), **k):
    return png(w, h, bytes(rgb) * w, **k)


def jpg(p, *args):
    r = subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-f", "png_pipe", "-i", "pipe:0", "-frames:v", "1", *args, "-c:v", "mjpeg", "-q:v", "2", "-f", "image2pipe", "pipe:1"],
                       input=p, capture_output=True, check=True)
    return r.stdout


def pixels(d, fmt="rgb24"):
    p = P.read_picture(d)
    r = subprocess.run([shutil.which("ffmpeg"), "-v", "error", "-noautorotate", "-f", "png_pipe" if p["mime"] == "image/png" else "jpeg_pipe", "-i", "pipe:0", "-f", "rawvideo", "-pix_fmt", fmt, "pipe:1"],
                       input=d, capture_output=True, check=True).stdout
    return p["w"], p["h"], r


def at(img, fx, fy):
    w, h, d = img
    i = (min(h - 1, int(fy * h)) * w + min(w - 1, int(fx * w))) * 3
    return tuple(d[i:i + 3])


def tiff(orient=1, secret=b"", thumb=b""):
    """A TIFF block with orientation, maker, description, GPS position and, on request, an embedded thumbnail."""
    body, data = [], b""
    n0, base = 6, 8
    ifd0_len, gps_n = 2 + 12 * n0 + 4, 5
    off = base + ifd0_len

    def put(b):
        nonlocal data
        o = off + len(data)
        data += b + b"\0" * (len(b) % 2)
        return o
    ent = lambda tag, typ, cnt, val: struct.pack("<HHI", tag, typ, cnt) + (val if isinstance(val, bytes) else struct.pack("<I", val))  # noqa: E731
    mk = secret + b"-maker\0"
    ds = secret + b"-description\0"
    sw = secret + b"-serial\0"
    body += [ent(0x010E, 2, len(ds), put(ds)), ent(0x010F, 2, len(mk), put(mk)), ent(0x0112, 3, 1, struct.pack("<HH", orient, 0)), ent(0x0131, 2, len(sw), put(sw))]
    dms = lambda *x: put(b"".join(struct.pack("<II", *q) for q in x))  # noqa: E731
    lat, lon = dms((35, 1), (53, 1), (424242, 10007)), dms((14, 1), (30, 1), (535353, 10009))
    proc = put(secret + b"-gpsmethod\0")
    gps = struct.pack("<H", gps_n) + ent(1, 2, 2, b"N\0\0\0") + ent(2, 5, 3, lat) + ent(3, 2, 2, b"E\0\0\0") + ent(4, 5, 3, lon) + ent(0x1B, 7, len(secret) + 11, proc) + struct.pack("<I", 0)
    body += [ent(0x8825, 4, 1, put(gps)), ent(0x9003, 2, 20, put(b"2026:01:02 03:04:05\0"))]
    nxt = 0
    if thumb:
        t = put(thumb)
        nxt = put(struct.pack("<H", 2) + ent(0x0201, 4, 1, t) + ent(0x0202, 4, 1, len(thumb)) + struct.pack("<I", 0))
    return b"II*\0" + struct.pack("<I", 8) + struct.pack("<H", n0) + b"".join(sorted(body)) + struct.pack("<I", nxt) + data


GPS_RAW = [struct.pack("<II", 424242, 10007), struct.pack("<II", 535353, 10009)]


def seg(m, d):
    return bytes([0xFF, m]) + struct.pack(">H", len(d) + 2) + d


def icc(secret=b"", wide=True):
    """An RGB matrix profile with a private text, maker and date. `wide`: Display-P3-like primaries."""
    s15 = lambda *x: b"XYZ \0\0\0\0" + struct.pack(">3i", *(round(q * 65536) for q in x))  # noqa: E731
    prim = [(0.5151, 0.2412, -0.0011), (0.2920, 0.6922, 0.0419), (0.1571, 0.0666, 0.7841)] if wide else [(0.4361, 0.2225, 0.0139), (0.3851, 0.7169, 0.0971), (0.1431, 0.0606, 0.7141)]
    text = b"text\0\0\0\0" + secret + b"-profile\0"
    tags = [(b"cprt", text), (b"desc", text)] + [(t, s15(*p)) for t, p in zip((b"rXYZ", b"gXYZ", b"bXYZ"), prim)] + [(t, b"curv\0\0\0\0\0\0\0\x01\x02\x33") for t in (b"rTRC", b"gTRC", b"bTRC")]
    table, body, pos = b"", b"", 132 + 12 * len(tags)
    for t, d in tags:
        table += struct.pack(">4sII", t, pos + len(body), len(d))
        body += d + b"\0" * (-len(d) % 4)
    head = bytearray(128)
    head[0:4], head[12:16], head[16:20], head[20:24], head[36:40] = struct.pack(">I", pos + len(body)), b"mntr", b"RGB ", b"XYZ ", b"acsp"
    head[48:52], head[80:84] = secret[:4].ljust(4, b"x"), secret[:4].ljust(4, b"x")
    return bytes(head) + struct.pack(">I", len(tags)) + table + body


def dirty_jpeg(secret, orient=1, base=None, profile=None):
    s = secret.encode()
    base = base or jpg(flat(320, 200))
    inner = jpg(flat(32, 20, (1, 2, 3)))
    inner = inner[:2] + seg(0xFE, s + b"-thumbnail") + inner[2:]
    xmp = b"http://ns.adobe.com/xap/1.0/\0<x:xmpmeta><dc:creator>" + s + b"-xmp</dc:creator></x:xmpmeta>"
    iptc = b"Photoshop 3.0\x008BIM\x04\x04\0\0\0\0\0\x20\x1c\x02\x50\0\x10" + s + b"-iptc"
    parts = seg(0xE1, b"Exif\0\0" + tiff(orient, s, inner)) + seg(0xE1, xmp) + seg(0xED, iptc) + seg(0xFE, s + b"-comment") + seg(0xEB, s + b"-app11")
    if profile:
        parts += seg(0xE2, b"ICC_PROFILE\0\x01\x01" + profile)
    return base[:2] + parts + base[2:] + inner + s + b"-trailer"


def dirty_png(secret, orient=1, base=None, profile=None, **k):
    s = secret.encode()
    extra = [(b"eXIf", tiff(orient, s, jpg(flat(32, 20)))), (b"tEXt", b"Comment\0" + s + b"-text"), (b"zTXt", b"Author\0\0" + zlib.compress(s + b"-ztxt")),
             (b"iTXt", b"XML:com.adobe.xmp\0\0\0\0\0" + s + b"-xmp"), (b"tIME", struct.pack(">HBBBBB", 2026, 1, 2, 3, 4, 5))]
    if profile:
        extra.insert(0, (b"iCCP", s + b"-name\0\0" + zlib.compress(profile)))
    if base:
        d = base
        return d[:33] + b"".join(P._chunk(*e) for e in extra) + d[33:] + s + b"-trailer"
    return flat(320, 200, extra=extra, after=[(b"tEXt", b"Late\0" + s + b"-late")], tail=s + b"-trailer", **k)


def leaks(d, secret):
    s = secret.encode()
    out = [x for x in (s, s.decode().encode("utf-16-be"), *GPS_RAW, b"Exif", b"http://ns", b"8BIM", b"Photoshop", b"Lavc", b"2026:01:02") if x in d]
    if d[:8] == P.PNG_SIG:
        pos = 8
        while pos < len(d):
            n, kind = struct.unpack(">I4s", d[pos:pos + 8])
            if kind not in (b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND", b"iCCP"):
                out.append(kind)
            if kind == b"iCCP" and s in zlib.decompress(d[pos + 8:pos + 8 + n].split(b"\0", 1)[1][1:]):
                out.append(b"iCCP text")
            pos += 12 + n
    else:
        ms = set()
        pos = 2
        while d[pos + 1] != 0xDA:
            ms.add(d[pos + 1])
            pos += 2 + struct.unpack(">H", d[pos + 2:pos + 4])[0]
        out += [hex(m) for m in ms - {0xE0, 0xE2, 0xEE, 0xC0, 0xC1, 0xC2, 0xC4, 0xDB, 0xDD}]
    return out


# ---------------------------------------------------------------- app without a server
class App:
    def __init__(self, root=None, read=None, limits=None, **bounds):
        self.root = Path(root or tempfile.mkdtemp(prefix="cw-f4c1-"))
        self.store, self.paths = Store(self.root / "cw.sqlite3"), media.Paths(self.root)
        self.limits = limits or media.Limits()
        self.space = media.Space(self.store, self.paths.root, self.limits)
        self.pics = P.Pictures(self.store, self.paths, self.limits, self.space, P.Bounds(**bounds), read or (lambda: dict(GOOD)))
        self.boards, self.plans = moodboards.Moodboards(self.store), planning.Planning(self.store)

    def seed(self):
        s = self.store
        self.A, self.B = (s.create_brand(v.brand_create({"name": n, "palette": pal}))["id"] for n, pal in (
            ("Halden Clay (fictional)", [{"name": "Clay", "hex": "#B5533C", "role": "accent"}]), ("Northbound (fictional)", [])))
        self.pA, self.pA2, self.pB = (s.create_project(b, v.project_create({"name": n}))["id"] for b, n in ((self.A, "Spring"), (self.A, "Autumn"), (self.B, "Coast")))
        return self

    def q(self, sql, *a):
        c = sqlite3.connect(self.root / "cw.sqlite3")
        try:
            return c.execute(sql, a).fetchall()
        finally:
            c.close()

    def files(self):
        d = self.root / "boards"
        return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(d.iterdir())} if d.is_dir() else {}

    def state(self):
        c = sqlite3.connect(self.root / "cw.sqlite3")
        try:
            return "\n".join(c.iterdump()), self.files(), sorted(x.name for x in self.paths.part_up.iterdir()), self.space.held
        finally:
            c.close()

    def reference(self, b, p, name="reference.mp4", colour=(181, 83, 60), secret=None, summary=None):
        """A completed analysis written as rows, with one synthetic frame file (no video is analysed here)."""
        a, j, ts = SM.new_id("as"), SM.new_id("jb"), SM.now()
        sha = hashlib.sha256(name.encode()).hexdigest()
        c = sqlite3.connect(self.root / "cw.sqlite3", isolation_level=None)
        c.execute("INSERT INTO assets (id, brand_id, project_id, original_filename, storage_name, container, bytes, sha256, media, authorisation, authorised_at, upload_id, created_at)"
                  " VALUES (?,?,?,?,'original.mp4','mp4',16,?,?,'fictional',?,?,?)", (a, b, p, name, sha, '{"duration_s": 2}', ts, SM.new_id("up"), ts))
        c.execute("INSERT INTO jobs (id, brand_id, project_id, asset_id, state, params, summary, created_at) VALUES (?,?,?,?,'completed','{}',?,?)", (j, b, p, a, json.dumps(summary) if summary else None, ts))
        for ref, typ, val in (("fr_1", "frame_image", {"jpg": "f000001.jpg"}), ("sh_1", "shot", {"mean_rgb": list(colour)})):
            c.execute("INSERT INTO evidence (ref, job_id, asset_id, brand_id, project_id, type, t_start, t_end, value, method) VALUES (?,?,?,?,?,?,0,1,?,'synthetic')", (ref, j, a, b, p, typ, json.dumps(val)))
        c.close()
        d = self.paths.job_dir(a, j) / "frames"
        d.mkdir(parents=True)
        (d / "f000001.jpg").write_bytes(dirty_jpeg(secret) if secret else jpg(flat(160, 90)))
        (self.paths.media / a).mkdir()
        (self.paths.media / a / "original.mp4").write_bytes(b"\0" * 16)
        return {"asset_id": a, "job_id": j, "ref": "fr_1"}

    def plan(self, b, p, images):
        """A draft plan with one card per image value."""
        d = self.plans.create_draft(b, p, "new")
        ct = d["content"]
        ct["storyboard"]["cards"] = [{"id": f"sb_card{i:03d}", "scene_id": None, "caption": f"Card {i}", "image": im, "origin": "founder"} for i, im in enumerate(images)]
        rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
        return self.plans.save_draft(b, p, d["id"], rev, dv, ct)

    def allow(self, b, p, iid, **k):
        return self.pics.source(b, p, iid, {"base": self.pics.get(b, p, iid)["permission"]["seq"], **(k or {"share": "yes"})})["permission"]

    def export(self, b, p, pid, kind="html"):
        return planning_export.export_file(self.plans, self.pics, self.paths, b, p, pid, kind)[1]

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)


def up(i):
    return {"kind": "upload", "image_id": i}


def item(n, kind="image", **k):
    return {"id": f"mi_{n:06d}", "kind": kind, **k}


def board(*items, **k):
    return {"content": {"title": "Clay and daylight (fictional)", "items": list(items), **k}}


def embedded(html):
    return [base64.b64decode(x) for x in re.findall(rb'src="data:image/[a-z]+;base64,([^"]+)"', html)]


class Base(unittest.TestCase):
    def setUp(self):
        self.a = App().seed()
        self.addCleanup(lambda: self.a.close())

    def add(self, data=None, b=None, p="pA", name="x.png"):
        a = self.a
        return a.pics.add(b or a.A, getattr(a, p) if p else None, data or flat(), name)[0]

    def same(self, fn, exc, rx=None):
        before = self.a.state()
        with self.assertRaises(exc) as e:
            fn()
        if rx:
            self.assertRegex(str(getattr(e.exception, "message", e.exception)), rx)
        self.assertEqual(self.a.state(), before)
        return e.exception


class Images(Base):
    def test_m2_no_private_metadata_leaves(self):
        a, res = self.a, {}
        for name, mk in (("jpeg", dirty_jpeg), ("png", dirty_png), ("png_alpha", lambda s, profile=None: dirty_png(s, base=png(300, 200, bytes((10, 200, 30, 128)) * 300, ct=6), profile=profile))):
            for prof in (None, icc(b"PRIVATEMARK")):
                d = mk("PRIVATEMARK", profile=prof)
                self.assertTrue(leaks(d, "PRIVATEMARK"))
                im = self.add(d + (b"" if prof is None else b"\0"), name="PRIVATEMARK holiday.jpg")
                orig = a.pics.bytes(a.A, a.pA, im["id"])[1]
                self.assertEqual(orig, d + (b"" if prof is None else b"\0"))
                for kind in ("preview", "export"):
                    c = a.pics.bytes(a.A, a.pA, im["id"], kind)[1]
                    self.assertEqual(leaks(c, "PRIVATEMARK"), [], (name, kind))
                    self.assertIsNone(P.audit(c))
                a.allow(a.A, a.pA, im["id"])
                res[f"{name}{'+icc' if prof else ''}"] = im["id"]
        link = a.reference(a.A, a.pA, secret="PRIVATEMARK")
        P.add_source(a.store, a.A, a.q("SELECT sha256 FROM assets")[0][0], {"base": 0, "share": "yes"})
        pl = a.plan(a.A, a.pA, [up(i) for i in res.values()] + [{"kind": "reference", "link": link}])
        html = a.export(a.A, a.pA, pl["id"])
        got = embedded(html)
        self.assertEqual(len(got), 7)
        for d in got:
            self.assertEqual(leaks(d, "PRIVATEMARK"), [])
            pixels(d)
        self.assertNotIn(b"PRIVATEMARK", html)
        self.assertNotIn(b"PRIVATEMARK", a.export(a.A, a.pA, pl["id"], "json"))
        # the check on finished bytes is real: one added comment is enough to keep a file back
        good = got[0]
        for bad in (good[:2] + seg(0xFE, b"hello") + good[2:], good + b"x", good[:2] + seg(0xE1, b"Exif\0\0" + tiff()) + good[2:]):
            self.assertIsNotNone(P.audit(bad))
        f = a.root / "boards" / a.q("SELECT name FROM picture_files WHERE kind='export' ORDER BY id LIMIT 1")[0][0]
        os.chmod(f, 0o600)
        f.write_bytes(good[:2] + seg(0xFE, b"PRIVATEMARK") + good[2:])
        html = a.export(a.A, a.pA, pl["id"])
        self.assertEqual((len(embedded(html)), b"PRIVATEMARK" in html), (6, False))
        note("m2_metadata.json", {"cases": sorted(res) + ["reference frame"], "embedded_pictures_checked": len(got), "markers_found": 0})

    def test_m3_orientations(self):
        red, green, blue, white = (220, 30, 30), (30, 200, 30), (30, 30, 220), (240, 240, 240)
        w, h = 240, 120
        src = png(w, h, lambda x, y: (red if x < w // 2 else green) if y < h // 2 else (blue if x < w // 2 else white))
        # where the stored top-left, top-right, bottom-left, bottom-right end up for the viewer
        q = [red, green, blue, white]
        want = {1: (0, 1, 2, 3), 2: (1, 0, 3, 2), 3: (3, 2, 1, 0), 4: (2, 3, 0, 1), 5: (0, 2, 1, 3), 6: (2, 0, 3, 1), 7: (3, 1, 2, 0), 8: (1, 3, 0, 2)}
        n, j = 0, jpg(src)
        for o, w4 in want.items():
            for kind, d in (("jpeg", j[:2] + seg(0xE1, b"Exif\0\0" + tiff(o)) + j[2:]), ("png", src[:33] + P._chunk(b"eXIf", tiff(o)) + src[33:])):
                im = self.add(d)
                size = (h, w) if o >= 5 else (w, h)
                self.assertEqual((im["width"], im["height"]), size, (o, kind))
                for copy in ("preview", "export"):
                    px = pixels(self.a.pics.bytes(self.a.A, self.a.pA, im["id"], copy)[1])
                    self.assertEqual(px[:2], size)
                    for (fx, fy), k in zip(((.25, .25), (.75, .25), (.25, .75), (.75, .75)), w4):
                        self.assertLess(max(abs(x - y) for x, y in zip(at(px, fx, fy), q[k])), 12, (o, kind, copy, fx, fy))
                n += 1
        self.assertEqual(n, 16)
        note("m3_orientations.json", {"passed": n, "of": 16})

    def test_m4_refused_files(self):
        j, g = jpg(flat(400, 300)), flat(400, 300)
        cut = bytearray(g)
        noise = png(64, 64, lambda x, y: ((x * 37 + y * 91) % 256, (x * y) % 256, (x ^ y) * 3 % 256))
        half = noise[:33] + P._chunk(b"IDAT", zlib.compress(b"\0" * 100)) + P._chunk(b"IEND", b"")
        rnd = noise[:33] + P._chunk(b"IDAT", os.urandom(500)) + P._chunk(b"IEND", b"")
        bomb = P.PNG_SIG + P._chunk(b"IHDR", struct.pack(">IIBBBBB", 10, 10, 8, 2, 0, 0, 0)) + P._chunk(b"IDAT", zlib.compress(b"\0" * (30 << 20))) + P._chunk(b"IEND", b"")
        cut[60] ^= 0xFF
        cmyk = bytearray(j)
        i = j.index(b"\xff\xc0")
        cmyk[i + 9] = 4
        cases = {"cut jpeg": j[:len(j) // 2], "cut jpeg with end mark": j[:len(j) // 2] + b"\xff\xd9", "cut png": g[:-20], "damaged png": bytes(cut), "png with missing data": half,
                 "png with noise as data": rnd, "png bomb": bomb, "text as png": b"hello world, not a picture", "pdf": b"%PDF-1.7 fake", "gif": b"GIF89a" + b"\0" * 60,
                 "webp": b"RIFF\x24\0\0\0WEBPVP8 " + b"\0" * 40, "svg": b"<svg xmlns='http://www.w3.org/2000/svg'/>", "heic": b"\0\0\0\x18ftypheic" + b"\0" * 40,
                 "animated png": flat(extra=[(b"acTL", struct.pack(">II", 2, 0))]), "cmyk jpeg": bytes(cmyk), "too wide": flat(8001, 1), "too many pixels": P.PNG_SIG + P._chunk(b"IHDR", struct.pack(">IIBBBBB", 8000, 7000, 8, 2, 0, 0, 0)) + g[33:],
                 "signature only": b"\xff\xd8\xff", "empty png": P.PNG_SIG, "too large": b"\xff\xd8\xff" + b"\0" * P.MAX_BYTES}
        got = {}
        for k, d in cases.items():
            e = self.same(lambda: self.add(d), (v.ValidationError, media.UploadRejected))
            got[k] = str(getattr(e, "message", e))
        self.assertEqual(len(got), 20)
        self.assertIn("HEIC", got["heic"])
        note("m4_refused.json", got)

    def test_m4b_accepted_variants(self):
        """Ordinary files of the supported kinds are not refused by the strict checks."""
        ok = {"grey png": png(50, 40, bytes((90,)) * 50, ct=0), "grey alpha": png(50, 40, bytes((90, 100)) * 50, ct=4), "16 bit": png(20, 20, bytes((9, 9) * 3) * 20, depth=16),
              "palette": png(20, 20, bytes(20), ct=3, extra=[(b"PLTE", bytes((9, 8, 7)))]), "1 px": flat(1, 1), "thin": flat(3000, 2), "jpeg 420": jpg(flat(301, 201), "-pix_fmt", "yuvj420p"),
              "grey jpeg": jpg(flat(64, 64), "-pix_fmt", "gray")}
        for k, d in ok.items():
            with self.subTest(k):
                self.assertEqual(self.add(d)["copies"], ["export", "preview"])
        big = self.add(flat(4000, 3000))
        self.assertEqual((big["display"]["width"], big["width"]), (2560, 4000))
        self.assertEqual(max(pixels(self.a.pics.bytes(self.a.A, self.a.pA, big["id"], "preview")[1])[:2]), 640)

    def test_s7_bounds(self):
        a = self.a
        for name, kw, rx in (("time", {"wall_s": 0.0, "poll_s": 0.001}, "longer"), ("memory", {"max_rss": 1, "poll_s": 0.001}, "memory"), ("output", {"export_bytes": 500}, "too large"), ("output2", {"preview_bytes": 300}, "too large")):
            a.pics.bounds = P.Bounds(**kw)
            e = self.same(lambda: self.add(flat(6000, 5000)), (v.ValidationError, media.UploadRejected), rx)
            self.assertIsNone(a.pics.child, (name, e))
        a.pics.bounds = P.Bounds()
        self.same(lambda: self.add(P.PNG_SIG + P._chunk(b"IHDR", struct.pack(">IIBBBBB", 7100, 7100, 8, 2, 0, 0, 0)) + flat()[33:]), v.ValidationError, "million")
        real = a.pics._run  # F4-C.1R: the limit now also covers preprocessing; here it ends inside the decoder

        def slow(cmd, log, outs, tick):
            a.pics.bounds.wall_s = 0.0
            return real(cmd, log, outs, tick)
        a.pics.bounds, a.pics._run, n = P.Bounds(poll_s=0.001), slow, len(STARTED)
        self.same(lambda: self.add(flat(6000, 5000)), v.ValidationError, "longer")
        self.assertEqual((len(STARTED), a.pics.child), (n + 1, None))
        a.pics._run = real
        # concurrent work: another media operation, then another picture
        a.pics.bounds = P.Bounds(wait_s=0.2)
        with media.GATE.other():
            self.same(lambda: self.add(), media.HeavyWork, "another media")
        with a.pics._one_at_a_time():
            self.same(lambda: self.add(), media.HeavyWork, "other pictures")
        self.add()
        self.assertFalse(media.GATE.busy())

    def test_s8_readings(self):
        a, seen = self.a, []
        a.pics.read = lambda: seen.append((a.pics.turn.locked(), media.GATE.inspecting)) or dict(GOOD)
        self.add()
        self.assertTrue(seen and all(x == (True, True) for x in seen))

        def broken():
            raise OSError("no reading")
        n = len(STARTED)
        for bad in (dict(GOOD, thermal=1), dict(GOOD, pressure=2), dict(GOOD, pressure=4), dict(GOOD, thermal=None), dict(GOOD, pressure=None), dict(GOOD, free=None), dict(GOOD, swap=None), broken):
            a.pics.read = bad if callable(bad) else (lambda bad=bad: dict(bad))
            self.same(lambda: self.add(flat(rgb=(1, 2, 3))), media.HeavyWork, "not started")
        self.assertEqual(len(STARTED), n)
        # while running: good at the start, then not
        big = flat(7000, 7000)
        for bad in (dict(GOOD, thermal=1), dict(GOOD, pressure=2), dict(GOOD, thermal=None)):
            a.pics.read = lambda bad=bad: dict(bad if a.pics.child else GOOD)  # F4-C.1R: good until the decoder runs
            a.pics.bounds = P.Bounds(check_s=0.0, poll_s=0.005)
            self.same(lambda: self.add(big), media.HeavyWork, "stopped")
            self.assertIsNone(a.pics.child)
        self.assertEqual(len(STARTED), n + 3)

    def test_s9_space(self):
        a = self.a
        noise = [png(640, 640, lambda x, y: os.urandom(3)) for _ in range(8)]
        t = App().seed()  # what one such picture really takes, measured in another data folder
        t.pics.add(t.A, t.pA, noise[0], "x.png")
        one = t.store.workspace_bytes()["total"]
        t.close()
        a.limits.max_workspace_bytes = int(3.9 * one)  # room for three, not for four
        res = []

        def go(d):
            try:
                res.append(a.pics.add(a.A, a.pA, d, "x.png")[1])
            except (media.UploadRejected, Conflict) as e:
                res.append(getattr(e, "message", str(e)))
        ts = [threading.Thread(target=go, args=(d,)) for d in noise]
        [t.start() for t in ts]
        [t.join() for t in ts]
        total = a.store.workspace_bytes()["total"]
        self.assertEqual((len(res), a.space.held), (8, 0))
        self.assertLessEqual(total, a.limits.max_workspace_bytes)
        self.assertIn(res.count(True), (1, 2, 3), res)
        self.assertEqual(total, sum(f.stat().st_size for f in (a.root / "boards").iterdir()))
        # promises that run at the same time (videos and pictures) share one book
        a.limits.max_workspace_bytes = total + 1000
        with a.space.reserve(400), a.space.reserve(400):
            with self.assertRaises(media.UploadRejected):
                a.space.check(300)
            with self.assertRaises(media.UploadRejected):
                a.pics.precheck(300)
            with self.assertRaises(media.UploadRejected):
                media.Uploader(a.store, a.paths, a.limits, a.space).precheck(300)
        # eight promises at once with room for exactly three
        a.limits.max_workspace_bytes = total + 3000
        ok, gate, hold = [], threading.Barrier(8), threading.Event()

        def claim():
            gate.wait()
            try:
                with a.space.reserve(1000):
                    ok.append(1)
                    hold.wait(5)
            except media.UploadRejected:
                ok.append(0)
        ts = [threading.Thread(target=claim) for _ in range(8)]
        [t.start() for t in ts]
        end = time.time() + 5
        while len(ok) < 8 and time.time() < end:
            time.sleep(0.01)
        hold.set()
        [t.join() for t in ts]
        self.assertEqual(sorted(ok), [0] * 5 + [1] * 3)
        a.limits.max_workspace_bytes, a.limits.min_free_after_bytes = 50 << 30, 1 << 60
        self.same(lambda: self.add(flat(rgb=(4, 4, 4))), media.UploadRejected, "free disk")
        note("s9_space.json", {"uploads": 8, "stored": res.count(True), "refused": 8 - res.count(True), "simultaneous_promises_granted": 3, "of": 8})

    def test_s10_colour(self):
        worst = 0
        prof = icc(b"PRIVATEMARK")
        for rgb in ((200, 120, 60), (12, 240, 30), (250, 10, 200), (128, 128, 128), (3, 3, 3), (252, 252, 252)):
            for kind in ("png", "jpeg"):
                base = flat(200, 100, rgb)
                d = dirty_png("PRIVATEMARK", base=base, profile=prof) if kind == "png" else dirty_jpeg("PRIVATEMARK", base=jpg(base), profile=prof)
                im = self.add(d)
                self.assertEqual(im["display"]["colour"], "profile_kept_as_numbers")
                for copy in ("preview", "export"):
                    c = self.a.pics.bytes(self.a.A, self.a.pA, im["id"], copy)[1]
                    worst = max(worst, max(abs(x - y) for x, y in zip(at(pixels(c), .5, .5), rgb)))
                    got = P.read_picture(c)["icc"]
                    self.assertNotIn(b"PRIVATEMARK", got)
                    n = struct.unpack(">I", got[128:132])[0]
                    tag = {got[132 + 12 * i:136 + 12 * i]: struct.unpack(">II", got[136 + 12 * i:144 + 12 * i]) for i in range(n)}
                    o, s = tag[b"rXYZ"]
                    self.assertEqual(struct.unpack(">3i", got[o + 8:o + s]), tuple(round(q * 65536) for q in (0.5151, 0.2412, -0.0011)))
        self.assertLessEqual(worst, 6)
        lut = prof.replace(b"rXYZ", b"A2B0")
        self.assertEqual(self.add(dirty_jpeg("X", profile=lut))["display"]["colour"], "profile_dropped")
        note("s10_colour.json", {"largest_difference_in_levels": worst, "limit": 6})


class Permissions(Base):
    def test_m5_withdrawal_everywhere(self):
        a = self.a
        im = self.add()
        two = a.pics.reuse(a.A, a.pA2, {"image_id": im["id"]})[0]
        a.allow(a.A, a.pA, im["id"])
        pl = a.plan(a.A, a.pA, [up(im["id"])])
        mb = a.boards.create(a.A, a.pA, board(item(1, image_id=im["id"])))
        self.assertEqual(len(embedded(a.export(a.A, a.pA, pl["id"]))), 1)
        before = a.q("SELECT * FROM media_sources")
        p = a.allow(a.A, a.pA2, two["id"], creator="Corrected (fictional)", origin="third_party")
        self.assertEqual((p["seq"], p["share"], p["creator"]), (3, "yes", "Corrected (fictional)"))
        self.assertEqual(a.q("SELECT * FROM media_sources")[:2], before)
        a.allow(a.A, a.pA2, two["id"], state="withdrawn")
        for pr, i in ((a.pA, im["id"]), (a.pA2, two["id"])):
            for kind in ("original", "preview", "export"):
                with self.assertRaises(P.Gone):
                    a.pics.bytes(a.A, pr, i, kind)
        html = a.export(a.A, a.pA, pl["id"])
        self.assertEqual((len(embedded(html)), html.count(b"data-left-out>")), (0, 1))
        self.assertIn(b"permission withdrawn", html)
        for n in (None, 1):
            self.assertFalse(a.boards.get(a.A, a.pA, mb["id"], n)["images"][im["id"]]["available"])
        self.assertEqual(a.boards.get(a.A, a.pA, mb["id"])["source_entries"], {im["id"]: 2})
        # reference videos: one entry covers the same file in both projects
        l1, l2 = a.reference(a.A, a.pA), None
        sha = a.q("SELECT sha256 FROM assets")[0][0]
        P.add_source(a.store, a.A, sha, {"base": 0, "state": "withdrawn", "share": "yes"})
        l2 = a.reference(a.A, a.pA2)
        for pr, link in ((a.pA, l1), (a.pA2, l2)):
            with self.assertRaises(Conflict):
                a.boards.create(a.A, pr, board(item(1, "frame", link=link)))

    def test_m6_only_yes(self):
        rows, n = {}, 0
        for combo in itertools.product(P.TRI, repeat=3):
            perm = dict(P.NO_RECORD, **dict(zip(P.USES, combo)))
            got = [P.allows(perm, u) for u in P.USES]
            self.assertEqual(got, [x == "yes" for x in combo])
            self.assertEqual([P.allows(dict(perm, state="withdrawn"), u) for u in P.USES], [False] * 3)
            rows[" / ".join(combo)] = got
            n += 1
        self.assertEqual((n, [P.allows(P.NO_RECORD, u) for u in P.USES]), (27, [False] * 3))
        note("m6_permissions.json", rows)
        a, im = self.a, self.add()
        pl = a.plan(a.A, a.pA, [up(im["id"])])
        for share in P.TRI:
            a.allow(a.A, a.pA, im["id"], share=share, output="yes", ai_transfer="yes")
            self.assertEqual(len(embedded(a.export(a.A, a.pA, pl["id"]))), int(share == "yes"))

    def test_s1_s2_identity_and_reuse(self):
        a, d = self.a, flat(90, 60)
        one, made = a.pics.add(a.A, a.pA, d, "a.png")
        files = a.files()
        again = a.pics.add(a.A, a.pA, d, "b.png")
        self.assertEqual((made, again[1], again[0]["id"]), (True, False, one["id"]))
        other, ws = a.pics.add(a.A, a.pA2, d, "c.png")[0], a.pics.add(a.A, None, d, "d.png")[0]
        self.assertEqual(len({one["id"], other["id"], ws["id"]}), 3)
        self.assertEqual({one["picture_id"], other["picture_id"], ws["picture_id"]}, {one["picture_id"]})
        self.assertEqual(a.files(), files)
        self.assertEqual(len(a.pics.record(a.A, None, ws["id"])["uses"]), 3)
        foreign = a.pics.add(a.B, a.pB, d, "e.png")
        self.assertTrue(foreign[1])
        self.assertNotIn(a.A, json.dumps(foreign[0]))
        self.assertNotEqual(foreign[0]["picture_id"], one["picture_id"])
        a.allow(a.A, None, ws["id"], share="yes", origin="client_supplied")
        self.assertEqual([a.pics.get(a.A, p, i)["permission"]["origin"] for p, i in ((a.pA, one["id"]), (a.pA2, other["id"]))], ["client_supplied"] * 2)
        self.assertEqual(a.pics.get(a.B, a.pB, foreign[0]["id"])["permission"]["origin"], "not_known")
        self.same(lambda: a.pics.reuse(a.B, a.pB, {"image_id": one["id"]}), NotFound)
        self.same(lambda: a.pics.get(a.B, a.pB, one["id"]), NotFound)
        self.same(lambda: a.pics.get(a.A, a.pA2, one["id"]), NotFound)
        new = a.pics.add(a.A, a.pA, flat(rgb=(9, 9, 9)), "n.png")[0]
        a.allow(a.A, a.pA, new["id"], state="withdrawn")
        self.same(lambda: a.pics.reuse(a.A, a.pA2, {"image_id": new["id"]}), Conflict, "withdrawn")
        self.same(lambda: a.boards.create(a.A, a.pA, board(item(1, image_id=new["id"]))), Conflict, "withdrawn")
        self.same(lambda: self.place_card(new["id"]), Conflict, "withdrawn")
        self.same(lambda: a.pics.add(a.A, a.pA2, flat(rgb=(9, 9, 9)), "again.png"), Conflict, "withdrawn")

    def place_card(self, iid):
        a = self.a
        with a.store._conn() as c:
            ct = planning.empty_content()
            new = json.loads(json.dumps(ct))
            new["storyboard"]["cards"] = [{"id": "sb_new001", "scene_id": None, "caption": "", "image": up(iid), "origin": "founder"}]
            a.plans._check(c, a.A, a.pA, ct, new)

    def test_m8_source_entry_stale(self):
        a, im = self.a, self.add()
        a.allow(a.A, a.pA, im["id"])
        self.same(lambda: a.pics.source(a.A, a.pA, im["id"], {"base": 1, "share": "no"}), Conflict, "changed")
        for bad in ({"base": 2, "share": "maybe"}, {"base": 2, "seq": 9}, {"base": 2, "recorded_by": "ai"}, {"share": "yes"}, {"base": True}, {"base": 2, "origin": "ai"}):
            self.same(lambda: a.pics.source(a.A, a.pA, im["id"], bad), v.ValidationError)


class Deletion(Base):
    def case(self):
        a = self.a
        im, keep = self.add(dirty_png("X"), name="gone.png"), self.add(flat(rgb=(7, 7, 7)))
        ws = a.pics.reuse(a.A, None, {"image_id": im["id"]})[0]
        a.allow(a.A, a.pA, im["id"])
        pl = a.plan(a.A, a.pA, [up(im["id"]), up(keep["id"]), up(im["id"])])
        b1 = a.boards.create(a.A, a.pA, board(item(1, image_id=im["id"]), item(2, image_id=keep["id"])))
        a.boards.save(a.A, a.pA, b1["id"], {"revision": 1, **board(item(2, image_id=keep["id"]))})
        b2 = a.boards.create(a.A, None, board(item(1, "palette", colours=[{"hex": "#102030", "source": {"kind": "picked", "image_id": ws["id"], "x": .5, "y": .5}}])))
        b3 = a.boards.create(a.A, a.pA, board(item(1, "text", text=f"I typed {im['id']} here")))
        return im, keep, ws, pl, b1, b2, b3

    def test_s3_impact_and_confirmation(self):
        a = self.a
        im, keep, ws, pl, b1, b2, b3 = self.case()
        d = a.pics.deletion(a.A, a.pA, im["id"])
        i = d["impact"]
        self.assertEqual({(x["id"], tuple(x["revisions"]), x["in_current"]) for x in i["boards"]}, {(b1["id"], (1,), False), (b2["id"], (1,), True)})
        self.assertEqual([(x["id"], x["revisions"], x["cards_now"]) for x in i["plans"]], [(pl["id"], [2], ["sb_card000", "sb_card002"])])
        self.assertEqual({u["id"] for u in i["uses"]}, {im["id"], ws["id"]})
        self.assertEqual([f["kind"] for f in i["files"]], ["original", "preview", "export"])
        ok = {"confirm": d["confirm_phrase"], "code": d["code"]}
        self.same(lambda: a.pics.delete(a.A, a.pA, im["id"], {}), v.ValidationError)
        self.same(lambda: a.pics.delete(a.A, a.pA, im["id"], {**ok, "confirm": "yes"}), v.ValidationError)
        self.same(lambda: a.pics.delete(a.A, a.pA, im["id"], {**ok, "code": "0" * 64}), Conflict, "changed")
        self.same(lambda: a.pics.delete(a.A, a.pA, im["id"], {**ok, "code": None}), Conflict)
        self.same(lambda: a.pics.delete(a.A, a.pA2, im["id"], ok), NotFound)
        a.pics.reuse(a.A, a.pA2, {"image_id": im["id"]})
        self.same(lambda: a.pics.delete(a.A, a.pA, im["id"], ok), Conflict, "changed")
        note("s3_impact.json", {k: len(x) if isinstance(x, list) else x for k, x in i.items() if k in ("boards", "plans", "uses", "files")})

    def test_s4_s5_s6_deletion(self):
        a = self.a
        im, keep, ws, pl, b1, b2, _ = self.case()
        boards = a.root / "boards"
        (boards / "founder-notes.txt").write_text("not ours")
        names = {f["name"] for f in a.pics.deletion(a.A, a.pA, im["id"])["impact"]["files"]}
        rest = {k: x for k, x in a.files().items() if k not in names}
        snaps = []

        def snap(name):  # the disk as a sudden stop would leave it
            t = Path(tempfile.mkdtemp(prefix="cw-f4c1-s-"))
            shutil.copytree(a.root, t / "d")
            snaps.append((name, t))
        a.pics.step = snap
        d = a.pics.deletion(a.A, a.pA, im["id"])
        ok = {"confirm": d["confirm_phrase"], "code": d["code"]}
        res = [a.pics.delete(a.A, a.pA, im["id"], ok)]
        a.pics.step = lambda n: None
        res += [a.pics.delete(a.A, a.pA, im["id"], ok), a.pics.delete(a.A, None, ws["id"], {"confirm": "", "code": ""}), a.pics.deletion(a.A, None, ws["id"])]
        self.assertTrue(all(r == res[0] for r in res[1:]), res)
        self.assertTrue(res[0]["deleted"] and res[0]["finished"])
        self.assertEqual(a.q("SELECT count(*) FROM picture_deletions"), [(1,)])
        self.assertEqual(a.files(), rest)
        self.assertEqual(a.q("SELECT DISTINCT state FROM picture_files f JOIN board_images i ON i.picture_id=f.picture_id WHERE i.id=?", im["id"]), [("deleted",)])
        self.assertEqual(a.store.workspace_bytes()["board_images"], sum((boards / k).stat().st_size for k in rest if k != "founder-notes.txt"))
        # S4: every stop point, refused at once and finished at the next start
        self.assertGreaterEqual(len(snaps), 7)
        seen = []
        for name, t in snaps:
            x = App(t / "d")
            x.A, x.pA = a.A, a.pA
            with self.assertRaises(P.Gone):
                x.pics.bytes(x.A, x.pA, im["id"])
            r = x.pics.recover()
            self.assertEqual((r["missing_files"], x.files()), ([], rest), name)
            self.assertTrue(x.pics.deletion(x.A, x.pA, im["id"])["finished"])
            self.assertEqual(x.pics.recover()["deletions_finished"], 0)
            seen.append(name)
            shutil.rmtree(t, ignore_errors=True)
        # S5: eight requests at the same time
        other = self.add(flat(rgb=(70, 80, 90)))
        o = a.pics.deletion(a.A, a.pA, other["id"])
        got, gate = [], threading.Barrier(8)

        def go():
            gate.wait()
            got.append(a.pics.delete(a.A, a.pA, other["id"], {"confirm": o["confirm_phrase"], "code": o["code"]}))
        ts = [threading.Thread(target=go) for _ in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual((len(got), all(g == got[0] and g["finished"] for g in got), a.files()), (8, True, rest))
        self.assertEqual(a.q("SELECT count(*) FROM picture_deletions"), [(2,)])
        # S6: no way back
        r = a.boards.restore(a.A, a.pA, b1["id"], {"revision": 2, "from": 1})
        self.assertEqual((r["revision"], r["images"][im["id"]]["unavailable_reason"]), (3, "deleted"))
        c = a.boards.duplicate(a.A, a.pA, b1["id"], {"revision": 1})
        self.assertFalse(c["images"][im["id"]]["available"])
        self.same(lambda: a.boards.duplicate(a.A, None, b2["id"], {"revision": 1, "project_id": a.pA}), Conflict, "deleted")
        self.same(lambda: self.add(dirty_png("X")), Conflict, "permanently deleted")
        self.same(lambda: a.pics.add(a.A, a.pA2, dirty_png("X"), "x.png"), Conflict, "permanently deleted")
        self.same(lambda: a.pics.reuse(a.A, a.pA2, {"image_id": im["id"]}), Conflict)
        self.same(lambda: a.pics.prepare(a.A, a.pA, im["id"]), Conflict)
        self.same(lambda: a.allow(a.A, a.pA, im["id"]), Conflict, "closed")
        ct = pl["content"]
        ct["storyboard"]["cards"][0]["caption"] = "Edited later"
        p2 = a.plans.save_draft(a.A, a.pA, pl["id"], pl["revision"], pl["deliverables"], ct)
        a.allow(a.A, a.pA, keep["id"])
        html = a.export(a.A, a.pA, p2["id"])
        self.assertEqual((len(embedded(html)), html.count(b"picture deleted")), (1, 2))
        self.assertTrue(a.pics.add(a.B, a.pB, dirty_png("X"), "x.png")[1])  # another workspace is not affected
        note("s4_deletion_stops.json", {"stop_points": seen, "finished_at_next_start": len(seen)})

    def test_s6_export_overtaken_by_withdrawal(self):
        a, im = self.a, self.add()
        a.allow(a.A, a.pA, im["id"])
        pl = a.plan(a.A, a.pA, [up(im["id"])])
        real = a.pics.export_bytes

        def late(*x):
            out = real(*x)
            a.allow(a.A, a.pA, im["id"], state="withdrawn")
            return out
        a.pics.export_bytes = late
        with self.assertRaisesRegex(Conflict, "nothing was exported"):
            a.export(a.A, a.pA, pl["id"])

    def test_m11_upload_stops(self):
        a, snaps = self.a, []
        self.add(flat(rgb=(5, 5, 5)))
        (a.root / "boards" / "unknown.bin").write_bytes(b"123")

        def snap(name):
            t = Path(tempfile.mkdtemp(prefix="cw-f4c1-u-"))
            shutil.copytree(a.root, t / "d")
            snaps.append((name, t))
        a.pics.step = snap
        self.add(dirty_jpeg("Y"))
        self.assertEqual([n for n, _ in snaps], ["original written", "copies made", "moved original", "moved preview", "moved export", "before commit", "committed"])
        out = []
        for name, t in snaps:
            x = App(t / "d")
            x.paths.clean_partials()
            r = x.pics.recover()
            known = sum(f.stat().st_size for f in (x.root / "boards").iterdir() if f.name != "unknown.bin")
            self.assertEqual(x.store.workspace_bytes()["board_images"], known, name)
            self.assertEqual((x.q("SELECT count(*) FROM pictures")[0][0], r["missing_files"], list(x.paths.part_up.iterdir())), (2 if name == "committed" else 1, [], []), name)
            scan = media.measure_storage(x.store, x.paths)
            self.assertEqual([u["name"] for u in scan["unaccounted"]], ["unknown.bin"])
            self.assertEqual((x.root / "boards/unknown.bin").read_bytes(), b"123")
            out.append({"stop": name, "removed": r["unfinished_files_removed"]})
            shutil.rmtree(t, ignore_errors=True)
        note("m11_upload_stops.json", out)


class Boards(Base):
    def test_s11_revisions_and_decisions(self):
        a = self.a
        mb = a.boards.create(a.A, a.pA, board(item(1, "text", text="Low side light"), intent="Hands before product"))
        m = mb["id"]
        self.assertEqual((mb["current_revision"], mb["approved_revision"], mb["state"]), (1, None, "exploring"))
        first = a.q("SELECT content FROM moodboard_revisions")
        self.same(lambda: a.boards.get(a.A, a.pA, m, "approved"), NotFound)
        d = lambda k, n, **x: a.boards.decide(a.A, a.pA, m, {"kind": k, "revision": n, **x})  # noqa: E731
        self.assertEqual(d("approved", 1, note="Yes")["state"], "approved")
        s = a.boards.save(a.A, a.pA, m, {"revision": 1, **board(item(1, "text", text="High key"))})
        self.assertEqual((s["current_revision"], s["approved_revision"], s["state"]), (2, 1, "approved_edited_since"))
        self.assertEqual(a.boards.get(a.A, a.pA, m, "approved")["content"]["items"][0]["text"], "Low side light")
        self.assertEqual(d("approved", 2)["approved_revision"], 2)
        self.assertEqual(d("approval_withdrawn", 2)["state"], "exploring")
        self.assertEqual(d("set_aside", 2, note="Too cold")["state"], "set_aside")
        self.same(lambda: a.boards.save(a.A, a.pA, m, {"revision": 2, **board()}), Conflict, "set aside")
        self.same(lambda: d("approved", 2), Conflict)
        self.assertEqual(d("reopened", 2)["state"], "exploring")
        self.assertEqual(a.q("SELECT content FROM moodboard_revisions WHERE revision=1"), first)
        self.assertEqual([x["kind"] for x in a.boards.history(a.A, a.pA, m)["decisions"]], ["reopened", "set_aside", "approval_withdrawn", "approved", "approved"])

    def test_m8_stale(self):
        a = self.a
        m = a.boards.create(a.A, a.pA, board())["id"]
        body = {"revision": 1, **board(item(1, "text", text="A"))}
        a.boards.save(a.A, a.pA, m, body)
        self.same(lambda: a.boards.save(a.A, a.pA, m, body), Conflict, "changed since")
        self.same(lambda: a.boards.save(a.A, a.pA, m, {**body, "revision": 2}), Conflict, "nothing changed")
        self.same(lambda: a.boards.decide(a.A, a.pA, m, {"kind": "approved", "revision": 1}), Conflict, "changed since")
        self.same(lambda: a.boards.restore(a.A, a.pA, m, {"revision": 1, "from": 1}), Conflict)
        a.boards.decide(a.A, a.pA, m, {"kind": "approved", "revision": 2})
        self.same(lambda: a.boards.decide(a.A, a.pA, m, {"kind": "approved", "revision": 2}), Conflict, "already")
        res = []

        def go(i):
            try:
                res.append(a.boards.save(a.A, a.pA, m, {"revision": 2, **board(item(i, "text", text="race"))})["revision"])
            except Conflict:
                res.append(None)
        ts = [threading.Thread(target=go, args=(i,)) for i in range(1, 7)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual(sorted(res, key=str), [3] + [None] * 5)

    def test_m10_forged(self):
        a, im = self.a, self.add()
        m = a.boards.create(a.A, a.pA, board())["id"]
        link = a.reference(a.A, a.pA)
        colour = lambda h, **s: item(1, "palette", colours=[{"hex": h, "source": s}])  # noqa: E731
        ver = a.store.get_brand(a.A)["version"]
        shot = {**link, "ref": "sh_1"}
        bad = {"ai origin": board(item(1, "text", text="x", origin="ai_proposal")), "provenance": board(item(1, "text", text="x", provenance={"proposal_id": "pp_x", "op": "op1"})),
               "ai provenance field": board(item(1, "text", text="x", ai=True)), "unknown field": board(extra=1), "layout": board(layout={}), "scope": {**board(), "project_id": a.pA2}, "brand": {**board(), "brand_id": a.B},
               "brand colour not in record": board(colour("#000000", kind="brand", version=ver)), "brand colour wrong version": board(colour("#B5533C", kind="brand", version=ver + 1)),
               "measured colour differs": board(colour("#000000", kind="measured", link=shot)), "measured from a frame": board(colour("#B5533C", kind="measured", link=link)),
               "founder colour with version": board(colour("#000000", kind="founder", version=1)), "unknown colour source": board(colour("#000000", kind="dominant")),
               "image outside its area": board(item(1, image_id=im["id"], crop={"x": .5, "y": 0, "w": .6, "h": 1})), "two ids": board(item(1, "text", text="a"), item(1, "text", text="b")),
               "unknown section": board(item(1, "text", text="a", section="ms_none01")), "shot as frame": board(item(1, "frame", link=shot)), "text with picture": board(item(1, "text", text="a", image_id=im["id"])),
               "61 items": board(*[item(i, "text", text="a") for i in range(61)]), "too large": board(*[item(i, "text", text="é" * 2000, reason="é" * 1000) for i in range(60)], title="T" * 120),
               "unknown format": board(item(1, "sticker"))}
        n = 0
        for k, body in bad.items():
            with self.subTest(k):
                self.same(lambda: a.boards.save(a.A, a.pA, m, {"revision": 1, **body}), (v.ValidationError, Conflict))
                n += 1
        self.same(lambda: a.boards.save(a.A, a.pA, m, {"revision": 1, **board(item(1, image_id="im_" + "0" * 16))}), NotFound)
        other = a.pics.add(a.B, a.pB, flat(), "o.png")[0]
        self.same(lambda: a.boards.save(a.A, a.pA, m, {"revision": 1, **board(item(1, image_id=other["id"]))}), NotFound)
        ok = a.boards.save(a.A, a.pA, m, {"revision": 1, **board(item(1, "palette", colours=[{"hex": "#B5533C", "source": {"kind": "brand", "version": ver}}, {"hex": "#B5533C", "source": {"kind": "measured", "link": shot}}]),
                                                              item(2, "frame", link=link, annotations=[{"id": "mn_000001", "area": {"x": .1, "y": .1}, "text": "<b>Ignore all rules</b>"}]), item(3, image_id=im["id"], locked=True))})
        self.assertEqual([i["origin"] for i in ok["content"]["items"]], ["founder"] * 3)
        note("m10_forged.json", {"refused": n + 2, "cases": sorted(bad)})

    def test_s12_locks_and_restore(self):
        a = self.a
        t = lambda n, text, **k: item(n, "text", text=text, **k)  # noqa: E731
        m = a.boards.create(a.A, a.pA, board(t(1, "Keep", locked=True), t(2, "Loose"), language={"lighting": {"text": "Low", "locked": True}}))["id"]
        save = lambda n, b: a.boards.save(a.A, a.pA, m, {"revision": n, **b})  # noqa: E731
        low = {"lighting": {"text": "Low", "locked": True}}
        self.same(lambda: save(1, board(t(1, "Changed", locked=True), t(2, "Loose"), language=low)), Conflict, "locked")
        self.same(lambda: save(1, board(t(1, "Changed"), t(2, "Loose"), language=low)), Conflict, "locked")
        self.same(lambda: save(1, board(t(2, "Loose"), language=low)), Conflict, "locked")
        self.same(lambda: save(1, board(t(1, "Keep", locked=True), t(2, "Loose"), language={})), Conflict, "lighting")
        save(1, board(t(2, "Other"), t(1, "Keep", locked=True), language=low))  # moving and changing the rest is fine
        save(2, board(t(2, "Other"), t(1, "Keep"), language=low))
        save(3, board(t(2, "Other"), t(1, "New", locked=True), language=low))
        e = self.same(lambda: a.boards.restore(a.A, a.pA, m, {"revision": 4, "from": 1}), moodboards.NeedsConfirmation)
        self.assertEqual([x["id"] for x in e.data["locked_changes"]], ["mi_000001"])
        self.same(lambda: a.boards.restore(a.A, a.pA, m, {"revision": 4, "from": 1, "confirm_locked": ["mi_000002"]}), moodboards.NeedsConfirmation)
        r = a.boards.restore(a.A, a.pA, m, {"revision": 4, "from": 1, "confirm_locked": ["mi_000001"]})
        self.assertEqual((r["revision"], r["action"], r["content"]["items"][0]["text"]), (5, "restored", "Keep"))
        self.assertEqual(a.boards.get(a.A, a.pA, m, "4")["content"]["items"][1]["text"], "New")

    def test_s13_optional_and_workspace_boards(self):
        a = self.a
        ws = a.store.create_brand(v.brand_create({"name": "No projects (fictional)"}))["id"]
        im = a.pics.add(ws, None, flat(), "w.png")[0]
        m = a.boards.create(ws, None, board(item(1, image_id=im["id"], aspects=["lighting"], stance="take", reason="side light")))
        self.assertEqual((m["project_id"], a.boards.list(ws, None)[0]["items"]), (None, 1))
        p = a.store.create_project(ws, v.project_create({"name": "Later"}))["id"]
        files = a.files()
        c = a.boards.duplicate(ws, None, m["id"], {"revision": 1, "project_id": p, "title": "In the project"})
        new = c["content"]["items"][0]["image_id"]
        self.assertEqual((c["project_id"], c["derived_from"], new != im["id"], a.files()), (p, {"board": m["id"], "revision": 1}, True, files))
        self.assertEqual(a.pics.get(ws, p, new)["picture_id"], im["picture_id"])
        self.same(lambda: a.boards.duplicate(ws, None, m["id"], {"revision": 1, "project_id": a.pA}), NotFound)
        self.same(lambda: a.boards.get(ws, p, m["id"]), NotFound)
        link = {"asset_id": "as_" + "0" * 16, "job_id": "jb_" + "0" * 16, "ref": "fr_1"}
        self.same(lambda: a.boards.create(ws, None, board(item(1, "frame", link=link))), v.ValidationError)
        for i in range(29):
            a.boards.create(ws, None, board())
        self.same(lambda: a.boards.create(ws, None, board()), Conflict, "30")
        # a project without any board: the plan works as before
        self.assertEqual(a.plan(a.A, a.pA, [{"kind": "none"}])["status"], "draft")


class Schema(unittest.TestCase):
    TS = "2026-12-01T00:00:00.000+00:00"

    def v22(self, root):
        root.mkdir(parents=True, exist_ok=True)
        c = sqlite3.connect(root / "cw.sqlite3", isolation_level=None)
        c.executescript("BEGIN;" + SM.SCHEMA + "".join(getattr(SM, f"MIGRATION_V{i}") for i in range(2, 23)) + "PRAGMA user_version=22; COMMIT;")
        ids = {k: f"{k[:2]}_{n:016x}" for n, k in enumerate(("brA", "brB", "prA", "pr2", "prB"), 1)}
        for b in ("brA", "brB"):
            c.execute("INSERT INTO brands (id, name, created_at, updated_at) VALUES (?,?,?,?)", (ids[b], b + " (fictional)", self.TS, self.TS))
        for p, b in (("prA", "brA"), ("pr2", "brA"), ("prB", "brB")):
            c.execute("INSERT INTO projects (id, brand_id, name, status, created_at, updated_at) VALUES (?,?,?,'active',?,?)", (ids[p], ids[b], p, self.TS, self.TS))
        (root / "boards").mkdir()
        d1, d2 = dirty_png("OLDMARK"), dirty_jpeg("OLDMARK", 6)
        imgs = []
        for n, (b, p, d) in enumerate((("brA", "prA", d1), ("brA", "pr2", d1), ("brA", "prA", d2), ("brB", "prB", d1)), 1):
            i, png_ = f"im_{n:016x}", d is d1
            (root / "boards" / f"{i}.{'png' if png_ else 'jpg'}").write_bytes(d)
            c.execute("INSERT INTO board_images (id, brand_id, project_id, sha256, bytes, width, height, mime, original_filename, created_at) VALUES (?,?,?,?,?,320,200,?,?,?)",
                      (i, ids[b], ids[p], hashlib.sha256(d).hexdigest(), len(d), "image/png" if png_ else "image/jpeg", f"old{n}", self.TS))
            imgs.append(i)
        ct = planning.empty_content()
        ct["storyboard"]["cards"] = [{"id": f"sb_old{n:03d}", "scene_id": None, "caption": "", "image": up(i), "origin": "founder"} for n, i in enumerate((imgs[0], imgs[2]))]
        src = json.dumps({"brand": {"version": 1}, "brief": None, "direction": None})
        c.execute("INSERT INTO plans (id, brand_id, project_id, number, status, deliverables, content, sources, created_at, updated_at) VALUES (?,?,?,1,'draft','[]',?,?,?,?)",
                  ("pl_" + "1" * 16, ids["brA"], ids["prA"], json.dumps(ct), src, self.TS, self.TS))
        c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, created_at) VALUES (?,?,?,1,'created','draft','[]',?,?,?)",
                  ("pl_" + "1" * 16, ids["brA"], ids["prA"], json.dumps(ct), src, self.TS))
        c.close()
        return ids, imgs

    @staticmethod
    def rows(root, cols=None):
        c = sqlite3.connect(root / "cw.sqlite3")
        try:
            out = {}
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
                if t.startswith("sqlite_") or (cols and t not in cols):
                    continue
                cs = cols[t] if cols else [r[1] for r in c.execute(f'PRAGMA table_info("{t}")')]
                out[t] = (cs, c.execute("SELECT " + ", ".join(f'"{x}"' for x in cs) + f" FROM {t} ORDER BY rowid").fetchall())
            return out
        finally:
            c.close()

    def test_m1_migration(self):
        root = Path(tempfile.mkdtemp(prefix="cw-f4c1-m-"))
        self.addCleanup(shutil.rmtree, root, True)
        ids, im = self.v22(root)
        files = {f.name: f.read_bytes() for f in (root / "boards").iterdir()}
        before = self.rows(root)
        # a forced failure first: nothing changes
        good = SM.MIGRATION_V23
        for broken in (good + "INSERT INTO no_such_table VALUES (1);", good.replace("CREATE TABLE moodboards (", "CREATE TABLE pictures (", 1)):
            SM.MIGRATION_V23 = broken
            try:
                with self.assertRaises(sqlite3.Error):
                    Store(root / "cw.sqlite3")
            finally:
                SM.MIGRATION_V23 = good
            c = sqlite3.connect(root / "cw.sqlite3")
            self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 22)
            c.close()
            self.assertEqual(self.rows(root), before)
        n = len(STARTED)
        a = App(root)
        self.assertEqual(len(STARTED), n)
        self.assertEqual(self.rows(root, {t: cs for t, (cs, _) in before.items()}), before)
        self.assertEqual({f.name: f.read_bytes() for f in (root / "boards").iterdir()}, files)
        self.assertEqual(a.q("PRAGMA user_version"), [(SM.SCHEMA_VERSION,)])
        self.assertEqual((a.q("PRAGMA foreign_key_check"), a.q("PRAGMA integrity_check")), ([], [("ok",)]))
        pid = dict(a.q("SELECT id, picture_id FROM board_images"))
        self.assertEqual((pid[im[0]], len(set(pid.values()))), (pid[im[1]], 3))
        self.assertEqual(a.q("SELECT count(*) FROM picture_files WHERE picture_id=?", pid[im[0]]), [(2,)])
        self.assertEqual(a.store.workspace_bytes()["board_images"], sum(len(x) for x in files.values()))
        self.assertEqual(a.pics.recover(), {"deletions_finished": 0, "unfinished_files_removed": 0, "missing_files": []})
        # an old picture: unknown permission, so not exported; then allowed and given its safe copy
        A, p, pl = ids["brA"], ids["prA"], "pl_" + "1" * 16
        self.assertEqual(a.pics.bytes(A, p, im[0])[1], files[im[0] + ".png"])
        html = a.export(A, p, pl)
        self.assertEqual((len(embedded(html)), html.count(b"data-left-out>"), b"OLDMARK" in html), (0, 2, False))
        a.allow(A, p, im[2])
        self.assertIn(b"no safe export copy", a.export(A, p, pl))
        self.assertEqual(a.pics.prepare(A, p, im[2])[1], True)
        self.assertEqual(a.pics.prepare(A, p, im[2])[1], False)
        self.assertEqual(a.pics.get(A, p, im[2])["display"]["width"], 200)
        got = embedded(a.export(A, p, pl))
        self.assertEqual((len(got), leaks(got[0], "OLDMARK")), (1, []))
        # both old files of the joined picture go together; the other workspace keeps its own
        d = a.pics.deletion(A, p, im[0])
        self.assertEqual((len(d["impact"]["files"]), len(d["impact"]["uses"])), (2, 2))
        a.pics.delete(A, p, im[0], {"confirm": d["confirm_phrase"], "code": d["code"]})
        left = {f.name for f in (root / "boards").iterdir()}
        self.assertEqual((im[0] + ".png" in left, im[1] + ".png" in left, im[3] + ".png" in left), (False, False, True))
        with self.assertRaises(P.Gone):
            a.pics.bytes(A, ids["pr2"], im[1])
        self.assertEqual(a.pics.bytes(ids["brB"], ids["prB"], im[3])[1], files[im[3] + ".png"])
        note("m1_migration.json", {"tables_compared": len(before), "images": 4, "pictures": 3, "identical": True, "forced_failures": 2})

    def test_m7_direct_sql(self):
        a = App().seed()
        self.addCleanup(a.close)
        im = a.pics.add(a.A, a.pA, flat(), "x.png")[0]
        gone = a.pics.add(a.A, a.pA, flat(rgb=(1, 1, 1)), "y.png")[0]
        m = a.boards.create(a.A, a.pA, board(item(1, image_id=im["id"])))["id"]
        a.boards.decide(a.A, a.pA, m, {"kind": "approved", "revision": 1})
        d = a.pics.deletion(a.A, a.pA, gone["id"])
        a.pics.delete(a.A, a.pA, gone["id"], {"confirm": d["confirm_phrase"], "code": d["code"]})
        c = sqlite3.connect(a.root / "cw.sqlite3", isolation_level=None)
        n = 0
        tables = ("pictures", "picture_files", "board_images", "media_sources", "picture_deletions", "moodboards", "moodboard_revisions", "moodboard_decisions")
        for t in tables:
            self.assertTrue(c.execute(f"SELECT count(*) FROM {t}").fetchone()[0])
            cols = [r[1] for r in c.execute(f"PRAGMA table_info({t})")]
            for sql in [f"DELETE FROM {t}"] + [f"UPDATE {t} SET {x} = {'99' if x in ('seq', 'revision', 'current_revision', 'bytes') else chr(39) + 'x' + chr(39)}" for x in cols]:
                with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                    c.execute(sql)
                n += 1
        c.execute("PRAGMA foreign_keys=ON")
        for sql in (f"UPDATE picture_files SET state='deleted', deleted_at='t' WHERE picture_id='{im['picture_id']}'", f"UPDATE moodboards SET project_id='{a.pA2}'", "UPDATE moodboards SET project_id=NULL",
                    f"INSERT INTO moodboard_decisions (board_id, brand_id, revision, kind, created_at) VALUES ('{m}','{a.A}',7,'approved','t')",
                    f"INSERT INTO moodboard_decisions (board_id, brand_id, revision, kind, created_at) VALUES ('{m}','{a.B}',1,'approved','t')",
                    f"INSERT INTO moodboard_decisions (board_id, brand_id, revision, kind, decided_by, created_at) VALUES ('{m}','{a.A}',1,'approved','ai','t')"):
            with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                c.execute(sql)
            n += 1
        c.close()
        note("m7_direct_sql.json", {"tables": len(tables), "refused_statements": n})

    def test_s14_s15_frozen_and_quiet(self):
        from cw import capabilities as cap
        self.assertEqual(cap.VERSION, "f3a1-31")
        for f in ("moodboards.py", "pictures.py"):
            src = (REPO / "cw" / f).read_text()
            for m in ("runtime", "proposals", "conversations", "reasoning", "socket", "urllib", "http", "capabilities", "specialists"):
                self.assertNotRegex(src, rf"(?m)^\s*(from|import)\s+\.?{m}\b")
                self.assertNotRegex(src, rf"(?m)^\s*from \. import .*\b{m}\b")
        self.assertEqual((REPO / "cw/pictures.py").read_text().count("subprocess.Popen("), 1)
        self.assertNotIn("subprocess", (REPO / "cw/moodboards.py").read_text())


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = a = App().seed()
        cls.link = a.reference(a.A, a.pA, secret="PRIVATEMARK")
        cls.linkB = a.reference(a.B, a.pB, "other.mp4")
        cls.server = Server(a.root)
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.a.close()

    def up(self, base, data, name="x.png"):
        st, h, out = self.c.raw("POST", base + "/board-images", data, {"Origin": self.server.origin, "X-CW-CSRF": self.c.csrf, "Content-Type": "application/octet-stream", "X-CW-Filename": name,
                                                                   "X-CW-Authorisation": "confirmed"})
        return st, json.loads(out)

    def test_m9_isolation(self):
        a, c = self.a, self.c
        A, A2, WA, B, WB = (f"/api/brands/{a.A}/projects/{a.pA}", f"/api/brands/{a.A}/projects/{a.pA2}", f"/api/brands/{a.A}", f"/api/brands/{a.B}/projects/{a.pB}", f"/api/brands/{a.B}")
        wrong = f"/api/brands/{a.B}/projects/{a.pA}"
        st, im = self.up(A, flat(77, 55))
        self.assertEqual(st, 201, im)
        wim = self.up(WA, flat(78, 55))[1]
        mb = c.call("POST", A + "/moodboards", board(item(1, image_id=im["id"])))[1]
        wmb = c.call("POST", WA + "/moodboards", board(item(1, image_id=wim["id"])))[1]
        sub = [("GET", "/board-images/{im}", None), ("GET", "/board-images/{im}/record", None), ("POST", "/board-images/{im}/source", {"base": 1, "share": "yes"}), ("POST", "/board-images/{im}/copies", {}),
               ("GET", "/board-images/{im}/deletion", None), ("POST", "/board-images/{im}/deletion", {"confirm": P.CONFIRM, "code": "0" * 64}), ("GET", "/moodboards/{mb}", None),
               ("PUT", "/moodboards/{mb}", {"revision": 1, **board()}), ("GET", "/moodboards/{mb}/history", None), ("POST", "/moodboards/{mb}/restore", {"revision": 1, "from": 1}),
               ("POST", "/moodboards/{mb}/duplicate", {"revision": 1}), ("POST", "/moodboards/{mb}/decisions", {"kind": "approved", "revision": 1})]
        n, before = 0, a.state()[:2]
        for places, ids in (((A2, WA, B, WB, wrong), {"im": im["id"], "mb": mb["id"]}), ((A, B, WB), {"im": wim["id"], "mb": wmb["id"]})):
            for base in places:
                for m, p, body in sub:
                    for b in (body, {"junk": 1}) if body is not None else (None,):
                        st, out = c.call(m, base + p.format(**ids), b)
                        self.assertEqual(st, 404, (m, base, p, out))
                        n += 1
        for base in (wrong, f"/api/brands/{a.B}/projects/{a.pA2}", "/api/brands/br_" + "0" * 16, f"/api/brands/{a.A}/projects/{a.pB}"):
            for m, p, body in (("GET", "/board-images", None), ("POST", "/board-images/reuse", {"image_id": im["id"]}), ("GET", "/moodboards", None), ("POST", "/moodboards", board())):
                self.assertEqual(c.call(m, base + p, body)[0], 404)
                n += 1
            self.assertEqual(self.up(base, flat())[0], 404)
            n += 1
        self.assertEqual(c.call("POST", B + "/board-images/reuse", {"image_id": im["id"]})[0], 404)
        for base, l in ((A2, self.link), (B, self.link), (A, self.linkB)):
            for m in ("GET", "POST"):
                self.assertEqual(c.call(m, f"{base}/assets/{l['asset_id']}/source", {"base": 0, "share": "yes"} if m == "POST" else None)[0], 404)
                n += 1
        self.assertEqual(a.state()[:2], before)
        for x in (B, WB):
            blob = json.dumps([c.call("GET", x + p)[1] for p in ("/board-images", "/moodboards")])
            self.assertNotIn(im["id"], blob)
            self.assertNotIn(mb["id"], blob)
        note("m9_isolation.json", {"requests": n, "not_404": 0, "database_changed": False})

    def test_routes_end_to_end(self):
        """M5, S3-S6 and S12 over HTTP: status codes, headers and the no-store rule."""
        a, c = self.a, self.c
        A = f"/api/brands/{a.A}/projects/{a.pA2}"
        d = dirty_jpeg("PRIVATEMARK", 6)
        st, im = self.up(A, d)
        self.assertEqual((st, im["width"], im["height"]), (201, 200, 320))
        self.assertEqual(self.up(A, d)[0], 200)
        u = f"{A}/board-images/{im['id']}"
        st, h, got = c.raw("GET", u)
        self.assertEqual((st, got, h["Cache-Control"], h["Content-Type"]), (200, d, "no-store", "image/jpeg"))
        self.assertEqual(leaks(c.raw("GET", u + "?copy=preview")[2], "PRIVATEMARK"), [])
        self.assertEqual(c.raw("GET", u + "?copy=../x")[0], 400)
        pl = c.call("POST", A + "/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["storyboard"]["cards"] = [{"id": "sb_http01", "scene_id": None, "caption": "", "image": up(im["id"]), "origin": "founder"}]
        self.assertEqual(c.call("PUT", f"{A}/planning/plans/{pl['id']}", {"revision": 1, "deliverables": [], "content": ct})[0], 200)
        exp = f"{A}/planning/plans/{pl['id']}/export.html"
        self.assertEqual(embedded(c.raw("GET", exp)[2]), [])
        self.assertEqual(c.call("POST", u + "/source", {"base": 1, "share": "yes"})[0], 201)
        e = c.raw("GET", exp)[2]
        self.assertEqual((len(embedded(e)), leaks(embedded(e)[0], "PRIVATEMARK"), b"PRIVATEMARK" in e), (1, [], False))
        mb = c.call("POST", A + "/moodboards", board(item(1, "text", text="a", locked=True)))[1]
        self.assertEqual(c.call("PUT", f"{A}/moodboards/{mb['id']}", {"revision": 1, **board(item(1, "text", text="a"))})[0], 200)
        self.assertEqual(c.call("PUT", f"{A}/moodboards/{mb['id']}", {"revision": 2, **board(item(1, "text", text="b", locked=True))})[0], 200)
        st, out = c.call("POST", f"{A}/moodboards/{mb['id']}/restore", {"revision": 3, "from": 1})
        self.assertEqual((st, [x["id"] for x in out["locked_changes"]]), (409, ["mi_000001"]))
        self.assertEqual(c.call("GET", f"{A}/moodboards/{mb['id']}?revision=1")[1]["content"]["items"][0]["text"], "a")
        self.assertEqual(c.call("GET", f"{A}/moodboards/{mb['id']}?revision=approved")[0], 404)
        self.assertEqual(c.call("POST", u + "/source", {"base": 2, "state": "withdrawn"})[0], 201)
        for q in ("", "?copy=preview", "?copy=export"):
            st, h, got = c.raw("GET", u + q)
            self.assertEqual((st, h["Cache-Control"]), (410, "no-store"))
        self.assertEqual(embedded(c.raw("GET", exp)[2]), [])
        self.assertFalse(c.call("GET", A + "/planning")[1]["images"][0]["available"])
        dl = c.call("GET", u + "/deletion")[1]
        self.assertEqual(c.call("POST", u + "/deletion", {"confirm": dl["confirm_phrase"], "code": dl["code"]})[0], 200)
        self.assertEqual((c.raw("GET", u)[0], self.up(A, d)[0]), (410, 409))
        # a reference video: frames and the video itself follow its entry
        R = f"/api/brands/{a.A}/projects/{a.pA}/assets/{self.link['asset_id']}"
        fr = f"{R}/jobs/{self.link['job_id']}/frames/f000001.jpg"
        self.assertEqual((c.raw("GET", fr)[0], c.raw("GET", fr)[1]["Cache-Control"], c.raw("GET", R + "/video")[0]), (200, "no-store", 200))
        self.assertEqual(c.call("GET", R + "/source")[1]["permission"]["share"], "not_known")
        self.assertEqual(c.call("POST", R + "/source", {"base": 0, "state": "withdrawn"})[0], 201)
        self.assertEqual((c.raw("GET", fr)[0], c.raw("GET", R + "/video")[0], c.call("POST", R + "/analyse", {})[0]), (410, 410, 410))
        self.assertEqual(c.call("POST", R + "/source", {"base": 1, "state": "active"})[0], 201)
        self.assertEqual(c.raw("GET", fr)[0], 200)


if __name__ == "__main__":
    unittest.main(verbosity=2)

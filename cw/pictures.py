"""F4-C.1 managed still pictures (docs/F4C1_ACCEPTANCE.md; docs/F4C_ARCHITECTURE.md §12).

Identity: one picture = one content (SHA-256) within one workspace. A `board_images` row (im_…) is a USE of it in a project or in the
workspace. The permission history belongs to the content, so a second upload or a second use can never shake a restriction off.

Files: the original is kept byte for byte and is shown inside the app only. Everything made to leave the app uses the export copy. Copies are
encoded from pixels and rebuilt from an allow-list of parts, then audited; nothing else of the original can be in them.

Unknown permission is not permission. No model, no network; the only process started is ffmpeg, one at a time, behind the media gate and after a
fresh resource reading.
"""
import contextlib
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import threading
import time
import zlib
from dataclasses import dataclass

from . import validation as v
from .media import GATE, HeavyWork, UploadRejected, _rmtree
from .resources import PRESSURE, _unreadable, readings, timed
from .store import Conflict, NotFound, new_id, now

MAX_BYTES, MAX_SIDE, MAX_PIXELS = 5 << 20, 8000, 50_000_000
PREVIEW_SIDE, EXPORT_SIDE, EXPORT_SIDE_ALPHA = 640, 2560, 1600
FILE_RX = re.compile(r"\A(?:pc_[0-9a-f]{16}\.(?:original|preview|export)\.(?:jpg|png)|im_[0-9a-f]{16}\.(?:png|jpg))\Z")
MANAGED_RX = re.compile(r"\A(?:pc_[0-9a-f]{16}\.(?:original|preview|export)\.(?:jpg|png)|im_[0-9a-f]{16}\.part)\Z")
SLACK = 1 << 18  # working files besides the decoder input: its log, container overhead
CONFIRM = "delete-permanently"
USES = ("share", "output", "ai_transfer")  # shown outside · appears in finished work · sent to an AI service
TRI = ("yes", "no", "not_known")
ORIGINS = ("own_work", "client_supplied", "third_party", "stock", "ai_generated", "not_known")
CERTAINTY = ("stated", "not_certain", "not_known")
NO_RECORD = {"seq": 0, "state": "active", "origin": "not_known", "creator": "", "found_at": "", "licence_note": "", "certainty": "not_known",
             "share": "not_known", "output": "not_known", "ai_transfer": "no", "note": "", "created_at": None}
UPLOAD_NOTE = "Confirmed at upload: authorised to use this image in Content Warrior. Nothing was stated about its origin or about showing it outside."
STILL_NOTE = "Taken from source footage in Content Warrior. Confirmed: authorised to use this clip. Nothing was stated about its origin or about showing it outside."
STILL_WALL_S, STILL_BYTES = 30.0, 12 << 20
LIMITS_OF_DELETION = ("Removed: the managed files listed here. Not affected: your own file, source footage, and anything already exported or sent, which cannot be "
                      "recalled. Time Machine or disk snapshots may still hold the files. The same file cannot be added to this workspace again.")


# ---------------------------------------------------------------- reading and rebuilding picture files (bytes only)
def bad(msg):
    return v.ValidationError(msg)


def _orientation(tiff):
    """The EXIF orientation of a TIFF block, 1 when it is absent or unusable."""
    try:
        e = {b"II": "<", b"MM": ">"}[tiff[:2]]
        off = struct.unpack(e + "I", tiff[4:8])[0]
        n = struct.unpack(e + "H", tiff[off:off + 2])[0]
        for i in range(min(n, 512)):
            tag, typ, cnt = struct.unpack(e + "HHI", tiff[off + 2 + 12 * i:off + 10 + 12 * i])
            if tag == 0x0112 and typ == 3 and cnt == 1:
                o = struct.unpack(e + "H", tiff[off + 10 + 12 * i:off + 12 + 12 * i])[0]
                return o if 1 <= o <= 8 else 1
    except (KeyError, struct.error):
        pass
    return 1


_D50 = (63190, 65536, 54061)  # s15Fixed16: 0.9642, 1.0, 0.8249


def rebuild_icc(p):
    """The numbers of an RGB matrix profile in a new profile with fixed text, or None. No text, date, maker or id of the source survives."""
    try:
        if len(p) < 132 or p[36:40] != b"acsp" or p[16:20] != b"RGB " or p[20:24] != b"XYZ ":
            return None
        n, tags = struct.unpack(">I", p[128:132])[0], {}
        for i in range(min(n, 64)):
            sig, off, size = struct.unpack(">4sII", p[132 + 12 * i:144 + 12 * i])
            if off + size > len(p):
                return None
            tags[sig] = p[off:off + size]
        out = []
        for sig in (b"rXYZ", b"gXYZ", b"bXYZ"):
            t = tags[sig]
            if t[:4] != b"XYZ ":
                return None
            out.append((sig, b"XYZ \0\0\0\0" + struct.pack(">3i", *struct.unpack(">3i", t[8:20]))))
        for sig in (b"rTRC", b"gTRC", b"bTRC"):
            t = tags[sig]
            if t[:4] == b"curv":
                k = struct.unpack(">I", t[8:12])[0]
                if k > 4096 or len(t) < 12 + 2 * k:
                    return None
                out.append((sig, b"curv\0\0\0\0" + struct.pack(">I", k) + t[12:12 + 2 * k]))
            elif t[:4] == b"para":
                f = struct.unpack(">H", t[8:10])[0]
                k = (1, 3, 4, 5, 7)[f]
                out.append((sig, b"para\0\0\0\0" + struct.pack(">HH", f, 0) + struct.pack(">%di" % k, *struct.unpack(">%di" % k, t[12:12 + 4 * k]))))
            else:
                return None
        if tags.get(b"chad", b"")[:4] == b"sf32":
            out.append((b"chad", b"sf32\0\0\0\0" + struct.pack(">9i", *struct.unpack(">9i", tags[b"chad"][8:44]))))
        text = "RGB".encode("utf-16-be")
        ml = b"mluc\0\0\0\0" + struct.pack(">II2s2sII", 1, 12, b"en", b"US", len(text), 28) + text
        out = [(b"desc", ml), (b"cprt", ml), (b"wtpt", b"XYZ \0\0\0\0" + struct.pack(">3i", *_D50))] + out
    except (KeyError, IndexError, struct.error):
        return None
    table, body, pos = b"", b"", 132 + 12 * len(out)
    for sig, d in out:
        table += struct.pack(">4sII", sig, pos + len(body), len(d))
        body += d + b"\0" * (-len(d) % 4)
    head = struct.pack(">I4sI4s4s4s6H4s4sIIIQI3i4s16s28s", pos + len(body), b"\0" * 4, 0x04000000, b"mntr", b"RGB ", b"XYZ ", 2000, 1, 1, 0, 0, 0,
                       b"acsp", b"\0" * 4, 0, 0, 0, 0, 0, *_D50, b"\0" * 4, b"\0" * 16, b"\0" * 28)
    return head + struct.pack(">I", len(out)) + table + body


_MARK, _FILL = re.compile(rb"\xff[\x01-\xcf\xd8-\xfe]"), re.compile(rb"\xff+")  # F4-C.1R R3: no repetition before a required byte (it took quadratic time)
JFIF = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"


def _free():
    """No limit: for files this app made itself."""


def read_jpeg(d, tick=_free):
    """Parts of the FIRST picture in a JPEG: {"w","h","orientation","icc","adobe","core"}; core = only what decoding needs. Raises ValidationError."""
    if d[:2] != b"\xff\xd8":
        raise bad("not a JPEG file")
    pos, core, size, orient, icc, adobe, scans = 2, [], None, 1, {}, None, 0
    while True:
        tick()
        if pos + 2 > len(d) or d[pos] != 0xFF:
            raise bad("not a complete JPEG file (malformed or truncated)")
        pos = _FILL.match(d, pos).end() - 1
        m = d[pos + 1] if pos + 1 < len(d) else None
        if m == 0xD9:
            break
        if m is None or pos + 4 > len(d):
            raise bad("not a complete JPEG file (truncated)")
        n = struct.unpack(">H", d[pos + 2:pos + 4])[0]
        seg = d[pos + 4:pos + 2 + n]
        if n < 2 or len(seg) != n - 2:
            raise bad("not a complete JPEG file (truncated)")
        raw, pos = b"\xff" + d[pos + 1:pos + 2 + n], pos + 2 + n
        if m in (0xC0, 0xC1, 0xC2):
            if size or len(seg) < 6:
                raise bad("malformed JPEG frame header")
            bits, h, w, comps = struct.unpack(">BHHB", seg[:6])
            if bits != 8 or comps not in (1, 3):
                raise bad("unsupported JPEG: only 8-bit grey or RGB pictures (no CMYK)")
            size = (w, h, comps)
            core.append(raw)
        elif m in (0xC4, 0xDB, 0xDD):
            core.append(raw)
        elif m == 0xDA:
            if not size:
                raise bad("JPEG has no frame header")
            e = _MARK.search(d, pos)
            if not e:
                raise bad("not a complete JPEG file (truncated)")
            core.append(raw + d[pos:e.start()].rstrip(b"\xff"))  # a data byte FF is always followed by 00
            pos, scans = e.start(), scans + 1
        elif 0xE0 <= m <= 0xEF or m == 0xFE:
            if m == 0xE1 and seg[:6] == b"Exif\0\0":
                orient = _orientation(seg[6:])
            elif m == 0xE2 and seg[:12] == b"ICC_PROFILE\0" and len(seg) > 14:
                icc[seg[12]] = seg[14:]
            elif m == 0xEE and seg[:5] == b"Adobe" and len(seg) >= 12:
                adobe = seg[11] if seg[11] in (0, 1) else None
        else:
            raise bad("unsupported JPEG type")
    if not size or not scans:
        raise bad("JPEG has no picture data")
    if adobe is not None:
        core.insert(0, b"\xff\xee\x00\x0eAdobe\x00\x64\x00\x00\x00\x00" + bytes([adobe]))
    return {"mime": "image/jpeg", "w": size[0], "h": size[1], "grey": size[2] == 1, "alpha": False, "orientation": orient,
            "icc": b"".join(icc[k] for k in sorted(icc)) or None, "core": core, "raw_size": None}


def write_jpeg(core, icc=None):
    app2 = b"\xff\xe2" + struct.pack(">H", 16 + len(icc)) + b"ICC_PROFILE\0\x01\x01" + icc if icc else b""
    return b"\xff\xd8" + JFIF + app2 + b"".join(core) + b"\xff\xd9"


PNG_SIG = b"\x89PNG\r\n\x1a\n"


def _chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def read_png(d, tick=_free):
    if d[:8] != PNG_SIG:
        raise bad("not a PNG file")
    pos, core, head, orient, icc, alpha = 8, [], None, 1, None, False
    while True:
        tick()
        if pos + 12 > len(d):
            raise bad("not a complete PNG file (truncated)")
        n, kind = struct.unpack(">I4s", d[pos:pos + 8])
        if n > len(d) - pos - 12:
            raise bad("not a complete PNG file (truncated)")
        body = d[pos + 8:pos + 8 + n]
        if struct.unpack(">I", d[pos + 8 + n:pos + 12 + n])[0] != zlib.crc32(kind + body):
            raise bad("the PNG file is damaged (checksum)")
        pos += 12 + n
        if (kind == b"IHDR") != (head is None):
            raise bad("malformed PNG header")
        if kind == b"IHDR":
            if n != 13:
                raise bad("malformed PNG header")
            w, h, depth, ct, cm, fm, il = head = struct.unpack(">IIBBBBB", body)
            if ct not in (0, 2, 3, 4, 6) or depth not in (1, 2, 4, 8, 16) or cm or fm or il > 1:
                raise bad("unsupported PNG type")
            alpha = ct in (4, 6)
            core.append((kind, body))
        elif kind in (b"PLTE", b"tRNS", b"IDAT"):
            alpha = alpha or kind == b"tRNS"
            core.append((kind, body))
        elif kind == b"IEND":
            break
        elif kind in (b"acTL", b"fcTL", b"fdAT"):
            raise bad("animated pictures are not supported")
        elif kind == b"eXIf":
            orient = _orientation(body)
        elif kind == b"iCCP":
            try:
                icc = zlib.decompressobj().decompress(body[body.index(b"\0") + 2:], 1 << 20)
            except (ValueError, zlib.error):
                icc = None
        elif not kind[0] & 32:
            raise bad("unsupported PNG type")
    if not any(k == b"IDAT" for k, _ in core):
        raise bad("PNG has no picture data")
    bits = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ct] * depth
    rows = [(w, h)] if not il else [(-(-(w - x) // dx), -(-(h - y) // dy)) for x, y, dx, dy in
                                    ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4), (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2))]
    raw = sum(hh * (1 + (ww * bits + 7) // 8) for ww, hh in rows if ww > 0 and hh > 0)
    return {"mime": "image/png", "w": w, "h": h, "grey": ct in (0, 4), "alpha": alpha, "orientation": orient, "icc": icc, "core": core, "raw_size": raw}


def write_png(core, icc=None):
    out, rest = [_chunk(*core[0])], core[1:]
    if icc:
        out.append(_chunk(b"iCCP", b"RGB\0\0" + zlib.compress(icc)))
    return PNG_SIG + b"".join(out + [_chunk(*x) for x in rest]) + _chunk(b"IEND", b"")


def check_signature(d):
    """The first bytes only; costs nothing and needs no admission."""
    if d[:3] != b"\xff\xd8\xff" and d[:8] != PNG_SIG:
        raise bad("only PNG and JPEG images are accepted" + (". This looks like HEIC or AVIF: export it as JPEG first" if d[4:8] == b"ftyp" else ""))


def read_picture(d, tick=_free):
    """Structure, size limits and the parts needed for decoding. No pixel is decoded here."""
    check_signature(d)
    p = (read_png if d[:8] == PNG_SIG else read_jpeg)(d, tick)
    if not (1 <= p["w"] <= MAX_SIDE and 1 <= p["h"] <= MAX_SIDE):
        raise bad(f"image dimensions must be 1 to {MAX_SIDE} pixels")
    if p["w"] * p["h"] > MAX_PIXELS:
        raise bad(f"the image has more than {MAX_PIXELS // 1_000_000} million pixels")
    return p


def _png_complete(p, tick=_free):
    """The compressed picture data holds exactly the expected number of bytes. Counted in small steps, never kept."""
    z, left = zlib.decompressobj(), p["raw_size"]
    try:
        for kind, body in p["core"]:
            if kind != b"IDAT":
                continue
            for i in range(0, len(body), 65536):
                part = body[i:i + 65536]
                while part and not z.eof:  # what follows the end of the stream is never read, as decoders do
                    tick()
                    left -= len(z.decompress(part, 1 << 20))
                    part = z.unconsumed_tail
                    if left < 0:
                        raise bad("the PNG file holds more data than its size allows")
            tick()
    except zlib.error:
        raise bad("the PNG file is damaged and cannot be decoded")
    if left or not z.eof:
        raise bad("not a complete PNG file (picture data is missing)")


def audit(d):
    """Why these finished bytes must not leave the app, or None. Rebuilds the file from its allowed parts and compares every byte."""
    try:
        p = read_jpeg(d) if d[:2] == b"\xff\xd8" else read_png(d)
    except v.ValidationError as e:
        return str(e)
    icc = p["icc"]
    if icc and rebuild_icc(icc) != icc:
        return "colour profile is not in the fixed form"
    if p["orientation"] != 1 or (write_jpeg if p["mime"] == "image/jpeg" else write_png)(p["core"], icc) != d:
        return "the file holds parts that are not on the allow-list"
    return None


def clean(d):
    """The same picture without anything that is not needed to decode it (for frames already made by this app). Raises ValidationError."""
    p = read_jpeg(d) if d[:2] == b"\xff\xd8" else read_png(d)
    out = (write_jpeg if p["mime"] == "image/jpeg" else write_png)(p["core"], None)
    why = audit(out)
    if why:
        raise bad(why)
    return out


TURN = {1: [], 2: ["hflip"], 3: ["hflip", "vflip"], 4: ["vflip"], 5: ["transpose=0"], 6: ["transpose=1"], 7: ["transpose=3"], 8: ["transpose=2"]}


def fit(w, h, side):
    k = min(1.0, side / max(w, h))
    return max(1, round(w * k)), max(1, round(h * k))


# ---------------------------------------------------------------- permission
def still_of(c, b, sha):
    """The clip frame this content was taken from (F4-C.3 N7), or None."""
    r = c.execute("SELECT s.* FROM picture_stills s JOIN pictures p ON p.id=s.picture_id WHERE p.brand_id=? AND p.sha256=? ORDER BY s.id LIMIT 1", (b, sha)).fetchone()
    return dict(r) if r else None


def permission(c, b, sha):
    """What is stated about this content now. For a still an explicit "no" on its clip holds as well; the clip's entries stay the clip's own."""
    e, s = _entry(c, b, sha), still_of(c, b, sha)
    if s:
        clip = _entry(c, b, s["clip_sha256"])
        e.update({k: "no" for k in USES if clip[k] == "no"})
    return e


def _entry(c, b, sha):
    """The latest entry for this content in this workspace. No entry: everything is unknown."""
    r = c.execute("SELECT * FROM media_sources WHERE brand_id=? AND sha256=? ORDER BY seq DESC LIMIT 1", (b, sha)).fetchone()
    return {k: r[k] for k in NO_RECORD} if r else dict(NO_RECORD)


def stamp(c, b, shas):
    """What an export was judged by: (content, latest entry, deleted?). Compared again before the file is handed over."""
    def one(s):
        st = still_of(c, b, s)
        return (s, permission(c, b, s)["seq"], deleted(c, b, s), *((_entry(c, b, st["clip_sha256"])["seq"], deleted(c, b, st["clip_sha256"])) if st else ()))
    return sorted(one(s) for s in set(shas))


def allows(perm, use):
    """Only an explicit yes, and only while the permission is not withdrawn."""
    return perm["state"] == "active" and perm[use] == "yes"


def deleted(c, b, sha):
    return c.execute("SELECT 1 FROM picture_deletions d JOIN pictures p ON p.id=d.picture_id WHERE p.brand_id=? AND p.sha256=?", (b, sha)).fetchone() is not None


def blocked(c, b, sha):
    """Why this content may not be shown anywhere, or None."""
    if deleted(c, b, sha):
        return "deleted"
    if _entry(c, b, sha)["state"] == "withdrawn":
        return "withdrawn"
    s = still_of(c, b, sha)  # F4-C.3 N7: a still is never shown longer than its clip may be used
    return "withdrawn" if s and (deleted(c, b, s["clip_sha256"]) or _entry(c, b, s["clip_sha256"])["state"] == "withdrawn") else None


def decide(c, b, sha):
    """F4-C.1R R7: blocked() as ONE database snapshot. This is the deciding moment before bytes leave: a withdrawal or deletion stored before it
    prevents them; one stored after it no longer stops the answer that is already on its way."""
    c.execute("BEGIN")
    try:
        return blocked(c, b, sha)
    finally:
        c.execute("COMMIT")


ORIGIN_TEXT = {"own_work": "own work", "client_supplied": "supplied by the client", "third_party": "third-party reference", "stock": "stock", "ai_generated": "AI-generated elsewhere"}


def credit(perm):
    """What is stated about a picture. The uploader is never taken for the creator; what is not known stays so."""
    sure = {"not_certain": " (not certain)", "not_known": " (certainty not stated)", "stated": ""}[perm["certainty"]] if perm["creator"] or perm["origin"] != "not_known" else ""
    return f"creator: {perm['creator'] or 'not stated'} · origin: {ORIGIN_TEXT.get(perm['origin'], 'not stated')}{sure}"


STILL_LABEL = "Source frame, not the edit"
SOURCE_LABEL = {"own_work": "Your upload · own work", "client_supplied": "Your upload · supplied by the client", "third_party": "Third-party reference", "stock": "Stock picture",
                "ai_generated": "AI-generated (made elsewhere)", "not_known": "Your upload · origin not stated"}


def source_label(perm):
    """F4-C.2: the short label shown on every picture. What is uncertain says so."""
    return SOURCE_LABEL[perm["origin"]] + (" · not certain" if perm["origin"] != "not_known" and perm["certainty"] == "not_certain" else "")


def source_body(body, prev):
    """A complete entry: named fields from the founder, the others carried over from the previous entry."""
    v._check_keys(body, ["base", "state", "origin", "creator", "found_at", "licence_note", "certainty", "share", "output", "ai_transfer", "note"], required=("base",))
    base, e = v._int("base", body["base"], 0), {k: prev[k] for k in NO_RECORD if k not in ("seq", "created_at", "note")}
    for k, allowed in (("state", ("active", "withdrawn")), ("origin", ORIGINS), ("certainty", CERTAINTY), *((u, TRI) for u in USES)):
        if k in body:
            if body[k] not in allowed:
                raise bad(f"{k} must be one of " + ", ".join(allowed))
            e[k] = body[k]
    for k, n in (("creator", 200), ("found_at", 1000), ("licence_note", 1000)):
        if k in body:
            e[k] = v._str(k, body[k], n)
    e["note"] = v._str("note", body.get("note"), 500)
    return base, e


def add_source(store, b, sha, body):
    with store._conn() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            prev = _entry(c, b, sha)
            base, e = source_body(body, prev)
            if deleted(c, b, sha):
                raise Conflict("this picture was permanently deleted; its history is closed")
            if base != prev["seq"]:
                raise Conflict(f"the source entry changed since entry {base} (now {prev['seq']}); reload before saving")
            cols = list(e)
            c.execute(f"INSERT INTO media_sources (brand_id, sha256, seq, {', '.join(cols)}, created_at) VALUES (?,?,?,{','.join('?' * len(cols))},?)",
                      (b, sha, prev["seq"] + 1, *(e[k] for k in cols), now()))
            out = permission(c, b, sha)
            c.execute("COMMIT")
            return out
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise


def source_history(c, b, sha):
    return [{k: r[k] for k in NO_RECORD} for r in c.execute("SELECT * FROM media_sources WHERE brand_id=? AND sha256=? ORDER BY seq DESC", (b, sha))]


# ---------------------------------------------------------------- the picture store
@dataclass
class Bounds:
    wall_s: float = 20.0
    max_rss: int = 1 << 30
    preview_bytes: int = 2 << 20
    export_bytes: int = 12 << 20
    wait_s: float = 20.0  # for the turn and the media gate
    check_s: float = 0.5
    poll_s: float = 0.05


class Pictures:
    def __init__(self, store, paths, limits, space, bounds=None, read=None, ffmpeg=None):
        self.store, self.paths, self.limits, self.space = store, paths, limits, space
        self.dir = paths.root / "boards"
        self.bounds, self.ffmpeg = bounds or Bounds(), ffmpeg
        self.read = read or (lambda: readings(paths.root))
        self.turn = threading.Lock()
        self.step = lambda name: None  # tests look at the disk here
        self.child = None

    # ---- lookups. `p` None = the workspace itself
    @staticmethod
    def _use(c, b, p, iid):
        r = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=? AND project_id IS ?", (v.check_id(iid, "im"), b, p)).fetchone()
        if not r:
            raise NotFound("image")
        return dict(r)

    def _scope(self, b, p):
        self.store.get_project(b, p) if p else self.store.get_brand(b)

    @staticmethod
    def view(c, u):
        """One use with what is true about its picture now."""
        fs = c.execute("SELECT kind, name, bytes, width, height, colour FROM picture_files WHERE picture_id=? AND state='present'", (u["picture_id"],)).fetchall()
        why = blocked(c, u["brand_id"], u["sha256"])
        exp = next((f for f in fs if f["kind"] == "export"), None)
        perm, s = permission(c, u["brand_id"], u["sha256"]), still_of(c, u["brand_id"], u["sha256"])
        return {**u, **({"still": {k: s[k] for k in ("source", "ref", "file_name", "clip_sha256", "frame", "time_s", "project_id")}} if s else {}),
                "available": why is None, "unavailable_reason": why, "permission": perm, "label": STILL_LABEL if s else source_label(perm), "may_be_exported": why is None and allows(perm, "share"),
                "display": {"width": exp["width"], "height": exp["height"], "colour": exp["colour"]} if exp else None,
                "copies": sorted(f["kind"] for f in fs if f["kind"] != "original")}

    def get(self, b, p, iid):
        self._scope(b, p)
        with self.store._conn() as c:
            return self.view(c, self._use(c, b, p, iid))

    def list(self, b, p):
        self._scope(b, p)
        with self.store._conn() as c:
            return [self.view(c, dict(r)) for r in c.execute("SELECT * FROM board_images WHERE brand_id=? AND project_id IS ? ORDER BY created_at, rowid", (b, p)).fetchall()]

    def library(self, b, p):
        """F4-C.2: every picture of this workspace once, with its use here if there is one. Deleted and withdrawn pictures cannot be placed and are not offered."""
        self._scope(b, p)
        with self.store._conn() as c:
            out = {}
            for r in c.execute("SELECT * FROM board_images WHERE brand_id=? ORDER BY created_at DESC, rowid DESC", (b,)).fetchall():
                if r["picture_id"] not in out or (r["project_id"] == p and out[r["picture_id"]]["project_id"] != p):
                    out[r["picture_id"]] = dict(r)
            views = [self.view(c, u) for u in out.values()]
            return [{**u, "here": u["project_id"] == p} for u in views if u["available"]]

    def record(self, b, p, iid):
        self._scope(b, p)
        with self.store._conn() as c:
            u = self._use(c, b, p, iid)
            return {"image": self.view(c, u), "history": source_history(c, b, u["sha256"]), "uses": self._uses(c, u["picture_id"])}

    @staticmethod
    def _uses(c, pic):
        return [dict(r) for r in c.execute("SELECT id, project_id, original_filename, created_at FROM board_images WHERE picture_id=? ORDER BY rowid", (pic,))]

    def source(self, b, p, iid, body):
        self._scope(b, p)
        with self.store._conn() as c:
            u = self._use(c, b, p, iid)
        perm = add_source(self.store, b, u["sha256"], body)
        return {"permission": perm, "image": self.get(b, p, iid)}

    # ---- bytes. Checked before AND after reading: a withdrawal while reading wins
    def bytes(self, b, p, iid, kind="original", limit=None):
        """(mime, bytes) | raises NotFound, Conflict("withdrawn"/"deleted"). `limit`: returns "over" without reading a larger file."""
        self._scope(b, p)
        with self.store._conn() as c:
            u = self._use(c, b, p, iid)
            why = blocked(c, b, u["sha256"])
            if why:
                raise Gone(why)
            r = c.execute("SELECT name, bytes, sha256, mime FROM picture_files WHERE picture_id=? AND kind=? AND state='present' ORDER BY id LIMIT 1", (u["picture_id"], kind)).fetchone()
            if not r:
                raise NotFound("this copy of the image")
            f = self.dir / r["name"]
            if not f.is_file() or f.is_symlink():
                raise NotFound("image file")
            if limit is not None and r["bytes"] > limit:
                return "over"
            d = f.read_bytes()
            why = decide(c, b, u["sha256"])
            if why:
                raise Gone(why)
        if kind != "original" and hashlib.sha256(d).hexdigest() != r["sha256"]:
            raise Conflict("the stored copy has changed on disk; it is not used")
        return r["mime"], d

    def export_bytes(self, b, p, iid, limit=None):
        """What may be put into a file that leaves the app: (mime, bytes), "over", or ("left_out", reason)."""
        u = self.get(b, p, iid)
        if not u["available"]:
            return "left_out", {"withdrawn": "permission withdrawn", "deleted": "picture deleted"}[u["unavailable_reason"]]
        if not u["may_be_exported"]:
            return "left_out", "not marked as allowed outside Content Warrior"
        if "export" not in u["copies"]:
            return "left_out", "no safe export copy has been made yet"
        try:
            got = self.bytes(b, p, iid, "export", limit)
        except (Gone, NotFound, Conflict):
            return "left_out", "picture not available"
        if got != "over" and audit(got[1]):
            return "left_out", "the export copy did not pass the privacy check"
        return got

    # ---- adding
    def precheck(self, declared):
        if not 0 < declared <= MAX_BYTES:
            raise UploadRejected(413, f"images must be 1 byte to {MAX_BYTES} bytes")
        self.space.check(declared)

    def add(self, b, p, data, filename):
        """Store uploaded bytes. Returns (use, created). The same content in this workspace is the same picture."""
        self._scope(b, p)
        if not 0 < len(data) <= MAX_BYTES:
            raise UploadRejected(413, f"images must be 1 byte to {MAX_BYTES} bytes")
        check_signature(data)
        with self._one_at_a_time():
            sha = hashlib.sha256(data).hexdigest()
            known = self._known(b, p, sha, filename)
            if known:
                return known
            tick = self._admit()
            pic = read_picture(data, tick)
            pid = new_id("pc")
            ext = "png" if pic["mime"] == "image/png" else "jpg"
            space = (len(data) + self._most(pic), len(data) + SLACK)  # stays · decoder input and log
            with self.space.reserve(*space):
                work = self.paths.part_up / pid
                work.mkdir(mode=0o700)
                try:
                    self._put(work / f"{pid}.original.{ext}", data)
                    self.step("original written")
                    copies, show = self._copies(pic, work, pid, tick)
                    self.step("copies made")
                    files = [{"kind": "original", "name": f"{pid}.original.{ext}", "bytes": len(data), "sha256": sha, "mime": pic["mime"], "width": show[0], "height": show[1], "colour": None}] + copies
                    iid = new_id("im")

                    def rows(c):
                        ts = now()
                        c.execute("INSERT INTO pictures (id, brand_id, sha256, orientation, created_at) VALUES (?,?,?,?,?)", (pid, b, sha, pic["orientation"], ts))
                        self._file_rows(c, pid, files, ts)
                        self._use_row(c, iid, b, p, pid, sha, len(data), *show, pic["mime"], filename, None, ts)
                        c.execute("INSERT INTO media_sources (brand_id, sha256, seq, state, origin, creator, found_at, licence_note, certainty, share, output, ai_transfer, note, created_at)"
                                  " VALUES (?,?,1,'active','not_known','','','','not_known','not_known','not_known','no',?,?)", (b, sha, UPLOAD_NOTE, ts))
                    self._publish(work, files, rows, space)
                finally:
                    _rmtree(work)
            return self.get(b, p, iid), True

    def _known(self, b, p, sha, filename):
        with self.store._conn() as c:
            r = c.execute("SELECT id FROM pictures WHERE brand_id=? AND sha256=?", (b, sha)).fetchone()
            if not r:
                return None
            why = blocked(c, b, sha)
            if why == "deleted":
                raise Conflict("this exact file was permanently deleted from this workspace and cannot be added again")
            if why:
                raise Conflict("permission for this picture was withdrawn in this workspace; add a new permission entry first")
        return self._place(b, p, r["id"], filename, None)

    def reuse(self, b, p, body):
        """Use a picture of this workspace here too. No file and no permission is copied."""
        self._scope(b, p)
        v._check_keys(body, ["image_id"], required=("image_id",))
        with self.store._conn() as c:
            r = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (v.check_id(body["image_id"], "im"), b)).fetchone()
            if not r:
                raise NotFound("image")
            why = blocked(c, b, r["sha256"])
            if why:
                raise Conflict(f"this picture is {why}; it cannot be placed")
        return self._place(b, p, r["picture_id"], r["original_filename"], r["id"])

    def _place(self, b, p, pid, filename, origin):
        iid, made = self.tx(lambda c: place(c, b, p, pid, filename, origin))
        return self.get(b, p, iid), made

    def tx(self, fn):
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                out = fn(c)
                c.execute("COMMIT")
                return out
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    @staticmethod
    def _use_row(c, iid, b, p, pid, sha, n, w, h, mime, filename, origin, ts):
        c.execute("INSERT INTO board_images (id, brand_id, project_id, picture_id, sha256, bytes, width, height, mime, original_filename, reused_from, created_at)"
                  " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (iid, b, p, pid, sha, n, w, h, mime, filename, origin, ts))

    @staticmethod
    def _file_rows(c, pid, files, ts):
        for f in files:
            c.execute("INSERT INTO picture_files (picture_id, kind, name, bytes, sha256, mime, width, height, colour, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (pid, f["kind"], f["name"], f["bytes"], f["sha256"], f["mime"], f["width"], f["height"], f["colour"], ts))

    def prepare(self, b, p, iid):
        """Make the safe copies of a picture stored by an earlier version. Nothing happens when they exist."""
        u = self.get(b, p, iid)
        if not u["available"]:
            raise Conflict(f"this picture is {u['unavailable_reason']}")
        if {"preview", "export"} <= set(u["copies"]):
            return u, False
        with self._one_at_a_time():
            u = self.get(b, p, iid)
            if {"preview", "export"} <= set(u["copies"]):
                return u, False
            _, data = self.bytes(b, p, iid)
            if hashlib.sha256(data).hexdigest() != u["sha256"]:
                raise Conflict("the stored original has changed on disk; no copy was made")
            try:
                tick = self._admit()
                pic = read_picture(data, tick)
                space = (self._most(pic), len(data) + SLACK)
                with self.space.reserve(*space):
                    work = self.paths.part_up / u["picture_id"]
                    _rmtree(work)
                    work.mkdir(mode=0o700)
                    try:
                        copies, _ = self._copies(pic, work, u["picture_id"], tick)
                        self._publish(work, copies, lambda c: self._file_rows(c, u["picture_id"], copies, now()), space, u["picture_id"])
                    finally:
                        _rmtree(work)
            except v.ValidationError as e:
                raise Conflict(f"no safe copy can be made: {e}")
        return self.get(b, p, iid), True

    # ---- the one expensive step
    @contextlib.contextmanager
    def _one_at_a_time(self):
        """S8: the turn, then the media gate, then a fresh reading. A picture never runs beside another media operation."""
        end = time.monotonic() + self.bounds.wait_s
        if not self.turn.acquire(timeout=self.bounds.wait_s):
            raise HeavyWork("other pictures are being processed: try again in a moment")
        try:
            while not GATE.try_inspect():
                if time.monotonic() > end:
                    raise HeavyWork("another media operation is running (upload check, analysis, frame, inspection or render): try again when it has finished")
                time.sleep(0.05)
            try:
                yield
            finally:
                GATE.done_inspecting()
        finally:
            self.turn.release()

    def _admit(self, wall=None):
        """F4-C.1R R3: a good reading before anything is parsed, then one time limit and repeated readings for the whole of the work."""
        why = self._problem()
        if why:
            raise HeavyWork(f"not started: {why}. Try again later")
        t0 = checked = time.monotonic()

        def tick():
            nonlocal checked
            t = time.monotonic()
            if t - t0 > (wall or self.bounds.wall_s):
                raise bad("the image was refused: processing took longer than %g s" % (wall or self.bounds.wall_s))
            if t - checked >= self.bounds.check_s:
                why, checked = self._problem(), time.monotonic()
                if why:
                    raise HeavyWork(f"stopped: {why}. Nothing was stored; try again later")
        return tick

    def _problem(self):
        try:
            r = timed(self.read)
        except Exception as e:  # noqa: BLE001 - a reading that fails is not a good reading
            return "resource readings failed (%s)" % type(e).__name__
        return (_unreadable(r) or ("memory pressure is %s" % PRESSURE.get(r["pressure"], "unknown") if r["pressure"] != 1 else None)
                or ("the computer is warm (thermal level %d)" % r["thermal"] if r["thermal"] > 0 else None))

    def _sides(self, pic):
        return fit(pic["w"], pic["h"], PREVIEW_SIDE), fit(pic["w"], pic["h"], EXPORT_SIDE_ALPHA if pic["alpha"] else EXPORT_SIDE)

    def _most(self, pic):
        """The most the two copies can take: their caps, or their uncompressed size when that is smaller."""
        (a, b), (x, y) = self._sides(pic)
        return min(self.bounds.preview_bytes, a * b * 4 + 65536) + min(self.bounds.export_bytes, x * y * 4 + 65536)

    def _copies(self, pic, work, pid, tick):
        """Preview and export copy from ONE decode. Returns (file records, (visible width, height))."""
        exe = self.ffmpeg or shutil.which("ffmpeg")
        if not exe:
            raise UploadRejected(503, "ffmpeg is not installed: pictures cannot be checked")
        png = pic["mime"] == "image/png"
        if png:
            _png_complete(pic, tick)
        src, log = work / "in.bin", work / "log.txt"
        self._put(src, (write_png if png else write_jpeg)(pic["core"]))
        fmt, codec, ext = ("rgba", "png", "png") if pic["alpha"] else ("gray" if pic["grey"] else "yuvj444p", "mjpeg", "jpg")
        turn = TURN[pic["orientation"]]
        graph, maps, outs = ["[0:v]split=2[a][b]"], [], []
        for lab, kind, (w, h), q, cap in (("a", "preview", self._sides(pic)[0], 4, self.bounds.preview_bytes), ("b", "export", self._sides(pic)[1], 2, self.bounds.export_bytes)):
            f = work / f"{pid}.{kind}.{ext}"
            graph.append(f"[{lab}]" + ",".join([f"scale={w}:{h}:flags=bicubic+accurate_rnd+full_chroma_int", *turn, "setsar=1", f"format={fmt}"]) + f"[{kind}]")
            maps += ["-map", f"[{kind}]", "-frames:v", "1", "-map_metadata", "-1", "-threads", "1", "-c:v", codec, *(["-q:v", str(q)] if ext == "jpg" else []),
                     "-fs", str(cap + 4096), "-f", "image2pipe", "file:" + str(f)]
            outs.append((kind, f, (h, w) if pic["orientation"] >= 5 else (w, h), cap))
        cmd = [exe, "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-y", "-filter_complex_threads", "1", "-threads", "1", "-err_detect", "explode", "-protocol_whitelist", "file",
               "-f", "png_pipe" if png else "jpeg_pipe", "-c:v", "png" if png else "mjpeg", "-i", "file:" + str(src), "-filter_complex", ";".join(graph), *maps]
        why = self._problem()  # fresh, immediately before the decoder
        if why:
            raise HeavyWork(f"not started: {why}. Try again later")
        self._run(cmd, log, [(f, cap) for _, f, _, cap in outs], tick)
        icc = rebuild_icc(pic["icc"]) if pic["icc"] and not pic["grey"] else None
        colour = "profile_kept_as_numbers" if icc else "profile_dropped" if pic["icc"] else "no_profile"
        return self._rebuilt(outs, ext, icc, colour), (pic["h"], pic["w"]) if pic["orientation"] >= 5 else (pic["w"], pic["h"])

    def _rebuilt(self, outs, ext, icc, colour):
        """The decoder's files, written again from picture data only and checked."""
        recs = []
        for kind, f, size, cap in outs:
            try:
                got = (read_png if ext == "png" else read_jpeg)(f.read_bytes())
            except (OSError, v.ValidationError):
                raise bad("the image is damaged and cannot be decoded")
            d = (write_png if ext == "png" else write_jpeg)(got["core"], icc)
            if (got["w"], got["h"]) != size:
                raise bad("the image could not be converted (unexpected size)")
            if len(d) > cap:
                raise bad("the safe copy of this image would be too large")
            if audit(d):
                raise bad("the safe copy did not pass the privacy check")
            f.unlink()
            self._put(f, d)
            recs.append({"kind": kind, "name": f.name, "bytes": len(d), "sha256": hashlib.sha256(d).hexdigest(), "mime": "image/png" if ext == "png" else "image/jpeg",
                         "width": size[0], "height": size[1], "colour": colour})
        return recs

    # ---- F4-C.3: one frame of a source clip
    def add_still(self, b, p, clip, spec, unchanged):
        """Frame `spec.frame` of `clip` as a picture of project `p`. One decoder call writes the full frame, the preview and the export copy.
        `unchanged()` raises when the clip is no longer the inspected file. Returns the use."""
        with self._one_at_a_time():
            tick = self._admit(STILL_WALL_S)
            unchanged()
            exe = self.ffmpeg or shutil.which("ffmpeg")
            if not exe:
                raise UploadRejected(503, "ffmpeg is not installed: no still can be taken")
            w, hh = spec["size"]
            kinds = (("original", (w, hh), 2, STILL_BYTES), ("preview", fit(w, hh, PREVIEW_SIDE), 4, self.bounds.preview_bytes), ("export", fit(w, hh, EXPORT_SIDE), 2, self.bounds.export_bytes))
            most = sum(min(cap, x * y * 4 + 65536) for _, (x, y), _, cap in kinds)
            pid, iid = new_id("pc"), new_id("im")
            with self.space.reserve(most, SLACK):
                work = self.paths.part_up / pid
                work.mkdir(mode=0o700)
                try:
                    graph, maps, outs = [f"[0:v:0]select=eq(n\\,{spec['frame']}),split=3[a][b][c]"], [], []
                    for lab, (kind, (x, y), q, cap) in zip("abc", kinds):
                        f = work / f"{pid}.{kind}.jpg"
                        graph.append(f"[{lab}]scale={x}:{y}:flags=bicubic+accurate_rnd+full_chroma_int:out_color_matrix=bt601:out_range=pc,setsar=1,format=yuvj444p[{kind}]")
                        maps += ["-map", f"[{kind}]", "-frames:v", "1", "-map_metadata", "-1", "-threads", "1", "-c:v", "mjpeg", "-q:v", str(q), "-fs", str(cap + 4096),
                                 "-f", "image2pipe", "file:" + str(f)]
                        outs.append((kind, f, (x, y), cap))
                    try:
                        self._run([exe, "-hide_banner", "-nostdin", "-v", "error", "-xerror", "-y", "-filter_complex_threads", "1", "-threads", "2", "-protocol_whitelist", "file",
                                   "-f", "mov", "-i", "file:" + str(clip), "-filter_complex", ";".join(graph), *maps], work / "log.txt", [(f, cap) for _, f, _, cap in outs], tick)
                    except v.ValidationError as e:
                        if "damaged" in e.message if hasattr(e, "message") else "damaged" in str(e):
                            raise bad(f"frame {spec['frame']} could not be read from this clip: it does not exist there, or the file is damaged")
                        raise bad(str(e).replace("the image was refused", "no still was taken"))

                    if not all(f.is_file() and f.stat().st_size for _, f, _, _ in outs):
                        raise bad(f"the clip has no frame {spec['frame']}")
                    unchanged()
                    files = self._rebuilt(outs, "jpg", None, "no_profile")
                    sha, ts = files[0]["sha256"], now()

                    def rows(c):
                        if blocked(c, b, spec["clip_sha256"]):  # judged where the use is made (C.1R R1)
                            raise Conflict("permission for this clip was withdrawn; no still can be taken")
                        if c.execute("SELECT 1 FROM pictures WHERE brand_id=? AND sha256=?", (b, sha)).fetchone():
                            raise Conflict("this exact picture is already in the workspace; use that one")
                        c.execute("INSERT INTO pictures (id, brand_id, sha256, orientation, created_at) VALUES (?,?,?,NULL,?)", (pid, b, sha, ts))
                        self._file_rows(c, pid, files, ts)
                        self._use_row(c, iid, b, p, pid, sha, files[0]["bytes"], w, hh, "image/jpeg", spec["filename"], None, ts)
                        c.execute("INSERT INTO picture_stills (picture_id, brand_id, project_id, source, ref, file_name, clip_sha256, clip_identity, frame, time_s, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                                  (pid, b, p, spec["source"], spec["ref"], spec["file_name"], spec["clip_sha256"], json.dumps(spec["identity"]), spec["frame"], spec["time_s"], ts))
                        c.execute("INSERT INTO media_sources (brand_id, sha256, seq, state, origin, creator, found_at, licence_note, certainty, share, output, ai_transfer, note, created_at)"
                                  " VALUES (?,?,1,'active','not_known','','','','not_known','not_known','not_known','no',?,?)", (b, sha, STILL_NOTE, ts))
                    self._publish(work, files, rows, (most, SLACK))
                finally:
                    _rmtree(work)
        return self.get(b, p, iid)

    def _run(self, cmd, log, outs, tick):
        from .footage import resident_bytes
        with open(log, "wb") as err:
            proc = self.child = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err)
        stop = None
        try:
            while True:
                try:
                    proc.wait(self.bounds.poll_s)
                    break
                except subprocess.TimeoutExpired:
                    pass
                tick()
                rss = resident_bytes(proc.pid)
                if rss is None:  # R2: either it has just ended, or it runs without being measured
                    try:
                        proc.wait(0.05)
                        break
                    except subprocess.TimeoutExpired:
                        raise HeavyWork("stopped: the memory use of the image decoder cannot be read. Nothing was stored; try again later")
                if rss > self.bounds.max_rss:
                    stop = "processing needed more than %d MiB of memory" % (self.bounds.max_rss >> 20)
                elif any(f.exists() and f.stat().st_size > cap + 65536 for f, cap in outs):
                    stop = "the safe copy would be too large"
                elif log.stat().st_size > SLACK // 4:
                    stop = "it is damaged and cannot be decoded"
                if stop:
                    raise bad(f"the image was refused: {stop}")
        finally:
            if proc.poll() is None:
                proc.kill()  # our own child, by its handle
                proc.wait()
            self.child = None
        if proc.returncode != 0 or log.stat().st_size:
            raise bad("the image is damaged and cannot be decoded")

    def shutdown(self):
        p = self.child
        if p is not None and p.poll() is None:
            p.kill()  # our own child only

    # ---- files and rows together
    @staticmethod
    def _put(f, data):
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(fd)

    def _sync_dir(self):
        fd = os.open(self.dir, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def _publish(self, work, files, rows, space, pid=None):
        """Files first, then the records in one transaction with a last quota check. Without the records, the next start removes the files.
        F4-C.1R R2, R4: the readings and the free space must still be good now, not only when the work began."""
        why = self._problem()
        if why:
            raise HeavyWork(f"stopped before storing: {why}. Nothing was stored; try again later")
        self.space.recheck(*space)
        self.dir.mkdir(exist_ok=True, mode=0o700)
        moved = []
        try:
            for f in files:
                os.chmod(work / f["name"], 0o400)
                os.replace(work / f["name"], self.dir / f["name"])
                moved.append(self.dir / f["name"])
                self.step("moved " + f["kind"])
            self._sync_dir()
            with self.store._conn() as c:
                c.execute("BEGIN IMMEDIATE")
                try:
                    why = pid and blocked(c, *c.execute("SELECT brand_id, sha256 FROM pictures WHERE id=?", (pid,)).fetchone())
                    if why:
                        raise Conflict(f"this picture was {why} meanwhile; no copy was made")
                    rows(c)
                    if self.store.bytes_in(c)["total"] > self.limits.max_workspace_bytes:
                        raise UploadRejected(507, "the workspace quota would be exceeded")
                    self.step("before commit")
                    c.execute("COMMIT")
                except BaseException:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
        except BaseException:
            for f in moved:
                f.unlink(missing_ok=True)
            raise
        self.step("committed")

    # ---- permanent deletion
    def _impact(self, c, b, pic):
        from .moodboards import images_of
        uses = self._uses(c, pic["id"])
        ids = [u["id"] for u in uses]

        def holding(table, key, number):
            """{record id: {revision}} whose stored content uses the picture (an id typed into a text is not a use)."""
            out = {}
            for i in ids:
                for r in c.execute(f"SELECT {key} AS k, {number} AS n, content FROM {table} WHERE brand_id=? AND instr(content, ?) > 0", (b, i)):
                    ct = json.loads(r["content"])
                    if i in (images_of(ct) if table == "moodboard_revisions" else {cd["image"].get("image_id") for cd in ct["storyboard"]["cards"]}):
                        out.setdefault(r["k"], set()).add(r["n"])
            return out
        boards, plans, cards = [], [], []
        for k, revs in sorted(holding("moodboard_revisions", "board_id", "revision").items()):
            m = c.execute("SELECT project_id, current_revision FROM moodboards WHERE id=?", (k,)).fetchone()
            t = json.loads(c.execute("SELECT content FROM moodboard_revisions WHERE board_id=? AND revision=?", (k, m["current_revision"])).fetchone()[0])["title"]
            boards.append({"id": k, "title": t, "project_id": m["project_id"], "revisions": sorted(revs), "in_current": m["current_revision"] in revs})
        for k, revs in sorted(holding("plan_revisions", "plan_id", "revision").items()):
            r = c.execute("SELECT number, status, project_id, content FROM plans WHERE id=?", (k,)).fetchone()
            names = lambda ct: [cd["id"] for cd in json.loads(ct)["storyboard"]["cards"] if cd["image"].get("image_id") in ids]  # noqa: E731
            plans.append({"id": k, "number": r["number"], "status": r["status"], "project_id": r["project_id"], "revisions": sorted(revs), "cards_now": names(r["content"])})
            ever = {}  # F4-C.1R R5: every card that held it in any revision, also when the card is gone or shows something else now
            for x in c.execute("SELECT revision, content FROM plan_revisions WHERE plan_id=? AND brand_id=?", (k, b)):
                if x["revision"] in revs:
                    for cid in names(x["content"]):
                        ever.setdefault(cid, set()).add(x["revision"])
            cards += [{"plan": k, "id": cid, "revisions": sorted(n)} for cid, n in sorted(ever.items())]
        files = [dict(r) for r in c.execute("SELECT kind, name, bytes FROM picture_files WHERE picture_id=? AND state='present' ORDER BY id", (pic["id"],))]
        return {"picture": pic["id"], "sha256": pic["sha256"], "uses": uses, "boards": boards, "plans": plans, "cards": cards, "files": files, "bytes": sum(f["bytes"] for f in files)}

    @staticmethod
    def _code(impact):
        return hashlib.sha256(json.dumps(impact, sort_keys=True).encode()).hexdigest()

    def _picture(self, c, b, p, iid):
        return dict(c.execute("SELECT * FROM pictures WHERE id=?", (self._use(c, b, p, iid)["picture_id"],)).fetchone())

    @staticmethod
    def _tomb(c, pid):
        r = c.execute("SELECT * FROM picture_deletions WHERE picture_id=?", (pid,)).fetchone()
        return {"deleted": True, "finished": r["finished_at"] is not None, "requested_at": r["requested_at"], "finished_at": r["finished_at"],
                "impact": json.loads(r["impact"]), "limits": LIMITS_OF_DELETION} if r else None

    def deletion(self, b, p, iid):
        self._scope(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN")
            pic = self._picture(c, b, p, iid)
            t = self._tomb(c, pic["id"])
            im = t or self._impact(c, b, pic)
            c.execute("COMMIT")
        return t or {"deleted": False, "impact": im, "code": self._code(im), "confirm_phrase": CONFIRM, "limits": LIMITS_OF_DELETION}

    def delete(self, b, p, iid, body):
        self._scope(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                pic = self._picture(c, b, p, iid)
                v._check_keys(body, ["confirm", "code"], required=("confirm", "code"))
                if not self._tomb(c, pic["id"]):
                    if body["confirm"] != CONFIRM:
                        raise bad(f"permanent deletion needs explicit confirmation (confirm = '{CONFIRM}')")
                    im = self._impact(c, b, pic)
                    if body["code"] != self._code(im):
                        raise Conflict("what this deletion affects has changed since it was shown; nothing was deleted. Look at it again")
                    c.execute("INSERT INTO picture_deletions (picture_id, brand_id, impact, requested_at) VALUES (?,?,?,?)", (pic["id"], b, json.dumps(im), now()))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        self.step("decided")
        self._finish(pic["id"])
        return self.deletion(b, p, iid)

    def _finish(self, pid):
        """Remove the recorded files of a picture whose deletion is decided. Safe to repeat at any point."""
        with self.store._conn() as c:
            for r in c.execute("SELECT id, name FROM picture_files WHERE picture_id=? AND state='present' ORDER BY id", (pid,)).fetchall():
                if not FILE_RX.match(r["name"]):
                    raise RuntimeError("unexpected managed file name")
                (self.dir / r["name"]).unlink(missing_ok=True)
                self.step("unlinked")
                c.execute("UPDATE picture_files SET state='deleted', deleted_at=? WHERE id=? AND state='present'", (now(), r["id"]))
                self.step("file marked")
            if self.dir.is_dir():
                self._sync_dir()
            c.execute("UPDATE picture_deletions SET finished_at=? WHERE picture_id=? AND finished_at IS NULL", (now(), pid))

    # ---- start-up
    def recover(self):
        """Finish decided deletions; remove managed files no record knows (an upload that never finished). Unknown files are only reported."""
        with self.store._conn() as c:
            pend = [r[0] for r in c.execute("SELECT picture_id FROM picture_deletions WHERE finished_at IS NULL")]
        for pid in pend:
            self._finish(pid)
        with self.store._conn() as c:
            known = {r[0] for r in c.execute("SELECT name FROM picture_files WHERE state='present'")}
        removed, there = [], set()
        for f in sorted(self.dir.iterdir()) if self.dir.is_dir() and not self.dir.is_symlink() else []:
            if f.name in known:
                there.add(f.name)
            elif MANAGED_RX.match(f.name) and f.is_file() and not f.is_symlink():
                f.unlink()
                removed.append(f.name)
        return {"deletions_finished": len(pend), "unfinished_files_removed": len(removed), "missing_files": sorted(known - there)[:200]}


class Gone(Conflict):
    """The picture exists as a record only: its permission was withdrawn or it was deleted."""

    def __init__(self, why):
        super().__init__({"withdrawn": "permission for this picture was withdrawn", "deleted": "this picture was permanently deleted"}[why])


def place(c, b, p, pid, filename, origin):
    """(use id, created) of a picture in a scope, inside the caller's WRITE transaction. F4-C.1R R1: the permission is judged here, in the same
    transaction as the new use, so no withdrawal or deletion fits in between."""
    why = blocked(c, b, c.execute("SELECT sha256 FROM pictures WHERE id=? AND brand_id=?", (pid, b)).fetchone()[0])
    if why:
        raise Conflict(f"this picture is {why}; it cannot be placed")
    r = c.execute("SELECT id FROM board_images WHERE picture_id=? AND project_id IS ? ORDER BY rowid LIMIT 1", (pid, p)).fetchone()
    if r:
        return r["id"], False
    u, iid = c.execute("SELECT * FROM board_images WHERE picture_id=? ORDER BY rowid LIMIT 1", (pid,)).fetchone(), new_id("im")
    Pictures._use_row(c, iid, b, p, pid, u["sha256"], u["bytes"], u["width"], u["height"], u["mime"], filename, origin, now())
    return iid, True

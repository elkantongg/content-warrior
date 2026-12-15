"""F4-A technical footage inspection and production gap report (docs/F4A_ACCEPTANCE.md N1-N14, N20).

Inspection measures what a file's container, packet timestamps and file-system entry say. The picture is never decoded and
nothing here knows what a clip shows, whether it is sharp, good, in sync or right for a shot. Sources are existing records only:
an uploaded asset, or a file in the workspace's studio media folder. Files are opened read-only; each inspection is one explicit
founder request, one at a time, bounded in time, memory and output, and refused when a bound or a reading cannot be kept.

The gap report joins W4-B coverage (unchanged) with the inspections. It compares only against what the founder declared: a shot's
duration and the planned outputs' aspect and resolution. A missing target is reported as unknown, never invented.
"""
import ctypes
import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import threading
import time
from dataclasses import dataclass
from fractions import Fraction

from . import media, mp4
from .editing import FILE_RX, MEDIA_EXT, Invalid
from .production import DELIVERABLES, FORMATS, Production
from .resources import memory_pressure, thermal_level, timed
from .store import Conflict, NotFound, new_id, now
from .validation import ValidationError, check_id

INSPECTOR = "cw-footage/2"
RECHECK_S = 0.5
LIST = 100  # files listed per source; a cut is disclosed
SOURCES = ("upload", "studio")
MEASURED, CALCULATED, INFERRED, UNAVAILABLE = "measured", "calculated", "inferred", "unavailable"
HDR = ("smpte2084", "arib-std-b67")
NOTICE = ("Technical facts only: container headers, video timestamps, size and hash. The picture was not decoded. Content Warrior does "
          "not know what a clip shows, whether it is in focus or in sync, or whether it suits a shot.")
STATUSES = ("no_footage", "source_missing", "source_changed", "link_conflict", "not_inspected", "unreadable", "range_outside_source",
            "range_too_short", "format_review", "unconfirmed", "unknown", "compatible")
ORIENTATION = {"16:9": "landscape", "9:16": "portrait", "1:1": "square", "4:5": "portrait"}


@dataclass
class Bounds:
    max_bytes: int = 8 << 30
    hash_s: float = 120.0
    probe_s: float = 30.0
    max_rss: int = 512 << 20
    max_output: int = 4 << 20
    max_packets: int = 20000


class Refused(Conflict):
    """A bound, a tool or a resource reading stopped the inspection: nothing was measured or stored."""


class Unreadable(Exception):
    """The file itself cannot be inspected (corrupt or unsupported). Stored with its reason, without properties."""


# ---------------------------------------------------------------- resource readings (no subprocess)
def resident_bytes(pid):
    """Resident memory of one process (libproc PROC_PIDTASKINFO); None when it cannot be read."""
    try:
        buf = (ctypes.c_uint64 * 12)()  # struct proc_taskinfo is 96 bytes: virtual size, resident size, ...
        n = ctypes.CDLL("/usr/lib/libproc.dylib").proc_pidinfo(pid, 4, ctypes.c_uint64(0), ctypes.byref(buf), 96)
        return int(buf[1]) if n == 96 else None
    except (OSError, AttributeError):
        return None


# ---------------------------------------------------------------- values
def prop(value, basis, source):
    return {"value": value, "basis": basis, "source": source}


def absent(why):
    return prop(None, UNAVAILABLE, why)


def rate(s):
    try:
        f = Fraction(s)
        return f if f > 0 else None
    except (ValueError, ZeroDivisionError, TypeError):
        return None


def _f(x):
    return None if x is None else round(float(x), 4)


def timing_state(pts, complete, nominal=None, average=None):
    """N10. `pts`: integer packet timestamps (any order), or None when they were not measured."""
    if pts is None:
        if nominal and average:
            if abs(nominal - average) / average > Fraction(1, 1000):
                return {"state": "variable_indicated", "basis": INFERRED, "packets": 0, "complete": False}
        return {"state": "unknown", "basis": UNAVAILABLE, "packets": 0, "complete": False}
    n = len(pts)
    pts = sorted(pts)
    if not complete:
        pts = pts[:-32]  # reordered frames at the edge of the sample would look like holes
    iv = sorted(b - a for a, b in zip(pts, pts[1:]))
    out = {"basis": MEASURED, "packets": n, "complete": complete}
    if len(iv) < 3 or iv[0] <= 0:
        return dict(out, state="inconclusive")
    med, spread = iv[len(iv) // 2], iv[-1] - iv[0]
    equal = spread * 50 <= med or (spread <= 1 and med >= 10)
    off = sum(abs(x - med) * 50 > med and not (abs(x - med) <= 1 and med >= 10) for x in iv)
    return dict(out, state="variable_measured" if not equal else "constant_measured" if complete else "constant_in_sample",
                intervals=len(iv), median_ticks=med, min_ticks=iv[0], max_ticks=iv[-1], off_median=off)


def parse(pj):
    """ffprobe JSON -> (video stream index, properties with their basis). Nothing missing is filled in."""
    fmt, streams = pj.get("format") or {}, pj.get("streams") or []
    if "mov" not in str(fmt.get("format_name", "")).split(","):
        raise Unreadable("not an MP4 or MOV file")
    vids = [s for s in streams if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")]
    auds = [s for s in streams if s.get("codec_type") == "audio"]
    if not vids:
        raise Unreadable("no video stream" + (" (audio only)" if auds else ""))
    v, a, hdr = vids[0], auds[0] if auds else None, "container header"

    def field(d, key, cast=str, why="not stated in the file"):
        x = d.get(key)
        try:
            return absent(why) if x in (None, "", "unknown", "N/A") else prop(cast(x), MEASURED, hdr)
        except (TypeError, ValueError):
            return absent("unusable value in the file")

    P = {"container": field(fmt, "format_name"), "major_brand": field(fmt.get("tags") or {}, "major_brand", lambda x: str(x).strip()[:16]),
         "duration_s": field(fmt, "duration", float), "video_duration_s": field(v, "duration", float),
         "video_streams": prop(len(vids), MEASURED, hdr), "audio_streams": prop(len(auds), MEASURED, hdr),
         "video_codec": field(v, "codec_name"), "video_profile": field(v, "profile"), "pixel_format": field(v, "pix_fmt"),
         "width": field(v, "width", int), "height": field(v, "height", int), "frame_count": field(v, "nb_frames", int),
         "coded_width": field(v, "coded_width", int), "coded_height": field(v, "coded_height", int)}
    own = P["video_codec"]["value"] in ("h264", "hevc")  # F4-B.1R FI1: these carry their own size; ffprobe returns that one, not the container's
    for k in ("width", "height"):
        P[k]["source"] = "video stream, after cropping (by ffprobe)" if own else "ffprobe; from the stream or the container"
    for k in ("coded_width", "coded_height"):
        if P[k]["value"]:
            P[k]["source"] = "video stream, before cropping (by ffprobe)"
        else:
            P[k] = absent("not stated by ffprobe")
    if not (P["width"]["value"] or 0) > 0 or not (P["height"]["value"] or 0) > 0 or not P["video_codec"]["value"]:
        raise Unreadable("the video stream has no usable size or codec")
    for k in ("duration_s", "video_duration_s", "frame_count"):
        if P[k]["value"] is not None and not P[k]["value"] > 0:
            P[k] = absent("unusable value in the file")
    nominal, average = rate(v.get("r_frame_rate")), rate(v.get("avg_frame_rate"))
    P["nominal_frame_rate"] = (prop(_f(nominal), INFERRED, "ffprobe's estimate of the base rate") if nominal else absent("not stated in the file"))
    P["average_frame_rate"] = (prop(_f(average), CALCULATED, "average rate (avg_frame_rate) as reported by ffprobe; how it is calculated was not checked") if average else absent("not stated in the file"))
    # rotation and display size
    side = v.get("side_data_list") or []
    rots = [s["rotation"] for s in side if "rotation" in s]
    try:
        rot = float(rots[0]) % 360 if rots else 0.0
        rot = int(rot) if rot == int(rot) else rot
    except (TypeError, ValueError):
        rot = None
    P["rotation"] = (absent("unusable rotation metadata") if rot is None else prop(rot, MEASURED, "display matrix in the container") if rots
                     else prop(0, INFERRED, "no rotation metadata: shown as stored"))
    sar = rate(str(v.get("sample_aspect_ratio", "")).replace(":", "/"))
    P["pixel_aspect"] = prop(str(v["sample_aspect_ratio"]), MEASURED, hdr) if sar else absent("not stated in the file")
    w, h = P["width"]["value"], P["height"]["value"]
    if rot is not None and rot % 90 == 0:
        dw, dh = int(round(w * (sar or 1))), h
        dw, dh = (dh, dw) if rot % 180 else (dw, dh)
        src = "stored size, rotation and pixel shape" if sar else "stored size and rotation; square pixels assumed"
        P["display_width"], P["display_height"] = prop(dw, CALCULATED, src), prop(dh, CALCULATED, src)
        P["orientation"] = prop("landscape" if dw > dh else "portrait" if dh > dw else "square", CALCULATED, "display size")
    else:
        for k in ("display_width", "display_height", "orientation"):
            P[k] = absent("the rotation is not a multiple of 90°" if rot is not None else "unusable rotation metadata")
    for k, key, cast in (("audio_codec", "codec_name", str), ("audio_sample_rate", "sample_rate", int), ("audio_channels", "channels", int),
                         ("audio_layout", "channel_layout", str)):
        P[k] = field(a, key, cast) if a else absent("no audio stream")
    for k in ("color_space", "color_transfer", "color_primaries", "color_range"):
        P[k] = field(v, k)
    P["bit_depth"] = field(v, "bits_per_raw_sample", int)
    tr = P["color_transfer"]["value"]
    P["hdr"] = prop(tr in HDR, INFERRED, "colour transfer tag") if tr else absent("no colour transfer tag")
    dovi = any("DOVI" in str(s.get("side_data_type", "")) for s in side)
    P["dolby_vision"] = prop(True, MEASURED, hdr) if dovi else absent("no Dolby Vision record found")
    return v.get("index", 0), P, nominal, average


def px(size):
    return "×".join("%g" % x for x in size)


def add_container(P, box, why, packets=None):
    """F4-B.1R FI1, FI2: what the container states, beside the stream's own values, and where the two contradict. No value is chosen as right."""
    box = box or {}
    for k, key, src in (("container", "track_size", "track header in the container"), ("sample", "sample_size", "sample description in the container")):
        got = box.get(key)
        for n, side in enumerate(("width", "height")):
            P["%s_%s" % (k, side)] = prop(int(got[n]) if got[n] == int(got[n]) else round(got[n], 3), MEASURED, src) if got else absent(why or "not stated in the file")
    clap = box.get("clean_aperture")
    P["clean_aperture"] = prop(px(clap), MEASURED, "sample description in the container") if clap else absent(why or "not stated in the file")
    w, h, sar = P["width"]["value"], P["height"]["value"], rate(str(P["pixel_aspect"]["value"] or "").replace(":", "/")) or 1
    said, out = [], []
    if box.get("track_size"):
        # the track header states the shown size before rotation: exact, or within rounding (< 1) when pixels are not square
        fits = lambda s: all(a == b if sar == 1 else abs(a - b) < 1 for a, b in zip(box["track_size"], (s[0] * sar, s[1])))  # noqa: E731
        if not fits((w, h)) and not (clap and fits(clap)):
            said.append("the track header says %s" % px(box["track_size"]))
    if box.get("sample_size") and box["sample_size"] != [w, h]:
        said.append("the sample description says %s" % px(box["sample_size"]))
    if said:
        out.append("The file contradicts itself about its size: %s; the video stream says %s%s. Which one a program shows can differ. Content Warrior "
                   "calculates with the stream's size and does not know which is right." % (" and ".join(said), px((w, h)), "" if sar == 1 else " with pixels of %s" % P["pixel_aspect"]["value"]))
    n = P["frame_count"]["value"]
    if packets is not None and n is not None and n != packets:
        out.append("The container lists %d frames; %d were found when reading. An edit list can hide frames." % (n, packets))
    P["contradictions"] = prop(out, CALCULATED, "container and stream values compared") if out else absent(
        "none between the compared values" if box else "not compared: %s" % (why or "the container states nothing"))


def rates(P, t, ticks, tb):
    """F4-B.1R FI3: every frame rate with the way it was worked out. They agree only when all frames last equally long."""
    out = []

    def add(method, value, limit):
        if value:
            out.append({"method": method, "fps": _f(value), "limit": limit})
    add("base rate as reported by ffprobe", P["nominal_frame_rate"]["value"], "ffprobe's estimate; how it is calculated was not checked")
    add("average rate as reported by ffprobe", P["average_frame_rate"]["value"], "how it is calculated was not checked")
    if tb and ticks and t.get("median_ticks"):
        part = "" if t["complete"] else "; only the part that was read"
        m = t["median_ticks"]
        add("median distance between display times", 1 / (m * tb), "the middle value, not necessarily the most common; one tick more or less is %.3g fps%s" % (float(1 / (m * tb) - 1 / ((m + 1) * tb)), part))
        add("from the first to the last display time", (len(ticks) - 1) / ((max(ticks) - min(ticks)) * tb), "an average" + part)
    v = [x["fps"] for x in out]
    t.update(rates=out, rate_range=[min(v), max(v)] if v else None, one_rate=bool(v) and max(v) - min(v) <= min(v) / 1000,
             rate_note="QuickTime may show another number: how it works out a rate is not known.")


# ---------------------------------------------------------------- files
def stat_of(path):
    """(identity, problem). A symlink or anything that is not a regular file is never opened."""
    try:
        st = os.lstat(path)
    except OSError:
        return None, "the file is missing"
    if not stat.S_ISREG(st.st_mode):
        return None, "this is not a regular file"
    return {"dev": st.st_dev, "ino": st.st_ino, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns}, None


def same(a, b):
    return all(a.get(k) == b.get(k) for k in ("dev", "ino", "size", "mtime_ns", "ctime_ns"))


def replaced(a, b):
    """The content may differ. A change of ctime or device only (permissions, a restart) makes a result stale, not the file changed."""
    return any(a.get(k) != b.get(k) for k in ("ino", "size", "mtime_ns"))


class Footage:
    def __init__(self, store, paths=None, editing=None, bounds=None, ffprobe=None, pressure=memory_pressure, thermal=thermal_level):
        self.store, self.paths, self.editing = store, paths, editing
        self.bounds, self._ffprobe, self.pressure, self.thermal = bounds or Bounds(), ffprobe, pressure, thermal
        self.proc, self.proc_lock = None, threading.Lock()
        self.level, self.read_at = None, 0.0

    def _steady(self):
        """F4-B.0 K1: pressure is read again while a file is read, at most every 0.5 s. Above the starting level, the inspection ends.
        F4-B.1R RS4: any thermal pressure ends it too."""
        if self.level is None or time.time() - self.read_at < RECHECK_S:
            return None
        try:
            x, hot = timed(lambda: (self.pressure(), self.thermal()))
        except Exception as e:  # noqa: BLE001 - F4-B.1R.1 RG1: an inspection that cannot be watched ends
            return "resource readings failed (%s)" % type(e).__name__
        finally:
            self.read_at = time.time()
        if x is None or x > self.level:
            return "memory pressure %s during the inspection" % ("could not be read" if x is None else "rose")
        return None if hot == 0 else "the thermal level %s during the inspection" % ("could not be read" if hot is None else "rose to %d" % hot)

    # ---- which file (N1): ids and plain names of existing records; a path is never accepted
    def locate(self, b, p, source, ref):
        if source == "upload":
            try:
                a = self.store.get_asset(b, p, check_id(ref, "as"))
            except ValidationError:
                raise NotFound("asset")
            return self.paths.original(a), a["original_filename"], a["sha256"]
        if source == "studio":
            if not isinstance(ref, str) or not FILE_RX.match(ref) or ".." in ref or not ref.lower().endswith(MEDIA_EXT) or not self.editing:
                raise NotFound("footage file")
            d = self.editing.media_dir(b)
            if os.path.realpath(d) != os.path.join(os.path.realpath(d.parent), d.name):  # the workspace folder itself may not be a link
                raise NotFound("footage file")
            return d / ref, ref, None
        raise Invalid("source must be one of %s" % (SOURCES,))

    def latest(self, c, b, p, source, ref):
        """Studio files belong to the workspace; uploads to one project."""
        r = c.execute("SELECT * FROM footage_inspections WHERE brand_id=? AND source=? AND ref=?" +
                      (" AND project_id=?" if source == "upload" else "") + " ORDER BY seq DESC LIMIT 1",
                      (b, source, ref) + ((p,) if source == "upload" else ())).fetchone()
        return self._row(r) if r else None

    @staticmethod
    def _row(r):
        d = dict(r)
        for k in ("identity", "properties", "timing", "resources"):
            d[k] = json.loads(d[k]) if d[k] else None
        return d

    def file_state(self, c, b, p, source, ref):
        """Where this file stands now. One lstat; the file is not opened."""
        path, name, recorded = self.locate(b, p, source, ref)
        ident, problem = stat_of(path)
        ins = self.latest(c, b, p, source, ref)
        out = {"source": source, "ref": ref, "file_name": name, "bytes": ident["size"] if ident else None, "inspection": ins, "reason": None,
               "unconfirmed": False}
        if problem:
            out.update(state="missing", reason=problem)
        elif ident["size"] > self.bounds.max_bytes:
            out.update(state="too_large", reason="larger than the inspection limit of %d GiB" % (self.bounds.max_bytes >> 30))
        elif not ins:
            out.update(state="not_inspected", reason="not inspected yet")
        elif replaced(ins["identity"], ident):
            out.update(state="changed", reason="the file on disk is not the one that was inspected (its size, date or file number changed)")
        elif not same(ins["identity"], ident) and ins["inspector"] == INSPECTOR:  # F4-B.1R FI4
            out.update(state="stale", unconfirmed=True, reason="the content was not confirmed again: only the file's change time moved since the inspection, as "
                       "when another app opens it")
        elif ins["inspector"] != INSPECTOR:
            out.update(state="stale", reason="the earlier inspection can no longer be confirmed for this file: inspect it again")
        elif recorded and ins["identity"]["sha256"] != recorded:
            out.update(state="changed", reason="the file no longer matches the hash recorded at upload")
        elif ins["status"] == "unreadable":
            out.update(state="unreadable", reason=ins["reason"])
        else:
            out.update(state="inspected")
        return out

    # ---- inspection (N2-N8)
    def inspect(self, b, p, body):
        if not isinstance(body, dict) or set(body) != {"source", "ref"}:
            raise Invalid("body: {source, ref}")
        self.store.get_project(b, p)
        source, ref = body["source"], body["ref"]
        path, name, _ = self.locate(b, p, source, ref)
        with self.store._conn() as c:
            st = self.file_state(c, b, p, source, ref)
        if st["state"] in ("missing", "too_large"):
            raise Refused("not inspected: %s" % st["reason"])
        ins = st["inspection"]
        try:
            level, hot = timed(lambda: (self.pressure(), self.thermal()))
        except Exception as e:  # noqa: BLE001
            raise Refused("not inspected: resource readings failed (%s)" % type(e).__name__)
        if st["state"] in ("inspected", "unreadable") and not (
                ins["timing"] and ins["timing"].get("skipped") and level == 1):  # headers only under pressure: measure fully now
            return dict(st, reused=True)
        if level is None or level >= 4:
            raise Refused("not inspected: memory pressure is %s. Close something and try again." % ("critical" if level else "unreadable"))
        if hot != 0:
            raise Refused("not inspected: %s. Try again later." % ("the thermal level cannot be read" if hot is None else "the computer is warm (thermal level %d)" % hot))
        probe = self._ffprobe or shutil.which("ffprobe")
        if not probe:
            raise Refused("not inspected: ffprobe is not installed")
        if not media.GATE.try_inspect():
            raise Refused("not inspected: another media operation is running (upload check, analysis, frame, render or inspection)")
        t0 = time.time()
        self.level, self.read_at = level, t0
        try:
            before, problem = stat_of(path)
            if problem:
                raise Refused("not inspected: %s" % problem)
            sha = self._hash(path, before)
            status, reason, P, timing, kept = "inspected", None, None, None, None
            if st["unconfirmed"] and sha == ins["identity"]["sha256"] and not (ins["timing"] or {}).get("skipped"):
                kept, status, reason, P, timing = ins["id"], ins["status"], ins["reason"], ins["properties"], ins["timing"]  # FI4: the same bytes
            else:
                try:
                    P, timing = self._measure(probe, path, level)
                except Unreadable as e:
                    status, reason = "unreadable", str(e)
            after, problem = stat_of(path)
            if problem or not same(before, after):
                raise Refused("not inspected: the file changed while it was being read")
        finally:
            media.GATE.done_inspecting()
        if P:
            P["bytes"] = prop(before["size"], MEASURED, "file system")
            P["sha256"] = prop(sha, MEASURED, "all bytes of the file")
        rid = new_id("fi")
        with self.store._conn() as c:
            c.execute("INSERT INTO footage_inspections (id, brand_id, project_id, source, ref, file_name, status, reason, identity, properties,"
                      " timing, inspector, resources, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (rid, b, p, source, ref, name, status, reason, json.dumps(dict(before, sha256=sha)), json.dumps(P) if P else None,
                       json.dumps(timing) if timing else None, INSPECTOR,
                       json.dumps({"wall_s": round(time.time() - t0, 3), "memory_pressure": level, **({"facts_from": kept} if kept else {})}), now()))
            return dict(self.file_state(c, b, p, source, ref), reused=False, confirmed=bool(kept))

    def _hash(self, path, ident):
        h, t0 = hashlib.sha256(), time.time()
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "rb") as f:
            if os.fstat(fd).st_ino != ident["ino"]:
                raise Refused("not inspected: the file changed while it was being read")
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
                if time.time() - t0 > self.bounds.hash_s:
                    raise Refused("not inspected: reading the file took longer than %g s" % self.bounds.hash_s)
                why = self._steady()
                if why:
                    raise Refused("not inspected: %s" % why)
        return h.hexdigest()

    def _measure(self, probe, path, level):
        try:
            media.check_box_structure(path)
        except media.UploadRejected as e:
            raise Unreadable(e.message)
        base = [probe, "-v", "error", "-threads", "1", "-protocol_whitelist", "file", "-f", "mov"]
        src = "file:" + os.path.abspath(path)
        rc, out = self._run(base + ["-show_streams", "-show_format", "-of", "json", src])
        if rc != 0:
            raise Unreadable("the file is not a readable MP4 or MOV video (corrupt or unsupported)")
        try:
            pj = json.loads(out)
        except ValueError:
            raise Unreadable("the file's metadata could not be read")
        idx, P, nominal, average = parse(pj)
        stream = next(s for s in pj["streams"] if s.get("index", 0) == idx)
        try:
            track = int(str(stream.get("id")), 0)
        except ValueError:
            track = None
        box, why = mp4.video_track(path, track)
        add_container(P, box, why)
        if level != 1:
            return P, dict(timing_state(None, False, nominal, average), skipped="memory pressure was elevated: timestamps not measured")
        n = self.bounds.max_packets
        rc, out = self._run(base + ["-select_streams", str(idx), "-show_entries", "packet=pts", "-read_intervals", "%%+#%d" % (n + 1),
                                    "-of", "csv=p=0", src])
        vals = [x.strip(", ") for x in out.decode("ascii", "replace").split("\n") if x.strip(", ")]
        if rc != 0 or any(not x.lstrip("-").isdigit() for x in vals):
            return P, {"state": "inconclusive", "basis": UNAVAILABLE, "packets": len(vals), "complete": False}
        ticks = [int(x) for x in vals[:n]]
        t = timing_state(ticks, len(vals) <= n, nominal, average)
        if t["complete"]:
            add_container(P, box, why, len(ticks))
        tb = rate(stream.get("time_base"))
        rates(P, t, ticks, tb)
        if tb and t.get("median_ticks"):
            t.update({k + "_interval_ms": round(float(t[k + "_ticks"] * tb * 1000), 3) for k in ("median", "min", "max")})
        return P, t

    def _run(self, cmd):
        """One bounded child in its own process group. A breach ends that group only, and nothing is measured."""
        bd = self.bounds
        with self.proc_lock:
            proc = self.proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                start_new_session=True)
        buf, over = bytearray(), threading.Event()

        def read():
            while True:
                x = proc.stdout.read1(65536)
                if not x:
                    return
                if len(buf) + len(x) > bd.max_output:
                    over.set()
                    return
                buf.extend(x)
        th = threading.Thread(target=read, daemon=True)
        th.start()
        t0, blind, why = time.time(), 0, None
        try:
            while proc.poll() is None:
                rss = resident_bytes(proc.pid)
                blind = blind + 1 if rss is None else 0
                if time.time() - t0 > bd.probe_s:
                    why = "reading the file's metadata took longer than %g s" % bd.probe_s
                elif rss is not None and rss > bd.max_rss:
                    why = "reading the file's metadata used more than %d MiB of memory" % (bd.max_rss >> 20)
                elif over.is_set():
                    why = "the file's metadata is larger than the inspection limit"
                elif blind >= 20 and proc.poll() is None:
                    why = "memory use could not be monitored"
                else:
                    why = self._steady()
                if why:
                    break
                time.sleep(0.02)
        finally:
            if proc.poll() is None:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)  # our own child, started above as its group's leader
                except (ProcessLookupError, PermissionError):
                    proc.kill()
                proc.wait()
            th.join(5)
            proc.stdout.close()
            with self.proc_lock:
                self.proc = None
        if why or over.is_set():
            raise Refused("not inspected: %s" % (why or "the file's metadata is larger than the inspection limit"))
        return proc.returncode, bytes(buf)

    def shutdown(self):
        with self.proc_lock:
            if self.proc is not None and self.proc.poll() is None:
                self.proc.kill()

    # ---- lists (GET: lstat only)
    def files(self, c, b, p, imported):
        out, total = [], 0
        ups = c.execute("SELECT id FROM assets WHERE brand_id=? AND project_id=? ORDER BY created_at DESC LIMIT ?", (b, p, LIST)).fetchall()
        total += c.execute("SELECT count(*) FROM assets WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        out += [dict(self.file_state(c, b, p, "upload", r["id"]), imported_as=None) for r in ups]
        if self.editing:
            by = {a["file"]: aid for aid, a in imported.items() if a["file"]}
            d = self.editing.media_dir(b)
            names = {f.name for f in d.iterdir() if f.suffix.lower() in MEDIA_EXT and FILE_RX.match(f.name)} if d.is_dir() and not d.is_symlink() else set()
            names = sorted(names | {n for n in by if FILE_RX.match(n) and n.lower().endswith(MEDIA_EXT)}, key=lambda n: (n not in by, n))
            total += len(names)
            for n in names[:LIST]:
                try:
                    out.append(dict(self.file_state(c, b, p, "studio", n), imported_as=by.get(n)))
                except NotFound:
                    pass
        return out, total

    def state(self, b, p):
        self.store.get_project(b, p)
        pr = Production(self.store, self.editing)
        with self.store._conn() as c:
            plan, bind = pr._ref_plan(c, b, p), pr._binding(c, b, p)
            imported = pr._imported(c, bind)
            files, total = self.files(c, b, p, imported)
            return {"files": files, "files_total": total, "notice": NOTICE,
                    "limits": {"max_bytes": self.bounds.max_bytes, "probe_s": self.bounds.probe_s, "hash_s": self.bounds.hash_s},
                    "report": self._report(c, pr, b, p, plan, bind, imported)}

    # ---- gap report (N12-N14)
    def _report(self, c, pr, b, p, plan, bind, imported):
        if not plan:
            return {"available": False, "reason": "No plan in this project. That is fine: files can be inspected without one, and a gap report "
                    "appears once a plan has shots.", "shots": [], "totals": {}}
        r = c.execute("SELECT deliverables FROM plans WHERE id=? AND brand_id=?", (plan["id"], b)).fetchone()
        outputs = [d for d in json.loads(r["deliverables"]) if d["key"] in DELIVERABLES]
        shots, _ = pr._coverage(c, b, p, plan, bind, imported)
        uses = {}
        for s in shots:
            if s["link"]:
                uses.setdefault(s["link"]["asset_id"], []).append(s)
        rows = [self._shot(c, b, p, s, outputs, uses) for s in shots]
        return {"available": True, "plan": {k: plan[k] for k in ("id", "number", "status", "revision")}, "shots": rows,
                "totals": {k: sum(x["status"] == k for x in rows) for k in STATUSES},
                "targets": [{"key": d["key"], "label": DELIVERABLES[d["key"]], "aspect": d.get("aspect"), **({k: FORMATS[d["key"]][k] for k in ("width", "height")}
                             if d["key"] in FORMATS else {"width": None, "height": None})} for d in outputs],
                "note": "Compared only with what this plan declares. Technically compatible does not mean the footage is right for the shot."}

    def _shot(self, c, b, p, s, outputs, uses):
        F, ln = [], s["link"]

        def add(status, text, **kw):
            F.append(dict(kw, status=status, text=text))
        out = {"shot_id": s["shot_id"], "subject": s["subject"], "scene": s["scene"], "planned_s": s["duration_s"], "coverage": s["coverage"],
               "file": None, "selected": None}
        if not ln:
            add("no_footage", "No footage is linked to this shot.")
            return self._done(out, F)
        asset = ln["asset"]
        if s["coverage"] in ("stale", "unavailable"):
            add("link_conflict", {"stale": "The shot changed after its footage was linked. Confirm the link again.",
                                  "unavailable": "The linked footage is not imported into this project's Resolve project."}[s["coverage"]])
        st = None
        if asset and asset["file"]:
            try:
                st = self.file_state(c, b, p, "studio", asset["file"])
            except NotFound:
                pass
        if not st:
            add("unknown", "Content Warrior has no file name for this footage, so it cannot be inspected.")
            return self._done(out, F)
        out["file"] = {k: st[k] for k in ("source", "ref", "state", "reason")}
        if st["state"] == "missing":
            add("source_missing", "%s: %s." % (asset["file"], st["reason"]))
        elif st["state"] == "changed":
            add("source_changed", "%s: %s. Inspect it again and check the link." % (asset["file"], st["reason"]))
        elif st["state"] == "not_inspected" or st["state"] == "stale" and not st["unconfirmed"]:
            add("not_inspected", "%s: %s." % (asset["file"], st["reason"].split(":")[0]))
        elif st["state"] in ("unreadable", "too_large"):
            add("unreadable", "%s: %s." % (asset["file"], st["reason"]))
        elif st["unconfirmed"] and st["inspection"]["status"] == "unreadable":
            add("unreadable", "%s: %s." % (asset["file"], st["inspection"]["reason"]))
        else:
            if st["unconfirmed"]:
                add("unconfirmed", "%s: %s. The facts below are from before. Inspect it again: the content is read once and compared." % (asset["file"], st["reason"]))
            r = c.execute("SELECT identity FROM footage_inspections WHERE brand_id=? AND source='studio' AND ref=? ORDER BY (created_at <= ?) DESC,"
                          " CASE WHEN created_at <= ? THEN -seq ELSE seq END LIMIT 1", (b, asset["file"], ln["created_at"], ln["created_at"])).fetchone()
            if json.loads(r["identity"])["sha256"] != st["inspection"]["identity"]["sha256"]:
                add("source_changed", "%s has different content from when it was linked. Check the frames and link it again." % asset["file"])
        P = st["inspection"]["properties"] if st["state"] == "inspected" or st["unconfirmed"] else None
        val = (lambda k: P[k]["value"]) if P else (lambda k: None)
        # the selected range: frames as Resolve counts them
        fps, frames = rate(str(asset["fps"] or "")), asset["frames"]
        sel = out["selected"] = {"src_in": ln["src_in"], "src_out": ln["src_out"], "frames": ln["src_out"] - ln["src_in"],
                                 "seconds": _f((ln["src_out"] - ln["src_in"]) / fps) if fps else None, "basis": CALCULATED,
                                 "source_frames": val("frame_count"), "source_s": val("video_duration_s") or val("duration_s"), "resolve_fps": _f(fps)}
        if P and frames is not None and val("frame_count") is not None and abs(frames - val("frame_count")) > 1:
            add("link_conflict", "Resolve counts %d frames in %s; the file says %d. The linked frame numbers may not mean the same frames."
                % (frames, asset["file"], val("frame_count")), planned=frames, found=val("frame_count"))
        limit = val("frame_count") if val("frame_count") is not None else frames
        if s["coverage"] == "out_of_range" or (limit is not None and ln["src_out"] > limit):
            add("range_outside_source", "The linked range ends at frame %d, after the end of the clip (%s frames)." % (ln["src_out"], limit),
                planned=ln["src_out"], found=limit)
        if s["duration_s"] is None:
            add("unknown", "The shot has no planned duration, so the length of the range cannot be judged.")
        elif not fps:
            add("unknown", "The clip's frame rate in Resolve is not known, so the range has no length in seconds.")
        else:
            short = Fraction(str(s["duration_s"])) - Fraction(sel["frames"]) / fps
            if short > 1 / fps:
                add("range_too_short", "The linked range is %.2f s; the shot is planned at %.2f s (%.2f s short)." % (sel["seconds"], s["duration_s"], short),
                    planned=s["duration_s"], found=sel["seconds"])
            elif -short > 1 / fps:
                add("note", "The linked range is %.2f s longer than planned." % float(-short))
        other = [x["shot_id"] for x in uses.get(ln["asset_id"], []) if x["shot_id"] != s["shot_id"]
                 and x["link"]["src_in"] < ln["src_out"] and ln["src_in"] < x["link"]["src_out"]]
        if other:
            add("note", "The same frames are also linked to %s." % ", ".join(other))
        declared = [(d, ORIENTATION[d["aspect"]]) for d in outputs if d.get("aspect")]
        if not declared:
            add("unknown", "The plan declares no video output shape, so orientation and size cannot be judged.")
        if P:
            self._format(add, P, val, st["inspection"]["timing"] or {}, declared, fps)
        return self._done(out, F)

    @staticmethod
    def _format(add, P, val, timing, declared, fps):
        o, dw, dh = val("orientation"), val("display_width"), val("display_height")
        for text in val("contradictions") or ():
            add("format_review", text)
        if o is None:
            add("format_review", "The clip's display shape cannot be worked out: %s." % P["orientation"]["source"])
        for d, want in declared if o else ():
            f = FORMATS.get(d["key"])
            if o != want:
                add("format_review", "The clip is %s (%d×%d); %s is %s." % (o, dw, dh, DELIVERABLES[d["key"]], want), planned=want, found=o)
            elif f and (dw < f["width"] or dh < f["height"]):
                add("format_review", "The clip is %d×%d, smaller than %s." % (dw, dh, DELIVERABLES[d["key"]]), planned=[f["width"], f["height"]], found=[dw, dh])
            elif abs(Fraction(dw, dh) / Fraction(*map(int, d["aspect"].split(":"))) - 1) > Fraction(1, 100):
                add("note", "The clip's shape (%d×%d) is not exactly %s: part of the picture is cropped or bars appear." % (dw, dh, d["aspect"]))
        ts = timing.get("state")
        if ts in ("variable_measured", "variable_indicated"):
            add("format_review", "The frame rate %s variable. Check movement and sound sync in Resolve: metadata cannot show sync."
                % ("is" if ts == "variable_measured" else "may be"), found=ts)
        elif ts != "constant_measured":
            add("note", "Whether the frame rate is constant is not established (%s)." % str(ts).replace("_", " "))
        avg = val("average_frame_rate")
        if fps and avg and abs(float(fps) - avg) / avg > 0.001:
            add("format_review", "Resolve reads this clip at %g fps; the file averages %g fps (as reported by ffprobe)." % (float(fps), avg), planned=float(fps), found=avg)
        if val("hdr"):
            add("format_review", "The clip is tagged HDR (%s). Colour needs checking in Resolve." % val("color_transfer"))
        if val("pixel_aspect") not in (None, "1:1"):
            add("format_review", "The clip has non-square pixels (%s)." % val("pixel_aspect"))
        if val("audio_streams") == 0:
            add("note", "The clip has no sound.")
        if val("video_streams") > 1:
            add("note", "The file has %d video streams. The first one was inspected." % val("video_streams"))

    @staticmethod
    def _done(out, F):
        got = {f["status"] for f in F}
        out["status"] = next((k for k in STATUSES if k in got), "compatible")
        return dict(out, findings=sorted(F, key=lambda f: STATUSES.index(f["status"]) if f["status"] in STATUSES else 99))

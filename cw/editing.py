"""W3-B Editing Studio (docs/W3B_ACCEPTANCE.md): CW's side of the Resolve bridge v2.3.

Resolve is the authoritative timeline and renderer. This module never holds an editable timeline: it reads snapshots from the
bridge, keeps them as immutable evidence, sends explicit founder operations against the revision on screen, records what
happened, and verifies renders before they become deliverables. Nothing here is AI and nothing runs on its own.

Enforced here, in code: workspace scope (every query names brand and project), explicit binding, CW-side staleness check
(the bridge checks Resolve's live revision as well), request-id idempotency, ripple and replacement confirmations bound to a
digest of what was disclosed, a reconciliation block after any uncertain outcome, render verification before a deliverable
exists. CW never ends a process: the only signal it sends is the existence probe (signal 0).
"""
import contextlib
import hashlib
import http.client
import json
import os
import re
import secrets
import sqlite3
import subprocess
import tempfile
import threading
import time
from fractions import Fraction
from pathlib import Path

from . import resources
from .media import GATE, HeavyWork
from .store import Conflict, NotFound, new_id, now

BRIDGE_VERSION = "2.4."  # compatible bridge versions (prefix)
DEFAULT_ROOT = Path.home() / "Movies" / "CW-W3B"
STILL_EXPORT_LIVE_VERIFIED = False  # set only from the W3-B live run (L9); until then the studio does not offer the still
UNPROTECTED = ["grades and node graphs", "effects and OFX", "retime/speed", "audio levels, fades and keyframes", "transitions",
               "Fusion comp internals", "any item state this API does not expose"]
COPIED = ["transform, crop and composite properties (read back)", "clip colour", "enabled state", "link group (relinked)"]
ID_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
UID_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
FILE_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")
REQ_RX = re.compile(r"^er_[0-9a-f]{16}$")
REV_RX = re.compile(r"^[0-9a-f]{64}$")
STILL_RX = re.compile(r"^still-[0-9a-f]{12}\.png$")
MEDIA_EXT = (".mp4", ".mov")
OPS = ("place_clip", "add_track", "remove_items", "trim_item", "move_item", "split_item", "import_assets", "build_timeline",
       "render", "revert_placement")
REPLACE_OPS = ("trim_item", "move_item", "split_item")
NO_UNDO = ("The Resolve scripting API has no undo. This operation's pre-operation revision and snapshot are kept; Resolve's "
           "own Edit > Undo may or may not include scripted changes (not verified).")


class Invalid(ValueError):
    """400: request does not match the schema. Raised before any bridge contact."""


class BridgeDown(Exception):
    """Nothing was sent to the bridge."""


class BridgeLost(Exception):
    """The request was sent and no answer arrived: the outcome is unknown."""


class Busy(Conflict):
    pass


class Needs(Conflict):
    """409 carrying data the founder must see before deciding (stale diff, ripple impact, replacement disclosure)."""

    def __init__(self, msg, **data):
        super().__init__(msg)
        self.data = data


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


# ---------------------------------------------------------------- pure snapshot helpers (no Resolve, no DB)
def by_uid(snap):
    out = {}
    for key, tr in (snap or {}).get("tracks", {}).items():
        for uid, d in zip(snap.get("item_unique_ids", {}).get(key, []), tr["items"]):
            out[uid] = d
    return out


def diff(before, after):
    """Readback of changes between two snapshots, by Resolve unique id (same algorithm as exp 008 readback.py). It only
    sees what the snapshot covers: grades, effects, retime, audio levels and transitions are invisible to it."""
    b, a = by_uid(before), by_uid(after)
    changed = {}
    for u in sorted(set(b) & set(a)):
        fields = sorted(k for k in set(b[u]) | set(a[u]) if b[u].get(k) != a[u].get(k))
        if fields:
            changed[u] = {"name": a[u].get("name"), "track": a[u].get("track"),
                          "fields": {k: [b[u].get(k), a[u].get(k)] for k in fields}}
    tracks = {}
    for k in sorted(set(before["tracks"]) | set(after["tracks"])):
        tb, ta = before["tracks"].get(k), after["tracks"].get(k)
        if tb is None or ta is None:
            tracks[k] = "added" if tb is None else "removed"
            continue
        f = {x: [tb.get(x), ta.get(x)] for x in ("name", "enabled", "locked") if tb.get(x) != ta.get(x)}
        if f:
            tracks[k] = f
    settings = {k: [before["settings"].get(k), after["settings"].get(k)]
                for k in sorted(set(before["settings"]) | set(after["settings"]))
                if before["settings"].get(k) != after["settings"].get(k)}
    out = {"added": {u: a[u] for u in sorted(set(a) - set(b))}, "removed": {u: b[u] for u in sorted(set(b) - set(a))},
           "changed": changed, "tracks": tracks, "settings": settings,
           "markers_changed": before.get("markers") != after.get("markers"),
           "length": [before.get("length"), after.get("length")]}
    out["any"] = bool(out["added"] or out["removed"] or changed or tracks or settings or out["markers_changed"]
                      or before.get("length") != after.get("length"))
    out["revision_changed"] = before.get("revision") != after.get("revision")
    if before.get("unique_id") != after.get("unique_id"):  # F4-B.1R.1 BD2: another timeline with the same name
        out["any"], out["timeline_replaced"] = True, [before.get("unique_id"), after.get("unique_id")]
    return out


def tl_fps(snap):
    try:
        return float(snap["settings"]["timelineFrameRate"])
    except (KeyError, TypeError, ValueError):
        return None


def link_group(snap, uid):
    """(uids of the link group, problem or None). Partners are recorded by position (`A1@376`) in the snapshot."""
    items = by_uid(snap)
    d = items[uid]
    pos = {"%s@%s" % (x["track"], x["start"]): u for u, x in items.items()}
    linked = d.get("linked")
    if not isinstance(linked, list):
        return [uid], "link group unreadable (%r)" % (linked,)
    group, prob = {uid}, None
    for p in linked:
        if p not in pos:
            prob = "linked partner %s is not on this timeline" % p
        else:
            group.add(pos[p])
    return sorted(group), prob


def ripple_impact(snap, uids):
    """Predicted effect of a ripple removal, from the W3-A live observation: every item on EVERY track that starts at or
    after a removed range moves left by that range's length. Items that straddle a removed range on another track were not
    observed live: they are listed as `unobserved` and Resolve decides."""
    items = by_uid(snap)
    spans = sorted({(items[u]["start"], items[u]["end"]) for u in uids})
    shifts, unobserved = [], []
    for u, d in sorted(items.items(), key=lambda kv: (kv[1]["track"], kv[1]["start"])):
        if u in uids:
            continue
        sh = sum(e - b for b, e in spans if e <= d["start"])
        if sh:
            shifts.append({"unique_id": u, "name": d["name"], "track": d["track"], "from": d["start"], "to": d["start"] - sh})
        if any(d["start"] < e and b < d["end"] for b, e in spans):  # overlaps a removed range on another track
            unobserved.append({"unique_id": u, "name": d["name"], "track": d["track"], "start": d["start"], "end": d["end"]})
    tracks = sorted({s["track"] for s in shifts})
    removed_tracks = sorted({items[u]["track"] for u in uids})
    imp = {"revision": snap["revision"], "removed": sorted(uids), "removed_ranges": [list(s) for s in spans],
           "shifts": shifts, "tracks_shifted": tracks, "other_tracks_shifted": [t for t in tracks if t not in removed_tracks],
           "unobserved": unobserved,
           "basis": "W3-A live run 20261207-193901: a ripple delete moved later items on every track (V1, V2, A1, A2). "
                    "This is a prediction; the observed shift is reported after the operation."}
    imp["digest"] = digest({k: v for k, v in imp.items() if k != "basis"})
    return imp


def replacement_disclosure(snap, op, args, assets):
    """Eligibility and disclosure for an explicit item replacement (trim/move/split). `assets` = registry assets by id."""
    items = by_uid(snap)
    uid = args["unique_id"]
    if uid not in items:
        raise Needs("item not on the timeline revision shown", reasons=["item %s not in snapshot" % uid])
    ref = items[uid]
    group, prob = link_group(snap, uid)
    reasons = [prob] if prob else []
    members = [items[u] for u in group if u in items]
    for d in members:
        st = d.get("state") or {}
        if any(isinstance(v, str) for v in st.values()):
            reasons.append("%s: item-level state unreadable %r" % (d["track"], st))
        if st.get("fusion_comps"):
            reasons.append("%s: has a Fusion composition" % d["track"])
        if st.get("takes"):
            reasons.append("%s: has takes" % d["track"])
        if st.get("flags"):
            reasons.append("%s: has flags %s" % (d["track"], st["flags"]))
        if isinstance(st.get("versions"), int) and st["versions"] > 1:
            reasons.append("%s: has %d colour versions" % (d["track"], st["versions"]))
        if d.get("markers"):
            reasons.append("%s: has %d item marker(s)" % (d["track"], len(d["markers"])))
        if d.get("asset_id") is None:
            reasons.append("%s: not a registered asset (title, generator or foreign media)" % d["track"])
        if snap["tracks"].get(d["track"], {}).get("locked") is not False:
            reasons.append("%s: track is locked or its lock state is unreadable" % d["track"])
        if (d["asset_id"], d["start"], d["end"], d["source_start"]) != (ref["asset_id"], ref["start"], ref["end"], ref["source_start"]):
            reasons.append("link group is not one source range at one position")
    a = assets.get(ref.get("asset_id")) or {}
    try:
        same_rate = abs(float(a.get("fps")) - tl_fps(snap)) < 1e-6
    except (TypeError, ValueError):
        same_rate = False
    if not same_rate:
        reasons.append("clip rate %r differs from timeline rate %r: exact frame mapping is unverified" % (a.get("fps"), tl_fps(snap)))
    if op == "trim_item":
        if args["new_end"] <= args["new_start"]:
            raise Invalid("new_end must be > new_start")
        src_in = ref["source_start"] + args["new_start"] - ref["start"]
        pieces = [{"start": args["new_start"], "src_in": src_in, "src_out": src_in + args["new_end"] - args["new_start"]}]
    elif op == "move_item":
        pieces = [{"start": args["new_start"], "src_in": ref["source_start"], "src_out": ref["source_start"] + ref["end"] - ref["start"]}]
    else:
        if not ref["start"] < args["at"] < ref["end"]:
            raise Invalid("split point must be strictly inside the item")
        cut = ref["source_start"] + args["at"] - ref["start"]
        pieces = [{"start": ref["start"], "src_in": ref["source_start"], "src_out": cut},
                  {"start": args["at"], "src_in": cut, "src_out": ref["source_start"] + ref["end"] - ref["start"]}]
    frames = None
    try:
        frames = int(float(a.get("frames")))
    except (TypeError, ValueError):
        pass
    for pc in pieces:
        if pc["src_in"] < 0 or (frames and pc["src_out"] > frames) or pc["start"] < 0:
            reasons.append("piece %r is outside the source media or before the timeline start" % pc)
        for d in members:
            for u, x in items.items():
                if u not in group and x["track"] == d["track"] and x["start"] < pc["start"] + pc["src_out"] - pc["src_in"] \
                        and pc["start"] < x["end"]:
                    reasons.append("%s: new range [%d,%d) overlaps %s; overwrite is not offered"
                                   % (d["track"], pc["start"], pc["start"] + pc["src_out"] - pc["src_in"], x["name"]))
    disc = {"revision": snap["revision"], "op": op, "unique_id": uid, "params": {k: v for k, v in args.items() if k != "unique_id"},
            "group": [{"unique_id": u, "track": items[u]["track"], "name": items[u]["name"]} for u in group if u in items],
            "pieces": pieces, "eligible": not reasons, "reasons": sorted(set(reasons)),
            "identity_change": "Every item in the link group is deleted and new items are placed: Resolve unique ids change.",
            "copied_and_read_back": COPIED, "not_preserved_unverifiable": UNPROTECTED}
    disc["digest"] = digest(disc)
    return disc


# ---------------------------------------------------------------- bridge client
class BridgeClient:
    """Loopback HTTP client for bridge v2.3. One lock serialises every call (the bridge is single-threaded on purpose)."""

    def __init__(self, root):
        self.root = Path(root)
        self.lock = threading.Lock()
        self.activity = None  # what holds the lock (e.g. "render er_…")

    def cfg(self):
        try:
            c = json.loads((self.root / "bridge.json").read_text())
        except (FileNotFoundError, ValueError):
            return None
        return c if isinstance(c, dict) else None

    def call(self, op, args, timeout=30):
        c = self.cfg()
        if not c:
            raise BridgeDown("the bridge is not running (no bridge.json)")
        if c.get("host") != "127.0.0.1" or not isinstance(c.get("port"), int) or not isinstance(c.get("token"), str):
            raise BridgeDown("bridge.json is not a loopback bridge configuration")
        if op != "probe" and not str(c.get("version", "")).startswith(BRIDGE_VERSION):  # F4-B.1R TI7
            raise BridgeDown("the running bridge is version %s; %sx is needed. Quit Resolve to end it" % (c.get("version"), BRIDGE_VERSION))
        conn = http.client.HTTPConnection("127.0.0.1", c["port"], timeout=timeout)
        try:
            conn.connect()
        except OSError as e:
            conn.close()
            raise BridgeDown("cannot connect to the bridge: %s" % e)
        body = json.dumps({"op": op, "args": args}).encode()
        try:
            conn.putrequest("POST", "/", skip_accept_encoding=True)
            conn.putheader("X-CW-Token", c["token"])
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(len(body)))
            conn.endheaders(body)
            r = conn.getresponse()
            data = r.read()
        except (OSError, http.client.HTTPException) as e:
            raise BridgeLost("%s: %s" % (type(e).__name__, e))
        finally:
            conn.close()
        try:
            obj = json.loads(data)
        except ValueError:
            obj = {"ok": False, "error": "non-JSON reply"}
        return r.status, obj

    def status(self):
        c = self.cfg()
        out = {"root": str(self.root), "processes": fuscript_processes()}
        if not c:
            return dict(out, state="not_running",
                        detail="No bridge.json. In Resolve: Workspace > Scripts > cw_bridge_w3b (one click per Resolve session).")
        pid = c.get("pid")
        alive = None
        if isinstance(pid, int) and pid > 0:
            try:
                os.kill(pid, 0)  # existence probe only; CW never sends any other signal
                alive = True
            except ProcessLookupError:
                alive = False
            except PermissionError:
                alive = True
        out.update(pid=pid, instance=c.get("instance"), version=c.get("version"))
        if alive is False:
            return dict(out, state="stale", detail="bridge.json names pid %s, which is not running. The next bridge start "
                                                   "replaces the file." % pid)
        if self.activity:
            return dict(out, state="busy", detail="The bridge is working: %s." % self.activity)
        if not self.lock.acquire(timeout=3):
            return dict(out, state="busy", detail="The bridge is answering another request.")
        try:
            st, res = self.call("probe", {}, timeout=4)
        except (BridgeDown, BridgeLost) as e:
            return dict(out, state="unresponsive", detail="pid %s is running but the bridge does not answer (%s). It may be "
                        "an orphan from an earlier Resolve session. Content Warrior does not end processes: end it in Activity "
                        "Monitor or quit it from Resolve, then start the bridge again." % (pid, e))
        finally:
            self.lock.release()
        if st != 200 or not res.get("ok"):
            return dict(out, state="unresponsive", detail="pid %s answered %s: %s" % (pid, st, res.get("error")))
        p = res["result"]
        if not str(p.get("bridge", "")).startswith(BRIDGE_VERSION):
            return dict(out, state="incompatible", probe=p,
                        detail="bridge version %s; the studio needs %sx (cw_bridge_w3b)." % (p.get("bridge"), BRIDGE_VERSION))
        return dict(out, state="connected", probe=p, instance=p.get("instance"),
                    detail="%s %s, bridge %s" % (p.get("product"), p.get("version"), p.get("bridge")))


def fuscript_processes():
    """Read-only list of fuscript processes (Resolve's script host; a bridge runs inside one). Nothing is ended."""
    try:
        r = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,etime=,comm="], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    out = []
    for line in r.stdout.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and os.path.basename(parts[3]).lower().startswith("fuscript"):
            out.append({"pid": int(parts[0]), "ppid": int(parts[1]), "elapsed": parts[2], "parent_gone": parts[1] == "1"})
    return out


# ---------------------------------------------------------------- render verification (ffprobe/ffmpeg)
HEAVY_NATIVE = ("import_assets", "build_timeline")
VERIFY_S = 600  # one limit for the whole verification of a render (F4-B.0 K4)


Stopped = resources.Stopped


def _bounded(cmd, deadline, stop, out=False):
    """Run one of our own tools until it ends, the deadline passes or `stop()` gives a reason. Only this child is killed."""
    with tempfile.TemporaryFile() as fo, tempfile.TemporaryFile() as fe:
        proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=fo if out else subprocess.DEVNULL, stderr=fe)
        try:
            while True:
                try:
                    proc.wait(0.2)
                    break
                except subprocess.TimeoutExpired:
                    why = stop() or ("verification took longer than %d s" % VERIFY_S if time.monotonic() > deadline else None)
                    if why:
                        raise Stopped(why)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        fo.seek(0), fe.seek(0)
        return proc.returncode, fo.read(), fe.read()


def verify_render(path, width, height, fps, frames, audio, stop=lambda: None):
    deadline = time.monotonic() + VERIFY_S
    res, c = {"checks": {}}, {}
    c["exists"] = path.is_file() and path.stat().st_size > 0
    if not c["exists"]:
        res["checks"] = c
        return res, False
    rc, out, _ = _bounded(["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(path)], deadline, stop, True)
    c["ffprobe_rc0"] = rc == 0
    try:
        pj = json.loads(out)
    except ValueError:
        pj = {}
    vs = [s for s in pj.get("streams", []) if s.get("codec_type") == "video"]
    aus = [s for s in pj.get("streams", []) if s.get("codec_type") == "audio"]
    c["one_video_stream"] = len(vs) == 1
    if vs:
        v = vs[0]
        rate = Fraction(v.get("r_frame_rate", "0/1")) if v.get("r_frame_rate", "0/0") != "0/0" else Fraction(0)
        n = int(v.get("nb_read_frames") or 0)
        res.update(codec=v.get("codec_name"), width=v.get("width"), height=v.get("height"), fps=float(rate), frames=n,
                   expected={"width": width, "height": height, "fps": fps, "frames": frames, "audio": audio},
                   audio_streams=len(aus), duration=float(pj.get("format", {}).get("duration") or 0))
        c["codec_h264"] = v.get("codec_name") == "h264"
        c["dimensions"] = (v.get("width"), v.get("height")) == (width, height)
        c["fps"] = abs(float(rate) - fps) < 0.01
        c["frame_count"] = abs(n - frames) <= 1
        c["audio"] = {"required": bool(aus), "forbidden": not aus, "any": True}[audio]
        rc, _, err = _bounded(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0", "-f", "null", "-"], deadline, stop)
        c["decode_clean"] = rc == 0 and not err.strip()
    res["checks"] = c
    return res, bool(c) and all(c.values())


def _halt(stop):
    why = stop()
    if why:
        raise Stopped(why)


def sha256_file(p, stop=lambda: None):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
            _halt(stop)
    return h.hexdigest()


def copy_file(src, dst, stop):
    """RS3: a copy that ends at the next MiB when something asks for a stop."""
    with open(src, "rb") as f, open(dst, "wb") as g:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            g.write(chunk)
            _halt(stop)


# ---------------------------------------------------------------- validation
def _int(v, name, lo=0, hi=10_000_000):
    if not isinstance(v, int) or isinstance(v, bool) or not lo <= v <= hi:
        raise Invalid("%s must be an integer in [%d, %d]" % (name, lo, hi))
    return v


def _fields(d, need, name="args"):
    if not isinstance(d, dict):
        raise Invalid("%s must be an object" % name)
    extra, missing = set(d) - set(need), set(need) - set(d)
    if extra or missing:
        raise Invalid("%s: unknown %s, missing %s" % (name, sorted(extra), sorted(missing)))


def _id(v, name):
    if not isinstance(v, str) or not ID_RX.match(v):
        raise Invalid("%s is not a valid identifier" % name)
    return v


def _uid(v, name="unique_id"):
    if not isinstance(v, str) or not UID_RX.match(v):
        raise Invalid("%s is not a valid Resolve unique id" % name)
    return v


def validate_args(op, a):
    spec = {
        "place_clip": ("asset_id", "src_in", "src_out", "track", "record_frame", "media"),
        "add_track": ("kind",), "remove_items": ("unique_ids", "ripple"),
        "trim_item": ("unique_id", "new_start", "new_end"), "move_item": ("unique_id", "new_start"),
        "split_item": ("unique_id", "at"), "import_assets": ("files",), "build_timeline": ("timeline", "segments"),
        "render": ("output_name", "width", "height", "max_seconds"), "revert_placement": ("op_id",)}[op]
    _fields(a, spec)
    if op == "place_clip":
        _id(a["asset_id"], "asset_id")
        _int(a["src_in"], "src_in"), _int(a["src_out"], "src_out"), _int(a["track"], "track", 1, 50), _int(a["record_frame"], "record_frame")
        if a["src_out"] <= a["src_in"]:
            raise Invalid("src_out must be > src_in")
        if a["media"] not in ("video", "audio", "both"):
            raise Invalid("media must be video, audio or both")
    elif op == "add_track":
        if a["kind"] not in ("video", "audio"):
            raise Invalid("kind must be video or audio")
    elif op == "remove_items":
        if not isinstance(a["unique_ids"], list) or not 1 <= len(a["unique_ids"]) <= 50:
            raise Invalid("unique_ids must list 1 to 50 items")
        for u in a["unique_ids"]:
            _uid(u, "unique_ids[]")
        if not isinstance(a["ripple"], bool):
            raise Invalid("ripple must be true or false")
    elif op in REPLACE_OPS:
        _uid(a["unique_id"])
        for k in spec[1:]:
            _int(a[k], k)
    elif op == "import_assets":
        if not isinstance(a["files"], list) or not 1 <= len(a["files"]) <= 20:
            raise Invalid("files must list 1 to 20 file names")
        for f in a["files"]:
            if not isinstance(f, str) or not FILE_RX.match(f) or ".." in f or not f.lower().endswith(MEDIA_EXT):
                raise Invalid("file names must be plain .mp4/.mov names")
        if len(set(a["files"])) != len(a["files"]):
            raise Invalid("files are repeated")
    elif op == "build_timeline":
        _id(a["timeline"], "timeline")
        if not isinstance(a["segments"], list) or not 1 <= len(a["segments"]) <= 200:
            raise Invalid("segments must list 1 to 200 ranges")
        for s in a["segments"]:
            _fields(s, ("asset_id", "src_in", "src_out"), "segment")
            _id(s["asset_id"], "asset_id"), _int(s["src_in"], "src_in"), _int(s["src_out"], "src_out")
            if s["src_out"] <= s["src_in"]:
                raise Invalid("segment src_out must be > src_in")
    elif op == "render":
        _id(a["output_name"], "output_name")
        _int(a["width"], "width", 320, 4096), _int(a["height"], "height", 320, 4096), _int(a["max_seconds"], "max_seconds", 5, 1800)
    elif op == "revert_placement":
        if not isinstance(a["op_id"], str) or not re.match(r"^eo_[0-9a-f]{16}$", a["op_id"]):
            raise Invalid("op_id is not a valid operation id")


def validate_request(body):
    if not isinstance(body, dict):
        raise Invalid("body must be an object")
    allowed = {"request_id", "op", "args", "expected_revision", "confirm", "task_id"}
    if set(body) - allowed or not {"request_id", "op", "args"} <= set(body):
        raise Invalid("body: unknown %s, missing %s" % (sorted(set(body) - allowed), sorted({"request_id", "op", "args"} - set(body))))
    if not isinstance(body["request_id"], str) or not REQ_RX.match(body["request_id"]):
        raise Invalid("request_id must be er_ followed by 16 hex digits")
    if body["op"] not in OPS:
        raise Invalid("unknown op")
    validate_args(body["op"], body["args"])
    exp = body.get("expected_revision")
    timeline_op = body["op"] not in ("import_assets", "build_timeline")
    if timeline_op and (not isinstance(exp, str) or not REV_RX.match(exp)):
        raise Invalid("expected_revision (the revision on screen) is required")
    if not timeline_op and exp is not None:
        raise Invalid("expected_revision is not used by %s" % body["op"])
    conf = body.get("confirm", {})
    if not isinstance(conf, dict) or set(conf) - {"ripple", "replacement"} or any(not REV_RX.match(str(v)) for v in conf.values()):
        raise Invalid("confirm may hold ripple and/or replacement digests only")
    t = body.get("task_id")
    if t is not None and (not isinstance(t, str) or not re.match(r"^ot_[0-9a-f]{16}$", t)):
        raise Invalid("task_id is not a valid task id")
    return body


# ---------------------------------------------------------------- readings (F4-B.1R TI1, TI6)
def content_hash(snap):
    """The bridge's revision, recomputed: SHA-256 of the snapshot without the revision and the item ids (cw_bridge._snapshot)."""
    d = {k: v for k, v in snap.items() if k not in ("revision", "item_unique_ids")}
    return hashlib.sha256(json.dumps(d, sort_keys=True, default=str).encode()).hexdigest()


def reading_problem(bind, name, result):
    """Why this answer is not a reading of the expected project and timeline, or None."""
    snap, who = result["snapshot"], result.get("identity") or {}
    return ("it came from another Resolve project" if who.get("project_id") != bind["bridge_project_id"] or
            who.get("project_uid") != bind["resolve_uid"] else
            "this registration holds no Resolve project id" if not bind["resolve_uid"] else
            "it shows timeline %r, not %r" % (snap.get("name"), name) if snap.get("name") != name else
            "it does not match its own revision" if not snap.get("unique_id") or content_hash(snap) != snap.get("revision") else None)


def view_text(view):
    """What an operation did to the timeline that is open in Resolve. '' when nothing happened to it."""
    if not view:
        return "The bridge did not say whether Resolve's open timeline was changed."
    a, b = ((view.get(k) or {}).get("name") or "none" for k in ("before", "after"))
    same = (view.get("before") or {}).get("unique_id") == (view.get("after") or {}).get("unique_id")
    if not view.get("switches") and same:
        return ""
    if same and view.get("restored") is not False:
        return "Resolve's open timeline was changed for a moment and set back to “%s”. Resolve may then save the project by itself." % b
    return "Resolve's open timeline is now “%s” (before: “%s”). Resolve may then save the project by itself." % (b, a)


# ---------------------------------------------------------------- the studio
class Editing:
    def __init__(self, store, data_dir, client):
        self.store, self.client = store, client
        self.dir = Path(data_dir) / "editing"
        self.cleaned = []
        self.readings, self.guard_s = resources.readings, resources.EVERY_S  # F4-B.0 K2; replaced in tests only
        self.guards = {}  # RS1: request id -> stop record of the render in progress

    # ---- helpers
    @staticmethod
    def _j(s):
        return json.loads(s) if s else None

    def binding(self, b, p, must=True):
        with self.store._conn() as c:
            r = c.execute("SELECT * FROM edit_bindings WHERE brand_id=? AND project_id=?", (b, p)).fetchone()
        if not r and must:
            raise Conflict("this project is not registered with a Resolve project; register one first")
        return dict(r) if r else None

    def _event(self, c, b, p, bid, kind, detail, actor="founder"):
        c.execute("INSERT INTO edit_events (brand_id, project_id, binding_id, kind, detail, actor, created_at) VALUES (?,?,?,?,?,?,?)",
                  (b, p, bid, kind, json.dumps(detail, default=str), actor, now()))

    def _call(self, op, args, timeout=30, wait=5, check=None, then=None):
        if not self.client.lock.acquire(timeout=wait):
            raise Busy("the bridge is busy (%s); try again when it finishes" % (self.client.activity or "another request"))
        try:
            if check:  # W3-C closeout: authority re-checked while holding the bridge lock, right before sending
                check()
            st, res = self.client.call(op, args, timeout=timeout)
            if then:  # F4-B.1R TI3: an answer is recorded before the next request is sent, so readings keep their order
                then(st, res)
            return st, res
        except BridgeDown as e:
            raise Conflict("bridge unavailable, nothing was sent: %s" % e)
        finally:
            self.client.lock.release()

    @contextlib.contextmanager
    def mutation_guard(self, wait=5):
        """W3-C closeout: an authority change (lock, rejection, acknowledgement) is serialised with mutation submission by
        holding the same bridge lock, so a queued mutation either sees it or finished before it."""
        if not self.client.lock.acquire(timeout=wait):
            raise Busy("the bridge is busy (%s); try again when it finishes" % (self.client.activity or "another request"))
        try:
            yield
        finally:
            self.client.lock.release()

    def _ok(self, op, args, timeout=30, then=None):
        try:
            st, res = self._call(op, args, timeout, then=then)
        except BridgeLost as e:
            raise Conflict("the bridge did not answer %s (%s)" % (op, e))
        if st != 200:
            raise Conflict("bridge %s: %s" % (op, res.get("error")))
        return res["result"]

    def registry(self):
        return self._ok("list_registry", {})

    def assets(self, bind):
        reg = self.registry()
        return {k: v for k, v in reg["assets"].items() if v.get("project_id") == bind["bridge_project_id"]}

    def media_dir(self, b):
        return self.client.root / "media" / b

    def latest(self, c, bid, timeline):
        r = c.execute("SELECT revision FROM edit_revision_log WHERE binding_id=? AND timeline=? ORDER BY id DESC LIMIT 1",
                      (bid, timeline)).fetchone()
        return r["revision"] if r else None

    def snap_of(self, c, bid, timeline, rev):
        r = c.execute("SELECT snapshot FROM edit_snapshots WHERE binding_id=? AND timeline=? AND revision=?",
                      (bid, timeline, rev)).fetchone()
        if not r:
            return None
        snap = json.loads(r["snapshot"])
        m = c.execute("SELECT item_unique_ids FROM edit_uid_maps WHERE binding_id=? AND timeline=? AND revision=? ORDER BY id DESC"
                      " LIMIT 1", (bid, timeline, rev)).fetchone()
        if m:  # the revision returned with new Resolve ids (schema v10): show the ids Resolve held at the latest observation
            snap["item_unique_ids"] = json.loads(m["item_unique_ids"])
        return snap

    def observe(self, bind, snap, source, op_id=None):
        """Store a snapshot read from the bridge (once per revision) and log the revision when it differs from the last one."""
        tl, rev = bind["timeline"], snap["revision"]
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("INSERT OR IGNORE INTO edit_snapshots (binding_id, brand_id, project_id, timeline, revision, snapshot, created_at)"
                      " VALUES (?,?,?,?,?,?,?)", (bind["id"], bind["brand_id"], bind["project_id"], tl, rev,
                                                   json.dumps(snap, sort_keys=True), now()))
            stored = self.snap_of(c, bind["id"], tl, rev)
            if stored.get("item_unique_ids") != snap.get("item_unique_ids"):
                c.execute("INSERT INTO edit_uid_maps (binding_id, brand_id, project_id, timeline, revision, item_unique_ids, created_at)"
                          " VALUES (?,?,?,?,?,?,?)", (bind["id"], bind["brand_id"], bind["project_id"], tl, rev,
                                                      json.dumps(snap.get("item_unique_ids"), sort_keys=True), now()))
            last = self.latest(c, bind["id"], tl)
            d = None
            if last != rev:
                prev = self.snap_of(c, bind["id"], tl, last) if last else None
                d = diff(prev, snap) if prev else None
                c.execute("INSERT INTO edit_revision_log (binding_id, brand_id, project_id, timeline, revision, prev_revision, source,"
                          " op_id, diff, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (bind["id"], bind["brand_id"], bind["project_id"], tl, rev, last,
                           "initial" if last is None else source, op_id, json.dumps(d or {}), now()))
            c.execute("COMMIT")
        return last != rev, d

    # ---- binding
    def register(self, b, p, body):
        if self.binding(b, p, must=False):
            raise Conflict("this project is already registered with a Resolve project (bindings are permanent)")
        if not isinstance(body, dict) or set(body) - {"bridge_project_id", "create", "request_id"}:
            raise Invalid("body: bridge_project_id, or create {label, fps, width, height} with request_id")
        if "create" in body:
            cr = body["create"]
            _fields(cr, ("label", "fps", "width", "height"), "create")
            _id(cr["label"], "label")
            if cr["fps"] not in ("24", "25", "30"):
                raise Invalid("fps must be 24, 25 or 30")
            _int(cr["width"], "width", 320, 4096), _int(cr["height"], "height", 320, 4096)
            rid = body.get("request_id")
            if not isinstance(rid, str) or not REQ_RX.match(rid):
                raise Invalid("request_id required")
            res = self._ok("create_project", {"request_id": rid, **cr})
            bpid = res["project_id"]
        else:
            bpid = _id(body.get("bridge_project_id"), "bridge_project_id")
        reg = self.registry()
        rp = reg["projects"].get(bpid)
        if not rp:
            raise Conflict("bridge project %s is not registered with the bridge" % bpid)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM edit_bindings WHERE bridge_project_id=?", (bpid,)).fetchone():
                c.execute("ROLLBACK")
                raise Conflict("that Resolve project is already registered to another Content Warrior project")
            bid, t = new_id("eb"), now()
            c.execute("INSERT INTO edit_bindings (id, brand_id, project_id, bridge_root, bridge_project_id, resolve_name, resolve_uid,"
                      " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                      (bid, b, p, str(self.client.root), bpid, rp["name"], rp.get("uid"), t, t))
            self._event(c, b, p, bid, "bound", {"bridge_project_id": bpid, "resolve_name": rp["name"], "created": "create" in body})
            c.execute("COMMIT")
        return self.binding(b, p)

    def unbound_projects(self):
        reg = self.registry()
        with self.store._conn() as c:
            bound = {r[0] for r in c.execute("SELECT bridge_project_id FROM edit_bindings")}
        return [{"bridge_project_id": k, "name": v["name"], "created": v.get("created"),
                 "needs_reconciliation": bool(v.get("needs_reconciliation"))}
                for k, v in sorted(reg["projects"].items()) if k not in bound]

    def open_project(self, b, p):
        bind = self.binding(b, p)
        res = self._ok("open_project", {"project_id": bind["bridge_project_id"]})
        with self.store._conn() as c:
            self._event(c, b, p, bind["id"], "project_opened", res)
        return res

    def timelines(self, b, p):
        bind = self.binding(b, p)
        return self._ok("list_timelines", {"project_id": bind["bridge_project_id"]})["timelines"]

    def select_timeline(self, b, p, body):
        bind = self.binding(b, p)
        if not isinstance(body, dict) or set(body) != {"timeline"}:
            raise Invalid("body: {timeline}")
        name = _id(body["timeline"], "timeline")
        if name not in [t["name"] for t in self.timelines(b, p)]:
            raise Conflict("no timeline %r in the Resolve project" % name)
        return self._set_timeline(bind, name)

    def _set_timeline(self, bind, name):
        """BD1, BD3: read the timeline and make it the target of edits in one hold of the bridge lock. No reading, no choice."""
        def chosen(snap):
            with self.store._conn() as c:
                c.execute("BEGIN IMMEDIATE")
                c.execute("UPDATE edit_bindings SET timeline=?, version=version+1, updated_at=? WHERE id=?", (name, now(), bind["id"]))
                self._event(c, bind["brand_id"], bind["project_id"], bind["id"], "timeline_selected",
                            {"timeline": name, "was": bind["timeline"], "unique_id": snap["unique_id"], "revision": snap["revision"]})
                c.execute("COMMIT")
        self._read(dict(bind, timeline=name), chosen=chosen)
        return self.binding(bind["brand_id"], bind["project_id"])

    def target(self, c, bind):
        """BD1: Resolve's id of the timeline that edits may change, or None when it was never read. Choices recorded before this rule hold no id:
        then it is the one in the first reading after the choice, so a later exchange is still seen."""
        tl = bind["timeline"]
        e = c.execute("SELECT detail, created_at FROM edit_events WHERE binding_id=? AND kind='timeline_selected' ORDER BY id DESC LIMIT 1", (bind["id"],)).fetchone()
        d = json.loads(e["detail"]) if e else {}
        if d.get("timeline") == tl and d.get("unique_id"):
            return d["unique_id"]
        r = c.execute("SELECT revision FROM edit_revision_log WHERE binding_id=? AND timeline=? AND created_at>=? ORDER BY id LIMIT 1",
                      (bind["id"], tl, e["created_at"] if e else "")).fetchone()
        rev = r["revision"] if r else self.latest(c, bind["id"], tl)
        snap = self.snap_of(c, bind["id"], tl, rev) if rev else None
        return snap.get("unique_id") if snap else None

    def _on_target(self, c, bind, revision):
        """BD2, BD3: refuse unless the chosen timeline is still this one and `revision` is a reading of exactly that timeline."""
        cur = c.execute("SELECT timeline FROM edit_bindings WHERE id=?", (bind["id"],)).fetchone()["timeline"]
        if cur != bind["timeline"]:
            raise Conflict("not sent: the chosen timeline is now %r, this was asked for %r" % (cur, bind["timeline"]))
        snap = self.snap_of(c, bind["id"], cur, revision) if cur and revision else None
        want = self.target(c, bind) if snap else None
        if snap and snap.get("unique_id") != want:
            raise Needs("not sent: the timeline %r in Resolve is not the one that was chosen here. It was replaced by another with the same name. Look at it, "
                        "then choose the timeline again to allow edits on it." % cur, timeline_replaced=[want, snap.get("unique_id")])

    # ---- reading
    def refresh_bind(self, bind):
        return self._read(bind)[:3]

    def _read(self, bind, own=None, chosen=None):
        """One reading, checked and recorded while the bridge lock is held. (snapshot, changed, diff, what happened to the open timeline)
        `own` (OB2): (operation id, revision it produced): the reading is logged as its result only if it equals that revision."""
        seen = {}

        def then(st, res):
            if st == 200 and res.get("ok"):
                why = reading_problem(bind, bind["timeline"], res["result"])
                if why:
                    raise Conflict("the reading was refused and not stored: %s. Read again." % why)
                snap = res["result"]["snapshot"]
                mine = own and own[1] == snap["revision"]
                seen["got"] = self.observe(bind, snap, "cw_op" if mine else "external", own[0] if mine else None)
                if chosen:
                    chosen(snap)
        r = self._ok("snapshot", {"project_id": bind["bridge_project_id"], "timeline": bind["timeline"]}, then=then)
        return (r["snapshot"], *seen["got"], r.get("view"))

    def _observe_op(self, bind, oid, timeline, st, res):
        """The timeline an operation left behind, recorded under the bridge lock. False: it cannot be tied to the expected timeline.
        OB1: a replayed answer shows the timeline as it was when the operation ran. It is checked, but never recorded as a reading."""
        r = res.get("result") if st == 200 and res.get("ok") else None
        snap = r.get("snapshot") if isinstance(r, dict) else None
        if not snap:
            return True
        try:
            why = reading_problem(bind, timeline, r)
            if not why and not r.get("replayed") and timeline == bind["timeline"]:  # otherwise a new timeline beside the selected one (W4-B)
                self.observe(bind, snap, "cw_op", oid)
        except Exception as e:  # noqa: BLE001 - the change was made in Resolve: it must not stay "pending" because recording it failed
            why = "recording it failed (%s)" % type(e).__name__
        if why:
            self._finish(oid, "needs_reconciliation", st, self._trim(r, {}), error="the answer could not be tied to this timeline: %s" % why)
        return not why

    def refresh(self, b, p):
        bind = self.binding(b, p)
        if not bind["timeline"]:
            raise Conflict("choose a timeline first")
        with self.store._conn() as c:
            before = self.latest(c, bind["id"], bind["timeline"])
        snap, changed, d, view = self._read(bind)
        with self.store._conn() as c:
            replaced = self.target(c, bind) != snap["unique_id"]
        return {"replaced": replaced, "identity": {"binding_id": bind["id"], "resolve_uid": bind["resolve_uid"], "timeline": bind["timeline"],
                                                   "timeline_unique_id": snap["unique_id"], "revision": snap["revision"]},
                "view": view, "view_text": view_text(view), "snapshot": snap, "revision": snap["revision"], "previous_revision": before, "changed": changed and before is not None,
                "external": changed and before is not None, "diff": d}

    def overview(self, b, p):
        bind = self.binding(b, p, must=False)
        out = {"binding": bind, "notice": NOTICE, "still_export_verified": STILL_EXPORT_LIVE_VERIFIED,
               "unprotected": UNPROTECTED}
        if not bind:
            return out
        with self.store._conn() as c:
            q = (bind["id"],)
            out["ops"] = [self._op_row(r) for r in c.execute("SELECT * FROM edit_ops WHERE binding_id=? ORDER BY created_at DESC, id LIMIT 100", q)]
            out["deliverables"] = [self._deliv_row(r) for r in c.execute("SELECT * FROM edit_deliverables WHERE binding_id=? ORDER BY created_at DESC", q)]
            out["events"] = [dict(r, detail=json.loads(r["detail"])) for r in
                             c.execute("SELECT * FROM edit_events WHERE binding_id=? ORDER BY id DESC LIMIT 50", q)]
            out["revisions"] = self._revisions(c, bind)
            out["blocked"] = [r["id"] for r in c.execute("SELECT id FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation'", q)]
            latest = self.latest(c, bind["id"], bind["timeline"]) if bind["timeline"] else None
            out["snapshot"] = self.snap_of(c, bind["id"], bind["timeline"], latest) if latest else None
            out["timeline_replaced"] = bool(out["snapshot"]) and out["snapshot"].get("unique_id") != self.target(c, bind)
            out["locks"] = [r[0] for r in c.execute("SELECT unique_id FROM edit_locks WHERE binding_id=? AND released_at IS NULL", q)]  # W3-C
            out["tasks"] = [dict(r) for r in c.execute(
                "SELECT id, title, status, responsibility FROM office_tasks WHERE brand_id=? AND project_id=? AND status NOT IN"
                " ('approved','cancelled') ORDER BY created_at", (b, p))]
        return out

    def _revisions(self, c, bind):
        return [dict(r, diff=json.loads(r["diff"])) for r in c.execute(
            "SELECT id, timeline, revision, prev_revision, source, op_id, diff, created_at FROM edit_revision_log WHERE binding_id=?"
            " ORDER BY id DESC LIMIT 100", (bind["id"],))]

    def snapshot_at(self, b, p, rev):
        bind = self.binding(b, p, must=False)
        if not bind:
            raise NotFound("snapshot")
        with self.store._conn() as c:
            s = self.snap_of(c, bind["id"], bind["timeline"], rev)
        if not s:
            raise NotFound("snapshot")
        return s

    def media(self, b, p):
        bind = self.binding(b, p)
        assets = self.assets(bind)
        files = []
        d = self.media_dir(b)
        imported = {a["file"] for a in assets.values()}
        if d.is_dir():
            for f in sorted(d.iterdir()):
                if f.is_file() and not f.is_symlink() and FILE_RX.match(f.name) and f.suffix.lower() in MEDIA_EXT:
                    files.append({"file": f.name, "bytes": f.stat().st_size, "imported": "%s/%s" % (b, f.name) in imported})
        return {"assets": [dict(v, asset_id=k) for k, v in sorted(assets.items())], "folder": str(d), "files": files}

    # ---- execution
    def _op_row(self, r):
        d = dict(r)
        for k in ("args", "confirmation", "result"):
            d[k] = self._j(d[k])
        if d["op"] == "place_clip" and d["status"] == "done":
            d["recovery"] = ("Revert placement is available while this placement's result revision is the current revision: it "
                             "removes exactly the items it placed and passes only if the timeline returns to the revision before it.")
        elif d["op"] in ("import_assets", "render"):
            d["recovery"] = "Not a timeline change."
        else:
            d["recovery"] = NO_UNDO
        return d

    def known_assets(self, bind):
        """Asset ids imported into this binding's Resolve project through CW (from CW's own records: no bridge contact)."""
        out = set()
        with self.store._conn() as c:
            for r in c.execute("SELECT result FROM edit_ops WHERE binding_id=? AND op='import_assets' AND status='done'", (bind["id"],)):
                out |= set((json.loads(r["result"]) or {}).get("imported", {}))
        return out

    def _deliv_row(self, r):
        d = dict(r)
        d["verification"] = json.loads(d["verification"])
        return d

    def get_op(self, b, p, oid):
        with self.store._conn() as c:
            r = c.execute("SELECT * FROM edit_ops WHERE id=? AND brand_id=? AND project_id=?", (oid, b, p)).fetchone()
        if not r:
            raise NotFound("operation")
        return self._op_row(r)

    def preflight(self, b, p, body):
        """What an operation would need confirmed: the ripple impact or the replacement disclosure (nothing is sent)."""
        if not isinstance(body, dict) or set(body) != {"op", "args", "expected_revision"}:
            raise Invalid("body: {op, args, expected_revision}")
        if body["op"] not in ("remove_items",) + REPLACE_OPS:
            raise Invalid("preflight applies to removal and replacement")
        validate_args(body["op"], body["args"])
        bind = self.binding(b, p)
        snap = self._stale_check(bind, body["expected_revision"])
        if body["op"] == "remove_items":
            uids = sorted(set(body["args"]["unique_ids"]))
            self._whole_groups(snap, uids)
            return {"ripple_impact": ripple_impact(snap, uids) if body["args"]["ripple"] else None}
        return {"replacement": replacement_disclosure(snap, body["op"], body["args"], self.assets(bind))}

    def _stale_check(self, bind, expected):
        if not bind["timeline"]:
            raise Conflict("choose a timeline first")
        if not isinstance(expected, str) or not REV_RX.match(expected):
            raise Invalid("expected_revision required")
        with self.store._conn() as c:
            latest = self.latest(c, bind["id"], bind["timeline"])
            shown = self.snap_of(c, bind["id"], bind["timeline"], expected)
            cur = self.snap_of(c, bind["id"], bind["timeline"], latest) if latest else None
            if latest == expected:
                self._on_target(c, bind, expected)
        if latest != expected:
            raise Needs("stale: the timeline changed since the revision on screen; review the changes and retry",
                        stale=True, expected=expected, current=latest, diff=diff(shown, cur) if shown and cur else None)
        return cur

    @staticmethod
    def _whole_groups(snap, uids):
        items = by_uid(snap)
        for u in uids:
            if u not in items:
                raise Needs("item not on the timeline revision shown", reasons=["%s not in snapshot" % u])
            g, prob = link_group(snap, u)
            if prob:
                raise Needs("cannot remove: " + prob, reasons=[prob])
            rest = sorted(set(g) - set(uids))
            if rest:
                raise Needs("item %s is linked to %s; name the whole link group" % (u, rest), group=g)

    def execute(self, b, p, body, authority=None):
        """`authority` (W3-C): an extra check run under the bridge lock, after the gates, right before the request is
        recorded and sent. Locks are checked there too (closeout R3), not only before waiting for the lock."""
        body = validate_request(body)
        bind = self.binding(b, p)
        op, a = body["op"], body["args"]
        task = body.get("task_id")
        if task:
            with self.store._conn() as c:
                t = c.execute("SELECT status FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (task, b, p)).fetchone()
            if not t:
                raise NotFound("task")
            if t["status"] in ("approved", "cancelled"):
                raise Conflict("task is %s and locked; editing work needs an open task" % t["status"])
        dg = digest([op, a, body.get("expected_revision"), body.get("confirm", {}), task])
        with self.store._conn() as c:
            prev = c.execute("SELECT * FROM edit_ops WHERE request_id=?", (body["request_id"],)).fetchone()
            blocked = c.execute("SELECT id FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation'", (bind["id"],)).fetchall()
        if prev:
            if (prev["brand_id"], prev["project_id"]) != (b, p) or prev["digest"] != dg:
                raise Conflict("request_id already used with different arguments")
            if prev["status"] == "pending":
                raise Conflict("this request is still in progress")
            return dict(self._op_row(prev), replayed=True)
        if blocked:
            raise Needs("reconciliation required: an earlier operation's outcome is uncertain; inspect and acknowledge it first",
                        blocked=[r["id"] for r in blocked])
        bargs = {"request_id": body["request_id"]}
        conf = {}
        if op == "import_assets":
            d = self.media_dir(b)
            specs = []
            for f in a["files"]:
                fp = d / f
                if not fp.is_file() or fp.is_symlink():
                    raise Invalid("%s is not in this workspace's bridge media folder" % f)
                specs.append({"asset_id": "ea%s" % secrets.token_hex(6), "file": "%s/%s" % (b, f)})
            bargs.update(project_id=bind["bridge_project_id"], assets=specs)
            return self._run(bind, body, dg, conf, "import_assets", bargs, None)
        if op == "build_timeline":
            # W4-B: an assembly or a revised assembly creates a NEW timeline beside the selected one (the bridge refuses an
            # existing name). The selected timeline stays selected; the founder chooses the new one explicitly.
            assets = self.known_assets(bind)
            for s in a["segments"]:
                if s["asset_id"] not in assets:
                    raise Invalid("asset %s is not registered for this Resolve project" % s["asset_id"])
            bargs.update(project_id=bind["bridge_project_id"], timeline=a["timeline"], expected_revision="absent", segments=a["segments"])
            return self._run(bind, body, dg, conf, "build_timeline", bargs, a["timeline"])
        snap = self._stale_check(bind, body["expected_revision"])
        bargs.update(project_id=bind["bridge_project_id"], timeline=bind["timeline"], expected_revision=body["expected_revision"])
        bop, guard = op, []
        if op == "place_clip":
            if a["asset_id"] not in self.known_assets(bind):
                raise Invalid("asset %s is not registered for this Resolve project" % a["asset_id"])
            bargs.update(a)
        elif op == "add_track":
            bargs.update(a)
        elif op == "remove_items":
            uids = sorted(set(a["unique_ids"]))
            self._whole_groups(snap, uids)
            guard = uids + ([s["unique_id"] for s in ripple_impact(snap, uids)["shifts"]] if a["ripple"] else [])
            self._unlocked(bind, guard)
            if a["ripple"]:
                imp = ripple_impact(snap, uids)
                if body.get("confirm", {}).get("ripple") != imp["digest"]:
                    raise Needs("ripple removal shifts items on other tracks: confirm this impact first", ripple_impact=imp)
                conf["ripple"] = imp
            bargs.update(unique_ids=uids, ripple=a["ripple"])
        elif op in REPLACE_OPS:
            if a["unique_id"] in by_uid(snap):
                guard = link_group(snap, a["unique_id"])[0]
                self._unlocked(bind, guard)
            disc = replacement_disclosure(snap, op, a, self.assets(bind))
            if not disc["eligible"]:
                raise Needs("refused: this item cannot be replaced safely", replacement=disc)
            if body.get("confirm", {}).get("replacement") != disc["digest"]:
                raise Needs("item replacement needs your explicit approval of this disclosure", replacement=disc)
            conf["replacement"] = disc
            bargs.update(a, method="replace_item")
        elif op == "render":
            bargs.update(a)
            return self._start_render(bind, body, dg, bargs)
        elif op == "revert_placement":
            src = self.get_op(b, p, a["op_id"])
            if src["op"] != "place_clip" or src["status"] != "done":
                raise Conflict("only a completed placement can be reverted")
            if src["result_revision"] != body["expected_revision"]:
                raise Conflict("the timeline changed after that placement; revert is offered only while its result is current")
            uids = sorted(src["result"]["new_items"])
            guard = uids
            self._unlocked(bind, guard)  # W3-C closeout R1: a revert removes items, so a lock binds it too
            conf["revert_of"] = {"op_id": src["id"], "target_revision": src["expected_revision"]}
            bop = "remove_items"
            bargs.update(unique_ids=uids, ripple=False)
        def check():
            self._unlocked(bind, guard)
            if authority:
                authority()
        return self._run(bind, body, dg, conf, bop, bargs, bind["timeline"], check)

    def _unlocked(self, bind, uids):
        """W3-C (C12): an item the founder locked in CW is never removed, replaced or ripple-shifted, by any path."""
        with self.store._conn() as c:
            held = {r[0] for r in c.execute("SELECT unique_id FROM edit_locks WHERE binding_id=? AND released_at IS NULL", (bind["id"],))}
        bad = sorted(set(uids) & held)
        if bad:
            raise Needs("locked in Content Warrior: %s; unlock it first (a ripple that would move it counts)" % bad, locked=bad)

    def _insert(self, bind, body, dg, conf, timeline):
        oid = new_id("eo")
        with self.store._conn() as c:
            c.execute("INSERT INTO edit_ops (id, binding_id, brand_id, project_id, request_id, op, timeline, args, digest, expected_revision,"
                      " confirmation, task_id, status, bridge_instance, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (oid, bind["id"], bind["brand_id"], bind["project_id"], body["request_id"], body["op"], timeline,
                       json.dumps(body["args"]), dg, body.get("expected_revision"), json.dumps(conf, default=str),
                       body.get("task_id"), "pending", (self.client.cfg() or {}).get("instance"), now()))
        return oid

    def _finish(self, oid, status, http_status=None, result=None, error=None, result_revision=None, only_pending=False):
        """`only_pending` (RG3): a commit that succeeded without saying so has already recorded the outcome; it stands."""
        with self.store._conn() as c:
            c.execute("UPDATE edit_ops SET status=?, http_status=?, result=?, error=?, result_revision=?, finished_at=? WHERE id=?" +
                      (" AND status='pending'" if only_pending else ""),
                      (status, http_status, json.dumps(result, default=str) if result is not None else None,
                       (error or "")[:2000] or None, result_revision, now(), oid))

    def _gate_locked(self, bind, body):
        """Closeout: re-checked while holding the bridge lock. A request that waited for the lock must still meet the
        reconciliation gate and must not run twice: an operation that ended uncertain while it waited blocks it."""
        with self.store._conn() as c:
            blocked = c.execute("SELECT id FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation'", (bind["id"],)).fetchall()
            dup = c.execute("SELECT id FROM edit_ops WHERE request_id=?", (body["request_id"],)).fetchone()
        if blocked:
            raise Needs("reconciliation required: an earlier operation's outcome is uncertain; inspect and acknowledge it first",
                        blocked=[r["id"] for r in blocked])
        if dup:
            raise Conflict("this request is already recorded (submitted twice at the same time); open it instead")
        with self.store._conn() as c:
            self._on_target(c, bind, body.get("expected_revision"))

    def _run(self, bind, body, dg, conf, bop, bargs, timeline, check=None):
        if bop not in HEAVY_NATIVE:
            return self._run_sent(bind, body, dg, conf, bop, bargs, timeline, check)
        # F4-B.1R SC1: readings around the two calls that make Resolve work hard. The call itself cannot be interrupted.
        base, why = self._may_start()
        if why:
            raise Conflict("not started: %s. Nothing was sent to Resolve." % why)
        guard = resources.Guard(lambda: self.readings(self.dir.parent), None, self.guard_s).start(base)
        try:
            return self._run_sent(bind, body, dg, conf, bop, bargs, timeline, check, guard)
        finally:
            guard.close()

    def _run_sent(self, bind, body, dg, conf, bop, bargs, timeline, check=None, guard=None):
        if not self.client.lock.acquire(timeout=5):
            raise Busy("the bridge is busy (%s)" % (self.client.activity or "another request"))
        try:
            self._gate_locked(bind, body)
            if check:
                check()
            oid = self._insert(bind, body, dg, conf, timeline)
            try:
                st, res = self.client.call(bop, bargs, timeout=120)
            except BridgeDown as e:
                self._finish(oid, "refused", error="bridge unavailable, nothing was sent: %s" % e)
                raise Conflict("bridge unavailable, nothing was sent: %s" % e)
            except BridgeLost as e:
                self._finish(oid, "needs_reconciliation", error="no answer after sending (%s): outcome unknown" % e)
                return self.get_op(bind["brand_id"], bind["project_id"], oid)
            self._mark_uncertain(oid, st, res)
            tied = self._observe_op(bind, oid, timeline, st, res)
        finally:
            self.client.lock.release()
        if not tied:
            return self.get_op(bind["brand_id"], bind["project_id"], oid)
        if guard:
            guard.check()
            if isinstance(res.get("result"), dict):
                res["result"]["resources"] = dict(guard.report(), interruptible=False, covers="this call only, not work started in Resolve")
        return self._outcome(bind, oid, st, res, conf)

    def _mark_uncertain(self, oid, st, res):
        """Closeout: an uncertain outcome is recorded BEFORE the bridge lock is released, so a request waiting for the lock
        meets the reconciliation gate (_outcome then leaves it: an outcome is recorded once)."""
        if not (st == 200 and res.get("ok")) and res.get("needs_reconciliation"):
            self._finish(oid, "needs_reconciliation", st, error=res.get("error") or "bridge error")
            return True
        return False

    def _outcome(self, bind, oid, st, res, conf):
        b, p = bind["brand_id"], bind["project_id"]
        if st == 200 and res.get("ok"):
            r = res["result"]
            snap = r.get("snapshot")
            if snap and bind["timeline"] and snap.get("name") and snap["name"] != bind["timeline"]:
                # W4-B: a build_timeline beside the selected timeline: the new timeline is not observed as the selected one
                self._finish(oid, "done", 200, self._trim(r, conf), result_revision=snap["revision"])
                return self.get_op(b, p, oid)
            if snap and bind["timeline"] is None and r.get("snapshot", {}).get("name"):
                self._finish(oid, "done", 200, self._trim(r, conf), result_revision=snap["revision"])
                self._set_timeline(bind, snap["name"])
                return self.get_op(b, p, oid)
            if (snap is None or r.get("replayed")) and bind["timeline"]:
                try:  # OB1: a replayed answer says nothing about now. F4-B.1R TI4: an import changes no timeline, so what this reading finds was made in Resolve
                    snap = self.refresh_bind(bind)[0]
                except Conflict:
                    snap = None
            snap = r.get("snapshot") or snap  # the operation's own result, also when it was replayed
            self._finish(oid, "done", 200, self._trim(r, conf), result_revision=snap["revision"] if snap else None)
            return self.get_op(b, p, oid)
        err = res.get("error") or "bridge error"
        if res.get("needs_reconciliation"):
            pass  # recorded by _mark_uncertain while the bridge lock was held
        elif st == 500:
            self._finish(oid, "failed", st, error=err)
        else:
            self._finish(oid, "refused", st, error=err)
        if st == 409 and "revision mismatch" in err and bind["timeline"]:
            before = None
            with self.store._conn() as c:
                before = self.latest(c, bind["id"], bind["timeline"])
                shown = self.snap_of(c, bind["id"], bind["timeline"], before)
            snap, _, _ = self.refresh_bind(bind)
            raise Needs("stale: Resolve changed since the revision on screen (nothing was changed); review and retry",
                        stale=True, op=self.get_op(b, p, oid), expected=before, current=snap["revision"],
                        diff=diff(shown, snap) if shown else None)
        return self.get_op(b, p, oid)

    @staticmethod
    def _trim(r, conf):
        """The stored result keeps everything but the full snapshot (stored once in edit_snapshots); for ripple removal the
        observed shift is compared with the prediction."""
        out = {k: v for k, v in r.items() if k != "snapshot"}
        if "snapshot" in r:
            out["snapshot_revision"] = r["snapshot"]["revision"]
        if "view" in r:
            out["view_text"] = view_text(r["view"])
        imp = conf.get("ripple")
        if imp is not None:
            obs = r.get("observed_shifts") or {}
            pred = {s["unique_id"]: s["to"] for s in imp["shifts"]}
            seen = {u: v["to"] for u, v in obs.items()}
            out["ripple_check"] = {"predicted": pred, "observed": seen, "matches_prediction": pred == seen,
                                   "unexpected": sorted(set(seen) - set(pred)), "missing": sorted(set(pred) - set(seen)),
                                   "mismatched": sorted(u for u in set(pred) & set(seen) if pred[u] != seen[u])}
        rev = conf.get("revert_of")
        if rev is not None and "snapshot" in r:
            out["revert_check"] = {"target_revision": rev["target_revision"], "result_revision": r["snapshot"]["revision"],
                                   "restored": r["snapshot"]["revision"] == rev["target_revision"]}
        if "unprotected_attributes" in r:
            out["not_preserved_unverifiable"] = r["unprotected_attributes"]
        return out

    # ---- renders
    def _may_start(self):
        return resources.to_start(lambda: self.readings(self.dir.parent))

    def _cancel_file(self, request_id, why):
        """The bridge's own stop signal for one render: it reads this file while rendering, and only for this request."""
        d = self.client.root / "cancel"
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
        (d / request_id).write_text(why + "\n")

    def _start_render(self, bind, body, dg, bargs):
        if GATE.busy():  # F4-B.0 K3; taken for real in _render_thread
            raise HeavyWork("not rendered: another media operation is running (upload check, analysis, frame, inspection or render)")
        _, why = self._may_start()
        if why:
            raise Conflict("not rendered: %s. Nothing was sent to Resolve." % why)
        if not self.client.lock.acquire(timeout=5):
            raise Busy("the bridge is busy (%s)" % (self.client.activity or "another request"))
        rid = body["request_id"]
        try:
            self._gate_locked(bind, body)
            self.guards[rid] = resources.Guard(lambda: self.readings(self.dir.parent), self._guard_stop(rid), self.guard_s)
            oid = self._insert(bind, body, dg, {}, bind["timeline"])
        except BaseException:
            self.guards.pop(rid, None)
            self.client.lock.release()
            raise
        self.client.activity = "rendering (%s)" % body["request_id"]
        threading.Thread(target=self._render_thread, args=(bind, oid, bargs), daemon=True).start()
        return self.get_op(bind["brand_id"], bind["project_id"], oid)

    def _render_thread(self, bind, oid, bargs):
        try:
            with GATE.render():  # F4-A N4, F4-B.0 K3: nothing heavy beside a render or its verification
                self._render_job(bind, oid, bargs)
        except HeavyWork as e:  # raised by the gate only, before anything was sent
            self._finish(oid, "refused", error="not rendered, nothing was sent: %s" % e)
            self.guards.pop(bargs["request_id"], None)
            self.client.activity = None
            self.client.lock.release()

    def _render_job(self, bind, oid, bargs):
        """F4-B.0 K2: resources are read every 2 s from before the request until verification has ended."""
        guard = self.guards[bargs["request_id"]]
        try:
            base, why = self._may_start()
            if not why:
                guard.start(base)
            self._render_guarded(bind, oid, bargs, guard, why)
        finally:
            guard.close()
            self.guards.pop(bargs["request_id"], None)

    def _guard_stop(self, request_id):
        return lambda why: self._cancel_file(request_id, "stopped by Content Warrior: %s" % why)

    def _render_guarded(self, bind, oid, bargs, guard, why):
        try:
            if why:
                return self._finish(oid, "refused", error="not rendered, nothing was sent: %s" % why)
            if guard.why:  # cancelled or stopped between the click and this point
                return self._finish(oid, self._stopped_as(guard), error="nothing was sent: %s" % guard.why)
            try:
                st, res = self.client.call("render", bargs, timeout=bargs["max_seconds"] + 120)
            except BridgeDown as e:
                return self._finish(oid, "refused", error="bridge unavailable, nothing was sent: %s" % e)
            except BridgeLost as e:
                self._cancel_file(bargs["request_id"], "the answer was lost: stop if still rendering")  # K4
                return self._finish(oid, "needs_reconciliation", error="no answer after sending (%s): outcome unknown" % e)
            if self._mark_uncertain(oid, st, res):
                return
        finally:
            self.client.activity = None
            self.client.lock.release()
        if st != 200 or not res.get("ok"):
            if st != 409:
                self._outcome(bind, oid, st, res, {})
            else:  # RS7: the bridge refuses a render whose stop request is already there
                self._finish(oid, self._stopped_as(guard) if guard.why else "refused", st, error=res.get("error"))
            return
        r = res["result"]
        try:
            guard.check()
            r["resources"] = guard.report()  # kept with the operation's result
            if guard.why:
                return self._finish(oid, self._stopped_as(guard), 200, dict(r, staging_kept=self._kept(bargs)), error="%s: %s. No deliverable." % (
                    "cancelled" if guard.kind == "cancel" else "stopped to protect the computer", guard.why))
            self._deliver(bind, oid, bargs, r, guard)
        except Stopped as e:
            self._finish(oid, self._stopped_as(guard), 200, dict(r, resources=guard.report(), staging_kept=self._kept(bargs)), only_pending=True,
                         error="stopped after the render, before publication: %s. No deliverable." % e)
        except Exception as e:  # noqa: BLE001 - a verification crash must never leave a deliverable
            self._finish(oid, "failed", 200, dict(r, resources=guard.report(), staging_kept=self._kept(bargs)), only_pending=True, error="verification error: %s" % e)

    @staticmethod
    def _stopped_as(guard):
        return "cancelled" if guard.kind == "cancel" else "failed"

    def _kept(self, bargs):
        """RS6: what the bridge's staging folder still holds. Content Warrior never deletes it."""
        d = self.client.root / "staging" / bargs["request_id"]
        return {"folder": "staging/%s" % bargs["request_id"], "files": sorted(x.name for x in d.iterdir()) if d.is_dir() else []}

    def _deliver(self, bind, oid, bargs, r, guard=None):
        stop = (lambda: guard.why) if guard else (lambda: None)
        if r.get("render_ended") is False:
            return self._finish(oid, "needs_reconciliation", 200, r, error="Resolve still reported a render after the stop: outcome unknown")
        if not r.get("completed"):
            cancelled = r.get("stop_reason") == "cancel_file" or str(r.get("status", {}).get("JobStatus")) == "Cancelled"
            return self._finish(oid, "cancelled" if cancelled else "failed", 200, r,
                                error="render did not complete (%s): no deliverable" % (r.get("stop_reason") or r.get("status")))
        if r.get("revision_changed_during_render"):
            return self._finish(oid, "failed", 200, r, error="the timeline changed during the render: no deliverable")
        staging = (self.client.root / "staging" / bargs["request_id"]).resolve()
        if Path(r.get("staging_dir", "")).resolve() != staging:
            return self._finish(oid, "failed", 200, r, error="render output is not in its staging folder: no deliverable")
        want = bargs["output_name"] + ".mp4"
        if r.get("files") != [want] or not (staging / want).is_file() or (staging / want).is_symlink():
            return self._finish(oid, "failed", 200, r, error="expected exactly %s in staging, found %r: no deliverable" % (want, r.get("files")))
        did = new_id("ed")
        d = self.dir / bind["brand_id"] / bind["project_id"]
        d.mkdir(parents=True, exist_ok=True, mode=0o700)
        part, final = d / (did + ".part"), d / (did + ".mp4")
        keep = False
        try:  # closeout: a crash anywhere before the commit leaves neither the .part copy nor an unregistered file
            copy_file(staging / want, part, stop)
            exp = r["expect"]
            rep, ok = verify_render(part, exp["width"], exp["height"], exp["fps"], exp["frames"], exp["audio"], stop)
            _halt(stop)  # F4-B.0 K2: a late stop still means no deliverable
            if not ok:
                part.unlink(missing_ok=True)
                return self._finish(oid, "failed", 200, dict(r, verification=rep), error="render failed verification: no deliverable")
            sha = sha256_file(part, stop)
            if guard is None:
                raise Stopped("no stop record for this render")
            with guard.publishing():  # RS2: one more reading, then nothing can come in between
                r["resources"] = guard.report()
                os.chmod(part, 0o400)
                os.replace(part, final)
                keep = True  # RG3: from here on only the database can say whether the file belongs to a deliverable
                try:
                    self._register(bind, oid, bargs, r, rep, did, sha, final.stat().st_size, guard)
                except BaseException:
                    there = self._registered(did)
                    keep = there is not False
                    if not there:
                        raise
        finally:
            if not keep:
                part.unlink(missing_ok=True)
                final.unlink(missing_ok=True)

    def _registered(self, did):
        """RG3: True or False, or None when the database does not answer. None leaves the file for clean_unpublished at the next start."""
        try:
            with self.store._conn() as c:
                return c.execute("SELECT 1 FROM edit_deliverables WHERE id=?", (did,)).fetchone() is not None
        except sqlite3.Error:
            return None

    def _register(self, bind, oid, bargs, r, rep, did, sha, size, guard):
        """The deliverable and its operation, in one transaction. RG2: not committed when the last reading has become too old."""
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            c.execute("INSERT INTO edit_deliverables (id, binding_id, brand_id, project_id, op_id, timeline, revision, file_name, bytes,"
                      " sha256, verification, task_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,"
                      "(SELECT task_id FROM edit_ops WHERE id=?),?)",
                      (did, bind["id"], bind["brand_id"], bind["project_id"], oid, bind["timeline"], r["rendered_revision"],
                       bargs["output_name"] + ".mp4", size, sha, json.dumps(rep), oid, now()))
            c.execute("UPDATE edit_ops SET status='done', http_status=200, result=?, result_revision=?, finished_at=? WHERE id=?",
                      (json.dumps(dict(r, verification=rep, deliverable_id=did)), r["rendered_revision"], now(), oid))
            guard.still_fresh()
            c.execute("COMMIT")

    def cancel_render(self, b, p, oid):
        op = self.get_op(b, p, oid)
        if op["op"] != "render" or op["status"] != "pending":
            raise Conflict("only a render in progress can be cancelled")
        why, guard = "cancel requested by the founder from Content Warrior", self.guards.get(op["request_id"])
        if guard is not None and not guard.stop(why, "cancel"):
            raise Conflict("too late to cancel: the render is finished and already published")
        op = self.get_op(b, p, oid)  # RG4: it may have ended between the first look and this point
        if op["status"] != "pending" and (guard is None or guard.kind != "cancel"):
            raise Conflict("too late to cancel: the render had already ended (%s)" % op["status"])
        if guard is None:
            self._cancel_file(op["request_id"], why)
        return {"cancel_requested": True, "request_id": op["request_id"]}  # a request: the operation says later what happened

    def deliverable(self, b, p, did):
        with self.store._conn() as c:
            r = c.execute("SELECT * FROM edit_deliverables WHERE id=? AND brand_id=? AND project_id=?", (did, b, p)).fetchone()
        if not r:
            raise NotFound("deliverable")
        return self._deliv_row(r)

    def deliverable_path(self, d):
        return self.dir / d["brand_id"] / d["project_id"] / (d["id"] + ".mp4")

    # ---- reconciliation
    def reconcile_inspect(self, b, p):
        bind = self.binding(b, p)
        rep = self._ok("reconcile", {"request_id": "rc_%s" % secrets.token_hex(8), "project_id": bind["bridge_project_id"],
                                     "state_digest": "inspect"})
        with self.store._conn() as c:
            ops = [self._op_row(r) for r in c.execute(
                "SELECT * FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation' ORDER BY created_at", (bind["id"],))]
        cur = None
        if bind["timeline"]:
            try:
                cur, _, _ = self.refresh_bind(bind)
            except Conflict:
                cur = None
        for o in ops:  # what changed since each uncertain op's pre-mutation snapshot (kept by the bridge)
            pre = self.client.root / "state" / "pre" / (o["request_id"] + ".json")
            o["pre_snapshot"] = str(pre) if pre.is_file() else None
            if pre.is_file() and cur:
                try:
                    o["since_pre_snapshot"] = diff(json.loads(pre.read_text()), cur)
                except (ValueError, KeyError):
                    o["since_pre_snapshot"] = None
        rep = rep["report"]
        return {"bridge_report": rep, "state_digest": rep["state_digest"], "uncertain_ops": ops,
                "bridge_flag": rep.get("flag"), "current_revision": cur["revision"] if cur else None}

    def reconcile_ack(self, b, p, body):
        bind = self.binding(b, p)
        if not isinstance(body, dict) or set(body) != {"state_digest"} or not REV_RX.match(str(body["state_digest"])):
            raise Invalid("body: {state_digest} from the inspection you reviewed")
        rid = "rc_%s" % secrets.token_hex(8)
        res = self._ok("reconcile", {"request_id": rid, "project_id": bind["bridge_project_id"], "state_digest": body["state_digest"]})
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            ids = [r["id"] for r in c.execute("SELECT id FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation'", (bind["id"],))]
            c.execute("UPDATE edit_ops SET status='reconciled' WHERE binding_id=? AND status='needs_reconciliation'", (bind["id"],))
            self._event(c, b, p, bind["id"], "reconciled", {"state_digest": body["state_digest"], "ops": ids,
                                                            "bridge_cleared": res.get("cleared")})
            c.execute("COMMIT")
        if bind["timeline"]:
            self.refresh_bind(bind)
        return {"cleared": res.get("cleared"), "ops": ids}

    def resend(self, b, p, oid):
        """Check an unknown outcome by sending the IDENTICAL request again: the bridge replays it if it ran, refuses it if it
        was interrupted, and runs it only if it never arrived AND the timeline is still at the expected revision."""
        op = self.get_op(b, p, oid)
        if op["status"] != "needs_reconciliation" or "outcome unknown" not in (op["error"] or ""):
            raise Conflict("only an operation whose outcome is unknown can be checked this way")
        bind = self.binding(b, p)
        if op["timeline"] != bind["timeline"]:  # BD3: sending it again could run it
            raise Conflict("the chosen timeline is now %r; choose %r again to check this operation, or use the reconciliation" % (bind["timeline"], op["timeline"]))
        bargs = self._bridge_args_again(bind, op)
        guard, tied = list(bargs.get("unique_ids") or []), []
        with self.store._conn() as c:
            snap = self.snap_of(c, bind["id"], op["timeline"], op["expected_revision"]) if op["expected_revision"] else None
        if bargs.get("ripple") and snap and all(u in by_uid(snap) for u in guard):
            guard += [x["unique_id"] for x in ripple_impact(snap, guard)["shifts"]]
        if "unique_id" in bargs:
            guard = link_group(snap, bargs["unique_id"])[0] if snap and bargs["unique_id"] in by_uid(snap) else [bargs["unique_id"]]

        def still():
            with self.store._conn() as c:
                self._on_target(c, bind, None)
            self._unlocked(bind, guard)
        try:  # W3-C closeout R1: if the request never arrived, resending RUNS it; a lock placed since must stop that
            st, res = self._call(bargs.pop("_op"), bargs, timeout=120, check=still,
                                 then=lambda st, res: tied.append(self._observe_op(bind, oid, op["timeline"], st, res)))
        except BridgeLost as e:
            raise Conflict("still no answer: %s" % e)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            done = st == 200 and res.get("ok") and all(tied)
            r = (res.get("result") if st == 200 else None) or {}
            then_rev = (r.get("snapshot") or {}).get("revision")
            if done:
                c.execute("UPDATE edit_ops SET status='reconciled' WHERE id=?", (oid,))
            self._event(c, b, p, bind["id"], "outcome_checked", {"op_id": oid, "http": st, "replayed": bool(done and r.get("replayed")), "operation_revision": then_rev,
                                                               "error": res.get("error")})
            c.execute("COMMIT")
        try:  # OB1: what happened then is settled above; what the timeline is now needs its own reading
            snap = self._read(bind, own=(oid, then_rev) if done else None)[0]
            current = {"read": True, "revision": snap["revision"], "same_as_operation": snap["revision"] == then_rev if then_rev else None}
            text = ("The operation ran. The timeline is still as it left it." if done and current["same_as_operation"] else
                    "The operation ran. The timeline has changed since." if done else "The outcome is still not settled. The timeline was read again.")
        except Conflict as e:
            current = {"read": False, "revision": None, "same_as_operation": None, "why": str(e)}
            text = ("The operation ran. " if done else "The outcome is still not settled. ") + "The current timeline could not be read: read it before the next edit."
        return {"http": st, "answer": res, "reconciled": bool(done), "operation_revision": then_rev, "current": current, "text": text}

    def _bridge_args_again(self, bind, op):
        a, base = op["args"], {"request_id": op["request_id"], "project_id": bind["bridge_project_id"]}
        if op["op"] in ("import_assets", "build_timeline", "render"):
            raise Conflict("check this operation through reconciliation")
        base.update(timeline=op["timeline"], expected_revision=op["expected_revision"])
        if op["op"] == "revert_placement":
            src = self.get_op(bind["brand_id"], bind["project_id"], a["op_id"])
            return dict(base, _op="remove_items", unique_ids=sorted(src["result"]["new_items"]), ripple=False)
        if op["op"] == "remove_items":
            return dict(base, _op="remove_items", unique_ids=sorted(set(a["unique_ids"])), ripple=a["ripple"])
        if op["op"] in REPLACE_OPS:
            return dict(base, _op=op["op"], method="replace_item", **a)
        return dict(base, _op=op["op"], **a)

    # ---- playhead and previews
    def playhead(self, b, p, body=None):
        bind = self.binding(b, p)
        if not bind["timeline"]:
            raise Conflict("choose a timeline first")
        args = {"project_id": bind["bridge_project_id"], "timeline": bind["timeline"]}
        if body is None:
            return self._ok("get_playhead", args)
        if not isinstance(body, dict) or set(body) != {"frame"}:
            raise Invalid("body: {frame}")
        return self._ok("set_playhead", dict(args, frame=_int(body["frame"], "frame")))

    def still(self, b, p, body):
        bind = self.binding(b, p)
        if not isinstance(body, dict) or not set(body) <= {"frame", "verification_run"} or "frame" not in body:
            raise Invalid("body: {frame}")
        if not STILL_EXPORT_LIVE_VERIFIED and body.get("verification_run") is not True:
            raise Conflict("the Resolve still export is not live-verified yet (W3-B L9); Resolve's own viewer is the preview")
        r = self._ok("export_still", {"project_id": bind["bridge_project_id"], "timeline": bind["timeline"],
                                      "frame": _int(body["frame"], "frame")})
        name = Path(r["file"]).name if r.get("file") else None
        return dict(r, name=name if name and STILL_RX.match(name) else None,
                    label="Still exported by Resolve (ExportCurrentFrameAsStill) at timeline frame %d." % body["frame"])

    def still_bytes(self, b, p, name):
        if not self.binding(b, p, must=False):
            raise NotFound("still")
        if not STILL_RX.match(name):
            raise NotFound("still")
        f = self.client.root / "staging" / "stills" / name
        if not f.is_file() or f.is_symlink():
            raise NotFound("still")
        return f.read_bytes()

    def source_frame(self, b, p, asset_id, frame):
        """A frame of the SOURCE media file, decoded by ffmpeg. It is not the edited timeline: no grade, effects, transform,
        composite or audio. Labelled as such wherever it is shown."""
        bind = self.binding(b, p)
        a = self.assets(bind).get(_id(asset_id, "asset"))
        if not a:
            raise NotFound("asset")
        try:
            n = int(float(a.get("frames")))
        except (TypeError, ValueError):
            n = None
        frame = _int(frame, "frame")
        if n is not None and frame >= n:
            raise Invalid("frame beyond the source media")
        folder, _, name = a["file"].rpartition("/")
        if folder != b or not FILE_RX.match(name):
            raise NotFound("source file")
        src = self.media_dir(b) / name
        if not src.is_file() or src.is_symlink():
            raise NotFound("source file")
        with GATE.other():  # F4-A N4
            r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-vf", "select=eq(n\\,%d)" % frame, "-frames:v", "1",
                                "-f", "image2", "-c:v", "png", "pipe:1"], capture_output=True, timeout=60)
        if r.returncode != 0 or not r.stdout.startswith(b"\x89PNG"):
            raise Conflict("ffmpeg could not decode frame %d of %s" % (frame, name))
        return r.stdout

    # ---- lifecycle
    def stop_bridge(self):
        st, res = None, None
        try:
            st, res = self._call("stop", {}, timeout=5)
        except BridgeLost:
            pass
        t0 = time.time()
        while self.client.cfg() is not None and time.time() - t0 < 6:
            time.sleep(0.1)
        gone = self.client.cfg() is None
        with self.store._conn() as c:
            self._event(c, None, None, None, "bridge_stopped", {"http": st, "answer": res, "bridge_json_removed": gone})
        return {"stopped": gone, "answer": res}

    def note_instance(self, b, p, status):
        """Record a bridge instance change seen from this project's studio (restart detection)."""
        inst = status.get("instance")
        if status.get("state") != "connected" or not inst:
            return None
        bind = self.binding(b, p, must=False)
        if not bind:
            return None
        with self.store._conn() as c:
            r = c.execute("SELECT detail FROM edit_events WHERE binding_id=? AND kind='bridge_instance' ORDER BY id DESC LIMIT 1",
                          (bind["id"],)).fetchone()
            last = json.loads(r["detail"]).get("instance") if r else None
            if last != inst:
                self._event(c, b, p, bind["id"], "bridge_instance", {"instance": inst, "previous": last,
                                                                     "pid": status.get("pid")}, actor="system")
                return {"instance": inst, "previous": last}
        return None

    def clean_unpublished(self):
        """Startup (closeout): a deliverable folder may hold only registered deliverables. A `.part` copy or an `ed_*.mp4`
        without its edit_deliverables row is what a stop mid-publication left; both are copies of the bridge's staging
        output (kept there), never served, and are removed. Returns the removed names."""
        gone = []
        if not self.dir.is_dir():
            return gone
        with self.store._conn() as c:
            known = {r["id"] for r in c.execute("SELECT id FROM edit_deliverables")}
        for f in sorted(self.dir.glob("*/*/*")):
            if f.is_file() and not f.is_symlink() and (f.suffix == ".part" or (f.suffix == ".mp4" and f.stem not in known)):
                f.unlink()
                gone.append(str(f.relative_to(self.dir)))
        return gone

    def recover_interrupted(self):
        """Startup: an op left pending by a CW restart has an unknown outcome."""
        self.cleaned = self.clean_unpublished()
        with self.store._conn() as c:
            rows = c.execute("SELECT id, brand_id, project_id, binding_id, op, request_id FROM edit_ops WHERE status='pending'").fetchall()
            for r in rows:
                if r["op"] == "render":  # F4-B.0 K4: nothing watches it any more
                    self._cancel_file(r["request_id"], "Content Warrior restarted: stop if still rendering")
                c.execute("UPDATE edit_ops SET status='needs_reconciliation', error=?, finished_at=? WHERE id=?",
                          ("Content Warrior stopped while this request was in progress: outcome unknown", now(), r["id"]))
                self._event(c, r["brand_id"], r["project_id"], r["binding_id"], "interrupted", {"op_id": r["id"]}, actor="system")
        return len(rows)

    # ---- Production Office link (read-only join; no task-system change)
    def for_task(self, b, p, tid):
        with self.store._conn() as c:
            ops = [{"id": r["id"], "op": r["op"], "status": r["status"], "created_at": r["created_at"]} for r in
                   c.execute("SELECT id, op, status, created_at FROM edit_ops WHERE brand_id=? AND project_id=? AND task_id=?"
                             " ORDER BY created_at", (b, p, tid))]
            dl = [{"id": r["id"], "file_name": r["file_name"], "revision": r["revision"], "created_at": r["created_at"]} for r in
                  c.execute("SELECT id, file_name, revision, created_at FROM edit_deliverables WHERE brand_id=? AND project_id=? AND task_id=?"
                            " ORDER BY created_at", (b, p, tid))]
        return {"ops": ops, "deliverables": dl}


NOTICE = ("Resolve is the authoritative timeline and renderer. This studio shows what the bridge reads from Resolve and sends the "
          "explicit operations you choose against the revision on screen. Trim, move and split belong in Resolve's own timeline "
          "(the studio reads the result back); here they exist only as an explicit, disclosed item replacement for eligible items. "
          "Grades, effects, retime, audio levels and transitions are invisible to this studio. Nothing here is AI.")

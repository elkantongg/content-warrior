"""Content Warrior in-app Resolve bridge, v2 (experiment 004).

Start ONCE per Resolve session from Workspace > Scripts > cw_bridge. It blocks on purpose and
serves whitelisted operations on 127.0.0.1 until the `stop` op. Everything is enforced here in
code: token auth (header, checked before the body is read), loopback only, op whitelist,
per-op schema, project registry (no access to projects this bridge did not create), expected
revision (409 on conflict), request-id journal (retry safety), staging-only render output and
bounded render time with a file-based cancel that is polled by this same thread.

Single-threaded by design: Resolve API calls are never made concurrently.
"""
import hashlib
import hmac
import json
import os
import pwd
import re
import secrets
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer

# The App Store sandbox only allows ~/Movies. HOME inside the sandbox points at the container,
# so the real home is taken from the user database.
ROOT = os.environ.get("CW_BRIDGE_ROOT") or os.path.join(pwd.getpwuid(os.getuid()).pw_dir, "Movies", "CW-EXP004")
MEDIA, STAGING, CANCEL, STATE_DIR = (os.path.join(ROOT, d) for d in ("media", "staging", "cancel", "state"))
CFG, LOG = os.path.join(ROOT, "bridge.json"), os.path.join(ROOT, "bridge.log")
REGISTRY, JOURNAL = os.path.join(STATE_DIR, "registry.json"), os.path.join(STATE_DIR, "journal.json")
PREFIX = "CW-EXP004-"
UNTITLED = ("Untitled Project",)
MAX_BODY = 64 * 1024

R = globals().get("resolve") or (globals().get("bmd") and bmd.scriptapp("Resolve"))  # noqa: F821
TOKEN = secrets.token_hex(32)
RUN = {"stop": False, "started": time.time(), "requests": 0}


class Err(Exception):
    code = 500


class Bad(Err):
    code = 400


class Forbidden(Err):
    code = 403


class Conflict(Err):
    code = 409


def log(msg):
    with open(LOG, "a") as f:
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))


def load(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, sort_keys=True, default=str)
    os.replace(tmp, path)


REG = {"projects": {}, "assets": {}}
JRN = {}

# ---- schema ------------------------------------------------------------------------------
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
REV_RE = re.compile(r"^([0-9a-f]{64}|absent)$")


def v_id(v):
    return isinstance(v, str) and bool(ID_RE.match(v))


def v_rev(v):
    return isinstance(v, str) and bool(REV_RE.match(v))


def v_int(lo, hi):
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def v_list(item, lo, hi):
    return lambda v: isinstance(v, list) and lo <= len(v) <= hi and all(item(x) for x in v)


def v_obj(spec):
    return lambda v: isinstance(v, dict) and set(v) == set(spec) and all(spec[k](v[k]) for k in spec)


FRAME = v_int(0, 10_000_000)


def v_file(v):  # a plain file name inside MEDIA, no separators
    return isinstance(v, str) and bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$", v)) and ".." not in v


ASSET = v_obj({"asset_id": v_id, "file": v_file})
SEGMENT = v_obj({"asset_id": v_id, "src_in": FRAME, "src_out": FRAME})
MUT = {"request_id": v_id}
SCHEMA = {
    "probe": {},
    "list_registry": {},
    "create_project": dict(MUT, label=v_id, fps=lambda v: v in ("24", "25", "30"),
                           width=v_int(320, 4096), height=v_int(320, 4096)),
    "open_project": {"project_id": v_id},
    "import_assets": dict(MUT, project_id=v_id, assets=v_list(ASSET, 1, 50)),
    "build_timeline": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev,
                           segments=v_list(SEGMENT, 1, 200)),
    "snapshot": {"project_id": v_id, "timeline": v_id},
    "append": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev, asset_id=v_id,
                   src_in=FRAME, src_out=FRAME),
    "derive_vertical": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev,
                            new_timeline=v_id),
    "render": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev, output_name=v_id,
                   width=v_int(320, 4096), height=v_int(320, 4096), max_seconds=v_int(5, 1800)),
    "save": {"project_id": v_id},
    "stop": {},
}


def validate(op, args):
    spec = SCHEMA[op]
    if not isinstance(args, dict):
        raise Bad("args must be an object")
    extra, missing = set(args) - set(spec), set(spec) - set(args)
    if extra or missing:
        raise Bad("schema: unknown %s missing %s" % (sorted(extra), sorted(missing)))
    for k, check in spec.items():
        if not check(args[k]):
            raise Bad("schema: invalid %s" % k)
    if "src_in" in args and args["src_out"] <= args["src_in"]:
        raise Bad("schema: src_out must be > src_in")
    for s in args.get("segments", []):
        if s["src_out"] <= s["src_in"]:
            raise Bad("schema: segment src_out must be > src_in")


# ---- Resolve helpers ---------------------------------------------------------------------
def g(obj, meth, *a):
    """Safe getter: a missing method or an API exception is recorded, never fatal."""
    try:
        f = getattr(obj, meth, None)
        return f(*a) if f else None
    except Exception as e:  # noqa: BLE001
        return "<error %s>" % type(e).__name__


def plain(d):
    if not isinstance(d, dict):
        return d if isinstance(d, (int, float, str, bool, type(None))) else str(d)
    return {str(k): plain(v) for k, v in sorted(d.items(), key=lambda kv: str(kv[0]))}


def pm():
    return R.GetProjectManager()


def registered(pid):
    p = REG["projects"].get(pid)
    if not p:
        raise Forbidden("project_id not registered with this bridge")
    return p


def is_target(cur, reg):
    return bool(cur) and cur.GetName() == reg["name"] and (not reg.get("uid") or g(cur, "GetUniqueId") == reg["uid"])


def current_project(pid):
    """Return the target project only if it is ALREADY the open project. Never switches."""
    reg = registered(pid)
    cur = pm().GetCurrentProject()
    if not is_target(cur, reg):
        raise Conflict("target project is not the open project (open: %r); call open_project"
                       % (cur.GetName() if cur else None))
    return cur


def may_leave_current():
    cur = pm().GetCurrentProject()
    if not cur:
        return True
    name = cur.GetName()
    return name in UNTITLED or any(is_target(cur, p) for p in REG["projects"].values())


def timeline(proj, name, must=True):
    for i in range(1, (proj.GetTimelineCount() or 0) + 1):
        t = proj.GetTimelineByIndex(i)
        if t.GetName() == name:
            return t
    if must:
        raise Conflict("no timeline " + name)
    return None


def asset_by_mpi(uid):
    for aid, a in REG["assets"].items():
        if a.get("mpi_uid") == uid:
            return aid
    return None


def media_item(proj, asset_id, pid):
    a = REG["assets"].get(asset_id)
    if not a or a["project_id"] != pid:
        raise Forbidden("asset_id not registered for this project")
    for clip in proj.GetMediaPool().GetRootFolder().GetClipList() or []:
        if clip.GetUniqueId() == a["mpi_uid"]:
            return clip
    raise Conflict("registered asset missing from media pool: " + asset_id)


TL_SETTINGS = ("timelineResolutionWidth", "timelineResolutionHeight", "timelineFrameRate",
               "useCustomSettings", "timelineInputResMismatchBehavior", "timelineOutputResMatchTimelineRes")


def snapshot(tl):
    """Read a timeline. Exp 004 finding: GetIsTrackEnabled() returns False for every track of a
    timeline that is not the CURRENT timeline, so the target is made current for the read and the
    previously current timeline is restored afterwards (the editor's view is left as it was)."""
    proj = pm().GetCurrentProject()
    prev = proj.GetCurrentTimeline() if proj else None
    switched = bool(prev) and prev.GetUniqueId() != tl.GetUniqueId()
    if switched:
        proj.SetCurrentTimeline(tl)
    try:
        return _snapshot(tl)
    finally:
        if switched:
            proj.SetCurrentTimeline(prev)


def _snapshot(tl):
    s0 = tl.GetStartFrame()
    snap = {"name": tl.GetName(), "unique_id": tl.GetUniqueId(), "start_frame": s0,
            "length": tl.GetEndFrame() - s0,
            "settings": {k: g(tl, "GetSetting", k) for k in TL_SETTINGS},
            "markers": plain(g(tl, "GetMarkers") or {}), "tracks": {}}
    item_ids = {}
    for tt in ("video", "audio", "subtitle"):
        for i in range(1, (g(tl, "GetTrackCount", tt) or 0) + 1):
            key = "%s%d" % (tt[0].upper(), i)
            items = []
            for it in tl.GetItemListInTrack(tt, i) or []:
                mpi = g(it, "GetMediaPoolItem")
                mpi_uid = g(mpi, "GetUniqueId") if mpi and not isinstance(mpi, str) else None
                items.append({
                    "name": it.GetName(), "start": it.GetStart() - s0, "end": it.GetEnd() - s0,
                    "duration": it.GetDuration(), "source_start": g(it, "GetSourceStartFrame"),
                    "source_end": g(it, "GetSourceEndFrame"), "left_offset": g(it, "GetLeftOffset"),
                    "right_offset": g(it, "GetRightOffset"), "enabled": g(it, "GetClipEnabled"),
                    "clip_color": g(it, "GetClipColor"), "mpi_uid": mpi_uid,
                    "asset_id": asset_by_mpi(mpi_uid), "properties": plain(g(it, "GetProperty") or {}),
                    "markers": plain(g(it, "GetMarkers") or {})})
                item_ids.setdefault(key, []).append(g(it, "GetUniqueId"))
            snap["tracks"][key] = {"name": g(tl, "GetTrackName", tt, i),
                                   "enabled": g(tl, "GetIsTrackEnabled", tt, i),
                                   "locked": g(tl, "GetIsTrackLocked", tt, i), "items": items}
    snap["revision"] = hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest()
    snap["item_unique_ids"] = item_ids  # recorded, excluded from the revision
    return snap


def check_revision(tl, expected):
    cur = snapshot(tl)
    if cur["revision"] != expected:
        raise Conflict("revision mismatch: expected %s, current %s" % (expected[:12], cur["revision"][:12]))
    return cur


def v1(snap):
    return snap["tracks"].get("V1", {"items": []})["items"]


# ---- operations --------------------------------------------------------------------------
def op_probe(a):
    cur = pm().GetCurrentProject()
    return {"product": R.GetProductName(), "version": R.GetVersionString(), "root": ROOT,
            "current_project": cur.GetName() if cur else None,
            "project_uid_supported": bool(cur and isinstance(g(cur, "GetUniqueId"), str)
                                          and not g(cur, "GetUniqueId").startswith("<")),
            "uptime_s": round(time.time() - RUN["started"], 1)}


def op_list_registry(a):
    return {"projects": REG["projects"], "assets": REG["assets"]}


def op_create_project(a):
    name = PREFIX + a["label"]
    if not may_leave_current():
        raise Conflict("open project is not bridge-registered; refusing to switch away from it")
    if name in (pm().GetProjectListInCurrentFolder() or []):
        raise Conflict("project name exists: " + name)
    cur = pm().GetCurrentProject()
    if cur and cur.GetName() not in UNTITLED:
        pm().SaveProject()
    proj = pm().CreateProject(name)
    if not proj:
        raise Err("CreateProject failed")
    sets = {k: proj.SetSetting(k, v) for k, v in (("timelineFrameRate", a["fps"]),
            ("timelineResolutionWidth", str(a["width"])), ("timelineResolutionHeight", str(a["height"])))}
    if not all(sets.values()):
        raise Err("project settings rejected: %r" % sets)
    pid = "p_" + secrets.token_hex(8)
    uid = g(proj, "GetUniqueId")
    REG["projects"][pid] = {"name": name, "uid": uid if isinstance(uid, str) and not uid.startswith("<") else None,
                            "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    save(REGISTRY, REG)
    pm().SaveProject()
    return {"project_id": pid, "name": name, "settings": sets}


def op_open_project(a):
    reg = registered(a["project_id"])
    cur = pm().GetCurrentProject()
    if is_target(cur, reg):
        return {"opened": reg["name"], "switched": False}
    if not may_leave_current():
        raise Conflict("open project is not bridge-registered; refusing to switch away from it")
    if cur and cur.GetName() not in UNTITLED:
        pm().SaveProject()
    proj = pm().LoadProject(reg["name"])
    if not is_target(proj, reg):
        raise Conflict("loaded project does not match registry identity")
    return {"opened": reg["name"], "switched": True}


def op_import_assets(a):
    pid = a["project_id"]
    proj = current_project(pid)
    mp = proj.GetMediaPool()
    mp.SetCurrentFolder(mp.GetRootFolder())
    out = {}
    for spec in a["assets"]:
        aid = spec["asset_id"]
        path = os.path.realpath(os.path.join(MEDIA, spec["file"]))
        if not path.startswith(os.path.realpath(MEDIA) + os.sep) or not os.path.isfile(path):
            raise Bad("media file not found inside media root: %r" % spec["file"])
        if aid in REG["assets"]:
            raise Conflict("asset_id already registered: " + aid)
        st = os.stat(path)
        items = mp.ImportMedia([path]) or []
        if len(items) != 1:
            raise Err("ImportMedia returned %d items for %s" % (len(items), spec["file"]))
        clip = items[0]
        props = plain(clip.GetClipProperty() or {})
        REG["assets"][aid] = {"project_id": pid, "file": spec["file"], "size": st.st_size,
                              "mtime": st.st_mtime, "mpi_uid": clip.GetUniqueId()}
        save(REGISTRY, REG)
        out[aid] = {k: props.get(k) for k in ("File Name", "FPS", "Resolution", "Frames", "Duration",
                    "Video Codec", "Audio Codec", "Audio Ch", "Format", "Type", "Start TC", "Field Dominance")}
    pm().SaveProject()
    return {"imported": out}


def op_build_timeline(a):
    pid = a["project_id"]
    proj = current_project(pid)
    if a["expected_revision"] != "absent" or timeline(proj, a["timeline"], must=False):
        raise Conflict("build_timeline only creates a new timeline (expected_revision must be 'absent')")
    mp = proj.GetMediaPool()
    infos = [{"mediaPoolItem": media_item(proj, s["asset_id"], pid), "startFrame": s["src_in"],
              "endFrame": s["src_out"]} for s in a["segments"]]  # endFrame is EXCLUSIVE (exp 002)
    tl = mp.CreateEmptyTimeline(a["timeline"])
    if not tl:
        raise Err("CreateEmptyTimeline failed")
    proj.SetCurrentTimeline(tl)
    added = mp.AppendToTimeline(infos) or []
    pm().SaveProject()
    snap = snapshot(tl)
    if len(added) < len(infos) or len(v1(snap)) != len(infos):
        raise Err("append produced %d items, V1 has %d, expected %d" % (len(added), len(v1(snap)), len(infos)))
    return {"snapshot": snap}


def op_snapshot(a):
    proj = current_project(a["project_id"])
    return {"snapshot": snapshot(timeline(proj, a["timeline"]))}


def op_append(a):
    """Targeted edit: append one segment at the end of V1. No rebuild. Prior items must be unchanged."""
    pid = a["project_id"]
    proj = current_project(pid)
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    proj.SetCurrentTimeline(tl)
    clip = media_item(proj, a["asset_id"], pid)
    rec = before["start_frame"] + max([i["end"] for i in v1(before)] or [0])
    added = proj.GetMediaPool().AppendToTimeline([{"mediaPoolItem": clip, "startFrame": a["src_in"],
                                                   "endFrame": a["src_out"], "trackIndex": 1, "recordFrame": rec}]) or []
    pm().SaveProject()
    after = snapshot(tl)
    preserved = v1(after)[:len(v1(before))] == v1(before)
    new = v1(after)[len(v1(before)):]
    return {"added": len(added), "new_items": new, "preserved_prior_v1": preserved,
            "before_revision": before["revision"], "snapshot": after}


def op_derive_vertical(a):
    """Duplicate an edited timeline as 1080x1920. Fit/letterbox (scale to fit), NOT a reframe."""
    proj = current_project(a["project_id"])
    src = timeline(proj, a["timeline"])
    before = check_revision(src, a["expected_revision"])
    if timeline(proj, a["new_timeline"], must=False):
        raise Conflict("timeline exists: " + a["new_timeline"])
    proj.SetCurrentTimeline(src)
    dup = src.DuplicateTimeline(a["new_timeline"])
    if not dup:
        raise Err("DuplicateTimeline failed")
    sets = {k: dup.SetSetting(k, v) for k, v in (("useCustomSettings", "1"),
            ("timelineResolutionWidth", "1080"), ("timelineResolutionHeight", "1920"))}
    if not all(sets.values()):
        raise Err("vertical settings rejected: %r" % sets)
    pm().SaveProject()
    after_src = snapshot(src)
    return {"source_unchanged": after_src["revision"] == before["revision"], "snapshot": snapshot(dup)}


def op_render(a):
    proj = current_project(a["project_id"])
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    out_dir = os.path.join(STAGING, a["request_id"])
    if os.path.exists(out_dir):
        raise Conflict("staging dir exists for this request_id")
    os.makedirs(out_dir)
    cancel = os.path.join(CANCEL, a["request_id"])
    proj.SetCurrentTimeline(tl)
    R.OpenPage("deliver")
    job = None
    try:
        if not proj.SetCurrentRenderFormatAndCodec("mp4", "H264"):
            raise Err("SetCurrentRenderFormatAndCodec failed")
        g(proj, "SetCurrentRenderMode", 1)
        if not proj.SetRenderSettings({"SelectAllFrames": True, "TargetDir": out_dir,
                                       "CustomName": a["output_name"], "FormatWidth": a["width"],
                                       "FormatHeight": a["height"], "ExportVideo": True, "ExportAudio": True}):
            raise Err("SetRenderSettings failed")
        job = proj.AddRenderJob()
        if not job:
            raise Err("AddRenderJob failed")
        info = next((j for j in proj.GetRenderJobList() or [] if j.get("JobId") == job), None)
        expect = {"TargetDir": out_dir, "FormatWidth": a["width"], "FormatHeight": a["height"],
                  "TimelineName": tl.GetName()}
        mism = {k: (info or {}).get(k) for k, v in expect.items() if info is None or str(info.get(k)) != str(v)}
        if not info or mism or not str(info.get("OutputFilename", "")).startswith(a["output_name"]):
            raise Err("render job read-back mismatch: %r" % (mism or info))
        t0 = time.time()
        if not proj.StartRendering([job], isInteractiveMode=False):
            raise Err("StartRendering returned False")
        stop_reason, peak = None, 0
        while proj.IsRenderingInProgress():
            st = proj.GetRenderJobStatus(job) or {}
            peak = max(peak, st.get("CompletionPercentage", 0) or 0)
            if stop_reason is None and os.path.exists(cancel):
                stop_reason = "cancel_file"
            elif stop_reason is None and time.time() - t0 > a["max_seconds"]:
                stop_reason = "max_seconds"
            if stop_reason:
                proj.StopRendering()
                break
            time.sleep(0.1)
        deadline = time.time() + 30
        while proj.IsRenderingInProgress() and time.time() < deadline:
            time.sleep(0.1)
        status = plain(proj.GetRenderJobStatus(job) or {})
        seconds = round(time.time() - t0, 2)
    finally:
        if job:
            g(proj, "DeleteRenderJob", job)
        R.OpenPage("edit")
    after = snapshot(tl)
    completed = (stop_reason is None and status.get("JobStatus") == "Complete"
                 and status.get("CompletionPercentage") == 100)
    files = sorted(os.listdir(out_dir))
    return {"completed": completed, "status": status, "stop_reason": stop_reason, "seconds": seconds,
            "peak_percent": peak, "staging_dir": out_dir, "files": files,
            "rendered_revision": before["revision"],
            "revision_changed_during_render": after["revision"] != before["revision"]}


def op_save(a):
    current_project(a["project_id"])
    return {"saved": pm().SaveProject()}


def op_stop(a):
    RUN["stop"] = True
    return {"stopping": True, "requests_served": RUN["requests"]}


OPS = {k: globals()["op_" + k] for k in SCHEMA}


def dispatch(op, args):
    validate(op, args)
    rid = args.get("request_id")
    if not rid:
        return OPS[op](args)
    digest = hashlib.sha256(json.dumps([op, args], sort_keys=True).encode()).hexdigest()
    prev = JRN.get(rid)
    if prev:
        if prev["digest"] != digest:
            raise Conflict("request_id reused with different op/args")
        if prev["state"] != "done":
            raise Conflict("request_id %s was interrupted (state %s); re-read state" % (rid, prev["state"]))
        return dict(prev["result"], replayed=True)
    JRN[rid] = {"op": op, "digest": digest, "state": "started", "t": time.time()}
    save(JOURNAL, JRN)
    try:
        res = OPS[op](args)
    except Err as e:
        if e.code in (400, 403, 409):  # rejected before any change: the id may be reused
            del JRN[rid]
        else:
            JRN[rid]["state"] = "failed"
        save(JOURNAL, JRN)
        raise
    except Exception:
        JRN[rid]["state"] = "failed"
        save(JOURNAL, JRN)
        raise
    JRN[rid].update(state="done", result=res)
    save(JOURNAL, JRN)
    return res


class H(BaseHTTPRequestHandler):
    timeout = 10  # seconds per socket read; a stalled client is dropped
    server_version = "cw-bridge/2"

    def log_message(self, *a):
        pass

    def reply(self, code, obj):
        body = json.dumps(obj, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _not_allowed(self):
        self.reply(405, {"ok": False, "error": "method not allowed"})

    do_GET = do_PUT = do_DELETE = do_PATCH = do_HEAD = _not_allowed

    def do_POST(self):
        RUN["requests"] += 1
        if not hmac.compare_digest(self.headers.get("X-CW-Token", "").encode("utf-8", "replace"), TOKEN.encode()):
            log("403 token")
            return self.reply(403, {"ok": False, "error": "forbidden"})
        if self.path != "/":
            return self.reply(404, {"ok": False, "error": "not found"})
        cl = self.headers.get("Content-Length")
        if cl is None:
            return self.reply(411, {"ok": False, "error": "length required"})
        if not cl.isdigit():
            return self.reply(400, {"ok": False, "error": "bad content-length"})
        if int(cl) > MAX_BODY:
            return self.reply(413, {"ok": False, "error": "body too large"})
        try:
            req = json.loads(self.rfile.read(int(cl)))
        except Exception:  # noqa: BLE001
            return self.reply(400, {"ok": False, "error": "bad json"})
        if not isinstance(req, dict) or set(req) - {"op", "args"}:
            return self.reply(400, {"ok": False, "error": "request must be {op, args}"})
        op = req.get("op")
        if op not in OPS:
            log("400 unknown op=%r" % (op,))
            return self.reply(400, {"ok": False, "error": "unknown op"})
        t0 = time.time()
        try:
            res = dispatch(op, req.get("args", {}))
            log("200 op=%s %.2fs" % (op, time.time() - t0))
            return self.reply(200, {"ok": True, "op": op, "result": res})
        except Err as e:
            log("%d op=%s %s" % (e.code, op, e))
            return self.reply(e.code, {"ok": False, "op": op, "error": str(e)})
        except Exception:  # noqa: BLE001
            log("500 op=%s" % op)
            return self.reply(500, {"ok": False, "op": op, "error": traceback.format_exc()[-2000:]})


def main():
    for d in (ROOT, MEDIA, STAGING, CANCEL, STATE_DIR):
        os.makedirs(d, mode=0o700, exist_ok=True)
    if not R:
        log("no resolve object")
        return
    REG.update(load(REGISTRY, REG))
    JRN.update(load(JOURNAL, {}))
    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.timeout = 0.5
    port = srv.server_address[1]
    fd = os.open(CFG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"host": "127.0.0.1", "port": port, "token": TOKEN, "pid": os.getpid(), "version": 2}, f)
    log("listening 127.0.0.1:%d pid=%d" % (port, os.getpid()))
    while not RUN["stop"]:
        srv.handle_request()
    srv.server_close()
    os.remove(CFG)
    log("stopped after %d requests" % RUN["requests"])


main()

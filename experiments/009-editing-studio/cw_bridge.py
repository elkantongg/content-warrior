"""Content Warrior in-app Resolve bridge, v2.4.0 (F4-B.1R, docs/F4B1R_ACCEPTANCE.md RS7, TI1, TI2, TI6) = v2.3.1 + every answer names the project it
came from and says whether the current timeline was switched; duplicate timeline names are refused; a timeline changed in Resolve during a reading
is refused; a render with a waiting cancel is not started and a stop that Resolve does not confirm is uncertain. Verified on the FAKE Resolve only;
NOT installed. The installed file is v2.3.1 (git blob 409c10de). The v2.3.1 text below is unchanged.

Content Warrior in-app Resolve bridge, v2.3 (W3-B Editing Studio) = v2.2.1 + own state root ~/Movies/CW-W3B and project
prefix CW-W3B- (W3-A state is never visible), a parent-process watchdog, an instance id, read-only `list_timelines` and
`export_still` (Resolve's documented ExportCurrentFrameAsStill; unverified until the W3-B live run). Installed, by founder
approval only, as a NEW Scripts file cw_bridge_w3b.py. The v2.2.1 text below is unchanged apart from these additions.

v2.2 (W3-A editing primitives) = v2.1 + authoritative readback + targeted
editing operations. v2.1 behaviour is unchanged (see experiments/004-real-footage/README.md).

v2.2 (2026-12-07): a fuller snapshot (all tracks, per-item track, media identity, link groups, gaps, detectable item-level
state), `place_clip`, `remove_items`, `trim_item` / `move_item` / `split_item` (ITEM REPLACEMENT, explicit only: Resolve
21.0.3's API has no setter for item start/end/offsets and no blade call), and `get_playhead` / `set_playhead`.
Every new mutating op has expected-revision, request-id journal, a pre-mutation snapshot kept on disk for recovery,
enforced postconditions and the v2.1 needs_reconciliation gate. v2.2 is fake-harness verified only until the W3-A live run.

It uses its own state root (~/Movies/CW-W3A) and project prefix (CW-W3A-), so it never sees exp 004 projects or state.

Start ONCE per Resolve session from Workspace > Scripts > cw_bridge_w3a. It blocks on purpose and serves whitelisted
operations on 127.0.0.1 until the `stop` op. Everything is enforced here in code: token auth (header, checked before the
body is read), loopback only, op whitelist, per-op schema, project registry (no access to projects this bridge did not
create), expected revision (409 on conflict), request-id journal (retry safety), staging-only render output and bounded
render time with a file-based cancel that is polled by this same thread.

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
ROOT = os.environ.get("CW_BRIDGE_ROOT") or os.path.join(pwd.getpwuid(os.getuid()).pw_dir, "Movies", "CW-W3B")
MEDIA, STAGING, CANCEL, STATE_DIR = (os.path.join(ROOT, d) for d in ("media", "staging", "cancel", "state"))
CFG, LOG = os.path.join(ROOT, "bridge.json"), os.path.join(ROOT, "bridge.log")
REGISTRY, JOURNAL = os.path.join(STATE_DIR, "registry.json"), os.path.join(STATE_DIR, "journal.json")
PREFIX = "CW-W3B-"
VERSION = "2.4.0"  # 2.3.1 (W3-B live setup): an exactly named, provably empty scratch project may be left; 2.3.0 (W3-B): watchdog, instance id, list_timelines, export_still; 2.2.1: SetProperty read-back verdict, single instance
UNTITLED = ("Untitled Project",)
SCRATCH = PREFIX + "Scratch"  # founder-created empty start project (Resolve 21 had no reachable "Untitled Project")
MAX_BODY = 64 * 1024

R = globals().get("resolve") or (globals().get("bmd") and bmd.scriptapp("Resolve"))  # noqa: F821
TOKEN = secrets.token_hex(32)
RUN = {"stop": False, "started": time.time(), "requests": 0, "instance": secrets.token_hex(8), "stop_reason": None}


class Err(Exception):
    code = 500


class Bad(Err):
    code = 400


class Forbidden(Err):
    code = 403


class Conflict(Err):
    code = 409


class Uncertain(Err):
    """A mutation may have been (partly) applied and its outcome is not verified."""
    code = 500


# Per-request context: set `mutated` immediately BEFORE the first call that may change Resolve
# state. dispatch() uses it instead of assuming which error codes happen before mutation.
CTX = {"mutated": False, "pid": None, "rid": None, "switches": 0, "restored": None}


def begin_mutation(pid):
    CTX["mutated"], CTX["pid"] = True, pid
    j = JRN.get(CTX.get("rid"))
    if j is not None and j.get("project_id") != pid:  # so crash recovery can flag the right project
        j["project_id"] = pid
        save(JOURNAL, JRN)


def save_project():
    ok = pm().SaveProject()
    if not ok:
        raise Uncertain("SaveProject returned %r: changes may not be persisted" % (ok,))
    return ok


def pending_reconciliation():
    out = sorted(p for p, v in REG["projects"].items() if v.get("needs_reconciliation"))
    # The global sentinel is never expected (every mutating op sets a project id first); if it
    # appears, only a human editing state/registry.json can clear it.
    return out + (["<global>"] if REG.get("global_reconciliation") else [])


def flag_reconciliation(pid, why):
    if pid in REG["projects"]:
        REG["projects"][pid]["needs_reconciliation"] = {"why": why[:500], "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    else:  # unknown target: block everything via a sentinel entry
        REG.setdefault("global_reconciliation", []).append({"why": why[:500], "t": time.time()})
    save(REGISTRY, REG)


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


def v_file(v):  # a plain file name inside MEDIA; v2.3: optionally inside ONE folder (CW keeps one folder per workspace)
    return isinstance(v, str) and bool(re.match(r"^([A-Za-z0-9][A-Za-z0-9_-]{0,63}/)?[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$", v)) \
        and ".." not in v


ASSET = v_obj({"asset_id": v_id, "file": v_file})
SEGMENT = v_obj({"asset_id": v_id, "src_in": FRAME, "src_out": FRAME})
MUT = {"request_id": v_id}


def v_uid(v):  # Resolve unique ids are UUID-like strings; no separators or control characters
    return isinstance(v, str) and bool(re.match(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$", v))


EDIT = dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev, unique_id=v_uid,
            method=lambda v: v == "replace_item")  # replacement is never implicit (W3-A design)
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
    # v2.2 editing primitives
    "place_clip": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev, asset_id=v_id, src_in=FRAME,
                       src_out=FRAME, track=v_int(1, 50), record_frame=FRAME, media=lambda v: v in ("video", "audio", "both")),
    "add_track": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev,
                      kind=lambda v: v in ("video", "audio")),
    "remove_items": dict(MUT, project_id=v_id, timeline=v_id, expected_revision=v_rev,
                         unique_ids=v_list(v_uid, 1, 50), ripple=lambda v: isinstance(v, bool)),
    "trim_item": dict(EDIT, new_start=FRAME, new_end=FRAME),
    "move_item": dict(EDIT, new_start=FRAME),
    "split_item": dict(EDIT, at=FRAME),
    "get_playhead": {"project_id": v_id, "timeline": v_id},
    "list_timelines": {"project_id": v_id},  # v2.3, read-only
    "export_still": {"project_id": v_id, "timeline": v_id, "frame": FRAME},  # v2.3: playhead + still, not a timeline change
    "set_playhead": {"project_id": v_id, "timeline": v_id, "frame": FRAME},
    "save": {"project_id": v_id},
    "reconcile": dict(MUT, project_id=v_id, state_digest=lambda v: v == "inspect" or v_rev(v) and v != "absent"),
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
    return name in UNTITLED or is_empty_scratch(cur) or any(is_target(cur, p) for p in REG["projects"].values())


def is_empty_scratch(cur):
    """v2.3.1: the founder's start project may be left only if it is named exactly CW-W3B-Scratch, is not a registered
    project, and is provably empty: no timelines, no clips or sub-bins in the media pool root, no render jobs. Anything
    unreadable (None or an error marker) counts as not empty. Nothing is ever written to it except Resolve's save."""
    if g(cur, "GetName") != SCRATCH or any(p.get("name") == SCRATCH for p in REG["projects"].values()):
        return False
    root = g(g(cur, "GetMediaPool"), "GetRootFolder")
    return (g(cur, "GetTimelineCount") == 0 and g(root, "GetClipList") in ([], {}) and
            g(root, "GetSubFolderList") in ([], {}) and g(cur, "GetRenderJobList") in ([], {}))


def timeline(proj, name, must=True):
    found = [t for t in (proj.GetTimelineByIndex(i) for i in range(1, (proj.GetTimelineCount() or 0) + 1)) if t.GetName() == name]
    if len(found) > 1:  # v2.4 (TI2): a name that fits two timelines identifies neither
        raise Conflict("%d timelines are named %s; rename one in Resolve" % (len(found), name))
    if found:
        return found[0]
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


def open_timeline(proj):
    """{name, unique_id} of the timeline that is open in Resolve, or None."""
    t = g(proj, "GetCurrentTimeline")
    return {"name": g(t, "GetName"), "unique_id": g(t, "GetUniqueId")} if t and not isinstance(t, str) else None


def switch(proj, tl):
    """The only way this bridge changes the open timeline (v2.4, TI6): counted, so that the answer can say so."""
    now_open = open_timeline(proj)
    ok = proj.SetCurrentTimeline(tl)
    if not now_open or now_open["unique_id"] != g(tl, "GetUniqueId"):
        CTX["switches"] += 1
    return ok


def snapshot(tl):
    """Read a timeline. Exp 004 finding: GetIsTrackEnabled() returns False for every track of a
    timeline that is not the CURRENT timeline, so the target is made current for the read and the
    previously current timeline is restored afterwards (the editor's view is left as it was)."""
    proj = pm().GetCurrentProject()
    prev = proj.GetCurrentTimeline() if proj else None
    switched = bool(prev) and prev.GetUniqueId() != tl.GetUniqueId()
    if switched:
        switch(proj, tl)
    steady = False
    try:
        out = _snapshot(tl)
        cur = open_timeline(proj)
        steady = not prev or bool(cur) and cur["unique_id"] == tl.GetUniqueId()
        if not steady:  # v2.4: somebody opened another timeline meanwhile; track states may be wrong and their choice is kept
            raise Conflict("another timeline was opened in Resolve while %s was read: read again" % tl.GetName())
        return out
    finally:
        if switched and open_timeline(proj) and open_timeline(proj)["unique_id"] == tl.GetUniqueId():
            switch(proj, prev)
            back = open_timeline(proj)
            CTX["restored"] = CTX["restored"] is not False and bool(back) and back["unique_id"] == prev.GetUniqueId()


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def item_state(it):
    """Detectable item-level state that an item replacement cannot carry over (v2.2). Part of the revision."""
    vers, flags = g(it, "GetVersionNameList", 0), g(it, "GetFlagList")
    return {"fusion_comps": g(it, "GetFusionCompCount"), "takes": g(it, "GetTakesCount"),
            "flags": sorted(str(f) for f in flags) if isinstance(flags, (list, tuple)) else flags,
            "versions": len(vers) if isinstance(vers, (list, tuple)) else vers}


def gaps(items, s0=0):
    """Empty ranges [start, end) between items of one track, from the timeline start to its last item."""
    out, cur = [], 0
    for i in sorted(items, key=lambda x: x["start"]):
        if i["start"] > cur:
            out.append([cur, i["start"]])
        cur = max(cur, i["end"])
    return out


def _snapshot(tl):
    s0 = tl.GetStartFrame()
    snap = {"name": tl.GetName(), "unique_id": tl.GetUniqueId(), "start_frame": s0,
            "length": tl.GetEndFrame() - s0, "start_timecode": g(tl, "GetStartTimecode"),
            "settings": {k: g(tl, "GetSetting", k) for k in TL_SETTINGS},
            "markers": plain(g(tl, "GetMarkers") or {}), "tracks": {}}
    item_ids, where, objs = {}, {}, []
    for tt in ("video", "audio", "subtitle"):
        for i in range(1, (g(tl, "GetTrackCount", tt) or 0) + 1):
            key = "%s%d" % (tt[0].upper(), i)
            items = []
            for it in tl.GetItemListInTrack(tt, i) or []:
                mpi = g(it, "GetMediaPoolItem")
                mpi_uid = g(mpi, "GetUniqueId") if mpi and not isinstance(mpi, str) else None
                aid = asset_by_mpi(mpi_uid)
                uid = g(it, "GetUniqueId")
                d = {"name": it.GetName(), "track": key, "start": it.GetStart() - s0, "end": it.GetEnd() - s0,
                     "duration": it.GetDuration(), "source_start": g(it, "GetSourceStartFrame"),
                     "source_end": g(it, "GetSourceEndFrame"), "left_offset": g(it, "GetLeftOffset"),
                     "right_offset": g(it, "GetRightOffset"), "enabled": g(it, "GetClipEnabled"),
                     "clip_color": g(it, "GetClipColor"), "mpi_uid": mpi_uid, "asset_id": aid,
                     "file": REG["assets"].get(aid, {}).get("file") if aid else None,
                     "properties": plain(g(it, "GetProperty") or {}),
                     "markers": plain(g(it, "GetMarkers") or {}), "state": item_state(it)}
                items.append(d)
                item_ids.setdefault(key, []).append(uid)
                where[uid] = "%s@%s" % (key, d["start"])
                objs.append((it, d))
            snap["tracks"][key] = {"name": g(tl, "GetTrackName", tt, i),
                                   "enabled": g(tl, "GetIsTrackEnabled", tt, i),
                                   "locked": g(tl, "GetIsTrackLocked", tt, i), "items": items,
                                   "gaps": gaps(items)}
    # Link groups by partner position (track@start), so they are part of the revision without unique ids.
    for it, d in objs:
        partners = g(it, "GetLinkedItems")
        if isinstance(partners, (list, tuple)):
            d["linked"] = sorted(where.get(g(p, "GetUniqueId"), "<outside>") for p in partners)
        else:
            d["linked"] = partners  # None or an "<error ...>" marker: recorded, never guessed
    snap["revision"] = hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest()
    snap["item_unique_ids"] = item_ids  # recorded, excluded from the revision
    return snap


def by_uid(snap):
    """{unique_id: item dict} from a snapshot (ids are kept outside the revision, in parallel lists)."""
    out = {}
    for key, tr in snap["tracks"].items():
        for uid, d in zip(snap["item_unique_ids"].get(key, []), tr["items"]):
            out[uid] = d
    return out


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
    return {"product": R.GetProductName(), "version": R.GetVersionString(), "root": ROOT, "bridge": VERSION,
            "current_project": cur.GetName() if cur else None,
            "project_uid_supported": bool(cur and isinstance(g(cur, "GetUniqueId"), str)
                                          and not g(cur, "GetUniqueId").startswith("<")),
            "uptime_s": round(time.time() - RUN["started"], 1), "instance": RUN["instance"], "pid": os.getpid(),
            "parent_pid": os.getppid(), "pending_reconciliation": pending_reconciliation()}


def op_list_registry(a):
    return {"projects": REG["projects"], "assets": REG["assets"]}


def op_create_project(a):
    name = PREFIX + a["label"]
    if not may_leave_current():
        raise Conflict("open project is not bridge-registered; refusing to switch away from it")
    if name in (pm().GetProjectListInCurrentFolder() or []):
        raise Conflict("project name exists: " + name)
    cur = pm().GetCurrentProject()
    if cur and cur.GetName() not in UNTITLED and not pm().SaveProject():
        raise Err("saving the open project failed; not switching away from it")  # nothing changed
    # Register BEFORE creating, so a half-finished creation is known and blocks further automation.
    pid = "p_" + secrets.token_hex(8)
    REG["projects"][pid] = {"name": name, "uid": None, "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    begin_mutation(pid)
    save(REGISTRY, REG)
    proj = pm().CreateProject(name)
    if not proj:
        raise Uncertain("CreateProject returned no project (it may or may not exist)")
    uid = g(proj, "GetUniqueId")
    REG["projects"][pid]["uid"] = uid if isinstance(uid, str) and not uid.startswith("<") else None
    save(REGISTRY, REG)
    sets = {k: proj.SetSetting(k, v) for k, v in (("timelineFrameRate", a["fps"]),
            ("timelineResolutionWidth", str(a["width"])), ("timelineResolutionHeight", str(a["height"])))}
    if not all(sets.values()):
        raise Uncertain("project created but settings rejected: %r" % sets)
    save_project()
    return {"project_id": pid, "name": name, "settings": sets}


def op_open_project(a):
    reg = registered(a["project_id"])
    cur = pm().GetCurrentProject()
    if is_target(cur, reg):
        return {"opened": reg["name"], "switched": False}
    if not may_leave_current():
        raise Conflict("open project is not bridge-registered; refusing to switch away from it")
    if cur and cur.GetName() not in UNTITLED and not pm().SaveProject():
        raise Err("saving the open project failed; not switching away from it")  # nothing changed
    begin_mutation(a["project_id"])  # switches the open project
    proj = pm().LoadProject(reg["name"])
    if not is_target(proj, reg):
        raise Uncertain("loaded project does not match registry identity")
    return {"opened": reg["name"], "switched": True}


def op_import_assets(a):
    pid = a["project_id"]
    proj = current_project(pid)
    mp = proj.GetMediaPool()
    # Validate the WHOLE request before the first import, so a bad entry cannot leave a partial import.
    paths, seen = {}, set()
    for spec in a["assets"]:
        aid = spec["asset_id"]
        path = os.path.realpath(os.path.join(MEDIA, spec["file"]))
        if not path.startswith(os.path.realpath(MEDIA) + os.sep) or not os.path.isfile(path):
            raise Bad("media file not found inside media root: %r" % spec["file"])
        if aid in REG["assets"] or aid in seen:
            raise Conflict("asset_id already registered or repeated: " + aid)
        seen.add(aid)
        paths[aid] = path
    if not mp.SetCurrentFolder(mp.GetRootFolder()):
        raise Err("SetCurrentFolder(root) failed")  # selection only, nothing imported
    out = {}
    for spec in a["assets"]:
        aid, path = spec["asset_id"], paths[spec["asset_id"]]
        st = os.stat(path)
        begin_mutation(pid)
        items = mp.ImportMedia([path]) or []
        if len(items) != 1:  # earlier assets in this request ARE imported and registered
            raise Uncertain("ImportMedia returned %d items for %s after %d of %d assets were imported"
                            % (len(items), spec["file"], len(out), len(a["assets"])))
        clip = items[0]
        props = plain(clip.GetClipProperty() or {})
        REG["assets"][aid] = {"project_id": pid, "file": spec["file"], "size": st.st_size,
                              "mtime": st.st_mtime, "mpi_uid": clip.GetUniqueId(),
                              "fps": props.get("FPS"), "frames": props.get("Frames"),
                              "has_audio": has_audio(props)}
        save(REGISTRY, REG)
        out[aid] = {k: props.get(k) for k in ("File Name", "FPS", "Resolution", "Frames", "Duration",
                    "Video Codec", "Audio Codec", "Audio Ch", "Format", "Type", "Start TC", "Field Dominance")}
    save_project()
    return {"imported": out}


def has_audio(props):
    """From Resolve's clip properties (recorded at import; checked against ffprobe in live run L3)."""
    ch = str(props.get("Audio Ch") or "").strip()
    return ("Audio" in str(props.get("Type") or "")) or (ch.isdigit() and int(ch) > 0)


def op_build_timeline(a):
    pid = a["project_id"]
    proj = current_project(pid)
    if a["expected_revision"] != "absent" or timeline(proj, a["timeline"], must=False):
        raise Conflict("build_timeline only creates a new timeline (expected_revision must be 'absent')")
    mp = proj.GetMediaPool()
    infos = [{"mediaPoolItem": media_item(proj, s["asset_id"], pid), "startFrame": s["src_in"],
              "endFrame": s["src_out"]} for s in a["segments"]]  # endFrame is EXCLUSIVE (exp 002)
    begin_mutation(pid)
    tl = mp.CreateEmptyTimeline(a["timeline"])
    if not tl:
        raise Uncertain("CreateEmptyTimeline failed")
    if not switch(proj, tl):
        raise Uncertain("SetCurrentTimeline(new) failed; nothing appended")
    added = mp.AppendToTimeline(infos) or []
    snap = snapshot(tl)
    # Durations are NOT compared: with mixed frame rates the timeline duration is converted, and
    # exp 004 showed GetSourceEndFrame is inconsistent (requested 105 -> 104, 50 -> 49).
    got = [i["asset_id"] for i in v1(snap)]
    want = [s["asset_id"] for s in a["segments"]]
    if not added or got != want:  # v2.2: not len(added) == len(infos) (exp 004 live: 1 item returned per A/V clip)
        raise Uncertain("timeline built but postcondition failed: added %d, V1 %r, expected %r"
                        % (len(added), got, want))
    save_project()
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
    clip = media_item(proj, a["asset_id"], pid)
    rec = before["start_frame"] + max([i["end"] for i in v1(before)] or [0])
    begin_mutation(pid)
    if not switch(proj, tl):
        raise Uncertain("SetCurrentTimeline failed before append")
    added = proj.GetMediaPool().AppendToTimeline([{"mediaPoolItem": clip, "startFrame": a["src_in"],
                                                   "endFrame": a["src_out"], "trackIndex": 1, "recordFrame": rec}]) or []
    after = snapshot(tl)
    n0 = len(v1(before))
    preserved = v1(after)[:n0] == v1(before)
    new = v1(after)[n0:]
    # Enforced postconditions (v2.1). Before, `preserved_prior_v1: false` could be returned as 200.
    problems = []
    if len(added) != 1:
        problems.append("AppendToTimeline returned %d items" % len(added))
    if not preserved:
        problems.append("prior V1 items changed")
    if len(new) != 1:
        problems.append("%d new V1 items, expected 1" % len(new))
    elif new[0]["asset_id"] != a["asset_id"] or new[0]["start"] != rec - before["start_frame"]:
        problems.append("new item is %r at %r, expected %r at %r" % (new[0]["asset_id"], new[0]["start"],
                        a["asset_id"], rec - before["start_frame"]))
    if problems:
        raise Uncertain("append postcondition failed: " + "; ".join(problems))
    save_project()
    return {"added": len(added), "new_items": new, "preserved_prior_v1": True,
            "before_revision": before["revision"], "snapshot": after}


def op_derive_vertical(a):
    """Duplicate an edited timeline as 1080x1920. Fit/letterbox (scale to fit), NOT a reframe."""
    proj = current_project(a["project_id"])
    src = timeline(proj, a["timeline"])
    before = check_revision(src, a["expected_revision"])
    if timeline(proj, a["new_timeline"], must=False):
        raise Conflict("timeline exists: " + a["new_timeline"])
    begin_mutation(a["project_id"])
    if not switch(proj, src):
        raise Uncertain("SetCurrentTimeline failed before duplicate")
    dup = src.DuplicateTimeline(a["new_timeline"])
    if not dup:
        raise Uncertain("DuplicateTimeline failed")
    sets = {k: dup.SetSetting(k, v) for k, v in (("useCustomSettings", "1"),
            ("timelineResolutionWidth", "1080"), ("timelineResolutionHeight", "1920"))}
    if not all(sets.values()):
        raise Uncertain("vertical settings rejected: %r" % sets)
    after_src = snapshot(src)
    if after_src["revision"] != before["revision"]:
        raise Uncertain("source timeline changed while deriving the vertical timeline")
    save_project()
    return {"source_unchanged": True, "snapshot": snapshot(dup)}


# ---- v2.2 editing primitives (W3-A) -------------------------------------------------------
# Only these timeline mutations are native in Resolve 21.0.3's scripting API: AppendToTimeline with trackIndex /
# recordFrame / mediaType (placement), DeleteClips(items, ripple) (removal), SetClipsLinked. Trim, move and split are
# ITEM REPLACEMENTS (remove + place), offered only when the request says "method": "replace_item".
UNPROTECTED = ("grades and node graphs", "effects and OFX", "retime/speed", "audio levels, fades and keyframes",
               "transitions", "Fusion comp internals", "any item state this API does not expose")
COPIED_PROPS = ("Pan", "Tilt", "ZoomX", "ZoomY", "ZoomGang", "RotationAngle", "AnchorPointX", "AnchorPointY", "Pitch",
                "Yaw", "FlipX", "FlipY", "CropLeft", "CropRight", "CropTop", "CropBottom", "CropSoftness", "CropRetain",
                "CompositeMode", "Opacity")


def keep_pre(rid, snap):
    """Persist the pre-mutation snapshot BEFORE the first mutation: the basis for non-destructive recovery."""
    d = os.path.join(STATE_DIR, "pre")
    os.makedirs(d, mode=0o700, exist_ok=True)
    path = os.path.join(d, rid + ".json")
    save(path, snap)
    return path


def tl_fps(snap):
    try:
        return float(snap["settings"]["timelineFrameRate"])
    except (TypeError, ValueError):
        raise Conflict("timeline frame rate unreadable: %r" % snap["settings"].get("timelineFrameRate"))


def asset_fps(aid):
    try:
        return float(REG["assets"][aid]["fps"])
    except (KeyError, TypeError, ValueError):
        return None


def same_rate(snap, aid):
    f = asset_fps(aid)
    return f is not None and abs(f - tl_fps(snap)) < 1e-6


def tl_duration(snap, aid, src_in, src_out):
    """Timeline frames a source range occupies. Exact only when the clip rate equals the timeline rate; otherwise an
    upper bound used only for the overlap check (Resolve converts; exp 004 saw 105 -> 104)."""
    n = src_out - src_in
    f = asset_fps(aid)
    if f is None or same_rate(snap, aid):
        return n
    return int(-(-n * tl_fps(snap) // f)) + 1


def track_key(kind, idx):
    return "%s%d" % (kind[0].upper(), idx)


def check_track(snap, key):
    tr = snap["tracks"].get(key)
    if tr is None:
        raise Bad("no track " + key)
    if tr["locked"] is True:
        raise Conflict("track %s is locked" % key)
    return tr


def check_free(snap, key, start, end, exclude_uids=()):
    """Refuse an overlap with any existing item on the target track (no overwrite editing in W3-A)."""
    tr = check_track(snap, key)
    for uid, d in zip(snap["item_unique_ids"].get(key, []), tr["items"]):
        if uid in exclude_uids:
            continue
        if d["start"] < end and start < d["end"]:
            raise Conflict("target range %s[%d,%d) overlaps item %s [%d,%d); overwrite is not offered"
                           % (key, start, end, d["name"], d["start"], d["end"]))


def find_items(tl, uids):
    """Timeline item objects by unique id. Every id must exist exactly once."""
    found = {}
    for tt in ("video", "audio", "subtitle"):
        for i in range(1, (g(tl, "GetTrackCount", tt) or 0) + 1):
            for it in tl.GetItemListInTrack(tt, i) or []:
                u = g(it, "GetUniqueId")
                if u in uids:
                    if u in found:
                        raise Conflict("unique id is not unique: " + u)
                    found[u] = it
    missing = [u for u in uids if u not in found]
    if missing:
        raise Conflict("items not on this timeline: %s" % missing)
    return found


def group_uids(tl, uid):
    """The link group of an item (itself plus GetLinkedItems), as unique ids."""
    it = find_items(tl, [uid])[uid]
    partners = g(it, "GetLinkedItems")
    if isinstance(partners, str):
        raise Conflict("GetLinkedItems failed for %s: %s" % (uid, partners))
    return sorted({uid} | {g(p, "GetUniqueId") for p in partners or []})


def diff_items(before, after, touched):
    """Untouched items must be identical (all fields). Returns a list of problems."""
    b, a = by_uid(before), by_uid(after)
    probs = []
    for u, d in b.items():
        if u in touched:
            continue
        if u not in a:
            probs.append("untouched item %s (%s) disappeared" % (u, d["name"]))
        elif a[u] != d:
            ch = sorted(k for k in set(d) | set(a[u]) if d.get(k) != a[u].get(k))
            probs.append("untouched item %s (%s) changed: %s" % (u, d["name"], ch))
    return probs


def ensure_current(proj, tl):
    if not switch(proj, tl):
        raise Uncertain("SetCurrentTimeline failed")


def place(proj, clip, src_in, src_out, media_type, track, rec_abs):
    info = {"mediaPoolItem": clip, "startFrame": src_in, "endFrame": src_out, "trackIndex": track, "recordFrame": rec_abs}
    if media_type:
        info["mediaType"] = media_type
    return proj.GetMediaPool().AppendToTimeline([info]) or []


def new_items(before, after):
    b = by_uid(before)
    return {u: d for u, d in by_uid(after).items() if u not in b}


def op_place_clip(a):
    """Native placement of one source range at a record frame on one track: video only, audio only, or both (linked).
    Refuses overlaps (no overwrite) and locked tracks before any mutation."""
    pid = a["project_id"]
    proj = current_project(pid)
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    clip = media_item(proj, a["asset_id"], pid)
    aud = REG["assets"][a["asset_id"]].get("has_audio")
    if a["media"] == "audio" and not aud:
        raise Bad("asset has no audio")
    kinds = {"video": ["video"], "audio": ["audio"], "both": ["video", "audio"] if aud else ["video"]}[a["media"]]
    dur = tl_duration(before, a["asset_id"], a["src_in"], a["src_out"])
    for k in kinds:
        check_free(before, track_key(k, a["track"]), a["record_frame"], a["record_frame"] + dur)
    keep_pre(a["request_id"], before)
    begin_mutation(pid)
    ensure_current(proj, tl)
    mt = {"video": 1, "audio": 2, "both": None}[a["media"]]
    added = place(proj, clip, a["src_in"], a["src_out"], mt, a["track"], before["start_frame"] + a["record_frame"])
    after = snapshot(tl)
    new = new_items(before, after)
    probs = diff_items(before, after, set())
    # Exp 004 live: AppendToTimeline returned ONE item for a clip placed with its audio, so the return value is not
    # a count. The snapshot (all tracks) is the postcondition.
    if not added:
        probs.append("AppendToTimeline returned no items")
    if len(new) != len(kinds):
        probs.append("%d new items on the timeline, expected %d" % (len(new), len(kinds)))
    want = sorted(track_key(k, a["track"]) for k in kinds)
    if sorted(d["track"] for d in new.values()) != want:
        probs.append("new items on %s, expected %s" % (sorted(d["track"] for d in new.values()), want))
    for d in new.values():
        if d["asset_id"] != a["asset_id"] or d["start"] != a["record_frame"]:
            probs.append("new item %s at %r, expected %s at %d" % (d["asset_id"], d["start"], a["asset_id"], a["record_frame"]))
        if same_rate(before, a["asset_id"]) and d["duration"] != a["src_out"] - a["src_in"]:
            probs.append("new item duration %r, expected %d" % (d["duration"], a["src_out"] - a["src_in"]))
    if len(new) == 2 and any(len(d.get("linked") or []) != 1 for d in new.values()):
        probs.append("video and audio of the placement are not linked to each other: %r"
                     % [d.get("linked") for d in new.values()])
    if probs:
        raise Uncertain("place_clip postcondition failed: " + "; ".join(probs))
    save_project()
    return {"new_items": new, "before_revision": before["revision"], "snapshot": after}


def op_add_track(a):
    """Native Timeline.AddTrack (appended at the end; audio as stereo). Every existing track and item is unchanged."""
    pid = a["project_id"]
    proj = current_project(pid)
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    n0 = g(tl, "GetTrackCount", a["kind"])
    keep_pre(a["request_id"], before)
    begin_mutation(pid)
    ok = tl.AddTrack(a["kind"], "stereo") if a["kind"] == "audio" else tl.AddTrack(a["kind"])
    after = snapshot(tl)
    probs = [] if ok else ["AddTrack returned %r" % (ok,)]
    if g(tl, "GetTrackCount", a["kind"]) != n0 + 1:
        probs.append("track count %r, expected %d" % (g(tl, "GetTrackCount", a["kind"]), n0 + 1))
    probs += diff_items(before, after, set())
    probs += ["existing track %s changed" % k for k, t in before["tracks"].items()
              if {x: after["tracks"].get(k, {}).get(x) for x in ("name", "enabled", "locked")}
              != {x: t[x] for x in ("name", "enabled", "locked")}]
    if probs:
        raise Uncertain("add_track postcondition failed: " + "; ".join(probs))
    save_project()
    return {"track": track_key(a["kind"], n0 + 1), "snapshot": after}


def op_remove_items(a):
    """Native removal (DeleteClips). Every member of a link group must be named, or the request is refused."""
    pid = a["project_id"]
    proj = current_project(pid)
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    uids = sorted(set(a["unique_ids"]))
    objs = find_items(tl, uids)
    for u in uids:
        rest = set(group_uids(tl, u)) - set(uids)
        if rest:
            raise Conflict("item %s is linked to %s, which the request does not name; name the whole group" % (u, sorted(rest)))
    b = by_uid(before)
    first = min(b[u]["start"] for u in uids)
    keep_pre(a["request_id"], before)
    begin_mutation(pid)
    ensure_current(proj, tl)
    ok = tl.DeleteClips([objs[u] for u in uids], bool(a["ripple"]))
    after = snapshot(tl)
    aft = by_uid(after)
    probs = [] if ok else ["DeleteClips returned %r" % (ok,)]
    probs += ["item %s still present" % u for u in uids if u in aft]
    shifts = {}
    if not a["ripple"]:
        probs += diff_items(before, after, set(uids))
    else:
        for u, d in b.items():
            if u in uids:
                continue
            if u not in aft:
                probs.append("untouched item %s disappeared" % u)
                continue
            x = aft[u]
            same = {k: v for k, v in d.items() if k not in ("start", "end", "linked")}
            if same != {k: v for k, v in x.items() if k not in ("start", "end", "linked")}:
                probs.append("item %s changed beyond position" % u)
            if d["end"] <= first and (x["start"], x["end"]) != (d["start"], d["end"]):
                probs.append("item %s before the removed range moved" % u)
            if x["start"] != d["start"]:
                shifts[u] = {"track": d["track"], "from": d["start"], "to": x["start"]}
    if probs:
        raise Uncertain("remove_items postcondition failed: " + "; ".join(probs))
    save_project()
    return {"removed": uids, "ripple": a["ripple"], "observed_shifts": shifts,
            "gaps": {k: t["gaps"] for k, t in after["tracks"].items()}, "snapshot": after}


def replace(a, plan_fn):
    """Item replacement (trim / move / split). Never implicit: the schema requires "method": "replace_item".
    plan_fn(item dict, fps) -> list of pieces {"start", "src_in", "src_out"} (timeline-relative start)."""
    pid = a["project_id"]
    proj = current_project(pid)
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    b = by_uid(before)
    group = group_uids(tl, a["unique_id"])
    members = [b[u] for u in group]
    ref = b[a["unique_id"]]
    for d in members:  # a consistent A/V group: same asset, position and source range
        if (d["asset_id"], d["start"], d["end"], d["source_start"]) != (ref["asset_id"], ref["start"], ref["end"], ref["source_start"]):
            raise Conflict("link group is not one source range at one position; refusing: %r"
                           % [(m["track"], m["asset_id"], m["start"]) for m in members])
        if d["asset_id"] is None:
            raise Conflict("item is not a registered asset (title, generator or foreign media); refusing")
        st = d["state"]
        if st["fusion_comps"] or st["takes"] or st["flags"] or (isinstance(st["versions"], int) and st["versions"] > 1) or d["markers"]:
            raise Conflict("item %s has item-level state a replacement cannot carry over: %r markers=%d"
                           % (d["track"], st, len(d["markers"])))
        if any(isinstance(st[k], str) for k in st):
            raise Conflict("item-level state unreadable, cannot prove it is safe to replace: %r" % st)
    if not same_rate(before, ref["asset_id"]):
        raise Conflict("clip rate %r differs from timeline rate: exact frame mapping for replacement is unverified; refusing"
                       % REG["assets"][ref["asset_id"]].get("fps"))
    pieces = plan_fn(ref)
    frames = int(float(REG["assets"][ref["asset_id"]].get("frames") or 0)) or None
    for pc in pieces:
        if pc["src_in"] < 0 or pc["src_out"] <= pc["src_in"] or (frames and pc["src_out"] > frames) or pc["start"] < 0:
            raise Bad("piece outside the source media or timeline: %r" % pc)
        for d in members:
            check_free(before, d["track"], pc["start"], pc["start"] + pc["src_out"] - pc["src_in"], exclude_uids=group)
    keep_pre(a["request_id"], before)
    clip = media_item(proj, ref["asset_id"], pid)
    setter_false = []
    begin_mutation(pid)
    ensure_current(proj, tl)
    objs = find_items(tl, group)
    if not tl.DeleteClips([objs[u] for u in group], False):
        raise Uncertain("DeleteClips returned False for the items being replaced")
    for pc in pieces:
        made = []
        for d in members:
            made += place(proj, clip, pc["src_in"], pc["src_out"], 1 if d["track"][0] == "V" else 2,
                          int(d["track"][1:]), before["start_frame"] + pc["start"])
        if len(made) != len(members):
            raise Uncertain("placement returned %d items, expected %d" % (len(made), len(members)))
        if len(made) > 1 and not tl.SetClipsLinked(made, True):
            raise Uncertain("SetClipsLinked returned False")
        for it, d in zip(made, members):
            # W3-A live finding (run 20261207-190028): Resolve 21.0.3 SetProperty("AnchorPointX", 0.0) returned False on
            # a new item whose AnchorPointX already read 0.0. A setter's return value is therefore not the verdict: equal
            # values are not set, and the read-back postcondition below decides. False returns are recorded.
            for k in COPIED_PROPS:
                if k in d["properties"] and plain(g(it, "GetProperty", k)) != d["properties"][k]:
                    if it.SetProperty(k, d["properties"][k]) is not True:
                        setter_false.append("%s:%s" % (d["track"], k))
            if d["clip_color"] and not it.SetClipColor(d["clip_color"]):
                raise Uncertain("SetClipColor failed")
            if d["enabled"] is False and not it.SetClipEnabled(False):
                raise Uncertain("SetClipEnabled failed")
    after = snapshot(tl)
    new = new_items(before, after)
    aft = by_uid(after)
    probs = diff_items(before, after, set(group))
    probs += ["replaced item %s still present" % u for u in group if u in aft]
    want = sorted((d["track"], pc["start"], pc["start"] + pc["src_out"] - pc["src_in"], pc["src_in"])
                  for pc in pieces for d in members)
    got = sorted((d["track"], d["start"], d["end"], d["source_start"]) for d in new.values())
    if got != want:
        probs.append("new items %r, expected %r" % (got, want))
    for d in new.values():
        m = next(x for x in members if x["track"] == d["track"])
        for k in COPIED_PROPS:
            if k in m["properties"] and d["properties"].get(k) != m["properties"][k]:
                probs.append("property %s on %s reads back %r, expected %r" % (k, d["track"], d["properties"].get(k), m["properties"][k]))
        if d["enabled"] != m["enabled"] or d["clip_color"] != m["clip_color"]:
            probs.append("enabled/colour not carried over on %s" % d["track"])
        if len(members) > 1 and len(d.get("linked") or []) != len(members) - 1:
            probs.append("new item on %s linked to %r" % (d["track"], d.get("linked")))
    if probs:
        raise Uncertain("%s postcondition failed: %s" % (a.get("_op"), "; ".join(probs)))
    save_project()
    return {"method": "replace_item", "replaced": group, "new_items": new,
            "identity_changed": {"old": group, "new": sorted(new)},
            "carried_over": ["position/source range as requested", "link group"] + ["properties: " + ", ".join(COPIED_PROPS), "clip colour", "enabled"],
            "unprotected_attributes": list(UNPROTECTED), "setter_returned_false": setter_false,
            "before_revision": before["revision"], "snapshot": after}


def op_trim_item(a):
    """Set an item's timeline edges [new_start, new_end) on the same track, keeping source-to-record alignment."""
    def plan(d):
        if a["new_end"] <= a["new_start"]:
            raise Bad("new_end must be > new_start")
        src_in = d["source_start"] + (a["new_start"] - d["start"])
        return [{"start": a["new_start"], "src_in": src_in, "src_out": src_in + a["new_end"] - a["new_start"]}]
    return replace(dict(a, _op="trim_item"), plan)


def op_move_item(a):
    """Move an item (and its link group) to new_start on the same tracks; the source range is unchanged."""
    def plan(d):
        return [{"start": a["new_start"], "src_in": d["source_start"], "src_out": d["source_start"] + d["end"] - d["start"]}]
    return replace(dict(a, _op="move_item"), plan)


def op_split_item(a):
    """Split an item (and its link group) at timeline frame `at` into two contiguous items with abutting source ranges."""
    def plan(d):
        if not d["start"] < a["at"] < d["end"]:
            raise Bad("split point must be strictly inside the item")
        cut = d["source_start"] + a["at"] - d["start"]
        return [{"start": d["start"], "src_in": d["source_start"], "src_out": cut},
                {"start": a["at"], "src_in": cut, "src_out": d["source_start"] + d["end"] - d["start"]}]
    return replace(dict(a, _op="split_item"), plan)


def tc_of(snap, frame):
    fps = tl_fps(snap)
    if abs(fps - round(fps)) > 1e-6:
        raise Conflict("playhead control is limited to integer frame rates (drop-frame timecode unverified)")
    n, f = int(round(fps)), snap["start_frame"] + frame
    return "%02d:%02d:%02d:%02d" % (f // (3600 * n), f // (60 * n) % 60, f // n % 60, f % n)


def frame_of(snap, tc):
    n = int(round(tl_fps(snap)))
    h, m, sec, f = (int(x) for x in re.split(r"[:;]", tc))
    return ((h * 60 + m) * 60 + sec) * n + f - snap["start_frame"]


def op_get_playhead(a):
    proj = current_project(a["project_id"])
    tl = timeline(proj, a["timeline"])
    cur = proj.GetCurrentTimeline()
    if not cur or cur.GetUniqueId() != tl.GetUniqueId():
        raise Conflict("timeline is not the current timeline; the playhead belongs to the current timeline")
    tc = tl.GetCurrentTimecode()
    snap = snapshot(tl)
    return {"timecode": tc, "frame": frame_of(snap, tc) if tc else None, "page": g(R, "GetCurrentPage")}


def op_set_playhead(a):
    """UI state only: not a timeline mutation, not journaled, not part of the revision."""
    proj = current_project(a["project_id"])
    tl = timeline(proj, a["timeline"])
    snap = snapshot(tl)
    if a["frame"] > snap["length"]:
        raise Bad("frame beyond the timeline end")
    if not switch(proj, tl):
        raise Err("SetCurrentTimeline failed")
    if g(R, "GetCurrentPage") not in ("edit", "cut"):
        R.OpenPage("edit")
    tc = tc_of(snap, a["frame"])
    ok = tl.SetCurrentTimecode(tc)
    back = tl.GetCurrentTimecode()
    after = snapshot(tl)
    return {"requested": tc, "set_returned": ok, "read_back": back, "match": back == tc,
            "revision_unchanged": after["revision"] == snap["revision"]}


def op_list_timelines(a):
    """v2.3: read-only list of the open registered project's timelines (names and unique ids)."""
    proj = current_project(a["project_id"])
    cur = proj.GetCurrentTimeline()
    out = []
    for i in range(1, (proj.GetTimelineCount() or 0) + 1):
        t = proj.GetTimelineByIndex(i)
        out.append({"name": t.GetName(), "unique_id": t.GetUniqueId(), "current": bool(cur) and cur.GetUniqueId() == t.GetUniqueId()})
    return {"timelines": out}


def op_export_still(a):
    """v2.3: export the frame at `frame` as a PNG through Resolve's documented Project.ExportCurrentFrameAsStill. It makes the
    timeline current and moves the playhead (UI state, as set_playhead), never changes the timeline, and is not journaled.
    Which page the export needs is unverified, so the attempts are reported. The file stays in staging/stills."""
    proj = current_project(a["project_id"])
    tl = timeline(proj, a["timeline"])
    snap = snapshot(tl)
    if a["frame"] >= max(snap["length"], 1):
        raise Bad("frame beyond the timeline end")
    if not switch(proj, tl):
        raise Err("SetCurrentTimeline failed")
    page0 = g(R, "GetCurrentPage")
    if page0 not in ("edit", "cut", "color"):
        R.OpenPage("edit")
    tc = tc_of(snap, a["frame"])
    tl.SetCurrentTimecode(tc)
    out_dir = os.path.join(STAGING, "stills")
    os.makedirs(out_dir, mode=0o700, exist_ok=True)
    path = os.path.join(out_dir, "still-%s.png" % secrets.token_hex(6))
    attempts = []
    for page in (None, "color"):
        if page:
            R.OpenPage(page)
            tl.SetCurrentTimecode(tc)
        ok = g(proj, "ExportCurrentFrameAsStill", path)
        made = os.path.isfile(path) and os.path.getsize(path) > 0
        attempts.append({"page": g(R, "GetCurrentPage"), "returned": ok, "file_written": made})
        if made:
            break
    if g(R, "GetCurrentPage") != (page0 or "edit"):
        R.OpenPage(page0 if page0 in ("edit", "cut", "color") else "edit")
    back = tl.GetCurrentTimecode()
    after = snapshot(tl)
    made = os.path.isfile(path) and os.path.getsize(path) > 0
    return {"file": path if made else None, "bytes": os.path.getsize(path) if made else 0, "requested": tc, "read_back": back,
            "frame": a["frame"], "attempts": attempts, "revision": after["revision"],
            "revision_unchanged": after["revision"] == snap["revision"]}


def op_render(a):
    proj = current_project(a["project_id"])
    tl = timeline(proj, a["timeline"])
    before = check_revision(tl, a["expected_revision"])
    out_dir = os.path.join(STAGING, a["request_id"])
    if os.path.exists(out_dir):
        raise Conflict("staging dir exists for this request_id")
    cancel = os.path.join(CANCEL, a["request_id"])
    if os.path.exists(cancel):  # v2.4 (RS7)
        raise Conflict("a stop was requested before this render started: nothing was rendered")
    # Expectations for publication are bound HERE to the request and the authoritative snapshot,
    # so publish.py does not take them from its caller (v2.1).
    audio_items = sum(len(t["items"]) for k, t in before["tracks"].items() if k.startswith("A"))
    bound = {"width": a["width"], "height": a["height"], "fps": float(before["settings"]["timelineFrameRate"]),
              "frames": before["length"], "codec": "h264", "audio": "required" if audio_items else "any"}
    begin_mutation(a["project_id"])  # render settings and jobs are project state
    os.makedirs(out_dir)
    if not switch(proj, tl):
        raise Uncertain("SetCurrentTimeline failed before render")
    R.OpenPage("deliver")
    job, ended = None, True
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
        stop_reason, peak, stop_returned = "cancel_file" if os.path.exists(cancel) else None, 0, None
        if stop_reason is None:
            ended = False
            if not proj.StartRendering([job], isInteractiveMode=False):
                ended = not proj.IsRenderingInProgress()
                raise Err("StartRendering returned False")
        while stop_reason is None and proj.IsRenderingInProgress():
            st = proj.GetRenderJobStatus(job) or {}
            peak = max(peak, st.get("CompletionPercentage", 0) or 0)
            if stop_reason is None and os.path.exists(cancel):
                stop_reason = "cancel_file"
            elif stop_reason is None and time.time() - t0 > a["max_seconds"]:
                stop_reason = "max_seconds"
            if stop_reason:
                stop_returned = proj.StopRendering()
                break
            time.sleep(0.1)
        deadline = time.time() + 30
        while proj.IsRenderingInProgress() and time.time() < deadline:
            time.sleep(0.1)
        ended = not proj.IsRenderingInProgress()
        if not ended:
            raise Uncertain("Resolve still reports a render 30 s after %s; look at the Deliver page" % stop_reason)
        status = plain(proj.GetRenderJobStatus(job) or {})
        seconds = round(time.time() - t0, 2)
    finally:
        if ended:  # v2.4: a job that may still run stays visible on the Deliver page
            if job:
                g(proj, "DeleteRenderJob", job)
            R.OpenPage("edit")
    after = snapshot(tl)
    completed = (stop_reason is None and status.get("JobStatus") == "Complete"
                 and status.get("CompletionPercentage") == 100)
    files = sorted(os.listdir(out_dir))
    return {"completed": completed, "status": status, "stop_reason": stop_reason, "seconds": seconds, "render_ended": ended, "stop_returned": stop_returned,
            "peak_percent": peak, "staging_dir": out_dir, "files": files,
            "rendered_revision": before["revision"], "expect": bound, "request_id": a["request_id"],
            "revision_changed_during_render": after["revision"] != before["revision"]}


def op_save(a):
    current_project(a["project_id"])
    return {"saved": save_project()}


def reconcile_report(pid):
    """Read-only state report for a flagged project. The caller must inspect it and send back its
    digest; the flag is cleared only if the state has not changed in between."""
    reg = registered(pid)
    cur = pm().GetCurrentProject()
    rep = {"project_id": pid, "name": reg["name"], "flag": reg.get("needs_reconciliation"),
           "exists": reg["name"] in (pm().GetProjectListInCurrentFolder() or []), "open": is_target(cur, reg)}
    if rep["open"]:
        tls = [cur.GetTimelineByIndex(i) for i in range(1, (cur.GetTimelineCount() or 0) + 1)]
        rep["timelines"] = {t.GetName(): snapshot(t)["revision"] for t in tls}
        pool = sorted(c.GetUniqueId() for c in cur.GetMediaPool().GetRootFolder().GetClipList() or [])
        mine = {x["mpi_uid"] for x in REG["assets"].values() if x["project_id"] == pid}
        rep["media_pool_uids"] = pool
        rep["unregistered_pool_items"] = [u for u in pool if u not in mine]
        rep["registered_assets_missing"] = sorted(aid for aid, x in REG["assets"].items()
                                                  if x["project_id"] == pid and x["mpi_uid"] not in pool)
    elif rep["exists"]:
        raise Conflict("project exists but is not open; call open_project before reconciling")
    # v2.2: pre-mutation snapshots of uncertain requests, for non-destructive manual recovery (nothing is replayed).
    rep["pre_snapshots"] = {rid: os.path.join(STATE_DIR, "pre", rid + ".json") for rid, j in sorted(JRN.items())
                            if j.get("project_id") == pid and j.get("state") == "needs_reconciliation"
                            and os.path.exists(os.path.join(STATE_DIR, "pre", rid + ".json"))}
    rep["state_digest"] = hashlib.sha256(json.dumps(rep, sort_keys=True, default=str).encode()).hexdigest()
    return rep


def op_reconcile(a):
    rep = reconcile_report(a["project_id"])
    if a["state_digest"] == "inspect":
        return {"report": rep, "cleared": False}
    if a["state_digest"] != rep["state_digest"]:
        raise Conflict("state changed since it was inspected; inspect again")
    reg = REG["projects"][a["project_id"]]
    reg.setdefault("reconciled", []).append({"flag": reg.pop("needs_reconciliation", None),
                                             "state_digest": rep["state_digest"],
                                             "t": time.strftime("%Y-%m-%dT%H:%M:%S")})
    save(REGISTRY, REG)
    return {"report": rep, "cleared": True}


def op_stop(a):
    RUN["stop"] = True
    return {"stopping": True, "requests_served": RUN["requests"]}


OPS = {k: globals()["op_" + k] for k in SCHEMA}


def run_op(op, args):
    """v2.4 (TI1, TI6): run one operation and add which project answered and what happened to the open timeline."""
    pid = args.get("project_id")
    cur = pm().GetCurrentProject() if pid in REG["projects"] else None
    before = open_timeline(cur) if is_target(cur, registered(pid) if cur else {}) else None  # nothing is read from another project
    res = OPS[op](args)
    cur = pm().GetCurrentProject() if pid in REG["projects"] else None
    if cur and is_target(cur, registered(pid)):
        uid, after = g(cur, "GetUniqueId"), open_timeline(cur)
        res = dict(res, identity={"project_id": pid, "project_uid": uid if isinstance(uid, str) and not uid.startswith("<") else None},
                   view={"before": before, "after": after, "switches": CTX["switches"], "restored": CTX["restored"]})
    return res


def dispatch(op, args):
    validate(op, args)
    rid = args.get("request_id")
    CTX.update(mutated=False, pid=args.get("project_id"), rid=rid, switches=0, restored=None)
    if rid and op != "reconcile" and pending_reconciliation():
        raise Conflict("reconciliation required before further automated changes: %s"
                       % pending_reconciliation())
    if not rid:
        try:
            return run_op(op, args)
        except Exception as e:  # noqa: BLE001
            if CTX["mutated"]:
                flag_reconciliation(CTX["pid"], "%s: %s" % (op, e))
                raise Uncertain("%s failed after changing Resolve state: %s; reconciliation required" % (op, e))
            raise
    digest = hashlib.sha256(json.dumps([op, args], sort_keys=True).encode()).hexdigest()
    prev = JRN.get(rid)
    if prev:
        if prev["digest"] != digest:
            raise Conflict("request_id reused with different op/args")
        if prev["state"] != "done":
            raise Conflict("request_id %s was interrupted (state %s); re-read state" % (rid, prev["state"]))
        return dict(prev["result"], replayed=True)
    JRN[rid] = {"op": op, "digest": digest, "state": "started", "t": time.time(),
                "project_id": args.get("project_id")}
    save(JOURNAL, JRN)
    try:
        res = run_op(op, args)
    except Exception as e:  # noqa: BLE001
        if not CTX["mutated"]:  # failed before the first mutating call: nothing changed, id reusable
            del JRN[rid]
            save(JOURNAL, JRN)
            raise
        # v2.1: any failure after a mutation began is uncertain, whatever its code.
        JRN[rid].update(state="needs_reconciliation", error=str(e)[:500])
        save(JOURNAL, JRN)
        flag_reconciliation(CTX["pid"], "%s %s: %s" % (op, rid, e))
        if isinstance(e, Uncertain):
            raise
        raise Uncertain("%s failed after changing Resolve state (%s); reconciliation required" % (op, e))
    JRN[rid].update(state="done", result=res)
    save(JOURNAL, JRN)
    return res


class H(BaseHTTPRequestHandler):
    timeout = 10  # seconds per socket read; a stalled client is dropped
    server_version = "cw-bridge/2.2"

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
            return self.reply(e.code, {"ok": False, "op": op, "error": str(e),
                                       "needs_reconciliation": isinstance(e, Uncertain)})
        except Exception:  # noqa: BLE001
            log("500 op=%s" % op)
            return self.reply(500, {"ok": False, "op": op, "error": traceback.format_exc()[-2000:]})


def load_state():
    REG.update(load(REGISTRY, REG))
    JRN.update(load(JOURNAL, {}))
    for rid, j in JRN.items():  # a request left "started" by a crash may have mutated anything
        if j.get("state") == "started":
            j["state"] = "needs_reconciliation"
            flag_reconciliation(j.get("project_id"), "request %s interrupted (bridge restart)" % rid)
    save(JOURNAL, JRN)


def main():
    for d in (ROOT, MEDIA, STAGING, CANCEL, STATE_DIR):
        os.makedirs(d, mode=0o700, exist_ok=True)
    if not R:
        log("no resolve object")
        return
    # W3-A live finding: a second Scripts click started a second bridge process, which overwrote bridge.json and left
    # the first one running with an unknown token. Refuse to start while a recorded instance is alive.
    other = load(CFG, None)
    if other and other.get("pid") and other["pid"] != os.getpid():
        try:
            os.kill(other["pid"], 0)
            log("another bridge instance is running (pid %s); this start is refused" % other["pid"])
            return
        except ProcessLookupError:
            log("stale bridge.json from pid %s (not running); replacing it" % other["pid"])
        except PermissionError:
            log("bridge.json pid %s exists but cannot be checked; refusing to start" % other["pid"])
            return
    load_state()
    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.timeout = 0.5
    port = srv.server_address[1]
    fd = os.open(CFG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"host": "127.0.0.1", "port": port, "token": TOKEN, "pid": os.getpid(), "version": VERSION,
                   "instance": RUN["instance"], "parent_pid": os.getppid()}, f)
    log("listening 127.0.0.1:%d pid=%d instance=%s parent=%d" % (port, os.getpid(), RUN["instance"], os.getppid()))
    serve(srv)
    srv.server_close()
    if (load(CFG, {}) or {}).get("instance") == RUN["instance"]:  # never remove another instance's file
        os.remove(CFG)
    log("stopped (%s) after %d requests" % (RUN["stop_reason"] or "stop op", RUN["requests"]))


def parent_gone(ppid0):
    """v2.3 watchdog (W3-A live finding: bridge fuscript processes outlived a Resolve quit). When the process that started this
    bridge exits, this process is re-parented, so its parent pid changes. Nothing is ended except this process's own loop."""
    return os.getppid() != ppid0


def serve(srv, check_every=1.0):
    ppid0, last = os.getppid(), 0.0
    while not RUN["stop"]:
        srv.handle_request()  # returns after srv.timeout (0.5 s) when idle
        if time.time() - last >= check_every:
            last = time.time()
            if parent_gone(ppid0):
                RUN["stop"], RUN["stop_reason"] = True, "parent process %d gone (now %d)" % (ppid0, os.getppid())


if os.environ.get("CW_BRIDGE_NO_MAIN") != "1":  # tests import the module without serving
    main()

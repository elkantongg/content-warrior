"""Content Warrior in-app Resolve bridge (experiment 003).

Start ONCE per Resolve session from Workspace > Scripts > cw_bridge. It blocks on purpose: it
serves whitelisted operations on 127.0.0.1 until the `stop` op. Permissions are enforced here
in code: token auth, loopback only, op whitelist, media path confinement. There is no eval.
"""
import hmac
import json
import os
import secrets
import time
import traceback
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = "/Users/elkantongg/Movies/CW-EXP003"
MEDIA = ROOT + "/media"
RENDER = ROOT + "/render"
CFG = ROOT + "/bridge.json"
LOG = ROOT + "/bridge.log"

R = globals().get("resolve") or (globals().get("bmd") and bmd.scriptapp("Resolve"))  # noqa: F821
TOKEN = secrets.token_hex(32)
STATE = {"stop": False, "started": time.time(), "requests": 0}


def log(msg):
    with open(LOG, "a") as f:
        f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))


def media_path(name):
    p = os.path.realpath(os.path.join(MEDIA, name))
    if not p.startswith(os.path.realpath(MEDIA) + os.sep):
        raise PermissionError("media path outside sandbox root: %r" % name)
    if not os.path.isfile(p):
        raise FileNotFoundError(p)
    return p


def pm():
    return R.GetProjectManager()


def project(name):
    p = pm().GetCurrentProject()
    if not p or p.GetName() != name:
        p = pm().LoadProject(name)
    if not p:
        raise RuntimeError("cannot load project " + name)
    return p


def timeline(proj, name):
    for i in range(1, proj.GetTimelineCount() + 1):
        t = proj.GetTimelineByIndex(i)
        if t.GetName() == name:
            return t
    raise RuntimeError("no timeline " + name)


def snapshot(tl):
    s0 = tl.GetStartFrame()
    out = {"name": tl.GetName(), "unique_id": tl.GetUniqueId(), "length": tl.GetEndFrame() - s0,
           "width": tl.GetSetting("timelineResolutionWidth"),
           "height": tl.GetSetting("timelineResolutionHeight"),
           "fps": tl.GetSetting("timelineFrameRate"), "tracks": {}}
    for tt in ("video", "audio"):
        for i in range(1, (tl.GetTrackCount(tt) or 0) + 1):
            out["tracks"]["%s%d" % (tt[0].upper(), i)] = [{
                "name": it.GetName(), "start": it.GetStart() - s0, "end": it.GetEnd() - s0,
                "duration": it.GetDuration(), "source_start": it.GetSourceStartFrame()}
                for it in (tl.GetItemListInTrack(tt, i) or [])]
    return out


# ---- whitelisted operations -------------------------------------------------------------
def op_probe(a):
    cur = pm().GetCurrentProject()
    return {"product": R.GetProductName(), "version": R.GetVersionString(),
            "current_project": cur.GetName() if cur else None, "uptime_s": round(time.time() - STATE["started"], 1)}


def op_build(a):
    name = a["project"]
    if name in (pm().GetProjectListInCurrentFolder() or []):
        raise RuntimeError("project exists: " + name)
    proj = pm().CreateProject(name)
    for k, v in (("timelineFrameRate", "25"), ("timelineResolutionWidth", "1920"),
                 ("timelineResolutionHeight", "1080")):
        proj.SetSetting(k, v)
    mp = proj.GetMediaPool()
    clips = mp.ImportMedia([media_path(m) for m in a["media"]])
    order = {m: i for i, m in enumerate(a["media"])}
    clips = sorted(clips, key=lambda c: order[c.GetClipProperty("File Name")])
    tl = mp.CreateEmptyTimeline(a.get("timeline", "main"))
    proj.SetCurrentTimeline(tl)
    mp.AppendToTimeline(clips)
    pm().SaveProject()
    R.OpenPage("edit")
    return {"snapshot": snapshot(tl)}


def op_snapshot(a):
    proj = project(a["project"])
    return {"snapshot": snapshot(timeline(proj, a["timeline"]))}


def op_append(a):
    """Targeted edit: append `frames` frames of one media file at the end of V1. No rebuild."""
    proj = project(a["project"])
    tl = timeline(proj, a["timeline"])
    proj.SetCurrentTimeline(tl)
    before = snapshot(tl)
    mp = proj.GetMediaPool()
    clip = mp.ImportMedia([media_path(a["media"])])[0]
    frames = int(a["frames"])
    rec = tl.GetStartFrame() + max([i["end"] for i in before["tracks"]["V1"]] or [0])
    # exp 002 finding: endFrame is EXCLUSIVE, so endFrame = startFrame + frames.
    added = mp.AppendToTimeline([{"mediaPoolItem": clip, "startFrame": 0, "endFrame": frames,
                                  "trackIndex": 1, "recordFrame": rec}])
    pm().SaveProject()
    return {"added": len(added or []), "before": before, "after": snapshot(tl)}


def op_derive_vertical(a):
    """Duplicate an edited timeline and set the copy to 1080x1920 (fit/letterbox, no reframe)."""
    proj = project(a["project"])
    src = timeline(proj, a["timeline"])
    src_before = snapshot(src)
    proj.SetCurrentTimeline(src)
    dup = src.DuplicateTimeline(a["new_name"])
    if not dup:
        raise RuntimeError("DuplicateTimeline failed")
    sets = {k: dup.SetSetting(k, v) for k, v in (("useCustomSettings", "1"),
            ("timelineResolutionWidth", "1080"), ("timelineResolutionHeight", "1920"))}
    pm().SaveProject()
    return {"set": sets, "source_before": src_before, "source_after": snapshot(src),
            "derived": snapshot(dup)}


def op_render(a):
    proj = project(a["project"])
    tl = timeline(proj, a["timeline"])
    proj.SetCurrentTimeline(tl)
    R.OpenPage("deliver")
    ok_fmt = proj.SetCurrentRenderFormatAndCodec("mp4", "H264")
    ok_set = proj.SetRenderSettings({
        "SelectAllFrames": True, "TargetDir": RENDER, "CustomName": a["name"],
        "FormatWidth": int(a["width"]), "FormatHeight": int(a["height"]),
        "ExportVideo": True, "ExportAudio": True})
    job = proj.AddRenderJob()
    t0 = time.time()
    started = proj.StartRendering([job], isInteractiveMode=False)
    stopped_at = None
    stop_after = a.get("stop_after_percent")
    peak = 0
    while proj.IsRenderingInProgress() and time.time() - t0 < 600:
        st = proj.GetRenderJobStatus(job) or {}
        peak = max(peak, st.get("CompletionPercentage", 0) or 0)
        if stop_after is not None and peak >= stop_after and stopped_at is None:
            proj.StopRendering()
            stopped_at = st
        time.sleep(0.05 if stop_after is not None else 0.5)
    status = proj.GetRenderJobStatus(job)
    R.OpenPage("edit")
    return {"format_ok": ok_fmt, "settings_ok": ok_set, "job": job, "started": started,
            "seconds": round(time.time() - t0, 2), "status": status, "stopped_at": stopped_at,
            "render_dir": sorted(os.listdir(RENDER))}


def op_save(a):
    return {"saved": pm().SaveProject()}


def op_stop(a):
    STATE["stop"] = True
    return {"stopping": True, "requests_served": STATE["requests"]}


OPS = {"probe": op_probe, "build": op_build, "snapshot": op_snapshot, "append": op_append,
       "derive_vertical": op_derive_vertical, "render": op_render, "save": op_save, "stop": op_stop}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, obj):
        body = json.dumps(obj, default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        STATE["requests"] += 1
        try:
            req = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except Exception:
            return self.reply(400, {"ok": False, "error": "bad json"})
        if not hmac.compare_digest(str(req.get("token", "")), TOKEN):
            log("403 op=%s" % req.get("op"))
            return self.reply(403, {"ok": False, "error": "forbidden"})
        op = req.get("op")
        if op not in OPS:
            log("400 unknown op=%r" % op)
            return self.reply(400, {"ok": False, "error": "unknown op"})
        t0 = time.time()
        try:
            res = OPS[op](req.get("args") or {})
            log("200 op=%s %.2fs" % (op, time.time() - t0))
            return self.reply(200, {"ok": True, "op": op, "result": res})
        except PermissionError as e:
            log("400 denied op=%s %s" % (op, e))
            return self.reply(400, {"ok": False, "op": op, "error": "denied: %s" % e})
        except Exception:
            log("500 op=%s" % op)
            return self.reply(500, {"ok": False, "op": op, "error": traceback.format_exc()})


def main():
    os.makedirs(RENDER, exist_ok=True)
    if not R:
        log("no resolve object")
        return
    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.timeout = 0.5
    port = srv.server_address[1]
    fd = os.open(CFG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"host": "127.0.0.1", "port": port, "token": TOKEN, "pid": os.getpid()}, f)
    log("listening 127.0.0.1:%d pid=%d" % (port, os.getpid()))
    while not STATE["stop"]:
        srv.handle_request()
    srv.server_close()
    os.remove(CFG)
    log("stopped after %d requests" % STATE["requests"])


main()

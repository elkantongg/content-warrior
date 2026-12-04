"""Experiment 002 step runner, invoked INSIDE DaVinci Resolve (Workspace > Scripts > Utility).

Why in-app: the installed Resolve is the sandboxed Mac App Store free build, and an external
`python3` + DaVinciResolveScript connection returns None (gate G0). Scripts started from
Resolve's own Scripts menu get a live `resolve` object.

Protocol: the harness writes IO/cmd.json = {"step": "...", "run": "..."}; this script runs that one
step and writes IO/<step>.result.json. Only paths under ~/Movies are used, because the sandbox
grants Movies read/write.
"""
import json
import os
import sys
import time
import traceback

ROOT = "/Users/elkantongg/Movies/CW-EXP002"
IO = ROOT + "/io"
MEDIA = ROOT + "/media"
RENDER = ROOT + "/render"


def get_resolve():
    g = globals()
    if g.get("resolve"):
        return g["resolve"], "global:resolve"
    if g.get("bmd"):
        r = g["bmd"].scriptapp("Resolve")
        if r:
            return r, "bmd.scriptapp"
    try:
        import DaVinciResolveScript as d  # noqa
        return d.scriptapp("Resolve"), "DaVinciResolveScript"
    except Exception as e:  # pragma: no cover
        return None, "none: %r" % e


def snapshot(tl):
    out = {"name": tl.GetName(), "unique_id": tl.GetUniqueId(),
           "start_frame": tl.GetStartFrame(), "end_frame": tl.GetEndFrame(),
           "tracks": {}}
    for ttype in ("video", "audio"):
        for i in range(1, (tl.GetTrackCount(ttype) or 0) + 1):
            items = []
            for it in tl.GetItemListInTrack(ttype, i) or []:
                mpi = it.GetMediaPoolItem()
                items.append({
                    "name": it.GetName(),
                    "media": mpi.GetClipProperty("File Name") if mpi else None,
                    "start": it.GetStart() - out["start_frame"],
                    "end": it.GetEnd() - out["start_frame"],
                    "duration": it.GetDuration(),
                    "source_start": it.GetSourceStartFrame(),
                    "source_end": it.GetSourceEndFrame() if hasattr(it, "GetSourceEndFrame") else None,
                    "left_offset": it.GetLeftOffset(),
                    "right_offset": it.GetRightOffset(),
                })
            out["tracks"]["%s%d" % (ttype[0].upper(), i)] = items
    return out


def find_timeline(proj, name="main"):
    for i in range(1, proj.GetTimelineCount() + 1):
        t = proj.GetTimelineByIndex(i)
        if t.GetName() == name:
            return t
    return None


def step(r, cmd):
    s = cmd["step"]
    pname = "CW-EXP002-" + cmd["run"]
    pm = r.GetProjectManager()
    res = cmd.setdefault("_res", {"step": s, "project": pname})

    if s == "probe":
        res.update(product=r.GetProductName(), version=r.GetVersionString(),
                   python=sys.version, db=pm.GetCurrentDatabase(),
                   page=r.GetCurrentPage(),
                   movies_listing=sorted(os.listdir(MEDIA)))
        cur = pm.GetCurrentProject()
        res["current_project"] = cur.GetName() if cur else None
        return res

    if s == "s1_build":
        if pname in (pm.GetProjectListInCurrentFolder() or []):
            raise RuntimeError("project already exists: " + pname)
        proj = pm.CreateProject(pname)
        if not proj:
            raise RuntimeError("CreateProject returned None")
        res["settings_set"] = {k: proj.SetSetting(k, v) for k, v in [
            ("timelineFrameRate", "25"), ("timelineResolutionWidth", "1920"),
            ("timelineResolutionHeight", "1080"), ("timelinePlaybackFrameRate", "25")]}
        mp = proj.GetMediaPool()
        clips = mp.ImportMedia([MEDIA + "/" + f for f in ("A_red.mp4", "B_green.mp4", "C_blue.mp4")])
        clips = sorted(clips or [], key=lambda c: c.GetClipProperty("File Name"))
        res["imported"] = [{"name": c.GetClipProperty("File Name"),
                            "resolution": c.GetClipProperty("Resolution"),
                            "frames": c.GetClipProperty("Frames"),
                            "fps": c.GetClipProperty("FPS")} for c in clips]
        tl = mp.CreateEmptyTimeline("main")
        if not tl:
            raise RuntimeError("CreateEmptyTimeline returned None")
        proj.SetCurrentTimeline(tl)
        appended = mp.AppendToTimeline(clips)
        res["appended_count"] = len(appended or [])
        res["timeline_settings"] = {k: tl.GetSetting(k) for k in (
            "timelineFrameRate", "timelineResolutionWidth", "timelineResolutionHeight")}
        res["saved"] = pm.SaveProject()
        res["snapshot"] = snapshot(tl)
        res["otio_export"] = tl.Export(IO + "/s1_main.otio", r.EXPORT_OTIO, r.EXPORT_NONE)
        r.OpenPage("edit")
        return res

    proj = pm.GetCurrentProject()
    if not proj or proj.GetName() != pname:
        proj = pm.LoadProject(pname)
    if not proj:
        raise RuntimeError("cannot load " + pname)
    res["loaded_project"] = proj.GetName()

    if s == "snap":
        tl = find_timeline(proj)
        res["snapshot"] = snapshot(tl)
        res["otio_export"] = tl.Export(IO + "/%s_main.otio" % cmd.get("label", "snap"),
                                       r.EXPORT_OTIO, r.EXPORT_NONE)
        return res

    if s == "reload":  # V4: persistence across project close/reload
        res["saved"] = pm.SaveProject()
        res["closed"] = pm.CloseProject(proj)
        proj = pm.LoadProject(pname)
        res["reloaded"] = bool(proj)
        tl = find_timeline(proj)
        proj.SetCurrentTimeline(tl)
        res["snapshot"] = snapshot(tl)
        r.OpenPage("edit")
        return res

    if s == "p_edit":  # targeted programmatic edit: append D_endcard to the END of V1
        tl = find_timeline(proj)
        proj.SetCurrentTimeline(tl)
        res["before"] = snapshot(tl)
        mp = proj.GetMediaPool()
        d = (mp.ImportMedia([MEDIA + "/D_endcard.mp4"]) or [None])[0]
        if not d:
            raise RuntimeError("D import failed")
        v1 = res["before"]["tracks"]["V1"]
        rec = tl.GetStartFrame() + max(i["end"] for i in v1)
        frames = int(d.GetClipProperty("Frames"))
        res["append_args"] = {"recordFrame": rec, "startFrame": 0, "endFrame": frames - 1}
        added = mp.AppendToTimeline([{"mediaPoolItem": d, "startFrame": 0, "endFrame": frames - 1,
                                      "trackIndex": 1, "recordFrame": rec}])
        res["added_count"] = len(added or [])
        res["saved"] = pm.SaveProject()
        res["after"] = snapshot(tl)
        res["otio_export"] = tl.Export(IO + "/p_main.otio", r.EXPORT_OTIO, r.EXPORT_NONE)
        return res

    if s == "render":
        tl = find_timeline(proj)
        proj.SetCurrentTimeline(tl)
        r.OpenPage("deliver")
        res["formats"] = proj.GetRenderFormats()
        res["codecs_mp4"] = proj.GetRenderCodecs("mp4")
        res["set_format"] = proj.SetCurrentRenderFormatAndCodec("mp4", "H264")
        res["set_settings"] = proj.SetRenderSettings({
            "SelectAllFrames": True, "TargetDir": RENDER, "CustomName": pname,
            "FormatWidth": 1920, "FormatHeight": 1080, "ExportVideo": True, "ExportAudio": True})
        job = proj.AddRenderJob()
        res["job"] = job
        t0 = time.time()
        res["started"] = proj.StartRendering([job], isInteractiveMode=False)
        while proj.IsRenderingInProgress() and time.time() - t0 < 600:
            time.sleep(1)
        res["render_seconds"] = round(time.time() - t0, 1)
        res["job_status"] = proj.GetRenderJobStatus(job)
        res["render_dir"] = sorted(os.listdir(RENDER))
        res["saved"] = pm.SaveProject()
        r.OpenPage("edit")
        return res

    if s == "drp":  # export .drp and re-import it as a new project
        res["saved"] = pm.SaveProject()
        path = IO + "/" + pname + ".drp"
        res["export"] = pm.ExportProject(pname, path, False)
        res["drp_bytes"] = os.path.getsize(path) if os.path.exists(path) else None
        new = pname + "-reimport"
        res["import"] = pm.ImportProject(path, new)
        p2 = pm.LoadProject(new)
        res["reimport_loaded"] = bool(p2)
        if p2:
            res["reimport_snapshot"] = snapshot(find_timeline(p2))
        p1 = pm.LoadProject(pname)
        res["back_to_original"] = bool(p1)
        return res

    if s == "quit":
        res["saved"] = pm.SaveProject()
        write(res)
        r.Quit()
        return None

    raise RuntimeError("unknown step " + s)


def write(res):
    path = "%s/%s.result.json" % (IO, res["step"] + ("-" + res["label"] if res.get("label") else ""))
    with open(path, "w") as f:
        json.dump(res, f, indent=2, default=str)


def main():
    res = {"step": "unknown", "t": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        with open(IO + "/cmd.json") as f:
            cmd = json.load(f)
        res["step"] = cmd["step"]
        res["label"] = cmd.get("label")
        r, how = get_resolve()
        if not r:
            raise RuntimeError("no resolve object: " + how)
        try:
            out = step(r, cmd)
        finally:
            res.update(cmd.get("_res", {}))
        if out is None:
            return
        res.update(out)
        res["acquired_via"] = how
        res["ok"] = True
    except Exception:
        res["ok"] = False
        res["error"] = traceback.format_exc()
    write(res)


main()

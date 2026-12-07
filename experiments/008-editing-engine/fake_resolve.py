"""FAKE in-memory Resolve for bridge v2.2 fixture tests (W3-A). NOT Resolve.

It models what the bridge's own logic needs: several video/audio tracks, track locks, placement with trackIndex /
recordFrame / mediaType, linked A/V groups, DeleteClips with and without ripple, item properties, playhead timecode, and
fault injection. Its ripple and linking behaviour is an ASSUMPTION written for the tests. It proves nothing about how
Resolve behaves; only the live run (L criteria) can.
"""
import itertools
import os
import shutil
import sys

ids = itertools.count(1)
FAULT = {}  # e.g. {"append": "raise" | "empty" | "shift" | "src" | "collateral" | "drop_audio", "delete": "false" | "raise", "link": "false", "prop": "false"}


def reset():
    global P
    FAULT.clear()
    P = PM()
    return P


class MPI:
    def __init__(s, path):
        s.path, s.uid = path, "mpi-%d" % next(ids)
        base = path.rsplit("/", 1)[-1]
        s.fps = "30" if base.startswith("r") or "port30" in base else "29.97" if "2997" in base else \
            "50" if "_50_" in base else "24" if "vfr" in base else "25"
        s.audio = not (base.startswith("s") or "noaudio" in base)  # s*.mp4 = silent
    def GetUniqueId(s): return s.uid
    def GetName(s): return s.path.rsplit("/", 1)[-1]
    def GetClipProperty(s, k=None):
        d = {"File Name": s.GetName(), "FPS": s.fps, "Frames": "200", "Type": "Video + Audio" if s.audio else "Video",
             "Audio Ch": "2" if s.audio else "0"}
        return d if k is None else d.get(k)


class Item:
    def __init__(s, tl, mpi, kind, track, start, src_in, src_out):
        s.tl, s.mpi, s.kind, s.track = tl, mpi, kind, track
        s.start, s.src_in, s.src_out, s.uid = start, src_in, src_out, "item-%d" % next(ids)
        s.group = [s]
        s.props = {"Pan": 0.0, "ZoomX": 1.0, "CropLeft": 0.0} if kind == "video" else {}
        s.color, s.enabled, s.markers = "", True, {}
        s.fusion, s.takes, s.flags, s.versions = 0, 0, [], ["Version 1"]
    def GetName(s): return s.mpi.GetName()
    def GetStart(s): return s.start
    def GetEnd(s): return s.start + s.src_out - s.src_in
    def GetDuration(s): return s.src_out - s.src_in
    def GetSourceStartFrame(s): return s.src_in
    def GetSourceEndFrame(s): return s.src_out
    def GetLeftOffset(s): return s.src_in
    def GetRightOffset(s): return 200 - s.src_out
    def GetClipEnabled(s): return s.enabled
    def SetClipEnabled(s, v): s.enabled = bool(v); return True
    def GetClipColor(s): return s.color
    def SetClipColor(s, c): s.color = c; return True
    def GetMediaPoolItem(s): return s.mpi
    def GetProperty(s, k=None): return dict(s.props) if k is None else s.props.get(k)
    def SetProperty(s, k, v):
        if FAULT.get("prop") == "false":
            return False
        if FAULT.get("prop") == "ignore":  # reports success, changes nothing
            return True
        if FAULT.get("prop") == "false_if_equal" and s.props.get(k) == v:  # as observed live for AnchorPointX
            return False
        s.props[k] = v; return True
    def GetMarkers(s): return dict(s.markers)
    def GetUniqueId(s): return s.uid
    def GetLinkedItems(s): return [x for x in s.group if x is not s]
    def GetTrackTypeAndIndex(s): return [s.kind, s.track]
    def GetFusionCompCount(s): return s.fusion
    def GetTakesCount(s): return s.takes
    def GetFlagList(s): return list(s.flags)
    def GetVersionNameList(s, t): return list(s.versions)


class TL:
    FPS = 25
    def __init__(s, name):
        s.name, s.uid = name, "tl-%d" % next(ids)
        s.tracks = {"video": [[], []], "audio": [[], []], "subtitle": []}
        s.locked = {}
        s.settings = {"timelineResolutionWidth": "1920", "timelineResolutionHeight": "1080", "timelineFrameRate": "25"}
        s.s0 = 3600 * s.FPS
        s.tc = "01:00:00:00"
    def GetName(s): return s.name
    def GetUniqueId(s): return s.uid
    def GetStartFrame(s): return s.s0
    def GetStartTimecode(s): return "01:00:00:00"
    def all(s): return [i for k in ("video", "audio") for t in s.tracks[k] for i in t]
    def GetEndFrame(s): return max([i.GetEnd() for i in s.all()] or [s.s0])
    def GetSetting(s, k): return s.settings.get(k, "")
    def SetSetting(s, k, v): s.settings[k] = v; return True
    def GetTrackCount(s, tt): return len(s.tracks.get(tt, []))
    def GetItemListInTrack(s, tt, i): return sorted(s.tracks[tt][i - 1], key=lambda x: x.start)
    def GetTrackName(s, tt, i): return "%s %d" % (tt, i)
    def GetIsTrackEnabled(s, tt, i): return True
    def GetIsTrackLocked(s, tt, i): return s.locked.get((tt, i), False)
    def GetMarkers(s): return {}
    def GetCurrentTimecode(s): return s.tc
    def SetCurrentTimecode(s, tc): s.tc = tc; return True
    def AddTrack(s, tt, sub=None):
        if FAULT.get("track") == "false":
            return False
        s.tracks[tt].append([]); return True
    def DeleteClips(s, items, ripple=False):
        if FAULT.get("delete") == "raise":
            raise RuntimeError("injected DeleteClips fault")
        if FAULT.get("delete") == "false":
            return False
        for it in items:  # ASSUMPTION: ripple shifts later items on the same track only
            s.tracks[it.kind][it.track - 1].remove(it)
            for x in it.group:
                if x is not it:
                    x.group = [y for y in x.group if y is not it]
            if ripple:
                for x in s.tracks[it.kind][it.track - 1]:
                    if x.start >= it.GetEnd() or FAULT.get("delete") == "ripple_all":
                        x.start -= it.GetDuration()
        return True
    def SetClipsLinked(s, items, on):
        if FAULT.get("link") == "false":
            return False
        grp = list(items) if on else None
        for it in items:
            it.group = grp if on else [it]
        return True
    def DuplicateTimeline(s, name):
        d = TL(name)
        for k in ("video", "audio"):
            for n, t in enumerate(s.tracks[k]):
                for i in t:
                    d.tracks[k][n].append(Item(d, i.mpi, k, i.track, i.start, i.src_in, i.src_out))
        P.cur.tls.append(d)
        return d


class Folder:
    def __init__(s): s.clips = []
    def GetClipList(s): return s.clips


class MP:
    def __init__(s, proj): s.proj, s.root = proj, Folder()
    def GetRootFolder(s): return s.root
    def SetCurrentFolder(s, f): return True
    def ImportMedia(s, paths):
        out = [MPI(p) for p in paths]; s.root.clips += out; return out
    def CreateEmptyTimeline(s, name):
        t = TL(name); s.proj.tls.append(t); s.proj.cur_tl = t; return t
    def AppendToTimeline(s, infos):
        tl, out = s.proj.cur_tl, []
        if FAULT.get("append") == "raise":
            raise RuntimeError("injected AppendToTimeline fault")
        if FAULT.get("append") == "empty":
            return []
        for i in infos:
            mt, tr = i.get("mediaType"), i.get("trackIndex", 1)
            kinds = {1: ["video"], 2: ["audio"]}.get(mt) or (["video", "audio"] if i["mediaPoolItem"].audio else ["video"])
            if FAULT.get("append") == "drop_audio":
                kinds = kinds[:1]
            rec = i.get("recordFrame")
            if rec is None:
                rec = max([x.GetEnd() for x in tl.tracks["video"][tr - 1]] or [tl.s0])
            if FAULT.get("append") == "shift":
                rec += 1
            src_in = i["startFrame"] + (1 if FAULT.get("append") == "src" else 0)
            if FAULT.get("append") == "collateral":  # also disturbs an existing, untouched item
                other = next((x for x in tl.all() if x.start != rec), None)
                if other:
                    other.props["Pan"] = 9.0
            made = []
            for k in kinds:
                it = Item(tl, i["mediaPoolItem"], k, tr, rec, src_in, i["endFrame"])
                tl.tracks[k][tr - 1].append(it)
                made.append(it)
            for it in made:
                it.group = made
            # Exp 004 live evidence: appending a clip with audio (no mediaType) placed V1 and A1 items but the call
            # returned ONE item. The fake mirrors that: the return value is not a count of placed items.
            out += made[:1]
        return out


class Proj:
    def __init__(s, name):
        s.name, s.uid, s.tls, s.cur_tl = name, "pr-%d" % next(ids), [], None
        s.mp = MP(s)
    def GetName(s): return s.name
    def GetUniqueId(s): return s.uid
    def SetSetting(s, k, v): return True
    def GetMediaPool(s): return s.mp
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, i): return s.tls[i - 1]
    def SetCurrentTimeline(s, t): s.cur_tl = t; return True
    def GetCurrentTimeline(s): return s.cur_tl
    # Render plumbing (dry runs only): copies $FAKE_RENDER_SRC; its content is NOT the timeline.
    def SetCurrentRenderFormatAndCodec(s, f, c): return True
    def SetCurrentRenderMode(s, m): return True
    def SetRenderSettings(s, d): s.rs = dict(d); return True
    def AddRenderJob(s):
        s.jobs = getattr(s, "jobs", {})
        j = "job-%d" % next(ids)
        s.jobs[j] = {"JobId": j, "TargetDir": s.rs["TargetDir"], "OutputFilename": s.rs["CustomName"] + ".mp4",
                     "FormatWidth": s.rs["FormatWidth"], "FormatHeight": s.rs["FormatHeight"], "TimelineName": s.cur_tl.name}
        return j
    def GetRenderJobList(s): return list(getattr(s, "jobs", {}).values())
    def StartRendering(s, jobs, isInteractiveMode=False):
        j = s.jobs[jobs[0]]
        shutil.copy(os.environ["FAKE_RENDER_SRC"], os.path.join(j["TargetDir"], j["OutputFilename"]))
        return True
    def IsRenderingInProgress(s): return False
    def StopRendering(s): return True
    def GetRenderJobStatus(s, j): return {"JobStatus": "Complete", "CompletionPercentage": 100}
    def DeleteRenderJob(s, j): s.jobs.pop(j, None); return True


class PM:
    def __init__(s):
        s.projects = {"Untitled Project": Proj("Untitled Project")}; s.cur = s.projects["Untitled Project"]
    def GetCurrentProject(s): return s.cur
    def GetProjectListInCurrentFolder(s): return list(s.projects)
    def CreateProject(s, n): p = Proj(n); s.projects[n] = p; s.cur = p; return p
    def LoadProject(s, n): s.cur = s.projects.get(n) or s.cur; return s.projects.get(n)
    def SaveProject(s): return True


P = PM()


class Res:
    page = "edit"
    def GetProjectManager(s): return P
    def GetProductName(s): return "FAKE Resolve"
    def GetVersionString(s): return "0.0-fake"
    def OpenPage(s, p): Res.page = p; return True
    def GetCurrentPage(s): return Res.page


if __name__ == "__main__":  # dry run: serve a bridge over this fake. Usage: fake_resolve.py cw_bridge.py
    code = open(sys.argv[1]).read()
    exec(compile(code, sys.argv[1], "exec"), {"resolve": Res(), "__name__": "__main__"})

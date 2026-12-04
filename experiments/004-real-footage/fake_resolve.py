"""Offline smoke harness: runs cw_bridge.py against a FAKE in-memory Resolve object (no Resolve).
Usage: CW_BRIDGE_ROOT=<scratch dir> FAKE_RENDER_SRC=<any mp4> python3 fake_resolve.py cw_bridge.py
It exercises HTTP, schema, registry, journal and render plumbing only. It proves nothing about Resolve."""
import itertools
import os
import shutil
import sys

ids = itertools.count(1)


class MPI:
    def __init__(s, path):
        s.path, s.uid = path, "mpi%d" % next(ids)
    def GetUniqueId(s): return s.uid
    def GetName(s): return os.path.basename(s.path)
    def GetClipProperty(s, k=None):
        d = {"File Name": os.path.basename(s.path), "FPS": "29.97" if "2997" in s.path else "25", "Frames": "100"}
        return d if k is None else d.get(k)


class Item:
    def __init__(s, mpi, start, src_in, src_out):
        s.mpi, s.start, s.src_in, s.src_out, s.uid = mpi, start, src_in, src_out, "it%d" % next(ids)
    def GetName(s): return s.mpi.GetName()
    def GetStart(s): return s.start
    def GetEnd(s): return s.start + s.src_out - s.src_in
    def GetDuration(s): return s.src_out - s.src_in
    def GetSourceStartFrame(s): return s.src_in
    def GetSourceEndFrame(s): return s.src_out
    def GetLeftOffset(s): return s.src_in
    def GetRightOffset(s): return 0
    def GetClipEnabled(s): return True
    def GetClipColor(s): return ""
    def GetMediaPoolItem(s): return s.mpi
    def GetProperty(s, k=None): return {"ZoomX": 1.0, "Pan": 0.0}
    def GetMarkers(s): return {}
    def GetUniqueId(s): return s.uid


class TL:
    def __init__(s, name):
        s.name, s.uid, s.items, s.settings = name, "tl%d" % next(ids), [], {"timelineResolutionWidth": "1920", "timelineFrameRate": "25"}
    def GetName(s): return s.name
    def GetUniqueId(s): return s.uid
    def GetStartFrame(s): return 86400
    def GetEndFrame(s): return 86400 + max([i.GetEnd() - 86400 for i in s.items] or [0])
    def GetSetting(s, k): return s.settings.get(k, "")
    def SetSetting(s, k, v): s.settings[k] = v; return True
    def GetTrackCount(s, tt): return {"video": 1, "audio": 1}.get(tt, 0)
    def GetItemListInTrack(s, tt, i): return list(s.items) if tt == "video" else []
    def GetTrackName(s, tt, i): return tt + str(i)
    def GetIsTrackEnabled(s, tt, i): return True
    def GetIsTrackLocked(s, tt, i): return False
    def GetMarkers(s): return {}
    def DuplicateTimeline(s, name):
        d = TL(name); d.items = [Item(i.mpi, i.start, i.src_in, i.src_out) for i in s.items]
        globals()["P"].cur.tls.append(d); return d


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
        for i in infos:
            rec = i.get("recordFrame", tl.GetEndFrame())
            it = Item(i["mediaPoolItem"], rec, i["startFrame"], i["endFrame"]); tl.items.append(it); out.append(it)
        return out


class Proj:
    def __init__(s, name):
        s.name, s.uid, s.tls, s.cur_tl, s.jobs, s.rs, s.poll = name, "pr%d" % next(ids), [], None, {}, {}, 0
        s.mp = MP(s)
    def GetName(s): return s.name
    def GetUniqueId(s): return s.uid
    def SetSetting(s, k, v): return True
    def GetMediaPool(s): return s.mp
    def GetTimelineCount(s): return len(s.tls)
    def GetTimelineByIndex(s, i): return s.tls[i - 1]
    def SetCurrentTimeline(s, t): s.cur_tl = t; return True
    def GetCurrentTimeline(s): return s.cur_tl
    def SetCurrentRenderFormatAndCodec(s, f, c): return True
    def SetCurrentRenderMode(s, m): return True
    def SetRenderSettings(s, d): s.rs = dict(d); return True
    def AddRenderJob(s):
        j = "job%d" % next(ids)
        s.jobs[j] = {"JobId": j, "TargetDir": s.rs["TargetDir"], "OutputFilename": s.rs["CustomName"] + ".mp4",
                     "FormatWidth": s.rs["FormatWidth"], "FormatHeight": s.rs["FormatHeight"],
                     "TimelineName": s.cur_tl.name}
        return j
    def GetRenderJobList(s): return list(s.jobs.values())
    def StartRendering(s, jobs, isInteractiveMode=False):
        j = s.jobs[jobs[0]]; s.poll = 15; s.stopped = False
        shutil.copy(os.environ["FAKE_RENDER_SRC"], os.path.join(j["TargetDir"], j["OutputFilename"]))
        return True
    def IsRenderingInProgress(s):
        s.poll -= 1; return s.poll > 0 and not s.stopped
    def StopRendering(s): s.stopped = True
    def GetRenderJobStatus(s, j):
        return {"JobStatus": "Cancelled" if s.stopped else ("Complete" if s.poll <= 0 else "Rendering"),
                "CompletionPercentage": 40 if s.stopped else (100 if s.poll <= 0 else 50)}
    def DeleteRenderJob(s, j): s.jobs.pop(j, None); return True


class PM:
    def __init__(s): s.projects = {"Untitled Project": Proj("Untitled Project")}; s.cur = s.projects["Untitled Project"]
    def GetCurrentProject(s): return s.cur
    def GetProjectListInCurrentFolder(s): return list(s.projects)
    def CreateProject(s, n): p = Proj(n); s.projects[n] = p; s.cur = p; return p
    def LoadProject(s, n): s.cur = s.projects.get(n) or s.cur; return s.projects.get(n)
    def SaveProject(s): return True


P = PM()


class Res:
    def GetProjectManager(s): return globals()["P"]
    def GetProductName(s): return "FAKE Resolve"
    def GetVersionString(s): return "0.0-fake"
    def OpenPage(s, p): return True


if __name__ == "__main__":
    code = open(sys.argv[1]).read()
    exec(compile(code, sys.argv[1], "exec"), {"resolve": Res(), "__name__": "__main__"})

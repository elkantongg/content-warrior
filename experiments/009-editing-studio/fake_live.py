"""FAKE Resolve for W3-B fixture tests: exp 008's fake (experiments/008-editing-engine/fake_resolve.py) plus three W3-B
needs. NOT Resolve. It proves nothing about Resolve's behaviour; only the W3-B live run (L criteria) can.

- Ripple removal shifts later items on EVERY track. This mirrors the W3-A live observation (run 20261207-193901), not an
  assumption about Resolve beyond that observation. exp 008's fake shifted the same track only.
- `Project.ExportCurrentFrameAsStill` writes a small placeholder PNG that is NOT a frame of anything.
- Render modes, by FAKE_RENDER_MODE: complete (copies $FAKE_RENDER_SRC), failed, slow (runs until StopRendering, then
  Cancelled), hold (runs until the file $FAKE_RENDER_RELEASE exists, then completes like `complete`).
- `gui_*` helpers change the fake's state directly, the way a human edit in Resolve's GUI changes Resolve behind the bridge.

Usage as a dry-run bridge server: python3 fake_live.py <bridge.py>   (CW_BRIDGE_ROOT selects the state root)
"""
import os
import struct
import sys
import threading
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "008-editing-engine"))
import fake_resolve as F  # noqa: E402

LOCK = threading.Lock()


def _delete(s, items, ripple=False):
    if F.FAULT.get("delete") == "raise":
        raise RuntimeError("injected DeleteClips fault")
    if F.FAULT.get("delete") == "false":
        return False
    for it in items:
        s.tracks[it.kind][it.track - 1].remove(it)
        for x in it.group:
            if x is not it:
                x.group = [y for y in x.group if y is not it]
    if ripple:  # W3-A live: every track shifts. Shift by the union of removed ranges that lie before each item.
        spans = sorted({(it.start, it.GetEnd()) for it in items})
        for x in s.all():
            x.start -= sum(e - b for b, e in spans if e <= x.start)
    return True


F.TL.DeleteClips = _delete
F.Folder.GetSubFolderList = lambda s: getattr(s, "subs", [])  # v2.3.1 scratch guard reads it


def _png(path, w=4, h=2):
    raw = b"".join(b"\x00" + b"\x80\x80\x80" * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + \
        chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(data)


def _still(s, path):
    if F.FAULT.get("still") == "false":
        return False
    _png(path)
    return True


F.Proj.ExportCurrentFrameAsStill = _still


def _start(s, jobs, isInteractiveMode=False):
    mode = os.environ.get("FAKE_RENDER_MODE", "complete")
    j = s.jobs[jobs[0]]
    s.render_state = {"mode": mode, "job": jobs[0], "stopped": False}
    s.render_state["dst"] = os.path.join(j["TargetDir"], j["OutputFilename"])
    if mode == "complete":
        import shutil
        shutil.copy(os.environ["FAKE_RENDER_SRC"], s.render_state["dst"])
    return True


def _in_progress(s):
    st = getattr(s, "render_state", None)
    if st and st["mode"] == "hold" and not st["stopped"]:
        if os.path.exists(os.environ.get("FAKE_RENDER_RELEASE", "/nonexistent")):
            import shutil
            shutil.copy(os.environ["FAKE_RENDER_SRC"], st["dst"])
            st["mode"] = "complete"
            return False
        return True
    return bool(st) and st["mode"] == "slow" and not st["stopped"]


def _stop(s):
    st = getattr(s, "render_state", None)
    if st:
        st["stopped"] = True
    return True


def _status(s, j):
    st = getattr(s, "render_state", None) or {"mode": "complete", "stopped": False}
    if st["mode"] == "failed":
        return {"JobStatus": "Failed", "CompletionPercentage": 40, "Error": "FAKE injected failure"}
    if st["mode"] in ("slow", "hold"):
        return {"JobStatus": "Cancelled" if st["stopped"] else "Rendering", "CompletionPercentage": 10}
    return {"JobStatus": "Complete", "CompletionPercentage": 100}


F.Proj.StartRendering = _start
F.Proj.IsRenderingInProgress = _in_progress
F.Proj.StopRendering = _stop
F.Proj.GetRenderJobStatus = _status


# ---- "GUI" edits: change Resolve state outside the bridge (fixture stand-in for a human edit) ----
def _tl(name="main"):
    return next(t for t in F.P.cur.tls if t.name == name)


def gui_trim_end(track_key, index, frames, tl="main"):
    """Shorten item `index` (0-based, by start) on e.g. V1 and its linked partners by `frames` at the right edge."""
    t = _tl(tl)
    kind = "video" if track_key[0] == "V" else "audio"
    it = t.GetItemListInTrack(kind, int(track_key[1:]))[index]
    for x in it.group:
        x.src_out -= frames
    return it.uid


def gui_clip_color(track_key, index, color, tl="main"):
    t = _tl(tl)
    kind = "video" if track_key[0] == "V" else "audio"
    it = t.GetItemListInTrack(kind, int(track_key[1:]))[index]
    it.color = color
    return it.uid


def gui_marker(track_key, index, tl="main"):
    t = _tl(tl)
    kind = "video" if track_key[0] == "V" else "audio"
    it = t.GetItemListInTrack(kind, int(track_key[1:]))[index]
    it.markers[0] = {"color": "Blue", "name": "gui", "note": "", "duration": 1, "customData": ""}
    return it.uid


def gui_lock_track(track_key, locked=True, tl="main"):
    _tl(tl).locked[("video" if track_key[0] == "V" else "audio", int(track_key[1:]))] = locked


def serve(bridge_file, root):
    """Run a bridge over this fake in the calling thread until its `stop` op (or the watchdog) ends it."""
    os.environ["CW_BRIDGE_ROOT"] = root
    os.environ.pop("CW_BRIDGE_NO_MAIN", None)
    ns = {"resolve": F.Res(), "__name__": "__main__"}
    with open(bridge_file) as f:  # W4-B: close the file (ResourceWarning seen in the test run); test harness only
        src = f.read()
    exec(compile(src, bridge_file, "exec"), ns)
    return ns


def load(bridge_file, root):
    """Load the bridge module without serving (tests then call ns['main'] in a thread)."""
    os.environ["CW_BRIDGE_ROOT"], os.environ["CW_BRIDGE_NO_MAIN"] = root, "1"
    ns = {"resolve": F.Res(), "__name__": "cw_bridge"}
    with open(bridge_file) as f:  # W4-B: close the file (ResourceWarning seen in the test run); test harness only
        src = f.read()
    exec(compile(src, bridge_file, "exec"), ns)
    return ns


if __name__ == "__main__":
    serve(sys.argv[1], os.environ.get("CW_BRIDGE_ROOT") or sys.argv[2])

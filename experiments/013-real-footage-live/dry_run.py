"""Dry run of run_live.py on the FAKE Resolve with ffmpeg test patterns. NOT evidence about Resolve: it shows only that the driver and its
judgements work. Usage: python3 dry_run.py <empty scratch folder>. The founder's edits are simulated."""
import hashlib
import importlib.util
import json
import os
import sys
from pathlib import Path

t = Path(sys.argv[1]).resolve()
for d in ("root", "src", "pre", "out"):
    (t / d).mkdir(parents=True)
os.environ.update(CW_BRIDGE_ROOT=str(t / "root"), CW_LIVE=str(t / "live"), CW_PREFLIGHT=str(t / "pre"), CW_OUT=str(t / "out"))
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from w3b_fixture import F, FL, FakeBridge, ffmpeg  # noqa: E402

SPEC = {"c11.mp4": ("C11", "640x352", 30, 430), "c01.mp4": ("C01", "1072x1920", 30, 393), "c02.mp4": ("C02", "1072x1904", 60, 440), "c05.mp4": ("C05", "1280x720", 30, 570)}
clips = []
for n, (i, size, r, fr) in SPEC.items():
    vf = ["-vf", "setpts='PTS+gte(N,100)*0.0067/TB'", "-fps_mode", "passthrough", "-enc_time_base", "1/600", "-video_track_timescale", "600"] if r == 60 else []
    ffmpeg("-f", "lavfi", "-i", "testsrc2=size=%s:rate=%d" % (size, r), "-f", "lavfi", "-i", "sine=duration=%s" % (fr / r), "-frames:v", fr, *vf, "-threads", 1, "-c:v", "libx264", "-preset", "ultrafast",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", t / "src" / n)
    clips.append({"id": i, "file": n, "sha256": hashlib.sha256((t / "src" / n).read_bytes()).hexdigest()})
(t / "pre" / "names.json").write_text(json.dumps({"folder": str(t / "src")}))
(t / "pre" / "record.json").write_text(json.dumps({"clips": clips}))

META = {"R1": ("30.0", 430), "R2": ("30.0", 393), "R3": ("60.0", 440), "R4": ("30.0", 570)}
real = F.MPI.GetClipProperty


def props(s, k=None):
    fps, n = META[s.GetName()[:2]]
    d = dict(real(s), FPS=fps, Frames=str(n))
    return d if k is None else d.get(k)


F.MPI.GetClipProperty = props
F.TL.FPS = 30
length = lambda s: (s.src_out - s.src_in) // (2 if s.mpi and s.mpi.GetName()[:2] == "R3" else 1)  # noqa: E731
F.Item.GetDuration, F.Item.GetEnd = length, lambda s: s.start + length(s)
init = F.TL.__init__


def tl_init(s, name):
    init(s, name)
    s.settings["timelineFrameRate"] = "30.0"


F.TL.__init__ = tl_init
spec = importlib.util.spec_from_file_location("f4b1", HERE / "run_live.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)
bridge = FakeBridge(t / "root")


def tl():
    return next(x for x in F.P.cur.tls if x.name == R.TL)


def v(i):
    return tl().GetItemListInTrack("video", 1)[i]


def keep():
    return {k: [list(x) for x in a] for k, a in tl().tracks.items()}


class Title(F.Item):
    def __init__(s, tl_, start):
        super().__init__(tl_, None, "video", 2, start, 0, 60)

    def GetName(s):
        return "Text"

    def GetMediaPoolItem(s):
        return None


try:
    R.prep()
    R.build()
    a, x = keep(), v(1)
    FL._delete(tl(), list(x.group))
    R.read("S4b")
    tl().tracks = a
    pair = [i for k in ("video", "audio") for tr in a[k] for i in tr if i.mpi is x.mpi]
    for i in pair:
        i.group = pair
    R.read("S4b-undo")
    for i in v(3).group:
        i.src_out -= 30
    end = tl().GetEndFrame()
    for i in v(1).group:
        i.start = end + 30
    tl().tracks["video"][1].append(Title(tl(), tl().s0 + 60))
    R.read("S6")
    a = keep()
    r4 = next(i for i in tl().tracks["video"][0] if i.mpi.GetName().startswith("R4"))
    full = r4.src_out
    r4.src_out = r4.src_in + 40
    two = F.Item(tl(), r4.mpi, "video", 1, r4.start + 80, r4.src_in + 80, full)
    tl().tracks["video"][0].append(two)
    R.read("S6b")
    r4.src_out, tl().tracks = full, a
    R.read("S6b-undo")
    R.studio()
    R.mark()
    R.reopen()
    R.verify()
    R.publish()
    print("DRY RUN (FAKE):", {k: x["passed"] for k, x in R.state()["results"].items()})
finally:
    bridge.stop()

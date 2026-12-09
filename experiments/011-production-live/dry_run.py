"""Dry run of run_live.py against the FAKE Resolve, in one process (NOT evidence about Resolve).

A fake bridge (bridge v2.3.1 code over exp 008/009's fake Resolve) runs in a thread under a scratch root (argv[1]); synthetic
clips shaped like F1/F3/F6 are generated there; the founder's GUI edit is simulated with fake_live.gui_clip_color.
Proves only that the driver and its judges work.
"""
import importlib.util
import os
import shutil
import sys
from pathlib import Path

scratch = Path(sys.argv[1]).resolve()
for d in ("root", "scripts", "out", "src"):
    (scratch / d).mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
BR = HERE.parent / "009-editing-studio" / "cw_bridge.py"
shutil.copyfile(BR, scratch / "scripts" / "cw_bridge_w3b.py")
os.environ.update(CW_BRIDGE_ROOT=str(scratch / "root"), CW_OUT=str(scratch / "out"), CW_SCRIPTS=str(scratch / "scripts"),
                  CW_SRC_MEDIA=str(scratch / "src"))
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from w3b_fixture import FakeBridge, FL, make_clip  # noqa: E402
for n, fr, au, sz, rt in (("F1_land25_h264.mp4", 100, True, "1920x1080", 25), ("F3_port30_h264_noaudio.mp4", 120, False, "1080x1920", 30),
                          ("F6_endcard25_h264.mp4", 50, True, "1920x1080", 25)):
    if not (scratch / "src" / n).exists():
        make_clip(scratch / "src" / n, frames=fr, audio=au, size=sz, rate=rt)
spec = importlib.util.spec_from_file_location("w4b_run_live", HERE / "run_live.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

bridge = FakeBridge(scratch / "root", bridge_file=BR)
try:
    R.phase_a()
    R.phase_b1()
    FL.gui_clip_color("V1", 0, "Orange", tl="assembly-1")  # founder GUI edit: clip colour of the first assembly-1 clip
    R.phase_b2()
    rsrc = scratch / "src" / "render_1920x1080.mp4"
    if not rsrc.exists():
        make_clip(rsrc, frames=100, size="1920x1080", rate=25)
    os.environ.update(FAKE_RENDER_MODE="complete", FAKE_RENDER_SRC=str(rsrc))
    R.phase_c1()
finally:
    bridge.stop()

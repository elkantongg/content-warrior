"""Dry run of run_live.py against the FAKE Resolve, in one process (NOT evidence about Resolve).

A fake bridge (bridge v2.3.1 code over exp 008/009's fake Resolve) runs in a thread under a scratch root given as argv[1];
the founder's GUI edit is simulated with fake_live.gui_clip_color. Proves only that the driver and its judges work.
"""
import importlib.util
import os
import shutil
import sys
from pathlib import Path

scratch = Path(sys.argv[1]).resolve()
for d in ("root", "scripts", "out", "tree"):
    (scratch / d).mkdir(parents=True, exist_ok=True)
HERE = Path(__file__).resolve().parent
BR = HERE.parent / "009-editing-studio" / "cw_bridge.py"
shutil.copyfile(BR, scratch / "scripts" / "cw_bridge_w3b.py")
(scratch / "tree" / "kept.json").write_text("{}")
os.environ.update(CW_BRIDGE_ROOT=str(scratch / "root"), CW_W3C_OUT=str(scratch / "out"), CW_W3C_SCRIPTS=str(scratch / "scripts"),
                  CW_W3C_TREES=str(scratch / "tree"))
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from w3b_fixture import FakeBridge, FL  # noqa: E402
spec = importlib.util.spec_from_file_location("w3c_run_live", HERE / "run_live.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)

bridge = FakeBridge(scratch / "root", bridge_file=BR)
try:
    R.phase1()
    FL.gui_clip_color("V2", 0, "Orange")  # founder GUI edit: clip colour of the only V2 clip
    R.phase2()
finally:
    bridge.stop()

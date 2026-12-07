"""Dry run of run_live.py against the FAKE Resolve, in one process (NOT evidence about Resolve).

A fake bridge runs in a thread; the founder's GUI edits are simulated with fake_live.gui_*; the first render completes
from a synthetic clip of the timeline's length, the cancel render runs until cancelled. Everything is written under a
scratch folder given as argv[1]. Phases 3/4 cannot model a Resolve quit in-process, so L8b/L8c are expected to fail here.
"""
import os
import subprocess
import sys
from pathlib import Path

scratch = Path(sys.argv[1]).resolve()
for d in ("root", "scripts", "out"):
    (scratch / d).mkdir(parents=True, exist_ok=True)
os.environ.update(CW_BRIDGE_ROOT=str(scratch / "root"), CW_W3B_OUT=str(scratch / "out"), CW_W3B_SCRIPTS=str(scratch / "scripts"))
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tests"))
from w3b_fixture import FakeBridge, FL, F  # noqa: E402
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location("w3b_run_live", HERE / "run_live.py")  # exp 008 also has a run_live.py
R = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(R)

src = scratch / "render_src.mp4"
orig_start = F.Proj.StartRendering


def start(s, jobs, isInteractiveMode=False):
    j = s.jobs[jobs[0]]
    os.environ["FAKE_RENDER_MODE"] = "slow" if "cancel" in j["OutputFilename"] else "complete"
    if not src.exists() or src.stat().st_size == 0:
        n = R.json.loads((R.run_dir() / "state.json").read_text()).get("render_frames", 160)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=25", "-f", "lavfi", "-i", "sine",
                        "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)], check=True)
    os.environ["FAKE_RENDER_SRC"] = str(src)
    return orig_start(s, jobs, isInteractiveMode)


F.Proj.StartRendering = start
bridge = FakeBridge(scratch / "root", bridge_file=HERE / "cw_bridge.py")
R.prepare()
R.install()
R.save_state(render_frames=160)  # V1 ends at 160 after the L4 sequence
R.phase1()
FL.gui_trim_end("V1", 1, 10)   # founder step 1: end of the clip at 130 trimmed by 10 frames (linked audio follows)
FL.gui_marker("V1", 0)         # founder step 2: clip marker on the clip at 120
R.phase2()
print({k: v["passed"] for k, v in sorted(R.jload(R.run_dir() / "results.json", {}).items())})
bridge.stop()

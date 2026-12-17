"""A real browser file stopped in the middle, twice: with the usual steps, and killed at once so that its server and Chrome lose their parent.
Compares the process list before and after. Writes to a temporary folder. Run: python3 evidence/f4c_closeout/interrupt_real_browser.py"""
import sys, tempfile
from pathlib import Path
R = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(R), str(R / "tests")]
import run_targeted as rt, supervise as S

ours = lambda: {k: r.start for k, r in S.listing().items() if S.short(r.name).startswith(("google chrome", "python", "chrome_crashpad"))}
for name, steps in (("usual steps", S.STEPS), ("killed at once", ((S.KILL, 5.0),))):
    before = ours()
    with tempfile.TemporaryDirectory() as t:
        d = rt.one("test_f4c3_browser", Path(t), limit_s=8, steps=steps)
    after = ours()
    print(name, "| why:", d["why"], "| sent:", d["ending"]["sent"], "| seconds:", d["seconds"], "| ended below the child:", len(d["ending"]["ended"]), "| spared:", d["ending"]["spared"], "| verified:", d["ending"]["verified"], "| left:", d["ending"]["left"], "| checked:", d["ending"]["checked"],
          "| new Chrome or Python processes afterwards:", len([k for k in after if before.get(k) != after[k]]), "| earlier ones gone:", len([k for k in before if k not in after]), "| complete:", d["complete"])

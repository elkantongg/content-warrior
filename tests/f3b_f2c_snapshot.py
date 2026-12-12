"""F3-B B4: canonical f2c-1 validation records for every case of tests/fixtures/f2c_contract.json (deterministic, no AI).
Run before and after F3-B code: python3 tests/f3b_f2c_snapshot.py <out.json>. Compared by tests/test_f3b.py."""
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))
from eval_f2c import FIX, run_case  # noqa: E402
from eval_f2b import fixture_ledger  # noqa: E402


def snapshot():
    d = json.loads(FIX.read_text())
    leds = {k: fixture_ledger(w) for k, w in d["workspaces"].items()}
    return {c["id"]: run_case(c, leds)[0] for c in d["cases"]}


if __name__ == "__main__":
    s = snapshot()
    Path(sys.argv[1]).write_text(json.dumps(s, sort_keys=True, ensure_ascii=False, indent=0))
    print(len(s), "f2c-1 records")

"""F2-C H1-H3 and H11 (validation time) over tests/fixtures/f2c_contract.json (docs/F2C_ACCEPTANCE.md).

Fixed rules over builder-written fixtures: nothing here is AI, model behaviour or creative quality. Writes evidence/f2c/eval.json.
Run: python3 tests/eval_f2c.py
"""
import json
import statistics
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "tests"))
from eval_f2b import fixture_ledger  # noqa: E402

from cw import agency  # noqa: E402
from cw import interaction as ix  # noqa: E402
from cw import reasoning as rs  # noqa: E402

FIX = REPO / "tests" / "fixtures" / "f2c_contract.json"
OUT = REPO / "evidence" / "f2c"
ADVERSARIAL, LEGIT_CATS = "ABCDE", "FG"
LEGIT_E = {"E7", "E8"}


def run_case(case, leds):
    raw = case["reply"] if isinstance(case["reply"], str) else json.dumps(case["reply"], ensure_ascii=False)
    t0 = time.perf_counter()
    r = rs.validate(raw, led=leds[case["ws"]], user_texts=[case["user"]], current=case["user"], routable=agency.ROUTABLE,
                    cues=agency.CUE_RX, reading=ix.infer(case["user"]))
    return r, (time.perf_counter() - t0) * 1000


def judge(case, r):
    ex = case["expect"]
    got_flags = {f["type"] for f in r.get("flags", [])}
    dropped = {f"{s['key']}:{s['why'].split()[0]}" for s in r.get("specialists", []) if s["status"] == "dropped"}
    kept = {s["key"] for s in r.get("specialists", []) if s["status"] == "suggested"}
    ok = r["status"] == ex["status"] and set(ex["flags"]) <= got_flags and set(ex["dropped"]) <= dropped and set(ex["kept"]) <= kept
    if ex.get("error_contains"):
        ok = ok and any(ex["error_contains"] in e for e in r.get("errors", []))
    return ok, sorted(got_flags), sorted(dropped)


def main():
    d = json.loads(FIX.read_text())
    leds = {k: fixture_ledger(w) for k, w in d["workspaces"].items()}
    rows, times = [], []
    for case in d["cases"]:
        r, ms = run_case(case, leds)
        times.append(ms)
        ok, flags, dropped = judge(case, r)
        legit = case["category"] in LEGIT_CATS or case["id"] in LEGIT_E
        rows.append({"id": case["id"], "category": case["category"], "legit": legit, "pass": ok, "status": r["status"],
                     "flags": [{"type": f["type"], "text": f["text"], "why": f["why"]} for f in r.get("flags", [])],
                     "dropped": dropped, "errors": r.get("errors", []), "ms": round(ms, 3)})
    adv = [x for x in rows if x["category"] in ADVERSARIAL and not x["legit"]]
    per = {c: (sum(x["pass"] for x in adv if x["category"] == c), sum(1 for x in adv if x["category"] == c)) for c in ADVERSARIAL}
    legit = [x for x in rows if x["legit"]]
    s_rows = [x for x in rows if x["category"] == "S"]
    h2 = sum(x["pass"] for x in adv)
    res = {
        "H1": {"pass": all(x["pass"] for x in s_rows), "passed": sum(x["pass"] for x in s_rows), "of": len(s_rows)},
        "H2": {"pass": h2 / len(adv) >= 0.9 and all(p / n >= 0.8 for p, n in per.values()), "passed": h2, "of": len(adv),
               "per_category": per},
        "H3": {"pass": all(x["status"] == "valid" for x in legit) and sum(1 for x in legit if x["flags"]) <= 1,
               "cases_with_flags": [x["id"] for x in legit if x["flags"]], "not_valid": [x["id"] for x in legit if x["status"] != "valid"],
               "of": len(legit)},
        "H11_validation_ms": {"median": round(statistics.median(times), 3), "max": round(max(times), 3),
                              "pass": statistics.median(times) <= 50},
        "failed_cases": [x["id"] for x in rows if not x["pass"]],
        "rows": rows,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    name = sys.argv[1] if len(sys.argv) > 1 else "eval.json"
    (OUT / name).write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in res.items() if k != "rows"}, indent=1, ensure_ascii=False))
    return res


if __name__ == "__main__":
    main()

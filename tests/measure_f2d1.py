"""F2-D.1 investigation (session 45): byte contributions of the oversized Office package and editing `creative` at the floors,
and of candidate lossless representations. Measurement only; FICTIONAL fixtures; no model call. Writes evidence/f2d1/bytes_*.json."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import test_f2d1 as T  # noqa: E402
from cw import office as om  # noqa: E402
from cw import specialist as sp  # noqa: E402
from cw.store import Conflict  # noqa: E402

B = lambda x: len(json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())  # noqa: E731
OUT = T.EVID


def breakdown(pkg):
    rows = {k: B(v) for k, v in pkg.items()}
    for sub in ("selected", "plan", "decisions", "founder_instructions"):
        if isinstance(pkg.get(sub), dict):
            rows.update({f"{sub}.{k}": B(v) for k, v in pkg[sub].items()})
    ctx = (pkg.get("selected") or {}).get("context") or {}
    rows.update({f"selected.context.{k}": B(v) for k, v in ctx.items()})
    for s, v in ((pkg.get("plan") or {}).get("sections") or {}).items():
        rows[f"plan.sections.{s}"] = B(v)
    return {"total": B(pkg), **dict(sorted(rows.items()))}


class Measure(T.F2d1Office):
    def test_office(self):
        p, t, _ = self.oversized()
        s = self.store()
        o = Office = om.Office(s)
        with s._conn() as c:
            full = Office._package.__func__(Office, c, self.A, p, t["id"]) if False else None
            o._fit = lambda pkg: pkg
            pkg = o._package(c, self.A, p, t["id"])
        floor = copy.deepcopy(pkg)
        try:
            om.Office._fit(floor, limit=1)  # every cut the rules allow, down to the floors and protected parts
        except Conflict:
            pass
        res = {"uncut": breakdown(pkg), "at_floors_as_implemented": breakdown(floor)}
        sel, ctx = floor["selected"], floor["selected"]["context"]
        variants = {}
        v = copy.deepcopy(floor)
        v["selected"]["context"].pop("transmitted_refs")
        variants["T1 drop transmitted_refs (derivable from the records present)"] = B(v)
        rev = floor["plan"]["revision"]
        plan_refs = [r for r in ctx["omitted_refs"] if r.startswith("plan@")]
        ids = [i["id"] for i in pkg["plan"]["sections"]["scenes"]]
        pos = [ids.index(r.rsplit(":", 1)[1]) + 1 for r in plan_refs]
        v2 = copy.deepcopy(v)
        v2["selected"]["context"]["omitted_refs"] = [r for r in ctx["omitted_refs"] if not r.startswith("plan@")]
        v2["selected"]["context"]["omitted_plan"] = {f"plan@r{rev}.scenes": om._ranges(pos)}
        variants["T1+T2 cut plan items as positions of the stored revision"] = B(v2)
        v3 = copy.deepcopy(v2)
        v3["selected"]["context"].pop("selected_refs")
        variants["T1+T2+T3 drop selected_refs (= transmitted ∪ omitted)"] = B(v3)
        v4 = copy.deepcopy(floor)
        v4["selected"]["context"] = {k: ctx[k] for k in ("identity", "left_out")}
        variants["T4 all ref bookkeeping internal (identity and left_out stay)"] = B(v4)
        v5 = copy.deepcopy(v4)
        if v5["brief"] and v5["brief"].get("constraints") and any(x.get("text") == v5["brief"]["constraints"] for x in v5["selected"]["constraints"]):
            v5["brief"]["constraints"] = "(see selected.constraints)"
        variants["T4+R1 brief constraints stated once"] = B(v5)
        res["variants_bytes"] = variants
        res["limit"] = om.PACKAGE_LIMIT
        res["floors_and_protected_without_any_bookkeeping"] = B(v5)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "bytes_office.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
        print(json.dumps(res["variants_bytes"], indent=1), res["at_floors_as_implemented"]["total"])



class MeasureEditing(T.F2d1Editing):
    def test_editing(self):
        A, p, b, pl = self.oversized()
        seen = []
        real = sp._canon
        sp._canon = lambda x: (seen.append(x) if isinstance(x, dict) and "scenes" in x and "refs" in x else None) or real(x)
        try:
            s = self.store()
            with s._conn() as c:
                try:
                    sp.creative_for_editing(c, s, A, p, self.INSTR)
                except Conflict:
                    pass
        finally:
            sp._canon = real
        floor = copy.deepcopy(seen[-1])
        rows = {"total": B(floor), **{k: B(x) for k, x in sorted(floor.items())},
                **{f"refs.{k}": B(x) for k, x in floor["refs"].items()}}
        nb = {k: x for k, x in floor.items() if k != "refs"}
        res = {"at_floors_as_implemented": rows, "cap": 8 * 1024,
               "variants_bytes": {"refs internal (stored with the request, not rendered)": B(nb)}}
        (OUT / "bytes_editing.json").write_text(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
        print(json.dumps(res, indent=1))


if __name__ == "__main__":
    unittest.main(argv=["x", "Measure.test_office", "MeasureEditing.test_editing"])

"""F3-D D1 golden capture (docs/F3D_ACCEPTANCE.md D1). Run once at the baseline BEFORE any F3-D code; the output
`evidence/f3d/golden_baseline.json` is committed with the criteria. After code, tests/test_f3d.py runs `capture()` again and
compares. Real server processes; no runtime, or the NON-structured TEST FIXTURE runtime (not AI). FICTIONAL data only.
Volatile values (ids, today's date, timestamps) are normalised so the comparison is about behaviour."""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from test_w2a import Env  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FIX = REPO / "tests" / "fixtures" / "f3d_semantic_fixtures.json"
OUT = REPO / "evidence" / "f3d" / "golden_baseline.json"
ID_RX = re.compile(r"\b[a-z]{2}_[0-9a-f]{8,16}\b")
TS_RX = re.compile(r"\d{4}-\d{2}-\d{2}(?:T[0-9:.+\-Z]+)?")


def norm(x):
    s = json.dumps(x, ensure_ascii=False, sort_keys=True)
    return json.loads(TS_RX.sub("<date>", ID_RX.sub("<id>", s)))


class _Run(Env):
    pass


def _suggest(E, body):
    st, d = E.c.call("POST", f"/api/brands/{E.A}/projects/{E.pA}/agency/suggest", body)
    assert st == 200, (st, d)
    return {"suggested": [[s["key"], s["matched"]] for s in d["suggested"]], "upstream": [[u["key"], u["status"]] for u in d["upstream"]],
            "ai_suggested": [s["key"] for s in d["ai_suggested"]]}


def _conv(E):
    st, d = E.c.call("POST", f"/api/brands/{E.A}/conversations", {"project_id": E.pA})
    assert st == 201, d
    return d["id"]


def capture():
    golden = json.loads(FIX.read_text())["golden"]
    out = {"no_runtime": {}, "fallback_integrated": {}, "free_text_suggest": {}}
    E = type("NoRt", (_Run,), {})
    E.start(fixture=False)
    try:
        E.seed()
        for g in golden:
            cid = _conv(E)
            st, d = E.c.call("POST", f"/api/brands/{E.A}/conversations/{cid}/messages", {"text": g["text"], "assistance": "discuss"})
            assert st in (200, 201), d
            u = [m for m in d["messages"] if m["role"] == "user"][-1]
            out["no_runtime"][g["id"]] = norm({"user": {k: u.get(k) for k in ("status", "error", "assistance", "task", "text", "grounding")},
                                               "assistant_messages": len([m for m in d["messages"] if m["role"] == "assistant"]),
                                               "suggest": _suggest(E, {"conversation_id": cid, "message_id": u["id"]})})
            out["free_text_suggest"][g["id"]] = _suggest(E, {"text": g["text"]})
    finally:
        E.stop()
    F = type("FbRt", (_Run,), {})
    F.start(fixture=True)
    try:
        F.seed()
        for g in golden:
            cid = _conv(F)
            F.replies.write_text(json.dumps(["A fictional plain reply (test fixture, not AI)."]))
            n0 = len(F.log.read_text().splitlines()) if F.log.exists() else 0
            st, d = F.c.call("POST", f"/api/brands/{F.A}/conversations/{cid}/messages", {"text": g["text"], "assistance": "discuss"})
            assert st in (200, 201), d
            lines = F.log.read_text().splitlines()[n0:]
            assert len(lines) == 1, lines
            system = [m for m in json.loads(lines[-1]) if m["role"] == "system"][0]["content"]
            rules, _, ctx = system.partition("\n\nCONTEXT DATA")
            a = [m for m in d["messages"] if m["role"] == "assistant"][-1]
            u = [m for m in d["messages"] if m["role"] == "user"][-1]
            out["fallback_integrated"][g["id"]] = norm({
                "rules_sha256": hashlib.sha256(rules.encode()).hexdigest(),
                "context_sha256_normalised": hashlib.sha256(json.dumps(norm(ctx), ensure_ascii=False).encode()).hexdigest(),
                "interaction": (a.get("usage") or {}).get("interaction"), "status": a["status"], "text": a["text"],
                "grounding": a.get("grounding"), "suggest": _suggest(F, {"conversation_id": cid, "message_id": u["id"]})})
    finally:
        F.stop()
    return out


if __name__ == "__main__":
    data = capture()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n")
    print(OUT, hashlib.sha256(OUT.read_bytes()).hexdigest(), {k: len(v) for k, v in data.items()})

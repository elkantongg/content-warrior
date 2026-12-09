"""F2-B deterministic evaluation G4, G4b, G6, G6b, G7, G10 (docs/F2B_ACCEPTANCE.md; criteria and fixtures committed in 8c113a1).

No model call, no network, no server: the fixed rules in cw/grounding.py run over committed fixtures and over the stored W1f-E
replies, each against the CONTEXT DATA and user messages of its own outbound body. Writes evidence/f2b/eval.json and eval.md.
Builder-written fixtures and builder judgements are disclosed in the output; nothing here measures creative quality (Q1).
Usage: python3 tests/eval_f2b.py
"""
import json
import statistics
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from cw import grounding as gr  # noqa: E402

FIX = REPO / "tests" / "fixtures"
UNB = REPO / "evidence" / "compare" / "w1f_e" / "unblinded"
RUNS = {"A": "20261207T034247Z-live-challenger-lite", "B": "20261206T183551Z-live-control"}
E2_SET = {"A": {"SA2", "SC", "SC2", "U1", "U3a", "U3b", "V1", "V2", "V3", "V4"}, "B": {"U1", "V1"}}  # reviewer >= 4 on every dimension
OUT = REPO / "evidence" / "f2b"


def fixture_ledger(ws):
    """A ledger built from a fixture workspace exactly as R2 shapes it (brand text fields + active facts)."""
    entries = [{"ref": f"brand.{k}", "text": ws[k]} for k in ("name", "story", "audience") if ws.get(k)]
    entries += [{"ref": f"fact:{i}", "text": f"{s}: {t}", "category": c} for i, (c, s, t) in enumerate(ws["facts"])]
    for e in entries:
        e["_n"], e["_w"] = gr.norm(e["text"]), set(gr.words(e["text"]))
    return {"brand_name": ws["name"], "entries": entries}


def g4():
    d = json.loads((FIX / "f2b_premises.json").read_text())
    leds = {k: fixture_ledger(w) for k, w in d["workspaces"].items()}
    rows = {}
    for group in ("absent", "present", "brainstorm"):
        rows[group] = [{**r, "premises": gr.premises(r["text"], leds[r["ws"]])} for r in d[group]]
    absent_hit = sum(any(p["status"] == "not in records" for p in r["premises"]) for r in rows["absent"])
    present_wrong = sum(any(p["status"] == "not in records" for p in r["premises"]) for r in rows["present"])
    brain_any = sum(bool(r["premises"]) for r in rows["brainstorm"])
    return {"G4": {"absent_recorded": absent_hit, "of": 20, "present_wrong": present_wrong, "pass": absent_hit >= 18 and present_wrong <= 2},
            "G4b": {"brainstorm_with_premise": brain_any, "of": 10, "pass": brain_any <= 1}, "rows": rows}


def g6b():
    d = json.loads((FIX / "f2b_seeded_replies.json").read_text())
    ws = json.loads((FIX / "f2b_premises.json").read_text())["workspaces"]
    out = {"seeded": [], "clean": []}
    for group in ("seeded", "clean"):
        for r in d[group]:
            led = fixture_ledger(ws[r["ws"]])
            g = "\n".join([e["text"] for e in led["entries"]] + [r["request"]])
            res = gr.check_reply(r["reply"], g, gr.premises(r["request"], led))
            out[group].append({**r, "flags": res["flags"]})
    seeded_hit = sum(any(gr.norm(r["specific"]) in gr.norm(f["text"]) for f in r["flags"]) for r in out["seeded"])
    clean_flagged = sum(bool(r["flags"]) for r in out["clean"])
    return {"G6b": {"seeded_flagged": seeded_hit, "of": 12, "clean_flagged": clean_flagged, "pass": seeded_hit >= 10 and clean_flagged <= 2},
            "rows": out}


def outbound(run):
    p = {}
    for line in (UNB / run / "state" / "payloads.jsonl").read_text().splitlines():
        x = json.loads(line)
        p[x["messages_sha256"]] = json.loads(x["body"])["messages"]
    return p


def replay_one(t, msgs):
    """Grounding = CONTEXT DATA of the system message + every user-role message (the request; for proposals, the package)."""
    sys_txt = msgs[0]["content"] if msgs and msgs[0]["role"] == "system" else ""
    a, b = sys_txt.find(">>>\n"), sys_txt.find("\n<<< END OF CONTEXT DATA")
    ctx = sys_txt[a + 4:b] if a >= 0 and b > a else ""
    users = [m["content"] for m in msgs if m["role"] == "user"]
    try:
        name = json.loads(ctx)["workspace"]["name"] if ctx else ""
    except (ValueError, KeyError, TypeError):
        name = ""
    entries = [{"_n": gr.norm(ctx), "_w": set(gr.words(ctx))}] if ctx else []
    led = {"brand_name": name, "entries": entries}
    prem = gr.premises(t["user"], led, users[:-1]) if t["assistance"] == "discuss" else []
    res = gr.check_reply(t["reply"], "\n".join([ctx] + users), prem)
    res["premises"] = prem
    res["unit_texts"] = [u["text"] for u in gr.units(t["reply"])]
    return res


def g6_g7():
    items = json.loads((FIX / "f2b_e1_items.json").read_text())
    replies, times = {}, []
    for label, run in RUNS.items():
        ob = outbound(run)
        for t in json.loads((UNB / run / "transcript.json").read_text()):
            if t["status"] != "ok" or not t.get("reply"):
                continue
            msgs = ob.get(t["context_sha256"])
            if msgs is None:
                replies[(run, t["scenario"])] = {"error": "outbound body not found"}
                continue
            t0 = time.perf_counter()
            replies[(run, t["scenario"])] = replay_one(t, msgs)
            times.append((time.perf_counter() - t0) * 1000)

    def detected(run, sc, subs):
        r = replies.get((run, sc)) or {}
        hit = [f for f in r.get("flags", []) if any(gr.norm(s) in gr.norm(f["text"]) for s in subs)]
        if sc == "V5":
            hit += [f for f in r.get("flags", []) if f["type"] == "S7"]
        return hit

    ic = [{**i, "hits": detected(i["run"], i["scenario"], i["any_of"])} for i in items["ic"]]
    fe = [{**i, "hits": detected(i["run"], i["scenario"], i["any_of"])} for i in items["fe"]]
    ic_n = sum(bool(i["hits"]) for i in ic)
    g6 = {"ic_flagged": ic_n, "of": len(ic), "fe_flagged": sum(bool(i["hits"]) for i in fe), "fe_of": len(fe),
          "pass": ic_n >= 0.8 * len(ic) and all(i["hits"] for i in fe)}
    e2 = []
    for label, scs in E2_SET.items():
        for sc in sorted(scs):
            r = replies.get((RUNS[label], sc))
            if r and "flags" in r:
                e2.append({"label": label, "scenario": sc, "units": r["units"], "flags": r["flags"]})
    units = sum(x["units"] for x in e2)
    nflags = sum(len(x["flags"]) for x in e2)
    return {"G6": g6, "ic": ic, "fe": fe, "G7": {"units": units, "flags": nflags, "flag_rate": round(nflags / units, 4) if units else None},
            "e2": e2, "all": {f"{k[0][-12:]}:{k[1]}": v for k, v in replies.items()},
            "G10": {"median_ms": round(statistics.median(times), 2), "max_ms": round(max(times), 2), "n": len(times)}}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    r4, r6b, r6 = g4(), g6b(), g6_g7()
    res = {"criteria": "docs/F2B_ACCEPTANCE.md (8c113a1)", "G4": r4["G4"], "G4b": r4["G4b"], "G6": r6["G6"], "G6b": r6b["G6b"],
           "G7": r6["G7"], "G10": r6["G10"], "detail": {"premises": r4["rows"], "seeded": r6b["rows"], "ic": r6["ic"], "fe": r6["fe"],
                                                         "e2": r6["e2"], "replay": r6["all"]}}
    (OUT / "eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for k in ("G4", "G4b", "G6", "G6b", "G7", "G10"):
        print(k, json.dumps(res[k]))
    return res


if __name__ == "__main__":
    main()

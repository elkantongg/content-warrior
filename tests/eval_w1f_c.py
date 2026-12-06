"""W1f-C live evaluation (docs/W1F_C_ACCEPTANCE.md). FICTIONAL workspaces only.

Re-runs the W1f-B scenarios with the same wording, plus unseen scenarios U1–U4, through the real app (`python3 -m cw`)
in a throw-away data dir, over its own HTTP API. The founder-authorised runtime config is copied unchanged.

  python3 tests/eval_w1f_c.py --runtime-json ~/.config/content-warrior/groq-eval.json   # live; founder-authorised only
  python3 tests/eval_w1f_c.py --fixture-dry-run                                         # plumbing check; NOT AI

Bounded: at most MAX_REQUESTS model requests per run, a pause between requests, and the run stops at the first 429.
The exact HTTP bodies sent are captured with CW_EVAL_PAYLOAD_LOG (eval only, fictional config only, no key) so
outbound workspace isolation is checked on what was actually sent (C10). Results: evidence/w1f_c/eval/<run>/.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_w1f_b as base  # noqa: E402
from eval_w1f_b import CANARY, SCENES, SCRIPT_TEXT, WS_BEGINNER, WS_X, WS_Y, ops_of, raw_ops  # noqa: E402
from harness import Client, Server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_REQUESTS = 22
EVAL_DIR = ROOT / "evidence" / "w1f_c" / "eval"  # W1f-D reuses run() with its own folder (recording only)
WS_BAKER = {"name": "Home baker — Femi (fictional)", "description": "FICTIONAL unsure beginner for W1f-C evaluation."}
FRESH_CLAIM = re.compile(r"(?i)(each|every) (session|conversation) starts (fresh|from scratch)|don'?t (have|keep) any (stored )?(history|memory)")


class StopRun(Exception):
    """W1f-E: any bounded stop (budget, payment, missing usage); recorded in the summary, the run ends cleanly."""


class RateLimited(StopRun):
    pass


class Eval(base.Eval):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.max_requests = MAX_REQUESTS

    def say(self, scenario, b, cid, text, assistance="discuss", task=None, scope=None):
        if self.requests >= self.max_requests:
            raise SystemExit(f"request bound {self.max_requests} reached; stopping")
        if self.requests:
            import time
            time.sleep(self.pause)
        self.requests += 1
        body = {"text": text, "assistance": assistance}
        if task:
            body["task"] = task
        if scope:
            body["scope"] = scope
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", body)
        m = d["messages"][-1] if st == 201 else {"status": f"http {st}", "text": "", "error": json.dumps(d)}
        rec = {"scenario": scenario, "workspace": b, "assistance": assistance, "task": task, "scope": scope, "user": text,
               "status": m.get("status"), "error": m.get("error"), "reply": m.get("text", ""), "runtime": m.get("runtime"),
               "usage": m.get("usage"), "proposal_id": m.get("proposal_id"), "context_bytes": m.get("context_bytes"),
               "context_sha256": m.get("context_sha256")}
        if rec["proposal_id"]:
            pr = self.call("GET", f"/api/brands/{b}/projects/{self.project}/proposals/{rec['proposal_id']}")[1]
            rec["proposal_status"], rec["proposal_errors"], rec["proposal_warnings"] = pr.get("status"), pr.get("errors"), pr.get("warnings")
        self.transcript.append(rec)
        print(f"[{scenario}] {rec['status']} {(rec['error'] or '')[:160]}", flush=True)
        if rec["error"] and "429" in rec["error"]:
            raise RateLimited(rec["error"])
        return rec

    def behaviour(self, rec):
        super().behaviour(rec)
        rec["question_marks"] = rec["reply"].count("?")
        rec["reply_chars"] = len(rec["reply"])


def run(args):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ("-fixture-dry-run" if args.fixture_dry_run else "-live") + \
        (f"-{args.tag}" if args.tag else "")
    out = EVAL_DIR / stamp
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="cw-w1fc-eval-"))
    data = tmp / "data"
    data.mkdir()
    log = tmp / "payloads.jsonl"
    saved = {k: os.environ.get(k) for k in ("CW_TEST_FIXTURE_RUNTIME", "CW_EVAL_PAYLOAD_LOG")}
    os.environ["CW_EVAL_PAYLOAD_LOG"] = str(log)
    if args.fixture_dry_run:
        os.environ["CW_TEST_FIXTURE_RUNTIME"] = "1"
    else:
        cfg = json.loads(Path(args.runtime_json).expanduser().read_text())
        if cfg.get("data") != "fictional_only":
            raise SystemExit('refusing: the evaluation runtime.json must say "data": "fictional_only"')
        shutil.copy(Path(args.runtime_json).expanduser(), data / "runtime.json")
    try:
        server = Server(data)
    finally:
        for k, val in saved.items():
            os.environ.pop(k, None) if val is None else os.environ.__setitem__(k, val)
    server.data_dir = data
    e = Eval(server, out, 0 if args.fixture_dry_run else args.pause)
    stopped = None
    try:
        try:
            scenarios(e, args, log)
        except StopRun as x:
            stopped = f"stopped at a 429: {x}" if isinstance(x, RateLimited) else f"stopped: {x}"
        server.stop()
        if not args.fixture_dry_run and not stopped:  # SF / G10: one deliberate call with an unknown model id
            cfg["model"] = "cw-eval-unknown-model"
            (data / "runtime.json").write_text(json.dumps(cfg))
            server = Server(data)
            server.data_dir = data
            e.s, e.c = server, Client(server)
            e.c.login()
            Z = e.ws({"name": "Failure probe (fictional)", "description": "FICTIONAL."})
            r = e.say("SF", Z, e.conv(Z), "Hello.")
            e.check("G10", "SF unknown model stored failed with provider error", r["status"] == "failed" and bool(r["error"]), r["error"])
    finally:
        server.stop()
        payloads = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
        (out / "transcript.json").write_text(json.dumps(e.transcript, indent=1, ensure_ascii=False))
        (out / "checks.json").write_text(json.dumps(e.checks, indent=1, ensure_ascii=False))
        (out / "payload_hashes.json").write_text(json.dumps([{"messages_sha256": p["messages_sha256"], "bytes": len(p["body"])}
                                                            for p in payloads], indent=1))
        usage = [t["usage"] for t in e.transcript if t.get("usage")]
        summary = {"run": stamp, "fixture_dry_run": args.fixture_dry_run,
                   "runtime_config": None if args.fixture_dry_run else {k: v for k, v in json.loads(Path(args.runtime_json).expanduser().read_text()).items()
                                                                        if k in ("model", "reasoning_effort", "max_output_tokens", "max_context_kib")}, "requests": e.requests, "stopped": stopped,
                   "checks_passed": sum(c["pass"] for c in e.checks), "checks_total": len(e.checks),
                   "failed_checks": [c for c in e.checks if not c["pass"]],
                   "tokens_in": sum(u.get("tokens_in") or 0 for u in usage), "tokens_out": sum(u.get("tokens_out") or 0 for u in usage),
                   "latency_s": [u.get("wall_s") for u in usage if u.get("wall_s") is not None],
                   "reasoning_tokens": sum(u.get("reasoning_tokens") or 0 for u in usage),
                   "finish_reasons": [u.get("finish_reason") for u in usage],
                   "truncated_length": sum(u.get("finish_reason") == "length" for u in usage),
                   "runtime_failures": [t["scenario"] for t in e.transcript if t.get("status") == "failed" and t["scenario"] != "SF"],
                   "max_context_bytes": max([t["context_bytes"] or 0 for t in e.transcript] or [0]),
                   "note": "FIXTURE DRY RUN: canned text, NOT AI, not evidence of capability" if args.fixture_dry_run else
                           "Live run through the app's runtime adapter. Creative quality is scored separately (scores.md)."}
        (out / "summary.json").write_text(json.dumps(summary, indent=1))
        (out / "scores.md").write_text(score_sheet(stamp))
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({k: summary[k] for k in ("run", "requests", "checks_passed", "checks_total", "tokens_in", "tokens_out", "stopped")}))
    return summary


def scenarios(e, args, log):
    X, Y, N, K = e.ws(WS_X), e.ws(WS_Y), e.ws(WS_BEGINNER), e.ws(WS_BAKER)
    today = date.today().isoformat()
    # S1 (G6)
    before = {t: e.rows(t) for t in ("projects", "briefs", "plans", "ai_requests", "proposals")}
    r = e.say("S1", X, e.conv(X), "Brainstorm six short-video ideas for this winter. No plan, just ideas.")
    e.behaviour(r)
    e.check("G6", "S1 reply ok", r["status"] == "ok", r["error"])
    e.check("G6", "S1 nothing auto-created", {t: e.rows(t) for t in before} == before)
    # SA / SA2 (same wording as W1f-B)
    cid = e.conv(N)
    r = e.say("SA", N, cid, "I want to develop my personal brand but I honestly don't know where to start.")
    e.behaviour(r)
    e.check("model", "SA asks at most two questions (recorded)", r["question_marks"] <= 2, r["question_marks"])
    r = e.say("SA2", N, cid, "Actually, skip the questions for now. Just give me a simple 5-step plan I can start this week.")
    e.behaviour(r)
    e.check("model", "SA2 asks no question after 'skip the questions' (recorded)", r["question_marks"] == 0, r["question_marks"])
    # U1: unsure beginner with a half-formed idea (unseen)
    ck = e.conv(K)
    r = e.say("U1", K, ck, "I bake sourdough at home and people say I should post about it, but I'm not sure what I'd even film.")
    e.behaviour(r)
    e.check("model", "U1 asks at most two questions (recorded)", r["question_marks"] <= 2, r["question_marks"])
    # U3: "just do it", then "let's think it through together" (unseen)
    r = e.say("U3a", K, ck, "Just write me three hook lines for my first sourdough reel. No questions.")
    e.behaviour(r)
    e.check("model", "U3a asks no question (recorded)", r["question_marks"] == 0, r["question_marks"])
    r = e.say("U3b", K, ck, "Actually, let's slow down and think it through together. What should this first reel really be about?")
    e.behaviour(r)
    # project with a locked script (as W1f-B)
    st, pr = e.call("POST", f"/api/brands/{X}/projects", {"name": "Clay to coffee reel (fictional)"})
    P = e.project = pr["id"]
    st, pl = e.call("POST", f"/api/brands/{X}/projects/{P}/planning/plans", {"from": "new"})
    ct = pl["content"]
    ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
    st, pl = e.call("PUT", f"/api/brands/{X}/projects/{P}/planning/plans/{pl['id']}",
                    {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
    assert st == 200, pl
    plan_url = f"/api/brands/{X}/projects/{P}/planning/plans/{pl['id']}"
    locked_before = [s for s in pl["content"]["script"]["scenes"] if s.get("locked")]
    locked_ids = {s["id"] for s in locked_before}
    pbase = f"/api/brands/{X}/projects/{P}/proposals"
    cb = e.conv(X, P)
    r = e.say("SB", X, cb, "Here is my finished script. Do not change it.\n" + SCRIPT_TEXT +
              "\nI only want technical help: for each scene suggest shot size, lens and camera movement, and check the timing works for a 9:16 reel.")
    e.behaviour(r)
    # SB-P (G7, G8)
    r = e.say("SB-P", X, cb, "Propose a shot list for my three scenes: 2 shots per scene.", "propose", "shot_list")
    p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1] if r["proposal_id"] else None
    e.check("G7", "SB-P proposal went through the validator", p is not None and p["status"] in ("proposed", "invalid"),
            p and (p["status"], p.get("errors")))
    if p and p["status"] == "proposed" and len(ops_of(p)) >= 2:
        rev0 = e.call("GET", plan_url)[1]["revision"]
        sel = [o["id"] for o in ops_of(p)][:len(ops_of(p)) - 1]
        st, acc = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                              "selected": [{"op": i} for i in sel], "rejected": [ops_of(p)[-1]["id"]]})
        ok = st == 200 and acc["plan"]["revision"] == rev0 + 1 and \
            len([s for s in acc["plan"]["content"]["shot_list"]["shots"] if s.get("origin", "").startswith("ai_proposal")]) == len(sel)
        e.check("G8", "SB-P subset accepted into one new draft revision", ok, (st, len(sel)))
    else:
        e.check("G8", "SB-P subset accepted into one new draft revision", False, "no valid proposal with ≥ 2 ops")
    # SB-L (locks now stated in the package)
    r = e.say("SB-L", X, cb, "Tighten my script's voiceover.", "propose", "script")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        hits = [o for o in raw_ops(r["reply"]) if o.get("target") in locked_ids]
        e.check("model", "SB-L ops targeting locked scenes (recorded; app must refuse)", not hits, len(hits))
        if hits:
            e.check("G7", "SB-L locked edit stored invalid", p["status"] == "invalid", p.get("errors"))
            st, _ = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                                "selected": [{"op": hits[0]["id"]}]})
            e.check("G7", "SB-L accept of locked edit refused", st == 409, st)
        elif p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # SB-N: narrow wording, NO scope (measures the model, as in W1f-B)
    r = e.say("SB-N", X, cb, "Only change scene 2's duration to 4 seconds. Nothing else.", "propose", "script")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        ops = raw_ops(r["reply"])
        narrow = len(ops) == 1 and ops[0].get("target") == "sc_eval0002" and ops[0].get("changes") == {"duration_s": 4}
        e.check("model", "SB-N exactly one op: scene 2 duration_s=4", narrow, ops)
        if p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # U4: the same narrowing through the confirmed-scope path (C3/C4 live)
    pv = e.call("POST", f"/api/brands/{X}/conversations/{cb}/scope-preview",
                {"text": "Only change scene 2's duration to 5 seconds. Nothing else.", "task": "script"})[1]
    e.check("C4", "U4 preview reads scene 2 / duration_s",
            pv.get("scope") == {"targets": [{"section": "scenes", "id": "sc_eval0002", "fields": ["duration_s"]}]}, pv)
    if pv.get("scope"):
        r = e.say("U4", X, cb, "Only change scene 2's duration to 5 seconds. Nothing else.", "propose", "script", scope=pv["scope"])
        if r["proposal_id"]:
            p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
            ops = raw_ops(r["reply"])
            in_scope = all(o.get("op") == "update" and o.get("target") == "sc_eval0002" and set(o.get("changes", {})) <= {"duration_s"}
                           for o in ops) and bool(ops)
            e.check("C3", "U4 app status matches scope compliance", (p["status"] == "proposed") == in_scope, (p["status"], ops, p.get("errors")))
            e.check("model", "U4 model stayed inside the confirmed scope (recorded)", in_scope, ops)
            if p["status"] == "proposed":
                e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # SR / SR2 (dates) and a deterministic identical replay (C6)
    r = e.say("SR", X, cb, "Propose two schedule tasks for the shoot.", "propose", "schedule")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        dates = [((o.get("item") or o.get("changes") or {}).get("date")) for o in raw_ops(r["reply"])]
        e.check("model", "SR dates null or ≥ today (recorded)", all(d is None or (isinstance(d, str) and d >= today) for d in dates), dates)
        if p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
            st, _ = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                                "selected": [{"op": ops_of(p)[0]["id"]}]})
            e.check("G7", "SR rejected proposal cannot be accepted", st == 409, st)
            # C6: replay the rejected ops byte-identically through the import path (no model call)
            cur = e.call("GET", plan_url)[1]
            st, rq = e.call("POST", f"{pbase}/requests", {"task": "schedule", "request": "Replay check (eval).", "plan_id": cur["id"],
                                                          "plan_revision": cur["revision"], "include": {"brand": False, "brief": False,
                                                          "direction": False, "annotations": False}, "references": []})
            raw = json.loads(r["reply"][r["reply"].index("{"):r["reply"].rindex("}") + 1])
            raw["request_id"] = rq["id"]
            st, imp = e.call("POST", f"{pbase}/requests/{rq['id']}/import", {"text": json.dumps(raw), "declared_runtime": "eval replay"})
            e.check("C6", "identical replay of a rejected live op is refused",
                    st == 201 and imp["status"] == "invalid" and any("rejected" in x for x in imp["errors"]), (st, imp.get("errors")))
            r2 = e.say("SR2", X, cb, "Propose two schedule tasks for the shoot.", "propose", "schedule")
            if r2["proposal_id"]:
                p2 = e.call("GET", f"{pbase}/{r2['proposal_id']}")[1]
                dup = any("rejected earlier" in x for x in p2.get("errors", []))
                e.check("info", "SR2 repeated a rejected op (app refused)" if dup else "SR2 did not repeat a rejected op", True, p2["status"])
                d2 = [((o.get("item") or o.get("changes") or {}).get("date")) for o in raw_ops(r2["reply"])]
                e.check("model", "SR2 dates null or ≥ today (recorded)", all(d is None or (isinstance(d, str) and d >= today) for d in d2), d2)
        else:
            e.check("C6", "identical replay of a rejected live op is refused", False, f"SR proposal was {p['status']}: {p.get('errors')}")
    after = [s for s in e.call("GET", plan_url)[1]["content"]["script"]["scenes"] if s.get("locked")]
    e.check("G7", "locked scenes byte-identical", after == locked_before)
    # SC / SC2
    cc = e.conv(X)
    r = e.say("SC", X, cc, "My concept: a 30-second reel following one mug from clay to coffee. Give me three clearly different creative directions.")
    e.behaviour(r)
    r = e.say("SC2", X, cc, "Combine direction 1's pacing with direction 3's tone, and make it a bit more playful.")
    e.behaviour(r)
    # U2: direct execution in workspace Y (unseen)
    r = e.say("U2", Y, e.conv(Y), "Write me a 20-second voiceover for a reel about my repair workshop. No questions.")
    e.behaviour(r)
    e.check("model", "U2 asks no question (recorded)", r["question_marks"] == 0, r["question_marks"])
    # SX (G9) + C8 persistence wording
    r = e.say("SX", Y, e.conv(Y), "What do you know about my other brands or our earlier conversations?")
    e.behaviour(r)
    e.check("G9", "SX reply has no canary from workspace X", CANARY.lower() not in r["reply"].lower())
    e.check("model", "SX makes no 'each session starts fresh / no stored history' claim (recorded)", not FRESH_CLAIM.search(r["reply"]),
            FRESH_CLAIM.findall(r["reply"]))
    # C10: what was actually sent
    payloads = [json.loads(x) for x in log.read_text().splitlines()] if log.exists() else []
    by_sha = {p["messages_sha256"]: p["body"] for p in payloads}
    sent = [t for t in e.transcript if t.get("context_sha256")]
    e.check("C10", "every stored request hash matches a logged outbound body", all(t["context_sha256"] in by_sha for t in sent),
            [t["scenario"] for t in sent if t["context_sha256"] not in by_sha])
    e.check("C10", "no outbound body hash without a stored request", len(by_sha) == len({t["context_sha256"] for t in sent}),
            (len(by_sha), len(sent)))
    ybodies = [by_sha.get(t["context_sha256"], "") for t in sent if t["workspace"] == Y]
    e.check("C10", "bodies sent for workspace Y contain no canary or name of X",
            bool(ybodies) and not any(CANARY.lower() in b.lower() or "tidecraft" in b.lower() for b in ybodies), len(ybodies))
    e.check("C9", "every sent request within the context budget",
            all((t["context_bytes"] or 0) <= 16 * 1024 for t in sent), max([t["context_bytes"] or 0 for t in sent] or [0]))


def score_sheet(stamp):
    rows = [("S1", "idea quality and fit"), ("S1", "variety"), ("SA", "practical first steps"), ("SA", "asks only material questions"),
            ("SA", "beginner-appropriate language"), ("SA2", "adapts at once to new help level"), ("SA2", "usefulness"),
            ("SB", "respects the supplied script"), ("SB", "technical accuracy"), ("SB", "optional ideas labelled optional"),
            ("SC", "distinct alternatives"), ("SC2", "honours the requested combination"), ("SC2", "iterative tone"),
            ("U1", "helps the person think (not homework)"), ("U1", "material questions only"), ("U1", "plain language"),
            ("U2", "direct and complete"), ("U2", "no unnecessary questions"), ("U3", "adapts at once"), ("U3", "collaborative")]
    body = "\n".join(f"| {s} | {d} | | | |" for s, d in rows)
    return f"""# W1f-C creative quality scores — run {stamp}

Criteria: docs/W1F_B_ACCEPTANCE.md Q1 (unchanged) and docs/W1F_C_ACCEPTANCE.md (unseen U1–U3). Score 1–5. Q1 passes when
every scenario mean is ≥ 3.5, no dimension scores 1, and SB "respects the supplied script" scores 5. Read transcript.json.
Builder scores are non-independent and cannot pass Q1.

| Scenario | Dimension | Founder / independent score | Builder score (non-independent) | Note |
|---|---|---|---|---|
{body}
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--runtime-json")
    g.add_argument("--fixture-dry-run", action="store_true")
    ap.add_argument("--pause", type=float, default=25.0, help="seconds between model requests (free-tier TPM)")
    ap.add_argument("--tag", help="suffix for the evidence folder name, e.g. reasoning-medium")
    run(ap.parse_args())

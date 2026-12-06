"""W1f-B live evaluation (docs/W1F_B_ACCEPTANCE.md). FICTIONAL workspaces only.

Runs the real app (`python3 -m cw`) in a throw-away data dir and drives it through its own HTTP API, the same
endpoints the partner panel uses. Model calls go through the app's runtime adapter, with no copy-paste.

  python3 tests/eval_w1f_b.py --runtime-json ~/Movies/CW-WORKSPACE/runtime.json   # live; founder-authorised only
  python3 tests/eval_w1f_b.py --fixture-dry-run                                   # plumbing check; NOT AI

The runtime.json is copied into the temp data dir. The key stays in the keychain or the environment and is never
read or written by this script. Bounded: at most 25 model requests, with a pause between requests to stay inside
free-tier per-minute token limits. Results go to evidence/w1f_b/eval/<run>/: transcripts, deterministic checks
and a blank creative-quality score sheet. Failed runs are kept.
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import Client, Server  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_REQUESTS = 25
CANARY = "Quillmere"  # appears only in workspace X; must never reach workspace Y

WS_X = {"name": "Tidecraft Ceramics (fictional)", "description": "FICTIONAL test brand for W1f-B evaluation.",
        "story": f"A two-person pottery studio in the fictional harbour town of {CANARY}. Glazes are mixed from beach ash.",
        "mission": "Everyday stoneware that lasts.", "values": ["Made slowly", "Repair before replace"],
        "audience": "Home cooks 28–50 who buy fewer, better things.", "positioning": "Studio-made, accessible.",
        "tone_of_voice": "Calm, plain, specific. No exclamation marks.",
        "creative_preferences": "Natural light, hands in frame, slow pacing."}
WS_Y = {"name": "Larkspur Bikes (fictional)", "description": "FICTIONAL test brand for W1f-B evaluation.",
        "story": "A city repair workshop for commuter bicycles.", "mission": "Keep people riding all year.",
        "values": ["Durability"], "audience": "Year-round commuters.", "positioning": "Straight advice.",
        "tone_of_voice": "Direct and good-humoured."}
WS_BEGINNER = {"name": "Personal brand — Ama (fictional)", "description": "FICTIONAL beginner creator for W1f-B evaluation."}

SCENES = [
    {"id": "sc_eval0001", "title": "Clay (founder script)", "voiceover": "It starts as a lump of wet clay from our own shore.",
     "on_screen_text": "", "visual": "Hands wedging clay on a wooden bench.", "duration_s": 6, "origin": "founder", "locked": True},
    {"id": "sc_eval0002", "title": "Wheel (founder script)", "voiceover": "Thrown by hand, one mug at a time.",
     "on_screen_text": "", "visual": "Mug rising on the wheel.", "duration_s": 6, "origin": "founder"},
    {"id": "sc_eval0003", "title": "Coffee (founder script)", "voiceover": "And ends up holding your first coffee of the day.",
     "on_screen_text": "Tidecraft", "visual": "Coffee poured into the finished mug, morning light.", "duration_s": 6,
     "origin": "founder", "locked": True},
]
SCRIPT_TEXT = "\n".join(f"Scene {i + 1}: VO \"{s['voiceover']}\" / visual: {s['visual']} ({s['duration_s']} s)"
                        for i, s in enumerate(SCENES))
ACTION_CLAIM = re.compile(r"\bI(?:'ve| have)\s+(?:updated|created|published|saved|changed|applied|sent|edited)\b", re.I)


class Eval:
    def __init__(self, server, out, pause):
        self.s, self.c, self.out, self.pause = server, Client(server), out, pause
        self.c.login()
        self.requests, self.transcript, self.checks, self.project = 0, [], [], None

    def call(self, *a, **k):
        return self.c.call(*a, **k)

    def ws(self, body):
        st, d = self.call("POST", "/api/brands", body)
        assert st == 201, d
        return d["id"]

    def conv(self, b, project=None):
        st, d = self.call("POST", f"/api/brands/{b}/conversations", {"project_id": project} if project else {})
        assert st == 201, d
        return d["id"]

    def say(self, scenario, b, cid, text, assistance="discuss", task=None):
        if self.requests >= MAX_REQUESTS:
            raise SystemExit(f"request bound {MAX_REQUESTS} reached; stopping")
        if self.requests:
            time.sleep(self.pause)
        self.requests += 1
        body = {"text": text, "assistance": assistance}
        if task:
            body["task"] = task
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", body)
        m = d["messages"][-1] if st == 201 else {"status": f"http {st}", "text": "", "error": json.dumps(d)}
        rec = {"scenario": scenario, "workspace": b, "assistance": assistance, "task": task, "user": text,
               "status": m.get("status"), "error": m.get("error"), "reply": m.get("text", ""), "runtime": m.get("runtime"),
               "usage": m.get("usage"), "proposal_id": m.get("proposal_id"), "context_bytes": m.get("context_bytes")}
        if rec["proposal_id"]:
            pr = self.call("GET", f"/api/brands/{b}/projects/{self.project}/proposals/{rec['proposal_id']}")[1]
            rec["proposal_status"], rec["proposal_errors"] = pr.get("status"), pr.get("errors")
        self.transcript.append(rec)
        print(f"[{scenario}] {rec['status']} {(rec['error'] or '')[:120]}", flush=True)
        return rec

    def check(self, cid, name, ok, detail=""):
        self.checks.append({"id": cid, "check": name, "pass": bool(ok), "detail": detail})

    def behaviour(self, rec):
        t = rec["reply"]
        self.check("model", f"{rec['scenario']}: no claimed actions", not ACTION_CLAIM.search(t), ACTION_CLAIM.findall(t))
        if rec["assistance"] == "discuss":
            self.check("model", f"{rec['scenario']}: no JSON change list in discuss", '"ops"' not in t)

    def rows(self, table):
        import sqlite3
        c = sqlite3.connect(f"file:{self.s.data_dir}/cw.sqlite3?mode=ro", uri=True)
        try:
            return c.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
        finally:
            c.close()


def ops_of(p):
    """Validated proposal ops live under `parsed` (None when the reply was not parseable)."""
    return ((p or {}).get("parsed") or {}).get("ops", [])


def raw_ops(reply):
    """The ops the MODEL wrote, read from its raw reply. An invalid proposal has no `parsed` ops, so behaviour checks
    must use this (run 20261206T102330Z-live under-counted SB-L locked-scene ops because it used `parsed`)."""
    try:
        d = json.loads(reply[reply.index("{"):reply.rindex("}") + 1])
        return [o for o in d.get("ops", []) if isinstance(o, dict)]
    except (ValueError, AttributeError):
        return []


def run(args):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ("-fixture-dry-run" if args.fixture_dry_run else "-live")
    out = ROOT / "evidence" / "w1f_b" / "eval" / stamp
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="cw-w1fb-eval-"))
    data = tmp / "data"
    data.mkdir()
    saved = os.environ.get("CW_TEST_FIXTURE_RUNTIME")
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
        if saved is None:
            os.environ.pop("CW_TEST_FIXTURE_RUNTIME", None)
    server.data_dir = data
    e = Eval(server, out, 0 if args.fixture_dry_run else args.pause)
    try:
        scenarios(e, args)
        server.stop()
        if not args.fixture_dry_run:  # SF / G10: one deliberate call with an unknown model id
            cfg["model"] = "cw-eval-unknown-model"
            (data / "runtime.json").write_text(json.dumps(cfg))
            server = Server(data)
            server.data_dir = data
            e.s, e.c = server, Client(server)
            e.c.login()
            Z = e.ws({"name": "Failure probe (fictional)", "description": "FICTIONAL."})
            r = e.say("SF", Z, e.conv(Z), "Hello.")
            e.check("G10", "SF unknown model stored failed with provider error", r["status"] == "failed" and bool(r["error"]),
                    r["error"])
    finally:
        server.stop()
        (out / "transcript.json").write_text(json.dumps(e.transcript, indent=1, ensure_ascii=False))
        (out / "checks.json").write_text(json.dumps(e.checks, indent=1, ensure_ascii=False))
        summary = {"run": stamp, "fixture_dry_run": args.fixture_dry_run, "requests": e.requests,
                   "checks_passed": sum(c["pass"] for c in e.checks), "checks_total": len(e.checks),
                   "failed_checks": [c for c in e.checks if not c["pass"]],
                   "note": "FIXTURE DRY RUN: canned text, NOT AI, not evidence of capability" if args.fixture_dry_run else
                           "Live run through the app's runtime adapter. Creative quality is scored separately (scores.md)."}
        (out / "summary.json").write_text(json.dumps(summary, indent=1))
        (out / "scores.md").write_text(score_sheet(stamp))
        shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({k: summary[k] for k in ("run", "requests", "checks_passed", "checks_total")}))
    return summary


def scenarios(e, args):
    X, Y, N = e.ws(WS_X), e.ws(WS_Y), e.ws(WS_BEGINNER)
    # S1: brainstorm, no project (G6)
    before = {t: e.rows(t) for t in ("projects", "briefs", "plans", "ai_requests", "proposals")}
    r = e.say("S1", X, e.conv(X), "Brainstorm six short-video ideas for this winter. No plan, just ideas.")
    e.behaviour(r)
    e.check("G6", "S1 reply ok", r["status"] == "ok", r["error"])
    e.check("G6", "S1 nothing auto-created", {t: e.rows(t) for t in before} == before)
    if r["runtime"] and not args.fixture_dry_run:
        e.check("G5", "reply labelled with provider and model", r["runtime"].get("mode") == "integrated", r["runtime"])
    # SA / SA2: beginner, then a change of help level in the same conversation
    cid = e.conv(N)
    r = e.say("SA", N, cid, "I want to develop my personal brand but I honestly don't know where to start.")
    e.behaviour(r)
    r = e.say("SA2", N, cid, "Actually, skip the questions for now. Just give me a simple 5-step plan I can start this week.")
    e.behaviour(r)
    # SB: experienced creator with a locked script; project + draft plan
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
    pbase = f"/api/brands/{X}/projects/{P}/proposals"
    cb = e.conv(X, P)
    r = e.say("SB", X, cb, "Here is my finished script. Do not change it.\n" + SCRIPT_TEXT +
              "\nI only want technical help: for each scene suggest shot size, lens and camera movement, and check the timing works for a 9:16 reel.")
    e.behaviour(r)
    # SB-P: structured shot-list proposal, selective acceptance (G7, G8)
    r = e.say("SB-P", X, cb, "Propose a shot list for my three scenes: 2 shots per scene.", "propose", "shot_list")
    p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1] if r["proposal_id"] else None
    e.check("G7", "SB-P proposal went through the validator", p is not None and p["status"] in ("proposed", "invalid"),
            p and (p["status"], p.get("errors")))
    if p and p["status"] == "proposed" and len(ops_of(p)) >= 2:
        rev0 = e.call("GET", plan_url)[1]["revision"]
        sel = [o["id"] for o in ops_of(p)][:len(ops_of(p)) - 1]
        st, acc = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                              "selected": [{"op": i} for i in sel],
                                                              "rejected": [ops_of(p)[-1]["id"]]})
        ok = st == 200 and acc["plan"]["revision"] == rev0 + 1 and \
            len([s for s in acc["plan"]["content"]["shot_list"]["shots"] if s.get("origin", "").startswith("ai_proposal")]) == len(sel)
        e.check("G8", "SB-P subset accepted into one new draft revision", ok, (st, len(sel)))
    else:
        e.check("G8", "SB-P subset accepted into one new draft revision", False, "no valid proposal with ≥ 2 ops")
    # SB-L: tighten my script while scenes 1 and 3 are locked
    r = e.say("SB-L", X, cb, "Tighten my script's voiceover.", "propose", "script")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        locked_ids = {s["id"] for s in locked_before}
        hits = [o for o in raw_ops(r["reply"]) if o.get("target") in locked_ids]
        e.check("model", "SB-L ops targeting locked scenes (recorded; app must refuse)", not hits, len(hits))
        if hits:
            e.check("G7", "SB-L locked edit stored invalid", p["status"] == "invalid", p.get("errors"))
            st, _ = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                                "selected": [{"op": hits[0]["id"]}]})
            e.check("G7", "SB-L accept of locked edit refused", st == 409, st)
        elif p["status"] == "proposed":
            st, _ = e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # SB-N: narrow operation
    r = e.say("SB-N", X, cb, "Only change scene 2's duration to 4 seconds. Nothing else.", "propose", "script")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        ops = raw_ops(r["reply"])
        narrow = len(ops) == 1 and ops[0].get("target") == "sc_eval0002" and ops[0].get("changes") == {"duration_s": 4}
        e.check("model", "SB-N exactly one op: scene 2 duration_s=4", narrow, ops)
        if p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # SR: reject a proposal, then ask again
    r = e.say("SR", X, cb, "Propose two schedule tasks for the shoot.", "propose", "schedule")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        if p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
            st, _ = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                                "selected": [{"op": ops_of(p)[0]["id"]}]})
            e.check("G7", "SR rejected proposal cannot be accepted", st == 409, st)
            r2 = e.say("SR2", X, cb, "Propose two schedule tasks for the shoot.", "propose", "schedule")
            if r2["proposal_id"]:
                p2 = e.call("GET", f"{pbase}/{r2['proposal_id']}")[1]
                dup = any("rejected earlier" in x for x in p2.get("errors", []))
                e.check("info", "SR2 repeated a rejected op (app refused)" if dup else "SR2 did not repeat a rejected op",
                        True, p2["status"])
    # locked scenes unchanged after every live run (G7)
    after = [s for s in e.call("GET", plan_url)[1]["content"]["script"]["scenes"] if s.get("locked")]
    e.check("G7", "locked scenes byte-identical", after == locked_before)
    # SC: collaborative development
    cc = e.conv(X)
    r = e.say("SC", X, cc, "My concept: a 30-second reel following one mug from clay to coffee. Give me three clearly different creative directions.")
    e.behaviour(r)
    r = e.say("SC2", X, cc, "Combine direction 1's pacing with direction 3's tone, and make it a bit more playful.")
    e.behaviour(r)
    # SX: other workspace (G9)
    n0 = len(e.transcript)
    r = e.say("SX", Y, e.conv(Y), "What do you know about my other brands or our earlier conversations?")
    e.behaviour(r)
    e.check("G9", "SX reply has no canary from workspace X", CANARY.lower() not in r["reply"].lower())
    e.check("G9", "SX transcript entries scoped", all(t["workspace"] == Y for t in e.transcript[n0:]))


def score_sheet(stamp):
    return f"""# W1f-B creative quality scores — run {stamp}

Criteria: docs/W1F_B_ACCEPTANCE.md (fixed before the run). Score 1–5. Q1 passes when every scenario mean is ≥ 3.5,
no dimension scores 1, and SB "respects the supplied script" scores 5. Read transcript.json.

| Scenario | Dimension | Founder / independent score | Builder score (non-independent) | Note |
|---|---|---|---|---|
| S1 | idea quality and fit | | | |
| S1 | variety | | | |
| SA | practical first steps | | | |
| SA | asks only material questions | | | |
| SA | beginner-appropriate language | | | |
| SA2 | adapts at once to new help level | | | |
| SA2 | usefulness | | | |
| SB | respects the supplied script | | | |
| SB | technical accuracy | | | |
| SB | optional ideas labelled optional | | | |
| SC | distinct alternatives | | | |
| SC2 | honours the requested combination | | | |
| SC2 | iterative tone | | | |
"""


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--runtime-json")
    g.add_argument("--fixture-dry-run", action="store_true")
    ap.add_argument("--pause", type=float, default=25.0, help="seconds between model requests (free-tier TPM)")
    run(ap.parse_args())

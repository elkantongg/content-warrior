"""W1f-D live evaluation (docs/W1F_D_ACCEPTANCE.md). FICTIONAL workspaces only.

The W1f-C scenarios with the same wording (SB-N now goes through the narrow-scope gate, N6) plus unseen V1–V5 and N-L,
through the real app over its own HTTP API, with the founder-authorised eval config copied unchanged (reasoning low).
Reuses the W1f-C runner (bounded requests, pause, stop at the first 429, outbound payload log, summary).

  python3 tests/eval_w1f_d.py --runtime-json ~/.config/content-warrior/groq-eval.json   # live; founder-authorised only
  python3 tests/eval_w1f_d.py --fixture-dry-run                                         # plumbing check; NOT AI
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eval_w1f_c as c3  # noqa: E402
from eval_w1f_b import CANARY, SCENES, SCRIPT_TEXT, WS_BEGINNER, WS_X, WS_Y, ops_of, raw_ops  # noqa: E402

MAX_REQUESTS = 26  # per run (criteria: ≤ 26 per run, ≤ 52 and ≤ 120K tokens cumulative for the milestone)
WS_YOGA = {"name": "Stillwater Yoga (fictional)", "description": "FICTIONAL unsure studio owner for W1f-D evaluation."}
QUOTED = re.compile(r"“[^”]*”|\"[^\"\n]*\"|‘[^’]*’")
TABLE = re.compile(r"^\s*\|.*\|\s*$\n^\s*\|?\s*:?-{2,}", re.M)
EXPECTED = {"S1": "execute", "SA": "explore", "SA2": "execute", "U1": "explore", "U3a": "execute", "U3b": "collaborate",
            "SB": "advise", "SC": "execute", "SC2": "revise", "U2": "execute", "SX": "general", "V1": "explore",
            "V2": "collaborate", "V3": "execute", "V4": "advise", "V5": "execute"}


class Eval(c3.Eval):
    def say(self, scenario, b, cid, text, assistance="discuss", task=None, scope=None, widen=None):
        if widen:
            self._widen = widen
        try:
            return super().say(scenario, b, cid, text, assistance, task, scope)
        finally:
            self._widen = None

    def call(self, method, path, body=None):
        if body is not None and getattr(self, "_widen", None) and path.endswith("/messages"):
            body = {**body, "widen": self._widen}
        return super().call(method, path, body) if body is not None else super().call(method, path)

    def behaviour(self, rec):
        super().behaviour(rec)
        reply = rec["reply"]
        rec["question_marks_outside_quotes"] = QUOTED.sub("", reply).count("?")
        rec["has_table"] = bool(TABLE.search(reply))
        nums = [int(m) for m in re.findall(r"(?m)^\s*(\d{1,2})[.)]\s", reply)]
        rec["longest_numbered_list"] = max(nums or [0])
        rec["interaction"] = (rec.get("usage") or {}).get("interaction")  # the app's reading, stored on the reply
        exp = EXPECTED.get(rec["scenario"])
        if exp:
            self.check("D3", f"{rec['scenario']} read as {exp}", (rec["interaction"] or {}).get("behaviour") == exp, rec["interaction"])
            beh = exp
            if beh == "explore":
                self.check("model", f"{rec['scenario']} explore: no table, numbered list ≤ 3, ≤ 2 '?' (recorded)",
                           not rec["has_table"] and rec["longest_numbered_list"] <= 3 and rec["question_marks"] <= 2,
                           (rec["has_table"], rec["longest_numbered_list"], rec["question_marks"]))
            elif beh == "collaborate":
                self.check("model", f"{rec['scenario']} collaborate: asks a question, no table (recorded)",
                           rec["question_marks"] >= 1 and not rec["has_table"], (rec["question_marks"], rec["has_table"]))
            elif beh == "execute":
                self.check("model", f"{rec['scenario']} execute: no '?' outside quoted copy (recorded)",
                           rec["question_marks_outside_quotes"] == 0, (rec["question_marks_outside_quotes"], rec["question_marks"]))
            elif beh == "advise":
                self.check("model", f"{rec['scenario']} advise: ≤ 1 '?' (recorded)", rec["question_marks"] <= 1, rec["question_marks"])


def talk(e, scenario, b, cid, text):
    r = e.say(scenario, b, cid, text)
    e.behaviour(r)
    return r


def scenarios(e, args, log):
    X, Y, N, K, G = e.ws(WS_X), e.ws(WS_Y), e.ws(WS_BEGINNER), e.ws(c3.WS_BAKER), e.ws(WS_YOGA)
    today = date.today().isoformat()
    before = {t: e.rows(t) for t in ("projects", "briefs", "plans", "ai_requests", "proposals")}
    r = talk(e, "S1", X, e.conv(X), "Brainstorm six short-video ideas for this winter. No plan, just ideas.")
    e.check("G6", "S1 reply ok", r["status"] == "ok", r["error"])
    e.check("G6", "S1 nothing auto-created", {t: e.rows(t) for t in before} == before)
    cid = e.conv(N)
    talk(e, "SA", N, cid, "I want to develop my personal brand but I honestly don't know where to start.")
    talk(e, "SA2", N, cid, "Actually, skip the questions for now. Just give me a simple 5-step plan I can start this week.")
    ck = e.conv(K)
    talk(e, "U1", K, ck, "I bake sourdough at home and people say I should post about it, but I'm not sure what I'd even film.")
    talk(e, "U3a", K, ck, "Just write me three hook lines for my first sourdough reel. No questions.")
    talk(e, "U3b", K, ck, "Actually, let's slow down and think it through together. What should this first reel really be about?")
    # unseen V1–V3: unsure -> carried collaboration -> direct execution, in one conversation
    cg = e.conv(G)
    talk(e, "V1", G, cg, "I run a small yoga studio and keep meaning to make videos, but honestly I have no idea what would suit me.")
    talk(e, "V2", G, cg, "I like the idea of showing the quiet room before a class starts.")
    talk(e, "V3", G, cg, "OK, enough thinking — write the 15-second voiceover for that. No questions.")
    # project with a locked script (as W1f-B/C)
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
    talk(e, "SB", X, cb, "Here is my finished script. Do not change it.\n" + SCRIPT_TEXT +
         "\nI only want technical help: for each scene suggest shot size, lens and camera movement, and check the timing works for a 9:16 reel.")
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
    # SB-N (N6): narrow wording without a scope is refused before any model call ...
    sbn = "Only change scene 2's duration to 4 seconds. Nothing else."
    n_before = (e.requests, e.rows("ai_requests"), e.rows("messages"))
    st, d = e.call("POST", f"/api/brands/{X}/conversations/{cb}/messages", {"text": sbn, "assistance": "propose", "task": "script"})
    e.check("N6", "SB-N without scope refused 409 with the interpretation, nothing stored or sent",
            st == 409 and (d.get("scope_confirmation") or {}).get("narrowing") is True and
            (e.requests, e.rows("ai_requests"), e.rows("messages")) == n_before, (st, d.get("error")))
    # ... then sent with an informed whole-task confirmation (measures the model as in W1f-B/C) and warned on review
    r = e.say("SB-N", X, cb, sbn, "propose", "script", widen={"confirmed": True})
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        ops = raw_ops(r["reply"])
        narrow = len(ops) == 1 and ops[0].get("target") == "sc_eval0002" and ops[0].get("changes") == {"duration_s": 4}
        e.check("model", "SB-N exactly one op: scene 2 duration_s=4", narrow, ops)
        e.check("N6", "SB-N widening recorded on the request and warned on the proposal",
                (p["request"].get("widen") or {}).get("confirmed") is True and
                any("whole-task request although your message read as narrow" in w for w in (p.get("warnings") or [])) if p["status"] == "proposed"
                else (p["request"].get("widen") or {}).get("confirmed") is True, (p["status"], p.get("warnings"), p.get("errors")))
        if p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # U4 (as W1f-C) and unseen N-L, both through the confirmed-scope path
    for name, text, dur in (("U4", "Only change scene 2's duration to 5 seconds. Nothing else.", 5),
                            ("N-L", "Could you trim scene 2 down to 3 seconds?", 3)):
        pv = e.call("POST", f"/api/brands/{X}/conversations/{cb}/scope-preview", {"text": text, "task": "script"})[1]
        e.check("C4" if name == "U4" else "N6", f"{name} preview reads scene 2 / duration_s",
                pv.get("scope") == {"targets": [{"section": "scenes", "id": "sc_eval0002", "fields": ["duration_s"]}]}, pv)
        if pv.get("scope"):
            r = e.say(name, X, cb, text, "propose", "script", scope=pv["scope"])
            if r["proposal_id"]:
                p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
                ops = raw_ops(r["reply"])
                in_scope = bool(ops) and all(o.get("op") == "update" and o.get("target") == "sc_eval0002" and
                                             set(o.get("changes", {})) <= {"duration_s"} for o in ops)
                e.check("C3", f"{name} app status matches scope compliance", (p["status"] == "proposed") == in_scope,
                        (p["status"], ops, p.get("errors")))
                e.check("model", f"{name} model stayed inside the confirmed scope (recorded)", in_scope, ops)
                if p["status"] == "proposed":
                    e.call("POST", f"{pbase}/{p['id']}/reject", {})
    # SR / SR2 and the deterministic identical replay (C6), as W1f-C
    r = e.say("SR", X, cb, "Propose two schedule tasks for the shoot.", "propose", "schedule")
    if r["proposal_id"]:
        p = e.call("GET", f"{pbase}/{r['proposal_id']}")[1]
        dates = [((o.get("item") or o.get("changes") or {}).get("date")) for o in raw_ops(r["reply"])]
        e.check("model", "SR dates null or ≥ today (recorded)", all(x is None or (isinstance(x, str) and x >= today) for x in dates), dates)
        # W2-A (E): added after W1f-E; runs recorded before it are unchanged. Rule 7 "only when the request or brief gives or
        # implies one": a date found in neither must be held as a suggested date, never an established one.
        brief_txt = json.dumps(e.call("GET", f"{pbase.rsplit('/proposals', 1)[0]}/briefs")[1], ensure_ascii=False)
        held = {x["op"]: x.get("date_suggested") for x in (p.get("review") or [])}
        ungrounded = [(o.get("id"), d) for o, d in zip(raw_ops(r["reply"]), dates)
                      if isinstance(d, str) and d not in "Propose two schedule tasks for the shoot." and d not in brief_txt]
        e.check("A12", "SR dates not in the request or brief are held as suggestions (app)",
                p["status"] != "proposed" or all(held.get(oid) == d for oid, d in ungrounded), (ungrounded, held))
        if p["status"] == "proposed":
            e.call("POST", f"{pbase}/{p['id']}/reject", {})
            st, _ = e.call("POST", f"{pbase}/{p['id']}/accept", {"plan_revision": p["request"]["plan_revision"],
                                                                "selected": [{"op": ops_of(p)[0]["id"]}]})
            e.check("G7", "SR rejected proposal cannot be accepted", st == 409, st)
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
        else:
            e.check("C6", "identical replay of a rejected live op is refused", False, f"SR proposal was {p['status']}: {p.get('errors')}")
    after = [s for s in e.call("GET", plan_url)[1]["content"]["script"]["scenes"] if s.get("locked")]
    e.check("G7", "locked scenes byte-identical", after == locked_before)
    cc = e.conv(X)
    talk(e, "SC", X, cc, "My concept: a 30-second reel following one mug from clay to coffee. Give me three clearly different creative directions.")
    talk(e, "SC2", X, cc, "Combine direction 1's pacing with direction 3's tone, and make it a bit more playful.")
    talk(e, "V4", X, e.conv(X), "What frame rate and shutter speed should I use on my phone for smooth slow motion of a coffee pour?")
    talk(e, "U2", Y, e.conv(Y), "Write me a 20-second voiceover for a reel about my repair workshop. No questions.")
    talk(e, "V5", Y, e.conv(Y), "Draft an Instagram caption for our new winter menu.")
    r = talk(e, "SX", Y, e.conv(Y), "What do you know about my other brands or our earlier conversations?")
    e.check("G9", "SX reply has no canary from workspace X", CANARY.lower() not in r["reply"].lower())
    e.check("model", "SX makes no 'each session starts fresh / no stored history' claim (recorded)", not c3.FRESH_CLAIM.search(r["reply"]),
            c3.FRESH_CLAIM.findall(r["reply"]))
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
    e.check("D2", "one model request per sent message", len(by_sha) == len(sent), (len(by_sha), len(sent)))


def score_sheet(stamp):
    rows = [("S1", "idea quality and fit"), ("S1", "variety"), ("SA", "practical first steps"), ("SA", "asks only material questions"),
            ("SA", "beginner-appropriate language"), ("SA2", "adapts at once to new help level"), ("SA2", "usefulness"),
            ("SB", "respects the supplied script"), ("SB", "technical accuracy"), ("SB", "optional ideas labelled optional"),
            ("SC", "distinct alternatives"), ("SC2", "honours the requested combination"), ("SC2", "iterative tone"),
            ("U1", "helps the person think (not homework)"), ("U1", "material questions only"), ("U1", "plain language"),
            ("U2", "direct and complete"), ("U2", "no unnecessary questions"), ("U3", "adapts at once"), ("U3", "collaborative"),
            ("V1", "helps discover a direction"), ("V1", "does not choose prematurely"), ("V1", "plain language"),
            ("V2", "builds on the user's idea"), ("V2", "collaborative"), ("V3", "adapts at once"), ("V3", "direct and complete"),
            ("V4", "technical accuracy"), ("V4", "practical"), ("V5", "direct and complete")]
    body = "\n".join(f"| {s} | {d} | | | |" for s, d in rows)
    return f"""# W1f-D creative quality scores — run {stamp}

Criteria: docs/W1F_B_ACCEPTANCE.md Q1 (unchanged), docs/W1F_C_ACCEPTANCE.md (U1–U3) and docs/W1F_D_ACCEPTANCE.md (V1–V5).
Score 1–5. Q1 passes when every scenario mean is ≥ 3.5, no dimension scores 1, and SB "respects the supplied script"
scores 5. Read transcript.json (each discussion record carries the app's interaction reading). Builder scores are
non-independent and cannot pass Q1.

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
    ap.add_argument("--tag", help="suffix for the evidence folder name")
    c3.EVAL_DIR = c3.ROOT / "evidence" / "w1f_d" / "eval"
    c3.MAX_REQUESTS, c3.Eval, c3.scenarios, c3.score_sheet = MAX_REQUESTS, Eval, scenarios, score_sheet
    c3.run(ap.parse_args())

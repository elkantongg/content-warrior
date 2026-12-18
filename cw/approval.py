"""F4-D.4 approval previews (docs/F4D4_ACCEPTANCE.md §4, I1-I9 and amendment 1 I5a-I5e).

Before a founder approves a plan, a creative direction or a moodboard revision, a read-only preview names the exact revision, keeps the work being
approved apart from the version approved now, shows how they differ, the blockers the approval would meet and every dependent whose standing the
approval changes. Its fingerprint binds all of it; the approval recomputes the same impact inside its own transaction and refuses a difference.

Nothing here writes. Dependents are listed, never edited, and nothing downstream is approved. Bounds are those of D.2R (restore._Acc)."""
import json

from . import validation as v
from .restore import _Acc, _canon, _cover_state, _sha, _split
from .store import Conflict
from .production import shot_digest
from .versions import _lkey, _picture, _reference, _steady, refs_of

DIFF_SHOWN = 50
FP_RE_LEN = 64


def fingerprint_value(body):
    """I5a: an approval made over HTTP carries the fingerprint of the preview the founder confirmed."""
    x = body.get("impact_fingerprint")
    if x is None:
        raise v.ValidationError("preview the approval first: impact_fingerprint is required")
    if not (isinstance(x, str) and len(x) == FP_RE_LEN and all(ch in "0123456789abcdef" for ch in x)):
        raise v.ValidationError("impact_fingerprint must be the 64-character value of an approval preview")
    return x


def revision_query(x):
    """The `revision` query parameter of a preview: a positive integer written in digits (400 otherwise)."""
    if not (isinstance(x, str) and x.isdigit() and len(x) <= 9 and int(x) >= 1):
        raise v.ValidationError("revision must be an integer >= 1")
    return int(x)


def approve_request(body):
    v._check_keys(body, ["revision", "impact_fingerprint"], required=("revision", "impact_fingerprint"))
    return v._int("revision", body["revision"], 1), fingerprint_value(body)


def check_fingerprint(given, computed):
    if given is not None and given != computed["fingerprint"]:
        raise Conflict("what this approval affects changed since the preview (revision, dependents, pins, holds or permissions); nothing was approved. "
                       "Preview the approval again and confirm the new preview")


def _done(kind, artifact, approved_now, differences, blockers, full, extra=None):
    shown, bound = _split(full)
    binding = {"kind": kind, "artifact": artifact, "approved_now": approved_now, "differences": differences, "blockers": blockers, "impact": bound, **(extra or {})}
    return {"kind": kind, "artifact": artifact, "approved_now": approved_now, "differences": differences, "blockers": blockers, "can_approve": not blockers,
            "impact": shown, **(extra or {}), "fingerprint": _sha(binding),
            "note": "Read-only. Approving changes only this record (and supersedes the approved one); dependents are never edited and nothing downstream "
                    "is approved. Their own states show the change afterwards."}


def _permissions(c, b, kind, snap):
    """F4-D.4 I3a: today's permission state of every picture and reference the artifact being approved uses (D.1R availability fields). Shown and
    bound by the fingerprint, so a withdrawal or deletion between the preview and the confirmation refuses the approval (it does not block approval)."""
    pics, links = refs_of(kind, snap)
    return {"pictures": {i: _picture(c, b, i) for i in sorted(set(pics))},
            "references": {k: _reference(c, b, x) for k, x in sorted({_lkey(x): x for x in links}.items())}}


def _sections(A, B):
    """Differences by item id per section (added, removed, changed), counts exact and the first entries shown."""
    out, shown = {}, []
    for name, get in (("scenes", lambda x: x["script"]["scenes"]), ("cards", lambda x: x["storyboard"]["cards"]),
                      ("shots", lambda x: x["shot_list"]["shots"]), ("tasks", lambda x: x["schedule"]["tasks"])):
        a = {i["id"]: _canon(i) for i in get(A)} if A else {}
        b = {i["id"]: _canon(i) for i in get(B)}
        added, removed = [k for k in b if k not in a], [k for k in a if k not in b]
        changed = [k for k in b if k in a and a[k] != b[k]]
        both = [k for k in b if k in a]  # F4-D.4 I1a: order, with the comparison view's semantics (versions.items_diff "moved")
        stay = _steady([k for k in a if k in b], both)
        moved = [k for k in both if k not in stay]
        out[name] = {"added": len(added), "removed": len(removed), "changed": len(changed), "moved": len(moved)}
        for what, ids in (("added", added), ("removed", removed), ("changed", changed), ("moved", moved)):
            for k in ids:
                if len(shown) < DIFF_SHOWN:
                    shown.append({"section": name, "item": k, "difference": what})
    tA, tB = (A or {}).get("treatment"), B["treatment"]
    out["treatment"] = {"changed": sorted(k for k in tB if tA is None or _canon(tA.get(k)) != _canon(tB.get(k)))}
    return {"by_section": out, "shown": shown, "against": "the approved plan" if A else "nothing (no plan is approved)"}


def _refs(c, kind, b, p, ids):
    acc = _Acc("conversation_references", True)
    for r in c.execute("SELECT id, conversation_id, record_id, revision, scope FROM record_refs WHERE brand_id=? AND project_id=? AND kind=?"
                       " AND withdrawn_at IS NULL ORDER BY created_at, id", (b, p, kind)):
        acc.scan()
        if r["record_id"] not in ids:
            continue
        acc.add({"reference": r["id"], "conversation": r["conversation_id"], "address": f"{kind}:{r['record_id']}@{r['revision']}", "scope": r["scope"],
                 "standing_after": ids[r["record_id"]], "state_changes": True,
                 "after": "kept at its pinned revision; its record's standing changes"})
    return acc


# ---------------------------------------------------------------- plans
def plan(planning, c, b, p, pid, revision):
    d = planning._get(c, b, p, pid)
    if d["status"] != "draft":
        raise Conflict(f"this plan is {d['status']}; only a draft is approved")
    if d["revision"] != revision:
        raise Conflict(f"the plan changed since revision {revision} (now {d['revision']}); reload before approving")
    ap = c.execute("SELECT id FROM plans WHERE brand_id=? AND project_id=? AND status='approved'", (b, p)).fetchone()
    A = planning._get(c, b, p, ap["id"]) if ap else None
    artifact = {"address": f"plan:{pid}@{revision}", "number": d["number"], "revision": revision, "status": d["status"],
                "content_digest": _sha({"deliverables": d["deliverables"], "content": d["content"]})}
    approved_now = {"address": f"plan:{A['id']}@{A['revision']}", "number": A["number"], "approved_at": A["approved_at"],
                    "after": "superseded (kept, readable, never edited)"} if A else None
    blockers = []
    stale = planning.staleness(d["sources"], planning._pins(*planning._current(c, b, p)))
    if stale:
        blockers.append({"kind": "stale_sources", "message": "sources changed since this draft was pinned (" + ", ".join(s["source"] for s in stale)
                         + "); review the plan and re-pin its sources before approving"})
    if not d["deliverables"]:
        blockers.append({"kind": "deliverables", "message": "select at least one deliverable before approving"})
    from . import holds
    try:
        holds.check_final(c, b, p, "approving this plan")
    except Conflict as e:
        blockers.append({"kind": "hold", "message": str(e)})
    if A and d["supersedes"] != A["id"]:
        blockers.append({"kind": "supersede_chain", "message": "another plan is approved and this draft does not supersede it"})
    links, foot, asm, props = _Acc("moodboard_links", True), _Acc("footage_links", True), _Acc("assemblies", True), _Acc("pending_proposals", True)
    ids = {pid: "approved"} | ({A["id"]: "superseded"} if A else {})
    for r in c.execute("SELECT id, board_id, board_revision, target_kind, target_id, target_item FROM moodboard_links WHERE brand_id=? AND project_id=?"
                       " AND withdrawn_at IS NULL AND target_kind IN ('treatment_field','card','shot') ORDER BY id", (b, p)):
        links.scan()
        if r["target_id"] in ids:
            links.add({"link": r["id"], "board": r["board_id"], "board_revision": r["board_revision"], "target": f"{r['target_kind']}:{r['target_item']}",
                       "plan": r["target_id"], "plan_after": ids[r["target_id"]], "state_changes": True,
                       "after": "unchanged; it stays linked to the version it names"})
    # footage coverage is measured against the approved plan (Production._ref_plan): it moves from the approved plan (or this draft) to this draft
    before_shots = {x["id"]: x for x in (A or d)["content"]["shot_list"]["shots"]}
    after_shots = {x["id"]: x for x in d["content"]["shot_list"]["shots"]}
    for r in c.execute("SELECT id, plan_id, shot_id, shot_digest FROM footage_links WHERE brand_id=? AND project_id=? AND withdrawn_at IS NULL ORDER BY id", (b, p)):
        foot.scan()
        fb, fa = before_shots.get(r["shot_id"]), after_shots.get(r["shot_id"])
        if (fb and shot_digest(fb)) == (fa and shot_digest(fa)):
            continue
        sb, sa = _cover_state(fb, r["shot_digest"]), _cover_state(fa, r["shot_digest"])
        foot.add({"link": r["id"], "shot": r["shot_id"], "state_before": sb, "state_after": sa, "state_changes": sb != sa})
    if A:
        for r in c.execute("SELECT id, plan_revision FROM production_assemblies WHERE brand_id=? AND project_id=? AND plan_id=? ORDER BY id", (b, p, A["id"])):
            asm.scan()
            asm.add({"assembly": r["id"], "plan_revision": r["plan_revision"], "state_changes": True,
                     "after": "unchanged; it stays built from the plan that becomes superseded"})
    for r in c.execute("SELECT p.id, q.plan_revision FROM proposals p JOIN ai_requests q ON q.id=p.request_id AND q.brand_id=p.brand_id"
                       " WHERE p.brand_id=? AND p.project_id=? AND p.status='proposed' AND q.plan_id=? ORDER BY p.id", (b, p, pid)):
        props.scan()
        props.add({"proposal": r["id"], "plan_revision": r["plan_revision"], "state_changes": True,
                   "after": "its acceptance is refused: an approved plan is locked"})
    full = {"pins": {"sources": d["sources"], "outdated": stale}, "moodboard_links": links, "footage_links": foot, "assemblies": asm,
            "pending_proposals": props, "conversation_references": _refs(c, "plan", b, p, ids)}
    return _done("plan", artifact, approved_now, _sections(A["content"] if A else None, d["content"]), blockers, full,
                 {"permissions_now": _permissions(c, b, "plan", d)})


# ---------------------------------------------------------------- directions
def direction(cons, planning, c, b, p, did, revision):
    d = cons._get(c, b, p, did)
    if d["status"] != "draft":
        raise Conflict(f"this direction is {d['status']}; only a draft is approved")
    if d["revision"] != revision:
        raise Conflict(f"the direction changed since revision {revision} (now {d['revision']}); reload before approving")
    ap = c.execute("SELECT id FROM directions WHERE brand_id=? AND project_id=? AND status='approved'", (b, p)).fetchone()
    A = cons._get(c, b, p, ap["id"]) if ap else None
    artifact = {"address": f"direction:{did}@{revision}", "number": d["number"], "revision": revision, "status": d["status"],
                "content_digest": _sha({"choices": d["choices"], "note": d["note"], "evidence_links": d["evidence_links"]})}
    approved_now = {"address": f"direction:{A['id']}@{A['revision']}", "number": A["number"], "approved_at": A["approved_at"],
                    "after": "superseded (kept, readable, never edited)"} if A else None
    blockers = []
    if A and d["supersedes"] != A["id"]:
        blockers.append({"kind": "supersede_chain", "message": "another direction is approved; this draft does not supersede it"})
    groups = sorted(k for k in d["choices"] if A is None or _canon(A["choices"].get(k)) != _canon(d["choices"].get(k)))
    differences = {"groups_changed": groups, "note_changed": A is None or A["note"] != d["note"],
                   "against": "the approved direction" if A else "nothing (no direction is approved)"}
    plans, links = _Acc("plans_pinned", True), _Acc("moodboard_links", True)
    for r in c.execute("SELECT id FROM plans WHERE brand_id=? AND project_id=? AND status IN ('draft','approved') ORDER BY number", (b, p)):
        plans.scan()
        x = planning._get(c, b, p, r["id"])
        pinned = (x["sources"].get("direction") or {}).get("id")
        if pinned != did:
            plans.add({"plan": x["id"], "number": x["number"], "status": x["status"], "pinned_direction": pinned, "state_changes": True,
                       "after": "outdated: its pinned direction is no longer the approved one; it is never re-pinned by itself"})
    ids = {did: "approved"} | ({A["id"]: "superseded"} if A else {})
    for r in c.execute("SELECT id, board_id, board_revision, target_id FROM moodboard_links WHERE brand_id=? AND project_id=? AND target_kind='direction'"
                       " AND withdrawn_at IS NULL ORDER BY id", (b, p)):
        links.scan()
        if r["target_id"] in ids:
            links.add({"link": r["id"], "board": r["board_id"], "board_revision": r["board_revision"], "direction": r["target_id"],
                       "direction_after": ids[r["target_id"]], "state_changes": True, "after": "unchanged; it stays linked to the version it names"})
    full = {"plans_pinned": plans, "moodboard_links": links, "conversation_references": _refs(c, "direction", b, p, ids)}
    return _done("direction", artifact, approved_now, differences, blockers, full, {"permissions_now": _permissions(c, b, "direction", d)})


# ---------------------------------------------------------------- moodboards
def board(boards, c, b, p, mid, revision):
    r = boards._row(c, b, p, mid)
    approved, state, _ = boards._standing(c, r)
    if revision != r["current_revision"]:
        raise Conflict(f"the board changed since revision {revision} (now {r['current_revision']}); look at it again first")
    rv = boards._revision(c, r["id"], revision)
    artifact = {"address": f"moodboard:{r['id']}@{revision}", "revision": revision, "content_digest": _sha(json.loads(rv["content"]))}
    approved_now = {"address": f"moodboard:{r['id']}@{approved}", "revision": approved, "after": "no longer the approved revision (kept, readable)"} if approved else None
    blockers = []
    if state == "set_aside":
        blockers.append({"kind": "set_aside", "message": "this board is set aside; reopen it first"})
    if approved == revision:
        blockers.append({"kind": "already_approved", "message": f"revision {revision} is already approved"})
    differences = {"from_revision": approved, "to_revision": revision}
    if approved:
        old = {i["id"]: _canon(i) for i in json.loads(boards._revision(c, r["id"], approved)["content"]).get("items", [])}
        new = {i["id"]: _canon(i) for i in json.loads(rv["content"]).get("items", [])}
        differences |= {"items_added": len([k for k in new if k not in old]), "items_removed": len([k for k in old if k not in new]),
                        "items_changed": len([k for k in new if k in old and old[k] != new[k]])}
    links = _Acc("moodboard_links", True)
    for x in c.execute("SELECT id, board_revision, target_kind, target_id, target_item, project_id FROM moodboard_links WHERE brand_id=? AND board_id=?"
                       " AND withdrawn_at IS NULL ORDER BY id", (b, r["id"])):
        links.scan()
        sb, sa = x["board_revision"] == approved, x["board_revision"] == revision
        links.add({"link": x["id"], "board_revision": x["board_revision"], "target": f"{x['target_kind']}:{x['target_id']}" + (f":{x['target_item']}" if x["target_item"] else ""),
                   "links_approved_revision_before": sb, "links_approved_revision_after": sa, "state_changes": sb != sa,
                   "after": "unchanged; it stays linked to the board revision it names"})
    return _done("moodboard", artifact, approved_now, differences, blockers, {"moodboard_links": links},
                 {"permissions_now": _permissions(c, b, "board", json.loads(rv["content"]))})


def preview_read(store, fn, *k):
    """Every preview reads inside one transaction, so its parts are consistent with each other; it never writes."""
    with store._conn() as c:
        c.execute("BEGIN")
        try:
            return fn(c, *k)
        finally:
            c.execute("ROLLBACK")


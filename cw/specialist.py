"""F2-D: responsibility-specific context selection (docs/F2D_ACCEPTANCE.md, rules Y1-Y6). Deterministic; nothing here calls a model.

A specialist is a responsibility-scoped selection of stored records plus an existing output schema (plan proposal ops,
edit_assist ops). This module only selects: every record keeps a ref, every cut is named, and what a responsibility does not
rely on is not sent (named in `left_out`). A record shown is stored, not verified true.
"""
import hashlib
import json
import re

from . import grounding as gr
from . import planning as plan
from . import reasoning as rs

CATS = gr.FACT_CATEGORIES
_CREATIVE = ("offering", "service", "location", "people", "policy", "other")
FACTS_FOR = {  # Y1 (fixed before code)
    "brief": ("offering", "service", "location", "pricing", "policy", "other"),
    "creative_direction": _CREATIVE, "treatment": _CREATIVE,
    "script": ("offering", "service", "people", "pricing", "policy", "other"),
    "storyboard": ("offering", "location", "people"),
    "shot_list": ("offering", "location", "people", "schedule"),
    "schedule": ("location", "people", "schedule"),
    "references": (),
    "footage_capture": ("location", "people", "schedule", "policy"),
    "b_roll_selection": ("offering", "location"),
    "editing": ("offering", "policy"),
    "sound": ("policy",),
    "colour": (),
    "graphics": ("offering", "pricing", "policy"),
    "final_approval": CATS,
}
REFS_FOR = {"treatment", "storyboard", "shot_list", "references", "footage_capture", "b_roll_selection", "editing", "colour"}
MAX_FACTS, MAX_REJECTED, MAX_REFS, REJECTED_TEXT = 12, 10, 3, 160
LABEL = "Stored records selected by fixed rules for this responsibility; not verified by Content Warrior."
AUTHORSHIP_RULE = ("Content marked `by: ai_proposal` (or ai_proposal_edited) came from an accepted AI proposal; unmarked content "
                   "was written by the founder. Founder-written and locked content is user material: keep it unless the "
                   "founder's task asks to change it.")
NOT_KNOWN_RULE = "Not in the founder's records: do not invent these; ask, or label an assumption."


def _canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sha(x):
    return hashlib.sha256(_canon(x).encode()).hexdigest()


def _sections(resp, plan_sections):
    return set(plan_sections) | ({"treatment"} if "treatment" in plan_sections else set())


# ---------------------------------------------------------------- pieces
def facts(c, store, b, resp, task_words):
    cats = FACTS_FOR[resp]
    rows = [f for f in store.list_facts(b, active_only=True, c=c) if f["category"] in cats]
    tw = gr.content_words(task_words or "")
    order = sorted(enumerate(rows), key=lambda x: (-len(tw & gr.content_words(x[1]["subject"] + " " + x[1]["statement"])), -x[0]))
    out = [{"ref": f"fact:{f['id']}", "category": f["category"], "subject": f["subject"], "statement": f["statement"],
            "provenance": f["provenance"]} for _, f in order]
    have = {f["category"] for f in rows}
    not_known = [k for k in cats if k not in have and k != "other"]
    if cats:
        not_known += list(gr.ALWAYS_NOT_RECORDED)
    omitted = []
    if len(out) > MAX_FACTS:
        omitted.append(f"facts: {len(out) - MAX_FACTS} less related workspace fact{'s' if len(out) - MAX_FACTS > 1 else ''} "
                       "left out (see Workspace facts)")
        out = out[:MAX_FACTS]
    return out, not_known, omitted


def _op_target(o):
    if o["op"] == "set_field":
        return "treatment", o["field"]
    return o["section"], o.get("target") or "new"


def _op_text(o):
    if o["op"] == "set_field":
        return o["text"]
    vals = o.get("changes") if o["op"] == "update" else o.get("item") if o["op"] == "add" else {}
    return "; ".join(f"{k}: {x}" for k, x in sorted((vals or {}).items()) if isinstance(x, (str, int, float)) and str(x).strip())


def rejected(c, b, p, sections):
    """Founder-rejected plan proposal ops in these sections, newest first."""
    out, total = [], 0
    for r in c.execute("SELECT r.op, r.proposal_id, p.parsed FROM rejected_ops r JOIN proposals p ON p.id = r.proposal_id"
                       " WHERE r.brand_id=? AND r.project_id=? AND p.brand_id=? AND p.project_id=? ORDER BY r.id DESC",
                       (b, p, b, p)):
        o = next((x for x in json.loads(r["parsed"] or '{"ops":[]}')["ops"] if x["id"] == r["op"]), None)
        if not o:
            continue
        sec, tgt = _op_target(o)
        if sec not in sections:
            continue
        total += 1
        if len(out) < MAX_REJECTED:
            t = _op_text(o)
            out.append({"proposal": r["proposal_id"], "op": o["op"], "section": sec, "target": tgt,
                        "text": t[:REJECTED_TEXT] + ("…" if len(t) > REJECTED_TEXT else "")})
    omitted = [f"rejected: {total - len(out)} older rejected change{'s' if total - len(out) > 1 else ''} left out"] \
        if total > len(out) else []
    return out, omitted


def locks_and_authorship(cur, sections):
    """Locked fields/items and AI-origin content in the plan sections this responsibility relies on."""
    if not cur:
        return [], []
    ct, rev = cur["content"], cur["revision"]
    locks, ai = [], []
    if "treatment" in sections:
        for f, x in sorted(ct["treatment"]["fields"].items()):
            ref = f"plan@r{rev}.treatment:{f}"
            if x.get("locked"):
                locks.append(ref)
            if str(x.get("origin", "founder")).startswith("ai_"):
                ai.append({"ref": ref, "by": x["origin"]})
    for sec in plan.SECTIONS:
        if sec not in sections:
            continue
        top, key = plan.SECTIONS[sec]
        for i in ct[top][key]:
            ref = f"plan@r{rev}.{sec}:{i['id']}"
            if i.get("locked"):
                locks.append(ref)
            if str(i.get("origin", "founder")).startswith("ai_"):
                ai.append({"ref": ref, "by": i["origin"]})
    return locks, ai


def _sentence(text, word):
    for s in re.split(r"(?<=[.!?;])\s+|\n+", text or ""):
        if word in gr.content_words(s) or word in {gr.fold(w) for w in gr.words(s)}:
            return s.strip()[:200]
    return ""


def constraints(brief, sources):
    """Brief constraints plus every exclusion the F2-C rule finds in the founder's words, with where it came from."""
    out = []
    if brief and (brief.get("constraints") or "").strip():
        out.append({"from": f"brief v{brief['version']} constraints", "text": brief["constraints"][:600]})
    seen = set()
    for where, text in sources:
        for h in rs.exclusions_in(text or ""):
            if h in seen:
                continue
            seen.add(h)
            out.append({"from": where, "excluded": h, "in_your_words": _sentence(text, h)})
    return out


def references(c, b, p, n=MAX_REFS):
    """Up to n of this project's references with a completed analysis, newest first: measurements only, never a file name."""
    out = []
    rows = c.execute("SELECT a.id AS asset, j.id AS job FROM assets a JOIN jobs j ON j.asset_id = a.id AND j.brand_id = a.brand_id"
                     " AND j.project_id = a.project_id WHERE a.brand_id=? AND a.project_id=? AND j.state='completed'"
                     " AND j.id = (SELECT j2.id FROM jobs j2 WHERE j2.asset_id = a.id AND j2.state='completed'"
                     " ORDER BY j2.finished_at DESC, j2.id DESC LIMIT 1) ORDER BY j.finished_at DESC, a.id", (b, p)).fetchall()
    for k, r in enumerate(rows[:n], 1):
        meta, pacing = None, None
        for e in c.execute("SELECT type, value FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=?"
                           " AND type IN ('metadata','pacing') ORDER BY id", (r["job"], r["asset"], b, p)):
            val = json.loads(e["value"])
            if e["type"] == "metadata":
                meta = {x: val[x] for x in ("duration_s", "width", "height", "fps") if isinstance(val.get(x), (int, float))}
            else:
                pacing = {x: y for x, y in val.items() if isinstance(y, (int, float))}
        shots = c.execute("SELECT count(*) FROM evidence WHERE job_id=? AND type='shot'", (r["job"],)).fetchone()[0]
        out.append({"label": f"Project reference {k}", "kind": "deterministic measurement (not interpretation)",
                    "metadata": meta, "pacing": pacing, "shots": shots})
    omitted = [f"references: {len(rows) - n} older analysed reference{'s' if len(rows) - n > 1 else ''} left out"] \
        if len(rows) > n else []
    return out, omitted


# ---------------------------------------------------------------- selection
def select(c, store, b, p, resp, *, brief, cur, sources, task_words, scope=None):
    """Y2-Y4: the F2-D sections for one responsibility. `sources`: [(where, founder text)] for constraints and material.
    Returns a dict with refs, `left_out`, `omitted` and the identity of the selected records."""
    from .office import RESP_PLAN
    secs = _sections(resp, RESP_PLAN[resp])
    fx, not_known, om1 = facts(c, store, b, resp, task_words)
    rj, om2 = rejected(c, b, p, secs) if p else ([], [])
    lk, ai = locks_and_authorship(cur, secs)
    refs, om3 = references(c, b, p) if (p and resp in REFS_FOR) else ([], [])
    material = list(dict.fromkeys(rs.user_material_in([t for _, t in sources if t])))
    out = {
        "label": LABEL,
        "facts": fx, "not_known": {"categories": not_known, "rule": NOT_KNOWN_RULE} if not_known else None,
        "rejected": rj, "locks": lk, "authorship": {"ai_proposed": ai, "rule": AUTHORSHIP_RULE},
        "constraints": constraints(brief, sources), "user_material": material, "references": refs,
    }
    if scope:
        out["scope_items"] = [f"{t['section']}:{t.get('id') or t.get('field')}" + (f" ({', '.join(t['fields'])})" if t.get("fields") else "")
                              for t in scope.get("targets", [])]
    left = [f"workspace facts of categories {', '.join(k for k in CATS if k not in FACTS_FOR[resp])} (not relied on by this responsibility)"] \
        if len(FACTS_FOR[resp]) < len(CATS) else []
    if resp not in REFS_FOR:
        left.append("measured references (not relied on by this responsibility)")
    other = [s for s in ("treatment",) + tuple(plan.SECTIONS) if s not in secs]
    if other:
        left.append(f"plan sections {', '.join(other)}: rejected changes and locks there are not sent")
    out["context"] = {"selected_refs": [f["ref"] for f in fx] + lk + [f"rejected:{x['proposal']}/{x['section']}:{x['target']}" for x in rj],
                      "left_out": left}
    out["context"]["identity"] = _sha({k: out[k] for k in ("facts", "not_known", "rejected", "locks", "authorship", "constraints",
                                                         "user_material", "references")})
    return out, om1 + om2 + om3


def creative_for_editing(c, store, b, p, instruction, cap=8 * 1024):
    """Y6: what editing assistance relies on, for one project: approved direction, scene intent, plan locks, editing facts,
    not_known, constraints, user material and approved brand decisions. ≤ cap bytes; every cut named."""
    from .office import Office
    from .planning import Planning
    _, brief, direction = Planning(store)._current(c, b, p)
    cur = Office(store)._current_plan(c, b, p)
    sel, omitted = select(c, store, b, p, "editing", brief=brief, cur=cur, sources=[("your editing instruction", instruction)],
                          task_words=instruction)
    sel.pop("references")  # the editing package already carries the timeline; references stay in the office package
    dirv = None
    if direction:
        vals = plan.source_values(store.get_brand(b), None, direction)
        dirv = {"ref": f"direction:{direction['id']}", "number": direction["number"],
                **{k.split(".", 1)[1]: x["text"][:400] for k, x in sorted(vals.items()) if k.startswith("direction.")}}
    scenes = []
    if cur:
        for k, i in enumerate(cur["content"]["script"]["scenes"], 1):
            scenes.append({"ref": f"plan@r{cur['revision']}.scenes:{i['id']}", "position": k,
                           **{f: (i[f][:400] if isinstance(i.get(f), str) else i.get(f)) for f in ("title", "visual", "voiceover", "duration_s")
                              if i.get(f) not in (None, "", [])},
                           **({"locked": True} if i.get("locked") else {}),
                           **({"by": i["origin"]} if str(i.get("origin", "founder")).startswith("ai_") else {})})
    decisions = [{"ref": f"decision:{r['id']}", "title": r["title"], "decision": r["decision"][:300]} for r in c.execute(
        "SELECT id, title, decision FROM decisions WHERE brand_id=? AND status='approved' ORDER BY approved_at DESC, id LIMIT 5", (b,))]
    out = {"label": sel["label"], "approved_direction": dirv, "plan": {"number": cur["number"], "revision": cur["revision"]} if cur else None,
           "scenes": scenes, "locks": sel["locks"], "authorship_rule": AUTHORSHIP_RULE, "facts": sel["facts"],
           "not_known": sel["not_known"], "constraints": sel["constraints"], "user_material": sel["user_material"],
           "brand_decisions": decisions, "omitted": omitted}
    size = lambda: len(_canon(out).encode())  # noqa: E731
    if size() > cap:
        for s in out["scenes"]:
            for f in ("visual", "voiceover"):
                if isinstance(s.get(f), str) and len(s[f]) > 120:
                    s[f] = s[f][:120] + "…"
        out["omitted"].append("scenes: texts shortened to 120 characters")
    while size() > cap and out["scenes"]:
        n0 = len(out["scenes"])
        cut = max(1, n0 // 4)
        out["scenes"] = out["scenes"][:n0 - cut]
        out["omitted"].append(f"scenes: positions {n0 - cut + 1}–{n0} left out (see the plan)")
    while size() > cap and out["facts"]:
        out["facts"].pop()
        out["omitted"].append("facts: one less related fact left out")
    if size() > cap:
        out["brand_decisions"] = []
        out["omitted"].append("approved brand decisions left out")
    out["identity"] = identity(out)
    return out


def identity(creative):
    return _sha({k: x for k, x in creative.items() if k not in ("identity",)})


def changed_sections(old, new):
    keys = sorted(set(old) | set(new) - {"identity"})
    return [k for k in keys if k != "identity" and _canon(old.get(k)) != _canon(new.get(k))]

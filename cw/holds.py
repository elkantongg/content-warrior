"""F3-C premise holds, founder resolution, taint marks and route gates (docs/F3C_ACCEPTANCE.md P1-P8).

Deterministic code: FIXED RULES, not AI and not understanding. A hold is created by code for every unresolved R4 premise of a
user turn (F2-B `grounding.premises`, unchanged; misses are not held). Only the founder resolves one: confirm and record a
workspace fact, an active workspace fact that matches the premise, use as placeholder, or discard the message. No model
output, later message, timer, retry or import changes a hold. Marks on derived rows follow the root premise's state.
"""
import json

from . import grounding as gr
from . import validation as v
from .store import Conflict, NotFound, new_id, now

UNRESOLVED = "not in records"
REF_TABLES = ("proposals", "plan_item", "work_requests", "office_tasks", "edit_assist_requests")
NOTE = ("Premise hold (fixed rules, not AI): a reply built on a detail your records do not describe stays held until you "
        "confirm and record it, keep it as a placeholder, or discard the reply. Nothing the AI says, no later message and no "
        "time limit lifts a hold.")


def unresolved(prem):
    return [p for p in prem or [] if isinstance(p, dict) and p.get("status") == UNRESOLVED]


# ---------------------------------------------------------------- F3-C.1 provenance at hold creation (Q1-Q3)
CREATIVE_FIELDS = (("script", "scenes", ("title", "voiceover", "on_screen_text", "visual")), ("storyboard", "cards", ("caption",)),
                   ("shot_list", "shots", ("subject", "notes")))
PROVENANCE_NOTE = "founder-entered; not a verified brand fact, not approved for publication"


def founder_fields(c, b, project_id):
    """Q2: normalised text of founder-origin creative fields in this project's draft/approved plans, with refs."""
    out = []
    if not project_id:
        return out
    for r in c.execute("SELECT id, revision, content FROM plans WHERE brand_id=? AND project_id=? AND status IN ('draft','approved')"
                       " ORDER BY number", (b, project_id)):
        ct = json.loads(r["content"])
        base = f"plan:{r['id']}@{r['revision']}"
        for name, f in ((ct.get("treatment") or {}).get("fields") or {}).items():
            if isinstance(f, dict) and f.get("origin", "founder") == "founder":
                out.append((f"{base}/treatment/{name}/text", gr.norm(f.get("text"))))
        for sec, key, fields in CREATIVE_FIELDS:
            for it in (ct.get(sec) or {}).get(key) or []:
                if isinstance(it, dict) and it.get("origin") == "founder":
                    out += [(f"{base}/{sec}/{it.get('id')}/{fl}", gr.norm(it.get(fl))) for fl in fields if isinstance(it.get(fl), str)]
    return [(ref, t) for ref, t in out if t]


def _ref_fields():
    """Q2a: {section word: single-word text fields}, from the plan schema (planning.TREATMENT_FIELDS and CREATIVE_FIELDS)."""
    from .planning import TREATMENT_FIELDS
    out = {sec: tuple(f for f in fields if "_" not in f) for sec, _, fields in CREATIVE_FIELDS if sec != "shot_list"}
    out["treatment"] = tuple(f for f in TREATMENT_FIELDS if "_" not in f)
    return out


def record_reference(c, b, project_id, phrase):
    """Q2a: ref of a recorded founder field named by a two-word `<section> <field>` premise, or None."""
    ws = [gr.fold(w) for w in phrase.split()]
    if not project_id or len(ws) != 2:
        return None
    sec, field = ws
    if field not in {gr.fold(f): f for f in _ref_fields().get(sec, ())}:
        return None
    key = {gr.fold(f): f for f in _ref_fields()[sec]}[field]
    for r in c.execute("SELECT id, revision, content FROM plans WHERE brand_id=? AND project_id=? AND status IN ('draft','approved')"
                       " ORDER BY number", (b, project_id)):
        ct = json.loads(r["content"])
        if sec == "treatment":
            f = ((ct.get("treatment") or {}).get("fields") or {}).get(key)
            found = isinstance(f, dict) and f.get("origin", "founder") == "founder" and gr.norm(f.get("text"))
        else:
            items = (ct.get(sec) or {}).get(dict((s, k) for s, k, _ in CREATIVE_FIELDS)[sec]) or []
            found = any(isinstance(it, dict) and it.get("origin") == "founder" and isinstance(it.get(key), str) and gr.norm(it[key])
                        for it in items)
        if found:
            return f"plan:{r['id']}@{r['revision']}/{sec}/{key}"
    return None


def provenance(c, b, project_id, brand_name, text, prem):
    """Q1-Q3 for one user turn. Returns (held premises in R4 order, provenance entries). Records only: no model output is read."""
    t, fields, held, notes = gr.norm(text), None, [], []
    for p in prem or []:
        if not isinstance(p, dict):
            continue
        if p.get("status") != UNRESOLVED:
            if p.get("status") == "details given by you":
                notes.append({"phrase": p["phrase"], "provenance": "user_stated_details", "scope": "this message only"})
            continue
        if fields is None:
            fields = founder_fields(c, b, project_id)
        spans, ref = gr.premise_spans(text, brand_name, p["phrase"]), None
        for s0, s1 in spans:
            hit = None
            for fref, ft in fields:
                i = t.find(ft)
                while i != -1 and hit is None:
                    if i <= s0 and s1 <= i + len(ft):
                        hit = fref
                    i = t.find(ft, i + 1)
                if hit:
                    break
            if not hit:
                ref = None
                break
            ref = ref or hit
        rref = None if (spans and ref) else record_reference(c, b, project_id, p["phrase"])
        if spans and ref:
            notes.append({"phrase": p["phrase"], "provenance": "founder_creative_material", "ref": ref, "note": PROVENANCE_NOTE})
        elif rref:
            notes.append({"phrase": p["phrase"], "provenance": "founder_record_reference", "ref": rref, "note": PROVENANCE_NOTE})
        else:
            held.append(p)
    return held, notes


def _mods(phrase):
    ws = phrase.split()
    return [gr.fold(w) for w in ws[:-1] if w not in gr.TRIGGER_ADJ]


# ---------------------------------------------------------------- P2 binding (pure)
def bind(prem, con, inherited_held=False):
    """P2 for one reply. `prem`: the turn's unresolved premises (R4 order); `con`: the stored contract record or None;
    `inherited_held`: a held root reaches this reply through history (R1). Mutates `con` (V-D flags, held_deliverable drops).
    Returns the binding, or None when nothing is held."""
    if not prem and not inherited_held:
        return None
    ps = [{"id": f"p{i}", "phrase": p["phrase"], "head": p["head"]} for i, p in enumerate(prem, 1)]
    out = {"premises": ps, "whole_reply": True, "deliverables": [], "flags": []}
    if not (con and con.get("status") == "valid" and con.get("version") == "f3-1" and con.get("deliverables")):
        return out
    if any(f.get("type") == "deliverable_in_reply" for f in con.get("flags") or []):  # F3-D S6: undifferentiated reply
        return out
    out["whole_reply"] = False
    ids = {p["id"] for p in ps}
    for d in con["deliverables"]:
        out["deliverables"].append({"id": d["id"], "title": d["title"], "depends_on": list(d["depends_on"])})
        for x in d["depends_on"]:
            if x not in ids:
                out["flags"].append({"type": "unknown_premise", "deliverable": d["id"], "premise": x})
        ws = set(gr.words(d["text"]))
        for p in ps:
            if p["head"] in ws and p["id"] not in d["depends_on"]:
                out["flags"].append({"type": "premise_undeclared", "deliverable": d["id"], "premise": p["id"]})
    for c in con.get("capabilities") or []:
        if c.get("deliverable") and c.get("status") != "dropped":
            c.update(status="dropped", code="held_deliverable")
            c.pop("needs", None)
            con["flags"].append({"type": "capability_dropped", "text": f"{c['key']}: {c['reason']}"[:200],
                                 "why": "it cites a held deliverable", "code": "held_deliverable"})
    con["specialists"] = [s for s in con.get("specialists") or []
                          if any(c["key"] == "office:" + s["key"] and c.get("status") != "dropped" for c in con.get("capabilities") or [])]
    for f in out["flags"]:
        con["flags"].append({"type": f["type"], "text": f"{f['deliverable']} / {f['premise']}",
                             "why": "deliverable uses a premise it does not declare" if f["type"] == "premise_undeclared"
                             else "depends_on names a premise code did not assign", **f})
    con["flag_count"] = len(con["flags"])
    return out


# ---------------------------------------------------------------- state (read time)
def _facts(c, b):
    return [(dict(r), set(gr.words(r["subject"] + " " + r["statement"]))) for r in c.execute(
        "SELECT id, subject, statement, provenance, created_at FROM workspace_facts WHERE brand_id=? AND status='active'", (b,))]


def _fact_match(row, facts):
    mods = json.loads(row["mods"])
    for f, ws in facts:
        if row["head"] in ws and (not mods or any(m in ws for m in mods)):
            return f
    return None


def _root_state(root, facts):
    """(state, provenance) of a premise: clear | placeholder | held. P3/P4."""
    if root["resolution"] == "confirmed":
        return "clear", {"by": "founder", "how": "confirmed and recorded", "fact_id": root["fact_id"], "at": root["confirmed_at"]}
    f = _fact_match(root, facts)
    if f:
        return "clear", {"by": "founder", "how": "workspace fact", "fact_id": f["id"], "provenance": f["provenance"],
                         "at": f["created_at"]}
    if root["resolution"] == "placeholder":
        return "placeholder", {"by": "founder", "how": "use as placeholder", "at": root["placeholder_at"]}
    return "held", None


class View:
    """All hold rows of one workspace, with effective states (one read, then pure lookups)."""

    def __init__(self, c, b, where="", args=()):
        self.facts = _facts(c, b)
        self.rows = {r["id"]: dict(r) for r in c.execute("SELECT h.*, m.rowid AS mrow FROM premise_holds h JOIN messages m ON"
                                                         " m.id=h.message_id AND m.brand_id=h.brand_id WHERE h.brand_id=?" + where,
                                                         (b, *args))}
        missing = {r["root_id"] for r in self.rows.values() if r["root_id"] and r["root_id"] not in self.rows}
        for rid in missing:
            r = c.execute("SELECT h.*, m.rowid AS mrow FROM premise_holds h JOIN messages m ON m.id=h.message_id AND"
                          " m.brand_id=h.brand_id WHERE h.id=? AND h.brand_id=?", (rid, b)).fetchone()
            if r:
                self.rows[r["id"]] = dict(r)
        self._st = {}

    def root(self, r):
        return self.rows[r["root_id"]] if r["root_id"] else r

    def state(self, hid):
        if hid not in self._st:
            r = self.root(self.rows[hid])
            self._st[hid] = _root_state(r, self.facts)
        return self._st[hid]

    def by_message(self):
        out = {}
        for r in self.rows.values():
            out.setdefault(r["message_id"], []).append(r)
        return out

    def message(self, rows):
        """P4 message state and the premises shown for it."""
        if not rows:
            return None
        prem, seen = [], set()
        for r in sorted(rows, key=lambda x: (x["root_id"] is not None, x["premise_no"], x["created_at"])):
            root = self.root(r)
            if root["id"] in seen:
                continue
            seen.add(root["id"])
            st, how = self.state(r["id"])
            prem.append({"hold_id": root["id"], "id": f"p{root['premise_no']}", "phrase": root["phrase"], "head": root["head"],
                         "state": st, "resolution": how, "inherited": r["root_id"] is not None,
                         "from_message": root["message_id"]})
        disc = next((r["discarded_at"] for r in rows if r["discarded_at"]), None)
        states = {p["state"] for p in prem}
        state = "discarded" if disc else "held" if "held" in states else "placeholder" if "placeholder" in states else "clear"
        return {"state": state, "premises": prem, "discarded_at": disc, "note": NOTE}


def conversation_view(c, b, cid):
    return View(c, b, " AND h.conversation_id=?", (cid,))


def message_states(c, b, cid):
    vw = conversation_view(c, b, cid)
    return {mid: vw.message(rows) for mid, rows in vw.by_message().items()}, vw


def held_messages(c, b, cid):
    st, _ = message_states(c, b, cid)
    return [mid for mid, s in st.items() if s and s["state"] == "held"]


def open_roots(c, b, cid, before_rowid=None):
    """R1/P4: the non-clear root premises of this conversation's non-discarded messages (optionally only messages stored
    before `before_rowid`). Returned as [(root_id, state)] in a stable order."""
    vw = conversation_view(c, b, cid)
    out, seen = [], set()
    for mid, rows in sorted(vw.by_message().items(), key=lambda kv: kv[1][0]["mrow"]):
        if before_rowid is not None and rows[0]["mrow"] >= before_rowid:
            continue
        if any(r["discarded_at"] for r in rows):
            continue
        for r in rows:
            root = vw.root(r)
            st, _ = vw.state(r["id"])
            if st != "clear" and root["id"] not in seen:
                seen.add(root["id"])
                out.append((root["id"], st))
    return out


def refuse_if_held(c, b, cid, what):
    held = held_messages(c, b, cid)
    if held:
        raise Conflict(f"{what} is refused: this conversation has a held reply ({', '.join(held[:3])}) built on details your "
                       "records do not describe. Confirm and record them, keep them as a placeholder, or discard the reply first")


# ---------------------------------------------------------------- P1 creation
def record(c, b, cid, mid, user_mid, prem, inherited=()):
    """Hold rows for one stored assistant message: one per unresolved premise of its user turn, plus one per inherited
    non-clear root (R1 taint). Returns the root ids now attached to the message."""
    ts, roots = now(), []
    for i, p in enumerate(prem, 1):
        # another reply to the same user turn (retry, bridge paste again) shares that turn's root: one resolution covers both
        prev = c.execute("SELECT id FROM premise_holds WHERE brand_id=? AND user_message_id=? AND premise_no=? AND root_id IS NULL",
                         (b, user_mid, i)).fetchone()
        hid = new_id("ph")
        c.execute("INSERT INTO premise_holds (id, brand_id, conversation_id, message_id, user_message_id, premise_no, phrase, head,"
                  " mods, root_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (hid, b, cid, mid, user_mid, i, p["phrase"], p["head"], json.dumps(_mods(p["phrase"])),
                   prev["id"] if prev else None, ts))
        roots.append(prev["id"] if prev else hid)
    for rid, _ in inherited:
        if rid in roots:
            continue
        r = c.execute("SELECT premise_no, phrase, head, mods FROM premise_holds WHERE id=? AND brand_id=?", (rid, b)).fetchone()
        c.execute("INSERT INTO premise_holds (id, brand_id, conversation_id, message_id, user_message_id, premise_no, phrase, head,"
                  " mods, root_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                  (new_id("ph"), b, cid, mid, user_mid, r["premise_no"], r["phrase"], r["head"], r["mods"], rid, ts))
        roots.append(rid)
    return roots


def message_roots(c, b, mid):
    return [r["root_id"] or r["id"] for r in c.execute("SELECT id, root_id FROM premise_holds WHERE message_id=? AND brand_id=?",
                                                        (mid, b))]


# ---------------------------------------------------------------- P4 marks
def mark(c, b, p, ref_table, ref_id, root_ids):
    assert ref_table in REF_TABLES
    for rid in dict.fromkeys(root_ids):
        c.execute("INSERT OR IGNORE INTO premise_marks (id, brand_id, project_id, hold_id, ref_table, ref_id, created_at)"
                  " VALUES (?,?,?,?,?,?,?)", (new_id("pm"), b, p, rid, ref_table, ref_id, now()))


def _mark_rows(c, b, where, args):
    rows = [dict(r) for r in c.execute("SELECT * FROM premise_marks WHERE brand_id=?" + where, (b, *args))]
    if not rows:
        return []
    vw = View(c, b, " AND h.id IN (%s)" % ",".join("?" * len(rows)), [r["hold_id"] for r in rows])
    for r in rows:
        h = vw.rows.get(r["hold_id"])
        st = vw.state(h["id"])[0] if h else "held"
        r["state"] = "clear" if r["cleared_at"] else st
        r["phrase"] = h["phrase"] if h else ""
    return rows


def ref_state(c, b, ref_table, ref_id, p=None):
    """Worst effective state of the marks on one derived row: held > placeholder > None. Also the open marks."""
    rows = [r for r in _mark_rows(c, b, " AND ref_table=? AND ref_id=?" + (" AND project_id=?" if p else ""),
                                  (ref_table, ref_id, *([p] if p else []))) if r["state"] != "clear"]
    st = "held" if any(r["state"] == "held" for r in rows) else "placeholder" if rows else None
    return st, rows


def open_mark_roots(c, b, ref_table, ref_id):
    return [r["hold_id"] for r in ref_state(c, b, ref_table, ref_id)[1]]


def _plan_item_ids(c, b, p):
    ids = set()
    for r in c.execute("SELECT content FROM plans WHERE brand_id=? AND project_id=? AND status IN ('draft','approved')", (b, p)):
        ct = json.loads(r["content"])
        for top, key in (("script", "scenes"), ("storyboard", "cards"), ("shot_list", "shots"), ("schedule", "tasks")):
            ids |= {i["id"] for i in (ct.get(top) or {}).get(key) or []}
        ids |= {"treatment." + f for f in ((ct.get("treatment") or {}).get("fields") or {})}
    return ids


def blocking(c, b, p):
    """R8/R9: the project's uncleared held/placeholder marks on records that can reach final approval or delivery."""
    items = _plan_item_ids(c, b, p)
    out = []
    for r in _mark_rows(c, b, " AND project_id=? AND ref_table IN ('plan_item','office_tasks','edit_assist_requests')", (p,)):
        if r["state"] == "clear":
            continue
        if r["ref_table"] == "plan_item" and r["ref_id"] not in items:
            continue
        if r["ref_table"] == "office_tasks":
            t = c.execute("SELECT status FROM office_tasks WHERE id=? AND brand_id=?", (r["ref_id"], b)).fetchone()
            if not t or t["status"] == "cancelled":
                continue
        out.append(r)
    return out


def check_final(c, b, p, what):
    bl = blocking(c, b, p)
    if bl:
        det = "; ".join(f"{r['ref_table']} {r['ref_id']}: “{r['phrase']}” ({r['state']})" for r in bl[:5])
        raise Conflict(f"{what} is refused: this project still contains unconfirmed details ({det}"
                       f"{'; …' if len(bl) > 5 else ''}). Confirm and record them, or mark each detail confirmed, first")


def unconfirmed_details(c, b, p, plan_content):
    """R7: plan items of this plan that carry an open mark (machine field for exports)."""
    ids = set()
    for top, key in (("script", "scenes"), ("storyboard", "cards"), ("shot_list", "shots"), ("schedule", "tasks")):
        ids |= {i["id"] for i in (plan_content.get(top) or {}).get(key) or []}
    ids |= {"treatment." + f for f in ((plan_content.get("treatment") or {}).get("fields") or {})}
    return [{"item": r["ref_id"], "detail": r["phrase"], "state": r["state"], "mark": r["id"]}
            for r in _mark_rows(c, b, " AND project_id=? AND ref_table='plan_item'", (p,))
            if r["state"] != "clear" and r["ref_id"] in ids]


def project_marks(store, b, p):
    store.get_project(b, p)
    with store._conn() as c:
        return {"marks": _mark_rows(c, b, " AND project_id=?", (p,)), "blocking": [r["id"] for r in blocking(c, b, p)], "note": NOTE}


# ---------------------------------------------------------------- P3 founder actions
def _hold(c, b, hid):
    r = c.execute("SELECT * FROM premise_holds WHERE id=? AND brand_id=?", (hid, b)).fetchone()
    if not r:
        raise NotFound("premise hold")
    r = dict(r)
    if r["root_id"]:
        r = dict(c.execute("SELECT * FROM premise_holds WHERE id=? AND brand_id=?", (r["root_id"], b)).fetchone())
    return r


def resolve(store, b, hid, body):
    store.get_brand(b)
    hid = v.check_id(hid, "ph")
    with store._conn() as c:
        _hold(c, b, hid)  # scope first: another workspace's hold is 404 before the body is validated
    if not isinstance(body, dict):
        raise v.ValidationError("expected an object")
    act = body.get("action")
    if act == "placeholder":
        v._check_keys(body, ["action"], required=("action",))
    elif act == "confirm":
        v._check_keys(body, ["action", "category", "subject", "statement"], required=("action", "category", "subject", "statement"))
        f = v.fact_create({k: body[k] for k in ("category", "subject", "statement")})
    else:
        raise v.ValidationError("action must be confirm or placeholder")
    with store._conn() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            r = _hold(c, b, hid)
            if r["resolution"] == "confirmed":
                raise Conflict("this detail is already confirmed and recorded")
            ts = now()
            if act == "placeholder":
                if r["resolution"] == "placeholder":
                    raise Conflict("this detail is already kept as a placeholder")
                c.execute("UPDATE premise_holds SET resolution='placeholder', placeholder_at=? WHERE id=? AND brand_id=?",
                          (ts, r["id"], b))
            else:
                if r["head"] not in set(gr.words(f["subject"] + " " + f["statement"])):
                    raise v.ValidationError(f"the recorded fact must name “{r['head']}” (the detail being confirmed)")
                n = c.execute("SELECT count(*) FROM workspace_facts WHERE brand_id=? AND status='active'", (b,)).fetchone()[0]
                if n >= store.MAX_ACTIVE_FACTS:
                    raise Conflict(f"this workspace already has {store.MAX_ACTIVE_FACTS} active facts; retire one first")
                fid = new_id("wf")
                c.execute("INSERT INTO workspace_facts (id, brand_id, category, subject, statement, provenance, source_note,"
                          " supersedes, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                          (fid, b, f["category"], f["subject"], f["statement"], "founder_stated",
                           f"confirmed from premise hold {r['id']}", None, ts))
                c.execute("UPDATE premise_holds SET resolution='confirmed', fact_id=?, confirmed_at=? WHERE id=? AND brand_id=?",
                          (fid, ts, r["id"], b))
            c.execute("COMMIT")
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise
        out = dict(c.execute("SELECT * FROM premise_holds WHERE id=?", (r["id"],)).fetchone())
        out["state"] = _root_state(out, _facts(c, b))[0]
    return out


def discard(store, b, cid, mid):
    store.get_brand(b)
    with store._conn() as c:
        c.execute("BEGIN IMMEDIATE")
        try:
            m = c.execute("SELECT role FROM messages WHERE id=? AND conversation_id=? AND brand_id=?", (mid, cid, b)).fetchone()
            if not m:
                raise NotFound("message")
            n = c.execute("SELECT count(*) FROM premise_holds WHERE message_id=? AND brand_id=?", (mid, b)).fetchone()[0]
            if not n:
                raise Conflict("this message is not held; there is nothing to discard")
            if c.execute("SELECT 1 FROM premise_holds WHERE message_id=? AND brand_id=? AND discarded_at IS NOT NULL",
                         (mid, b)).fetchone():
                raise Conflict("this reply is already discarded")
            c.execute("UPDATE premise_holds SET discarded_at=? WHERE message_id=? AND brand_id=?", (now(), mid, b))
            c.execute("COMMIT")
        except BaseException:
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise


def clear_mark(store, b, mid_):
    store.get_brand(b)
    mid_ = v.check_id(mid_, "pm")
    with store._conn() as c:
        r = c.execute("SELECT * FROM premise_marks WHERE id=? AND brand_id=?", (mid_, b)).fetchone()
        if not r:
            raise NotFound("premise mark")
        if r["cleared_at"]:
            raise Conflict("this detail is already marked confirmed")
        c.execute("UPDATE premise_marks SET cleared_at=? WHERE id=? AND brand_id=?", (now(), mid_, b))
        return dict(c.execute("SELECT * FROM premise_marks WHERE id=?", (mid_,)).fetchone())

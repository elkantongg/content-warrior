"""W4-C integrated creative agency (docs/W4C_ACCEPTANCE.md).

A work request is the founder's own words plus the responsibilities the founder chose. Suggestions come from FIXED word rules
on those words: not AI, not understanding, and labelled so. Nothing is created until the founder confirms a choice; confirming
creates ordinary Office tasks through the existing rules (cw/office.py), so delegation, dependencies, handoff and review are
the W2 mechanisms, unchanged. Status is derived from those tasks; nothing advances on its own.
"""
import hashlib
import json
import re

from . import validation as v
from .office import MAX_LIST, MAX_TASKS, RESP_KEYS, RESP_LABEL, Office, _canon, request_key
from .store import Conflict, NotFound, new_id, now

BASIS = ("Suggested by fixed word rules applied to your own words. No AI is involved, and nothing is created until you choose "
         "the responsibilities yourself.")
MAX_TEXT = 2000
LIMIT = 50
ACTIVE = ("open", "in_progress", "handed_off", "changes_requested")
KEYWORD_OFF = ("Not suggested by word rules: the reply to this message carries a checked reading, which governs (F3-D). Its offers "
               "are listed below, not ticked; choose any responsibility yourself.")
AI_BASIS = ("AI suggestion from the reply's structured contract, checked by fixed rules (enum, your exact words, not negated, not "
            "excluded). Not ticked: nothing is created unless you choose it.")
ROUTABLE = [k for k in RESP_KEYS if k != "final_approval"]  # final approval is the founder's alone: never routed

# Fixed cue words (C1). Longer alternatives first so "rough cut" is reported rather than "cut".
CUES = {
    "brief": [r"briefs?", r"objectives?"],
    "creative_direction": [r"creative directions?", r"directions?"],
    "treatment": [r"treatment", r"mood", r"look and feel", r"concept"],
    "script": [r"scripts?", r"voice-over", r"voice over", r"voiceover", r"copy", r"wording"],
    "storyboard": [r"storyboard(?:s|ed)?"],
    "shot_list": [r"shot list", r"shotlist", r"shots", r"framing", r"angles"],
    "schedule": [r"schedule", r"shoot days?", r"call sheet", r"calendar", r"deadlines?"],
    "references": [r"references?", r"inspiration"],
    "footage_capture": [r"filming", r"filmed", r"film", r"capture", r"recording", r"record"],
    "b_roll_selection": [r"b-roll", r"b roll", r"broll", r"cutaways?"],
    "editing": [r"rough cut", r"final cut", r"editing", r"edits", r"edit", r"cut", r"trim", r"assemble", r"assembly"],
    "sound": [r"sound", r"music", r"audio", r"mix", r"sfx"],
    "colour": [r"colou?r grad(?:e|ing)", r"colou?r correction", r"grade", r"grading", r"lut"],
    "graphics": [r"graphics", r"lower thirds?", r"titles", r"motion", r"animated", r"animation", r"captions"],
}
CUE_RX = {k: re.compile(r"\b(?:" + "|".join(pats) + r")\b", re.I) for k, pats in CUES.items()}

# Fixed direct-upstream map (C2/C4). Every upstream comes earlier in RESP_KEYS, so tasks are created upstream-first.
UPSTREAM = {"creative_direction": ("brief",), "treatment": ("brief", "creative_direction"), "script": ("treatment",),
            "storyboard": ("script",), "shot_list": ("script",), "schedule": ("shot_list",),
            "footage_capture": ("shot_list", "schedule"), "b_roll_selection": ("footage_capture",),
            "editing": ("footage_capture",), "sound": ("editing",), "colour": ("editing",), "graphics": ("editing",)}
SATISFIED_BY_AVAILABLE = {"brief", "references", "footage_capture"}


def match(text):
    """The responsibilities whose cue words occur in `text`, in RESP_KEYS order, each with the words found (lower case,
    first occurrence order, no repeats). Deterministic."""
    out = []
    for k in ROUTABLE:
        rx = CUE_RX.get(k)
        if not rx:
            continue
        seen = []
        for m in rx.finditer(text):
            w = m.group(0).lower()
            if w not in seen:
                seen.append(w)
        if seen:
            out.append({"key": k, "label": RESP_LABEL[k], "matched": seen})
    return out


def _text(x):
    t = v._str("text", x, MAX_TEXT)
    if not t:
        raise v.ValidationError("say what you need in your own words")
    return t


def _choice(x):
    if not isinstance(x, list) or not x:
        raise v.ValidationError("choose at least one responsibility")
    if len(set(map(str, x))) != len(x):
        raise v.ValidationError("a responsibility is chosen twice")
    for k in x:
        if k == "final_approval":
            raise v.ValidationError("final approval is yours alone and is never routed")
        if k not in ROUTABLE:
            raise v.ValidationError("unknown responsibility")
    return [k for k in ROUTABLE if k in x]  # canonical order (upstream first)


def _skip(x, chosen):
    """W4-C.1 F3: upstream stages the founder chose not to wait for. Each must be a direct upstream of a chosen responsibility."""
    if x is None:
        return []
    if not isinstance(x, list) or len(set(map(str, x))) != len(x):
        raise v.ValidationError("skip_upstream must list different responsibilities")
    ups = {u for k in chosen for u in UPSTREAM.get(k, ())}
    for u in x:
        if u not in ups:
            raise v.ValidationError("skip_upstream may only name an upstream stage of a chosen responsibility")
    return [k for k in ROUTABLE if k in x]


def _norm(text):
    return " ".join(text.split()).lower()


def _active_ids(c, b, p, resp):
    """Active tasks of one responsibility: up to MAX_LIST ids and how many more exist (never cut silently)."""
    ids = [r[0] for r in c.execute(
        "SELECT id FROM office_tasks WHERE brand_id=? AND project_id=? AND responsibility=? AND status IN (?,?,?,?)"
        " ORDER BY created_at, id LIMIT ?", (b, p, resp, *ACTIVE, MAX_TASKS))]
    return ids[:MAX_LIST], len(ids) - min(len(ids), MAX_LIST), ids


def wiring_notes(chosen, wiring):
    """Plain statements of every stored wiring decision (F3-F5). Deterministic; derived from the immutable request."""
    if not wiring:
        return ["Upstream wiring was not recorded for this request (created before W4-C.1)."] if chosen else []
    out = []
    for k in chosen:
        for u, w in (wiring.get(k) or {}).items():
            a, b_ = RESP_LABEL[k], RESP_LABEL[u]
            d = w["decision"]
            if d == "skipped":
                out.append(f"{a}: not waiting for {b_} (you chose to skip that stage).")
            elif d == "in_request":
                out.append(f"{a}: waits for the {b_} task of this request.")
            elif d == "uses_existing":
                out.append(f"{a}: uses the existing {b_} ({w.get('detail') or 'recorded'}); no dependency added.")
            elif d == "depends":
                out.append(f"{a}: waits for {len(w['tasks'])} active {b_} task(s).")
            elif d == "blocker":
                out.append(f"{a}: blocked until {b_} exists or you provide it (input “{w['input']}”).")
            if w.get("omitted"):
                out.append(f"{a}: {len(w['omitted'])} {b_} task(s) NOT linked (limit {MAX_LIST} dependencies): "
                           + ", ".join(w["omitted"]) + ".")
    return out


def task_scope(c, b, p, rid, tid):
    """W4-C.1 F2: what this task covers within its request, and what it does not. Derived from immutable rows."""
    w = c.execute("SELECT text, suggested, chosen FROM work_requests WHERE id=? AND brand_id=? AND project_id=?", (rid, b, p)).fetchone()
    links = [dict(r) for r in c.execute("SELECT task_id, responsibility FROM work_request_tasks WHERE request_id=? AND brand_id=?"
                                        " AND project_id=? ORDER BY rowid", (rid, b, p))]
    own = next(x["responsibility"] for x in links if x["task_id"] == tid)
    chosen = json.loads(w["chosen"])
    matched = next((m["matched"] for m in match(w["text"]) if m["key"] == own), [])
    others = [{"responsibility": x["responsibility"], "label": RESP_LABEL[x["responsibility"]], "task_id": x["task_id"]}
              for x in links if x["task_id"] != tid]
    not_routed = [{"key": k, "label": RESP_LABEL[k]} for k in json.loads(w["suggested"]) if k not in chosen]
    st = f"This task covers only {RESP_LABEL[own]}."
    if others:
        st += " Other parts of the same request are separate tasks: " + ", ".join(f"{o['label']} ({o['task_id']})" for o in others) + "."
    if not_routed:
        st += " Mentioned in the request but not routed by the founder: " + ", ".join(x["label"] for x in not_routed) + "."
    if others or not_routed:
        st += " Do not perform those parts here."
    st += " The founder's words are context for the whole request; final approval stays with the founder."
    return {"responsibility": own, "label": RESP_LABEL[own], "matched": matched, "other_parts": others,
            "not_routed": not_routed, "statement": st, "basis": "fixed word rules and the founder's own choice; no AI"}


def derive_status(tasks):
    """C7 rules, first that holds. `tasks` are decorated Office tasks (status, blocked)."""
    st = [t["status"] for t in tasks]
    if not st or all(s == "cancelled" for s in st):
        return "cancelled"
    if "handed_off" in st:
        return "waiting_for_you"
    if "changes_requested" in st:
        return "changes_requested"
    if any(t["blocked"] for t in tasks):
        return "blocked"
    if "in_progress" in st:
        return "in_progress"
    if all(s == "approved" for s in st if s != "cancelled"):
        return "done"
    return "open"


class Agency:
    def __init__(self, store):
        self.store = store
        self.office = Office(store)

    # ----- source of the words: free text, or a founder message of a conversation in this workspace (and project)
    def _source(self, c, b, p, body):
        cid = body.get("conversation_id")
        mid = body.get("message_id")
        if mid is not None and cid is None:
            raise v.ValidationError("a message is named together with its conversation")
        if cid is None:
            return _text(body.get("text")), None, None
        cid = v.check_id(cid, "cv")
        conv = c.execute("SELECT project_id FROM conversations WHERE id=? AND brand_id=?", (cid, b)).fetchone()
        if not conv:
            raise NotFound("conversation")
        if conv["project_id"] and conv["project_id"] != p:
            raise v.ValidationError("this conversation belongs to another project")
        if mid is None:
            return _text(body.get("text")), cid, None
        mid = v.check_id(mid, "ms")
        m = c.execute("SELECT role, text FROM messages WHERE id=? AND conversation_id=? AND brand_id=?", (mid, cid, b)).fetchone()
        if not m or m["role"] != "user":
            raise v.ValidationError("the message must be one of your own messages in this conversation")
        if body.get("text") is not None and body["text"] != m["text"]:
            raise v.ValidationError("the text must be the message's own words")
        return _text(m["text"]), cid, mid

    def _upstream_status(self, c, b, p, keys, chosen, items):
        out = []
        for u in [k for k in RESP_KEYS if any(u2 == k for x in keys for u2 in UPSTREAM.get(x, ()))]:
            needed_by = [x for x in keys if u in UPSTREAM.get(x, ())]
            if u in chosen:
                out.append({"key": u, "label": RESP_LABEL[u], "for": needed_by, "status": "in_request", "tasks": [], "more_tasks": 0,
                        "usable": False, "detail": ""})
                continue
            it = items.get(u) or {"states": [], "detail": ""}
            st = set(it["states"])
            tasks, more, _ = _active_ids(c, b, p, u)
            if st & {"approved", "locked"} or (u in SATISFIED_BY_AVAILABLE and "available" in st):
                status = "satisfied"
            elif tasks:
                status = "in_progress"
            else:
                status = "not_started"
            out.append({"key": u, "label": RESP_LABEL[u], "for": needed_by, "status": status, "tasks": tasks, "more_tasks": more,
                        "usable": status == "satisfied" or "available" in st, "detail": it["detail"]})
        return out

    def _items(self, c, b, p):
        pr = self.store.get_project(b, p)
        return {it["key"]: it for it in self.office._state(c, b, p, pr)["items"]}

    def suggest(self, b, p, body):
        """C1/C2/C3: read-only. Stores nothing."""
        self.store.get_project(b, p)
        if not isinstance(body, dict):
            raise v.ValidationError("expected an object")
        v._check_keys(body, ["text", "conversation_id", "message_id", "reply_message_id"])
        with self.store._conn() as c:
            text, cid, mid = self._source(c, b, p, body)
            governed, rid = self._governing_reply(c, b, cid, mid)  # F3-D S8: a valid contract governs; keywords are not used
            rid_eff = body.get("reply_message_id") or (rid if governed else None)
            ai = self._ai_suggested(c, b, cid, mid, rid_eff)
            ai_held = None
            if ai and cid:  # F3-C R4: suggestions from a held reply are not offered
                from . import holds
                hs, _ = holds.message_states(c, b, cid)
                hv = hs.get(rid_eff)
                if hv and hv["state"] in ("held", "discarded"):
                    ai, ai_held = [], {"state": hv["state"], "note": holds.NOTE}
            restricted = []
            if governed:
                sug, keys = [], [x["key"] for x in ai]
            else:  # fallback: fixed word rules, filtered by the founder's explicit restrictions (F3-D S8)
                sug, restricted = self._filtered(c, b, cid, mid, text)
                keys = [s["key"] for s in sug]
            upstream = self._upstream_status(c, b, p, keys, set(keys), self._items(c, b, p))
            existing, more = {}, {}
            for k in keys:
                ids, n, _ = _active_ids(c, b, p, k)
                if ids:
                    existing[k] = ids
                if n:
                    more[k] = n
        return {"text": text, "conversation_id": cid, "message_id": mid, "suggested": sug, "upstream": upstream,
                "existing_active_tasks": existing, "existing_active_more": more,
                "choosable": [{"key": k, "label": RESP_LABEL[k]} for k in ROUTABLE],
                "basis": KEYWORD_OFF if governed else BASIS, "keyword_used": not governed, "restricted": restricted,
                "ai_suggested": ai, "ai_basis": AI_BASIS if ai else None,
                **({"ai_held": ai_held} if ai_held else {})}

    @staticmethod
    def _governing_reply(c, b, cid, mid):
        """(True, reply id) when the assistant reply that answers this founder message carries a valid contract."""
        if not mid:
            return False, None
        u = c.execute("SELECT rowid AS r FROM messages WHERE id=? AND brand_id=?", (mid, b)).fetchone()
        r = c.execute("SELECT id, role, grounding FROM messages WHERE conversation_id=? AND brand_id=? AND rowid > ? ORDER BY rowid LIMIT 1",
                      (cid, b, u["r"])).fetchone()
        if not r or r["role"] != "assistant":
            return False, None
        con = (json.loads(r["grounding"]) if r["grounding"] else {}).get("contract") or {}
        return con.get("status") == "valid" and con.get("actionable") is not False, r["id"]

    @staticmethod
    def _filtered(c, b, cid, mid, text):
        """S8 fallback filter: consultation only -> none; a responsibility whose every matched cue is in a negated clause or
        folds into this conversation's exclusions is removed and listed."""
        from . import grounding as gr
        from . import interaction as ix
        from . import reasoning as rs
        sug = match(text)
        founder = False
        texts = [text]
        if mid:
            g = c.execute("SELECT grounding FROM messages WHERE id=? AND brand_id=?", (mid, b)).fetchone()[0]
            founder = bool((json.loads(g) if g else {}).get("consult_only"))
            u = c.execute("SELECT rowid AS r FROM messages WHERE id=? AND brand_id=?", (mid, b)).fetchone()["r"]
            texts = [r[0] for r in c.execute("SELECT text FROM messages WHERE conversation_id=? AND brand_id=? AND role='user'"
                                             " AND rowid <= ? ORDER BY rowid", (cid, b, u))]
        if founder or ix.consultation_only(text):
            return [], [{"key": s_["key"], "why": "consultation only"} for s_ in sug]
        excl = set()
        for t in texts:
            excl |= set(rs.exclusions_in(t))
        t, spans = ix.negated_spans(text)
        keep, out = [], []
        for s_ in sug:
            occ = [m for m in CUE_RX[s_["key"]].finditer(t)]
            neg = all(any(a <= m.start() < e for a, e in spans) for m in occ)
            ex = any(gr.fold(w) in excl for w in s_["matched"])
            if occ and (neg or ex):
                out.append({"key": s_["key"], "why": "you excluded it" if ex else "negated in your words"})
            else:
                keep.append(s_)
        return keep, out

    @staticmethod
    def _ai_suggested(c, b, cid, mid, rid):
        """F2-C K9: the kept specialist suggestions of the AI reply to the named founder message. Never ticked; confirm is
        unchanged, so nothing is created unless the founder sends the responsibility."""
        if rid is None:
            return []
        if cid is None or mid is None:
            raise v.ValidationError("an AI reply is named together with its conversation and your message")
        rid = v.check_id(rid, "ms")
        r = c.execute("SELECT role, grounding, created_at, rowid FROM messages WHERE id=? AND conversation_id=? AND brand_id=?",
                      (rid, cid, b)).fetchone()
        if not r:
            raise NotFound("message")
        if r["role"] != "assistant":
            raise v.ValidationError("reply_message_id must be an AI reply")
        prev = c.execute("SELECT id FROM messages WHERE conversation_id=? AND brand_id=? AND role='user' AND"
                         " (created_at < ? OR (created_at = ? AND rowid < ?)) ORDER BY created_at DESC, rowid DESC LIMIT 1",
                         (cid, b, r["created_at"], r["created_at"], r["rowid"])).fetchone()
        if not prev or prev["id"] != mid:
            raise v.ValidationError("that AI reply does not answer this message")
        con = (json.loads(r["grounding"]) if r["grounding"] else {}).get("contract") or {}
        if con.get("actionable") is False:  # F2-D Y7: an unbound, unacknowledged bridge note is never routed from
            raise Conflict("that reply is an unverified note (not bound to its package); it cannot be used for routing")
        out, seen = [], set()
        for s_ in con.get("specialists") or []:
            if s_.get("status") == "suggested" and s_.get("key") in ROUTABLE and s_["key"] not in seen:
                seen.add(s_["key"])
                out.append({"key": s_["key"], "label": RESP_LABEL[s_["key"]], "reason": s_.get("reason", ""), "ticked": False,
                            "label_text": "AI suggestion"})
        return out

    def confirm(self, b, p, body):
        """C4/C5 + W4-C.1 F1-F5: one Office task per chosen responsibility, in one transaction, through Office.insert_task.
        A retry key replays; an active task from the same words refuses a duplicate; every wiring decision is stored."""
        self.store.get_project(b, p)
        if not isinstance(body, dict):
            raise v.ValidationError("expected an object")
        v._check_keys(body, ["text", "conversation_id", "message_id", "responsibilities", "request_key", "skip_upstream"],
                      required=("responsibilities",))
        chosen = _choice(body["responsibilities"])
        skipped = _skip(body.get("skip_upstream"), chosen)
        key = request_key(body["request_key"]) if body.get("request_key") is not None else None

        def run(c):
            text, cid, mid = self._source(c, b, p, body)
            roots = []
            if mid:  # F3-C R4: refused while the AI reply to this message is held; placeholders travel as marks
                from . import holds
                hs, vw = holds.message_states(c, b, cid)
                for r in c.execute("SELECT DISTINCT message_id FROM premise_holds WHERE brand_id=? AND user_message_id=?", (b, mid)):
                    hv = hs.get(r["message_id"])
                    if hv and hv["state"] == "held":
                        raise Conflict("the AI reply to this message is held (it depends on details your records do not "
                                       "describe); confirm and record them, keep them as placeholders, or discard the reply first")
                    if hv and hv["state"] == "placeholder":
                        roots += [x["hold_id"] for x in hv["premises"] if x["state"] == "placeholder"]
            dig = hashlib.sha256(_canon({"text": text, "conversation_id": cid, "message_id": mid, "chosen": chosen,
                                         "skipped": skipped}).encode()).hexdigest()
            if key:
                prev = c.execute("SELECT id, request_digest FROM work_requests WHERE brand_id=? AND project_id=? AND request_key=?",
                                 (b, p, key)).fetchone()
                if prev:
                    if prev["request_digest"] != dig:
                        raise Conflict("this request key was already used for a different request")
                    return prev["id"], True
            self._refuse_duplicate(c, b, p, text, cid, mid, chosen)
            items = self._items(c, b, p)
            ups = {u["key"]: u for u in self._upstream_status(c, b, p, chosen, set(chosen), items)}
            made, wiring = {}, {}
            flat = " ".join(text.split())
            for k in chosen:
                deps, inputs, wk = [], [], {}
                for u in UPSTREAM.get(k, ()):
                    us = ups[u]
                    if u in skipped:
                        wk[u] = {"decision": "skipped"}
                    elif u in made:
                        wk[u] = {"decision": "in_request", "tasks": [made[u]]}
                        deps.append(made[u])
                    elif us["usable"]:
                        wk[u] = {"decision": "uses_existing", "detail": us["detail"]}
                    else:
                        _, _, ids = _active_ids(c, b, p, u)
                        if ids:
                            room = max(0, MAX_LIST - len(deps))
                            wk[u] = {"decision": "depends", "tasks": ids[:room], "omitted": ids[room:]}
                            deps += ids[:room]
                        else:
                            if u == "brief":
                                inp = {"kind": "brief"}
                                lbl = "Brief"
                            elif u == "creative_direction":
                                inp = {"kind": "direction"}
                                lbl = "Approved creative direction"
                            else:
                                lbl = f"{RESP_LABEL[u]}: none recorded yet (needed for {RESP_LABEL[k]})"
                                inp = {"kind": "info", "label": lbl}
                            inputs.append(inp)
                            wk[u] = {"decision": "blocker", "input": lbl}
                wiring[k] = wk
                lbl = RESP_LABEL[k]
                room = 160 - len(lbl) - 2
                title = f"{lbl}: {flat if len(flat) <= room else flat[:room - 1].rstrip() + '…'}"
                made[k] = self.office.insert_task(c, b, p, {"responsibility": k, "title": title, "description": text,
                                                            "depends_on": deps, "inputs": inputs, "deliverables": []})
            rid = new_id("wr")
            c.execute("INSERT INTO work_requests (id, brand_id, project_id, conversation_id, message_id, text, suggested, chosen,"
                      " created_at, request_key, request_digest, skipped, wiring) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (rid, b, p, cid, mid, text, json.dumps([s_["key"] for s_ in match(text)]), json.dumps(chosen), now(),
                       key, dig, json.dumps(skipped), json.dumps(wiring)))
            for k, tid in made.items():
                c.execute("INSERT INTO work_request_tasks (request_id, task_id, brand_id, project_id, responsibility)"
                          " VALUES (?,?,?,?,?)", (rid, tid, b, p, k))
            if roots:
                holds.mark(c, b, p, "work_requests", rid, roots)
                for tid in made.values():
                    holds.mark(c, b, p, "office_tasks", tid, roots)
            return rid, False
        rid, replayed = self.office._tx(run)
        out = self.request(b, p, rid)
        if replayed:
            out["replayed"] = True
        return out

    @staticmethod
    def _refuse_duplicate(c, b, p, text, cid, mid, chosen):
        """F1: the same words (the same founder message; or, without one, the same conversation-or-none and the same text after
        whitespace collapse and lower-casing) already routed to a chosen responsibility whose task is still active."""
        q = ("SELECT w.text, l.responsibility, l.task_id FROM work_requests w JOIN work_request_tasks l ON l.request_id=w.id"
             " JOIN office_tasks t ON t.id=l.task_id AND t.brand_id=w.brand_id AND t.project_id=w.project_id"
             f" WHERE w.brand_id=? AND w.project_id=? AND t.status IN (?,?,?,?) AND l.responsibility IN ({','.join('?' * len(chosen))})")
        if mid:
            rows = c.execute(q + " AND w.message_id=? LIMIT ?", (b, p, *ACTIVE, *chosen, mid, MAX_TASKS)).fetchall()
        else:
            rows = [r for r in c.execute(q + " AND w.message_id IS NULL AND w.conversation_id IS ? LIMIT ?",
                                         (b, p, *ACTIVE, *chosen, cid, MAX_TASKS)).fetchall() if _norm(r["text"]) == _norm(text)]
        if rows:
            raise Conflict("already routed and still active: " + ", ".join(f"{RESP_LABEL[r['responsibility']]} ({r['task_id']})"
                                                                          for r in rows)
                           + ". Cancel or finish that task first, or choose other responsibilities.")

    # ----- reading (C6–C8)
    def _request_rows(self, c, b, p, where, args, limit=LIMIT):
        return [dict(r) for r in c.execute(
            "SELECT id, conversation_id, message_id, text, suggested, chosen, skipped, wiring, created_at FROM work_requests"
            f" WHERE brand_id=? AND project_id=? {where} ORDER BY created_at DESC, id DESC LIMIT ?", (b, p, *args, limit))]

    def _compose(self, c, b, p, r, tasks_by_id, items):
        links = [x[0] for x in c.execute("SELECT task_id FROM work_request_tasks WHERE request_id=? AND brand_id=? AND project_id=?"
                                         " ORDER BY rowid", (r["id"], b, p))]
        tasks = [tasks_by_id[t] for t in links if t in tasks_by_id]
        chosen = json.loads(r["chosen"])
        conv = None
        if r["conversation_id"]:
            cv = c.execute("SELECT title FROM conversations WHERE id=? AND brand_id=?", (r["conversation_id"], b)).fetchone()
            conv = {"id": r["conversation_id"], "title": cv["title"] if cv else None, "message_id": r["message_id"]}
        up = [u for u in self._upstream_status(c, b, p, chosen, set(chosen), items) if u["status"] != "in_request"]
        wiring = json.loads(r["wiring"])
        return {"id": r["id"], "text": r["text"], "created_at": r["created_at"], "chosen": chosen,
                "suggested": json.loads(r["suggested"]), "conversation": conv, "status": derive_status(tasks),
                "tasks": [{"id": t["id"], "responsibility": t["responsibility"], "label": t["responsibility_label"],
                           "title": t["title"], "status": t["status"], "blocked": t["blocked"],
                           "blocked_by": t["blocked_by"], "missing": t["missing"], "holder": t["holder"]["assignee_label"],
                           "wiring": wiring.get(t["responsibility"], {})}
                          for t in tasks],
                "skipped": json.loads(r["skipped"]), "notes": wiring_notes(chosen, wiring),
                "upstream": [{"key": u["key"], "label": u["label"], "status": u["status"], "tasks": u["tasks"]} for u in up]}

    def request(self, b, p, rid):
        tasks = {t["id"]: t for t in self.office.list_tasks(b, p)}
        with self.store._conn() as c:
            rows = self._request_rows(c, b, p, "AND id=?", (rid,), 1)
            if not rows:
                raise NotFound("work request")
            return self._compose(c, b, p, rows[0], tasks, self._items(c, b, p))

    def view(self, b, p):
        """C6: involved responsibilities only, pending founder decisions (the state of play's own list), work requests."""
        self.store.get_project(b, p)
        coord = self.office.coordination(b, p)
        state = self.office.state_of_play(b, p)
        tasks = {t["id"]: t for t in self.office.list_tasks(b, p)}
        involved = [r for r in coord["responsibilities"] if r["tasks"] or r["holder"].get("recorded")]
        with self.store._conn() as c:
            total = c.execute("SELECT count(*) FROM work_requests WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
            items = self._items(c, b, p)
            reqs = [self._compose(c, b, p, r, tasks, items) for r in self._request_rows(c, b, p, "", ())]
        return {"involved": involved, "not_involved": len(coord["responsibilities"]) - len(involved),
                "pending": state["pending"], "missing": state["missing"], "requests": reqs,
                "requests_total": total, "truncated": total > len(reqs), "notice": coord["notice"],
                "basis": "Derived from stored records only. Statuses change only when you act on a task. No AI is involved."}

    def for_conversation(self, b, cid):
        """C8: per routed founder message, its work requests and tasks (workspace scope already checked by the caller)."""
        with self.store._conn() as c:
            rows = [dict(r) for r in c.execute(
                "SELECT w.id, w.project_id, w.message_id, w.chosen, w.created_at FROM work_requests w"
                " WHERE w.brand_id=? AND w.conversation_id=? ORDER BY w.created_at, w.id LIMIT ?", (b, cid, LIMIT))]
            for r in rows:
                r["chosen"] = json.loads(r["chosen"])
                r["tasks"] = [dict(t) for t in c.execute(
                    "SELECT t.id, t.responsibility, t.title, t.status FROM work_request_tasks l JOIN office_tasks t"
                    " ON t.id=l.task_id AND t.brand_id=l.brand_id AND t.project_id=l.project_id"
                    " WHERE l.request_id=? AND l.brand_id=? ORDER BY l.rowid", (r["id"], b))]
        return rows

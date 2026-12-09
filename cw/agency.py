"""W4-C integrated creative agency (docs/W4C_ACCEPTANCE.md).

A work request is the founder's own words plus the responsibilities the founder chose. Suggestions come from FIXED word rules
on those words: not AI, not understanding, and labelled so. Nothing is created until the founder confirms a choice; confirming
creates ordinary Office tasks through the existing rules (cw/office.py), so delegation, dependencies, handoff and review are
the W2 mechanisms, unchanged. Status is derived from those tasks; nothing advances on its own.
"""
import json
import re

from . import validation as v
from .office import MAX_LIST, RESP_KEYS, RESP_LABEL, Office
from .store import NotFound, new_id, now

BASIS = ("Suggested by fixed word rules applied to your own words. No AI is involved, and nothing is created until you choose "
         "the responsibilities yourself.")
MAX_TEXT = 2000
LIMIT = 50
ACTIVE = ("open", "in_progress", "handed_off", "changes_requested")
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
                out.append({"key": u, "label": RESP_LABEL[u], "for": needed_by, "status": "in_request", "tasks": [], "detail": ""})
                continue
            it = items.get(u) or {"states": [], "detail": ""}
            st = set(it["states"])
            tasks = [r[0] for r in c.execute(
                "SELECT id FROM office_tasks WHERE brand_id=? AND project_id=? AND responsibility=? AND status IN (?,?,?,?)"
                " ORDER BY created_at, id LIMIT ?", (b, p, u, *ACTIVE, MAX_LIST))]
            if st & {"approved", "locked"} or (u in SATISFIED_BY_AVAILABLE and "available" in st):
                status = "satisfied"
            elif tasks:
                status = "in_progress"
            else:
                status = "not_started"
            out.append({"key": u, "label": RESP_LABEL[u], "for": needed_by, "status": status, "tasks": tasks, "detail": it["detail"]})
        return out

    def _items(self, c, b, p):
        pr = self.store.get_project(b, p)
        return {it["key"]: it for it in self.office._state(c, b, p, pr)["items"]}

    def suggest(self, b, p, body):
        """C1/C2/C3: read-only. Stores nothing."""
        self.store.get_project(b, p)
        if not isinstance(body, dict):
            raise v.ValidationError("expected an object")
        v._check_keys(body, ["text", "conversation_id", "message_id"])
        with self.store._conn() as c:
            text, cid, mid = self._source(c, b, p, body)
            sug = match(text)
            keys = [s["key"] for s in sug]
            upstream = self._upstream_status(c, b, p, keys, set(keys), self._items(c, b, p))
            existing = {}
            for k in keys:
                ids = [r[0] for r in c.execute(
                    "SELECT id FROM office_tasks WHERE brand_id=? AND project_id=? AND responsibility=? AND status IN (?,?,?,?)"
                    " ORDER BY created_at, id LIMIT ?", (b, p, k, *ACTIVE, MAX_LIST))]
                if ids:
                    existing[k] = ids
        return {"text": text, "conversation_id": cid, "message_id": mid, "suggested": sug, "upstream": upstream,
                "existing_active_tasks": existing, "choosable": [{"key": k, "label": RESP_LABEL[k]} for k in ROUTABLE],
                "basis": BASIS}

    def confirm(self, b, p, body):
        """C4/C5: one Office task per chosen responsibility, in one transaction, through Office.insert_task."""
        self.store.get_project(b, p)
        if not isinstance(body, dict):
            raise v.ValidationError("expected an object")
        v._check_keys(body, ["text", "conversation_id", "message_id", "responsibilities"], required=("responsibilities",))
        chosen = _choice(body["responsibilities"])

        def run(c):
            text, cid, mid = self._source(c, b, p, body)
            rid, t = new_id("wr"), now()
            c.execute("INSERT INTO work_requests (id, brand_id, project_id, conversation_id, message_id, text, suggested, chosen,"
                      " created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                      (rid, b, p, cid, mid, text, json.dumps([s["key"] for s in match(text)]), json.dumps(chosen), t))
            made, notes = {}, []
            flat = " ".join(text.split())
            for k in chosen:
                deps = []
                for u in UPSTREAM.get(k, ()):
                    if u in made:
                        deps.append(made[u])
                    else:
                        deps += [r[0] for r in c.execute(
                            "SELECT id FROM office_tasks WHERE brand_id=? AND project_id=? AND responsibility=? AND status IN (?,?,?,?)"
                            " ORDER BY created_at, id LIMIT ?", (b, p, u, *ACTIVE, MAX_LIST + 1))]
                if len(deps) > MAX_LIST:
                    notes.append(f"{RESP_LABEL[k]}: only the first {MAX_LIST} upstream tasks were linked")
                    deps = deps[:MAX_LIST]
                lbl = RESP_LABEL[k]
                room = 160 - len(lbl) - 2
                title = f"{lbl}: {flat if len(flat) <= room else flat[:room - 1].rstrip() + '…'}"
                tid = self.office.insert_task(c, b, p, {"responsibility": k, "title": title, "description": text,
                                                         "depends_on": deps, "inputs": [], "deliverables": []})
                made[k] = tid
            for k, tid in made.items():
                c.execute("INSERT INTO work_request_tasks (request_id, task_id, brand_id, project_id, responsibility)"
                          " VALUES (?,?,?,?,?)", (rid, tid, b, p, k))
            return rid, notes
        rid, notes = self.office._tx(run)
        out = self.request(b, p, rid)
        out["notes"] = notes
        return out

    # ----- reading (C6–C8)
    def _request_rows(self, c, b, p, where, args, limit=LIMIT):
        return [dict(r) for r in c.execute(
            "SELECT id, conversation_id, message_id, text, suggested, chosen, created_at FROM work_requests"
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
        return {"id": r["id"], "text": r["text"], "created_at": r["created_at"], "chosen": chosen,
                "suggested": json.loads(r["suggested"]), "conversation": conv, "status": derive_status(tasks),
                "tasks": [{"id": t["id"], "responsibility": t["responsibility"], "label": t["responsibility_label"],
                           "title": t["title"], "status": t["status"], "blocked": t["blocked"],
                           "blocked_by": t["blocked_by"], "missing": t["missing"], "holder": t["holder"]["assignee_label"]}
                          for t in tasks],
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

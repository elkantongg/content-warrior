"""F4-D.3 inline conversational editing support (docs/F4D3_ACCEPTANCE.md §2): where a revision was made (`made_in`), the scope a save is allowed to
change, and conversation references pinned to a plan or direction revision (`record_refs`).

Nothing here calls a model or writes a message. A reference is written only by an explicit founder request, never changed except by being withdrawn
once, and read against the exact revision it names: newer content is reported, never substituted. Workspace and project come first on every path."""
import copy
import hashlib
import json
import re

from . import validation as v
from .planning import ITEM_RE, SECTIONS, TREATMENT_FIELDS
from .store import Conflict, NotFound, new_id, now
from .versions import Versions, _decorate

MAX_ACTIVE = 20            # active references per conversation (RR-f)
SAVED_HERE_MAX = 200       # "saved here" rows read per conversation and kind
PLAN_SECTIONS = tuple(SECTIONS) + ("treatment",)
GROUPS = ("typography", "colour", "composition", "rhythm", "transitions", "atmosphere", "note", "evidence_links")
CHOICE_GROUPS = GROUPS[:6]
CV_RE = re.compile(r"^cv_[0-9a-f]{16}$")
SECTION_TEXT = {"scenes": "script scenes", "cards": "storyboard cards", "shots": "shot list", "tasks": "schedule tasks", "treatment": "treatment"}
ITEM_TEXT = {"sc": "scene", "sb": "card", "sh": "shot", "tk": "task"}


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def digest(x):
    return hashlib.sha256(canon(x).encode()).hexdigest()


# ---------------------------------------------------------------- made_in (R3, MI-a)
def made_in_value(body):
    """The claimed origin of a save: None (not stated), 'page' or a conversation id (checked against the record's scope by `check_made_in`)."""
    x = body.get("made_in")
    if x is None:
        return None
    if x == "page":
        return "page"
    if isinstance(x, str) and CV_RE.match(x):
        return x
    raise v.ValidationError('made_in must be "page" or a conversation id')


def check_made_in(c, b, p, value, board=False):
    """A conversation id is trusted only when that conversation exists in this workspace and, for plans and directions, this project; for a board of a
    project, that project; for a workspace board, any conversation of the workspace. Otherwise 404, as for any address of another scope."""
    if value in (None, "page"):
        return value
    r = c.execute("SELECT project_id FROM conversations WHERE id=? AND brand_id=?", (value, b)).fetchone()
    if not r or (not board and r["project_id"] != p) or (board and p is not None and r["project_id"] != p):
        raise NotFound("conversation")
    return value


# ---------------------------------------------------------------- editing scope (SC1-SC5)
IN_SCOPE = "\u0000in scope"


def plan_scope(x):
    """None (whole), or a normalised plan scope: {section} | {section, item} | {field}."""
    if x is None:
        return None
    if not isinstance(x, dict) or not x or set(x) - {"section", "item", "field"}:
        raise v.ValidationError("scope must be an object with section, item or field")
    if "field" in x:
        if set(x) != {"field"} or x["field"] not in TREATMENT_FIELDS:
            raise v.ValidationError("scope.field must be a treatment field, alone")
        return {"field": x["field"]}
    if x.get("section") not in PLAN_SECTIONS:
        raise v.ValidationError("scope.section must be one of " + ", ".join(PLAN_SECTIONS))
    if "item" in x:
        if x["section"] == "treatment" or not isinstance(x["item"], str) or not ITEM_RE.match(x["item"]) \
                or x["item"][:2] != {"scenes": "sc", "cards": "sb", "shots": "sh", "tasks": "tk"}[x["section"]]:
            raise v.ValidationError("scope.item must be an item id of that section")
        return {"section": x["section"], "item": x["item"]}
    return {"section": x["section"]}


def direction_scope(x):
    if x is None:
        return None
    if not isinstance(x, dict) or set(x) != {"group"} or x["group"] not in GROUPS:
        raise v.ValidationError("scope must be {\"group\": one of " + ", ".join(GROUPS) + "}")
    return {"group": x["group"]}


def scope_label(kind, scope):
    if not scope:
        return "whole " + kind
    if "group" in scope:
        return "group " + scope["group"].replace("_", " ")
    if "field" in scope:
        return "treatment field " + scope["field"].replace("_", " ")
    if "item" in scope:
        return f"{ITEM_TEXT[scope['item'][:2]]} {scope['item']}"
    return SECTION_TEXT[scope["section"]]


def first_diff(a, b, at=""):
    """The first path at which two JSON values differ, or None."""
    if type(a) is not type(b):
        return at or "/"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{at}/{k}"
            d = first_diff(a[k], b[k], f"{at}/{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{at}/{i}")
            if d:
                return d
        return f"{at}/{min(len(a), len(b))}" if len(a) != len(b) else None
    return None if a == b else (at or "/")


def _mask_plan(deliv, ct, scope, new):
    x = {"deliverables": copy.deepcopy(deliv), "content": copy.deepcopy(ct)}
    c = x["content"]
    if "field" in scope:
        c["treatment"]["fields"][scope["field"]] = IN_SCOPE
    elif scope["section"] == "treatment":
        c["treatment"] = IN_SCOPE
    else:
        top, key = SECTIONS[scope["section"]]
        if "item" in scope:
            ids = [i["id"] for i in c[top][key]]
            if scope["item"] in ids:
                c[top][key][ids.index(scope["item"])] = IN_SCOPE
            elif not new:
                raise Conflict(f"{scope['item']} is not in this revision of the plan; reload")
        else:
            c[top][key] = IN_SCOPE
    return x


def plan_outside(base_deliv, base_ct, deliv, ct, scope):
    """SC1: the stored result may differ from its base only inside the scope. Returns nothing; refuses (409) naming the first other difference."""
    if scope is None:
        return
    a, b = _mask_plan(base_deliv, base_ct, scope, False), _mask_plan(deliv, ct, scope, True)
    d = first_diff(a, b)
    if d:
        raise Conflict(f"outside the editing scope ({scope_label('plan', scope)}): {d} differs from the revision it was made on; nothing was saved")


def choice_links(ch, g):
    """Evidence links that live inside one direction choice group (they follow that group)."""
    if g == "composition":
        out = [ch["composition"].get("frame")]
    elif g == "rhythm":
        out = [ch["rhythm"].get("reference")]
    elif g == "atmosphere":
        out = list(ch["atmosphere"].get("frames") or [])
    elif g == "colour":
        out = [s.get("link") for s in (ch["colour"].get("sources") or {}).values()]
    else:
        out = []
    return {(x["asset_id"], x["job_id"], x["ref"]) for x in out if x}


def direction_outside(base, ch, note, links, scope):
    if scope is None:
        return
    g = scope["group"]
    a = {"choices": {k: base["choices"][k] for k in CHOICE_GROUPS if k != g}, "note": None if g == "note" else base["note"]}
    b = {"choices": {k: ch[k] for k in CHOICE_GROUPS if k != g}, "note": None if g == "note" else note}
    if g != "evidence_links":
        own = choice_links(base["choices"], g) | choice_links(ch, g) if g in CHOICE_GROUPS else set()
        key = lambda x: (x["asset_id"], x["job_id"], x["ref"])  # noqa: E731
        a["links"] = [x for x in base["evidence_links"] if key(x) not in own]
        b["links"] = [x for x in links if key(x) not in own]
    d = first_diff(a, b)
    if d:
        raise Conflict(f"outside the editing scope ({scope_label('direction', scope)}): {d} differs from the revision it was made on; nothing was saved")


# ---------------------------------------------------------------- pinned parts
def ref_scope(kind, s):
    """'' | 'section:<s>' | 'item:<id>' | 'field:<f>' (plans) | 'group:<g>' (directions); returned with its parsed form."""
    s = s or ""
    if not isinstance(s, str):
        raise v.ValidationError("scope must be text")
    if s == "":
        return "", None
    k, _, val = s.partition(":")
    if kind == "plan":
        if k == "section":
            return s, plan_scope({"section": val})
        if k == "field":
            return s, plan_scope({"field": val})
        if k == "item":
            sec = {"sc": "scenes", "sb": "cards", "sh": "shots", "tk": "tasks"}.get(val[:2])
            if not sec:
                raise v.ValidationError("scope item must be an item id")
            return s, plan_scope({"section": sec, "item": val})
    elif k == "group":
        return s, direction_scope({"group": val})
    raise v.ValidationError("scope must be '', section:, item:, field: (plans) or group: (directions)")


def part(kind, snap, scope):
    """The pinned part of a snapshot, or None when the scope names something the snapshot lacks."""
    if kind == "plan":
        if not scope:
            return {"deliverables": snap["deliverables"], "content": snap["content"]}
        ct = snap["content"]
        if "field" in scope:
            return ct["treatment"]["fields"].get(scope["field"])
        if scope["section"] == "treatment":
            return ct["treatment"]
        top, key = SECTIONS[scope["section"]]
        if "item" in scope:
            return next((x for x in ct[top][key] if x["id"] == scope["item"]), None)
        return ct[top][key]
    if not scope:
        return {"choices": snap["choices"], "note": snap["note"], "evidence_links": snap["evidence_links"]}
    g = scope["group"]
    return snap["note"] if g == "note" else snap["evidence_links"] if g == "evidence_links" else snap["choices"].get(g)


TABLE = {"plan": ("plans", "pl"), "direction": ("directions", "cd")}


def _record(c, kind, b, p, rid):
    t, pre = TABLE[kind]
    rid = v.check_id(rid, pre)
    r = c.execute(f"SELECT * FROM {t} WHERE id=? AND brand_id=? AND project_id=?", (rid, b, p)).fetchone()
    if not r:
        raise NotFound(kind)
    return dict(r)


def _latest(kind, rec):
    if kind == "plan":
        return {"deliverables": json.loads(rec["deliverables"]), "content": json.loads(rec["content"]), "sources": json.loads(rec["sources"])}
    return {"choices": json.loads(rec["choices"]), "note": rec["note"], "evidence_links": json.loads(rec["evidence_links"])}


def _pointers(c, kind, b, p):
    t, _ = TABLE[kind]
    out = {"current_work": None, "approved": None}
    for r in c.execute(f"SELECT id, status, revision FROM {t} WHERE brand_id=? AND project_id=? AND status IN ('draft', 'approved')", (b, p)):
        out["current_work" if r["status"] == "draft" else "approved"] = f"{kind}:{r['id']}@{r['revision']}"
    return out


class RecordRefs:
    def __init__(self, store):
        self.store = store
        self.V = Versions(store)

    # ---- scope
    def _conv(self, c, b, cid):
        r = c.execute("SELECT * FROM conversations WHERE id=? AND brand_id=?", (v.check_id(cid, "cv"), b)).fetchone()
        if not r:
            raise NotFound("conversation")
        return dict(r)

    def _project_conv(self, c, b, cid):
        conv = self._conv(c, b, cid)
        if not conv["project_id"]:
            raise Conflict("this conversation has no project; plans and directions are referred to from a project conversation")
        return conv

    def _tx(self, fn):
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                out = fn(c)
                c.execute("COMMIT")
                return out
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    def _read(self, fn):
        with self.store._conn() as c:
            c.execute("BEGIN")
            try:
                return fn(c)
            finally:
                c.execute("ROLLBACK")

    # ---- writing
    def _pin(self, c, b, p, kind, rec, revision, sraw, scope):
        n = rec["revision"] if revision is None else v._int("revision", revision, 1)
        entry, snap, _ = self.V._chain_resolve(c, kind, b, p, rec["id"], ("revision", n))
        if entry["inconsistent"]:
            raise Conflict(f"{entry['address']} is inconsistent in the history; it cannot be pinned")
        x = part(kind, snap, scope)
        if x is None:
            raise Conflict(f"{scope_label(kind, scope)} is not in {entry['address']}")
        label = f"{'Plan' if kind == 'plan' else 'Direction'} {rec['number']}, revision {n}" + (f" · {scope_label(kind, scope)}" if scope else "")
        return n, digest(x), label

    def create(self, b, cid, body):
        v._check_keys(body, ["kind", "record", "revision", "scope"], required=("kind", "record"))
        kind = body["kind"]
        if kind not in TABLE:
            raise v.ValidationError("kind must be plan or direction")
        sraw, scope = ref_scope(kind, body.get("scope"))

        def run(c):
            conv = self._project_conv(c, b, cid)
            p = conv["project_id"]
            rec = _record(c, kind, b, p, body["record"])
            if c.execute("SELECT COUNT(*) FROM record_refs WHERE conversation_id=? AND withdrawn_at IS NULL", (conv["id"],)).fetchone()[0] >= MAX_ACTIVE:
                raise Conflict(f"this conversation already refers to {MAX_ACTIVE} records; stop referring to one first")
            if c.execute("SELECT 1 FROM record_refs WHERE conversation_id=? AND kind=? AND record_id=? AND scope=? AND withdrawn_at IS NULL",
                         (conv["id"], kind, rec["id"], sraw)).fetchone():
                raise Conflict("this conversation already refers to that part of this record; renew it instead")
            n, dg, label = self._pin(c, b, p, kind, rec, body.get("revision"), sraw, scope)
            rid = new_id("rr")
            c.execute("INSERT INTO record_refs (id, brand_id, project_id, conversation_id, kind, record_id, revision, scope, digest, label, created_at)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?)", (rid, b, p, conv["id"], kind, rec["id"], n, sraw, dg, label, now()))
            return rid
        return self.get(b, cid, self._tx(run))

    def _row(self, c, b, cid, rid):
        r = c.execute("SELECT * FROM record_refs WHERE id=? AND brand_id=? AND conversation_id=?", (v.check_id(rid, "rr"), b, cid)).fetchone()
        if not r:
            raise NotFound("record reference")
        return dict(r)

    def renew(self, b, cid, rid, body):
        """RR-c: the old reference is withdrawn ('renewed') and a new one names a later revision (or record) of the same kind and project."""
        v._check_keys(body, ["record", "revision"])

        def run(c):
            conv = self._project_conv(c, b, cid)
            old = self._row(c, b, conv["id"], rid)
            if old["withdrawn_at"]:
                raise Conflict("this reference was withdrawn; refer to the record anew instead")
            p, kind = conv["project_id"], old["kind"]
            rec = _record(c, kind, b, p, body.get("record") or old["record_id"])
            _, scope = ref_scope(kind, old["scope"])
            n, dg, label = self._pin(c, b, p, kind, rec, body.get("revision"), old["scope"], scope)
            if rec["id"] == old["record_id"] and n == old["revision"]:
                raise Conflict("the reference already names this revision")
            ts = now()
            c.execute("UPDATE record_refs SET withdrawn_at=?, withdraw_reason=? WHERE id=?", (ts, f"renewed at {kind}:{rec['id']}@{n}", old["id"]))
            new = new_id("rr")
            c.execute("INSERT INTO record_refs (id, brand_id, project_id, conversation_id, kind, record_id, revision, scope, digest, label, renews, created_at)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (new, b, p, conv["id"], kind, rec["id"], n, old["scope"], dg, label, old["id"], ts))
            return new
        return self.get(b, cid, self._tx(run))

    def withdraw(self, b, cid, rid, body):
        v._check_keys(body or {}, ["reason"])
        reason = v._str("reason", (body or {}).get("reason"), 300) or "no longer referred to"

        def run(c):
            conv = self._project_conv(c, b, cid)
            r = self._row(c, b, conv["id"], rid)
            if r["withdrawn_at"]:
                raise Conflict("this reference was already withdrawn")
            c.execute("UPDATE record_refs SET withdrawn_at=?, withdraw_reason=? WHERE id=?", (now(), reason, r["id"]))
            return r["id"]
        return self.get(b, cid, self._tx(run))

    # ---- reading
    def _view(self, c, b, r, pointers, with_part=False):
        kind, p = r["kind"], r["project_id"]
        _, scope = ref_scope(kind, r["scope"])
        rec = _record(c, kind, b, p, r["record_id"])
        entry, snap, _ = self.V._chain_resolve(c, kind, b, p, rec["id"], ("revision", r["revision"]))
        pinned = part(kind, snap, scope)
        ok = pinned is not None and digest(pinned) == r["digest"] and not entry["inconsistent"]
        latest = part(kind, _latest(kind, rec), scope)
        states = []
        if r["withdrawn_at"]:
            states.append("withdrawn")
        if not ok:
            states.append("inconsistent")
        if rec["status"] == "discarded" or latest is None:
            states.append("gone")
        elif rec["status"] == "superseded":
            states.append("superseded")
        if latest is not None and rec["status"] != "discarded" and digest(latest) != r["digest"]:
            states.append("changed_since")
        if not states:
            states.append("current")
        own = f"{kind}:{rec['id']}@{rec['revision']}"
        top = c.execute(f"SELECT MAX(number) FROM {TABLE[kind][0]} WHERE brand_id=? AND project_id=? AND status IN ('draft', 'approved')", (b, p)).fetchone()[0]
        newer = rec["revision"] > r["revision"] or (top or 0) > rec["number"]
        out = {"id": r["id"], "conversation_id": r["conversation_id"], "project_id": p, "kind": kind, "record": {"id": rec["id"], "number": rec["number"], "status_now": rec["status"],
               "revision_now": rec["revision"], "latest": own}, "address": f"{kind}:{rec['id']}@{r['revision']}", "scope": r["scope"],
               "scope_label": scope_label(kind, scope), "label": r["label"], "digest": r["digest"], "digest_verified": ok, "states": states,
               "newer_exists": newer, "current_work": pointers[kind]["current_work"], "approved": pointers[kind]["approved"],
               "created_at": r["created_at"], "created_by": r["created_by"], "renews": r["renews"], "withdrawn_at": r["withdrawn_at"],
               "withdraw_reason": r["withdraw_reason"]}
        if with_part:
            dec = _decorate(c, b, kind, snap)
            text = canon(pinned)
            out["pinned"] = pinned
            out["permissions_now"] = {"pictures": {k: x for k, x in dec["pictures"].items() if k in text},
                                      "references": {k: x for k, x in dec["references"].items() if all(s in text for s in k.split("/"))}}
        return out

    def _ptrs(self, c, b, p):
        return {k: _pointers(c, k, b, p) for k in TABLE}

    def get(self, b, cid, rid):
        def run(c):
            conv = self._project_conv(c, b, cid)
            return self._view(c, b, self._row(c, b, conv["id"], rid), self._ptrs(c, b, conv["project_id"]), True)
        return self._read(run)

    def list(self, b, cid):
        """Every reference of the conversation (withdrawn ones too, as its history) and the revisions saved from it."""
        def run(c):
            conv = self._conv(c, b, cid)
            if not conv["project_id"]:
                return {"refs": [], "saved_here": self._saved_here(c, b, conv), "max_active": MAX_ACTIVE}
            ptrs = self._ptrs(c, b, conv["project_id"])
            rows = c.execute("SELECT * FROM record_refs WHERE conversation_id=? AND brand_id=? ORDER BY created_at, rowid", (conv["id"], b)).fetchall()
            return {"refs": [self._view(c, b, dict(r), ptrs) for r in rows], "saved_here": self._saved_here(c, b, conv), "max_active": MAX_ACTIVE}
        return self._read(run)

    @staticmethod
    def _saved_here(c, b, conv):
        """MI-c: revision rows whose made_in names this conversation (plans and directions of its project; boards of the workspace)."""
        out = []
        cid = conv["id"]
        for kind, sql in (("plan", "SELECT r.plan_id AS rid, r.revision, r.action, r.created_at, p.number FROM plan_revisions r JOIN plans p ON p.id=r.plan_id"
                                   " WHERE r.made_in=? AND r.brand_id=? ORDER BY r.id DESC LIMIT ?"),
                          ("direction", "SELECT r.direction_id AS rid, r.revision, r.action, r.created_at, d.number FROM direction_revisions r JOIN directions d"
                                        " ON d.id=r.direction_id WHERE r.made_in=? AND r.brand_id=? ORDER BY r.id DESC LIMIT ?"),
                          ("board", "SELECT r.board_id AS rid, r.revision, r.action, r.created_at, NULL AS number FROM moodboard_revisions r"
                                    " WHERE r.made_in=? AND r.brand_id=? ORDER BY r.id DESC LIMIT ?")):
            for r in c.execute(sql, (cid, b, SAVED_HERE_MAX)):
                out.append({"kind": kind, "record": r["rid"], "number": r["number"], "revision": r["revision"], "action": r["action"],
                            "address": f"{kind}:{r['rid']}@{r['revision']}", "created_at": r["created_at"]})
        out.sort(key=lambda x: x["created_at"])
        return out

    def context(self, c, b, conv):
        """The deterministic pinned-record context of one conversation (§2 Context): exact pinned parts, verified digests, states and current pointers.
        Not part of any model payload (frozen contracts); see Conversations.pinned_records."""
        if not conv["project_id"]:
            return {"references": [], "sent_to_ai": False}
        ptrs = self._ptrs(c, b, conv["project_id"])
        rows = c.execute("SELECT * FROM record_refs WHERE conversation_id=? AND brand_id=? AND withdrawn_at IS NULL ORDER BY created_at, rowid LIMIT ?",
                         (conv["id"], b, MAX_ACTIVE)).fetchall()
        refs = []
        for r in rows:
            x = self._view(c, b, dict(r), ptrs, True)
            refs.append({k: x[k] for k in ("id", "kind", "address", "scope", "label", "pinned", "digest", "digest_verified", "states", "newer_exists",
                                           "current_work", "approved", "permissions_now")}
                        | {"reading": "historical pinned content; newer content exists and is not substituted" if x["newer_exists"] or "changed_since" in x["states"]
                           else "pinned content; no newer content"})
        return {"references": refs, "sent_to_ai": False,
                "note": "Read from the exact pinned revisions. Not sent to any AI: the frozen contracts (f2c-1, f3-1, package formats) do not carry it."}

    def pinned_context(self, b, cid):
        def run(c):
            return self.context(c, b, self._conv(c, b, cid))
        return self._read(run)

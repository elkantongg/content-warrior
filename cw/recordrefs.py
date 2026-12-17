"""F4-D.3 inline conversational editing support (docs/F4D3_ACCEPTANCE.md §2): where a revision was made (`made_in`), the scope a save is allowed to
change, and conversation references pinned to a plan or direction revision (`record_refs`).

Nothing here calls a model or writes a message. A reference is written only by an explicit founder request, never changed except by being withdrawn
once, and read against the exact revision it names: newer content is reported, never substituted. Workspace and project come first on every path."""
import base64
import copy
import hashlib
import hmac
import json
import re
import secrets

from . import validation as v
from .planning import ITEM_RE, SECTIONS, TREATMENT_FIELDS
from .store import Conflict, NotFound, new_id, now
from .consultation import links_in
from .versions import Versions, _lkey, _picture, _reference, refs_of

MAX_ACTIVE = 20            # active references per conversation (RR-f)
HISTORY_PAGE, HISTORY_MAX = 20, 50    # withdrawn or renewed references per page (F4-D.3R H-b)
SAVED_PAGE, SAVED_MAX = 50, 100       # "saved here" entries per page, across plans, directions and boards
CONTEXT_BUDGET = 64 * 1024            # bytes of canonical JSON per returned pinned content (K-c)
NARROWER_MAX = 250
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


# ---------------------------------------------------------------- editing grants (F4-D.3R G-a..G-f)
_KEY = secrets.token_bytes(32)  # made when the process starts, never stored or sent: a restart invalidates every grant (the editor keeps its text)


def scope_text(kind, scope):
    """A normalised scope as the reference form ('' | section: | item: | field: | group:)."""
    if not scope:
        return ""
    if "group" in scope:
        return "group:" + scope["group"]
    if "field" in scope:
        return "field:" + scope["field"]
    if "item" in scope:
        return "item:" + scope["item"]
    return "section:" + scope["section"]


def grant_make(b, p, cv, kind, rid, scope_s, revision):
    payload = base64.urlsafe_b64encode(canon({"b": b, "p": p, "cv": cv, "kind": kind, "record": rid, "scope": scope_s, "rev": revision}).encode()).decode().rstrip("=")
    return "g1." + payload + "." + hmac.new(_KEY, payload.encode(), hashlib.sha256).hexdigest()


def grant_value(body):
    x = body.get("grant")
    if x is None:
        return None
    if not isinstance(x, str) or len(x) > 2000:
        raise v.ValidationError("grant must be text")
    return x


def check_grant(grant, made_in, b, p, kind, rid, revision, scope):
    """G-c: a save made in a conversation needs the grant of its editing operation; the grant must match everything and the scope exactly."""
    conv = made_in not in (None, "page")
    if not conv and grant is None:
        return
    if not conv:
        raise Conflict("an editing grant is used only with the conversation it was given for; nothing was saved")
    if grant is None:
        raise Conflict("a save made in a conversation needs the editing grant of its editor; reopen the editor (your text stays); nothing was saved")
    parts = grant.split(".")
    ok = len(parts) == 3 and parts[0] == "g1" and hmac.compare_digest(parts[2], hmac.new(_KEY, parts[1].encode(), hashlib.sha256).hexdigest())
    if not ok:
        raise Conflict("the editing grant is not valid (changed, or from before a restart); reopen the editor (your text stays); nothing was saved")
    g = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    want = {"b": b, "p": p, "cv": made_in, "kind": kind, "record": rid}
    bad = [k for k in want if g.get(k) != want[k]]
    if bad:
        raise Conflict("the editing grant is for another " + ", ".join({"b": "workspace", "p": "project", "cv": "conversation", "kind": "kind", "record": "record"}[k] for k in bad) + "; nothing was saved")
    if g["rev"] != revision:
        raise Conflict(f"the editing grant is for revision {g['rev']}, not {revision}; refresh the editor; nothing was saved")
    if g["scope"] != scope_text(kind, scope):
        raise Conflict(f"the save names scope '{scope_text(kind, scope) or 'whole'}' but its editor was opened for '{g['scope'] or 'whole'}'; a conversation edit cannot widen or change its scope; nothing was saved")
    return g


# ---------------------------------------------------------------- structured references of a pinned part (K-e)
def _group_links(g, ch):
    if g == "composition":
        out = [ch.get("frame")]
    elif g == "rhythm":
        out = [ch.get("reference")]
    elif g == "atmosphere":
        out = list(ch.get("frames") or [])
    elif g == "colour":
        out = [s.get("link") for s in (ch.get("sources") or {}).values()]
    else:
        out = []
    return [x for x in out if x]


def part_refs(kind, scope, x):
    """(picture ids, evidence links) held by the fields of a pinned part, by its shape. Text is never searched."""
    if x is None:
        return [], []
    if kind == "plan":
        if not scope:
            return refs_of("plan", {"content": x["content"]})
        if "field" in scope:
            return [], []
        sec = scope["section"]
        if sec == "treatment":
            return [], list(x.get("references") or [])
        if sec != "cards":
            return [], []
        cards = [x] if "item" in scope else x
        return ([cd["image"]["image_id"] for cd in cards if cd["image"]["kind"] == "upload"],
                [cd["image"]["link"] for cd in cards if cd["image"]["kind"] == "reference"])
    if not scope:
        return [], links_in(x["choices"], x["evidence_links"])
    g = scope["group"]
    if g == "note":
        return [], []
    if g == "evidence_links":
        return [], list(x)
    return [], _group_links(g, x)


def availability(c, b, kind, scope, x):
    pics, links = part_refs(kind, scope, x)
    return {"pictures": {i: _picture(c, b, i) for i in sorted(set(pics))},
            "references": {k: _reference(c, b, link) for k, link in sorted({_lkey(y): y for y in links}.items())}}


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


# ---------------------------------------------------------------- F4-D.4 edit receipts (docs/F4D4_ACCEPTANCE.md §3, U1-U9)
EO_RE = re.compile(r"^eo_[0-9a-f]{16}$")


def operation_value(body):
    """The client-made id of one inline save dispatch (`eo_` + 16 hex), or None for saves that do not carry one (page and API saves, U9)."""
    x = body.get("operation")
    if x is None:
        return None
    if not (isinstance(x, str) and EO_RE.match(x)):
        raise v.ValidationError("operation must be eo_ followed by 16 hexadecimal characters")
    return x


def receipt_before(c, b, p, made_in, kind, rid, op):
    """U1/U2/U7: inside the save transaction, before anything is written. An operation is used only by a save made in a conversation; one that
    was applied is never applied again, one that was fenced by a check can never be applied, and one that names another save is refused."""
    if op is None:
        return
    if made_in in (None, "page"):
        raise Conflict("an edit operation is used only by a save made in a conversation; nothing was saved")
    r = c.execute("SELECT * FROM edit_receipts WHERE operation=?", (op,)).fetchone()
    if not r:
        return
    if (r["brand_id"], r["project_id"], r["conversation_id"], r["kind"], r["record_id"]) != (b, p, made_in, kind, rid):
        raise Conflict("this edit operation belongs to another save; nothing was saved")
    if r["outcome"] == "applied":
        raise Conflict(f"this save was already applied as revision {r['revision']}; nothing was saved again")
    raise Conflict("this save was checked and fenced as not applied, so it can no longer be written; nothing was saved. Your text stays; save again")


def receipt_applied(c, b, p, made_in, kind, rid, base, op):
    """U1: the receipt is written in the same transaction as the revision it records."""
    if op is not None:
        c.execute("INSERT INTO edit_receipts (operation, brand_id, project_id, conversation_id, kind, record_id, base_revision, outcome, revision, created_at)"
                  " VALUES (?,?,?,?,?,?,?,'applied',?,?)", (op, b, p, made_in, kind, rid, base, base + 1, now()))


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
    def check_edit(self, b, cid, op, body):
        """U2: the outcome of one dispatched inline save, from its own receipt, under the write lock (so it is ordered against that save's
        transaction): applied (its receipt names the revision), or not applied, in which case the operation is fenced now and a late arrival of that
        save is refused. A busy lock is "still unknown" and fences nothing. Nothing is resent; no creative record is written."""
        import sqlite3
        with self.store._conn() as c:  # the conversation's scope first: another workspace's conversation is 404 whatever the request says
            self._conv(c, b, cid)
        if not (isinstance(op, str) and EO_RE.match(op)):
            raise v.ValidationError("operation must be eo_ followed by 16 hexadecimal characters")
        v._check_keys(body, ["kind", "record", "revision"], required=("kind", "record", "revision"))
        kind = body["kind"]
        if kind not in TABLE:
            raise v.ValidationError("kind must be plan or direction")
        base = v._int("revision", body["revision"], 1)
        try:
            with self.store._conn() as c:
                c.execute("BEGIN IMMEDIATE")
                try:
                    conv = self._conv(c, b, cid)
                    if not conv["project_id"]:
                        raise NotFound("project conversation")
                    p = conv["project_id"]
                    rid = _record(c, kind, b, p, body["record"])["id"]
                    r = c.execute("SELECT * FROM edit_receipts WHERE operation=?", (op,)).fetchone()
                    if r and (r["brand_id"], r["project_id"], r["conversation_id"], r["kind"], r["record_id"]) != (b, p, cid, kind, rid):
                        raise NotFound("edit operation")
                    fresh = not r
                    if fresh:
                        c.execute("INSERT INTO edit_receipts (operation, brand_id, project_id, conversation_id, kind, record_id, base_revision, outcome, revision, created_at)"
                                  " VALUES (?,?,?,?,?,?,?,'fenced',NULL,?)", (op, b, p, cid, kind, rid, base, now()))
                        r = {"outcome": "fenced", "revision": None, "base_revision": base}
                    else:
                        r = dict(r)
                    c.execute("COMMIT")
                except BaseException:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) and "busy" not in str(e):
                raise
            return {"operation": op, "outcome": "unknown", "message": "Another write is in progress (it may be this save). The outcome is still unknown; check again."}
        if r["outcome"] == "applied":
            return {"operation": op, "outcome": "applied", "revision": r["revision"], "base_revision": r["base_revision"]}
        return {"operation": op, "outcome": "not_applied", "fenced_now": fresh, "base_revision": r["base_revision"],
                "message": "This save was not applied, and it can no longer be applied."}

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
        """One reference, resolved against its exact revision. `with_part` adds the pinned part (internal) and its availability by structure."""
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
               "scope_label": scope_label(kind, scope), "label": r["label"], "digest": r["digest"], "digest_verified": ok, "trusted": ok, "states": states,
               "newer_exists": newer, "current_work": pointers[kind]["current_work"], "approved": pointers[kind]["approved"],
               "created_at": r["created_at"], "created_by": r["created_by"], "renews": r["renews"], "withdrawn_at": r["withdrawn_at"],
               "withdraw_reason": r["withdraw_reason"]}
        if with_part:
            out["permissions_now"] = availability(c, b, kind, scope, pinned)
            out["json_size"] = len(canon(pinned).encode()) if pinned is not None else None
            out["_pinned"], out["_scope"] = pinned, scope
        return out

    @staticmethod
    def _public(x):
        return {k: y for k, y in x.items() if not k.startswith("_")}

    def _ptrs(self, c, b, p):
        return {k: _pointers(c, k, b, p) for k in TABLE}

    def get(self, b, cid, rid):
        """K-g: one reference with its availability, without content (content: `pinned_part`)."""
        def run(c):
            conv = self._project_conv(c, b, cid)
            return self._public(self._view(c, b, self._row(c, b, conv["id"], rid), self._ptrs(c, b, conv["project_id"]), True))
        return self._read(run)

    # ---- history pages (H-a..H-e)
    @staticmethod
    def _limit(x, default, top):
        if x in (None, ""):
            return default
        if not re.fullmatch(r"[0-9]{1,4}", str(x)) or not 1 <= int(x) <= top:
            raise v.ValidationError(f"limit must be 1 to {top}")
        return int(x)

    def _history(self, c, b, conv, ptrs, before, limit):
        """Withdrawn or renewed references, newest first by row id; at most `limit` resolved."""
        if before is None:
            top = None
        elif isinstance(before, str) and re.fullmatch(r"h[1-9][0-9]{0,17}", before):
            top = int(before[1:])
        else:
            raise v.ValidationError("before must be a history cursor")
        sql = "SELECT rowid AS k, * FROM record_refs INDEXED BY record_refs_history WHERE conversation_id=? AND brand_id=? AND withdrawn_at IS NOT NULL" + (" AND rowid<?" if top else "") + " ORDER BY rowid DESC LIMIT ?"
        rows = c.execute(sql, (conv["id"], b, top, limit + 1) if top else (conv["id"], b, limit + 1)).fetchall()
        out = [self._view(c, b, {k: r[k] for k in r.keys() if k != "k"}, ptrs) for r in rows[:limit]]
        return out, (f"h{rows[limit - 1]['k']}" if len(rows) > limit else None)

    SAVED = (("plan", 0, "SELECT r.id, r.plan_id AS rid, r.revision, r.action, r.created_at, p.number FROM plan_revisions r JOIN plans p ON p.id=r.plan_id"
                         " WHERE r.made_in=? AND r.brand_id=?"),
             ("direction", 1, "SELECT r.id, r.direction_id AS rid, r.revision, r.action, r.created_at, d.number FROM direction_revisions r JOIN directions d"
                              " ON d.id=r.direction_id WHERE r.made_in=? AND r.brand_id=?"),
             ("board", 2, "SELECT r.id, r.board_id AS rid, r.revision, r.action, r.created_at, NULL AS number FROM moodboard_revisions r"
                          " WHERE r.made_in=? AND r.brand_id=?"))

    @staticmethod
    def _saved_cursor(x):
        try:
            ca, rank, i = json.loads(base64.urlsafe_b64decode(x[1:] + "=" * (-len(x[1:]) % 4)))
            assert x[0] == "s" and isinstance(ca, str) and len(ca) <= 40 and rank in (0, 1, 2) and isinstance(i, int) and not isinstance(i, bool)
            return ca, rank, i
        except Exception:
            raise v.ValidationError("before must be a saved-here cursor")

    def _saved_here(self, c, b, conv, before=None, limit=SAVED_PAGE):
        """MI-c: revisions whose made_in names this conversation, newest first by (created_at, kind, row id) across the three tables; one page."""
        cur = None if before is None else self._saved_cursor(before) if isinstance(before, str) and before else None
        if before is not None and cur is None:
            raise v.ValidationError("before must be a saved-here cursor")
        got = []
        for kind, rank, sql in self.SAVED:
            args = [conv["id"], b]
            if cur:
                ca, rc, ic = cur
                if rank < rc:
                    sql += " AND r.created_at<=?"
                    args.append(ca)
                elif rank == rc:
                    sql += " AND (r.created_at<? OR (r.created_at=? AND r.id<?))"
                    args += [ca, ca, ic]
                else:
                    sql += " AND r.created_at<?"
                    args.append(ca)
            for r in c.execute(sql + " ORDER BY r.created_at DESC, r.id DESC LIMIT ?", (*args, limit + 1)):
                got.append(((r["created_at"], rank, r["id"]), {"kind": kind, "record": r["rid"], "number": r["number"], "revision": r["revision"], "action": r["action"],
                                                              "address": f"{kind}:{r['rid']}@{r['revision']}", "created_at": r["created_at"]}))
        got.sort(key=lambda x: x[0], reverse=True)
        page = got[:limit]
        nxt = None
        if len(got) > limit:
            k = page[-1][0]
            nxt = "s" + base64.urlsafe_b64encode(canon(list(k)).encode()).decode().rstrip("=")
        return [x for _, x in page], nxt

    def list(self, b, cid, part_=None, before=None, limit=None):
        """H-a: every active reference, the first page of the history and of 'saved here'; H-b: further pages by `part_` and `before`."""
        if part_ not in (None, "", "history", "saved"):
            raise v.ValidationError("part must be history or saved")
        if part_ in (None, "") and before not in (None, ""):
            raise v.ValidationError("before needs part")

        def run(c):
            conv = self._conv(c, b, cid)
            if part_ == "saved":
                saved, nxt = self._saved_here(c, b, conv, before or None, self._limit(limit, SAVED_PAGE, SAVED_MAX))
                return {"saved_here": saved, "saved_next": nxt}
            if not conv["project_id"]:
                if part_ == "history":
                    return {"refs": [], "history_next": None}
                saved, nxt = self._saved_here(c, b, conv)
                return {"refs": [], "history_next": None, "saved_here": saved, "saved_next": nxt, "max_active": MAX_ACTIVE}
            ptrs = self._ptrs(c, b, conv["project_id"])
            if part_ == "history":
                hist, hn = self._history(c, b, conv, ptrs, before or None, self._limit(limit, HISTORY_PAGE, HISTORY_MAX))
                return {"refs": hist, "history_next": hn}
            act = c.execute("SELECT * FROM record_refs INDEXED BY record_refs_active WHERE conversation_id=? AND brand_id=? AND withdrawn_at IS NULL ORDER BY rowid LIMIT ?",
                            (conv["id"], b, MAX_ACTIVE)).fetchall()
            hist, hn = self._history(c, b, conv, ptrs, None, HISTORY_PAGE)
            saved, sn = self._saved_here(c, b, conv)
            return {"refs": [self._view(c, b, dict(r), ptrs) for r in act] + hist, "history_next": hn, "saved_here": saved, "saved_next": sn,
                    "max_active": MAX_ACTIVE}
        return self._read(run)

    # ---- pinned context (K-a..K-g): a manifest, and exact content on request
    def context(self, c, b, conv):
        """K-a: the manifest of the active pinned references; no content. Not part of any model payload (frozen contracts)."""
        if not conv["project_id"]:
            return {"references": [], "sent_to_ai": False, "budget": CONTEXT_BUDGET}
        ptrs = self._ptrs(c, b, conv["project_id"])
        rows = c.execute("SELECT * FROM record_refs INDEXED BY record_refs_active WHERE conversation_id=? AND brand_id=? AND withdrawn_at IS NULL ORDER BY rowid LIMIT ?",
                         (conv["id"], b, MAX_ACTIVE)).fetchall()
        refs = []
        for r in rows:
            x = self._view(c, b, dict(r), ptrs, True)
            refs.append({k: x[k] for k in ("id", "kind", "address", "scope", "scope_label", "label", "digest", "digest_verified", "trusted", "states",
                                           "newer_exists", "current_work", "approved", "permissions_now", "json_size")}
                        | {"within_budget": x["json_size"] is not None and x["json_size"] <= CONTEXT_BUDGET,
                           "reading": "historical pinned content; newer content exists and is not substituted" if x["newer_exists"] or "changed_since" in x["states"]
                           else "pinned content; no newer content"})
        return {"references": refs, "sent_to_ai": False, "budget": CONTEXT_BUDGET,
                "note": "A manifest of the exact pinned revisions; content is read per reference within the budget. Not sent to any AI: the frozen "
                        "contracts (f2c-1, f3-1, package formats) do not carry it."}

    def pinned_context(self, b, cid):
        def run(c):
            return self.context(c, b, self._conv(c, b, cid))
        return self._read(run)

    @staticmethod
    def _narrower(kind, scope, x):
        if kind == "plan" and not scope:
            ct = x["content"]
            out = [f"section:{s}" for s in ("treatment", "scenes", "cards", "shots", "tasks")] + [f"field:{f}" for f in ct["treatment"]["fields"]]
            for sec in ("scenes", "cards", "shots", "tasks"):
                top, key = SECTIONS[sec]
                out += [f"item:{i['id']}" for i in ct[top][key]]
            return out
        if kind == "plan" and scope and "section" in scope and "item" not in scope:
            if scope["section"] == "treatment":
                return [f"field:{f}" for f in x["fields"]] + ["references"]
            return [f"item:{i['id']}" for i in x]
        if kind == "direction" and not scope:
            return [f"group:{g}" for g in GROUPS]
        return []

    @staticmethod
    def _portion(kind, scope, x, portion):
        """K-b: a narrower part cut from the pinned part (never from a later revision). Returns (portion scope, content) or raises 400/409."""
        if not isinstance(portion, str) or len(portion) > 80:
            raise v.ValidationError("portion must be text")
        if kind == "plan" and not scope:
            if portion == "references":  # the treatment's evidence list (amendment 1)
                return {"section": "treatment", "_refs": True}, x["content"]["treatment"]["references"]
            sraw, ps = ref_scope("plan", portion)
            if not ps:
                raise v.ValidationError("portion names a part")
            got = part("plan", {"deliverables": x["deliverables"], "content": x["content"]}, ps)
            return ps, got
        if kind == "plan" and scope and "section" in scope and "item" not in scope:
            if scope["section"] == "treatment":
                if portion == "references":
                    return {"section": "treatment", "_refs": True}, x["references"]
                _, ps = ref_scope("plan", portion)
                if not ps or "field" not in ps:
                    raise v.ValidationError("a treatment reference narrows to field: or references")
                return ps, x["fields"].get(ps["field"])
            _, ps = ref_scope("plan", portion)
            if not ps or ps.get("section") != scope["section"] or "item" not in ps:
                raise v.ValidationError("a section reference narrows to an item of that section")
            return ps, next((i for i in x if i["id"] == ps["item"]), None)
        if kind == "direction" and not scope:
            _, ps = ref_scope("direction", portion)
            if not ps:
                raise v.ValidationError("portion names a group")
            return ps, part("direction", x, ps)
        raise v.ValidationError("this reference has no narrower portion")

    def pinned_part(self, b, cid, rid, portion=None, diagnostic=False):
        """K-b..K-d: the exact pinned content of one active or withdrawn reference, or a narrower portion, within the budget; untrusted content only as
        a labelled diagnostic."""
        def run(c):
            conv = self._project_conv(c, b, cid)
            x = self._view(c, b, self._row(c, b, conv["id"], rid), self._ptrs(c, b, conv["project_id"]), True)
            kind, scope, pinned = x["kind"], x.pop("_scope"), x.pop("_pinned")
            head = {k: x[k] for k in ("id", "kind", "address", "scope", "label", "digest", "digest_verified", "trusted", "states", "newer_exists")}
            head["sent_to_ai"] = False
            if not x["trusted"] and not diagnostic:
                return {**head, "outcome": "unverified", "explanation": "The stored revision does not match the pinned digest or is inconsistent in the "
                        "history; it is not returned as context. Ask with diagnostic=1 to inspect it, labelled as not verified."}
            if pinned is None:
                return {**head, "outcome": "unverified", "explanation": "The pinned part is not in the stored revision."}
            got, ps, sub = pinned, scope, None
            if portion not in (None, ""):
                ps, got = self._portion(kind, scope, pinned, portion)
                if got is None:
                    raise NotFound(f"{portion} in {x['address']}")
                sub = portion
            if ps and ps.get("_refs"):
                avail = availability(c, b, "plan", {"section": "treatment"}, {"references": got})
            else:
                avail = availability(c, b, kind, ps, got)
            size = len(canon(got).encode())
            head |= {"portion": sub, "json_size": size, "budget": CONTEXT_BUDGET, "permissions_now": avail}
            if size > CONTEXT_BUDGET:
                nar = self._narrower(kind, ps if sub else scope, got)
                return {**head, "outcome": "too_large", "narrower_total": len(nar), "narrower": nar[:NARROWER_MAX],
                        "explanation": f"{size} bytes exceed the budget of {CONTEXT_BUDGET}; nothing was cut. Ask for one of the narrower portions."}
            if not x["trusted"]:
                return {**head, "outcome": "diagnostic", "diagnostic_label": "not verified; not context", "diagnostic_content": got}
            return {**head, "outcome": "content", "content": got}
        return self._read(run)

    # ---- editing grants (G-a)
    def grant(self, b, cid, kind, record, scope_s):
        def run(c):
            conv = self._conv(c, b, cid)  # the conversation's scope first: another workspace's conversation is 404 whatever the query says
            if kind not in TABLE:
                raise v.ValidationError("kind must be plan or direction")
            sraw, scope = ref_scope(kind, scope_s)
            if not conv["project_id"]:
                raise NotFound("project conversation")  # G-a: plans and directions are edited only from a conversation of their project
            rec = _record(c, kind, b, conv["project_id"], record)
            if rec["status"] != "draft":
                raise Conflict(f"{kind} {rec['number']} is {rec['status']}; only a draft is edited")
            if scope and part(kind, _latest(kind, rec), scope) is None:
                raise Conflict(f"{scope_label(kind, scope)} is not in revision {rec['revision']}")
            return {"grant": grant_make(b, conv["project_id"], conv["id"], kind, rec["id"], sraw, rec["revision"]), "kind": kind, "record": rec["id"],
                    "revision": rec["revision"], "scope": sraw, "conversation_id": conv["id"]}
        return self._read(run)

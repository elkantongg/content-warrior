"""W2-A: Production Office foundations (docs/W2A_ACCEPTANCE.md). Deterministic; nothing here calls a model.

- Delegation records: per workspace (optionally per project) and per responsibility, the founder retains, shares or
  delegates a responsibility to a functional role or a named human collaborator. Founder actions only, with an immutable
  revision history. A role is a coordination label: it runs nothing. Work by a role happens only through proposals the
  founder requests and accepts, and a delegation can only NARROW what those proposals may change (`check_ops`). Locks,
  task scope, the confirmed narrow scope, rejected-op memory, stale checks and per-change acceptance still apply
  unchanged (cw/proposals.py).
- Production tasks: project coordination records with dependencies, required inputs, expected deliverables, deliverable
  references on handoff and founder review. Every status change is a founder action recorded as an event. The assignee is
  read from the current delegation, never copied. These are not the plan's schedule tasks (the shoot calendar).
- State of play: a pure reading of stored records. It never guesses and never calls a model.
"""
import json

from . import planning as plan
from . import validation as v
from .store import Conflict, NotFound, new_id, now

RESPONSIBILITIES = [  # (key, label, plan section or None, proposal task or None)
    ("brief", "Brief", None, None),
    ("creative_direction", "Creative direction", None, None),
    ("treatment", "Creative treatment", "treatment", "treatment"),
    ("script", "Script", "scenes", "script"),
    ("storyboard", "Storyboard", "cards", "storyboard"),
    ("shot_list", "Shot list", "shots", "shot_list"),
    ("schedule", "Production schedule", "tasks", "schedule"),
    ("references", "Reference footage", None, None),
    ("footage_capture", "Filming / footage capture", None, None),
    ("b_roll_selection", "B-roll selection", None, None),
    ("editing", "Video editing", None, None),
    ("sound", "Sound design", None, None),
    ("colour", "Colour treatment", None, None),
    ("graphics", "Motion graphics", None, None),
    ("final_approval", "Final approval", None, None),
]
RESP_KEYS = [k for k, *_ in RESPONSIBILITIES]
RESP_LABEL = {k: lbl for k, lbl, *_ in RESPONSIBILITIES}
RESP_SECTION = {k: sec for k, _, sec, _ in RESPONSIBILITIES if sec}
RESP_TASK = {k: t for k, _, _, t in RESPONSIBILITIES if t}
NOT_TRACKED = {"footage_capture", "b_roll_selection", "editing", "sound", "colour", "graphics"}
ROLES = [  # spec §9 functional responsibilities: coordination labels, not running agents
    ("content_strategy", "Content strategy"), ("creative_direction", "Creative direction"), ("research", "Research"),
    ("copywriting", "Copywriting and scripting"), ("production_planning", "Production planning"),
    ("cinematography", "Cinematography guidance"), ("footage_analysis", "Footage analysis"),
    ("video_editing", "Video editing"), ("motion_graphics", "Motion graphics"), ("sound_design", "Audio and sound design"),
    ("colour", "Colour treatment"), ("quality_review", "Quality review"),
]
ROLE_KEYS = [k for k, _ in ROLES]
ROLE_LABEL = dict(ROLES)
MODES = ("retained", "shared", "delegated")
OPERATIONS = ("add", "update", "remove")
APPROVALS = ("each_change", "deliverable")
INPUT_KINDS = ("brief", "direction", "plan", "asset", "task", "info")
DELIVERABLE_REF_KINDS = ("plan", "direction", "asset", "proposal", "brief", "task")
TASK_STATUSES = ("open", "in_progress", "handed_off", "changes_requested", "approved", "cancelled")
ACTIONS = ("start", "handoff", "approve", "request_changes", "complete", "cancel")
STATES = ("available", "missing", "proposed", "approved", "locked", "delegated", "rejected", "superseded")
MAX_LIST = 20
MAX_TASKS = 500
MAX_DELEGATIONS = 300
NOTICE = ("Roles are coordination records. Nothing here runs on its own: work by a role happens only through proposals "
          "you request and accept, and every status change is yours.")


# ---------------------------------------------------------------- validation
def _enum(name, x, allowed):
    if x not in allowed:
        raise v.ValidationError(f"{name} must be one of: {', '.join(allowed)}")
    return x


def _labels(name, x, maxn=10, maxlen=160):
    if x is None:
        return []
    if not isinstance(x, list) or len(x) > maxn:
        raise v.ValidationError(f"{name} must be a list of at most {maxn} items")
    out = []
    for i, s in enumerate(x):
        s = v._str(f"{name}[{i}]", s, maxlen).strip()
        if not s:
            raise v.ValidationError(f"{name}[{i}] is empty")
        out.append(s)
    if len(set(out)) != len(out):
        raise v.ValidationError(f"{name} repeats an item")
    return out


def _inputs(name, x):
    """Required inputs: [{"kind": brief|direction|plan, "label"?}, {"kind": asset|task, "id"}, {"kind": "info", "label",
    "value"?}]. Shape only; ids are checked in the project by `_check_input_ids`."""
    if x is None:
        return []
    if not isinstance(x, list) or len(x) > MAX_LIST:
        raise v.ValidationError(f"{name} must be a list of at most {MAX_LIST} inputs")
    out, seen = [], set()
    for i, it in enumerate(x):
        n = f"{name}[{i}]"
        if not isinstance(it, dict):
            raise v.ValidationError(f"{n} must be an object")
        k = _enum(f"{n}.kind", it.get("kind"), INPUT_KINDS)
        if k in ("asset", "task"):
            v._check_keys(it, ["kind", "id"], required=("kind", "id"))
            item = {"kind": k, "id": v.check_id(it["id"], "as" if k == "asset" else "ot")}
            key = (k, item["id"])
        elif k == "info":
            v._check_keys(it, ["kind", "label", "value"], required=("kind", "label"))
            lbl = v._str(f"{n}.label", it["label"], 120).strip()
            if not lbl:
                raise v.ValidationError(f"{n}.label names the information needed")
            item = {"kind": k, "label": lbl}
            val = v._str(f"{n}.value", it.get("value") or "", 500).strip()
            if val:
                item["value"] = val
            key = (k, lbl.lower())
        else:
            v._check_keys(it, ["kind"], required=("kind",))
            item = {"kind": k}
            key = (k,)
        if key in seen:
            raise v.ValidationError(f"{n} repeats an input")
        seen.add(key)
        out.append(item)
    return out


def delegation_body(body, existing=None):
    """Create (existing None) or revise. Returns a clean record dict (without ids, status or version)."""
    keys = ["responsibility", "project_id", "task", "mode", "assignee_kind", "assignee", "operations", "scope", "inputs",
            "deliverables", "approval", "version"]
    v._check_keys(body, keys, required=("mode",) + (("version",) if existing else ("responsibility",)))
    if existing:
        if body.get("responsibility") not in (None, existing["responsibility"]) or \
                body.get("project_id", existing["project_id"]) != existing["project_id"]:
            raise v.ValidationError("a delegation keeps its responsibility and project; end it and record a new one")
        resp = existing["responsibility"]
    else:
        resp = _enum("responsibility", body["responsibility"], RESP_KEYS)
    mode = _enum("mode", body["mode"], MODES)
    if mode == "retained":
        kind, who = "founder", "founder"
    else:
        kind = _enum("assignee_kind", body.get("assignee_kind"), ("role", "collaborator"))
        if kind == "role":
            who = _enum("assignee", body.get("assignee"), ROLE_KEYS)
        else:
            who = v._str("assignee", body.get("assignee") or "", 120).strip()
            if not who:
                raise v.ValidationError("name the collaborator (a person outside the app)")
    if resp == "final_approval" and mode != "retained":
        raise v.ValidationError("final approval stays with you; it cannot be shared or delegated")
    ops = body.get("operations") or []
    if not isinstance(ops, list) or len(set(ops)) != len(ops) or any(o not in OPERATIONS for o in ops):
        raise v.ValidationError("operations must list distinct values of: " + ", ".join(OPERATIONS))
    scope = body.get("scope")
    if resp not in RESP_SECTION:
        if ops or scope:
            raise v.ValidationError(f"{RESP_LABEL[resp]} has no plan items; operations and scope apply only to the treatment, "
                                    "script, storyboard, shot list and schedule")
    if mode == "retained" and (ops or scope):
        raise v.ValidationError("a retained responsibility needs no operations or scope")
    if scope is not None:
        from . import proposals as props  # noqa: avoids an import cycle (proposals imports this module lazily too)
        scope = props.scope_body(scope, RESP_TASK[resp])
        if set(ops) - {"update"}:
            raise v.ValidationError("a narrow scope permits only updates of the listed items and fields; remove add/remove")
    approval = _enum("approval", body.get("approval") or "each_change", APPROVALS)
    if approval == "deliverable" and kind != "collaborator":
        raise v.ValidationError("only a human collaborator's work can be reviewed as a deliverable; AI role work needs your "
                                "approval for each change")
    return {"responsibility": resp, "task": v._str("task", body.get("task") or "", 1000).strip(), "mode": mode,
            "assignee_kind": kind, "assignee": who, "operations": [o for o in OPERATIONS if o in ops], "scope": scope,
            "inputs": _inputs("inputs", body.get("inputs")), "deliverables": _labels("deliverables", body.get("deliverables")),
            "approval": approval}


def task_body(body, edit=False):
    keys = ["responsibility", "title", "description", "depends_on", "inputs", "deliverables", "version"]
    v._check_keys(body, keys, required=("version",) if edit else ("responsibility", "title"))
    out = {}
    if "responsibility" in body or not edit:
        out["responsibility"] = _enum("responsibility", body.get("responsibility"), RESP_KEYS)
    if "title" in body or not edit:
        t = v._str("title", body.get("title") or "", 160).strip()
        if not t:
            raise v.ValidationError("give the task a title")
        out["title"] = t
    if "description" in body or not edit:
        out["description"] = v._str("description", body.get("description") or "", 2000)
    if "depends_on" in body or not edit:
        d = body.get("depends_on") or []
        if not isinstance(d, list) or len(d) > MAX_LIST or len(set(d)) != len(d):
            raise v.ValidationError(f"depends_on must list at most {MAX_LIST} different tasks")
        out["depends_on"] = [v.check_id(x, "ot") for x in d]
    if "inputs" in body or not edit:
        out["inputs"] = _inputs("inputs", body.get("inputs"))
    if "deliverables" in body or not edit:
        out["deliverables"] = _labels("deliverables", body.get("deliverables"))
    return out


def action_body(body):
    v._check_keys(body, ["action", "version", "deliverables", "note"], required=("action", "version"))
    a = _enum("action", body["action"], ACTIONS)
    refs = body.get("deliverables")
    if refs is not None:
        if a != "handoff":
            raise v.ValidationError("deliverable references belong to a handoff")
        if not isinstance(refs, list) or len(refs) > MAX_LIST:
            raise v.ValidationError(f"deliverables must list at most {MAX_LIST} references")
        clean = []
        for i, r in enumerate(refs):
            if not isinstance(r, dict):
                raise v.ValidationError(f"deliverables[{i}] must be an object")
            v._check_keys(r, ["kind", "id"], required=("kind", "id"))
            k = _enum(f"deliverables[{i}].kind", r["kind"], DELIVERABLE_REF_KINDS)
            if k == "brief":
                clean.append({"kind": k, "id": v._int(f"deliverables[{i}].id", r["id"], 1)})
            else:
                clean.append({"kind": k, "id": v.check_id(r["id"], {"plan": "pl", "direction": "cd", "asset": "as",
                                                                     "proposal": "pp", "task": "ot"}[k])})
        if len({(r["kind"], r["id"]) for r in clean}) != len(clean):
            raise v.ValidationError("deliverables repeats a reference")
        refs = clean
    return {"action": a, "version": v._int("version", body["version"], 1), "deliverables": refs,
            "note": v._str("note", body.get("note") or "", 2000).strip()}


def input_value_body(body):
    v._check_keys(body, ["version", "label", "value"], required=("version", "label", "value"))
    return v._int("version", body["version"], 1), v._str("label", body["label"], 120).strip(), \
        v._str("value", body["value"], 500).strip()


# ---------------------------------------------------------------- authority (used by cw/proposals.py)
def snapshot(d):
    """What a proposal request stores about the delegation it works under (immutable with the request)."""
    return {"id": d["id"], "version": d["version"], "responsibility": d["responsibility"],
            "sections": [RESP_SECTION[d["responsibility"]]], "operations": list(d["operations"]), "scope": d["scope"],
            "assignee": d["assignee"], "assignee_kind": d["assignee_kind"]}


class DelegationChanged(Conflict):
    """The delegation a request works under is no longer the effective, unchanged record (W2-A closeout R1)."""


def effective_record(c, b, p, resp):
    """The active record that governs a responsibility for a project: the project's own, else the workspace's, else None
    (the founder holds it by default). A project record always overrides a workspace record."""
    for sql, args in (("project_id=?", (p,)), ("project_id IS NULL", ())):
        if sql == "project_id=?" and not p:
            continue
        r = c.execute(f"SELECT * FROM delegations WHERE brand_id=? AND {sql} AND responsibility=? AND status='active'",
                      (b, *args, resp)).fetchone()
        if r:
            return _drow(r)
    return None


def _overridden(d, eff):
    if eff is None:
        return None
    if eff["project_id"] and not d["project_id"]:
        return (f"a project record overrides this workspace delegation for {RESP_LABEL[d['responsibility']]} "
                f"(held by {eff['assignee_label']}{', ' + eff['mode'] if eff['mode'] == 'retained' else ''})")
    return "a different record now governs this responsibility"


def request_delegation(c, b, p, delegation_id, task, scope):
    """Validate that a proposal request may work under this delegation; returns its snapshot. Only narrows. The delegation
    must be the EFFECTIVE record for this project (a project record overrides a workspace record)."""
    d = _get_delegation(c, b, delegation_id)
    if d["project_id"] not in (None, p):
        raise NotFound("delegation")
    if d["status"] != "active":
        raise Conflict("this delegation has ended; nothing can be requested under it")
    eff = effective_record(c, b, p, d["responsibility"])
    if not eff or eff["id"] != d["id"]:
        raise Conflict(_overridden(d, eff) + "; nothing can be requested under it")
    if d["assignee_kind"] != "role":
        raise Conflict("a request can work only under a responsibility delegated or shared with a role "
                       f"({RESP_LABEL[d['responsibility']]} is {'retained by you' if d['mode'] == 'retained' else 'with a human collaborator'})")
    if d["responsibility"] not in RESP_SECTION:
        raise Conflict(f"{RESP_LABEL[d['responsibility']]} has no plan items a proposal could change")
    from . import proposals as props
    sec = RESP_SECTION[d["responsibility"]]
    wide = sorted(set(props.TASK_SCOPE[task]) - {sec})
    if wide:
        raise Conflict(f"the task '{task}' would change {', '.join(wide)}, outside this delegation "
                       f"({RESP_LABEL[d['responsibility']]} only). Choose the task '{RESP_TASK[d['responsibility']]}'")
    if not d["operations"]:
        raise Conflict("this delegation permits no operations; revise it first")
    if d["scope"]:
        if not scope:
            raise Conflict("this delegation is limited to " + _scope_words(d["scope"]) + "; confirm that scope for the request")
        allowed = {(t["section"], t.get("id") or t.get("field")): set(t.get("fields") or []) for t in d["scope"]["targets"]}
        for t in scope["targets"]:
            key = (t["section"], t.get("id") or t.get("field"))
            if key not in allowed or not set(t.get("fields") or []) <= allowed[key]:
                raise Conflict("the confirmed scope goes beyond this delegation (" + _scope_words(d["scope"]) + ")")
    return snapshot(d)


def _scope_words(scope):
    return "; ".join(f"{t['section']} {t.get('id') or t.get('field')}" + (f" ({', '.join(t['fields'])})" if t.get("fields") else "")
                     for t in scope["targets"])


def check_ops(ops, snap, selected=None):
    """Every op must stay inside the delegation: its section, its permitted operations and its scope. Every violation is
    listed; one violation refuses the whole reply (same rule as check_authority)."""
    errs = []
    sc_items = {(t["section"], t["id"]): set(t["fields"]) for t in (snap.get("scope") or {}).get("targets", [])
                if t["section"] != "treatment"}
    sc_fields = {t["field"] for t in (snap.get("scope") or {}).get("targets", []) if t["section"] == "treatment"}
    who = ROLE_LABEL.get(snap["assignee"], snap["assignee"])
    for o in ops:
        if selected is not None and o["id"] not in selected:
            continue
        sec = "treatment" if o["op"] == "set_field" else o["section"]
        kind = "update" if o["op"] in ("set_field", "update") else o["op"]
        if sec not in snap["sections"]:
            errs.append(f"{o['id']} changes {sec}, outside the delegation to {who} ({', '.join(snap['sections'])} only)")
        if kind not in snap["operations"]:
            errs.append(f"{o['id']} is an '{kind}', which the delegation to {who} does not permit "
                        f"(permitted: {', '.join(snap['operations']) or 'none'})")
        if snap.get("scope"):
            ok = (o["op"] == "set_field" and o["field"] in sc_fields) or \
                 (o["op"] == "update" and (o["section"], o["target"]) in sc_items and set(o["changes"]) <= sc_items[(o["section"], o["target"])])
            if not ok:
                errs.append(f"{o['id']} is outside the delegation's narrow scope ({_scope_words(snap['scope'])})")
    if errs:
        raise v.ValidationError("; ".join(errs))


def check_current(c, b, p, snap):
    """At import and accept: the delegation must still be active, unchanged since the request was prepared, and still the
    effective record for this project (W2-A closeout R1)."""
    d = _get_delegation(c, b, snap["id"])
    if d["status"] != "active" or d["version"] != snap["version"]:
        raise DelegationChanged(f"the delegation this proposal worked under was {'ended' if d['status'] != 'active' else 'changed'} "
                                f"(version {snap['version']} → {d['version']}); prepare a new request")
    eff = effective_record(c, b, p, d["responsibility"])
    if not eff or eff["id"] != d["id"]:
        raise DelegationChanged(f"the delegation this proposal worked under no longer governs this project: {_overridden(d, eff)}; "
                                "prepare a new request")


def _get_delegation(c, b, did):
    r = c.execute("SELECT * FROM delegations WHERE id=? AND brand_id=?", (did, b)).fetchone()
    if not r:
        raise NotFound("delegation")
    return _drow(r)


def _drow(r):
    d = dict(r)
    for k in ("operations", "inputs", "deliverables"):
        d[k] = json.loads(d[k])
    d["scope"] = json.loads(d["scope"]) if d["scope"] else None
    d["responsibility_label"] = RESP_LABEL[d["responsibility"]]
    d["assignee_label"] = "You (founder)" if d["assignee_kind"] == "founder" else \
        f"{ROLE_LABEL[d['assignee']]} (role)" if d["assignee_kind"] == "role" else f"{d['assignee']} (collaborator)"
    if d["scope"]:
        d["scope_text"] = _scope_words(d["scope"])
    return d


DEFAULT_HOLDER = {"mode": "retained", "assignee_kind": "founder", "assignee": "founder", "assignee_label": "You (founder)",
                  "delegation_id": None, "recorded": False}


# ---------------------------------------------------------------- persistence
class Office:
    def __init__(self, store):
        self.store = store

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

    @staticmethod
    def options():
        return {"responsibilities": [{"key": k, "label": lbl, "plan_section": sec, "proposal_task": t,
                                      "tracked_in_app": k not in NOT_TRACKED, "founder_only": k == "final_approval"}
                                     for k, lbl, sec, t in RESPONSIBILITIES],
                "roles": [{"key": k, "label": lbl} for k, lbl in ROLES], "modes": list(MODES), "operations": list(OPERATIONS),
                "approvals": list(APPROVALS), "input_kinds": list(INPUT_KINDS), "deliverable_kinds": list(DELIVERABLE_REF_KINDS),
                "notice": NOTICE, "states": list(STATES)}

    # ----- delegations
    def list_delegations(self, b, p=None, include_ended=True):
        with self.store._conn() as c:
            q = "SELECT * FROM delegations WHERE brand_id=?" + (" AND (project_id=? OR project_id IS NULL)" if p else "")
            q += "" if include_ended else " AND status='active'"
            rows = c.execute(q + " ORDER BY status, created_at, id", (b, p) if p else (b,)).fetchall()
            out = [_drow(r) for r in rows]
            if p:  # closeout R1: only the effective record governs this project (a project record overrides the workspace's)
                eff = {d["responsibility"]: (effective_record(c, b, p, d["responsibility"]) or {}).get("id") for d in out}
                for d in out:
                    d["effective"] = d["status"] == "active" and eff[d["responsibility"]] == d["id"]
        return out

    def get_delegation(self, b, did):
        with self.store._conn() as c:
            d = _get_delegation(c, b, did)
            d["history"] = [{**dict(r), "snapshot": json.loads(r["snapshot"])} for r in c.execute(
                "SELECT version, action, snapshot, detail, actor, created_at FROM delegation_revisions WHERE delegation_id=? AND"
                " brand_id=? ORDER BY version", (did, b))]
        return d

    def _history(self, c, d, action, detail=""):
        snap = {k: d[k] for k in ("responsibility", "task", "mode", "assignee_kind", "assignee", "operations", "scope", "inputs",
                                  "deliverables", "approval", "status")}
        c.execute("INSERT INTO delegation_revisions (delegation_id, brand_id, version, action, snapshot, detail, created_at)"
                  " VALUES (?,?,?,?,?,?,?)", (d["id"], d["brand_id"], d["version"], action, json.dumps(snap), detail, now()))

    def _check_input_ids(self, c, b, p, inputs, own=None):
        for it in inputs:
            if not p and it["kind"] in ("asset", "task"):
                raise v.ValidationError("a workspace-wide delegation cannot name project records as inputs")
            if it["kind"] == "asset" and p and not c.execute("SELECT 1 FROM assets WHERE id=? AND brand_id=? AND project_id=?",
                                                              (it["id"], b, p)).fetchone():
                raise NotFound(f"reference {it['id']} in this project")
            if it["kind"] == "task":
                if not p or it["id"] == own or not c.execute("SELECT 1 FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?",
                                                             (it["id"], b, p)).fetchone():
                    raise NotFound(f"task {it['id']} in this project")

    def create_delegation(self, b, body):
        self.store.get_brand(b)
        p = body.get("project_id")
        if p is not None:
            p = v.check_id(p, "pr")
            self.store.get_project(b, p)  # same workspace only (404 otherwise)
        rec = delegation_body(body)
        def run(c):
            if c.execute("SELECT count(*) FROM delegations WHERE brand_id=?", (b,)).fetchone()[0] >= MAX_DELEGATIONS:
                raise Conflict(f"this workspace has {MAX_DELEGATIONS} delegation records, the limit")
            self._check_input_ids(c, b, p, rec["inputs"])
            if c.execute("SELECT 1 FROM delegations WHERE brand_id=? AND ifnull(project_id,'')=ifnull(?, '') AND responsibility=?"
                         " AND status='active'", (b, p, rec["responsibility"])).fetchone():
                raise Conflict(f"{RESP_LABEL[rec['responsibility']]} already has an active record here; revise or reclaim it")
            did, t = new_id("dl"), now()
            c.execute("INSERT INTO delegations (id, brand_id, project_id, responsibility, task, mode, assignee_kind, assignee,"
                      " operations, scope, inputs, deliverables, approval, status, version, created_at, updated_at)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?, 'active', 1, ?, ?)",
                      (did, b, p, rec["responsibility"], rec["task"], rec["mode"], rec["assignee_kind"], rec["assignee"],
                       json.dumps(rec["operations"]), json.dumps(rec["scope"]) if rec["scope"] else None,
                       json.dumps(rec["inputs"]), json.dumps(rec["deliverables"]), rec["approval"], t, t))
            self._history(c, _get_delegation(c, b, did), "created")
            return did
        return self.get_delegation(b, self._tx(run))

    def revise_delegation(self, b, did, body, action="revised"):
        def run(c):
            cur = _get_delegation(c, b, did)
            if cur["status"] != "active":
                raise Conflict("this delegation has ended; record a new one")
            ver = v._int("version", body.get("version"), 1)
            if ver != cur["version"]:
                raise Conflict(f"this delegation changed (version {cur['version']}); reload")
            if action == "reclaimed":
                rec = delegation_body({"mode": "retained", "version": ver, "task": cur["task"], "inputs": cur["inputs"],
                                       "deliverables": cur["deliverables"]}, cur)
            else:
                rec = delegation_body(body, cur)
            self._check_input_ids(c, b, cur["project_id"], rec["inputs"])
            n = c.execute("UPDATE delegations SET task=?, mode=?, assignee_kind=?, assignee=?, operations=?, scope=?, inputs=?,"
                          " deliverables=?, approval=?, version=version+1, updated_at=? WHERE id=? AND brand_id=? AND version=?"
                          " AND status='active'",
                          (rec["task"], rec["mode"], rec["assignee_kind"], rec["assignee"], json.dumps(rec["operations"]),
                           json.dumps(rec["scope"]) if rec["scope"] else None, json.dumps(rec["inputs"]),
                           json.dumps(rec["deliverables"]), rec["approval"], now(), did, b, ver)).rowcount
            if n != 1:
                raise Conflict("this delegation changed; reload")
            self._history(c, _get_delegation(c, b, did), action, v._str("note", body.get("note") or "", 500)
                          if action == "reclaimed" else "")
        self._tx(run)
        return self.get_delegation(b, did)

    def end_delegation(self, b, did, body):
        v._check_keys(body, ["version"], required=("version",))
        ver = v._int("version", body["version"], 1)
        def run(c):
            cur = _get_delegation(c, b, did)
            if cur["status"] != "active":
                raise Conflict("this delegation has already ended")
            if ver != cur["version"]:
                raise Conflict(f"this delegation changed (version {cur['version']}); reload")
            c.execute("UPDATE delegations SET status='ended', version=version+1, updated_at=? WHERE id=? AND brand_id=?"
                      " AND version=?", (now(), did, b, ver))
            self._history(c, _get_delegation(c, b, did), "ended")
        self._tx(run)
        return self.get_delegation(b, did)

    def holder(self, c, b, p, resp):
        """Who holds a responsibility now: the project record, else the workspace record, else the founder (default)."""
        d = effective_record(c, b, p, resp)
        if d:
            return {"mode": d["mode"], "assignee_kind": d["assignee_kind"], "assignee": d["assignee"],
                    "assignee_label": d["assignee_label"], "delegation_id": d["id"], "recorded": True,
                    "level": "project" if d["project_id"] else "workspace", "operations": d["operations"],
                    "scope_text": d.get("scope_text"), "approval": d["approval"], "version": d["version"]}
        return dict(DEFAULT_HOLDER)

    # ----- production tasks
    def _task(self, c, b, p, tid):
        r = c.execute("SELECT * FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (tid, b, p)).fetchone()
        if not r:
            raise NotFound("task")
        d = dict(r)
        for k in ("depends_on", "inputs", "deliverables"):
            d[k] = json.loads(d[k])
        d["handoff"] = json.loads(d["handoff"]) if d["handoff"] else None
        return d

    def _decorate(self, c, b, p, t, avail=None):
        avail = avail or self._availability(c, b, p)
        t["holder"] = self.holder(c, b, p, t["responsibility"])
        t["responsibility_label"] = RESP_LABEL[t["responsibility"]]
        t["inputs_status"] = [{**it, **self._input_state(c, b, p, it, avail)} for it in t["inputs"]]
        deps = []
        for d in t["depends_on"]:
            r = c.execute("SELECT id, title, status FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (d, b, p)).fetchone()
            deps.append({"id": d, "title": r["title"], "status": r["status"], "met": r["status"] == "approved"})
        t["dependencies"] = deps
        t["missing"] = [x["label"] for x in t["inputs_status"] if not x["available"]]
        t["blocked_by"] = [x["title"] for x in deps if not x["met"]]
        t["blocked"] = t["status"] in ("open", "changes_requested") and bool(t["missing"] or t["blocked_by"])
        return t

    def _availability(self, c, b, p):
        brief = c.execute("SELECT max(version) FROM briefs WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        dirs = {r["status"]: r["number"] for r in c.execute(
            "SELECT status, number FROM directions WHERE brand_id=? AND project_id=? AND status IN ('approved','draft')", (b, p))}
        plans = {r["status"]: r["number"] for r in c.execute(
            "SELECT status, number FROM plans WHERE brand_id=? AND project_id=? AND status IN ('approved','draft')", (b, p))}
        return {"brief": brief, "direction": dirs, "plan": plans}

    def _input_state(self, c, b, p, it, avail):
        k = it["kind"]
        if k == "brief":
            return {"label": "Brief", "available": bool(avail["brief"]),
                    "detail": f"version {avail['brief']}" if avail["brief"] else "no brief yet"}
        if k == "direction":
            ok = "approved" in avail["direction"]
            return {"label": "Approved creative direction", "available": ok,
                    "detail": f"direction {avail['direction']['approved']}" if ok else
                    ("a draft exists, not approved" if "draft" in avail["direction"] else "none yet")}
        if k == "plan":
            ok = bool(avail["plan"])
            return {"label": "Production plan", "available": ok,
                    "detail": ", ".join(f"plan {n} ({s})" for s, n in sorted(avail["plan"].items())) if ok else "none yet"}
        if k == "asset":
            r = c.execute("SELECT original_filename, (SELECT count(*) FROM jobs j WHERE j.asset_id=a.id AND j.state='completed') AS done"
                          " FROM assets a WHERE a.id=? AND a.brand_id=? AND a.project_id=?", (it["id"], b, p)).fetchone()
            n = [x[0] for x in c.execute("SELECT id FROM assets WHERE brand_id=? AND project_id=? ORDER BY created_at", (b, p))]
            lbl = f"Reference {n.index(it['id']) + 1}" if it["id"] in n else "Reference"
            return {"label": lbl, "available": bool(r and r["done"]), "detail": "measured" if r and r["done"] else "not measured yet"}
        if k == "task":
            r = c.execute("SELECT title, status, handoff FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?",
                          (it["id"], b, p)).fetchone()
            ok = bool(r and r["status"] == "approved")
            return {"label": f"Deliverables of “{r['title']}”" if r else "Task deliverables", "available": ok,
                    "detail": "approved handoff" if ok else f"task is {r['status'].replace('_', ' ')}" if r else "missing"}
        return {"label": it["label"], "available": bool(it.get("value")),
                "detail": "provided by you" if it.get("value") else "not provided yet"}

    def list_tasks(self, b, p):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            ids = [r[0] for r in c.execute("SELECT id FROM office_tasks WHERE brand_id=? AND project_id=? ORDER BY created_at, id",
                                           (b, p))]
            avail = self._availability(c, b, p)
            return [self._decorate(c, b, p, self._task(c, b, p, i), avail) for i in ids]

    def get_task(self, b, p, tid):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            t = self._decorate(c, b, p, self._task(c, b, p, tid))
            t["events"] = [{**dict(r), "snapshot": json.loads(r["snapshot"])} for r in c.execute(
                "SELECT version, action, from_status, to_status, detail, snapshot, actor, created_at FROM office_task_events"
                " WHERE task_id=? AND brand_id=? AND project_id=? ORDER BY id", (tid, b, p))]
        return t

    def _event(self, c, t, action, frm, detail=""):
        snap = {k: t[k] for k in ("responsibility", "title", "description", "depends_on", "inputs", "deliverables", "handoff",
                                  "review_note", "status")}
        c.execute("INSERT INTO office_task_events (task_id, brand_id, project_id, version, action, from_status, to_status, detail,"
                  " snapshot, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (t["id"], t["brand_id"], t["project_id"], t["version"], action, frm, t["status"], detail, json.dumps(snap), now()))

    @staticmethod
    def _gating(deps, inputs):
        """Every edge that gates a task: explicit dependencies and required inputs of kind task (closeout R3)."""
        return list(deps) + [it["id"] for it in inputs if it["kind"] == "task"]

    def _check_deps(self, c, b, p, tid, deps, inputs=()):
        for d in deps:
            if d == tid or not c.execute("SELECT 1 FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (d, b, p)).fetchone():
                raise NotFound(f"task {d} in this project")
        graph = {r["id"]: self._gating(json.loads(r["depends_on"]), json.loads(r["inputs"])) for r in c.execute(
            "SELECT id, depends_on, inputs FROM office_tasks WHERE brand_id=? AND project_id=?", (b, p))}
        graph[tid] = self._gating(deps, inputs)
        # only this task's edges change, so a new cycle must lead back to it (a pre-existing cycle elsewhere never
        # blocks unrelated edits)
        seen, todo = set(), list(graph[tid])
        while todo:
            n = todo.pop()
            if n == tid:
                raise v.ValidationError("task dependencies would form a cycle (through dependencies or task inputs)")
            if n not in seen:
                seen.add(n)
                todo.extend(graph.get(n, []))

    def create_task(self, b, p, body):
        self.store.get_project(b, p)
        rec = task_body(body)
        def run(c):
            if c.execute("SELECT count(*) FROM office_tasks WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0] >= MAX_TASKS:
                raise Conflict(f"this project has {MAX_TASKS} tasks, the limit")
            tid, t = new_id("ot"), now()
            self._check_deps(c, b, p, tid, rec["depends_on"], rec["inputs"])
            self._check_input_ids(c, b, p, rec["inputs"], own=tid)
            c.execute("INSERT INTO office_tasks (id, brand_id, project_id, responsibility, title, description, depends_on, inputs,"
                      " deliverables, status, version, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?, 'open', 1, ?, ?)",
                      (tid, b, p, rec["responsibility"], rec["title"], rec["description"], json.dumps(rec["depends_on"]),
                       json.dumps(rec["inputs"]), json.dumps(rec["deliverables"]), t, t))
            self._event(c, self._task(c, b, p, tid), "created", None)
            return tid
        return self.get_task(b, p, self._tx(run))

    def edit_task(self, b, p, tid, body):
        self.store.get_project(b, p)
        rec = task_body(body, edit=True)
        ver = v._int("version", body["version"], 1)
        def run(c):
            cur = self._task(c, b, p, tid)
            if cur["status"] not in ("open", "changes_requested"):
                raise Conflict(f"a task that is {cur['status'].replace('_', ' ')} cannot be edited")
            if cur["version"] != ver:
                raise Conflict(f"this task changed (version {cur['version']}); reload")
            new = {**cur, **rec}
            self._check_deps(c, b, p, tid, new["depends_on"], new["inputs"])
            self._check_input_ids(c, b, p, new["inputs"], own=tid)
            c.execute("UPDATE office_tasks SET responsibility=?, title=?, description=?, depends_on=?, inputs=?, deliverables=?,"
                      " version=version+1, updated_at=? WHERE id=? AND brand_id=? AND project_id=? AND version=?",
                      (new["responsibility"], new["title"], new["description"], json.dumps(new["depends_on"]),
                       json.dumps(new["inputs"]), json.dumps(new["deliverables"]), now(), tid, b, p, ver))
            self._event(c, self._task(c, b, p, tid), "edited", cur["status"], ", ".join(sorted(rec)))
        self._tx(run)
        return self.get_task(b, p, tid)

    def provide_input(self, b, p, tid, body):
        """The founder supplies a piece of missing information (an `info` input). Founder-supplied, labelled as such."""
        self.store.get_project(b, p)
        ver, label, value = input_value_body(body)
        def run(c):
            cur = self._task(c, b, p, tid)
            if cur["status"] in ("approved", "cancelled"):
                raise Conflict("this task is closed")
            if cur["version"] != ver:
                raise Conflict(f"this task changed (version {cur['version']}); reload")
            hit = [it for it in cur["inputs"] if it["kind"] == "info" and it["label"] == label]
            if not hit:
                raise NotFound(f"information input '{label}' on this task")
            if value:
                hit[0]["value"] = value
            else:
                hit[0].pop("value", None)
            c.execute("UPDATE office_tasks SET inputs=?, version=version+1, updated_at=? WHERE id=? AND brand_id=? AND project_id=?"
                      " AND version=?", (json.dumps(cur["inputs"]), now(), tid, b, p, ver))
            self._event(c, self._task(c, b, p, tid), "input_provided", cur["status"], f"{label}: {'provided' if value else 'cleared'}")
        self._tx(run)
        return self.get_task(b, p, tid)

    def _check_refs(self, c, b, p, refs):
        out = []
        for r in refs:
            k, i = r["kind"], r["id"]
            if k == "plan":
                row = c.execute("SELECT number, status, revision FROM plans WHERE id=? AND brand_id=? AND project_id=?", (i, b, p)).fetchone()
                lbl = row and f"Plan {row['number']} ({row['status']}, revision {row['revision']})"
                extra = row and {"revision": row["revision"]}
            elif k == "direction":
                row = c.execute("SELECT number, status, revision FROM directions WHERE id=? AND brand_id=? AND project_id=?",
                                (i, b, p)).fetchone()
                lbl = row and f"Creative direction {row['number']} ({row['status']}, revision {row['revision']})"
                extra = row and {"revision": row["revision"]}
            elif k == "asset":
                ids = [x[0] for x in c.execute("SELECT id FROM assets WHERE brand_id=? AND project_id=? ORDER BY created_at", (b, p))]
                row = i in ids
                lbl, extra = row and f"Reference {ids.index(i) + 1}", {}
            elif k == "proposal":
                row = c.execute("SELECT status FROM proposals WHERE id=? AND brand_id=? AND project_id=?", (i, b, p)).fetchone()
                if row and row["status"] != "accepted":
                    raise Conflict(f"proposal {i} is {row['status']}; only an accepted proposal is a deliverable")
                lbl, extra = row and f"Accepted AI proposal {i}", {}
            elif k == "brief":
                row = c.execute("SELECT version FROM briefs WHERE version=? AND brand_id=? AND project_id=?", (i, b, p)).fetchone()
                lbl, extra = row and f"Brief version {i}", {}
            else:
                row = c.execute("SELECT title, status FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (i, b, p)).fetchone()
                if row and row["status"] != "approved":
                    raise Conflict(f"task {i} is not approved; its deliverables cannot be handed on yet")
                lbl, extra = row and f"Approved deliverables of “{row['title']}”", {}
            if not row:
                raise NotFound(f"{k} {i} in this project")
            out.append({"kind": k, "id": i, "label": lbl, **(extra or {})})
        return out

    def act(self, b, p, tid, body):
        self.store.get_project(b, p)
        a = action_body(body)
        def run(c):
            cur = self._task(c, b, p, tid)
            if cur["version"] != a["version"]:
                raise Conflict(f"this task changed (version {cur['version']}); reload")
            t = self._decorate(c, b, p, dict(cur))
            st, holder = cur["status"], t["holder"]
            fields, detail = {}, a["note"]
            if a["action"] == "start":
                if st not in ("open", "changes_requested"):
                    raise Conflict(f"a task that is {st.replace('_', ' ')} cannot be started")
                if t["blocked_by"]:
                    raise Conflict("waiting for: " + ", ".join(t["blocked_by"]) + " (dependencies must be approved first)")
                if t["missing"]:
                    raise Conflict("missing inputs: " + ", ".join(t["missing"]))
                new, ev = "in_progress", "started"
            elif a["action"] == "handoff":
                if st not in ("in_progress", "handed_off"):  # handed_off: a refreshed handoff (closeout R2)
                    raise Conflict("only a task in progress (or already handed off, to refresh it) can be handed off")
                self._need_inputs(t)
                if not a["deliverables"]:
                    raise v.ValidationError("a handoff names at least one deliverable: an existing record of this project")
                refs = self._check_refs(c, b, p, a["deliverables"])
                fields["handoff"] = json.dumps({"deliverables": refs, "note": a["note"], "at": now(),
                                                "holder": holder["assignee_label"]})
                new, ev = "handed_off", "handed_off"
            elif a["action"] in ("approve", "request_changes"):
                if st != "handed_off":
                    raise Conflict("only a handed-off task waits for your review")
                if a["action"] == "request_changes" and not a["note"]:
                    raise v.ValidationError("say what needs to change")
                if a["action"] == "approve":
                    self._need_inputs(t)
                    self._check_handed_off(c, b, p, cur["handoff"])
                fields["review_note"] = a["note"]
                new, ev = ("approved", "approved") if a["action"] == "approve" else ("changes_requested", "changes_requested")
            elif a["action"] == "complete":
                if holder["assignee_kind"] != "founder":
                    raise Conflict(f"this task is held by {holder['assignee_label']}; it is handed off and reviewed, not "
                                   "completed directly")
                if st != "in_progress":
                    raise Conflict("start the task before completing it")
                if a["deliverables"]:
                    raise v.ValidationError("deliverable references belong to a handoff")
                self._need_inputs(t)
                new, ev = "approved", "completed"
            else:
                if st in ("approved", "cancelled"):
                    raise Conflict("this task is closed")
                new, ev = "cancelled", "cancelled"
            sets = "".join(f", {k}=?" for k in fields)
            n = c.execute(f"UPDATE office_tasks SET status=?{sets}, version=version+1, updated_at=? WHERE id=? AND brand_id=?"
                          " AND project_id=? AND version=?", (new, *fields.values(), now(), tid, b, p, a["version"])).rowcount
            if n != 1:
                raise Conflict("this task changed; reload")
            self._event(c, self._task(c, b, p, tid), ev, st, detail)
        self._tx(run)
        return self.get_task(b, p, tid)

    @staticmethod
    def _need_inputs(t):
        """Closeout R4: an input that is missing now (for example information cleared after start) blocks handoff,
        approval and completion exactly as it blocks start."""
        if t["missing"]:
            raise Conflict("missing inputs: " + ", ".join(t["missing"]))

    MUTABLE = ("plan", "direction")

    def _check_handed_off(self, c, b, p, handoff):
        """Closeout R2: approval reviews exactly what was handed off. A mutable deliverable that changed since the
        handoff (or whose handed-off revision is unknown) needs a refreshed handoff first."""
        now_refs = self._check_refs(c, b, p, [{"kind": r["kind"], "id": r["id"]} for r in handoff["deliverables"]])
        changed = [n["label"] for r, n in zip(handoff["deliverables"], now_refs)
                   if r["kind"] in self.MUTABLE and r.get("revision") != n.get("revision")]
        if changed:
            raise Conflict("changed since the handoff: " + ", ".join(changed) + ". Record a refreshed handoff of the current "
                           "revision, then review it")

    def records(self, b, p):
        """Existing records of this project a handoff can name as deliverables (nothing else can be named)."""
        with self.store._conn() as c:
            out = [{"kind": "plan", "id": r["id"], "label": f"Plan {r['number']} ({r['status']}, revision {r['revision']})"}
                   for r in c.execute("SELECT id, number, status, revision FROM plans WHERE brand_id=? AND project_id=? AND status"
                                      " IN ('draft','approved') ORDER BY number", (b, p))]
            out += [{"kind": "direction", "id": r["id"], "label": f"Creative direction {r['number']} ({r['status']})"}
                    for r in c.execute("SELECT id, number, status FROM directions WHERE brand_id=? AND project_id=? AND status"
                                       " IN ('draft','approved') ORDER BY number", (b, p))]
            out += [{"kind": "brief", "id": r[0], "label": f"Brief version {r[0]}"} for r in c.execute(
                "SELECT max(version) FROM briefs WHERE brand_id=? AND project_id=? HAVING max(version) IS NOT NULL", (b, p))]
            out += [{"kind": "asset", "id": r["id"], "label": f"Reference {k + 1}"} for k, r in enumerate(c.execute(
                "SELECT id FROM assets WHERE brand_id=? AND project_id=? ORDER BY created_at", (b, p)).fetchall())]
            out += [{"kind": "proposal", "id": r["id"], "label": f"Accepted AI proposal {r['id']}"} for r in c.execute(
                "SELECT id FROM proposals WHERE brand_id=? AND project_id=? AND status='accepted' ORDER BY created_at", (b, p))]
            out += [{"kind": "task", "id": r["id"], "label": f"Approved deliverables of “{r['title']}”"} for r in c.execute(
                "SELECT id, title FROM office_tasks WHERE brand_id=? AND project_id=? AND status='approved' ORDER BY created_at", (b, p))]
        return out

    # ----- state of play (pure reading of stored records)
    def state_of_play(self, b, p):
        pr = self.store.get_project(b, p)
        with self.store._conn() as c:
            return self._state(c, b, p, pr)

    def _state(self, c, b, p, pr):
        items, pending, missing = [], [], []
        def add(key, label, states, detail, record=None):
            hold = self.holder(c, b, p, key) if key in RESP_LABEL else None
            st = set(states)
            if hold and hold["mode"] in ("delegated", "shared"):
                st.add("delegated")
            items.append({"key": key, "label": label, "states": [s for s in STATES if s in st], "detail": detail,
                          "record": record, "holder": hold})
        brief = c.execute("SELECT max(version) FROM briefs WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        add("brief", "Brief", ["available"] if brief else ["missing"], f"version {brief}" if brief else "no brief recorded",
            {"kind": "brief", "version": brief} if brief else None)
        drs = c.execute("SELECT id, number, status FROM directions WHERE brand_id=? AND project_id=? ORDER BY number", (b, p)).fetchall()
        ds = {r["status"] for r in drs}
        st, det = [], []
        appr = [r for r in drs if r["status"] == "approved"]
        if appr:
            st += ["available", "approved", "locked"]
            det.append(f"direction {appr[0]['number']} approved")
        draft_d = [r for r in drs if r["status"] == "draft"]
        if draft_d:
            st.append("proposed")
            det.append(f"direction {draft_d[0]['number']} is a draft awaiting your approval")
            pending.append({"kind": "direction_draft", "label": f"Approve or discard creative direction {draft_d[0]['number']}",
                            "ref": {"kind": "direction", "id": draft_d[0]["id"]}})
        sup = sum(r["status"] == "superseded" for r in drs)
        if sup:
            st.append("superseded")
            det.append(f"{sup} earlier direction{'s' if sup > 1 else ''} superseded")
        disc = sum(r["status"] == "discarded" for r in drs)
        if disc:
            det.append(f"{disc} draft{'s' if disc > 1 else ''} discarded")
        if not appr:  # the approved direction is what plans pin; a draft alone leaves it missing
            st.append("missing")
        add("creative_direction", "Creative direction", st, "; ".join(det) or "no direction recorded",
            {"kind": "direction", "id": (appr or draft_d)[0]["id"]} if (appr or draft_d) else None)

        pls = c.execute("SELECT id, number, status, revision, content, sources FROM plans WHERE brand_id=? AND project_id=?"
                        " ORDER BY number", (b, p)).fetchall()
        draft = next((r for r in pls if r["status"] == "draft"), None)
        approved = next((r for r in pls if r["status"] == "approved"), None)
        cur = draft or approved
        st, det = [], []
        if approved:
            st += ["available", "approved", "locked"]
            det.append(f"plan {approved['number']} approved")
        if draft:
            st += ["available", "proposed"]
            det.append(f"plan {draft['number']} draft (revision {draft['revision']}) not approved")
            pending.append({"kind": "plan_draft", "label": f"Approve plan {draft['number']} when it is ready",
                            "ref": {"kind": "plan", "id": draft["id"]}})
        if any(r["status"] == "superseded" for r in pls):
            st.append("superseded")
            det.append(f"{sum(r['status'] == 'superseded' for r in pls)} superseded")
        if not cur:
            st.append("missing")
        if draft:
            from .planning import Planning
            pl = Planning(self.store)
            brand_, brief_, dir_ = pl._current(c, b, p)
            out = Planning.staleness(json.loads(draft["sources"]), Planning._pins(brand_, brief_, dir_))
            if out:
                det.append("potentially outdated: " + ", ".join(o["source"] for o in out) + " changed")
                pending.append({"kind": "plan_outdated", "label": f"Re-pin plan {draft['number']} (sources changed)",
                                "ref": {"kind": "plan", "id": draft["id"]}})
        add("plan", "Production plan", st, "; ".join(det) or "no plan recorded",
            {"kind": "plan", "id": cur["id"], "status": cur["status"], "revision": cur["revision"]} if cur else None)

        ct = json.loads(cur["content"]) if cur else None
        tf = ct["treatment"]["fields"] if ct else {}
        filled = [f for f, x in tf.items() if x["text"].strip()]
        lockf = [f for f, x in tf.items() if x.get("locked")]
        aif = [f for f, x in tf.items() if x.get("origin") in plan.AI_ORIGINS]
        st = ["available"] if filled else ["missing"]
        if lockf or (cur and cur["status"] == "approved" and filled):
            st.append("locked")
        if cur and cur["status"] == "approved" and filled:
            st.append("approved")
        add("treatment", "Creative treatment", st, (f"{len(filled)} of {len(tf)} fields written" if ct else "no plan")
            + (f"; {len(lockf)} locked" if lockf else "") + (f"; {len(aif)} from accepted AI proposals" if aif else ""))
        for key, label, (top, sk), noun in (("script", "Script", plan.SECTIONS["scenes"], "scene"),
                                            ("storyboard", "Storyboard", plan.SECTIONS["cards"], "card"),
                                            ("shot_list", "Shot list", plan.SECTIONS["shots"], "shot"),
                                            ("schedule", "Production schedule", plan.SECTIONS["tasks"], "task")):
            its = ct[top][sk] if ct else []
            lk = [i for i in its if i.get("locked")]
            ai = [i for i in its if i.get("origin") in plan.AI_ORIGINS]
            st = ["available"] if its else ["missing"]
            if lk or (cur and cur["status"] == "approved" and its):
                st.append("locked")
            if cur and cur["status"] == "approved" and its:
                st.append("approved")
            det = [f"{len(its)} {noun}{'' if len(its) == 1 else 's'}" if ct else "no plan"]
            if lk:
                det.append(f"{len(lk)} locked by you")
            if ai:
                det.append(f"{len(ai)} from accepted AI proposals")
            if key == "schedule":
                sug = [i for i in its if i.get("suggested_date")]
                undated = [i for i in its if not i.get("date") and not i.get("suggested_date")]
                if sug:
                    st.append("proposed")
                    det.append(f"{len(sug)} suggested date{'s' if len(sug) > 1 else ''} awaiting your approval")
                    for i in sug:
                        pending.append({"kind": "suggested_date", "label": f"Approve or dismiss the suggested date "
                                        f"{i['suggested_date']} for “{i['title'] or 'Untitled task'}”",
                                        "ref": {"kind": "plan", "id": cur["id"], "item": i["id"]}})
                if undated:
                    det.append(f"{len(undated)} without a date")
            add(key, label, st, "; ".join(det))

        refs = c.execute("SELECT a.id, (SELECT count(*) FROM jobs j WHERE j.asset_id=a.id AND j.state='completed') AS done FROM assets a"
                         " WHERE a.brand_id=? AND a.project_id=?", (b, p)).fetchall()
        done = sum(1 for r in refs if r["done"])
        add("references", "Reference footage", ["available"] if refs else ["missing"],
            f"{len(refs)} uploaded, {done} measured" if refs else "no reference uploaded")

        props_ = c.execute("SELECT id, status FROM proposals WHERE brand_id=? AND project_id=? ORDER BY created_at", (b, p)).fetchall()
        cnt = {s: sum(r["status"] == s for r in props_) for s in ("proposed", "accepted", "rejected", "invalid")}
        rej = c.execute("SELECT count(*) FROM rejected_ops WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        st = (["proposed"] if cnt["proposed"] else []) + (["rejected"] if cnt["rejected"] or rej else [])
        for r in props_:
            if r["status"] == "proposed":
                pending.append({"kind": "proposal", "label": f"Review AI proposal {r['id']}", "ref": {"kind": "proposal", "id": r["id"]}})
        items.append({"key": "proposals", "label": "AI proposals", "states": [s for s in STATES if s in st],
                      "detail": (", ".join(f"{n} {s}" for s, n in cnt.items() if n) or "none") +
                      (f"; {rej} rejected change{'s' if rej != 1 else ''} remembered" if rej else ""), "record": None, "holder": None})

        for key in ("footage_capture", "b_roll_selection", "editing", "sound", "colour", "graphics", "final_approval"):
            det = "always yours (final approval is never delegated)" if key == "final_approval" else \
                "no record type in the app yet (production is not built)"
            add(key, RESP_LABEL[key], [], det)

        tasks = self.list_tasks(b, p)
        counts = {s: sum(t["status"] == s for t in tasks) for s in TASK_STATUSES}
        counts["blocked"] = sum(t["blocked"] for t in tasks)
        for t in tasks:
            if t["status"] == "handed_off":
                pending.append({"kind": "task_review", "label": f"Review the handoff of “{t['title']}” from {t['holder']['assignee_label']}",
                                "ref": {"kind": "task", "id": t["id"]}})
            if t["status"] in ("open", "changes_requested", "in_progress"):
                for m in t["missing"]:
                    missing.append({"label": m, "for": t["title"], "ref": {"kind": "task", "id": t["id"]}})
        return {"project": {"id": p, "name": pr["name"]}, "items": items, "pending": pending, "missing": missing,
                "tasks": counts, "vocabulary": list(STATES),
                "basis": "Derived by Content Warrior from stored records only. No AI is involved."}

    def compact(self, b, p, limit=2048):
        """A short text view of the state of play for the Creative Partner's discussion context (≤ `limit` bytes)."""
        s = self.state_of_play(b, p)
        lines = []
        for it in s["items"]:
            hold = it.get("holder")
            who = f"; held by {hold['assignee_label']} ({hold['mode']})" if hold and hold["recorded"] else ""
            if not it["states"] and not who:
                continue
            lines.append(f"{it['label']}: {', '.join(it['states']) or 'not tracked'} — {it['detail']}{who}")
        if s["pending"]:
            lines.append("Pending founder decisions: " + "; ".join(x["label"] for x in s["pending"][:8]))
        if s["missing"]:
            lines.append("Missing information: " + "; ".join(f"{m['label']} (for {m['for']})" for m in s["missing"][:8]))
        t = s["tasks"]
        if any(t.values()):
            lines.append("Production tasks: " + ", ".join(f"{n} {k.replace('_', ' ')}" for k, n in t.items() if n))
        out, more = [], "(more in the Production office)"
        for ln in lines:
            if len(json.dumps(out + [ln, more], ensure_ascii=False).encode()) > limit:
                out.append(more)
                break
            out.append(ln)
        return out

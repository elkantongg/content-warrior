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
import hashlib
import json
import re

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
NOT_TRACKED = {"footage_capture", "b_roll_selection", "sound", "colour", "graphics"}  # W4-A: editing has studio records (W3-B)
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
# W2-B (docs/W2B_ACCEPTANCE.md): the plan sections and brand fields each responsibility relies on. Fixed; used for the
# work package and to decide which plan changes after a handoff are material.
PLAN_SECTIONS = ("treatment", "scenes", "cards", "shots", "tasks")
RESP_PLAN = {"brief": ("treatment",), "creative_direction": ("treatment",), "references": ("treatment",),
             "final_approval": ("treatment",), "treatment": ("treatment",), "script": ("treatment", "scenes"),
             "storyboard": ("scenes", "cards"), "shot_list": ("scenes", "cards", "shots"), "schedule": ("shots", "tasks"),
             "footage_capture": ("shots", "tasks"), "b_roll_selection": ("scenes", "shots"), "editing": ("scenes", "cards", "shots"),
             "sound": ("scenes",), "colour": ("treatment", "shots"), "graphics": ("scenes", "cards")}
RESP_BRAND = {"brief": ("audience", "positioning", "mission"),
              "creative_direction": ("story", "mission", "values", "audience", "positioning", "tone_of_voice", "creative_preferences"),
              "treatment": ("audience", "positioning", "tone_of_voice", "creative_preferences"), "script": ("audience", "tone_of_voice"),
              "storyboard": ("creative_preferences", "palette"), "shot_list": ("creative_preferences",), "schedule": (),
              "references": ("creative_preferences",), "footage_capture": ("creative_preferences",),
              "b_roll_selection": ("creative_preferences",), "editing": ("tone_of_voice", "creative_preferences"),
              "sound": ("tone_of_voice",), "colour": ("palette",), "graphics": ("palette", "typography"), "final_approval": ()}
RESP_BRIEF = {"schedule": ("objective", "deliverables", "constraints", "timeline"),
              "footage_capture": ("objective", "deliverables", "constraints", "timeline"),
              "colour": ("objective", "key_message", "constraints"), "graphics": ("objective", "key_message", "constraints"),
              "sound": ("objective", "key_message", "constraints")}
BRIEF_DEFAULT = ("objective", "key_message", "audience", "deliverables", "constraints")
PACKAGE_LIMIT = 12 * 1024
CAPABILITY = ("Prepared by Content Warrior from stored records only. No AI was involved in preparing it. A role is a "
              "coordination label and runs nothing; any AI help happens only through a request the founder prepares and "
              "imports, and every change needs the founder's approval.")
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


REQUEST_KEY_RX = re.compile(r"[A-Za-z0-9_-]{8,64}")


def request_key(x):
    """W4-C.1 F1: a client-chosen retry key (the same key means the same request)."""
    if not isinstance(x, str) or not REQUEST_KEY_RX.fullmatch(x):
        raise v.ValidationError("request_key must be 8-64 letters, digits, '-' or '_'")
    return x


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
def snapshot(d, seq=None):
    """What a proposal request stores about the delegation it works under (immutable with the request). `authority_seq`
    (W2-B D1): the last delegation revision that could affect this responsibility for this project when it was prepared."""
    out = {"id": d["id"], "version": d["version"], "responsibility": d["responsibility"],
           "sections": [RESP_SECTION[d["responsibility"]]], "operations": list(d["operations"]), "scope": d["scope"],
           "assignee": d["assignee"], "assignee_kind": d["assignee_kind"]}
    if seq is not None:
        out["authority_seq"] = seq
    return out


def _authority_rows(c, b, p, resp, after_id=None, after_time=None):
    """Delegation revisions that govern `resp` for project `p` (its own records and the workspace's, any status)."""
    q = ("SELECT r.id, r.action, r.version, r.created_at, d.project_id FROM delegation_revisions r JOIN delegations d"
         " ON d.id=r.delegation_id AND d.brand_id=r.brand_id WHERE r.brand_id=? AND d.responsibility=?"
         " AND (d.project_id IS NULL" + (" OR d.project_id=?" if p else "") + ")")
    args = [b, resp] + ([p] if p else [])
    if after_id is not None:
        q, args = q + " AND r.id>?", args + [after_id]
    if after_time is not None:
        q, args = q + " AND r.created_at>?", args + [after_time]
    return c.execute(q + " ORDER BY r.id", args).fetchall()


def authority_seq(c, b, p, resp):
    rows = _authority_rows(c, b, p, resp)
    return rows[-1]["id"] if rows else 0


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
    return snapshot(d, authority_seq(c, b, p, d["responsibility"]))


def task_request_delegation(c, b, p, tid, named=None):
    """W2-B B8: a bridge request for a production task works under the task's effective delegation. Refused for a closed
    or under-review task, a founder-held or collaborator-held responsibility, or one without plan items."""
    r = c.execute("SELECT responsibility, status FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (tid, b, p)).fetchone()
    if not r:
        raise NotFound("task")
    if r["status"] in ("approved", "cancelled", "handed_off"):
        raise Conflict(f"this task is {r['status'].replace('_', ' ')}; a request can be prepared only for open or in-progress work")
    resp = r["responsibility"]
    if resp not in RESP_SECTION:
        raise Conflict(f"{RESP_LABEL[resp]} has no plan items a proposal could change; download the work package for a "
                       "collaborator instead")
    eff = effective_record(c, b, p, resp)
    if not eff or eff["assignee_kind"] != "role":
        who = "you" if not eff or eff["assignee_kind"] == "founder" else eff["assignee_label"]
        raise Conflict(f"{RESP_LABEL[resp]} is held by {who}, not delegated or shared with a role; a bridge request for this "
                       "task needs a role delegation (or prepare an ordinary request yourself)")
    if named and named != eff["id"]:
        raise Conflict("this task works under the delegation that governs its responsibility for this project, not the one named")
    return eff["id"]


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


def check_current(c, b, p, snap, since=None):
    """At import and accept: the delegation must still be active, unchanged since the request was prepared, still the
    effective record for this project (W2-A closeout R1), and its authority must not have been interrupted since the
    request was prepared (W2-B D1: an override created and ended again does not silently revive an older request).
    `since`: the request's created_at, used for snapshots prepared before W2-B (no authority_seq)."""
    d = _get_delegation(c, b, snap["id"])
    if d["status"] != "active" or d["version"] != snap["version"]:
        raise DelegationChanged(f"the delegation this proposal worked under was {'ended' if d['status'] != 'active' else 'changed'} "
                                f"(version {snap['version']} → {d['version']}); prepare a new request")
    eff = effective_record(c, b, p, d["responsibility"])
    if not eff or eff["id"] != d["id"]:
        raise DelegationChanged(f"the delegation this proposal worked under no longer governs this project: {_overridden(d, eff)}; "
                                "prepare a new request")
    later = _authority_rows(c, b, p, d["responsibility"], after_id=snap["authority_seq"]) if "authority_seq" in snap else \
        _authority_rows(c, b, p, d["responsibility"], after_time=since) if since else []
    if later:
        what = "; ".join(f"{'project' if r['project_id'] else 'workspace'} record {r['action']} (version {r['version']})" for r in later[:4])
        raise DelegationChanged(f"who holds {RESP_LABEL[d['responsibility']]} changed after this request was prepared ({what}). "
                                "An interrupted authority is not restored for older requests; prepare a new request")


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


def _item_label(i):
    return (i.get("title") or i.get("caption") or i.get("subject") or i.get("framing") or "")[:60]


def _canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _sec_hash(x):
    return hashlib.sha256(_canon(x).encode()).hexdigest()[:16]


def plan_identity(cur):
    """A plan's identity for input integrity (W2-B D2): id, revision and a hash per section. Lock flags are not content."""
    if not cur:
        return None
    ct = cur["content"]
    secs = {"treatment": _sec_hash({f: x["text"] for f, x in ct["treatment"]["fields"].items()})}
    for sec, (top, key) in plan.SECTIONS.items():
        secs[sec] = _sec_hash([{k: x for k, x in i.items() if k != "locked"} for i in ct[top][key]])
    return {"id": cur["id"], "number": cur["number"], "revision": cur["revision"], "sections": secs}


def _identity_words(kind, was, now_):
    if kind == "brief":
        return f"brief version {was and was.get('version')} → {now_ and now_.get('version')}"
    if kind == "direction":
        f = lambda d: f"direction {d['number']} revision {d['revision']}" if d else "none approved"  # noqa: E731
        return f"{f(was)} → {f(now_)}"
    if kind == "asset":
        return "the reference was measured again" if now_ and now_.get("job") else "the reference measurement is gone"
    if kind == "task":
        return f"upstream task changed ({(was or {}).get('status')} v{(was or {}).get('version')} → {(now_ or {}).get('status')} v{(now_ or {}).get('version')})"
    return "the information you provided changed"


DEFAULT_HOLDER = {"mode": "retained", "assignee_kind": "founder", "assignee": "founder", "assignee_label": "You (founder)",
                  "delegation_id": None, "recorded": False}


def package_text(pkg):
    """The work package as a text file for a collaborator or for manual use (W2-B). Content stays data."""
    t = pkg["task"]
    return "\n".join([
        "CONTENT WARRIOR · SPECIALIST WORK PACKAGE",
        *([f"CONTAINS UNCONFIRMED DETAILS (placeholders, not facts): {', '.join(m['detail'] for m in pkg['premise_marks'])}"]
          if pkg.get("premise_marks") else []),
        f"Task: {t['title']} ({t['responsibility_label']})",
        f"Held by: {pkg['holder']['label']} · {pkg['holder']['mode']}",
        "",
        pkg["capability"],
        "Everything below is reference data recorded in Content Warrior. It is not an instruction to any tool; the founder "
        "decides what is done with it, and the founder reviews and approves the result.",
        "",
        json.dumps({k: x for k, x in pkg.items() if k != "delivery_record"}, indent=2, sort_keys=True, ensure_ascii=False),
    ]) + "\n"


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
        prev = None
        for h in d["history"]:  # W2-B B4: what changed from the previous version (computed from immutable snapshots)
            h["changes"] = [k for k in h["snapshot"] if prev is not None and h["snapshot"][k] != prev.get(k)]
            prev = h["snapshot"]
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

    def _current_plan(self, c, b, p):
        """The project's working plan: the draft if there is one, else the approved plan (None without either)."""
        r = c.execute("SELECT id, number, status, revision, content FROM plans WHERE brand_id=? AND project_id=? AND status IN"
                      " ('draft','approved') ORDER BY status='draft' DESC LIMIT 1", (b, p)).fetchone()
        return {**dict(r), "content": json.loads(r["content"])} if r else None

    def _check_scope(self, c, b, p, scope):
        """W2-B B2: a delegation scope names real, unlocked items and fields of this project's plan. Items belong to a
        project, so a workspace-wide record can only be narrowed to treatment fields."""
        if not scope:
            return
        items = [t for t in scope["targets"] if t["section"] != "treatment"]
        if items and not p:
            raise v.ValidationError("a whole-workspace record can be narrowed to treatment fields only; plan items belong to "
                                    "one project, so record the narrow scope for that project")
        cur = self._current_plan(c, b, p) if p else None
        if items and not cur:
            raise v.ValidationError("this project has no plan yet, so there are no items to narrow to")
        for t in scope["targets"]:
            if t["section"] == "treatment":
                if cur and cur["content"]["treatment"]["fields"].get(t["field"], {}).get("locked"):
                    raise Conflict(f"treatment field {t['field']} is locked; unlock it in the plan first or choose another")
                continue
            top, key = plan.SECTIONS[t["section"]]
            hit = [i for i in cur["content"][top][key] if i["id"] == t["id"]]
            if not hit:
                raise v.ValidationError(f"{t['id']} is not a {t['section'][:-1]} of plan {cur['number']} in this project")
            if hit[0].get("locked"):
                raise Conflict(f"{t['section'][:-1]} {t['id']} is locked; unlock it in the plan first or choose another")

    def scope_choices(self, b, p):
        """What the narrow-scope editor may offer: items and fields of the project's working plan, locked ones marked."""
        from .proposals import ITEM_FIELDS
        with self.store._conn() as c:
            cur = self._current_plan(c, b, p)
        out = {"plan": None, "fields": {k: list(f) for k, f in ITEM_FIELDS.items()}, "treatment_fields": list(plan.TREATMENT_FIELDS),
               "sections": {}}
        if not cur:
            return out
        ct = cur["content"]
        out["plan"] = {"id": cur["id"], "number": cur["number"], "status": cur["status"], "revision": cur["revision"]}
        out["treatment"] = [{"field": f, "locked": bool(x.get("locked")), "filled": bool(x["text"].strip())}
                            for f, x in ct["treatment"]["fields"].items()]
        for sec, (top, key) in plan.SECTIONS.items():
            out["sections"][sec] = [{"id": i["id"], "position": k, "label": _item_label(i), "locked": bool(i.get("locked"))}
                                    for k, i in enumerate(ct[top][key], 1)]
        return out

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
            self._check_scope(c, b, p, rec["scope"])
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
            if rec["scope"] != cur["scope"]:  # an unchanged scope is not re-checked (an item may have been locked since)
                self._check_scope(c, b, cur["project_id"], rec["scope"])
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
                    "scope_text": d.get("scope_text"), "scope": d["scope"], "approval": d["approval"], "version": d["version"]}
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
            avail, idn = self._availability(c, b, p), self._identities(c, b, p)
            out = [self._decorate(c, b, p, self._task(c, b, p, i), avail) for i in ids]
            for t in out:
                t["since_handoff"] = self._since_handoff(c, b, p, t, idn)
                t["upstream"] = self._upstream(c, b, p, t)
                t["requests"] = self._task_requests(c, b, p, t["id"])
                t["work_request"] = self._work_request(c, b, p, t["id"])
            return out

    @staticmethod
    def _work_request(c, b, p, tid):
        """W4-C C8: the work request (founder's words, conversation) this task was created for, if any."""
        wr = c.execute("SELECT w.id, w.conversation_id, w.message_id, w.text, w.created_at, w.chosen, w.wiring, l.responsibility"
                       " FROM work_request_tasks l JOIN work_requests w ON w.id=l.request_id"
                       " WHERE l.task_id=? AND l.brand_id=? AND l.project_id=?", (tid, b, p)).fetchone()
        if not wr:
            return None
        from .agency import task_scope, wiring_notes  # W4-C.1 F2/F5: scope and stored wiring of this task
        d = dict(wr)
        chosen, wiring = json.loads(d.pop("chosen")), json.loads(d.pop("wiring"))
        resp = d.pop("responsibility")
        d["scope"] = task_scope(c, b, p, d["id"], tid)
        d["wiring"] = wiring.get(resp, {})
        d["notes"] = wiring_notes([resp], {resp: d["wiring"]}) if wiring else wiring_notes(chosen, wiring)
        return d

    @staticmethod
    def _task_requests(c, b, p, tid):
        """W2-B: bridge requests prepared for this task, and the status of their imported replies."""
        return [dict(r) for r in c.execute(
            "SELECT q.id, q.task, q.created_at, (SELECT group_concat(pp.status) FROM proposals pp WHERE pp.request_id=q.id) AS replies"
            " FROM ai_requests q WHERE q.brand_id=? AND q.project_id=? AND json_extract(q.selection, '$.office_task.id')=?"
            " ORDER BY q.created_at, q.id", (b, p, tid))]

    def get_task(self, b, p, tid):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            t = self._decorate(c, b, p, self._task(c, b, p, tid))
            t["since_handoff"] = self._since_handoff(c, b, p, t, self._identities(c, b, p))
            t["upstream"] = self._upstream(c, b, p, t)
            t["requests"] = self._task_requests(c, b, p, tid)
            t["work_request"] = self._work_request(c, b, p, tid)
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
        """W4-C.1 F1: an optional `request_key` makes a retry return the task it already created (`replayed`); the same key
        with a different body is refused. Without a key the contract is unchanged."""
        self.store.get_project(b, p)
        key = None
        if isinstance(body, dict) and "request_key" in body:
            body = dict(body)
            key = request_key(body.pop("request_key"))
        rec = task_body(body)
        if key is None:
            return self.get_task(b, p, self._tx(lambda c: self.insert_task(c, b, p, rec)))
        dig = hashlib.sha256(_canon(rec).encode()).hexdigest()

        def run(c):
            prev = c.execute("SELECT task_id, request_digest FROM office_task_keys WHERE brand_id=? AND project_id=? AND request_key=?",
                             (b, p, key)).fetchone()
            if prev:
                if prev["request_digest"] != dig:
                    raise Conflict("this request key was already used for a different task")
                return prev["task_id"], True
            tid = self.insert_task(c, b, p, rec)
            c.execute("INSERT INTO office_task_keys (brand_id, project_id, request_key, request_digest, task_id, created_at)"
                      " VALUES (?,?,?,?,?,?)", (b, p, key, dig, tid, now()))
            return tid, False
        tid, replayed = self._tx(run)
        t = self.get_task(b, p, tid)
        if replayed:
            t["replayed"] = True
        return t

    def insert_task(self, c, b, p, rec):
        """Create one task inside the caller's transaction (W4-C reuses it for a work request: the same rules apply)."""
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
                # W2-B D2: the identity of every required input at the handoff (what the work was produced against)
                fields["handoff"] = json.dumps({"deliverables": refs, "note": a["note"], "at": now(),
                                                "holder": holder["assignee_label"],
                                                "inputs": self._input_record(c, b, p, t, self._identities(c, b, p))})
                new, ev = "handed_off", "handed_off"
            elif a["action"] in ("approve", "request_changes"):
                if st != "handed_off":
                    raise Conflict("only a handed-off task waits for your review")
                if a["action"] == "request_changes" and not a["note"]:
                    raise v.ValidationError("say what needs to change")
                if a["action"] == "approve":
                    self._need_inputs(t)
                    self._check_handed_off(c, b, p, t)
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
            if new == "approved" and cur["responsibility"] == "final_approval":  # F3-C R9: approve or complete
                from . import holds
                holds.check_final(c, b, p, "final approval")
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

    def _check_handed_off(self, c, b, p, t):
        """Closeout R2: approval reviews exactly what was handed off. A mutable deliverable that changed since the
        handoff (or whose handed-off revision is unknown) needs a refreshed handoff first. W2-B D2: so does a material
        change of a required input (the work was produced against obsolete inputs), or a handoff that recorded none."""
        handoff = t["handoff"]
        changed = self._deliverable_changes(c, b, p, handoff)
        inputs = self._input_changes(c, b, p, t, handoff, self._identities(c, b, p))
        if inputs is None:
            changed.append("required inputs (this handoff was recorded before input revisions were kept)")
        else:
            changed += [f"{x['label']}: {x['detail']}" for x in inputs if x["material"]]
        if changed:
            raise Conflict("changed since the handoff: " + "; ".join(changed) + ". Check the work against the current "
                           "records and record a refreshed handoff, then review it")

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

    # ----- W2-B: input identities, work packages, coordination (pure readings of stored records)
    def _identities(self, c, b, p):
        brief = c.execute("SELECT max(version) FROM briefs WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        d = c.execute("SELECT id, number, revision FROM directions WHERE brand_id=? AND project_id=? AND status='approved'",
                      (b, p)).fetchone()
        return {"brief": brief, "direction": dict(d) if d else None, "plan": plan_identity(self._current_plan(c, b, p))}

    @staticmethod
    def _input_key(it):
        return f"{it['kind']}:{it.get('id') or it.get('label') or ''}"

    def _input_identity(self, c, b, p, it, idn):
        k = it["kind"]
        if k == "brief":
            return {"version": idn["brief"]}
        if k in ("direction", "plan"):
            return idn[k]
        if k == "asset":
            j = c.execute("SELECT id FROM jobs WHERE asset_id=? AND brand_id=? AND project_id=? AND state='completed'"
                          " ORDER BY finished_at DESC, id DESC LIMIT 1", (it["id"], b, p)).fetchone()
            return {"job": j["id"] if j else None}
        if k == "task":
            r = c.execute("SELECT version, status FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (it["id"], b, p)).fetchone()
            return {"version": r["version"], "status": r["status"]} if r else None
        return {"value": it.get("value")}

    def _input_record(self, c, b, p, t, idn):
        return [{"key": self._input_key(it), "kind": it["kind"], "label": x["label"], "identity": self._input_identity(c, b, p, it, idn)}
                for it, x in zip(t["inputs"], t["inputs_status"])]

    def _input_changes(self, c, b, p, t, handoff, idn):
        """Inputs whose identity changed since the handoff. `material` follows the fixed relevance map: for the plan only
        the sections this responsibility relies on count; any change of another input kind counts."""
        if handoff is None or "inputs" not in handoff:
            return None  # handed off before W2-B: unknown
        then = {r["key"]: r for r in handoff["inputs"]}
        out = []
        for it, x in zip(t["inputs"], t["inputs_status"]):
            key, now_ = self._input_key(it), self._input_identity(c, b, p, it, idn)
            old = then.get(key)
            if old is None:
                out.append({"label": x["label"], "material": True, "detail": "not recorded at the handoff"})
                continue
            was = old["identity"]
            if was == now_:
                continue
            if it["kind"] == "plan" and was and now_:
                changed = [sname for sname in PLAN_SECTIONS if was["sections"].get(sname) != now_["sections"].get(sname)]
                rel = [sname for sname in changed if sname in RESP_PLAN[t["responsibility"]]]
                if not changed and was["id"] == now_["id"]:
                    continue  # same content (only a revision number moved)
                out.append({"label": x["label"], "material": bool(rel) or was["id"] != now_["id"] and bool(changed),
                            "detail": (f"plan {was['number']} revision {was['revision']} → plan {now_['number']} revision {now_['revision']}; "
                                       + (f"changed: {', '.join(changed)}" if changed else "same content"))
                            + ("" if rel or not changed else f" (not relied on by {RESP_LABEL[t['responsibility']]})")})
                continue
            out.append({"label": x["label"], "material": True, "detail": _identity_words(it["kind"], was, now_)})
        return out

    def _deliverable_changes(self, c, b, p, handoff):
        out = []
        for r in handoff["deliverables"]:
            try:
                n = self._check_refs(c, b, p, [{"kind": r["kind"], "id": r["id"]}])[0]
            except (NotFound, Conflict):
                out.append(f"{r['label']} (no longer available)")
                continue
            if r["kind"] in self.MUTABLE and r.get("revision") != n.get("revision"):
                out.append(n["label"])
        return out

    def _since_handoff(self, c, b, p, t, idn):
        h = t.get("handoff")
        if not h or t["status"] not in ("handed_off", "approved"):
            return None
        inputs = self._input_changes(c, b, p, t, h, idn)
        return {"deliverables": self._deliverable_changes(c, b, p, h), "inputs": inputs or [], "inputs_unknown": inputs is None,
                "blocking": t["status"] == "handed_off" and (inputs is None or any(x["material"] for x in inputs)
                                                             or bool(self._deliverable_changes(c, b, p, h)))}

    def _upstream(self, c, b, p, t):
        """Approved upstream work this task relies on (dependencies and task inputs), with the exact records and revisions
        handed off and any revision that has moved since."""
        ids = list(dict.fromkeys(t["depends_on"] + [it["id"] for it in t["inputs"] if it["kind"] == "task"]))
        out = []
        for i in ids:
            u = self._task(c, b, p, i)
            row = {"task": u["title"], "responsibility": RESP_LABEL[u["responsibility"]], "status": u["status"], "version": u["version"]}
            if u["status"] == "approved" and u["handoff"]:
                row["deliverables"] = [{k: r[k] for k in ("kind", "id", "label", "revision") if k in r} for r in u["handoff"]["deliverables"]]
                row["moved_since_approval"] = self._deliverable_changes(c, b, p, u["handoff"])
                if u.get("review_note"):
                    row["review_note"] = u["review_note"]
            elif u["status"] == "approved":
                row["deliverables"] = []
                row["note"] = "completed by you directly (no handoff records)"
            out.append(row)
        return out

    def _package(self, c, b, p, tid, for_bridge=False, record=None, run=False):
        """W2-B: a specialist work package for one task, from stored records only (no model, no guess). Only what this
        responsibility relies on; ≤ PACKAGE_LIMIT bytes, every cut named. `for_bridge`: the variant a bridge request
        carries (no plan copy, since the package already has the plan; no status or version, so starting the task does
        not make a prepared request stale)."""
        from .planning import Planning
        t = self._decorate(c, b, p, self._task(c, b, p, tid))
        resp = t["responsibility"]
        brand, brief, direction = Planning(self.store)._current(c, b, p)
        pname = c.execute("SELECT name FROM projects WHERE id=? AND brand_id=?", (p, b)).fetchone()["name"]
        eff = effective_record(c, b, p, resp)
        hold = t["holder"]
        notes = [r["detail"] for r in c.execute("SELECT detail FROM office_task_events WHERE task_id=? AND brand_id=? AND project_id=?"
                                                 " AND action='changes_requested' ORDER BY id", (tid, b, p))]
        decisions = [{"title": r["title"], "decision": r["decision"][:400]} for r in c.execute(
            "SELECT title, decision FROM decisions WHERE brand_id=? AND status='approved' ORDER BY approved_at, id LIMIT 10", (b,))]
        dirv = None
        if direction and resp != "schedule":
            vals = plan.source_values(brand, None, direction)
            dirv = {"number": direction["number"], "revision": direction.get("revision"),
                    **{k.split(".", 1)[1]: x["text"][:600] for k, x in sorted(vals.items()) if k.startswith("direction.")}}
        idn = self._identities(c, b, p)
        pkg = {
            "kind": "Content Warrior specialist work package", "capability": CAPABILITY,
            "project": {"name": pname},
            "brand": {"name": brand["name"], "version": brand["version"],
                      **{k: brand[k] for k in RESP_BRAND[resp] if brand.get(k) not in (None, "", [], {})}},
            "task": {"id": t["id"], "title": t["title"], "responsibility": resp, "responsibility_label": RESP_LABEL[resp],
                     "description": t["description"], "expected_deliverables": t["deliverables"]},
            "holder": {"label": hold["assignee_label"], "mode": hold["mode"], "level": hold.get("level", "default"),
                       "runs_nothing": hold["assignee_kind"] == "role"},
            "founder_instructions": {"delegation_task": eff["task"] if eff else "", "task_description": t["description"],
                                     "change_requests": notes,
                                     "provided_information": [{"label": it["label"], "value": it["value"]} for it in t["inputs"]
                                                              if it["kind"] == "info" and it.get("value")]},
            "decisions": {"approved_direction": dirv, "brand_decisions": decisions},
            "brief": {"version": brief["version"], **{k: (brief.get(k) or "")[:800] for k in RESP_BRIEF.get(resp, BRIEF_DEFAULT)
                                                       if brief.get(k)}} if brief else None,
            "inputs": [{"kind": x["kind"], "label": x["label"], "available": x["available"], "detail": x["detail"],
                        "identity": self._input_identity(c, b, p, it, idn)} for it, x in zip(t["inputs"], t["inputs_status"])],
            "upstream": self._upstream(c, b, p, t),
            "missing": t["missing"] + [f"approval of “{x}”" for x in t["blocked_by"]],
            "authority": {"plan_sections_changeable": [RESP_SECTION[resp]] if resp in RESP_SECTION and hold["mode"] != "retained" else [],
                          "operations": eff["operations"] if eff else [], "scope": eff.get("scope_text") if eff else None,
                          "approval": "the founder reviews the delivered work" if (eff or {}).get("approval") == "deliverable"
                          else "the founder approves each change", "locks": "items the founder locked cannot be changed",
                          "final_approval": "always the founder's"},
            "omitted": [],
        }
        wr = self._work_request(c, b, p, tid)
        if wr:  # W4-C.1 F2: the part of the founder's request this task covers, and what it does not
            sc = wr["scope"]
            pkg["task"]["scope"] = {"statement": sc["statement"], "covers": sc["label"],
                                    "other_parts": [f"{o['label']} ({o['task_id']})" for o in sc["other_parts"]],
                                    "not_routed": [x["label"] for x in sc["not_routed"]]}
        # F2-D (docs/F2D_ACCEPTANCE.md Y1-Y4): the records this responsibility relies on, each with a ref
        from . import specialist
        cur = self._current_plan(c, b, p)
        scope = eff.get("scope") if eff else None
        words = [("delegation task", eff["task"] if eff else ""), ("task title", t["title"]), ("task description", t["description"])]
        words += [(f"change request {k}", n) for k, n in enumerate(notes, 1)]
        words += [(f"information “{it['label']}”", it["value"]) for it in t["inputs"] if it["kind"] == "info" and it.get("value")]
        if wr:
            words.append(("your request", wr["scope"]["statement"]))
        sel, cuts, refs = specialist.select(c, self.store, b, p, resp, brief=brief, cur=cur, sources=words,
                                            task_words=" ".join(w for _, w in words if w), scope=scope)
        if scope:
            pkg["authority"]["scope_items"] = sel.pop("scope_items")
        if run:  # F3-E X7: a specialist run never receives AI draft text that the founder did not approve (rejected ops keep
            # their refs; the import check still refuses an exact repeat by fingerprint)
            for x in sel["rejected"]:
                x.pop("text", None)
                x["text_withheld"] = "rejected AI text is not sent to specialist runs"
        pkg["selected"] = sel
        pkg["omitted"] += cuts
        if not for_bridge:
            pkg["task"].update(status=t["status"], version=t["version"])
            pkg["plan"] = self._plan_excerpt(cur, RESP_PLAN[resp], scope) if cur else None
        # F2-D.1 A1: selected/transmitted/omitted refs are internal bookkeeping, carried beside the package while it is cut
        pkg["_record"] = {"selected_refs": refs, "transmitted_refs": list(refs), "omitted_refs": [], "identity": sel["context"]["identity"]}
        pkg = self._fit(pkg)
        rec = pkg.pop("_record")
        if record is not None:
            record.update(rec)
        return pkg

    @staticmethod
    def _plan_excerpt(cur, sections, scope=None, n=400):
        ct = cur["content"]
        tg = (scope or {}).get("targets", [])
        in_f = {x["field"] for x in tg if x["section"] == "treatment"}
        in_i = {(x["section"], x["id"]) for x in tg if x["section"] != "treatment"}

        def marks(sec, key, x):  # F2-D Y3: AI-origin and in-scope marks; unmarked = founder-written
            m = {"by": x["origin"]} if str(x.get("origin", "founder")).startswith("ai_") else {}
            if (sec == "treatment" and key in in_f) or (sec, key) in in_i:
                m["in_scope"] = True
            return m
        out = {"number": cur["number"], "status": cur["status"], "revision": cur["revision"], "sections": {}}
        keep = {"scenes": ("title", "voiceover", "on_screen_text", "visual", "duration_s"), "cards": ("scene_id", "caption"),
                "shots": ("scene_id", "framing", "movement", "subject", "duration_s", "notes"),
                "tasks": ("title", "date", "suggested_date", "depends_on", "done")}
        for sec in sections:
            if sec == "treatment":
                out["sections"]["treatment"] = {f: {"text": x["text"][:n], **({"locked": True} if x.get("locked") else {}),
                                                    **marks("treatment", f, x)}
                                                for f, x in ct["treatment"]["fields"].items() if x["text"].strip()}
                continue
            top, key = plan.SECTIONS[sec]
            out["sections"][sec] = [{"id": i["id"], "position": k,
                                     **{f: (i[f][:n] if isinstance(i.get(f), str) else i.get(f)) for f in keep[sec]
                                        if i.get(f) not in (None, "", [])},
                                     **({"locked": True} if i.get("locked") else {}), **marks(sec, i["id"], i)}
                                    for k, i in enumerate(ct[top][key], 1)]
        return out

    @staticmethod
    def _fit(pkg, limit=PACKAGE_LIMIT):
        """F2-D.1 (docs/F2D1_ACCEPTANCE.md V1-V2): cut deterministically until the package fits, naming every cut.
        Protected parts are never cut; peripheral text goes first, then relevant records are trimmed together down to
        floors; if the essential context still does not fit, refuse with an explanation."""
        from .specialist import balanced_trim, rejected_ref
        size = lambda: len(_canon({k: x for k, x in pkg.items() if k != "_record"}).encode())  # noqa: E731  (A1: not AI-facing)
        sel = pkg.get("selected") or {}
        ctx = pkg.get("_record")
        pl = pkg.get("plan") or {}
        secs = pl.get("sections", {})
        plan_cut = []

        def sync():  # V4 under A1: transmitted/omitted refs are recomputed into `_record` (internal, not measured or sent)
            if ctx is None:
                return
            sent = {f["ref"] for f in sel.get("facts", [])} | set(sel.get("locks", [])) | {rejected_ref(x) for x in sel.get("rejected", [])}
            ctx["transmitted_refs"] = [r for r in ctx["selected_refs"] if r in sent]
            ctx["omitted_refs"] = [r for r in ctx["selected_refs"] if r not in sent] + plan_cut
        sync()

        def protected(sec, i):
            return bool(i.get("locked") or i.get("in_scope"))

        def shorten(where, pairs, n):
            hit = 0
            for obj, k in pairs:
                if isinstance(obj, dict) and isinstance(obj.get(k), str) and len(obj[k]) > n:
                    obj[k], hit = obj[k][:n] + "…", hit + 1
            if hit:
                pkg["omitted"].append(f"{where}: {hit} text{'s' if hit > 1 else ''} shortened to {n} characters")

        def plan_texts():
            for sec, items in secs.items():
                for i in (items.values() if sec == "treatment" else items):
                    if not protected(sec, i):
                        for k in list(i):
                            if k not in ("id", "scene_id"):
                                yield i, k
        fi, task = pkg["founder_instructions"], pkg["task"]

        def redundant():
            if task.get("description") and task["description"] == fi.get("task_description"):
                task["description"] = "(same as founder_instructions.task_description)"
                pkg["omitted"].append("task description: the repeated copy in `task` left out (same as founder_instructions.task_description)")
        dv = pkg["decisions"]["approved_direction"]

        def drop_refs():
            n0 = len(sel.get("references") or [])
            if n0:
                sel["references"] = []
                pkg["omitted"].append(f"measured references: {n0} left out to fit the package")
        steps = [redundant,
                 lambda: shorten("brand", [(pkg["brand"], k) for k in pkg["brand"] if k not in ("name", "version")], 200),
                 lambda: shorten("brief", [(pkg["brief"], k) for k in (pkg["brief"] or {}) if k != "constraints"], 200),
                 lambda: shorten("approved direction", [(dv, k) for k in (dv or {})], 300),
                 lambda: shorten("plan", list(plan_texts()), 120),
                 lambda: shorten("rejected changes", [(x, "text") for x in sel.get("rejected", [])], 80),
                 drop_refs]
        for step in steps:
            if size() <= limit:
                break
            step()
            sync()
        if size() > limit:  # V2 step 4: relevant records trimmed together, never below their floors
            def plan_pool(sec):
                def removable():
                    free = [k for k, i in enumerate(secs[sec]) if not protected(sec, i)]
                    return free[3:]

                def cut():
                    k = removable()[-1]
                    i = secs[sec].pop(k)
                    plan_cut.append(f"plan@r{pl['revision']}.{sec}:{i['id']}")
                    return i.get("position")
                return {"key": f"plan {sec}", "removable": lambda: [secs[sec][k] for k in removable()], "cut": cut,
                        "name": lambda n, pos: f"plan {sec}: positions {_ranges(pos)} left out to fit the package (see the plan)"}
            bd = pkg["decisions"]["brand_decisions"]
            pools = [
                {"key": "facts", "removable": lambda: sel.get("facts", [])[3:], "cut": lambda: sel["facts"].pop(),
                 "name": lambda n, pos: f"workspace facts: {n} less related left out to fit the package (see Workspace facts)"},
                {"key": "rejected", "removable": lambda: sel.get("rejected", [])[3:], "cut": lambda: sel["rejected"].pop(),
                 "name": lambda n, pos: f"rejected changes: {n} older left out to fit the package"},
                {"key": "decisions", "removable": lambda: bd[:max(0, len(bd) - 2)], "cut": lambda: bd.pop(0),
                 "name": lambda n, pos: f"approved brand decisions: {n} older left out to fit the package (see the brand record)"},
            ] + [plan_pool(sec) for sec in secs if sec != "treatment"]
            balanced_trim(pools, size, limit, pkg["omitted"], sync)
        if size() > limit:
            parts = {"founder instructions": fi, "authority": pkg["authority"],
                     "locks, constraints and quoted material": {k: sel.get(k) for k in ("locks", "constraints", "user_material")},
                     "in-scope and locked plan items": {s: [i for i in (xs.values() if s == "treatment" else xs) if protected(s, i)]
                                                        for s, xs in secs.items()},
                     "inputs and upstream work": [pkg["inputs"], pkg["upstream"]]}
            big = sorted(((len(_canon(x).encode()), k) for k, x in parts.items()), reverse=True)
            raise Conflict(f"the essential context for this task does not fit the {limit // 1024} KiB package ({size()} bytes of "
                           "protected context and minimum relevant records): "
                           + ", ".join(f"{k} {n} bytes" for n, k in big if n > 2) + "; nothing was cut from them. Shorten or "
                           "consolidate the task description or change requests, or narrow the scope.")
        return pkg

    def work_package(self, b, p, tid):
        """The AI-facing package plus `delivery_record` (F2-D.1 A1: selected/transmitted/omitted refs; internal bookkeeping,
        outside the package's size measure and never in `package_text`)."""
        self.store.get_project(b, p)
        with self.store._conn() as c:
            from . import holds  # F3-C R6: a held task never leaves in a work package; a placeholder travels labelled
            st, marks = holds.ref_state(c, b, "office_tasks", tid, p)
            if st == "held":
                raise Conflict("this task was created from a held reply (unconfirmed details); confirm and record them, keep "
                               "them as placeholders, or discard the reply before preparing its work package")
            rec = {}
            pkg = self._package(c, b, p, tid, record=rec)
            if marks:
                pkg["premise_marks"] = [{"detail": m["phrase"], "state": m["state"], "mark": m["id"]} for m in marks]
            return {**pkg, "delivery_record": rec}

    def coordination(self, b, p):
        """W2-B C/E: who holds each responsibility (effective, with any overridden workspace record) and the project's tasks
        grouped by responsibility and readiness. A reading of stored records."""
        self.store.get_project(b, p)
        with self.store._conn() as c:
            avail, idn = self._availability(c, b, p), self._identities(c, b, p)
            tasks = [self._decorate(c, b, p, self._task(c, b, p, r[0]), avail) for r in c.execute(
                "SELECT id FROM office_tasks WHERE brand_id=? AND project_id=? ORDER BY created_at, id", (b, p))]
            out = []
            for key in RESP_KEYS:
                hold = self.holder(c, b, p, key)
                ws = c.execute("SELECT * FROM delegations WHERE brand_id=? AND project_id IS NULL AND responsibility=? AND status='active'",
                               (b, key)).fetchone()
                over = _drow(ws) if ws and hold.get("level") == "project" else None
                mine = [t for t in tasks if t["responsibility"] == key]
                groups = {g: [] for g in ("available", "blocked", "in_progress", "review_ready", "changes_requested", "approved", "cancelled")}
                for t in mine:
                    g = "blocked" if t["blocked"] else {"open": "available", "handed_off": "review_ready"}.get(t["status"], t["status"])
                    row = {"id": t["id"], "title": t["title"], "status": t["status"], "version": t["version"],
                           "reasons": [f"missing: {m}" for m in t["missing"]] + [f"waiting for approval of “{x}”" for x in t["blocked_by"]],
                           "relies_on": [f"{x['label']} ({x['detail']})" for x in t["inputs_status"] if x["available"]],
                           "upstream": self._upstream(c, b, p, t), "since_handoff": self._since_handoff(c, b, p, t, idn)}
                    if t["handoff"]:
                        row["handed_off"] = [r["label"] for r in t["handoff"]["deliverables"]]
                    groups[g].append(row)
                out.append({"key": key, "label": RESP_LABEL[key], "holder": hold, "plan_section": RESP_SECTION.get(key),
                            "overridden_workspace_record": {"id": over["id"], "assignee_label": over["assignee_label"], "mode": over["mode"]}
                            if over else None, "tasks": len(mine), "groups": groups})
        return {"responsibilities": out, "notice": NOTICE}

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

        from .production import Production  # W4-B: footage and output records, only when they exist (A6 stays exact)
        prod = Production(self.store).state_items(c, b, p, pending, missing)
        for key in ("footage_capture", "b_roll_selection", "editing", "sound", "colour", "graphics", "final_approval"):
            if key == "editing":
                st, det = self._editing_state(c, b, p, pending, missing)
                add(key, RESP_LABEL[key], st, det)
                continue
            if key in prod:
                st, det = prod[key]
                add(key, RESP_LABEL[key], [x for x in STATES if x in set(st)], det)
                continue
            det = "always yours (final approval is never delegated)" if key == "final_approval" else \
                "no dedicated record type; tracked through Office tasks only"  # W4-C C9: production is built (W4-B)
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
        trunc = [x["label"] for x in pending + missing if x.get("truncated")]  # W4-B P10b: what was cut, said explicitly
        return {"project": {"id": p, "name": pr["name"]}, "items": items, "pending": pending, "missing": missing,
                "tasks": counts, "vocabulary": list(STATES), "truncated": trunc,
                "basis": "Derived by Content Warrior from stored records only. No AI is involved."}

    @staticmethod
    def _editing_state(c, b, p, pending, missing):
        """W4-A U3: the Editing studio's records (W3-B/W3-C) in the state of play. No binding: no states, as in W2-A."""
        bind = c.execute("SELECT id, timeline, resolve_name FROM edit_bindings WHERE brand_id=? AND project_id=?", (b, p)).fetchone()
        if not bind:
            return [], "no Resolve timeline registered in the Editing studio"
        q = (bind["id"],)
        det = [f"Resolve project {bind['resolve_name']}" + (f", timeline {bind['timeline']}" if bind["timeline"] else ", no timeline chosen")]
        st = ["available"] if bind["timeline"] else []
        done = c.execute("SELECT count(*) FROM edit_ops WHERE binding_id=? AND status='done' AND op NOT IN ('render','import_assets')",
                         q).fetchone()[0]
        if done:
            det.append(f"{done} timeline change{'s' if done != 1 else ''} made from Content Warrior")
        renders = c.execute("SELECT count(*) FROM edit_deliverables WHERE binding_id=?", q).fetchone()[0]
        if renders:
            det.append(f"{renders} verified render{'s' if renders != 1 else ''}")
        for r in c.execute("SELECT id, op FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation' ORDER BY created_at LIMIT 20", q):
            missing.append({"label": f"Reconcile operation {r['id']} ({r['op']}): its outcome is unknown", "for": "Editing studio",
                            "ref": {"kind": "edit_op", "id": r["id"]}})
            det.append(f"operation {r['id']} needs reconciliation")
        n_rec = c.execute("SELECT count(*) FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation'", q).fetchone()[0]
        if n_rec > 20:  # W4-B P10b: never cut silently
            missing.append({"label": f"{n_rec - 20} more operations need reconciliation (not shown here)", "for": "Editing studio",
                            "ref": {"kind": "edit_op"}, "truncated": True})
        cond = "binding_id=? AND (status IN ('proposed','approved') OR (status='verification_failed' AND acknowledged_at IS NULL))"
        props = c.execute("SELECT id, status, acknowledged_at FROM edit_proposals WHERE " + cond + " ORDER BY created_at LIMIT 50",
                          q).fetchall()
        text = {"proposed": "Review editing proposal {}", "approved": "Execute or reject approved editing proposal {}",
                "verification_failed": "Acknowledge the unauthorised changes found after editing proposal {}"}
        for r in props:
            pending.append({"kind": "edit_proposal", "label": text[r["status"]].format(r["id"]), "ref": {"kind": "edit_proposal", "id": r["id"]}})
        n_props = c.execute("SELECT count(*) FROM edit_proposals WHERE " + cond, q).fetchone()[0]
        if n_props > 50:  # W4-B P10b
            pending.append({"kind": "edit_proposal", "label": f"{n_props - 50} more editing proposals wait for you (not shown here)",
                            "ref": {"kind": "edit_proposal"}, "truncated": True})
        if any(r["status"] == "proposed" for r in props):
            st.append("proposed")
        if any(r["status"] == "approved" for r in props):
            st.append("approved")
        rej = c.execute("SELECT count(*) FROM edit_proposals WHERE binding_id=? AND status='rejected'", q).fetchone()[0]
        if rej:
            st.append("rejected")
            det.append(f"{rej} editing proposal{'s' if rej != 1 else ''} rejected")
        locks = c.execute("SELECT count(*) FROM edit_locks WHERE binding_id=? AND released_at IS NULL", q).fetchone()[0]
        if locks:
            st.append("locked")
            det.append(f"{locks} timeline item{'s' if locks != 1 else ''} locked by you")
        return [s for s in STATES if s in set(st)], "; ".join(det)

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
            more = f" (+{len(s['pending']) - 8} more)" if len(s["pending"]) > 8 else ""  # W4-B P10b
            lines.append("Pending founder decisions: " + "; ".join(x["label"] for x in s["pending"][:8]) + more)
        if s["missing"]:
            more = f" (+{len(s['missing']) - 8} more)" if len(s["missing"]) > 8 else ""
            lines.append("Missing information: " + "; ".join(f"{m['label']} (for {m['for']})" for m in s["missing"][:8]) + more)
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


def _ranges(positions):
    """[46, 47, 48, 52] -> "46–48, 52" (plan positions left out)."""
    ps, out = sorted(p for p in positions if p is not None), []
    for p in ps:
        if out and p == out[-1][1] + 1:
            out[-1][1] = p
        else:
            out.append([p, p])
    return ", ".join(f"{a}–{b}" if a != b else f"{a}" for a, b in out)

"""F4-D.2 non-destructive restore of production plans and creative directions (docs/F4D2_ACCEPTANCE.md, docs/F4D_ARCHITECTURE.md §5, §12).

A restore never changes history, an approved record or the source record. Its result is always a draft: the next revision of the open draft, or a
new draft when none is open. `preview` computes everything and writes nothing; `commit` recomputes the same preview inside one BEGIN IMMEDIATE
transaction and writes only when its fingerprint equals the one the founder confirmed and nothing blocks. Authority is decided here, at
execution: lock confirmations, provenance verification (amendment 4), today's picture and reference permissions, internal references.
Only the founder's HTTP routes call this module; no AI path does (E17). Brand restore is not offered (F1); moodboards keep their own restore.
"""
import copy
import hashlib
import json
import re
import sqlite3

from . import consultation as cons
from . import planning as plan
from . import validation as v
from .editing import digest
from .moodboards import NeedsConfirmation
from .moodlinks import Links
from .pictures import blocked
from .production import shot_digest
from .store import Conflict, NotFound, new_id, now
from . import recordrefs as rr
from .versions import Versions, parse, plan_diff

SEC_ORDER = ("scenes", "cards", "shots", "tasks")
GROUPS = ("typography", "colour", "composition", "rhythm", "transitions", "atmosphere", "note", "evidence_links")
SHOWN_MAX = 200     # entries shown per impact list; totals are exact and the fingerprint covers every entry through a running hash
IMPACT_SCAN_MAX = 20000  # D.2R: rows read per impact list; beyond it preview and commit refuse (409) rather than leave anything unverified
KEY_MAX = 1000      # lock keys per request
FP_RE = re.compile(r"^[0-9a-f]{64}$")
OP_RE = re.compile(r"^ro_[0-9a-f]{16}$")  # F4-D.3: one restore dispatch, made by the client; its receipt reconciles an uncertain outcome


class Refused(NeedsConfirmation):
    """409 that carries what blocks (the server answers with `data`, as for moodboard confirmations)."""


def _canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha(x):
    return hashlib.sha256(_canon(x).encode()).hexdigest()


def _unique(name, x, allowed=None, mx=KEY_MAX):
    if not isinstance(x, list) or len(x) > mx or not all(isinstance(i, str) for i in x):
        raise v.ValidationError(f"{name} must be a list of names")
    if len(set(x)) != len(x):
        raise v.ValidationError(f"{name} names something twice")
    if allowed is not None:
        bad = [i for i in x if i not in allowed]
        if bad:
            raise v.ValidationError(f"{name}: unknown {bad[0]!r}")
    return x


def _without(x, *keys):
    return {k: x[k] for k in x if k not in keys}


# ---------------------------------------------------------------- request shape (rule 4)
def request(kind, body, commit):
    keys = ["source", "destination", "selection", "remove_absent", "restore_order", "confirm_locked", "restore_locks"] + (["fingerprint", "operation"] if commit else [])
    v._check_keys(body, keys, required=("source", "destination", "selection") + (("fingerprint",) if commit else ()))
    src = parse(body["source"], kind)
    dest = body["destination"]
    if not isinstance(dest, dict) or "draft" not in dest:
        raise v.ValidationError('destination must be {"draft": <id>, "revision": n} or {"draft": null}')
    if dest["draft"] is None:
        if set(dest) != {"draft"}:
            raise v.ValidationError("destination without a draft has no revision")
        dst = None
    else:
        v._check_keys(dest, ["draft", "revision"], required=("draft", "revision"))
        dst = (v.check_id(dest["draft"], "pl" if kind == "plan" else "cd"), v._int("destination.revision", dest["revision"], 1))
    sel = body["selection"]
    if not isinstance(sel, dict) or not sel:
        raise v.ValidationError("select something to restore")
    if kind == "plan":
        norm = _plan_selection(sel)
        rem = _unique("remove_absent", body.get("remove_absent") or [], SEC_ORDER)
        whole = set(norm["sections"])
        bad = [s for s in rem if s not in whole]
        if bad:
            raise v.ValidationError(f"remove_absent: {bad[0]} is not selected whole; removing absent items needs the whole section")
        rem = [s for s in SEC_ORDER if s in rem]
        order = _unique("restore_order", body.get("restore_order") or [], SEC_ORDER)
        bad = [s for s in order if s not in whole]
        if bad:
            raise v.ValidationError(f"restore_order: {bad[0]} is not selected whole; the source order is restored only for a whole section")
        order = [s for s in SEC_ORDER if s in order]
        conf = sorted(_unique("confirm_locked", body.get("confirm_locked") or []))
        rl = sorted(_unique("restore_locks", body.get("restore_locks") or []))
    else:
        norm = _direction_selection(sel)
        for k in ("remove_absent", "restore_order", "confirm_locked", "restore_locks"):
            if body.get(k):
                raise v.ValidationError(f"{k} does not apply to a creative direction (it has no items or locks)")
        rem, order, conf, rl = [], [], [], []
    fp = None
    if commit:
        fp = body["fingerprint"]
        if not isinstance(fp, str) or not FP_RE.match(fp):
            raise v.ValidationError("fingerprint must be the 64-character value of a preview")
    op = body.get("operation") if commit else None
    if op is not None and not (isinstance(op, str) and OP_RE.match(op)):
        raise v.ValidationError("operation must be ro_ followed by 16 hexadecimal characters")
    # D.2R semantics 1: a section in remove_absent becomes exactly the source section, items and order; restore_order reorders without removing
    return {"source": body["source"], "src": src, "dest": dst, "selection": norm, "remove_absent": rem, "restore_order": order,
            "order_from_source": [s for s in SEC_ORDER if s in rem or s in order], "confirm_locked": conf, "restore_locks": rl, "fingerprint": fp,
            "operation": op}


def _plan_selection(sel):
    v._check_keys(sel, ["whole", "sections", "items", "treatment_fields", "treatment_references", "deliverables"])
    if "whole" in sel:
        if sel["whole"] is not True or len(sel) != 1:
            raise v.ValidationError("whole must be true and stand alone")
        return {"whole": True, "sections": list(SEC_ORDER), "items": {}, "treatment_fields": list(plan.TREATMENT_FIELDS),
                "treatment_references": True, "deliverables": True}
    secs = _unique("sections", sel.get("sections") or [], SEC_ORDER)
    items = sel.get("items") or {}
    if not isinstance(items, dict):
        raise v.ValidationError("items must map a section to item ids")
    out_items = {}
    for s in SEC_ORDER:
        if s not in items:
            continue
        if s in secs:
            raise v.ValidationError(f"items.{s}: the section is already selected whole")
        ids = _unique(f"items.{s}", items[s], mx=plan.MAX_ITEMS)
        if not ids:
            raise v.ValidationError(f"items.{s} is empty")
        out_items[s] = sorted(ids)
    if set(items) - set(SEC_ORDER):
        raise v.ValidationError(f"items: unknown section {sorted(set(items) - set(SEC_ORDER))[0]!r}")
    fields = _unique("treatment_fields", sel.get("treatment_fields") or [], plan.TREATMENT_FIELDS)
    for k in ("treatment_references", "deliverables"):
        if not isinstance(sel.get(k, False), bool):
            raise v.ValidationError(f"{k} must be true or false")
    norm = {"whole": False, "sections": [s for s in SEC_ORDER if s in secs], "items": out_items,
            "treatment_fields": [f for f in plan.TREATMENT_FIELDS if f in fields],
            "treatment_references": sel.get("treatment_references", False), "deliverables": sel.get("deliverables", False)}
    if not (norm["sections"] or norm["items"] or norm["treatment_fields"] or norm["treatment_references"] or norm["deliverables"]):
        raise v.ValidationError("select something to restore")
    return norm


def _direction_selection(sel):
    v._check_keys(sel, ["whole", "groups"])
    if "whole" in sel:
        if sel["whole"] is not True or len(sel) != 1:
            raise v.ValidationError("whole must be true and stand alone")
        return {"whole": True, "groups": list(GROUPS)}
    g = _unique("groups", sel.get("groups") or [], GROUPS)
    if not g:
        raise v.ValidationError("select something to restore")
    return {"whole": False, "groups": [x for x in GROUPS if x in g]}


# ---------------------------------------------------------------- the restore computation
class Restore:
    def __init__(self, store):
        self.store = store
        self.planning = plan.Planning(store)
        self.dirs = cons.Consultation(store)
        self.V = Versions(store)

    def preview(self, kind, b, p, body):
        req = request(kind, body, commit=False)
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN")  # one consistent snapshot; nothing is written
            try:
                return self._compute(c, kind, b, p, req)["public"]
            finally:
                c.execute("ROLLBACK")

    def commit(self, kind, b, p, body):
        req = request(kind, body, commit=True)
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                op = req["operation"]
                if op:  # F4-D.3: an operation is applied at most once, and never after it was fenced by a check
                    got = c.execute("SELECT brand_id, project_id, kind, outcome, address FROM restore_receipts WHERE operation=?", (op,)).fetchone()
                    if got:
                        same = (got["brand_id"], got["project_id"], got["kind"]) == (b, p, kind)
                        raise Conflict(("this restore operation was already applied as " + got["address"] if got["outcome"] == "applied" else
                                        "this restore operation was checked and fenced as not applied; it can no longer be applied. Preview again")
                                       if same else "this operation id is already used; nothing was changed")
                res = self._compute(c, kind, b, p, req)
                pub = res["public"]
                if pub["fingerprint"] != req["fingerprint"]:
                    raise Conflict("the preview is stale: the source, destination, selection, locks, permissions, provenance or dependents changed "
                                   "since it was made. Preview again and confirm the new result")
                if pub["blockers"]:
                    raise Refused("this restore is blocked; resolve what the preview lists", {"blockers": pub["blockers"]})
                out = self._write(c, kind, b, p, req, res)
                if op:
                    c.execute("INSERT INTO restore_receipts (operation, brand_id, project_id, kind, outcome, address, created_at) VALUES (?,?,?,?,'applied',?,?)",
                              (op, b, p, kind, out["address"], now()))
                    out["operation"] = op
                c.execute("COMMIT")
                return out
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    def check(self, kind, b, p, op):
        """F4-D.3: the outcome of one dispatched restore, from its own receipt. Under the write lock, so it is ordered against that commit: applied (its
        receipt), or not applied, in which case the operation is fenced and a late arrival of that commit is refused. A busy lock is "still unknown".
        Nothing is resent; no creative record is written."""
        if not (isinstance(op, str) and OP_RE.match(op)):
            raise v.ValidationError("operation must be ro_ followed by 16 hexadecimal characters")
        self.store.get_project(b, p)
        try:
            with self.store._conn() as c:
                c.execute("BEGIN IMMEDIATE")
                try:
                    r = c.execute("SELECT * FROM restore_receipts WHERE operation=?", (op,)).fetchone()
                    if r and (r["brand_id"], r["project_id"], r["kind"]) != (b, p, kind):
                        raise NotFound("restore operation")
                    if not r:
                        c.execute("INSERT INTO restore_receipts (operation, brand_id, project_id, kind, outcome, address, created_at) VALUES (?,?,?,?,'fenced',NULL,?)",
                                  (op, b, p, kind, now()))
                        r = {"outcome": "fenced", "address": None, "created_at": None}
                        fresh = True
                    else:
                        fresh = False
                    c.execute("COMMIT")
                except BaseException:
                    if c.in_transaction:
                        c.execute("ROLLBACK")
                    raise
        except sqlite3.OperationalError as e:
            if "locked" not in str(e) and "busy" not in str(e):
                raise
            return {"operation": op, "outcome": "unknown", "message": "Another write is in progress (it may be this restore). The outcome is still unknown; check again."}
        if r["outcome"] == "applied":
            return {"operation": op, "outcome": "applied", "address": r["address"], "at": r["created_at"]}
        return {"operation": op, "outcome": "not_applied", "fenced_now": fresh,
                "message": "This restore was not applied, and it can no longer be applied. Nothing was changed by it; preview again."}

    # ------------------------------------------------------------ shared: source, destination
    def _source(self, c, kind, b, p, req):
        aid, what = req["src"]
        entry, snap, ev = self.V._chain_resolve(c, kind, b, p, aid, what)  # scoped: another project's or workspace's record is 404
        if entry["inconsistent"]:
            raise Conflict(f"{entry['address']} is inconsistent in the history (rows at that revision differ); it is not restored")
        try:
            if kind == "plan":
                snap = {"content": plan.content(copy.deepcopy(snap["content"])), "deliverables": plan.deliverables(copy.deepcopy(snap["deliverables"])),
                        "sources": snap["sources"]}
            else:
                snap = {"choices": cons.choices(copy.deepcopy(snap["choices"])), "note": v._str("note", snap["note"], 2000),
                        "evidence_links": [cons._link(f"evidence_links[{i}]", x) for i, x in enumerate(snap["evidence_links"])]}
        except v.ValidationError as e:
            raise Conflict(f"{entry['address']} does not pass today's rules ({e}); it is not coerced and not restored")
        t = "plans" if kind == "plan" else "directions"
        rec = c.execute(f"SELECT id, number, status FROM {t} WHERE id=? AND brand_id=? AND project_id=?", (aid, b, p)).fetchone()
        first = c.execute(f"SELECT MIN(id) FROM {'plan_revisions' if kind == 'plan' else 'direction_revisions'} WHERE "
                          f"{'plan_id' if kind == 'plan' else 'direction_id'}=? AND revision=?", (aid, entry["revision"])).fetchone()[0]
        info = {"address": entry["address"], "requested": req["source"], "record": aid, "number": rec["number"], "revision": entry["revision"],
                "first_row": first, "status_now": rec["status"],
                "label": "from discarded draft" if rec["status"] == "discarded" else f"from {rec['status']} {kind} {rec['number']}"}
        return info, snap

    def _destination(self, c, kind, b, p, req):
        t = "plans" if kind == "plan" else "directions"
        draft = c.execute(f"SELECT * FROM {t} WHERE brand_id=? AND project_id=? AND status='draft'", (b, p)).fetchone()
        approved = c.execute(f"SELECT * FROM {t} WHERE brand_id=? AND project_id=? AND status='approved'", (b, p)).fetchone()
        if req["dest"]:
            did, rev = req["dest"]
            row = c.execute(f"SELECT id, status, revision FROM {t} WHERE id=? AND brand_id=? AND project_id=?", (did, b, p)).fetchone()
            if not row:
                raise NotFound(f"{kind} {did}")
            if row["status"] != "draft":
                raise Conflict(f"the destination {kind} is {row['status']} now, not a draft; preview again")
            if row["revision"] != rev:
                raise Conflict(f"the destination draft changed since revision {rev} (now {row['revision']}); preview again")
        elif draft:
            raise Conflict(f"this project has a draft {kind} (number {draft['number']}); restore into it")
        return (dict(draft) if draft else None), (dict(approved) if approved else None)

    # ------------------------------------------------------------ dispatch
    def _compute(self, c, kind, b, p, req):
        src_info, src = self._source(c, kind, b, p, req)
        draft, approved = self._destination(c, kind, b, p, req)
        if kind == "plan":
            body = self._plan(c, b, p, req, src_info, src, draft, approved)
        else:
            body = self._direction(c, b, p, req, src_info, src, draft, approved)
        binding = {"kind": kind, "source": src_info, "destination": body["destination"], "selection": req["selection"],
                   "remove_absent": req["remove_absent"], "restore_order": req["restore_order"], "order_from_source": req["order_from_source"],
                   "confirm_locked": req["confirm_locked"], "restore_locks": req["restore_locks"],
                   "result": _sha(body["result"]), "changes": body["changes"], "locks": body.get("locks"), "omissions": body["omissions"],
                   "permissions": body["permissions"], "provenance": body.get("provenance"), "blockers": body["blockers"], "impact": body["impact_bound"]}
        public = {k: body[k] for k in ("destination", "changes", "omissions", "permissions", "blockers", "base")}
        public.update(kind=kind, source=src_info, selection=req["selection"], remove_absent=req["remove_absent"], restore_order=req["restore_order"],
                      order_from_source=req["order_from_source"], confirm_locked=req["confirm_locked"], restore_locks=req["restore_locks"], impact=body["impact"],
                      can_commit=not body["blockers"], fingerprint=_sha(binding), result=body["result"])
        if kind == "plan":
            public.update(locks=body["locks"], provenance=body["provenance"])
        return {"public": public, "write": body["write"]}

    # ------------------------------------------------------------ plans
    def _plan(self, c, b, p, req, si, src, draft, approved):
        sel = req["selection"]
        if draft:
            base = {"content": json.loads(draft["content"]), "deliverables": json.loads(draft["deliverables"]), "sources": json.loads(draft["sources"])}
            dest = {"draft": draft["id"], "number": draft["number"], "revision": draft["revision"], "creates_draft": False}
            base_label = f"draft plan {draft['number']}, revision {draft['revision']}"
        else:
            pins = self.planning._pins(*self.planning._current(c, b, p))
            if approved:
                base = {"content": json.loads(approved["content"]), "deliverables": json.loads(approved["deliverables"]), "sources": pins}
                base_label = f"a new draft starting from approved plan {approved['number']}"
            else:
                base = {"content": plan.empty_content(), "deliverables": [], "sources": pins}
                base_label = "a new, empty draft"
            dest = {"draft": None, "creates_draft": True, "supersedes": approved["id"] if approved else None,
                    "number": c.execute("SELECT coalesce(max(number), 0) + 1 FROM plans WHERE project_id=?", (p,)).fetchone()[0]}
        bc, sc = base["content"], src["content"]
        ct = copy.deepcopy(bc)
        blockers, omissions, perms = [], [], []
        rl = set(req["restore_locks"])
        chosen = set()  # keys of selected source items and fields

        # rule 2: merge per section
        for sec in SEC_ORDER:
            top, key = plan.SECTIONS[sec]
            src_items = sc[top][key]
            src_ids = [x["id"] for x in src_items]
            if sec in sel["sections"]:
                want = set(src_ids)
            elif sec in sel["items"]:
                missing = [i for i in sel["items"][sec] if i not in src_ids]
                if missing:
                    raise v.ValidationError(f"items.{sec}: {missing[0]} is not in the source revision")
                want = set(sel["items"][sec])
            else:
                continue
            res = ct[top][key]
            for s in src_items:
                if s["id"] not in want:
                    continue
                chosen.add(f"{sec}:{s['id']}")
                ids = [x["id"] for x in res]
                if s["id"] in ids:
                    i = ids.index(s["id"])
                    res[i] = self._merged(s, res[i], f"{sec}:{s['id']}", rl)
                else:
                    pos = 0
                    k = src_ids.index(s["id"])
                    for prev in reversed(src_ids[:k]):
                        if prev in ids:
                            pos = ids.index(prev) + 1
                            break
                    res.insert(pos, self._merged(s, None, f"{sec}:{s['id']}", rl))
            if sec in req["remove_absent"]:
                ct[top][key] = [x for x in res if x["id"] in set(src_ids)]
            if sec in req["order_from_source"]:
                ct[top][key] = _source_order(ct[top][key], src_ids, [x["id"] for x in bc[top][key]])
        for f in sel["treatment_fields"]:
            chosen.add(f"treatment:{f}")
            ct["treatment"]["fields"][f] = self._merged(sc["treatment"]["fields"][f], bc["treatment"]["fields"][f], f"treatment:{f}", rl)
        deliv = copy.deepcopy(src["deliverables"]) if sel["deliverables"] else copy.deepcopy(base["deliverables"])

        # rule 9: permissions now (omissions, never placed anew)
        had = {(cd["id"], _canon(cd["image"])) for cd in bc["storyboard"]["cards"]}
        for cd in ct["storyboard"]["cards"]:
            if f"cards:{cd['id']}" not in chosen or cd["image"]["kind"] == "none":
                continue
            pid_ = cd["image"].get("image_id") or _lkey(cd["image"]["link"])
            why = self._image_now(c, b, p, cd["image"])
            if (cd["id"], _canon(cd["image"])) in had:  # existing rule: a picture already on that card may stay; its state now is bound (D.2R M1)
                perms.append({"where": f"cards:{cd['id']}", "what": "storyboard picture", "id": pid_, "decision": "kept (already on this card)", "now": why or "usable"})
                continue
            perms.append({"where": f"cards:{cd['id']}", "what": "storyboard picture", "id": pid_, "decision": "omitted" if why else "usable", "now": why or "usable"})
            if why:
                omissions.append({"where": f"cards:{cd['id']}", "what": "storyboard picture", "id": cd["image"].get("image_id") or _lkey(cd["image"]["link"]),
                                  "reason": why, "kept": "caption and card; the picture is left empty"})
                cd["image"] = {"kind": "none"}
        if sel["treatment_references"]:
            keep = []
            for link in sc["treatment"]["references"]:
                why = self._reference_now(c, b, p, link, plan.TREATMENT_REF_TYPES)
                if link in bc["treatment"]["references"]:
                    perms.append({"where": "treatment.references", "what": "treatment reference", "id": _lkey(link), "decision": "kept (already in the destination)", "now": why or "usable"})
                else:
                    perms.append({"where": "treatment.references", "what": "treatment reference", "id": _lkey(link), "decision": "omitted" if why else "usable", "now": why or "usable"})
                    if why:
                        omissions.append({"where": "treatment.references", "what": "treatment reference", "id": _lkey(link), "reason": why, "kept": "nothing else is removed"})
                        continue
                keep.append(link)
            ct["treatment"]["references"] = keep

        # rule 7: locks (from the merge, before any rule normalises origins)
        need, moved = [], []
        for sec in SEC_ORDER:
            top, key = plan.SECTIONS[sec]
            now_ = {x["id"]: x for x in ct[top][key]}
            for x in bc[top][key]:
                if x.get("locked"):
                    y = now_.get(x["id"])
                    if y is None or _without(y, "locked") != _without(x, "locked"):
                        need.append(f"{sec}:{x['id']}")
            # D.2R semantics 3: a locked item's arrangement is the set of items kept from the destination that come before it
            kept = set(now_) & {x["id"] for x in bc[top][key]}
            before_d, before_r = _preceding([x["id"] for x in bc[top][key]], kept), _preceding([x["id"] for x in ct[top][key]], kept)
            for x in bc[top][key]:
                if x.get("locked") and x["id"] in kept and before_d[x["id"]] != before_r[x["id"]]:
                    moved.append(f"{sec}:{x['id']}")
                    if f"{sec}:{x['id']}" not in need:
                        need.append(f"{sec}:{x['id']}")
        for f in plan.TREATMENT_FIELDS:
            x, y = bc["treatment"]["fields"][f], ct["treatment"]["fields"][f]
            if x.get("locked") and _without(x, "locked") != _without(y, "locked"):
                need.append(f"treatment:{f}")
        need.sort()
        src_locked = {k for k in chosen if self._find(sc, k).get("locked")}
        base_locked = {f"{sec}:{x['id']}" for sec in SEC_ORDER for x in bc[plan.SECTIONS[sec][0]][plan.SECTIONS[sec][1]] if x.get("locked")} | \
                      {f"treatment:{f}" for f in plan.TREATMENT_FIELDS if bc["treatment"]["fields"][f].get("locked")}
        bad = [k for k in req["restore_locks"] if k not in src_locked or k in base_locked]
        if bad:
            raise v.ValidationError(f"restore_locks: {bad[0]} is not a selected item or field that the source locks and the destination does not")
        if req["confirm_locked"] != need:
            blockers.append({"kind": "locks_need_confirmation", "message": "the restore changes or removes locked parts; confirm exactly these" if need
                             else "nothing locked would change; confirm_locked must be empty", "locked_changes": need, "confirmed": req["confirm_locked"]})
        locks = {"confirm_needed": need, "moved": sorted(moved), "source_locks_available": sorted(src_locked - base_locked), "source_locks_restored": sorted(rl),
                 "kept_from_destination": sorted(base_locked & {k for k in self._keys(ct)})}

        # rule 8: provenance, verified before any rule may accept it
        prov, granted = [], set()
        cache = {}
        for k in sorted(chosen):
            s = self._find(sc, k)
            if "provenance" not in s:
                continue
            why = self._verify(c, b, p, k, s, cache)
            prov.append({"key": k, "origin": s["origin"], "proposal": s["provenance"]["proposal_id"], "op": s["provenance"]["op"],
                         "verified": why is None, **({"reason": why} if why else {})})
            if why:
                blockers.append({"kind": "provenance", "key": k, "message": f"{k}: AI provenance cannot be verified ({why}); it is neither restored nor removed"})
            else:
                sec, iid = k.split(":", 1)
                granted.add((sec, iid))

        # rule 6: references inside the plan, then cycles
        refs = self._broken(ct, sc, set(req["remove_absent"]), bc)
        blockers += refs
        if not refs:
            cyc = _cycle(ct["schedule"]["tasks"])
            if cyc:
                blockers.append({"kind": "cycle", "tasks": cyc, "message": "schedule dependencies would form a cycle: " + " -> ".join(cyc)})
        final = ct
        if not any(x["kind"] in ("missing_reference", "removal_breaks_reference", "cycle") for x in blockers):
            try:  # the save's own validation and checks, unchanged (rules 8c, 9, 10)
                final = plan.content(copy.deepcopy(ct))
                deliv = plan.deliverables(deliv)
                if not any(x["kind"] == "provenance" for x in blockers):
                    self.planning._check(c, b, p, bc, final, granted)
            except (v.ValidationError, Conflict, NotFound) as e:
                blockers.append({"kind": "validation", "message": str(e)})
        if final == bc and deliv == base["deliverables"] and not blockers:
            raise Conflict("nothing would change: the destination already holds this content")

        changes = _plan_changes(base, {"content": final, "deliverables": deliv, "sources": base["sources"]})
        impact_full = self._plan_impact(c, b, p, draft, approved, base, final, src, deliv)
        dest["base"] = base_label
        write = {"content": final, "deliverables": deliv, "sources": base["sources"], "draft": draft, "approved": approved, "number": dest["number"]}
        shown, bound = _split(impact_full)
        return {"destination": dest, "base": base_label, "result": {"content": final, "deliverables": deliv}, "changes": changes, "omissions": omissions,
                "permissions": perms, "blockers": blockers, "locks": locks, "provenance": prov, "impact_bound": bound, "impact": shown, "write": write}

    @staticmethod
    def _merged(s, d, key, rl):
        """Source content; the destination's lock is kept; a source lock only when confirmed in restore_locks; restore never unlocks."""
        out = _without(s, "locked")
        if (d is not None and d.get("locked")) or (key in rl and s.get("locked")):
            out["locked"] = True
        return out

    @staticmethod
    def _find(ct, k):
        sec, iid = k.split(":", 1)
        if sec == "treatment":
            return ct["treatment"]["fields"][iid]
        top, key = plan.SECTIONS[sec]
        return next(x for x in ct[top][key] if x["id"] == iid)

    @staticmethod
    def _keys(ct):
        return {f"{sec}:{x['id']}" for sec in SEC_ORDER for x in ct[plan.SECTIONS[sec][0]][plan.SECTIONS[sec][1]]} | {f"treatment:{f}" for f in plan.TREATMENT_FIELDS}

    @staticmethod
    def _image_now(c, b, p, im):
        if im["kind"] == "upload":
            r = c.execute("SELECT sha256 FROM board_images WHERE id=? AND brand_id=? AND project_id=?", (im["image_id"], b, p)).fetchone()
            return "not found" if not r else blocked(c, b, r["sha256"])
        return Restore._reference_now(c, b, p, im["link"], cons.FRAME_TYPES)

    @staticmethod
    def _reference_now(c, b, p, link, types):
        """Why this reference cannot be used now, or None. `types` None: the evidence only has to exist (cited links)."""
        try:
            if types is None:
                if not c.execute("SELECT 1 FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=? AND ref=?",
                                 (link["job_id"], link["asset_id"], b, p, link["ref"])).fetchone():
                    raise NotFound("evidence")
            else:
                cons.check_evidence_use(c, b, p, link, types, "reference")
        except (NotFound, v.ValidationError):
            return "not found or no longer usable"
        r = c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (link["asset_id"], b)).fetchone()
        return "not found" if not r else blocked(c, b, r["sha256"])

    def _verify(self, c, b, p, k, s, cache):
        """Amendment 4. None when the AI provenance of this exact historical content holds; else why not."""
        pv, origin = s["provenance"], s["origin"]
        pid = pv["proposal_id"]
        if pid not in cache:
            r = c.execute("SELECT p.status, p.accepted, p.accepted_plan_revision, q.plan_id FROM proposals p JOIN ai_requests q ON q.id=p.request_id"
                          " AND q.brand_id=p.brand_id AND q.project_id=p.project_id WHERE p.id=? AND p.brand_id=? AND p.project_id=?", (pid, b, p)).fetchone()
            snap = None
            if r and r["status"] == "accepted" and r["accepted_plan_revision"]:
                h = c.execute("SELECT content FROM plan_revisions WHERE plan_id=? AND brand_id=? AND project_id=? AND revision=? AND action='proposal_accepted'"
                              " ORDER BY id LIMIT 1", (r["plan_id"], b, p, r["accepted_plan_revision"])).fetchone()
                snap = json.loads(h["content"]) if h else None
            cache[pid] = (dict(r) if r else None, snap)
        r, snap = cache[pid]
        if r is None:
            return "the proposal is not in this project"
        if r["status"] != "accepted":
            return f"the proposal is {r['status']}, not accepted"
        if pv["op"] not in [x["op"] for x in json.loads(r["accepted"] or "[]")]:
            return f"op {pv['op']} was not accepted"
        if snap is None:
            return "no accepted revision of this project's plans holds that proposal"
        try:
            acc = self._find(snap, k)
        except (StopIteration, KeyError):
            return "the accepted revision does not hold this item"
        if acc.get("provenance") != pv:
            return "the accepted revision holds other provenance for this item"
        if origin == "ai_proposal" and (acc.get("origin") != "ai_proposal" or plan._bare(acc) != plan._bare(s)):
            return "labelled as accepted unchanged, but differs from the accepted content"
        return None

    @staticmethod
    def _broken(ct, sc, removing, bc):
        """Rule 6: every reference inside the result must exist; `required` names source ids that would satisfy a missing one."""
        out = []
        scenes = {x["id"] for x in ct["script"]["scenes"]}
        tasks = {x["id"] for x in ct["schedule"]["tasks"]}
        shots = {x["id"] for x in ct["shot_list"]["shots"]}
        src = {sec: {x["id"] for x in sc[plan.SECTIONS[sec][0]][plan.SECTIONS[sec][1]]} for sec in SEC_ORDER}
        base = {sec: {x["id"] for x in bc[plan.SECTIONS[sec][0]][plan.SECTIONS[sec][1]]} for sec in SEC_ORDER}

        def miss(sec, item, field, target_sec, missing):
            gone = missing in base[target_sec] and target_sec in removing
            out.append({"kind": "removal_breaks_reference" if gone else "missing_reference", "key": f"{sec}:{item}", "field": field, "missing": missing,
                        "required": {target_sec: [missing]} if missing in src[target_sec] and not gone else {},
                        "message": f"{sec}:{item} {field} names {missing}, which " + ("this restore would remove" if gone else "the result does not hold")})
        for sec, L in (("cards", ct["storyboard"]["cards"]), ("shots", ct["shot_list"]["shots"])):
            for x in L:
                if x["scene_id"] is not None and x["scene_id"] not in scenes:
                    miss(sec, x["id"], "scene_id", "scenes", x["scene_id"])
        for x in ct["schedule"]["tasks"]:
            for d in x["depends_on"]:
                if d not in tasks:
                    miss("tasks", x["id"], "depends_on", "tasks", d)
            for f in x["footage"]:
                if f not in shots:
                    miss("tasks", x["id"], "footage", "shots", f)
        return out

    def _plan_impact(self, c, b, p, draft, approved, base, final, src, deliv=None):
        """Dependents, read through cursors into bounded accumulators (D.2R semantics 6) and judged by their own stale rules (semantics 8)."""
        cur = self.planning._pins(*self.planning._current(c, b, p))
        pins = {"kept": base["sources"], "historical_not_restored": src["sources"], "outdated_after": self.planning.staleness(base["sources"], cur)}
        links, foot, asm, props = _Acc("moodboard_links", True), _Acc("footage_links", True), _Acc("assemblies", True), _Acc("pending_proposals", True)
        if draft:
            pid = draft["id"]
            before = {"content": base["content"], "number": draft["number"]}
            after = {"content": final, "number": draft["number"]}
            for r in c.execute("SELECT id, board_id, board_revision, target_kind, target_item, target_digest FROM moodboard_links WHERE brand_id=? AND project_id=?"
                               " AND target_id=? AND withdrawn_at IS NULL AND target_kind IN ('treatment_field','card','shot') ORDER BY id", (b, p, pid)):
                links.scan()
                x, y = Links._part(before, r["target_kind"], r["target_item"]), Links._part(after, r["target_kind"], r["target_item"])
                if (x or (None,))[0] != (y or (None,))[0]:  # V12: every link whose target digest changes; its stored state is judged as Links._view does
                    sb, sa = _link_state(x, r["target_digest"]), _link_state(y, r["target_digest"])
                    links.add({"link": r["id"], "board": r["board_id"], "board_revision": r["board_revision"], "target": f"{r['target_kind']}:{r['target_item']}",
                               "state_before": sb, "state_after": sa, "state_changes": sb != sa})
            for r in c.execute("SELECT p.id, p.request_id, q.plan_revision, q.conversation_id FROM proposals p JOIN ai_requests q ON q.id=p.request_id AND q.brand_id=p.brand_id"
                               " WHERE p.brand_id=? AND p.project_id=? AND p.status='proposed' AND q.plan_id=? ORDER BY p.id", (b, p, pid)):
                props.scan()
                props.add({"proposal": r["id"], "request": r["request_id"], "plan_revision": r["plan_revision"], "conversation": r["conversation_id"],
                           "after": "its acceptance is refused: the draft moves to a new revision", "state_changes": True})
            for r in c.execute("SELECT id, plan_number, plan_revision, created_at FROM production_assemblies WHERE brand_id=? AND project_id=? AND plan_id=? ORDER BY id", (b, p, pid)):
                asm.scan()
                asm.add({"assembly": r["id"], "plan_revision": r["plan_revision"], "after": "unchanged; it stays pinned to the revision it was built from", "state_changes": False})
        # Footage coverage is measured against Production._ref_plan: the approved plan, else the draft; links are matched by shot id
        if approved:
            foot_note = f"Footage coverage is measured against approved plan {approved['number']}; restoring into a draft does not change it."
        else:
            foot_note = "Footage coverage is measured against the draft (there is no approved plan); links are matched by shot id."
            bshots = {x["id"]: x for x in base["content"]["shot_list"]["shots"]} if draft else {}  # no draft and no approved plan: none is measured now
            fshots = {x["id"]: x for x in final["shot_list"]["shots"]}
            for r in c.execute("SELECT id, plan_id, shot_id, shot_digest FROM footage_links WHERE brand_id=? AND project_id=? AND withdrawn_at IS NULL ORDER BY id", (b, p)):
                foot.scan()
                fb, ff = bshots.get(r["shot_id"]), fshots.get(r["shot_id"])
                if (fb and shot_digest(fb)) == (ff and shot_digest(ff)):
                    continue
                sb, sa = _cover_state(fb, r["shot_digest"]), _cover_state(ff, r["shot_digest"])
                foot.add({"link": r["id"], "plan": r["plan_id"], "shot": r["shot_id"], "state_before": sb, "state_after": sa, "state_changes": sb != sa,
                          "after": "shot removed" if ff is None else ("stale (shot differs from the linked one)" if sa == "stale" else "matches the linked shot again")})
        return {"pins": pins, "moodboard_links": links, "footage_links": foot, "footage_note": foot_note, "assemblies": asm, "pending_proposals": props,
                "open_bridge_turns": self._turns(c, b, p), "conversation_references": self._refs(c, "plan", b, p, draft, base, {"deliverables": base["deliverables"] if deliv is None else deliv, "content": final}),
                "note": "Only stored links are listed. Dependents are never changed by a restore; they show their own states afterwards. "
                        "state_changes says whether a record's own state changes; records whose state stays the same are listed for completeness."}

    @staticmethod
    def _turns(c, b, p):
        acc = _Acc("open_bridge_turns")
        for r in c.execute("SELECT t.id, t.conversation_id, t.created_at FROM bridge_turns t JOIN conversations v ON v.id=t.conversation_id AND v.brand_id=t.brand_id"
                           " WHERE t.brand_id=? AND v.project_id=? AND t.status='open' ORDER BY t.created_at, t.id", (b, p)):
            acc.scan()
            acc.add({"turn": r["id"], "conversation": r["conversation_id"], "created_at": r["created_at"],
                     "after": "checked when its reply is imported; refused as stale when the changed record is part of its context"})
        return acc

    @staticmethod
    def _refs(c, kind, b, p, draft, before, after):
        """F4-D.3: active conversation references to this kind in the project (record_refs). A reference to the destination draft is judged against the
        draft before and after (its pinned part changed since, or not); references to other versions do not change. None is ever edited."""
        acc = _Acc("conversation_references", True)
        for r in c.execute("SELECT id, conversation_id, record_id, revision, scope, digest FROM record_refs WHERE brand_id=? AND project_id=? AND kind=?"
                           " AND withdrawn_at IS NULL ORDER BY created_at, id", (b, p, kind)):
            acc.scan()
            x = {"reference": r["id"], "conversation": r["conversation_id"], "address": f"{kind}:{r['record_id']}@{r['revision']}", "scope": r["scope"]}
            if draft and r["record_id"] == draft["id"]:
                _, sc = rr.ref_scope(kind, r["scope"])
                st = lambda snap: "gone" if rr.part(kind, snap, sc) is None else ("current" if rr.digest(rr.part(kind, snap, sc)) == r["digest"] else "changed_since")  # noqa: E731
                sb, sa = st(before), st(after)
                x.update(state_before=sb, state_after=sa, state_changes=sb != sa, after="the reference keeps its pinned revision; only its state is read anew")
            else:
                x.update(state_changes=False, after="unchanged: it refers to another version")
            acc.add(x)
        return acc

    # ------------------------------------------------------------ directions
    def _direction(self, c, b, p, req, si, src, draft, approved):
        groups = req["selection"]["groups"]
        if draft:
            base = {"choices": json.loads(draft["choices"]), "note": draft["note"], "evidence_links": json.loads(draft["evidence_links"])}
            dest = {"draft": draft["id"], "number": draft["number"], "revision": draft["revision"], "creates_draft": False}
            base_label = f"draft direction {draft['number']}, revision {draft['revision']}"
        else:
            if approved:
                base = {"choices": json.loads(approved["choices"]), "note": approved["note"], "evidence_links": json.loads(approved["evidence_links"])}
                base_label = f"a new draft starting from approved direction {approved['number']}"
            else:
                briefs = self.store.list_briefs(b, p)
                base = {"choices": cons.default_choices(self.store.get_brand(b), self.store.get_project(b, p), briefs[0] if briefs else None), "note": "",
                        "evidence_links": []}
                base_label = "a new draft starting from brand-record defaults"
            dest = {"draft": None, "creates_draft": True, "supersedes": approved["id"] if approved else None,
                    "number": c.execute("SELECT coalesce(max(number), 0) + 1 FROM directions WHERE project_id=?", (p,)).fetchone()[0]}
        ch = copy.deepcopy(base["choices"])
        note = base["note"]
        blockers, omissions, perms = [], [], []
        used = cons.reference_uses(base["choices"], base["evidence_links"])

        def ok(where, link):
            if link is None:
                return True
            why = self._reference_now(c, b, p, link, cons.FRAME_TYPES if where in ("frame", "atmosphere") else ("pacing",) if where == "rhythm" else None)
            if (where, link["asset_id"], link["job_id"], link["ref"]) in used:  # existing rule: kept; its state now is bound (D.2R semantics 7)
                perms.append({"where": where, "what": "reference", "id": _lkey(link), "decision": "kept (already in the destination)", "now": why or "usable"})
                return True
            perms.append({"where": where, "what": "reference", "id": _lkey(link), "decision": "omitted" if why else "usable", "now": why or "usable"})
            if why:
                omissions.append({"where": where, "what": "reference", "id": _lkey(link), "reason": why, "kept": "the other choices"})
            return why is None
        for g in groups:
            if g in ("note", "evidence_links"):
                continue
            ch[g] = copy.deepcopy(src["choices"][g])
            if g == "composition" and not ok("frame", ch[g]["frame"]):
                ch[g]["frame"] = None
            if g == "rhythm" and not ok("rhythm", ch[g]["reference"]):
                ch[g]["reference"] = None
            if g == "atmosphere":
                ch[g]["frames"] = [f for f in ch[g]["frames"] if ok("atmosphere", f)]
            if g == "colour":
                for role in cons.COLOUR_ROLES:
                    s = ch[g]["sources"][role]
                    if s["kind"] == "reference":
                        why = self._reference_now(c, b, p, s["link"], ("shot",))
                        kept = (role, s["link"]["asset_id"], s["link"]["job_id"], s["link"]["ref"]) in used
                        perms.append({"where": f"colour.{role}", "what": "colour reference", "id": _lkey(s["link"]),
                                      "decision": "kept (already in the destination)" if kept else ("blocked" if why else "usable"), "now": why or "usable"})
                        if why and not kept:
                            blockers.append({"kind": "colour_reference", "key": f"colour.{role}", "message": f"colour.{role} is taken from reference {_lkey(s['link'])}, "
                                             f"which is {why}; the colour group cannot be restored with it (deselect colour)"})
        if "note" in groups:
            note = src["note"]
        extras = []
        for x in (src["evidence_links"] if "evidence_links" in groups else base["evidence_links"]):
            if x in base["evidence_links"] or ok("cited", x):
                extras.append(x)
        links = cons.links_in(ch, extras)
        final = ch
        if not blockers:
            try:
                final = cons.choices(copy.deepcopy(ch))
                self.dirs._check_links(c, b, p, links, final["colour"], final)
                self.dirs._check_permission(c, b, cons.reference_uses(final, links) - used)
            except (v.ValidationError, Conflict, NotFound) as e:
                blockers.append({"kind": "validation", "message": str(e)})
        if final == base["choices"] and note == base["note"] and links == base["evidence_links"] and not blockers:
            raise Conflict("nothing would change: the destination already holds this content")
        A = {"choices": base["choices"], "note": base["note"], "evidence_links": base["evidence_links"]}
        B = {"choices": final, "note": note, "evidence_links": links}
        changes = {"choices": _paths(A["choices"], B["choices"]), "note": None if A["note"] == note else {"from": A["note"], "to": note},
                   "evidence_links": {"added": [_lkey(x) for x in links if x not in A["evidence_links"]], "removed": [_lkey(x) for x in A["evidence_links"] if x not in links]}}
        links_acc = _Acc("moodboard_links", True)
        impact_full = {"moodboard_links": links_acc, "open_bridge_turns": self._turns(c, b, p),
                       "conversation_references": self._refs(c, "direction", b, p, draft, base, B),
                       "plans": "Plans pin only the approved direction; they are affected when this draft is approved, not by the restore.",
                       "note": "Only stored links are listed. Dependents are never changed by a restore; they show their own states afterwards."}
        if draft:
            dgb, dga = digest([base["choices"], base["note"]]), digest([final, note])
            if dgb != dga:
                for r in c.execute("SELECT id, board_id, board_revision, target_digest FROM moodboard_links WHERE brand_id=? AND project_id=? AND target_kind='direction'"
                                   " AND target_id=? AND withdrawn_at IS NULL ORDER BY id", (b, p, draft["id"])):
                    links_acc.scan()
                    sb, sa = _link_state((dgb,), r["target_digest"]), _link_state((dga,), r["target_digest"])
                    links_acc.add({"link": r["id"], "board": r["board_id"], "board_revision": r["board_revision"], "target": "direction",
                                   "state_before": sb, "state_after": sa, "state_changes": sb != sa})
        dest["base"] = base_label
        shown, bound = _split(impact_full)
        return {"destination": dest, "base": base_label, "result": B, "changes": changes, "omissions": omissions, "permissions": perms, "blockers": blockers,
                "impact_bound": bound, "impact": shown, "write": {**B, "draft": draft, "approved": approved, "number": dest["number"]}}

    # ------------------------------------------------------------ writing (inside the commit transaction)
    def _write(self, c, kind, b, p, req, res):
        w, pub = res["write"], res["public"]
        sel = pub["selection"]
        parts = []
        if sel.get("sections"):
            parts.append(f"sections {', '.join(sel['sections'])}")
        parts += [f"{s} items {', '.join(x)}" for s, x in (sel.get("items") or {}).items()]
        if sel.get("treatment_fields"):
            parts.append(f"treatment fields {', '.join(sel['treatment_fields'])}")
        if sel.get("treatment_references"):
            parts.append("treatment references")
        if sel.get("deliverables"):
            parts.append("deliverables")
        if sel.get("groups"):
            parts.append(f"groups {', '.join(sel['groups'])}")
        what = "whole version" if sel.get("whole") else "; ".join(parts)
        detail = (f"restored from {pub['source']['address']} ({pub['source']['label']}): {what}"
                  + (f"; removed what the source lacks in {', '.join(req['remove_absent'])}" if req["remove_absent"] else "")
                  + (f"; source order restored in {', '.join(req['order_from_source'])}" if req["order_from_source"] else "")
                  + (f"; locked parts changed with confirmation: {', '.join(req['confirm_locked'])}" if req["confirm_locked"] else "")
                  + (f"; source locks restored with confirmation: {', '.join(req['restore_locks'])}" if req["restore_locks"] else "")
                  + (f"; left out (not usable now): {', '.join(o['id'] for o in pub['omissions'])}" if pub["omissions"] else ""))
        ts = now()
        if kind == "plan":
            if w["draft"]:
                n = c.execute("UPDATE plans SET deliverables=?, content=?, revision=revision+1, updated_at=? WHERE id=? AND brand_id=? AND project_id=?"
                              " AND status='draft' AND revision=?", (json.dumps(w["deliverables"]), json.dumps(w["content"]), ts, w["draft"]["id"], b, p,
                                                                     w["draft"]["revision"])).rowcount
                if n != 1:
                    raise Conflict("the plan changed; preview again")
                rid = w["draft"]["id"]
            else:
                rid = new_id("pl")
                c.execute("INSERT INTO plans (id, brand_id, project_id, number, status, revision, deliverables, content, sources, supersedes, created_at, updated_at)"
                          " VALUES (?,?,?,?, 'draft', 1, ?,?,?,?,?,?)", (rid, b, p, w["number"], json.dumps(w["deliverables"]), json.dumps(w["content"]),
                                                                       json.dumps(w["sources"]), w["approved"]["id"] if w["approved"] else None, ts, ts))
            d = self.planning._get(c, b, p, rid)
            self.planning._history(c, d, "restored", detail)
        else:
            if w["draft"]:
                n = c.execute("UPDATE directions SET choices=?, note=?, evidence_links=?, revision=revision+1, updated_at=? WHERE id=? AND brand_id=? AND project_id=?"
                              " AND status='draft' AND revision=?", (json.dumps(w["choices"]), w["note"], json.dumps(w["evidence_links"]), ts, w["draft"]["id"], b, p,
                                                                     w["draft"]["revision"])).rowcount
                if n != 1:
                    raise Conflict("the direction changed; preview again")
                rid = w["draft"]["id"]
            else:
                rid = new_id("cd")
                c.execute("INSERT INTO directions (id, brand_id, project_id, number, status, revision, choices, note, evidence_links, supersedes, created_at, updated_at)"
                          " VALUES (?,?,?,?, 'draft', 1, ?,?,?,?,?,?)", (rid, b, p, w["number"], json.dumps(w["choices"]), w["note"], json.dumps(w["evidence_links"]),
                                                                       w["approved"]["id"] if w["approved"] else None, ts, ts))
            d = self.dirs._get(c, b, p, rid)
            self.dirs._history(c, d, "restored", detail)
        return {"kind": kind, "record": rid, "number": d["number"], "revision": d["revision"], "address": f"{kind}:{rid}@{d['revision']}", "detail": detail}


# ---------------------------------------------------------------- helpers
def _lkey(link):
    return "/".join((link["asset_id"], link["job_id"], link["ref"]))


def _paths(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += _paths(a.get(k), b.get(k), f"{at}.{k}" if at else k)
        return out
    return [] if a == b else [{"path": at, "from": a, "to": b}]


def _plan_changes(A, B):
    """Exact proposed content changes: the D.1 comparison, with the items and values it names."""
    d = plan_diff(A, B)
    ca, cb = A["content"], B["content"]
    for sec in SEC_ORDER:
        top, key = plan.SECTIONS[sec]
        ia, ib = {x["id"]: x for x in ca[top][key]}, {x["id"]: x for x in cb[top][key]}
        s = d["sections"][sec]
        s["added"] = [ib[i] for i in s["added"]]
        s["removed"] = [ia[i] for i in s["removed"]]
        s["changed"] = [{"id": x["id"], "from": {f: ia[x["id"]].get(f) for f in x["fields"]}, "to": {f: ib[x["id"]].get(f) for f in x["fields"]}} for x in s["changed"]]
    for f, x in d["treatment"].items():
        x["from"], x["to"] = ca["treatment"]["fields"][f], cb["treatment"]["fields"][f]
    d.pop("sources", None)  # pins are never restored; they are reported under impact.pins
    return d


def _cycle(tasks):
    deps = {t["id"]: t["depends_on"] for t in tasks}
    state, stack = {}, []

    def visit(n):
        state[n] = 1
        stack.append(n)
        for d in deps.get(n, ()):
            if state.get(d) == 1:
                return stack[stack.index(d):] + [d]
            if state.get(d) is None:
                got = visit(d)
                if got:
                    return got
        stack.pop()
        state[n] = 2
        return None
    for t in deps:
        if state.get(t) is None:
            got = visit(t)
            if got:
                return got
    return None


def _source_order(res, src_ids, dest_ids):
    """D.2R semantics 1: source items in source order. Destination-only items still present go directly after their nearest preceding
    destination neighbour in the result, else first; consecutive ones keep their order. Nothing is added or removed."""
    by = {x["id"]: x for x in res}
    out = [by[i] for i in src_ids if i in by]
    srcs = set(src_ids)
    for k, did in enumerate(dest_ids):
        if did in srcs or did not in by:
            continue
        pos = 0
        have = [x["id"] for x in out]
        for prev in reversed(dest_ids[:k]):
            if prev in have:
                pos = have.index(prev) + 1
                break
        out.insert(pos, by[did])
    assert len(out) == len(res)
    return out


def _preceding(order, kept):
    """For each id: the set of `kept` ids before it in `order`."""
    seen, out = set(), {}
    for i in order:
        out[i] = frozenset(seen)
        if i in kept:
            seen.add(i)
    return out


def _link_state(part, stored):
    """A moodboard link's own target state, as Links._view judges it: gone, current, or changed."""
    return "target_gone" if part is None else ("current" if part[0] == stored else "target_changed")


def _cover_state(sh, stored):
    """A footage link's coverage state against one shot, as Production._coverage judges it (stale or matching)."""
    return "shot not in plan" if sh is None else ("matches" if shot_digest(sh) == stored else "stale")


class _Acc:
    """D.2R semantics 6: an impact list read row by row. Keeps the first SHOWN_MAX entries, the exact total and a running sha-256 over every
    entry in read order, so the fingerprint binds all of it without holding it. More than IMPACT_SCAN_MAX rows read: refused (409)."""

    def __init__(self, name, states=False):
        self.name, self.states = name, states
        self.total = self.scanned = self.changes = 0
        self.shown, self.h = [], hashlib.sha256()

    def scan(self):
        self.scanned += 1
        if self.scanned > IMPACT_SCAN_MAX:
            raise Conflict(f"impact too large to verify: {self.name} has more than {IMPACT_SCAN_MAX} records; nothing was changed. "
                           "Fewer dependents are needed before this restore can be previewed")

    def add(self, x):
        self.total += 1
        self.changes += bool(x.get("state_changes"))
        self.h.update(_canon(x).encode() + b"\n")
        if len(self.shown) < SHOWN_MAX:
            self.shown.append(x)

    def public(self):
        return {"total": self.total, "shown": self.shown, **({"state_changes_total": self.changes} if self.states else {})}

    def bound(self):
        return {"total": self.total, "sha256": self.h.hexdigest(), **({"state_changes_total": self.changes} if self.states else {})}


def _split(full):
    """(shown, bound): what the preview shows, and what the fingerprint binds (every entry, through each list's hash)."""
    shown, bound = {}, {}
    for k, x in full.items():
        shown[k], bound[k] = (x.public(), x.bound()) if isinstance(x, _Acc) else (x, x)
    return shown, bound

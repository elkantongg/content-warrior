"""W4-B end-to-end production (docs/W4B_ACCEPTANCE.md P1–P12): connects plan shots, footage the Resolve project holds, the
assembled timeline, verified renders and the founder's output decisions.

Nothing here is a second production system. Resolve is the timeline and renderer; assembly executes through
`Editing.execute` (`build_timeline`); renders are W3-B's verified `edit_deliverables`; shots are plan items; tasks are office
tasks. This module stores only the founder's own production records (schema v13):
- footage links: a founder DECLARATION that an imported asset range serves a shot. CW has not looked at the footage: it knows
  only what Resolve reported at import (file name, frame rate, frame count), from CW's own import records.
- assemblies: which shot each build_timeline segment serves, and which shots were left as gaps.
- output decisions: an append-only log per render (assigned, review_approved, changes_requested, accepted, delivered,
  integrity_failed). Editing, rendering, technical verification, creative review, acceptance and delivery stay separate.

No model is called, no media is decoded (integrity is a sha256 of the stored bytes), nothing is sent off this machine, and no
read contacts the bridge.
"""
import json
import re

from .editing import Invalid, Needs, digest, sha256_file
from .store import Conflict, NotFound, new_id, now

LIMIT = 100  # bounded lists; every cut is disclosed in `truncated`
LINK_LABEL = ("Founder-declared: you said this footage serves this shot. Content Warrior has not looked at the footage; it knows "
              "only the file name, frame rate and frame count Resolve reported when the file was imported.")
DELIVERABLE = "final_export"
DELIVERABLE_LABEL = "Final video export"
SHOT_RX = re.compile(r"^sh_[0-9a-z]{4,16}$")
ASSET_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
TL_RX = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
COVERAGE = ("covered", "missing", "stale", "unavailable", "out_of_range")
REASON = {"missing": "no footage linked", "stale": "the shot changed after its footage was linked: confirm the link again",
          "unavailable": "the linked asset is not imported into this project's Resolve project",
          "out_of_range": "the linked range runs past the asset's frame count (Resolve import metadata)"}
STAGES_NOTE = ("Editing (Resolve timeline), rendering, technical verification, creative review, final acceptance and delivery are "
               "separate records. None implies the next.")


def shot_digest(sh):
    return digest({k: sh.get(k) for k in ("scene_id", "framing", "movement", "subject", "duration_s")})


def _int(v, name):
    if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 10_000_000:
        raise Invalid("%s must be a whole number of frames" % name)
    return v


def _keys(body, allowed, required=()):
    if not isinstance(body, dict):
        raise Invalid("body must be an object")
    extra, miss = set(body) - set(allowed), set(required) - set(body)
    if extra or miss:
        raise Invalid("body: unknown %s, missing %s" % (sorted(extra), sorted(miss)))


def _note(v, required=False):
    if v is None:
        v = ""
    if not isinstance(v, str) or len(v) > 2000:
        raise Invalid("note must be text of at most 2000 characters")
    if required and not v.strip():
        raise Invalid("a note saying what should change is required")
    return v.strip()


def _aspect(w, h):
    if not w or not h:
        return None
    for a in ("16:9", "9:16", "1:1", "4:5"):
        x, y = map(int, a.split(":"))
        if w * y == h * x:
            return a
    return "%d:%d" % (w, h)


class Production:
    def __init__(self, store, editing=None):
        self.store, self.editing = store, editing

    # ---------------------------------------------------------------- reference records (CW's own, no bridge contact)
    @staticmethod
    def _ref_plan(c, b, p):
        """Coverage is measured against the latest approved plan, else the latest draft (stated in every response)."""
        r = c.execute("SELECT id, number, status, revision, content FROM plans WHERE brand_id=? AND project_id=? AND status IN"
                      " ('approved','draft') ORDER BY (status='approved') DESC, number DESC LIMIT 1", (b, p)).fetchone()
        return dict(r, content=json.loads(r["content"])) if r else None

    @staticmethod
    def _spec(c, b, p):
        """The intended deliverable's specification comes from the latest APPROVED plan only (a draft is not authority)."""
        r = c.execute("SELECT id, number, deliverables FROM plans WHERE brand_id=? AND project_id=? AND status='approved'"
                      " ORDER BY number DESC LIMIT 1", (b, p)).fetchone()
        if not r:
            return {"plan": None, "planned": None, "spec": None, "digest": digest(None),
                    "note": "No approved plan: the final export's specification is not declared."}
        d = next((x for x in json.loads(r["deliverables"]) if x["key"] == DELIVERABLE), None)
        plan = {"id": r["id"], "number": r["number"]}
        if not d:
            return {"plan": plan, "planned": False, "spec": None, "digest": digest(None),
                    "note": "The approved plan %d does not plan a final video export." % r["number"]}
        spec = {"aspect": d.get("aspect"), "target_length_s": d.get("target_length_s"), "notes": d.get("notes") or ""}
        return {"plan": plan, "planned": True, "spec": spec, "digest": digest(spec),
                "note": "Specification from approved plan %d." % r["number"]}

    @staticmethod
    def _binding(c, b, p):
        r = c.execute("SELECT id, resolve_name, timeline FROM edit_bindings WHERE brand_id=? AND project_id=?", (b, p)).fetchone()
        return dict(r) if r else None

    @staticmethod
    def _imported(c, bind):
        """Assets imported into this binding's Resolve project through CW, with Resolve's own import metadata."""
        out = {}
        if not bind:
            return out
        for r in c.execute("SELECT id, result FROM edit_ops WHERE binding_id=? AND op='import_assets' AND status='done'"
                           " ORDER BY created_at LIMIT ?", (bind["id"], LIMIT)):
            for aid, props in ((json.loads(r["result"]) or {}).get("imported") or {}).items():
                props = props or {}
                try:
                    frames = int(float(props.get("Frames")))
                except (TypeError, ValueError):
                    frames = None
                out[aid] = {"asset_id": aid, "file": props.get("File Name"), "fps": props.get("FPS"), "frames": frames,
                            "resolution": props.get("Resolution"), "duration": props.get("Duration"), "import_op": r["id"],
                            "source": "Resolve import metadata (no content inspection)"}
        return out

    @staticmethod
    def _ordered_shots(plan):
        if not plan:
            return []
        ct = plan["content"]
        order = {sc["id"]: i for i, sc in enumerate(ct["script"]["scenes"])}
        shots = list(enumerate(ct["shot_list"]["shots"]))
        shots.sort(key=lambda x: (order.get(x[1]["scene_id"], len(order)), x[0]))
        return [s for _, s in shots]

    def _coverage(self, c, b, p, plan, bind, imported):
        links = {r["shot_id"]: dict(r) for r in c.execute(
            "SELECT * FROM footage_links WHERE brand_id=? AND project_id=? AND withdrawn_at IS NULL LIMIT 1000", (b, p))}
        scenes = {sc["id"]: sc["title"] for sc in plan["content"]["script"]["scenes"]} if plan else {}
        tasks = plan["content"]["schedule"]["tasks"] if plan else []
        out = []
        for sh in self._ordered_shots(plan):
            ln = links.get(sh["id"])
            if not ln:
                st = "missing"
            elif ln["shot_digest"] != shot_digest(sh):
                st = "stale"
            elif ln["asset_id"] not in imported or ln["binding_id"] != (bind or {}).get("id"):
                st = "unavailable"
            elif imported[ln["asset_id"]]["frames"] is not None and ln["src_out"] > imported[ln["asset_id"]]["frames"]:
                st = "out_of_range"
            else:
                st = "covered"
            out.append({"shot_id": sh["id"], "scene_id": sh["scene_id"], "scene": scenes.get(sh["scene_id"]),
                        "subject": sh["subject"], "framing": sh["framing"], "duration_s": sh["duration_s"],
                        "coverage": st, "reason": REASON.get(st),
                        "link": dict(ln, label=LINK_LABEL, asset=imported.get(ln["asset_id"])) if ln else None,
                        "schedule_tasks": [{"id": t["id"], "title": t["title"], "date": t["date"], "done": t["done"]}
                                           for t in tasks if sh["id"] in t["footage"]]})
        orphans = [dict(ln, label=LINK_LABEL) for sid, ln in links.items() if sid not in {s["shot_id"] for s in out}]
        return out, orphans

    # ---------------------------------------------------------------- assembly preview (deterministic)
    def _preview(self, c, b, p):
        plan = self._ref_plan(c, b, p)
        bind = self._binding(c, b, p)
        imported = self._imported(c, bind)
        shots, _ = self._coverage(c, b, p, plan, bind, imported)
        segs = [{"shot_id": s["shot_id"], "link_id": s["link"]["id"], "asset_id": s["link"]["asset_id"],
                 "src_in": s["link"]["src_in"], "src_out": s["link"]["src_out"]} for s in shots if s["coverage"] == "covered"]
        gaps = [{"shot_id": s["shot_id"], "coverage": s["coverage"], "reason": s["reason"]} for s in shots if s["coverage"] != "covered"]
        pv = {"plan": {"id": plan["id"], "number": plan["number"], "status": plan["status"], "revision": plan["revision"]} if plan else None,
              "segments": segs, "gaps": gaps}
        pv["digest"] = digest(pv)
        pv["note"] = ("Segments follow the script's scene order, then the shot list's order, using only shots whose footage link "
                      "is current. Gaps are not filled. This is a deterministic assembly of your declarations, not AI editing.")
        return pv, bind

    def assembly_preview(self, b, p):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            return self._preview(c, b, p)[0]

    # ---------------------------------------------------------------- state (GET)
    def state(self, b, p):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            plan = self._ref_plan(c, b, p)
            bind = self._binding(c, b, p)
            imported = self._imported(c, bind)
            shots, orphans = self._coverage(c, b, p, plan, bind, imported)
            totals = {k: sum(s["coverage"] == k for s in shots) for k in COVERAGE}
            spec = self._spec(c, b, p)
            n_ass = c.execute("SELECT count(*) FROM production_assemblies WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
            assemblies = [dict(r, segments=json.loads(r["segments"]), gaps=json.loads(r["gaps"])) for r in c.execute(
                "SELECT a.*, o.status AS op_status FROM production_assemblies a JOIN edit_ops o ON o.id=a.op_id"
                " WHERE a.brand_id=? AND a.project_id=? ORDER BY a.created_at DESC LIMIT ?", (b, p, LIMIT))]
            n_withdrawn = c.execute("SELECT count(*) FROM footage_links WHERE brand_id=? AND project_id=? AND withdrawn_at IS NOT NULL",
                                    (b, p)).fetchone()[0]
            withdrawn = [dict(r) for r in c.execute(
                "SELECT id, shot_id, asset_id, src_in, src_out, created_at, withdrawn_at, withdraw_reason FROM footage_links"
                " WHERE brand_id=? AND project_id=? AND withdrawn_at IS NOT NULL ORDER BY withdrawn_at DESC LIMIT ?", (b, p, LIMIT))]
            renders, n_renders = self._renders(c, b, p, spec)
            n_failed = c.execute("SELECT count(*) FROM edit_ops WHERE brand_id=? AND project_id=? AND op='render' AND status NOT IN"
                                 " ('done','pending')", (b, p)).fetchone()[0]
            failed = [{"op_id": r["id"], "status": r["status"], "error": r["error"], "created_at": r["created_at"],
                       "technical_verification": "failed or incomplete: no deliverable exists"} for r in c.execute(
                "SELECT id, status, error, created_at FROM edit_ops WHERE brand_id=? AND project_id=? AND op='render' AND status NOT IN"
                " ('done','pending') ORDER BY created_at DESC LIMIT ?", (b, p, LIMIT))]
        current = next((r for r in renders if r["acceptance"] == "current"), None)
        trunc = {k: n for k, n, shown in (("renders", n_renders, len(renders)), ("assemblies", n_ass, len(assemblies)),
                                          ("withdrawn_links", n_withdrawn, len(withdrawn)), ("failed_renders", n_failed, len(failed)))
                 if n > shown}
        return {
            "reference_plan": {k: plan[k] for k in ("id", "number", "status", "revision")} if plan else None,
            "reference_note": ("Shots come from the latest approved plan, else the latest draft." if plan else
                               "No plan: link footage after writing a shot list, or assign renders directly."),
            "binding": bind, "footage": sorted(imported.values(), key=lambda a: a["asset_id"]), "footage_label": LINK_LABEL,
            "shots": shots, "coverage_totals": dict(totals, shots=len(shots)), "orphaned_links": orphans,
            "withdrawn_links": withdrawn, "assemblies": assemblies, "intended": {"key": DELIVERABLE, "label": DELIVERABLE_LABEL, **spec},
            "renders": renders, "failed_renders": failed, "current_output": current["id"] if current else None,
            "truncated": trunc, "stages_note": STAGES_NOTE,
            "basis": "Composed by Content Warrior from stored records only. No AI is involved; no footage content was inspected.",
        }

    def _decisions(self, c, did):
        return [dict(r, detail=json.loads(r["detail"])) for r in c.execute(
            "SELECT id, deliverable_key, kind, spec_digest, note, detail, actor, created_at FROM output_decisions WHERE deliverable_id=?"
            " ORDER BY id LIMIT 500", (did,))]

    def _current_acceptance(self, c, b, p):
        r = c.execute("SELECT deliverable_id FROM output_decisions WHERE brand_id=? AND project_id=? AND kind='accepted'"
                      " AND deliverable_key=? ORDER BY id DESC LIMIT 1", (b, p, DELIVERABLE)).fetchone()
        return r["deliverable_id"] if r else None

    def _derive(self, c, b, p, d, spec, current=None):
        dec = self._decisions(c, d["id"])
        assigned = next((x for x in dec if x["kind"] == "assigned"), None)
        reviews = [x for x in dec if x["kind"] in ("review_approved", "changes_requested")]
        last = reviews[-1] if reviews else None
        rejected = any(x["kind"] == "changes_requested" for x in dec)
        accepted = next((x for x in dec if x["kind"] == "accepted"), None)
        if last is None:
            review = "not reviewed" if assigned else "not assigned"
        elif rejected:
            review = "changes requested"
        elif last["spec_digest"] != spec["digest"]:
            review = "stale"
        else:
            review = "approved"
        cur = current if current is not None else self._current_acceptance(c, b, p)
        ver = json.loads(d["verification"]) if isinstance(d["verification"], str) else d["verification"]
        return {
            "id": d["id"], "file_name": d["file_name"], "bytes": d["bytes"], "sha256": d["sha256"], "created_at": d["created_at"],
            "editing_source": {"timeline": d["timeline"], "revision": d["revision"]},
            "rendering": {"op_id": d["op_id"], "status": "done"},
            "technical_verification": {"passed": bool(ver.get("checks")) and all(ver["checks"].values()), "checks": ver.get("checks"),
                                       "width": ver.get("width"), "height": ver.get("height"), "fps": ver.get("fps"),
                                       "frames": ver.get("frames"), "duration": ver.get("duration")},
            "intended": assigned["deliverable_key"] if assigned else None,
            "spec_check": assigned["detail"].get("check") if assigned else None,
            "review": review, "review_note": last["note"] if last else "",
            "acceptance": ("current" if cur == d["id"] else "superseded") if accepted else ("not accepted"),
            "accepted_at": accepted["created_at"] if accepted else None,
            "deliveries": sum(x["kind"] == "delivered" for x in dec),
            "integrity_failed": any(x["kind"] == "integrity_failed" for x in dec),
            "task_id": d["task_id"], "decisions": dec,
        }

    def _renders(self, c, b, p, spec):
        n = c.execute("SELECT count(*) FROM edit_deliverables WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        cur = self._current_acceptance(c, b, p)
        rows = c.execute("SELECT * FROM edit_deliverables WHERE brand_id=? AND project_id=? ORDER BY created_at DESC LIMIT ?",
                         (b, p, LIMIT)).fetchall()
        return [self._derive(c, b, p, dict(r), spec, cur) for r in rows], n

    # ---------------------------------------------------------------- footage links (founder declarations)
    def link(self, b, p, body):
        _keys(body, ("shot_id", "asset_id", "src_in", "src_out", "note", "replace"), ("shot_id", "asset_id", "src_in", "src_out"))
        sid, aid = body["shot_id"], body["asset_id"]
        if not isinstance(sid, str) or not SHOT_RX.match(sid):
            raise Invalid("shot_id is not a shot id")
        if not isinstance(aid, str) or not ASSET_RX.match(aid):
            raise Invalid("asset_id is not an asset id")
        si, so = _int(body["src_in"], "src_in"), _int(body["src_out"], "src_out")
        if so <= si:
            raise Invalid("src_out must be after src_in")
        note, replace = _note(body.get("note")), body.get("replace", False)
        if not isinstance(replace, bool):
            raise Invalid("replace must be true or false")
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                plan = self._ref_plan(c, b, p)
                shot = next((s for s in self._ordered_shots(plan) if s["id"] == sid), None)
                if not shot:
                    raise NotFound("shot")
                bind = self._binding(c, b, p)
                if not bind:
                    raise Conflict("register a Resolve project in the Editing studio and import footage first")
                imported = self._imported(c, bind)
                if aid not in imported:
                    raise Conflict("asset %s is not imported into this project's Resolve project" % aid)
                old = c.execute("SELECT id FROM footage_links WHERE brand_id=? AND project_id=? AND shot_id=? AND withdrawn_at IS NULL",
                                (b, p, sid)).fetchone()
                if old and not replace:
                    raise Conflict("shot %s already has footage linked (%s): replace it explicitly" % (sid, old["id"]))
                if old:
                    c.execute("UPDATE footage_links SET withdrawn_at=?, withdraw_reason=? WHERE id=?", (now(), "replaced", old["id"]))
                lid = new_id("fl")
                c.execute("INSERT INTO footage_links (id, binding_id, brand_id, project_id, plan_id, shot_id, shot_digest, asset_id, src_in,"
                          " src_out, note, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (lid, bind["id"], b, p, plan["id"], sid, shot_digest(shot), aid, si, so, note, now()))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        fr = imported[aid]["frames"]
        warn = [REASON["out_of_range"]] if fr is not None and so > fr else []
        return {"id": lid, "shot_id": sid, "asset_id": aid, "src_in": si, "src_out": so, "label": LINK_LABEL, "warnings": warn,
                "replaced": old["id"] if old else None}

    def withdraw(self, b, p, lid, body):
        _keys(body or {}, ("reason",))
        reason = _note((body or {}).get("reason"))
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            r = c.execute("SELECT withdrawn_at FROM footage_links WHERE id=? AND brand_id=? AND project_id=?", (lid, b, p)).fetchone()
            if not r:
                c.execute("ROLLBACK")
                raise NotFound("footage link")
            if r["withdrawn_at"]:
                c.execute("ROLLBACK")
                raise Conflict("this link is already withdrawn")
            c.execute("UPDATE footage_links SET withdrawn_at=?, withdraw_reason=? WHERE id=?", (now(), reason or "withdrawn", lid))
            c.execute("COMMIT")
        return {"id": lid, "withdrawn": True}

    # ---------------------------------------------------------------- supervised assembly (through the Editing studio)
    def assemble(self, b, p, body):
        _keys(body, ("timeline", "preview_digest", "request_id", "task_id"), ("timeline", "preview_digest", "request_id"))
        tl = body["timeline"]
        if not isinstance(tl, str) or not TL_RX.match(tl):
            raise Invalid("timeline must be a plain name (letters, digits, - and _)")
        if self.editing is None:
            raise Conflict("the Editing studio is not available")
        self.store.get_project(b, p)
        with self.store._conn() as c:
            pv, bind = self._preview(c, b, p)
            used = c.execute("SELECT 1 FROM edit_ops WHERE brand_id=? AND project_id=? AND op='build_timeline' AND status='done'"
                             " AND timeline=? LIMIT 1", (b, p, tl)).fetchone()
        if not bind:
            raise Conflict("register a Resolve project in the Editing studio first")
        if body["preview_digest"] != pv["digest"]:
            raise Needs("the assembly changed since you reviewed it (links or plan changed): review it again; nothing was sent",
                        preview=pv)
        if not pv["segments"]:
            raise Conflict("no shot has current footage linked: nothing to assemble")
        if used or tl == bind["timeline"]:
            raise Conflict("timeline %s already exists: an assembly always creates a new timeline" % tl)
        op = self.editing.execute(b, p, {"request_id": body["request_id"], "op": "build_timeline",
                                         "args": {"timeline": tl, "segments": [{k: s[k] for k in ("asset_id", "src_in", "src_out")}
                                                                               for s in pv["segments"]]},
                                         **({"task_id": body["task_id"]} if body.get("task_id") else {})})
        if op.get("status") != "done" or op.get("replayed"):
            return {"assembly": None, "op": op, "preview": pv}
        aid = new_id("pa")
        with self.store._conn() as c:
            c.execute("INSERT INTO production_assemblies (id, binding_id, brand_id, project_id, plan_id, plan_number, plan_revision, timeline,"
                      " op_id, segments, gaps, preview_digest, task_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (aid, bind["id"], b, p, pv["plan"]["id"], pv["plan"]["number"], pv["plan"]["revision"], tl, op["id"],
                       json.dumps(pv["segments"]), json.dumps(pv["gaps"]), pv["digest"], body.get("task_id"), now()))
        return {"assembly": {"id": aid, "timeline": tl, "op_id": op["id"]}, "op": op, "preview": pv,
                "next": "Choose timeline %s in the Editing studio to work on it; the previously selected timeline is unchanged." % tl}

    # ---------------------------------------------------------------- output decisions
    def _render(self, c, b, p, did):
        r = c.execute("SELECT * FROM edit_deliverables WHERE id=? AND brand_id=? AND project_id=?", (did, b, p)).fetchone()
        if not r:
            raise NotFound("render")
        return dict(r)

    @staticmethod
    def _record(c, b, p, did, kind, spec_digest, note="", detail=None, actor="founder"):
        c.execute("INSERT INTO output_decisions (brand_id, project_id, deliverable_id, deliverable_key, kind, spec_digest, note, detail,"
                  " actor, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (b, p, did, DELIVERABLE, kind, spec_digest, note, json.dumps(detail or {}, sort_keys=True), actor, now()))

    def _tx(self, b, p, did, fn):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                d = self._render(c, b, p, did)
                spec = self._spec(c, b, p)
                out = fn(c, d, spec)
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
            return out

    def _check(self, d, spec):
        ver = json.loads(d["verification"])
        w, h, dur = ver.get("width"), ver.get("height"), ver.get("duration")
        out = {"render_aspect": _aspect(w, h), "render_duration_s": dur, "width": w, "height": h}
        if spec["spec"]:
            sp = spec["spec"]
            out["planned_aspect"], out["planned_length_s"] = sp["aspect"], sp["target_length_s"]
            out["aspect_matches"] = None if sp["aspect"] is None else out["render_aspect"] == sp["aspect"]
            out["length_difference_s"] = None if sp["target_length_s"] is None or dur is None else round(dur - sp["target_length_s"], 3)
        out["matches"] = out.get("aspect_matches") is not False
        return out

    def assign(self, b, p, did, body):
        _keys(body, ("deliverable",), ("deliverable",))
        if body["deliverable"] != DELIVERABLE:
            raise Invalid("deliverable must be final_export (the planned final video export)")

        def fn(c, d, spec):
            dec = self._decisions(c, d["id"])
            if any(x["kind"] == "assigned" for x in dec):
                raise Conflict("this render is already assigned to the final video export")
            if spec["planned"] is False:
                raise Conflict(spec["note"] + " Add it to the plan, or decide without a plan.")
            chk = self._check(d, spec)
            self._record(c, b, p, d["id"], "assigned", spec["digest"], detail={"spec": spec["spec"], "plan": spec["plan"], "check": chk})
            return chk
        chk = self._tx(b, p, did, fn)
        return {"render": did, "intended": DELIVERABLE, "spec_check": chk}

    def review(self, b, p, did, body):
        _keys(body, ("verdict", "note"), ("verdict",))
        verdict = body["verdict"]
        if verdict not in ("approved", "changes_requested"):
            raise Invalid("verdict must be approved or changes_requested")
        note = _note(body.get("note"), required=verdict == "changes_requested")

        def fn(c, d, spec):
            st = self._derive(c, b, p, d, spec)
            if not st["intended"]:
                raise Conflict("assign this render to an intended deliverable before reviewing it")
            if st["review"] == "changes requested":
                raise Conflict("you requested changes to this render for the final export; that decision stands. Review a new render.")
            if st["integrity_failed"]:
                raise Conflict("this render's file failed its integrity check; it cannot be reviewed")
            if st["review"] == "approved" and verdict == "approved":
                raise Conflict("this render is already approved against the current specification")
            if st["acceptance"] != "not accepted":
                raise Conflict("this render is already accepted; its review is closed")
            self._record(c, b, p, d["id"], "review_approved" if verdict == "approved" else "changes_requested", spec["digest"], note,
                         {"spec": spec["spec"], "plan": spec["plan"]})
        self._tx(b, p, did, fn)
        return self.render_state(b, p, did)

    def _integrity(self, c, b, p, d, spec, path):
        ok = path.is_file() and not path.is_symlink() and sha256_file(path) == d["sha256"]
        if not ok:
            self._record(c, b, p, d["id"], "integrity_failed", spec["digest"],
                         detail={"expected_sha256": d["sha256"], "file_present": path.is_file()}, actor="system")
        return ok

    def accept(self, b, p, did, body):
        _keys(body or {}, ("confirm_spec_mismatch",))
        conf = (body or {}).get("confirm_spec_mismatch", False)
        if not isinstance(conf, bool):
            raise Invalid("confirm_spec_mismatch must be true or false")
        failed = []

        def fn(c, d, spec):
            st = self._derive(c, b, p, d, spec)
            if not st["intended"]:
                raise Conflict("assign this render to an intended deliverable first")
            if st["review"] == "changes requested":
                raise Conflict("you requested changes to this render; it cannot be accepted for the final export")
            if st["review"] == "stale":
                raise Conflict("the final export's specification changed after your review: review this render again before accepting")
            if st["review"] != "approved":
                raise Conflict("a creative review approval is required before final acceptance")
            if st["acceptance"] != "not accepted":
                raise Conflict("this render is already accepted")
            if st["integrity_failed"]:
                raise Conflict("this render's file failed its integrity check; it cannot be accepted")
            chk = self._check(d, spec)
            if not chk["matches"] and not conf:
                raise Needs("the render does not match the planned specification: confirm to accept it anyway", spec_check=chk)
            if not self._integrity(c, b, p, d, spec, self._path(d)):
                failed.append(True)
                return None
            bind = c.execute("SELECT resolve_name FROM edit_bindings WHERE id=?", (d["binding_id"],)).fetchone()
            prev = self._current_acceptance(c, b, p)
            self._record(c, b, p, d["id"], "accepted", spec["digest"], detail={
                "editable_source": {"resolve_project": bind["resolve_name"], "timeline": d["timeline"], "revision": d["revision"]},
                "file_name": d["file_name"], "sha256": d["sha256"], "bytes": d["bytes"], "supersedes": prev, "spec_check": chk,
                "spec_mismatch_confirmed": not chk["matches"]})
        self._tx(b, p, did, fn)
        if failed:
            raise Conflict("integrity check failed: the stored file no longer matches its verified sha256; nothing was accepted")
        return self.render_state(b, p, did)

    def _path(self, d):
        if self.editing is None:
            raise Conflict("the Editing studio is not available")
        return self.editing.deliverable_path(d)

    def prepare_delivery(self, b, p, did):
        """Local delivery: an accepted output (current or superseded) whose bytes still match its sha256. Records the delivery;
        the caller streams the file. Nothing leaves this machine except through the founder's own browser download."""
        out, failed = {}, []

        def fn(c, d, spec):
            st = self._derive(c, b, p, d, spec)
            if st["acceptance"] == "not accepted":
                raise Conflict("only an accepted output can be delivered")
            path = self._path(d)
            if not self._integrity(c, b, p, d, spec, path):
                failed.append(True)
                return
            self._record(c, b, p, d["id"], "delivered", spec["digest"],
                         detail={"method": "local download", "acceptance": st["acceptance"], "sha256": d["sha256"]})
            out.update(path=path, file_name=d["file_name"], acceptance=st["acceptance"])
        self._tx(b, p, did, fn)
        if failed:
            raise Conflict("integrity check failed: the stored file no longer matches its verified sha256; nothing was sent")
        return out

    def render_state(self, b, p, did):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            return self._derive(c, b, p, self._render(c, b, p, did), self._spec(c, b, p))

    # ---------------------------------------------------------------- state of play (only when W4-B records exist)
    def state_items(self, c, b, p, pending, missing):
        """Returns {key: (states, detail)} for footage_capture and final_approval, or {} when no W4-B record exists."""
        out = {}
        has_links = c.execute("SELECT 1 FROM footage_links WHERE brand_id=? AND project_id=? LIMIT 1", (b, p)).fetchone()
        if has_links:
            plan = self._ref_plan(c, b, p)
            bind = self._binding(c, b, p)
            shots, _ = self._coverage(c, b, p, plan, bind, self._imported(c, bind))
            n = {k: sum(s["coverage"] == k for s in shots) for k in COVERAGE}
            gaps = [s for s in shots if s["coverage"] != "covered"]
            for s in gaps[:20]:
                missing.append({"label": f"Footage for shot {s['shot_id']} ({s['subject'] or 'no subject'}): {s['reason']}",
                                "for": "Footage capture", "ref": {"kind": "production", "id": s["shot_id"]}})
            if len(gaps) > 20:
                missing.append({"label": f"{len(gaps) - 20} more shots without current footage (not shown)", "for": "Footage capture",
                                "ref": {"kind": "production"}, "truncated": True})
            out["footage_capture"] = (["available"] if n["covered"] else []) + (["missing"] if gaps else []), \
                f"{n['covered']} of {len(shots)} shots have founder-declared footage" + \
                (f"; {len(gaps)} without current footage" if gaps else "")
        has_dec = c.execute("SELECT 1 FROM output_decisions WHERE brand_id=? AND project_id=? LIMIT 1", (b, p)).fetchone()
        if has_dec:
            spec = self._spec(c, b, p)
            cur = self._current_acceptance(c, b, p)
            n_ids = c.execute("SELECT count(DISTINCT deliverable_id) FROM output_decisions WHERE brand_id=? AND project_id=?",
                              (b, p)).fetchone()[0]
            ids = [r[0] for r in c.execute("SELECT DISTINCT deliverable_id FROM output_decisions WHERE brand_id=? AND project_id=?"
                                           " ORDER BY deliverable_id LIMIT ?", (b, p, LIMIT))]
            if n_ids > len(ids):
                pending.append({"kind": "output_decision", "label": f"{n_ids - len(ids)} more renders with decisions are not shown here",
                                "ref": {"kind": "production"}, "truncated": True})
            states = set()
            for did in ids:
                st = self._derive(c, b, p, self._render(c, b, p, did), spec, cur)
                lbl = {"not reviewed": "Review render {} for the final export", "stale": "Review render {} again: the planned "
                       "specification changed", "approved": "Accept or leave render {} (creative review approved)"}.get(st["review"])
                if lbl and st["acceptance"] == "not accepted" and not st["integrity_failed"]:
                    pending.append({"kind": "output_decision", "label": lbl.format(st["file_name"]), "ref": {"kind": "production", "id": did}})
                    states.add("proposed")
                if st["review"] == "changes requested":
                    states.add("rejected")
                if st["acceptance"] == "current":
                    states.add("approved")
                if st["acceptance"] == "superseded":
                    states.add("superseded")
            out["final_approval"] = (sorted(states), "always yours (final approval is never delegated); " +
                                     (f"accepted output: render {cur}" if cur else "no output accepted yet"))
        return out

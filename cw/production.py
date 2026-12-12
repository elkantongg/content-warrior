"""W4-B end-to-end production (docs/W4B_ACCEPTANCE.md P1–P12): connects plan shots, footage the Resolve project holds, the
assembled timeline, verified renders and the founder's output decisions.

Nothing here is a second production system. Resolve is the timeline and renderer; assembly executes through
`Editing.execute` (`build_timeline`); renders are W3-B's verified `edit_deliverables`; shots are plan items; tasks are office
tasks. This module stores only the founder's own production records (schema v13):
- footage links: a founder DECLARATION that an imported asset range serves a shot. CW has not looked at the footage: it knows
  only what Resolve reported at import (file name, frame rate, frame count), from CW's own import records.
- assemblies: which shot each build_timeline segment serves, and which shots were left as gaps.
- output decisions: an append-only log per render (assigned, review_approved, changes_requested, accepted, integrity_failed,
  download_started / download_completed / download_interrupted; v13 `delivered` rows are kept as written). Editing, rendering,
  technical verification, creative review, acceptance and delivery stay separate.

Closeout (schema v14, S1-S9): a render is assigned to one of three intended deliverables (final_export, final_landscape,
final_vertical); review, rejection, acceptance and supersession are derived per deliverable. The specification check covers
resolution, aspect and duration; a founder-confirmed mismatch is recorded as an exception, never as compliance. A file is hashed
outside the write transaction from one opened handle, and that same handle is streamed.

No model is called, no media is decoded (integrity is a sha256 of the stored bytes), nothing is sent off this machine, and no
read contacts the bridge.
"""
import hashlib
import json
import os
import re
import sqlite3
import threading

from .editing import Invalid, Needs, digest
from .store import Conflict, NotFound, new_id, now

LIMIT = 100  # bounded lists; every cut is disclosed in `truncated`
LINK_LABEL = ("Founder-declared: you said this footage serves this shot. Content Warrior has not looked at the footage; it knows "
              "only the file name, frame rate and frame count Resolve reported when the file was imported.")
DELIVERABLE = "final_export"  # the v13 deliverable: kept, format not declared
DELIVERABLE_LABEL = "Final video export"
FORMATS = {"final_landscape": {"width": 1920, "height": 1080, "aspect": "16:9"},   # = planning.FORMATS (founder decision)
           "final_vertical": {"width": 1080, "height": 1920, "aspect": "9:16"}}
DELIVERABLES = {DELIVERABLE: "Final video export (format not declared)", "final_landscape": "Landscape export (1920×1080, 16:9)",
                "final_vertical": "Vertical export (1080×1920, 9:16)"}
KEYS = tuple(DELIVERABLES)
DURATION_TOLERANCE_S = 0.5  # S3, defined before testing: |measured − target| ≤ 0.5 s complies
FRAMINGS = ("native", "reframed", "fit_letterbox", "not_declared")
FRAMING_LABEL = ("Founder-declared framing. Content Warrior does not reframe automatically and has not inspected the picture: "
                 "whether an output was genuinely reframed for its format or fitted/letterboxed is your declaration only.")
DELIVERY_LABEL = ("A completed download means the server finished sending every byte and flushed it (server-side transfer "
                  "complete; client receipt not confirmed). An interrupted one stopped before that. v13 `delivered` records were "
                  "written when a download started; their outcome was not recorded.")
CHUNK = 256 << 10
_ACTIVE = set()  # download_started ids being streamed by this process
_ACTIVE_LOCK = threading.Lock()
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


def sha256_handle(fh):
    """sha256 of an opened file, read in bounded chunks from its start (the same handle is streamed afterwards)."""
    h = hashlib.sha256()
    fh.seek(0)
    for chunk in iter(lambda: fh.read(1 << 20), b""):
        h.update(chunk)
    fh.seek(0)
    return h.hexdigest()


def _ident(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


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
    def _specs(c, b, p):
        """Each intended deliverable's specification. A plan's specification comes from the latest APPROVED plan only (a draft
        is not authority). final_export keeps its v13 shape (aspect, length, notes) so v13 review digests stay valid; no
        resolution is inferred for it. A format's resolution and aspect are the format's own definition, declared by choosing it."""
        r = c.execute("SELECT id, number, deliverables FROM plans WHERE brand_id=? AND project_id=? AND status='approved'"
                      " ORDER BY number DESC LIMIT 1", (b, p)).fetchone()
        planned = {x["key"]: x for x in json.loads(r["deliverables"])} if r else {}
        plan = {"id": r["id"], "number": r["number"]} if r else None
        out = {}
        for k in KEYS:
            fmt = FORMATS.get(k)
            if not r:
                spec = dict(fmt, format=k, target_length_s=None, notes="") if fmt else None
                note = ("No approved plan: only the format's resolution and aspect are declared." if fmt else
                        "No approved plan: the final export's specification is not declared.")
                out[k] = {"plan": None, "planned": None, "spec": spec, "digest": digest(spec), "note": note}
                continue
            d = planned.get(k)
            if not d:
                out[k] = {"plan": plan, "planned": False, "spec": None, "digest": digest(None),
                          "note": "The approved plan %d does not plan this deliverable." % r["number"]}
                continue
            spec = {"aspect": d.get("aspect"), "target_length_s": d.get("target_length_s"), "notes": d.get("notes") or ""}
            if fmt:
                spec = dict(spec, format=k, width=fmt["width"], height=fmt["height"], aspect=fmt["aspect"])
            out[k] = {"plan": plan, "planned": True, "spec": spec, "digest": digest(spec),
                      "note": "Specification from approved plan %d." % r["number"]}
        return out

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
            specs = self._specs(c, b, p)
            n_ass = c.execute("SELECT count(*) FROM production_assemblies WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
            assemblies = [dict(r, segments=json.loads(r["segments"]), gaps=json.loads(r["gaps"])) for r in c.execute(
                "SELECT a.*, o.status AS op_status FROM production_assemblies a JOIN edit_ops o ON o.id=a.op_id"
                " WHERE a.brand_id=? AND a.project_id=? ORDER BY a.created_at DESC LIMIT ?", (b, p, LIMIT))]
            n_withdrawn = c.execute("SELECT count(*) FROM footage_links WHERE brand_id=? AND project_id=? AND withdrawn_at IS NOT NULL",
                                    (b, p)).fetchone()[0]
            withdrawn = [dict(r) for r in c.execute(
                "SELECT id, shot_id, asset_id, src_in, src_out, created_at, withdrawn_at, withdraw_reason FROM footage_links"
                " WHERE brand_id=? AND project_id=? AND withdrawn_at IS NOT NULL ORDER BY withdrawn_at DESC LIMIT ?", (b, p, LIMIT))]
            renders, n_renders = self._renders(c, b, p, specs)
            currents = self._currents(c, b, p)
            n_failed = c.execute("SELECT count(*) FROM edit_ops WHERE brand_id=? AND project_id=? AND op='render' AND status NOT IN"
                                 " ('done','pending')", (b, p)).fetchone()[0]
            failed = [{"op_id": r["id"], "status": r["status"], "error": r["error"], "created_at": r["created_at"],
                       "technical_verification": "failed or incomplete: no deliverable exists"} for r in c.execute(
                "SELECT id, status, error, created_at FROM edit_ops WHERE brand_id=? AND project_id=? AND op='render' AND status NOT IN"
                " ('done','pending') ORDER BY created_at DESC LIMIT ?", (b, p, LIMIT))]
        deliverables = [{"key": k, "label": DELIVERABLES[k], **specs[k], "current_output": currents.get(k)} for k in KEYS]
        trunc = {k: n for k, n, shown in (("renders", n_renders, len(renders)), ("assemblies", n_ass, len(assemblies)),
                                          ("withdrawn_links", n_withdrawn, len(withdrawn)), ("failed_renders", n_failed, len(failed)))
                 if n > shown}
        return {
            "reference_plan": {k: plan[k] for k in ("id", "number", "status", "revision")} if plan else None,
            "reference_note": ("Shots come from the latest approved plan, else the latest draft." if plan else
                               "No plan: link footage after writing a shot list, or assign renders directly."),
            "binding": bind, "footage": sorted(imported.values(), key=lambda a: a["asset_id"]), "footage_label": LINK_LABEL,
            "shots": shots, "coverage_totals": dict(totals, shots=len(shots)), "orphaned_links": orphans,
            "withdrawn_links": withdrawn, "assemblies": assemblies, "deliverables": deliverables,
            "renders": renders, "failed_renders": failed, "current_outputs": currents,
            # one current output when exactly one deliverable has one; with both formats accepted read current_outputs
            "current_output": next(iter(currents.values())) if len(currents) == 1 else None,
            "framing_label": FRAMING_LABEL, "delivery_label": DELIVERY_LABEL,
            "truncated": trunc, "stages_note": STAGES_NOTE,
            "basis": "Composed by Content Warrior from stored records only. No AI is involved; no footage content was inspected.",
        }

    def _decisions(self, c, did):
        return [dict(r, detail=json.loads(r["detail"])) for r in c.execute(
            "SELECT id, deliverable_key, kind, spec_digest, note, detail, actor, created_at FROM output_decisions WHERE deliverable_id=?"
            " ORDER BY id LIMIT 500", (did,))]

    def _current_acceptance(self, c, b, p, key):
        r = c.execute("SELECT deliverable_id FROM output_decisions WHERE brand_id=? AND project_id=? AND kind='accepted'"
                      " AND deliverable_key=? ORDER BY id DESC LIMIT 1", (b, p, key)).fetchone()
        return r["deliverable_id"] if r else None

    def _currents(self, c, b, p):
        """The current accepted output of each intended deliverable: supersession never crosses deliverables (S5)."""
        return {k: v for k in KEYS for v in [self._current_acceptance(c, b, p, k)] if v}

    @staticmethod
    def _delivery(dec):
        starts = [x for x in dec if x["kind"] == "download_started"]
        ends = {x["detail"].get("start"): x["kind"] for x in dec if x["kind"] in ("download_completed", "download_interrupted")}
        with _ACTIVE_LOCK:
            active = sum(x["id"] in _ACTIVE for x in starts)
        return {"started": len(starts), "completed": sum(v == "download_completed" for v in ends.values()),
                "interrupted": sum(v == "download_interrupted" for v in ends.values()), "in_progress": active,
                "outcome_not_recorded": sum(x["id"] not in ends for x in starts) - active,
                "legacy_started": sum(x["kind"] == "delivered" for x in dec), "label": DELIVERY_LABEL}

    def _derive(self, c, b, p, d, specs, currents=None):
        dec = self._decisions(c, d["id"])
        assigned = next((x for x in dec if x["kind"] == "assigned"), None)
        key = assigned["deliverable_key"] if assigned else None
        mine = [x for x in dec if x["deliverable_key"] == key]  # a render serves one deliverable; nothing crosses it
        spec = specs.get(key) if key else None
        reviews = [x for x in mine if x["kind"] in ("review_approved", "changes_requested")]
        last = reviews[-1] if reviews else None
        rejected = any(x["kind"] == "changes_requested" for x in mine)
        accepted = next((x for x in mine if x["kind"] == "accepted"), None)
        if last is None:
            review = "not reviewed" if assigned else "not assigned"
        elif rejected:
            review = "changes requested"
        elif last["spec_digest"] != spec["digest"]:
            review = "stale"
        else:
            review = "approved"
        cur = (currents or {}).get(key) if currents is not None else (self._current_acceptance(c, b, p, key) if key else None)
        ver = json.loads(d["verification"]) if isinstance(d["verification"], str) else d["verification"]
        delivery = self._delivery(mine)
        return {
            "id": d["id"], "file_name": d["file_name"], "bytes": d["bytes"], "sha256": d["sha256"], "created_at": d["created_at"],
            "editing_source": {"timeline": d["timeline"], "revision": d["revision"]},
            "rendering": {"op_id": d["op_id"], "status": "done"},
            "technical_verification": {"passed": bool(ver.get("checks")) and all(ver["checks"].values()), "checks": ver.get("checks"),
                                       "width": ver.get("width"), "height": ver.get("height"), "fps": ver.get("fps"),
                                       "frames": ver.get("frames"), "duration": ver.get("duration")},
            "intended": key, "intended_label": DELIVERABLES.get(key),
            "spec_check": assigned["detail"].get("check") if assigned else None,
            "framing": ({"declared": assigned["detail"].get("framing", "not_declared"), "label": FRAMING_LABEL} if assigned else None),
            "review": review, "review_note": last["note"] if last else "",
            "acceptance": ("current" if cur == d["id"] else "superseded") if accepted else ("not accepted"),
            "accepted_at": accepted["created_at"] if accepted else None,
            "acceptance_basis": accepted["detail"].get("compliance") if accepted else None,
            "delivery": delivery, "deliveries": delivery["completed"],
            "integrity_failed": any(x["kind"] == "integrity_failed" for x in dec),
            "task_id": d["task_id"], "decisions": dec,
        }

    def _renders(self, c, b, p, specs):
        n = c.execute("SELECT count(*) FROM edit_deliverables WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
        cur = self._currents(c, b, p)
        rows = c.execute("SELECT * FROM edit_deliverables WHERE brand_id=? AND project_id=? ORDER BY created_at DESC LIMIT ?",
                         (b, p, LIMIT)).fetchall()
        return [self._derive(c, b, p, dict(r), specs, cur) for r in rows], n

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
            prev = c.execute("SELECT id FROM edit_ops WHERE request_id=? AND brand_id=? AND project_id=? LIMIT 1",
                             (body["request_id"], b, p)).fetchone()
        if not bind:
            raise Conflict("register a Resolve project in the Editing studio first")
        if body["preview_digest"] != pv["digest"]:
            raise Needs("the assembly changed since you reviewed it (links or plan changed): review it again; nothing was sent",
                        preview=pv)
        if not pv["segments"]:
            raise Conflict("no shot has current footage linked: nothing to assemble")
        if not prev and (used or tl == bind["timeline"]):  # a replay of this same request is settled by Editing.execute
            raise Conflict("timeline %s already exists: an assembly always creates a new timeline" % tl)

        def still_current():  # S9: run under the bridge lock right before the request is recorded and sent
            with self.store._conn() as c2:
                now_pv = self._preview(c2, b, p)[0]
            if now_pv["digest"] != body["preview_digest"]:
                raise Needs("the assembly changed while waiting for the Editing studio (links or plan changed): review it again;"
                            " nothing was sent", preview=now_pv)
        op = self.editing.execute(b, p, {"request_id": body["request_id"], "op": "build_timeline",
                                         "args": {"timeline": tl, "segments": [{k: s[k] for k in ("asset_id", "src_in", "src_out")}
                                                                               for s in pv["segments"]]},
                                         **({"task_id": body["task_id"]} if body.get("task_id") else {})}, authority=still_current)
        if op.get("status") != "done":
            return {"assembly": None, "op": op, "preview": pv}
        # A replay of a done request (same request_id, same arguments: Editing.execute refuses different ones) whose record is
        # missing because the process stopped between the op and the record gets its record now, once (op_id is unique).
        with self.store._conn() as c:
            have = c.execute("SELECT id FROM production_assemblies WHERE op_id=? AND brand_id=? AND project_id=? LIMIT 1",
                             (op["id"], b, p)).fetchone()
            recovered = False
            if have:
                aid = have["id"]
            else:
                aid = new_id("pa")
                try:
                    c.execute("INSERT INTO production_assemblies (id, binding_id, brand_id, project_id, plan_id, plan_number, plan_revision,"
                              " timeline, op_id, segments, gaps, preview_digest, task_id, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                              (aid, bind["id"], b, p, pv["plan"]["id"], pv["plan"]["number"], pv["plan"]["revision"], tl, op["id"],
                               json.dumps(pv["segments"]), json.dumps(pv["gaps"]), pv["digest"], body.get("task_id"), now()))
                    recovered = bool(op.get("replayed"))
                except sqlite3.IntegrityError:  # a concurrent replay recorded it first
                    aid = c.execute("SELECT id FROM production_assemblies WHERE op_id=? LIMIT 1", (op["id"],)).fetchone()["id"]
        return {"assembly": {"id": aid, "timeline": tl, "op_id": op["id"], "recovered": recovered}, "op": op, "preview": pv,
                "next": "Choose timeline %s in the Editing studio to work on it; the previously selected timeline is unchanged." % tl}

    # ---------------------------------------------------------------- output decisions
    def _render(self, c, b, p, did):
        r = c.execute("SELECT * FROM edit_deliverables WHERE id=? AND brand_id=? AND project_id=?", (did, b, p)).fetchone()
        if not r:
            raise NotFound("render")
        return dict(r)

    @staticmethod
    def _record(c, b, p, did, key, kind, spec_digest, note="", detail=None, actor="founder"):
        cur = c.execute("INSERT INTO output_decisions (brand_id, project_id, deliverable_id, deliverable_key, kind, spec_digest, note,"
                        " detail, actor, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                        (b, p, did, key, kind, spec_digest, note, json.dumps(detail or {}, sort_keys=True), actor, now()))
        return cur.lastrowid

    def _tx(self, b, p, did, fn):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                d = self._render(c, b, p, did)
                out = fn(c, d, self._specs(c, b, p))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
            return out

    def _read(self, b, p, did):
        """Render row and derived state without a write lock (early refusals before any file work)."""
        self.store.get_project(b, p)
        with self.store._conn() as c:
            d = self._render(c, b, p, did)
            return d, self._derive(c, b, p, d, self._specs(c, b, p))

    @staticmethod
    def _check(d, sp):
        """S3: resolution, aspect and duration, each pass / fail / not declared / not measured. Nothing is inferred: a requirement
        the specification does not declare is reported as not declared, never as passed."""
        ver = json.loads(d["verification"])
        w, h, dur = ver.get("width"), ver.get("height"), ver.get("duration")
        spec = (sp or {}).get("spec") or {}
        out = {"render_aspect": _aspect(w, h), "render_duration_s": dur, "width": w, "height": h,
               "duration_tolerance_s": DURATION_TOLERANCE_S}

        def res(declared, measured, ok):
            if declared is None:
                return {"declared": None, "measured": measured, "result": "not declared"}
            if measured is None:
                return {"declared": declared, "measured": None, "result": "not measured"}
            return {"declared": declared, "measured": measured, "result": "pass" if ok() else "fail"}
        rq = {
            "resolution": res([spec["width"], spec["height"]] if spec.get("width") else None, [w, h] if w and h else None,
                              lambda: (w, h) == (spec["width"], spec["height"])),
            "aspect": res(spec.get("aspect"), out["render_aspect"], lambda: out["render_aspect"] == spec["aspect"]),
            "duration": res(spec.get("target_length_s"), dur, lambda: abs(dur - spec["target_length_s"]) <= DURATION_TOLERANCE_S),
        }
        out["requirements"] = rq
        declared = [k for k, v in rq.items() if v["result"] != "not declared"]
        failed = [k for k in declared if rq[k]["result"] != "pass"]
        out["compliance"] = "no_specification" if not declared else ("non_compliant" if failed else "compliant")
        out["failed_requirements"] = failed
        if spec:  # v13 fields, kept for existing readers
            out["planned_aspect"], out["planned_length_s"] = spec.get("aspect"), spec.get("target_length_s")
            out["aspect_matches"] = None if spec.get("aspect") is None else out["render_aspect"] == spec["aspect"]
            out["length_difference_s"] = None if spec.get("target_length_s") is None or dur is None else round(dur - spec["target_length_s"], 3)
        out["matches"] = out["compliance"] != "non_compliant"
        return out

    def assign(self, b, p, did, body):
        _keys(body, ("deliverable", "framing"), ("deliverable",))
        key, framing = body["deliverable"], body.get("framing", "not_declared")
        if key not in DELIVERABLES:
            raise Invalid("deliverable must be one of %s" % list(KEYS))
        if framing not in FRAMINGS:
            raise Invalid("framing must be one of %s" % list(FRAMINGS))

        def fn(c, d, specs):
            prev = next((x for x in self._decisions(c, d["id"]) if x["kind"] == "assigned"), None)
            if prev:
                raise Conflict("this render is already assigned to %s; a render serves one intended deliverable"
                               % DELIVERABLES[prev["deliverable_key"]])
            sp = specs[key]
            if sp["planned"] is False:
                raise Conflict(sp["note"] + " Add it to the plan, or decide without a plan.")
            chk = self._check(d, sp)
            self._record(c, b, p, d["id"], key, "assigned", sp["digest"],
                         detail={"spec": sp["spec"], "plan": sp["plan"], "check": chk, "framing": framing})
            return chk
        chk = self._tx(b, p, did, fn)
        return {"render": did, "intended": key, "spec_check": chk, "framing": {"declared": framing, "label": FRAMING_LABEL}}

    def review(self, b, p, did, body):
        _keys(body, ("verdict", "note"), ("verdict",))
        verdict = body["verdict"]
        if verdict not in ("approved", "changes_requested"):
            raise Invalid("verdict must be approved or changes_requested")
        note = _note(body.get("note"), required=verdict == "changes_requested")

        def fn(c, d, specs):
            st = self._derive(c, b, p, d, specs)
            if not st["intended"]:
                raise Conflict("assign this render to an intended deliverable before reviewing it")
            if st["review"] == "changes requested":
                raise Conflict("you requested changes to this render for %s; that decision stands. Review a new render."
                               % DELIVERABLES[st["intended"]])
            if st["integrity_failed"]:
                raise Conflict("this render's file failed its integrity check; it cannot be reviewed")
            if st["review"] == "approved" and verdict == "approved":
                raise Conflict("this render is already approved against the current specification")
            if st["acceptance"] != "not accepted":
                raise Conflict("this render is already accepted; its review is closed")
            sp = specs[st["intended"]]
            self._record(c, b, p, d["id"], st["intended"], "review_approved" if verdict == "approved" else "changes_requested",
                         sp["digest"], note, {"spec": sp["spec"], "plan": sp["plan"]})
        self._tx(b, p, did, fn)
        return self.render_state(b, p, did)

    # ---- the verified handle (S7, S8): opened once, never through a symlink, hashed outside any write transaction
    def _open_verified(self, d):
        """Returns (handle, identity) or (None, reason). A size different from the recorded bytes is refused before hashing."""
        path = self._path(d)
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        except OSError:
            return None, {"file_present": path.is_file(), "reason": "missing or not a regular file"}
        fh = os.fdopen(fd, "rb")
        try:
            st = os.fstat(fh.fileno())
            if not (st.st_mode & 0o170000) == 0o100000:
                raise ValueError("not a regular file")
            if st.st_size != d["bytes"]:
                fh.close()
                return None, {"file_present": True, "reason": "size %d differs from the recorded %d bytes" % (st.st_size, d["bytes"])}
            if sha256_handle(fh) != d["sha256"]:
                fh.close()
                return None, {"file_present": True, "reason": "sha256 differs"}
            return fh, _ident(st)
        except BaseException:
            fh.close()
            raise

    def _same_file(self, fh, ident, d):
        """The handle is unchanged since it was hashed, and the path still names that same file."""
        try:
            return _ident(os.fstat(fh.fileno())) == ident and _ident(os.stat(self._path(d), follow_symlinks=False)) == ident
        except OSError:
            return False

    def _fail_integrity(self, b, p, did, detail):
        def fn(c, d, specs):
            key = (next((x for x in self._decisions(c, d["id"]) if x["kind"] == "assigned"), None) or {}).get("deliverable_key")
            key = key or DELIVERABLE
            self._record(c, b, p, d["id"], key, "integrity_failed", specs[key]["digest"],
                         detail=dict(detail, expected_sha256=d["sha256"]), actor="system")
        self._tx(b, p, did, fn)

    @staticmethod
    def _accept_gate(st, chk, conf):
        if not st["intended"]:
            raise Conflict("assign this render to an intended deliverable first")
        if st["review"] == "changes requested":
            raise Conflict("you requested changes to this render; it cannot be accepted for %s" % DELIVERABLES[st["intended"]])
        if st["review"] == "stale":
            raise Conflict("the specification of %s changed after your review: review this render again before accepting"
                           % DELIVERABLES[st["intended"]])
        if st["review"] != "approved":
            raise Conflict("a creative review approval is required before final acceptance")
        if st["acceptance"] != "not accepted":
            raise Conflict("this render is already accepted")
        if st["integrity_failed"]:
            raise Conflict("this render's file failed its integrity check; it cannot be accepted")
        if not chk["matches"] and not conf:
            raise Needs("the render does not meet the planned specification (%s): confirm to accept it as a specification "
                        "exception" % ", ".join(chk["failed_requirements"]), spec_check=chk)

    def accept(self, b, p, did, body):
        _keys(body or {}, ("confirm_spec_mismatch",))
        conf = (body or {}).get("confirm_spec_mismatch", False)
        if not isinstance(conf, bool):
            raise Invalid("confirm_spec_mismatch must be true or false")
        from . import holds
        with self.store._conn() as c:  # F3-C R8: no final acceptance while unconfirmed details remain (checked first)
            holds.check_final(c, b, p, "accepting this output")
        d, st = self._read(b, p, did)  # early refusals: no file work for a decision that cannot be made
        if st["intended"]:
            with self.store._conn() as c:
                self._accept_gate(st, self._check(d, self._specs(c, b, p)[st["intended"]]), conf)
        else:
            self._accept_gate(st, {"matches": True}, conf)
        fh, ident = self._open_verified(d)  # S8: hashed outside the write transaction
        if fh is None:
            self._fail_integrity(b, p, did, ident)
            raise Conflict("integrity check failed: the stored file no longer matches its verified sha256; nothing was accepted")
        try:
            def fn(c, d, specs):  # authority re-derived under the write lock
                st = self._derive(c, b, p, d, specs)
                sp = specs[st["intended"]] if st["intended"] else None
                chk = self._check(d, sp)
                self._accept_gate(st, chk, conf)
                if not self._same_file(fh, ident, d):
                    raise Conflict("the stored file changed while it was being checked; nothing was accepted")
                bind = c.execute("SELECT resolve_name FROM edit_bindings WHERE id=?", (d["binding_id"],)).fetchone()
                prev = self._current_acceptance(c, b, p, st["intended"])
                basis = {"compliant": "compliant", "non_compliant": "founder_exception"}.get(chk["compliance"], "no_specification")
                self._record(c, b, p, d["id"], st["intended"], "accepted", sp["digest"], detail={
                    "editable_source": {"resolve_project": bind["resolve_name"], "timeline": d["timeline"], "revision": d["revision"]},
                    "file_name": d["file_name"], "sha256": d["sha256"], "bytes": d["bytes"], "supersedes": prev, "spec_check": chk,
                    "spec_mismatch_confirmed": not chk["matches"], "compliance": basis,
                    "failed_requirements": chk["failed_requirements"]})
            self._tx(b, p, did, fn)
        finally:
            fh.close()
        return self.render_state(b, p, did)

    def _path(self, d):
        if self.editing is None:
            raise Conflict("the Editing studio is not available")
        return self.editing.deliverable_path(d)

    # ---- local delivery (S6, S7)
    def prepare_delivery(self, b, p, did):
        """An accepted output (current or superseded) is opened once and verified (size, then sha256) outside any write
        transaction; `download_started` is recorded only then, before any byte is sent. The caller streams the returned handle
        with `stream_delivery`, which records the outcome. Nothing leaves this machine except through the founder's own browser."""
        from . import holds
        with self.store._conn() as c:  # F3-C R8: no delivery while unconfirmed details remain (checked first)
            holds.check_final(c, b, p, "delivering this output")
        d, st = self._read(b, p, did)
        if st["acceptance"] == "not accepted":
            raise Conflict("only an accepted output can be delivered")
        fh, ident = self._open_verified(d)
        if fh is None:
            self._fail_integrity(b, p, did, ident)
            raise Conflict("integrity check failed: the stored file no longer matches its verified sha256; nothing was sent")
        try:
            def fn(c, d, specs):
                st = self._derive(c, b, p, d, specs)
                if st["acceptance"] == "not accepted":
                    raise Conflict("only an accepted output can be delivered")
                if not self._same_file(fh, ident, d):
                    raise Conflict("the stored file changed while it was being checked; nothing was sent")
                sid = self._record(c, b, p, d["id"], st["intended"], "download_started", specs[st["intended"]]["digest"],
                                   detail={"method": "local download", "acceptance": st["acceptance"], "sha256": d["sha256"],
                                           "bytes": d["bytes"]})
                return sid, st["acceptance"]
            sid, acc = self._tx(b, p, did, fn)
        except BaseException:
            fh.close()
            raise
        with _ACTIVE_LOCK:
            _ACTIVE.add(sid)
        return {"fh": fh, "ident": ident, "size": d["bytes"], "file_name": d["file_name"], "acceptance": acc, "start_id": sid}

    def stream_delivery(self, b, p, did, dl, write, flush, before=None):
        """Streams the verified handle in bounded chunks. Before every chunk the handle's identity is compared with the one
        hashed; a change withholds the rest (the client never holds a complete file) and is recorded. Outcomes: completed (every
        byte written and flushed by the server; client receipt not confirmed) or interrupted."""
        fh, size, sent, why, changed = dl["fh"], dl["size"], 0, None, False
        try:
            if before:
                before()
            fh.seek(0)
            while sent < size:
                # dev, inode, size, mtime: ctime is left out here because replacing or unlinking the path (which does not
                # change the bytes this handle serves) also changes the held file's ctime
                if _ident(os.fstat(fh.fileno()))[:4] != dl["ident"][:4]:
                    changed, why = True, "the stored file changed during the transfer; the rest was withheld"
                    break
                chunk = fh.read(min(CHUNK, size - sent))
                if not chunk:
                    changed, why = True, "the stored file is shorter than verified; the rest was withheld"
                    break
                write(chunk)
                sent += len(chunk)
            if not changed:
                flush()
        except (OSError, ValueError) as e:  # client disconnect, reset or timeout (all OSError) or a closed stream
            why = "transfer stopped: %s" % type(e).__name__
        finally:
            fh.close()
            with _ACTIVE_LOCK:
                _ACTIVE.discard(dl["start_id"])
        done = why is None

        def fn(c, d, specs):
            key = next(x for x in self._decisions(c, d["id"]) if x["kind"] == "assigned")["deliverable_key"]
            dg = specs[key]["digest"]
            if done:
                self._record(c, b, p, d["id"], key, "download_completed", dg, actor="system", detail={
                    "start": dl["start_id"], "bytes_sent": sent,
                    "label": "server-side transfer complete; client receipt not confirmed"})
            else:
                self._record(c, b, p, d["id"], key, "download_interrupted", dg, actor="system",
                             detail={"start": dl["start_id"], "bytes_sent": sent, "reason": why})
                if changed:
                    self._record(c, b, p, d["id"], key, "integrity_failed", dg, actor="system",
                                 detail={"expected_sha256": d["sha256"], "file_present": True, "reason": why})
        self._tx(b, p, did, fn)
        return {"outcome": "completed" if done else "interrupted", "bytes_sent": sent, "reason": why, "changed": changed}

    def recover(self):
        """At startup (no download is being streamed): every download_started without an outcome gets a system
        download_interrupted. It is never reported as completed."""
        with self.store._conn() as c:
            rows = [dict(r) for r in c.execute(
                "SELECT s.id, s.brand_id, s.project_id, s.deliverable_id, s.deliverable_key, s.spec_digest FROM output_decisions s"
                " WHERE s.kind='download_started' AND NOT EXISTS (SELECT 1 FROM output_decisions t WHERE t.deliverable_id=s.deliverable_id"
                " AND t.kind IN ('download_completed','download_interrupted') AND json_extract(t.detail, '$.start')=s.id)"
                " ORDER BY s.id LIMIT 1000")]
            with _ACTIVE_LOCK:
                rows = [r for r in rows if r["id"] not in _ACTIVE]
            for r in rows:
                self._record(c, r["brand_id"], r["project_id"], r["deliverable_id"], r["deliverable_key"], "download_interrupted",
                             r["spec_digest"], actor="system", detail={"start": r["id"], "bytes_sent": None, "reason":
                                                                        "Content Warrior stopped before the transfer outcome was recorded"})
        return len(rows)

    def render_state(self, b, p, did):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            return self._derive(c, b, p, self._render(c, b, p, did), self._specs(c, b, p))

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
            specs = self._specs(c, b, p)
            cur = self._currents(c, b, p)
            n_ids = c.execute("SELECT count(DISTINCT deliverable_id) FROM output_decisions WHERE brand_id=? AND project_id=?",
                              (b, p)).fetchone()[0]
            ids = [r[0] for r in c.execute("SELECT DISTINCT deliverable_id FROM output_decisions WHERE brand_id=? AND project_id=?"
                                           " ORDER BY deliverable_id LIMIT ?", (b, p, LIMIT))]
            if n_ids > len(ids):
                pending.append({"kind": "output_decision", "label": f"{n_ids - len(ids)} more renders with decisions are not shown here",
                                "ref": {"kind": "production"}, "truncated": True})
            states = set()
            for did in ids:
                st = self._derive(c, b, p, self._render(c, b, p, did), specs, cur)
                lbl = {"not reviewed": "Review render {} for {}", "stale": "Review render {} again: the planned "
                       "specification of {} changed", "approved": "Accept or leave render {} for {} (creative review approved)"}.get(st["review"])
                if lbl and st["acceptance"] == "not accepted" and not st["integrity_failed"]:
                    pending.append({"kind": "output_decision", "label": lbl.format(st["file_name"], DELIVERABLES[st["intended"]].lower()),
                                    "ref": {"kind": "production", "id": did}})
                    states.add("proposed")
                if st["review"] == "changes requested":
                    states.add("rejected")
                if st["acceptance"] == "current":
                    states.add("approved")
                if st["acceptance"] == "superseded":
                    states.add("superseded")
            out["final_approval"] = (sorted(states), "always yours (final approval is never delegated); " +
                                     ("; ".join(f"{DELIVERABLES[k].lower()}: render {v}" for k, v in cur.items()) if cur
                                      else "no output accepted yet"))
        return out

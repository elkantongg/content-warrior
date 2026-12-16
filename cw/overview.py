"""W4-A project overview (docs/W4A_ACCEPTANCE.md U2–U6): one read-only view of a project, composed from records that the
existing modules already own. It stores nothing, calls no model, never contacts the bridge or Resolve, and offers no
decision control: decisions stay on the pages that own them. Every query is per project and bounded.
"""
import json

from .office import Office
from .planning import DELIVERABLES, DELIV_KIND

LIMIT = 50
DELIV_LABEL = {k: lbl for k, lbl, _ in DELIVERABLES}
ENTRY_POINTS = [  # U5: any of these can come first; none is required before another
    ("partner", "Talk it through with the Creative Partner", "Start from an idea, a question or nothing at all."),
    ("brief", "Write or revise the brief", "Optional. A conversation or a plan can start without one."),
    ("references", "Add reference footage", "Upload and measure references you already have."),
    ("consultation", "Shape a creative direction", "Optional before planning; a plan records when it has none."),
    ("moodboards", "Explore with a moodboard", "Optional. Collect pictures, colours and words, and link a board to what it informs."),  # F4-C.3
    ("plan", "Plan production", "Treatment, script, storyboard, shot list and schedule; bring your own script if you have one."),
    ("office", "Coordinate responsibilities and tasks", "Who holds what, what is missing, what waits for you."),
    ("editing", "Work on the Resolve timeline", "Register a Resolve project, edit, render and verify."),
    ("production", "Connect footage, assembly and outputs", "Link footage to shots, assemble, and decide on renders."),  # W4-B
]


class Overview:
    def __init__(self, store):
        self.store = store
        self.office = Office(store)

    def project(self, b, p):
        pr = self.store.get_project(b, p)  # 404 if the project is not this workspace's
        state = self.office.state_of_play(b, p)
        from .production import Production
        prod = Production(self.store).state(b, p)
        with self.store._conn() as c:
            out = {
                "project": {"id": p, "brand_id": b, "name": pr["name"], "status": pr["status"], "summary": pr.get("summary") or ""},
                "state": state,
                "editing": self._editing(c, b, p),
                "conversations": [dict(r) for r in c.execute(
                    "SELECT v.id, v.title, v.updated_at, (SELECT count(*) FROM messages m WHERE m.conversation_id=v.id) AS messages"
                    " FROM conversations v WHERE v.brand_id=? AND v.project_id=? ORDER BY v.updated_at DESC LIMIT ?", (b, p, LIMIT))],
                "relationships": self._relationships(c, b, p),
                "entry_points": [{"key": k, "label": lbl, "hint": hint} for k, lbl, hint in ENTRY_POINTS],
                "production": {  # W4-B: a summary; decisions are made on the Production page
                    "reference_plan": prod["reference_plan"], "coverage": prod["coverage_totals"],
                    "assemblies": [{k: a[k] for k in ("id", "timeline", "op_id", "plan_number", "created_at")} for a in prod["assemblies"][:10]],
                    "current_output": prod["current_output"], "current_outputs": prod["current_outputs"],
                    "renders": [{k: r[k] for k in ("id", "file_name", "intended", "review", "acceptance", "deliveries")} for r in prod["renders"][:10]],
                    "renders_total": prod["truncated"].get("renders", len(prod["renders"])),
                },
                "basis": "Composed by Content Warrior from stored records only. Reading it changes nothing. No AI is involved.",
            }
            out["truncated"] = self._truncation(c, b, p, out)  # W4-B P10b: every cut list says so
        from .moodlinks import Links
        out["moodboards"] = Links(self.store).summary(b, p)  # F4-C.3 Y6: read-only; empty is normal
        from .agency import Agency  # W4-C C6: the agency view travels with the overview (one request per render)
        out["agency"] = Agency(self.store).view(b, p)
        return out

    @staticmethod
    def _truncation(c, b, p, out):
        """Total vs shown for every bounded list of the overview; only cut lists are named."""
        def n(sql):
            return c.execute(sql, (b, p)).fetchone()[0]
        ed, rel, pr = out["editing"], out["relationships"], out["production"]
        checks = [("conversations", n("SELECT count(*) FROM conversations WHERE brand_id=? AND project_id=?"), len(out["conversations"])),
                  ("tasks", n("SELECT count(*) FROM office_tasks WHERE brand_id=? AND project_id=?"), len(rel["tasks"])),
                  ("editing_requests", n("SELECT count(*) FROM edit_assist_requests WHERE brand_id=? AND project_id=?"),
                   len(rel["editing_requests"])),
                  ("production_renders", pr["renders_total"], len(pr["renders"]))]
        if ed.get("bound"):
            checks += [("renders", n("SELECT count(*) FROM edit_deliverables WHERE brand_id=? AND project_id=?"), len(ed["renders"])),
                       ("reconciliation", n("SELECT count(*) FROM edit_ops WHERE brand_id=? AND project_id=? AND status='needs_reconciliation'"),
                        len(ed["reconciliation"]))]
        res = {k: {"total": t, "shown": s} for k, t, s in checks if t > s}
        if out["state"].get("truncated"):
            res["state"] = out["state"]["truncated"]
        return res

    @staticmethod
    def _editing(c, b, p):
        bind = c.execute("SELECT id, resolve_name, timeline FROM edit_bindings WHERE brand_id=? AND project_id=?", (b, p)).fetchone()
        if not bind:
            return {"bound": False}
        q = (bind["id"],)
        rev = c.execute("SELECT revision, created_at FROM edit_revision_log WHERE binding_id=? AND timeline IS ? ORDER BY id DESC LIMIT 1",
                        (bind["id"], bind["timeline"])).fetchone()
        return {
            "bound": True, "resolve_name": bind["resolve_name"], "timeline": bind["timeline"],
            "revision": dict(rev) if rev else None,
            "renders": [dict(r) for r in c.execute(
                "SELECT id, file_name, timeline, revision, task_id, created_at FROM edit_deliverables WHERE binding_id=?"
                " ORDER BY created_at DESC LIMIT ?", q + (LIMIT,))],
            "reconciliation": [dict(r) for r in c.execute(
                "SELECT id, op, created_at FROM edit_ops WHERE binding_id=? AND status='needs_reconciliation' ORDER BY created_at LIMIT ?",
                q + (LIMIT,))],
            "ops": {r["status"]: r["n"] for r in c.execute("SELECT status, count(*) AS n FROM edit_ops WHERE binding_id=? GROUP BY status", q)},
        }

    @staticmethod
    def _relationships(c, b, p):
        out = {}
        pl = c.execute("SELECT id, number, status, revision, deliverables, sources FROM plans WHERE brand_id=? AND project_id=?"
                       " AND status IN ('draft','approved') ORDER BY (status='draft') DESC, number DESC LIMIT 1", (b, p)).fetchone()
        if pl:
            src = json.loads(pl["sources"])
            renders = c.execute("SELECT count(*) FROM edit_deliverables WHERE brand_id=? AND project_id=?", (b, p)).fetchone()[0]
            out["plan"] = {"id": pl["id"], "number": pl["number"], "status": pl["status"], "revision": pl["revision"],
                           "brief": src.get("brief"), "direction": src.get("direction"),
                           "planned_outputs": [{"key": x["key"], "label": DELIV_LABEL[x["key"]], "verified_renders": renders,
                                                "note": "Verified renders exist in the Editing studio; none is accepted as this planned "
                                                        "output unless you decide so." if renders else "Nothing rendered yet."}
                                               for x in json.loads(pl["deliverables"]) if DELIV_KIND[x["key"]] == "planned_output"]}
        tasks = []
        for t in c.execute("SELECT id, title, status, responsibility FROM office_tasks WHERE brand_id=? AND project_id=?"
                           " ORDER BY created_at LIMIT ?", (b, p, LIMIT)).fetchall():
            ops = [dict(r) for r in c.execute("SELECT id, op, status FROM edit_ops WHERE brand_id=? AND project_id=? AND task_id=?"
                                              " ORDER BY created_at LIMIT ?", (b, p, t["id"], LIMIT))]
            rend = [dict(r) for r in c.execute("SELECT id, file_name FROM edit_deliverables WHERE brand_id=? AND project_id=? AND task_id=?"
                                               " ORDER BY created_at LIMIT ?", (b, p, t["id"], LIMIT))]
            tasks.append(dict(t, ops=ops, renders=rend))
        out["tasks"] = tasks
        reqs = []
        for r in c.execute("SELECT r.id, r.instruction, r.conversation_id, r.created_at, v.title AS conversation_title"
                           " FROM edit_assist_requests r LEFT JOIN conversations v ON v.id=r.conversation_id AND v.brand_id=r.brand_id"
                           " WHERE r.brand_id=? AND r.project_id=? ORDER BY r.created_at DESC LIMIT ?", (b, p, LIMIT)).fetchall():
            props = [dict(x) for x in c.execute("SELECT id, status, op_id FROM edit_proposals WHERE brand_id=? AND project_id=?"
                                                " AND request_id=? ORDER BY created_at LIMIT ?", (b, p, r["id"], LIMIT))]
            reqs.append(dict(r, instruction=r["instruction"][:160], proposals=props))
        out["editing_requests"] = reqs
        return out

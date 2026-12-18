"""F4-D.4 server criteria (docs/F4D4_ACCEPTANCE.md §3 U1-U10, §4 I1-I9 with amendment 1 I5a-I5e, §6 B2-B3). Synthetic records and fictional
workspaces only. No model, network, Resolve or founder data. Browser criteria: tests/test_f4d4_browser.py; the cross-surface scenario:
tests/test_f4d4_flow_browser.py."""
import copy
import json
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import approval, planning, recordrefs as rr, restore, store as SM  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound, Store  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as T3  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO, Client, Server, approve_via_preview  # noqa: E402

OUT = REPO / "evidence/f4d4"
scene, content = S.scene, S.content
QUIET = ('INSERT INTO "ui_state"', 'INSERT INTO "workspace_ui"', 'INSERT INTO "sessions"')


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


def tables(dump_text):
    out = {}
    for line in dump_text.splitlines():
        m = re.match(r'INSERT INTO "([^"]+)"', line)
        if m:
            out.setdefault(m.group(1), []).append(line)
    return out


class Base(S.Base):
    link = T3.Links.link

    def setUp(self):
        super().setUp()
        self.L = T3.moodlinks.Links(self.a.store)

    def op(self, n):
        return "eo_%016x" % n

    def csave(self, d, ct, cv, op, scope=None, grant="own"):
        """An inline conversation save as the editor sends it: its grant, its scope and its operation."""
        body = {"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": copy.deepcopy(ct), "made_in": cv}
        if scope is not None:
            body["scope"] = scope
        if op is not None:
            body["operation"] = op
        rev, dv, c2 = planning.save_request(body)
        sc, mi = planning.save_options(body)
        g = self.grant("plan", d["id"], mi, sc) if grant == "own" else grant
        return self.a.plans.save_draft(self.a.A, self.a.pA, d["id"], rev, dv, c2, sc, mi, g, rr.operation_value(body))

    def receipts(self):
        return [tuple(r) for r in self.a.q("SELECT operation, conversation_id, kind, record_id, base_revision, outcome, revision FROM edit_receipts ORDER BY created_at, operation")]

    def rows(self, d):
        return self.a.q("SELECT COUNT(*) FROM plan_revisions WHERE plan_id=?", d["id"])[0][0]


# ---------------------------------------------------------------- U1-U9 edit receipts
class Receipts(Base):
    def test_u1_u5_applied_once(self):
        d = self.save(self.draft(), S.rich())
        cv = self.conversation()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "once (fictional)"
        out = self.csave(d, ct, cv, self.op(1), {"section": "scenes"})
        self.assertEqual(out["revision"], d["revision"] + 1)
        self.assertEqual(self.receipts(), [(self.op(1), cv, "plan", d["id"], d["revision"], "applied", d["revision"] + 1)])
        dump, n = self.dump(), self.rows(d)
        with self.assertRaisesRegex(Conflict, f"already applied as revision {out['revision']}"):
            self.csave(out, ct, cv, self.op(1), {"section": "scenes"})
        self.assertEqual((self.dump(), self.rows(d)), (dump, n))
        c = sqlite3.connect(self.a.root / "cw.sqlite3")
        try:
            with self.assertRaises(sqlite3.IntegrityError):  # U5: one receipt per operation
                c.execute("INSERT INTO edit_receipts (operation, brand_id, project_id, conversation_id, kind, record_id, base_revision, outcome, revision, created_at)"
                          " VALUES (?,?,?,?,'plan',?,?,'applied',?,'x')", (self.op(1), self.a.A, self.a.pA, cv, d["id"], out["revision"], out["revision"] + 1))
            for sql in ("UPDATE edit_receipts SET outcome='fenced', revision=NULL", "DELETE FROM edit_receipts"):
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)
        finally:
            c.close()
        note("u1_u5_applied_once.json", {"receipts": self.receipts(), "revisions": n})

    def test_u2_fence_then_late_arrival(self):
        d = self.save(self.draft(), S.rich())
        cv = self.conversation()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "late (fictional)"
        got = self.R.check_edit(self.a.A, cv, self.op(2), {"kind": "plan", "record": d["id"], "revision": d["revision"]})
        self.assertEqual((got["outcome"], got["fenced_now"]), ("not_applied", True))
        dump = self.dump()
        with self.assertRaisesRegex(Conflict, "fenced as not applied"):
            self.csave(d, ct, cv, self.op(2), {"section": "scenes"})
        self.assertEqual(self.dump(), dump)
        again = self.R.check_edit(self.a.A, cv, self.op(2), {"kind": "plan", "record": d["id"], "revision": d["revision"]})
        self.assertEqual((again["outcome"], again["fenced_now"]), ("not_applied", False))
        # a new operation from the same editor is written once
        out = self.csave(d, ct, cv, self.op(3), {"section": "scenes"})
        applied = self.R.check_edit(self.a.A, cv, self.op(3), {"kind": "plan", "record": d["id"], "revision": d["revision"]})
        self.assertEqual((applied["outcome"], applied["revision"]), ("applied", out["revision"]))
        note("u2_fence.json", {"first_check": got, "late_arrival": "refused 409", "second_check": again, "new_operation": applied})

    def test_u2_busy_lock_is_still_unknown(self):
        d = self.save(self.draft(), S.rich())
        cv = self.conversation()
        c = sqlite3.connect(self.a.root / "cw.sqlite3", timeout=0.1, isolation_level=None)
        try:
            c.execute("BEGIN IMMEDIATE")
            got = self.R.check_edit(self.a.A, cv, self.op(4), {"kind": "plan", "record": d["id"], "revision": d["revision"]})
        finally:
            c.execute("ROLLBACK")
            c.close()
        self.assertEqual(got["outcome"], "unknown")
        self.assertEqual(self.receipts(), [])  # nothing fenced
        note("u2_busy.json", got)

    def test_u3_identical_content_by_another_operation(self):
        d = self.save(self.draft(), S.rich())
        cv = self.conversation()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "same words (fictional)"
        other = self.csave(d, ct, cv, self.op(6), {"section": "scenes"})  # the original (op 5) never arrived
        got = self.R.check_edit(self.a.A, cv, self.op(5), {"kind": "plan", "record": d["id"], "revision": d["revision"]})
        self.assertEqual(got["outcome"], "not_applied")
        self.assertEqual(other["revision"], d["revision"] + 1)
        note("u3_other_operation.json", {"original": got, "other": self.receipts()})

    def test_u7_scope_and_grants_unchanged(self):
        a = self.a
        d = self.save(self.draft(), S.rich())
        cv, cv2 = self.conversation(), self.conversation()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "scoped (fictional)"
        out = {}
        dump = self.dump()
        for name, fn, err in (
                ("page save with an operation", lambda: self.a.plans.save_draft(a.A, a.pA, d["id"], d["revision"], [{"key": "storyboard", "notes": "", "aspect": None, "target_length_s": None}],
                                                                                 planning.content(copy.deepcopy(ct)), None, "page", None, self.op(7)), Conflict),
                ("no grant", lambda: self.csave(d, ct, cv, self.op(8), {"section": "scenes"}, grant=None), Conflict),
                ("stale revision", lambda: self.csave({**d, "revision": d["revision"] - 1}, ct, cv, self.op(9), {"section": "scenes"}), Conflict),
                ("malformed operation", lambda: rr.operation_value({"operation": "eo_xyz"}), v.ValidationError)):
            with self.assertRaises(err, msg=name) as e:
                fn()
            out[name] = str(e.exception)
        self.assertEqual(self.dump(), dump)  # nothing written, no receipt
        applied = self.csave(d, ct, cv, self.op(10), {"section": "scenes"})
        for name, fn in (("another conversation", lambda: self.csave(applied, ct, cv2, self.op(10), {"section": "scenes"})),):
            with self.assertRaisesRegex(Conflict, "belongs to another save"):
                fn()
            out[name] = "refused"
        for name, (b, c_, body) in {"other workspace": (a.B, cv, {"kind": "plan", "record": d["id"], "revision": 1}),
                                    "other kind": (a.A, cv, {"kind": "direction", "record": d["id"], "revision": 1}),
                                    "other conversation": (a.A, cv2, {"kind": "plan", "record": d["id"], "revision": 1})}.items():
            with self.assertRaises((NotFound, v.ValidationError), msg=name):
                self.R.check_edit(b, c_, self.op(10), body)
            out["check " + name] = "refused"
        for bad in ("ro_0000000000000001", "eo_123", None):
            with self.assertRaises(v.ValidationError):
                self.R.check_edit(a.A, cv, bad, {"kind": "plan", "record": d["id"], "revision": 1})
        note("u7_scope.json", out)

    def test_u9_page_and_api_saves_unchanged(self):
        d = self.save(self.draft(), S.rich(), made_in="page")
        d = self.save(d, content(scenes=[scene(1)]))
        self.assertEqual((d["revision"], self.receipts()), (3, []))
        self.assertEqual(self.made("plan_revisions", "plan_id", d["id"])[-2:], ["page", None])


# ---------------------------------------------------------------- U10 migration v27 -> v28 (v27 written by cbb46e1 code)
class Migration(unittest.TestCase):
    BASE = "cbb46e1"
    BUILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from cw import planning, recordrefs as rr
from tests import test_f4c1 as T, test_f4c3 as T3, test_f4d3 as S
a = T.App(Path(sys.argv[2])).seed()
cv = T3.conversations.Conversations(a.store, T3.NoRuntime()).create(a.A, T3.conversations.create_body({"project_id": a.pA}))["id"]
d = a.plans.create_draft(a.A, a.pA, "new")
rev, dv, cc = planning.save_request({"revision": 1, "deliverables": [{"key": "storyboard"}], "content": S.rich()})
R = rr.RecordRefs(a.store)
g = R.grant(a.A, cv, "plan", d["id"], "")["grant"]
d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, cc, None, cv, g)
R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
print(json.dumps({"A": a.A, "pA": a.pA, "cv": cv, "plan": d["id"]}))
"""

    def v27(self):
        root = Path(tempfile.mkdtemp(prefix="cw-f4d4-mig-"))
        self.addCleanup(shutil.rmtree, root, True)
        src, data = root / "v27src", root / "data"
        src.mkdir()
        data.mkdir()
        tar = root / "v27.tar"
        subprocess.run(["git", "-C", str(REPO), "archive", "-o", str(tar), self.BASE, "cw", "tests"], check=True, timeout=60)
        with tarfile.open(tar) as tf:
            tf.extractall(src, filter="data")
        r = subprocess.run([sys.executable, "-I", "-c", self.BUILD, str(src), str(data)], cwd=str(src), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return data / "cw.sqlite3", json.loads(r.stdout.strip().splitlines()[-1])

    def test_u10_v27_to_v28(self):
        db, ids = self.v27()
        dump, schema = S.Migration.dump, S.Migration.schema
        c = sqlite3.connect(db)
        self.addCleanup(c.close)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 27)
        before, old = dump(c), schema(c)
        real = SM.MIGRATION_V28
        SM.MIGRATION_V28 = real + "CREATE TABLE plans (id TEXT);"
        try:
            with self.assertRaises(sqlite3.OperationalError):
                Store(db)
        finally:
            SM.MIGRATION_V28 = real
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], dump(c), schema(c)), (27, before, old))
        Store(db)
        after = dump(c)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 28)
        self.assertEqual({t: r for t, r in after.items() if t != "edit_receipts"}, before)
        self.assertEqual(after["edit_receipts"], [])
        new = schema(c)
        self.assertEqual(old - new, set())
        self.assertEqual({(r[0], r[1]) for r in new - old}, {("table", "edit_receipts"), ("index", "edit_receipts_record"), ("index", "sqlite_autoindex_edit_receipts_1"),
                                                             ("trigger", "edit_receipts_immutable"), ("trigger", "edit_receipts_no_delete")})
        self.assertEqual((c.execute("PRAGMA foreign_key_check").fetchall(), c.execute("PRAGMA integrity_check").fetchone()[0]), ([], "ok"))
        note("u10_migration.json", {"from": self.BASE, "tables": {t: len(r) for t, r in before.items() if r}, "added": sorted(r[1] for r in new - old)})


# ---------------------------------------------------------------- I1-I9, I5b-I5c (domain)
class Approvals(Base):
    def ready_plan(self):
        """A draft that can be approved: deliverables, pins current (an approved direction pinned)."""
        a = self.a
        x = self.direction()
        self.dirs.approve(a.A, a.pA, x["id"], x["revision"])
        d = self.save(self.draft(), S.rich())
        return d

    def test_i1_i6_i7_plan_preview_and_approval(self):
        a = self.a
        first = self.ready_plan()
        first = a.plans.approve(a.A, a.pA, first["id"], first["revision"], a.plans.approval_preview(a.A, a.pA, first["id"], first["revision"])["fingerprint"])
        cv = self.conversation()
        ref_old = self.R.create(a.A, cv, {"kind": "plan", "record": first["id"], "scope": "section:scenes"})
        part_before = self.R.pinned_part(a.A, cv, ref_old["id"])
        d = a.plans.create_draft(a.A, a.pA, first["id"])
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "the new opening (fictional)"
        d = self.save(d, ct)
        m = self.make(T.item(1, "text", text="board (fictional)"))
        shot = d["content"]["shot_list"]["shots"][0]["id"]
        self.link(m, "shot", first["id"], shot)
        self.link(self.make(T.item(1, "text", text="second board (fictional)")), "shot", d["id"], shot)
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        dump = self.dump()
        pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        self.assertEqual(self.dump(), dump)  # I1: read-only
        self.assertEqual(pv["artifact"]["address"], f"plan:{d['id']}@{d['revision']}")
        self.assertEqual(pv["approved_now"]["address"], f"plan:{first['id']}@{first['revision']}")
        self.assertEqual(pv["differences"]["by_section"]["scenes"], {"added": 0, "removed": 0, "changed": 1, "moved": 0})  # "moved": amendment 2 I1a
        self.assertEqual((pv["blockers"], pv["can_approve"]), ([], True))
        self.assertEqual((pv["impact"]["moodboard_links"]["total"], pv["impact"]["conversation_references"]["total"]), (2, 2))
        out = a.plans.approve(a.A, a.pA, d["id"], d["revision"], pv["fingerprint"])
        self.assertEqual(out["status"], "approved")
        changed = {t for t in set(tables(dump)) | set(tables(self.dump())) if tables(dump).get(t) != tables(self.dump()).get(t)}
        self.assertLessEqual(changed, {"plans", "plan_revisions"})  # I6: only the approved and superseded records and their history rows
        part_after = self.R.pinned_part(a.A, cv, ref_old["id"])
        self.assertEqual((part_after["outcome"], part_after["content"]), ("content", part_before["content"]))  # I7: the exact pinned content; only its standing reads anew
        self.assertEqual(a.plans.get(a.A, a.pA, first["id"])["status"], "superseded")
        note("i1_plan_preview.json", {"preview": pv, "tables_changed_by_approval": sorted(changed)})

    def test_i3_material_changes_refuse(self):
        a = self.a
        d = self.ready_plan()
        shot = d["content"]["shot_list"]["shots"][0]["id"]
        out = {}
        for name, change in (("moodboard link", lambda: self.link(self.make(T.item(1, "text", text="x")), "shot", d["id"], shot)),
                             ("conversation reference", lambda: self.R.create(a.A, self.conversation(), {"kind": "plan", "record": d["id"]})),
                             ("another direction approved", lambda: (lambda x: self.dirs.approve(a.A, a.pA, x["id"], x["revision"]))(self.dirs.create_draft(a.A, a.pA, "approved")))):
            pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
            change()
            dump = self.dump()
            with self.assertRaisesRegex(Conflict, "changed since the preview"):
                a.plans.approve(a.A, a.pA, d["id"], d["revision"], pv["fingerprint"])
            self.assertEqual(self.dump(), dump)
            out[name] = "refused"
        note("i3_material_changes.json", out)

    def current_draft(self):
        a = self.a
        with a.store._conn() as c:
            r = c.execute("SELECT id FROM plans WHERE brand_id=? AND project_id=? AND status='draft'", (a.A, a.pA)).fetchone()
        return a.plans.get(a.A, a.pA, r["id"])

    def test_i2_direction_preview_lists_pinned_plans(self):
        a = self.a
        d = self.ready_plan()
        x = self.dirs.create_draft(a.A, a.pA, "approved")
        x = self.dirs.save_draft(a.A, a.pA, x["id"], x["revision"], x["choices"], "a new note (fictional)", x["evidence_links"])
        dump = self.dump()
        pv = self.dirs.approval_preview(a.A, a.pA, x["id"], x["revision"])
        self.assertEqual(self.dump(), dump)
        pinned = [p["plan"] for p in pv["impact"]["plans_pinned"]["shown"]]
        self.assertIn(d["id"], pinned)
        self.assertTrue(pv["differences"]["note_changed"])
        self.dirs.approve(a.A, a.pA, x["id"], x["revision"], pv["fingerprint"])
        self.assertEqual(a.plans.get(a.A, a.pA, d["id"])["sources"], d["sources"])  # I6: the plan is never re-pinned by itself
        note("i2_direction_preview.json", pv)

    def test_i2_board_preview_and_fingerprint(self):
        a = self.a
        d = self.save(self.draft(), S.rich())
        m = self.make(T.item(1, "text", text="one (fictional)"))
        self.link(m, "shot", d["id"], d["content"]["shot_list"]["shots"][0]["id"])
        dump = self.dump()
        pv = a.boards.approval_preview(a.A, a.pA, m["id"], 1)
        self.assertEqual(self.dump(), dump)
        self.assertEqual((pv["artifact"]["address"], pv["approved_now"], pv["impact"]["moodboard_links"]["total"]), (f"moodboard:{m['id']}@1", None, 1))
        self.link(m, "card", d["id"], d["content"]["storyboard"]["cards"][0]["id"])
        with self.assertRaisesRegex(Conflict, "changed since the preview"):
            a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1, "impact_fingerprint": pv["fingerprint"]})
        pv = a.boards.approval_preview(a.A, a.pA, m["id"], 1)
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1, "impact_fingerprint": pv["fingerprint"]})
        self.assertEqual(a.boards.get(a.A, a.pA, m["id"])["approved_revision"], 1)
        with self.assertRaises(v.ValidationError):  # I5e: a fingerprint belongs only to an approval
            a.boards.decide(a.A, a.pA, m["id"], {"kind": "set_aside", "revision": 1, "impact_fingerprint": pv["fingerprint"]})
        note("i2_board_preview.json", pv)

    def test_i5b_existing_refusals_hold_with_a_fingerprint(self):
        a = self.a
        out = {}
        d = self.save(self.draft(), S.rich(), deliv=())  # no deliverables, no approved direction (pins stale only if one exists)
        pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        self.assertIn("deliverables", [b["kind"] for b in pv["blockers"]])
        with self.assertRaisesRegex(Conflict, "deliverable"):
            a.plans.approve(a.A, a.pA, d["id"], d["revision"], pv["fingerprint"])
        out["no deliverables"] = [b["kind"] for b in pv["blockers"]]
        d = self.save(d, d["content"])
        x = self.direction()
        self.dirs.approve(a.A, a.pA, x["id"], x["revision"])  # the plan's pins are now stale
        pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        self.assertIn("stale_sources", [b["kind"] for b in pv["blockers"]])
        with self.assertRaisesRegex(Conflict, "re-pin"):
            a.plans.approve(a.A, a.pA, d["id"], d["revision"], pv["fingerprint"])
        out["stale sources"] = [b["kind"] for b in pv["blockers"]]
        with self.assertRaisesRegex(Conflict, "changed since revision"):
            a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"] - 1)
        m = self.make(T.item(1, "text", text="x"))
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "set_aside", "revision": 1})
        pv = a.boards.approval_preview(a.A, a.pA, m["id"], 1)
        self.assertEqual([b["kind"] for b in pv["blockers"]], ["set_aside"])
        with self.assertRaisesRegex(Conflict, "set aside"):
            a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1, "impact_fingerprint": pv["fingerprint"]})
        out["set aside"] = "refused"
        note("i5b_refusals.json", out)

    def test_i9_bounded_impact(self):
        a = self.a
        d = self.save(self.draft(), S.rich())
        shot = d["content"]["shot_list"]["shots"][0]["id"]
        for i in range(4):  # four boards, each linked to the same shot
            self.link(self.make(T.item(1, "text", text=f"board {i} (fictional)")), "shot", d["id"], shot)
        real = restore.IMPACT_SCAN_MAX
        restore.IMPACT_SCAN_MAX = 3
        try:
            with self.assertRaisesRegex(Conflict, "impact too large"):
                a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        finally:
            restore.IMPACT_SCAN_MAX = real
        real_shown = restore.SHOWN_MAX
        restore.SHOWN_MAX = 2
        try:
            pv = a.plans.approval_preview(a.A, a.pA, d["id"], d["revision"])
        finally:
            restore.SHOWN_MAX = real_shown
        self.assertEqual((pv["impact"]["moodboard_links"]["total"], len(pv["impact"]["moodboard_links"]["shown"])), (4, 2))
        note("i9_bounds.json", {"scan_limit_refused": True, "total": 4, "shown": 2})

    def test_i5c_only_the_handlers_approve(self):
        found = []
        for f in sorted((REPO / "cw").glob("*.py")):
            for i, line in enumerate(f.read_text().splitlines(), 1):
                if re.search(r"\.(_plan|_consult)\(\)\.approve\(|\.plans\.approve\(|Consultation\([^)]*\)\.approve\(|\._boards\(\)\.decide\(", line):
                    found.append((f.name, i, line.strip()))
        self.assertEqual(sorted({x[0] for x in found}), ["server.py"], found)
        for _, _, line in found:
            if ".approve(" in line:
                self.assertIn("approval.approve_request(body)", line)
        src = (REPO / "cw/server.py").read_text()
        decide = src[src.index("    def do_mb_decide"):src.index("    def do_mb_approval_preview")]
        self.assertIn("approval.fingerprint_value(body)", decide)
        note("i5c_scan.json", found)


# ---------------------------------------------------------------- I5a, I8, U2/U7 over HTTP
class Http(unittest.TestCase):
    def setUp(self):
        self.a = T.App().seed()
        self.server = Server(self.a.root)
        self.c = Client(self.server)
        self.c.login()

    def tearDown(self):
        self.server.stop()
        self.a.close()

    def quiet(self):
        return "\n".join(x for x in self.a.state()[0].splitlines() if not x.startswith(QUIET))

    def test_i5a_i8_http(self):
        a, c = self.a, self.c
        P, PB = f"/api/brands/{a.A}/projects/{a.pA}", f"/api/brands/{a.B}/projects/{a.pA}"
        st, d = c.call("POST", f"{P}/planning/plans", {"from": "new"})
        st, d = c.call("PUT", f"{P}/planning/plans/{d['id']}", {"revision": 1, "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1)]), "made_in": "page"})
        st, mb = c.call("POST", f"{P}/moodboards", T.board())
        out = {}
        dump = self.quiet()
        for name, path in (("plan preview", f"{P}/planning/plans/{d['id']}/approval-preview?revision=2"), ("board preview", f"{P}/moodboards/{mb['id']}/approval-preview?revision=1")):
            st, pv = c.call("GET", path)
            self.assertEqual(st, 200, pv)
            out[name] = st
        self.assertEqual(self.quiet(), dump)  # previews write nothing
        st, pv = c.call("GET", f"{P}/planning/plans/{d['id']}/approval-preview?revision=2")
        for name, body, want in (("missing", {"revision": 2}, 400), ("malformed", {"revision": 2, "impact_fingerprint": "x" * 64}, 400),
                                 ("different", {"revision": 2, "impact_fingerprint": "0" * 64}, 409), ("extra key", {"revision": 2, "impact_fingerprint": pv["fingerprint"], "force": True}, 400)):
            st, r = c.call("POST", f"{P}/planning/plans/{d['id']}/approve", body)
            out["approve " + name] = st
            self.assertEqual(st, want, (name, r))
        st, r = c.call("POST", f"{P}/moodboards/{mb['id']}/decisions", {"kind": "approved", "revision": 1})
        self.assertEqual(st, 400, r)
        out["board approve missing"] = st
        self.assertEqual(self.quiet(), dump)  # nothing approved by any refusal
        for name, (m, path, body) in {"plan preview": ("GET", f"{PB}/planning/plans/{d['id']}/approval-preview?revision=2", None),
                                       "plan approve": ("POST", f"{PB}/planning/plans/{d['id']}/approve", {"revision": 2, "impact_fingerprint": pv["fingerprint"]}),
                                       "plan approve, project": ("POST", f"/api/brands/{a.A}/projects/{a.pA2}/planning/plans/{d['id']}/approve", {"revision": 2}),
                                       "board preview": ("GET", f"/api/brands/{a.B}/projects/{a.pB}/moodboards/{mb['id']}/approval-preview?revision=1", None),
                                       "board approve": ("POST", f"/api/brands/{a.B}/projects/{a.pB}/moodboards/{mb['id']}/decisions", {"kind": "approved", "revision": 1}),
                                       "direction preview": ("GET", f"{PB}/consultation/directions/cd_{'0' * 16}/approval-preview?revision=1", None)}.items():
            st, r = c.call(m, path, body)
            out["other scope " + name] = st
            self.assertEqual(st, 404, (name, r))
        st, r = approve_via_preview(c.call, f"{P}/planning/plans/{d['id']}/approve", {"revision": 2})
        self.assertEqual((st, r["status"]), (200, "approved"))
        st, r = c.call("POST", f"{P}/moodboards/{mb['id']}/decisions", {"kind": "set_aside", "revision": 1})  # I5e
        self.assertEqual(st, 201, r)
        out["set aside without fingerprint"] = st
        note("i5a_i8_http.json", out)

    def test_u2_u7_http(self):
        a, c = self.a, self.c
        P = f"/api/brands/{a.A}/projects/{a.pA}"
        st, d = c.call("POST", f"{P}/planning/plans", {"from": "new"})
        st, d = c.call("PUT", f"{P}/planning/plans/{d['id']}", {"revision": 1, "deliverables": [{"key": "storyboard"}], "content": content(scenes=[scene(1)]), "made_in": "page"})
        st, cv = c.call("POST", f"/api/brands/{a.A}/conversations", {"project_id": a.pA})
        st, cvB = c.call("POST", f"/api/brands/{a.B}/conversations", {"project_id": a.pB})
        chk = f"/api/brands/{a.A}/conversations/{cv['id']}/edit-receipts/eo_00000000000000c1/check"
        out = {"other workspace": c.call("POST", f"/api/brands/{a.B}/conversations/{cv['id']}/edit-receipts/eo_00000000000000c1/check", {"kind": "plan", "record": d["id"], "revision": 2})[0],
               "other workspace's conversation": c.call("POST", f"/api/brands/{a.A}/conversations/{cvB['id']}/edit-receipts/eo_00000000000000c1/check", {"kind": "plan", "record": d["id"], "revision": 2})[0],
               "malformed": c.call("POST", f"/api/brands/{a.A}/conversations/{cv['id']}/edit-receipts/eo_zz/check", {"kind": "plan", "record": d["id"], "revision": 2})[0],
               "no body": c.call("POST", chk, {})[0]}
        self.assertEqual(out, {"other workspace": 404, "other workspace's conversation": 404, "malformed": 400, "no body": 400})
        st, r = c.call("POST", chk, {"kind": "plan", "record": d["id"], "revision": 2})
        self.assertEqual((st, r["outcome"]), (200, "not_applied"))
        out["check"] = r
        note("u2_u7_http.json", out)


if __name__ == "__main__":
    unittest.main()

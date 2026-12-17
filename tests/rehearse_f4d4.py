"""F4-D.4 synthetic migration and backup rehearsal (docs/F4D4_ACCEPTANCE.md §7, M1-M12). Not collected by discovery (no test_ prefix); run only
under the supervisor:  python3 tests/run_targeted.py evidence/f4d4/runs/rehearsal tests.rehearse_f4d4

For each supported historical schema (v22, v24, v26, v27) the database is made by that version's own application code (git archive of the
commit, started as `python -m cw` with its own routes) holding fictional data written through those routes, never a current database with a
changed version marker. Then: backup with a SHA-256 manifest, an injected migration failure (nothing changes), migration by the current code,
integrity and foreign keys, every old row equal, new constraints usable, restore from the backup (byte-identical) and the old version running on
it. Everything happens under a temporary HOME; the real home folder and any founder workspace are never read. Evidence:
evidence/f4d4/rehearsal/<version>.json (a new file name if one exists; nothing is overwritten). tests/rehearse_v23.py is kept unchanged."""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tests import harness, test_f4c1 as T  # noqa: E402

OUT = REPO / "evidence/f4d4/rehearsal"
USE = ("sessions", "ui_state", "workspace_ui")  # written by using the app after migration (sign-in), so judged as "every old row kept"
VERSIONS = {22: "b60a88a", 24: "2a0446d", 26: "2686fe2", 27: "cbb46e1"}  # last commit of each schema version used (checked in M1)
FAIL = r"""
import sqlite3, sys
sys.path.insert(0, sys.argv[1])
from cw import store as SM
SM.MIGRATION_V28 = SM.MIGRATION_V28 + "CREATE TABLE plans (id TEXT);"
try:
    SM.Store(sys.argv[2])
except sqlite3.OperationalError as e:
    print("refused:", e)
    sys.exit(0)
sys.exit(3)
"""
CHECK = r"""
import json, sqlite3, sys
sys.path.insert(0, sys.argv[1])
from cw import recordrefs as rr, planning
from cw.store import Store, Conflict
ids = json.loads(sys.argv[3])
s = Store(sys.argv[2] + "/cw.sqlite3")
R, P = rr.RecordRefs(s), planning.Planning(s)
out = {}
with s._conn() as c:
    out["version"] = c.execute("PRAGMA user_version").fetchone()[0]
    out["integrity"] = c.execute("PRAGMA integrity_check").fetchone()[0]
    out["foreign_keys"] = c.execute("PRAGMA foreign_key_check").fetchall()
    cv = c.execute("SELECT id FROM conversations WHERE brand_id=? AND project_id=? ORDER BY rowid LIMIT 1", (ids["b"], ids["p"])).fetchone()
if cv is None:
    from tests import test_f4c3 as T3
    cv = T3.conversations.Conversations(s, T3.NoRuntime()).create(ids["b"], T3.conversations.create_body({"project_id": ids["p"]}))["id"]
else:
    cv = cv[0]
d = P.get(ids["b"], ids["p"], ids["plan"])
ref = R.create(ids["b"], cv, {"kind": "plan", "record": d["id"], "scope": "section:cards"})          # M8: the scope trigger admits a valid reference
try:
    with s._conn() as c:
        c.execute("INSERT INTO record_refs (id, brand_id, project_id, conversation_id, kind, record_id, revision, scope, digest, label, created_at)"
                  " VALUES ('rr_00000000000000ff', ?, ?, ?, 'plan', ?, 999, '', ?, 'x', 'x')", (ids["b"], ids["p"], cv, d["id"], "0" * 64))
    out["record_refs_scope_trigger"] = "accepted a missing revision"
except sqlite3.IntegrityError as e:
    out["record_refs_scope_trigger"] = "refused: " + str(e)
g = R.grant(ids["b"], cv, "plan", d["id"], "section:cards")["grant"]
ct = d["content"]
ct["storyboard"]["cards"][0]["caption"] = "After migration (fictional)"
rev, dv, cc = planning.save_request({"revision": d["revision"], "deliverables": d["deliverables"], "content": ct})
after = P.save_draft(ids["b"], ids["p"], d["id"], rev, dv, cc, rr.plan_scope({"section": "cards"}), cv, g, "eo_00000000000000aa")
out["receipt"] = R.check_edit(ids["b"], cv, "eo_00000000000000aa", {"kind": "plan", "record": d["id"], "revision": rev})["outcome"]
out["fenced"] = R.check_edit(ids["b"], cv, "eo_00000000000000ab", {"kind": "plan", "record": d["id"], "revision": after["revision"]})["outcome"]
for t in ("edit_receipts", "restore_receipts"):
    try:
        with s._conn() as c:
            c.execute(f"DELETE FROM {t}")
        out[t + "_delete"] = "allowed"
    except sqlite3.IntegrityError as e:
        out[t + "_delete"] = "refused: " + str(e)
out["reference_part"] = R.pinned_part(ids["b"], cv, ref["id"])["outcome"]
print(json.dumps(out))
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def manifest(d):
    return {str(f.relative_to(d)): sha(f) for f in sorted(Path(d).rglob("*")) if f.is_file()}


def dump(db):
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        cols = {t: [r[1] for r in c.execute(f"PRAGMA table_info({t})")] for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        return ({t: c.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in cols}, cols, c.execute("PRAGMA user_version").fetchone()[0],
                sorted(r for r in c.execute("SELECT type, name, sql FROM sqlite_master")))
    finally:
        c.close()


class Rehearsal(unittest.TestCase):
    def setUp(self):
        self.home = Path(tempfile.mkdtemp(prefix="cw-rehearsal-f4d4-")).resolve()
        assert self.home != Path.home().resolve() and "cw-rehearsal-f4d4-" in self.home.name and not str(self.home).startswith(str(Path.home().resolve() / "Movies"))
        self.addCleanup(shutil.rmtree, self.home, True)
        self.env = {"HOME": str(self.home), "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "en_US.UTF-8"}  # the machine's PATH (ffmpeg checks pictures); HOME is temporary
        self.started = []

    def tearDown(self):
        for s in self.started:
            if s.proc.poll() is None:
                s.stop()

    def server(self, code, data):
        real = subprocess.Popen
        harness.subprocess.Popen = lambda cmd, **k: real(cmd, **{**k, "cwd": str(code), "env": self.env})
        try:
            s = harness.Server(data)
            self.started.append(s)
            return s
        finally:
            harness.subprocess.Popen = real

    def old_code(self, sha_):
        d = self.home / f"code-{sha_}"
        d.mkdir()
        tar = self.home / f"{sha_}.tar"
        subprocess.run(["git", "-C", str(REPO), "archive", "-o", str(tar), sha_, "cw", "tests"], check=True, timeout=60)
        subprocess.run(["tar", "-xf", str(tar), "-C", str(d)], check=True, timeout=60)
        tar.unlink()
        return d

    def populate(self, ver, s):
        """Fictional data written through the old version's own routes."""
        c = harness.Client(s)
        c.login()
        b = c.call("POST", "/api/brands", {"name": f"Rehearsal v{ver} (fictional)"})[1]["id"]
        p = c.call("POST", f"/api/brands/{b}/projects", {"name": "Spring (fictional)"})[1]["id"]
        base = f"/api/brands/{b}/projects/{p}"
        pic = T.flat(64, 40, (120, 90, 60))
        st, _, im = c.raw("POST", base + "/board-images", pic, {"Origin": s.origin, "X-CW-CSRF": c.csrf, "Content-Type": "application/octet-stream",
                                                                 "X-CW-Filename": "clay.png", "X-CW-Authorisation": "confirmed"})
        self.assertEqual(st, 201, im)
        im = json.loads(im)["id"]
        st, dr = c.call("POST", f"{base}/consultation/directions", {"from": "brand_records"})
        self.assertEqual(st, 201, dr)
        st, dr = c.call("POST", f"{base}/consultation/directions/{dr['id']}/approve", {"revision": dr["revision"]})  # the old version's own route
        self.assertEqual(st, 200, dr)
        st, pl = c.call("POST", base + "/planning/plans", {"from": "new"})
        self.assertIn(st, (200, 201), pl)
        ct = pl["content"]
        ct["storyboard"]["cards"] = [{"id": "sb_c0001", "scene_id": None, "caption": "Old card (fictional)", "image": {"kind": "upload", "image_id": im}, "origin": "founder"}]
        for i, cap in enumerate(("Old card (fictional)", "Old card, second wording (fictional)")):
            ct["storyboard"]["cards"][0]["caption"] = cap
            st, pl = c.call("PUT", f"{base}/planning/plans/{pl['id']}", {"revision": pl["revision"], "deliverables": [{"key": "storyboard"}], "content": ct})
            self.assertEqual(st, 200, pl)
        st, _, served = c.raw("GET", f"{base}/board-images/{im}")  # what the old version serves (its safe copy), to compare after migration
        self.assertEqual(st, 200)
        ids = {"b": b, "p": p, "plan": pl["id"], "picture": im, "picture_bytes_sha": hashlib.sha256(served).hexdigest(), "uploaded_sha": hashlib.sha256(pic).hexdigest()}
        if ver >= 24:  # moodboards and links (F4-C.3)
            st, m = c.call("POST", base + "/moodboards", {"content": {"title": "Clay and daylight (fictional)", "items": [{"id": "mi_000001", "kind": "image", "image_id": im}]}})
            self.assertEqual(st, 201, m)
            st, ln = c.call("POST", base + "/moodboard-links", {"board": m["id"], "revision": 1, "target": {"kind": "card", "id": pl["id"], "item": "sb_c0001"}})
            self.assertEqual(st, 201, ln)
            ids |= {"board": m["id"], "link": ln["id"]}
        if ver >= 26:  # a conversation, a reference and a save made in it (with its grant from v27)
            st, cv = c.call("POST", f"/api/brands/{b}/conversations", {"project_id": p})
            self.assertEqual(st, 201, cv)
            st, rf = c.call("POST", f"/api/brands/{b}/conversations/{cv['id']}/record-refs", {"kind": "plan", "record": pl["id"]})
            self.assertEqual(st, 201, rf)
            ct["storyboard"]["cards"][0]["caption"] = "Said in a conversation (fictional)"
            body = {"revision": pl["revision"], "deliverables": [{"key": "storyboard"}], "content": ct, "made_in": cv["id"]}
            if ver >= 27:
                body["grant"] = c.call("GET", f"/api/brands/{b}/conversations/{cv['id']}/edit-grant?kind=plan&record={pl['id']}&scope=")[1]["grant"]
            st, pl = c.call("PUT", f"{base}/planning/plans/{pl['id']}", body)
            self.assertEqual(st, 200, pl)
            ids |= {"conversation": cv["id"], "reference": rf["id"]}
        return ids

    def rehearse(self, ver):
        out = {"version": ver, "commit": VERSIONS[ver], "steps": {}}
        code = self.old_code(VERSIONS[ver])
        out["steps"]["M1_old_schema_version_in_code"] = next(x for x in (code / "cw/store.py").read_text().splitlines() if x.startswith("SCHEMA_VERSION"))
        self.assertEqual(out["steps"]["M1_old_schema_version_in_code"], f"SCHEMA_VERSION = {ver}")
        W = self.home / "Movies/CW-WORKSPACE"
        W.mkdir(parents=True)
        s = self.server(code, W)
        ids = self.populate(ver, s)
        s.stop()
        db = W / "cw.sqlite3"
        rows0, cols0, v0, schema0 = dump(db)
        self.assertEqual(v0, ver)
        out["steps"]["M1_written_by_old_code"] = {"user_version": v0, "rows": {t: len(r) for t, r in rows0.items() if r}}
        # M2 backup with a manifest, verified
        bk = self.home / "Movies/CW-WORKSPACE-backup"
        shutil.copytree(W, bk)
        m0 = manifest(W)
        self.assertEqual(manifest(bk), m0)
        out["steps"]["M2_backup"] = {"files": len(m0), "manifest_verified": True}
        # M9 injected failure: nothing changes
        r = subprocess.run([sys.executable, "-I", "-c", FAIL, str(REPO), str(db)], capture_output=True, text=True, timeout=120, env=self.env)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rows1, _, v1, schema1 = dump(db)
        self.assertEqual((v1, rows1, schema1), (v0, rows0, schema0))
        out["steps"]["M9_failure"] = {"refused": r.stdout.strip(), "version": v1, "rows_equal": True, "schema_equal": True,
                                      "database_file_identical": manifest(W).get("cw.sqlite3") == m0.get("cw.sqlite3"),
                                      "files_changed": sorted(k for k in set(manifest(W)) | set(m0) if manifest(W).get(k) != m0.get(k))}
        # M3 migration by the current code, at its normal start
        s = self.server(REPO, W)
        c = harness.Client(s)
        c.login()
        base = f"/api/brands/{ids['b']}/projects/{ids['p']}"
        st, _, got = c.raw("GET", f"{base}/board-images/{ids['picture']}")
        plan = c.call("GET", f"{base}/planning/plans/{ids['plan']}")[1]
        hist = c.call("GET", f"{base}/versions/plan?limit=50")[1]
        s.stop()
        rows2, cols2, v2, schema2 = dump(db)
        self.assertEqual(v2, 28)
        # M5-M7 every old row equal (old columns), new columns NULL; histories and links preserved
        changed, newcols = {}, {}
        for t, rs in rows0.items():  # by column name: a migration may rebuild a table and place a new column between old ones
            self.assertIn(t, cols2, t)
            self.assertLessEqual(set(cols0[t]), set(cols2[t]), t)
            pos = [cols2[t].index(c_) for c_ in cols0[t]]
            now_rows = sorted((tuple(r[i] for i in pos) for r in rows2[t]), key=repr)
            if t in USE:  # rows the rehearsal itself adds by signing in to the migrated app: every old row must still be there
                if not set(map(repr, rs)) <= set(map(repr, now_rows)):
                    changed[t] = True
            elif now_rows != sorted(rs, key=repr):
                changed[t] = True
            extra = [c_ for c_ in cols2[t] if c_ not in cols0[t]]
            if extra:
                newcols[t] = {c_: sorted({r[cols2[t].index(c_)] for r in rows2[t]}, key=str) for c_ in extra}
        self.assertEqual(changed, {})
        out["steps"]["M5_M6_rows"] = {"tables": len(rows0), "rows": sum(len(r) for r in rows0.values()), "all_equal": True,
                                      "plan_revisions": len(rows0.get("plan_revisions", [])), "moodboard_links": len(rows0.get("moodboard_links", []))}
        out["steps"]["M7_new_columns"] = newcols
        if ver < 26:
            self.assertEqual(newcols.get("plan_revisions", {}).get("made_in"), [None])
        out["steps"]["M3_migrated"] = {"user_version": v2, "new_tables": sorted({r[1] for r in schema2 if r[0] == "table"} - {r[1] for r in schema0 if r[0] == "table"})}
        # M11 the picture and the plan as the new version shows them
        self.assertEqual((st, hashlib.sha256(got).hexdigest()), (200, ids["picture_bytes_sha"]))
        self.assertEqual(plan["id"], ids["plan"])
        out["steps"]["M11_media"] = {"picture_served_identical": True, "workspace_files_other_than_database_unchanged":
                                     {k: manifest(W).get(k) == v for k, v in m0.items() if not k.startswith("cw.sqlite3") and k != "workspace.lock"},
                                     "not_compared": "cw.sqlite3* (migrated, compared row by row) and workspace.lock (the running process's lock, rewritten at every start)"}
        diff = {k: v for k, v in out["steps"]["M11_media"]["workspace_files_other_than_database_unchanged"].items() if not v}
        self.assertEqual(diff, {}, sorted(manifest(W)))
        out["steps"]["history_entries_after"] = len(hist.get("entries", []))
        # M4, M8 integrity, foreign keys and the new constraints, with the current code
        r = subprocess.run([sys.executable, "-I", "-c", CHECK, str(REPO), str(W), json.dumps(ids)], capture_output=True, text=True, timeout=120, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])
        chk = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual((chk["version"], chk["integrity"], chk["foreign_keys"]), (28, "ok", []))
        self.assertTrue(chk["record_refs_scope_trigger"].startswith("refused"))
        self.assertEqual((chk["receipt"], chk["fenced"], chk["reference_part"]), ("applied", "not_applied", "content"))
        self.assertTrue(chk["edit_receipts_delete"].startswith("refused"))  # restore_receipts is empty here, so its delete trigger has no row to refuse
        out["steps"]["M4_M8_checks"] = chk
        # M10 restore from the backup: byte-identical, and the old version runs on it
        shutil.move(str(W), str(self.home / "Movies/CW-WORKSPACE-migrated"))
        shutil.copytree(bk, W)
        self.assertEqual(manifest(W), m0)
        s = self.server(code, W)
        c = harness.Client(s)
        c.login()
        names = [x["name"] for x in c.call("GET", "/api/brands")[1]["brands"]]
        st, _, got = c.raw("GET", f"{base}/board-images/{ids['picture']}")
        s.stop()
        self.assertIn(f"Rehearsal v{ver} (fictional)", names)
        self.assertEqual((st, hashlib.sha256(got).hexdigest()), (200, ids["picture_bytes_sha"]))
        out["steps"]["M10_restore"] = {"manifest_identical": True, "old_version_runs": True, "picture_identical": True}
        OUT.mkdir(parents=True, exist_ok=True)
        f = next(OUT / (f"v{ver}" + ("" if i == 1 else f"_run{i}") + ".json") for i in range(1, 99) if not (OUT / (f"v{ver}" + ("" if i == 1 else f"_run{i}") + ".json")).exists())
        f.write_text(json.dumps(out, indent=1, sort_keys=True, default=str))

    def test_v22(self):
        self.rehearse(22)

    def test_v24(self):
        self.rehearse(24)

    def test_v26(self):
        self.rehearse(26)

    def test_v27(self):
        self.rehearse(27)


if __name__ == "__main__":
    unittest.main()

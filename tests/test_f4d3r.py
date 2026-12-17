"""F4-D.3R closeout, server side (docs/F4D3R_ACCEPTANCE.md): editing grants G1-G6, bounded reference history H1-H5, pinned context integrity and bounds
K1-K7. Synthetic records and fictional workspaces only. No Resolve, model, network or founder data."""
import base64
import copy
import json
import re
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import planning, recordrefs as rr, store as SM  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound, Store  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as T3  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4d3r"
scene, card, shot, task, content, rich = S.scene, S.card, S.shot, S.task, S.content, S.rich


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Base(S.Base):
    def raw_save(self, d, ct, made_in, scope=None, grant=None, revision=None):
        body = {"revision": d["revision"] if revision is None else revision, "deliverables": [{"key": "storyboard"}], "content": copy.deepcopy(ct), "made_in": made_in}
        if scope is not None:
            body["scope"] = scope
        rev, dv, c2 = planning.save_request(body)
        sc, mi = planning.save_options(body)
        return self.a.plans.save_draft(self.a.A, self.a.pA, d["id"], rev, dv, c2, sc, mi, grant)

    def g(self, cv, rid, scope="", kind="plan", b=None):
        return self.R.grant(b or self.a.A, cv, kind, rid, scope)["grant"]

    def refused(self, fn, rx, exc=Conflict):
        before = self.total()
        with self.assertRaisesRegex(exc, rx):
            fn()
        self.assertEqual(self.total(), before)


# ---------------------------------------------------------------- G1-G6
class Grants(Base):
    def test_g1_scope_cannot_widen(self):
        d = self.save(self.draft(), rich())
        cv = self.conversation()
        gr = self.g(cv, d["id"], "item:sc_s0001")
        ct = copy.deepcopy(d["content"])
        ct["shot_list"]["shots"][0]["subject"] = "outside"
        out = {}
        for name, scope in (("no scope", None), ("broader", {"section": "shots"}), ("other item", {"section": "scenes", "item": "sc_s0002"}),
                            ("whole section", {"section": "scenes"})):
            with self.assertRaises(Conflict) as cm:
                before = self.total()
                self.raw_save(d, ct, cv, scope, gr)
            self.assertEqual(self.total(), before, name)
            out[name] = str(cm.exception)
        note("g1_refused.json", out)

    def test_g2_grant_integrity(self):
        a = self.a
        d = self.save(self.draft(), rich())
        cv, cv2 = self.conversation(), self.conversation()
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "in scope"
        sc = {"section": "scenes"}
        gr = self.g(cv, d["id"], "section:scenes")
        _, payload, mac = gr.split(".")
        pl = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        forged = "g1." + base64.urlsafe_b64encode(json.dumps({**pl, "scope": ""}).encode()).decode().rstrip("=") + "." + mac
        flipped = gr[:-1] + ("0" if gr[-1] != "0" else "1")
        x = self.direction()
        gx = self.g(cv, x["id"], "", "direction")
        dB = a.plans.create_draft(a.B, a.pB, "new")
        cvB = T3.conversations.Conversations(a.store, T3.NoRuntime()).create(a.B, T3.conversations.create_body({"project_id": a.pB}))["id"]
        gB = self.R.grant(a.B, cvB, "plan", dB["id"], "section:scenes")["grant"]
        d2 = a.plans.create_draft(a.A, a.pA2, "new")
        cvp2 = self.conversation("pA2")
        gp2 = self.g(cvp2, d2["id"], "section:scenes")
        out = {}
        for name, made_in, grant, rx in (("missing", cv, None, "needs the editing grant"), ("malformed", cv, "g1.x", "not valid"), ("payload changed", cv, forged, "not valid"),
                                         ("mac changed", cv, flipped, "not valid"), ("other conversation", cv2, gr, "another conversation"),
                                         ("other kind and record", cv, gx, "another kind, record"), ("other workspace", cv, gB, "another workspace"),
                                         ("other project", cv, gp2, "another project"), ("page with grant", "page", gr, "only with the conversation")):
            self.refused(lambda: self.raw_save(d, ct, made_in, sc, grant), rx)
            out[name] = "409"
        page = self.save(d, ct, made_in="page")  # another base revision
        self.refused(lambda: self.raw_save(page, ct, cv, sc, gr), "grant is for revision")
        out["older revision"] = "409"
        with self.assertRaises(NotFound):  # an address of another scope stays 404 (before any grant check)
            self.raw_save(page, ct, cvB, sc, gB)
        note("g2_integrity.json", out)

    def test_g3_granted_saves_and_renewal(self):
        cv = self.conversation()
        d = self.save(self.draft(), rich())
        out = {}
        for scope_s, scope, change in (("", None, lambda ct: ct["shot_list"]["shots"][0].update(subject="whole")),
                                       ("section:scenes", {"section": "scenes"}, lambda ct: ct["script"]["scenes"].reverse()),
                                       ("item:sh_h0002", {"section": "shots", "item": "sh_h0002"}, lambda ct: ct["shot_list"]["shots"][1].update(subject="item")),
                                       ("field:key_message", {"field": "key_message"}, lambda ct: ct["treatment"]["fields"]["key_message"].update(text="field")),
                                       ("section:treatment", {"section": "treatment"}, lambda ct: ct["treatment"]["fields"]["audience"].update(text="aud"))):
            ct = copy.deepcopy(d["content"])
            change(ct)
            d2 = self.raw_save(d, ct, cv, scope, self.g(cv, d["id"], scope_s))
            self.assertEqual(d2["revision"], d["revision"] + 1)
            self.assertEqual(json.loads(base64.urlsafe_b64decode(d2["edit_grant"].split(".")[1] + "==="))["rev"], d2["revision"])
            out[scope_s or "whole"] = d2["revision"]
            d = d2
        # renewal: the returned grant allows the next save of the same editor, the old one does not
        g0 = self.g(cv, d["id"], "section:scenes")
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "first"
        d = self.raw_save(d, ct, cv, {"section": "scenes"}, g0)
        ct["script"]["scenes"][0]["title"] = "second"
        self.refused(lambda: self.raw_save(d, ct, cv, {"section": "scenes"}, g0), "grant is for revision")
        d = self.raw_save(d, ct, cv, {"section": "scenes"}, d["edit_grant"])
        self.assertEqual(d["content"]["script"]["scenes"][0]["title"], "second")
        x = self.direction()
        x2 = self.dsave(x, x["choices"], "granted note", made_in=cv, scope={"group": "note"})
        self.assertIn("edit_grant", x2)
        note("g3_granted.json", out)

    def test_g4_page_saves_unchanged(self):
        d = self.save(self.draft(), rich())
        ct = copy.deepcopy(d["content"])
        ct["shot_list"]["shots"][0]["subject"] = "page"
        d = self.raw_save(d, ct, "page")
        ct["shot_list"]["shots"][1]["subject"] = "no origin"
        d = self.raw_save(d, ct, None)
        self.assertNotIn("edit_grant", d)
        self.assertEqual(self.a.q("SELECT made_in FROM plan_revisions WHERE plan_id=? ORDER BY id DESC LIMIT 2", d["id"]), [(None,), ("page",)])

    def test_g5_grant_issue(self):
        a = self.a
        d = self.save(self.draft(), rich())
        cv, cv_ws = self.conversation(), self.conversation(None)
        before = self.total()
        got = self.R.grant(a.A, cv, "plan", d["id"], "item:sc_s0001")
        self.assertEqual((got["revision"], got["scope"]), (d["revision"], "item:sc_s0001"))
        self.assertEqual(self.total(), before)
        self.refused(lambda: self.R.grant(a.A, cv, "plan", d["id"], "item:sc_s0099"), "not in revision")
        self.refused(lambda: self.R.grant(a.A, cv_ws, "plan", d["id"], ""), "project conversation", NotFound)
        cvB = T3.conversations.Conversations(a.store, T3.NoRuntime()).create(a.B, T3.conversations.create_body({"project_id": a.pB}))["id"]
        self.refused(lambda: self.R.grant(a.A, cvB, "plan", d["id"], ""), "conversation", NotFound)
        self.refused(lambda: self.R.grant(a.B, cvB, "plan", d["id"], ""), "plan", NotFound)
        ap = a.plans.approve(a.A, a.pA, d["id"], d["revision"])
        self.refused(lambda: self.R.grant(a.A, cv, "plan", ap["id"], ""), "approved")

    def test_g6_no_other_path(self):
        hits = []
        for f in sorted((REPO / "cw").rglob("*.py")):
            t = f.read_text()
            if re.search(r"edit_grant|edit-grant|check_grant|grant_make", t) and f.name not in ("server.py", "recordrefs.py", "planning.py", "consultation.py"):
                hits.append(f.name)
        js = [f.name for f in sorted((REPO / "cw/web").glob("*.js")) if "edit-grant" in f.read_text()]
        self.assertEqual((hits, js), ([], ["inline.js"]))
        from cw import proposals as props
        with self.assertRaises(v.ValidationError):  # a bridge request names no grant
            props.request_body({"task": "script", "request": "x", "plan_id": "pl_" + "0" * 16, "plan_revision": 1, "include": {k: False for k in props.OPTIONAL},
                                "references": [], "grant": "g1.x.y"})
        note("g6_scan.json", {"modules": hits, "scripts": js})


# ---------------------------------------------------------------- H1-H4
class History(Base):
    def refs_raw(self, cv, d, n, withdrawn=True):
        c = sqlite3.connect(self.a.root / "cw.sqlite3")
        rows = [(SM.new_id("rr"), self.a.A, self.a.pA, cv, "plan", d["id"], d["revision"], "item:sc_s0003", "0" * 64, "raw", "2026-01-01T00:00:00.000+00:00",
                 "2026-01-01T00:00:01.000+00:00" if withdrawn else None, "raw history" if withdrawn else None) for _ in range(n)]
        c.executemany("INSERT INTO record_refs (id, brand_id, project_id, conversation_id, kind, record_id, revision, scope, digest, label, created_at, withdrawn_at, withdraw_reason)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
        c.commit()
        c.close()

    def saved_raw(self, cv, d, x, m, n, n_plan=None):
        """n more 'saved here' rows per kind, copies of existing rows with new revision numbers (instrumentation only). Plan rows go to another plan
        record than the pinned one, so that only the conversation's history grows, not the chain of the pinned record (a separate D.1 cost)."""
        if not hasattr(self, "filler"):
            self.filler = self.a.plans.create_draft(self.a.A, self.a.pA2, "new")
        c = sqlite3.connect(self.a.root / "cw.sqlite3")
        for t, fk, rid, k in (("plan_revisions", "plan_id", self.filler["id"], n if n_plan is None else n_plan), ("direction_revisions", "direction_id", x["id"], n),
                              ("moodboard_revisions", "board_id", m["id"], n)):
            cols = [r[1] for r in c.execute(f"PRAGMA table_info({t})") if r[1] not in ("id", "revision", "made_in", "created_at")]
            top = c.execute(f"SELECT MAX(revision) FROM {t} WHERE {fk}=?", (rid,)).fetchone()[0]
            src = c.execute(f"SELECT id FROM {t} WHERE {fk}=? ORDER BY id DESC LIMIT 1", (rid,)).fetchone()[0]
            for i in range(k):
                c.execute(f"INSERT INTO {t} ({', '.join(cols)}, revision, made_in, created_at) SELECT {', '.join(cols)}, ?, ?, ? FROM {t} WHERE id=?",
                          (top + 1 + i, cv, "2026-02-01T00:%02d:%02d.000+00:00" % (i // 60, i % 60), src))  # the same times in the three tables: ties
        c.commit()
        c.close()

    def setup_saved(self, cv, n=50):
        a = self.a
        d = self.save(self.draft(), rich())
        x = self.direction()
        m = a.boards.create(a.A, a.pA, T.board(T.item(1, "text", text="t")))
        for _ in range(n):
            ct = copy.deepcopy(d["content"])
            ct["script"]["scenes"][0]["title"] = str(d["revision"])
            d = self.save(d, ct, made_in=cv)
            x = self.dsave(x, x["choices"], f"n{x['revision']}", made_in=cv)
            m = a.boards.save(a.A, a.pA, m["id"], {"revision": m["current_revision"], "content": {**m["content"], "intent": str(m["current_revision"])}, "made_in": cv})
        return d, x, m

    def all_saved(self, cv):
        rows = []
        for kind, rank, t, fk in (("plan", 0, "plan_revisions", "plan_id"), ("direction", 1, "direction_revisions", "direction_id"), ("board", 2, "moodboard_revisions", "board_id")):
            rows += [((r[0], rank, r[1]), f"{kind}:{r[2]}@{r[3]}") for r in self.a.q(f"SELECT created_at, id, {fk}, revision FROM {t} WHERE made_in=?", cv)]
        return [x for _, x in sorted(rows, reverse=True)]

    def page_all(self, cv, part, key, nxt_key, limit):
        got, nxt = [], None
        while True:
            pg = self.R.list(self.a.A, cv, part, nxt, limit)
            got += pg[key]
            nxt = pg[nxt_key]
            if nxt is None:
                return got

    def test_h1_h2_complete_pages(self):
        a = self.a
        cv = self.conversation()
        d, x, m = self.setup_saved(cv, 40)
        for s_ in ("section:scenes", "section:cards", "item:sc_s0001"):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": s_})
        for _ in range(3):  # real renewals
            r = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sc_s0002"})
            self.R.withdraw(a.A, cv, r["id"], {})
        self.refs_raw(cv, d, 1997)
        self.saved_raw(cv, d, x, m, 80, 210)  # H2: plan 250, direction 120, board 120 saved here
        calls, real = [0], rr.RecordRefs._view

        def counting(self_, *k, **kw):
            calls[0] += 1
            return real(self_, *k, **kw)
        rr.RecordRefs._view = counting
        try:
            first = self.R.list(a.A, cv)
        finally:
            rr.RecordRefs._view = real
        active = [r for r in first["refs"] if not r["withdrawn_at"]]
        self.assertEqual(len(active), 3)
        self.assertLessEqual(calls[0], 3 + rr.HISTORY_PAGE)
        hist = [r["id"] for r in first["refs"] if r["withdrawn_at"]] + [r["id"] for r in self.page_all_hist(cv, first["history_next"])]
        want = [r[0] for r in a.q("SELECT id FROM record_refs WHERE conversation_id=? AND withdrawn_at IS NOT NULL ORDER BY rowid DESC", cv)]
        self.assertEqual(hist, want)
        self.assertEqual(len(want), 2000)
        saved = first["saved_here"] + self.page_rest_saved(cv, first["saved_next"])
        self.assertEqual([s_["address"] for s_ in saved], self.all_saved(cv))
        self.assertEqual(len(saved), len(set((s_["address"], s_["created_at"]) for s_ in saved)))
        kinds = {k: sum(1 for s_ in saved if s_["kind"] == k) for k in ("plan", "direction", "board")}
        self.assertEqual(kinds, {"plan": 250, "direction": 120, "board": 120})
        note("h1_h2_pages.json", {"views_first_page": calls[0], "history": len(hist), "saved": len(saved), "saved_by_kind": kinds})

    def page_all_hist(self, cv, nxt):
        out = []
        while nxt:
            pg = self.R.list(self.a.A, cv, "history", nxt, 50)
            out += pg["refs"]
            nxt = pg["history_next"]
        return out

    def page_rest_saved(self, cv, nxt):
        out = []
        while nxt:
            pg = self.R.list(self.a.A, cv, "saved", nxt, 37)  # an odd page size crosses kinds and ties
            out += pg["saved_here"]
            nxt = pg["saved_next"]
        return out

    def steps(self, cv):
        n, real = [0], rr.RecordRefs._read

        def counting(self_, fn):
            def run(c):
                c.set_progress_handler(lambda: n.__setitem__(0, n[0] + 1) or 0, 100)
                try:
                    return fn(c)
                finally:
                    c.set_progress_handler(None, 100)
            return real(self_, run)
        rr.RecordRefs._read = counting
        try:
            self.R.list(self.a.A, cv)
            first = n[0]
            n[0] = 0
            self.R.list(self.a.A, cv, "saved", None, 50)
            return first, n[0]
        finally:
            rr.RecordRefs._read = real

    def test_h3_bounded_processing(self):
        a = self.a
        cv = self.conversation()
        d, x, m = self.setup_saved(cv, 50)
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
        self.refs_raw(cv, d, 50)
        small = self.steps(cv)
        self.refs_raw(cv, d, 1950)
        self.saved_raw(cv, d, x, m, 950)
        other = self.conversation()
        self.refs_raw(other, d, 500)
        large = self.steps(cv)
        c = sqlite3.connect(a.root / "cw.sqlite3")
        plans = {t: " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN " + sql + " ORDER BY r.created_at DESC, r.id DESC LIMIT 51", (cv, a.A)))
                 for t, _, sql in rr.RecordRefs.SAVED}
        plans["active"] = " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN SELECT * FROM record_refs INDEXED BY record_refs_active WHERE conversation_id=? AND brand_id=? AND withdrawn_at IS NULL ORDER BY rowid LIMIT 21", (cv, a.A)))
        plans["history"] = " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN SELECT rowid AS k, * FROM record_refs INDEXED BY record_refs_history WHERE conversation_id=? AND brand_id=? AND withdrawn_at IS NOT NULL ORDER BY rowid DESC LIMIT 21", (cv, a.A)))
        c.close()
        res = {"small_steps_x100": small, "large_steps_x100": large, "ratio": [large[i] / small[i] for i in range(2)], "query_plans": plans}
        note("h3_bounded.json", res)
        self.assertTrue(all(r <= 1.5 for r in res["ratio"]), res)
        for t, idx in (("plan", "plan_revisions_made_in"), ("direction", "direction_revisions_made_in"), ("board", "moodboard_revisions_made_in"), ("history", "record_refs_history"), ("active", "record_refs_active")):
            self.assertIn(idx, plans[t], t)

    def test_h4_cursors(self):
        a = self.a
        cv, other = self.conversation(), self.conversation()
        d, x, m = self.setup_saved(cv, 3)
        self.refs_raw(cv, d, 30)
        self.refs_raw(other, d, 5)
        for args in ((None, "h0", None), ("history", "x", None), ("history", "h12a", None), ("saved", "s!!", None), ("saved", "h3", None), ("history", None, 0),
                     ("history", None, 51), ("saved", None, 101), ("saved", None, "ab"), ("nope", None, None), (None, "h3", None)):
            with self.assertRaises(v.ValidationError, msg=args):
                self.R.list(a.A, cv, *args)
        nxt = self.R.list(a.A, cv)["history_next"]
        got = self.R.list(a.A, other, "history", nxt, 50)
        self.assertLessEqual({r["conversation_id"] for r in got["refs"]}, {other})  # nothing of cv


# ---------------------------------------------------------------- H5 migration v26 -> v27 on a database written by 2686fe2
class Migration(unittest.TestCase):
    BASE = "2686fe2"
    BUILD = r"""
import json, sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from cw import planning, recordrefs as rr
from cw.moodlinks import Links
from tests import test_f4c1 as T, test_f4c3 as T3, test_f4d3 as S
a = T.App(Path(sys.argv[2])).seed()
cv = T3.conversations.Conversations(a.store, T3.NoRuntime()).create(a.A, T3.conversations.create_body({"project_id": a.pA}))["id"]
d = a.plans.create_draft(a.A, a.pA, "new")
rev, dv, cc = planning.save_request({"revision": 1, "deliverables": [{"key": "storyboard"}], "content": S.rich()})
d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, cc, None, cv)
R = rr.RecordRefs(a.store)
r = R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
R.withdraw(a.A, cv, r["id"], {})
R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
m = a.boards.create(a.A, a.pA, {"content": {"title": "Board"}})
a.boards.save(a.A, a.pA, m["id"], {"revision": 1, "content": {**m["content"], "intent": "x"}, "made_in": cv})
print(json.dumps({"A": a.A, "pA": a.pA, "cv": cv, "plan": d["id"]}))
"""

    def v26(self):
        root = Path(tempfile.mkdtemp(prefix="cw-f4d3r-mig-"))
        src, data = root / "v26src", root / "data"
        src.mkdir()
        data.mkdir()
        tar = root / "v26.tar"
        subprocess.run(["git", "-C", str(REPO), "archive", "-o", str(tar), self.BASE, "cw", "tests"], check=True, timeout=60)
        with tarfile.open(tar) as tf:
            tf.extractall(src, filter="data")
        r = subprocess.run([sys.executable, "-I", "-c", self.BUILD, str(src), str(data)], cwd=str(src), capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        return data / "cw.sqlite3", json.loads(r.stdout.strip().splitlines()[-1])

    def test_h5_v26_to_v27(self):
        real28, realv = SM.MIGRATION_V28, SM.SCHEMA_VERSION  # F4-D.4: this test checks v26 -> v27 only (v28: test_f4d4 U10)
        self.addCleanup(lambda: (setattr(SM, "MIGRATION_V28", real28), setattr(SM, "SCHEMA_VERSION", realv)))
        SM.MIGRATION_V28, SM.SCHEMA_VERSION = "", 27
        db, ids = self.v26()
        dump = S.Migration.dump
        schema = S.Migration.schema
        c = sqlite3.connect(db)
        self.assertEqual(c.execute("PRAGMA user_version").fetchone()[0], 26)
        before, old = dump(c), schema(c)
        self.assertGreater(len(before["record_refs"]), 1)
        real = SM.MIGRATION_V27
        SM.MIGRATION_V27 = real + "CREATE TABLE plans (id TEXT);"
        try:
            with self.assertRaises(sqlite3.OperationalError):
                Store(db)
        finally:
            SM.MIGRATION_V27 = real
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], dump(c), schema(c)), (26, before, old))
        Store(db)
        self.assertEqual((c.execute("PRAGMA user_version").fetchone()[0], dump(c)), (27, before))
        new = schema(c)
        self.assertEqual(old - new, set())
        self.assertEqual({(r[0], r[1]) for r in new - old}, {("index", "record_refs_history"), ("index", "plan_revisions_made_in"),
                                                             ("index", "direction_revisions_made_in"), ("index", "moodboard_revisions_made_in")})
        self.assertEqual((c.execute("PRAGMA foreign_key_check").fetchall(), c.execute("PRAGMA integrity_check").fetchone()[0]), ([], "ok"))
        c.close()
        R = rr.RecordRefs(Store(db))
        got = R.list(ids["A"], ids["cv"])
        self.assertEqual((len(got["refs"]), {x["kind"] for x in got["saved_here"]}), (2, {"plan", "board"}))
        note("h5_migration.json", {"tables": {t: len(r) for t, r in before.items() if r}, "added": sorted(r[1] for r in new - old)})


# ---------------------------------------------------------------- K1-K7
class Context(Base):
    def part(self, cv, rid, portion=None, diagnostic=False):
        return self.R.pinned_part(self.a.A, cv, rid, portion, diagnostic)

    def test_k1_manifest(self):
        a = self.a
        d = self.save(self.draft(), S.Performance.big(None))
        cv = self.conversation()
        for i in range(20):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
            d = a.plans.approve(a.A, a.pA, d["id"], d["revision"])
            d = self.draft(d["id"])
        times = []
        for _ in range(3):
            t0 = time.perf_counter()
            out = self.R.pinned_context(a.A, cv)
            times.append((time.perf_counter() - t0) * 1000)
        size = len(json.dumps(out).encode())
        self.assertEqual((len(out["references"]), out["sent_to_ai"]), (20, False))
        self.assertTrue(all("content" not in x and "pinned" not in x for x in out["references"]))
        self.assertLessEqual(size, 64 * 1024)
        self.assertLessEqual(max(times), 1000)
        note("k1_manifest.json", {"bytes": size, "ms": [round(t, 1) for t in times], "refs": 20, "pinned_json_size_each": out["references"][0]["json_size"]})

    def test_k2_k3_budget_and_exact_portions(self):
        a = self.a
        d = self.save(self.draft(), S.Performance.big(None))
        cv = self.conversation()
        ref = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        pinned = self.V.at("plan", a.A, a.pA, None, ref["address"])["content"]
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "Later"
        d = self.save(d, ct)
        d = a.plans.approve(a.A, a.pA, d["id"], d["revision"])
        self.draft(d["id"])
        whole = self.part(cv, ref["id"])
        self.assertEqual((whole["outcome"], "content" in whole), ("too_large", False))
        self.assertGreater(whole["json_size"], 64 * 1024)
        checked, nested = 0, 0
        for portion in whole["narrower"]:
            got = self.part(cv, ref["id"], portion)
            if got["outcome"] == "too_large":
                nested += 1
                for p2 in got["narrower"][:30]:
                    g2 = self.part(cv, ref["id"], p2)
                    self.assertEqual(g2["outcome"], "content")
                    self.assertEqual(g2["content"], rr.part("plan", pinned, rr.ref_scope("plan", p2)[1]))
                    checked += 1
                continue
            self.assertEqual(got["outcome"], "content", portion)
            want = pinned["content"]["treatment"]["references"] if portion == "references" else rr.part("plan", pinned, rr.ref_scope("plan", portion)[1])
            self.assertEqual(got["content"], want, portion)
            self.assertLessEqual(len(rr.canon(got["content"]).encode()), 64 * 1024)
            checked += 1
        self.assertEqual(self.part(cv, ref["id"], "item:sc_s0001")["content"]["title"], pinned["content"]["script"]["scenes"][0]["title"])  # not "Later"
        sec = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "revision": int(ref["address"].split("@")[1]), "scope": "section:cards"})
        for bad in ("section:scenes", "field:key_message", "x"):
            with self.assertRaises(v.ValidationError):
                self.part(cv, sec["id"], bad)
        with self.assertRaises(NotFound):
            self.part(cv, sec["id"], "item:sb_c0999")
        note("k2_k3_portions.json", {"whole_bytes": whole["json_size"], "narrower_total": whole["narrower_total"], "checked": checked, "nested_too_large": nested})

    def test_k4_untrusted(self):
        a = self.a
        cv = self.conversation()
        d = self.save(self.draft(), rich())
        r1 = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
        x = self.direction()
        x = self.dsave(x, x["choices"], "pinned note", made_in="page")
        r2 = self.R.create(a.A, cv, {"kind": "direction", "record": x["id"], "scope": "group:note"})
        c = sqlite3.connect(a.root / "cw.sqlite3")
        c.execute("DROP TRIGGER plan_revisions_immutable")  # test only: a stored row changed outside the application
        row = c.execute("SELECT id, content FROM plan_revisions WHERE plan_id=? AND revision=?", (d["id"], d["revision"])).fetchone()
        ct = json.loads(row[1])
        ct["script"]["scenes"][0]["title"] = "Altered in storage"
        c.execute("UPDATE plan_revisions SET content=? WHERE id=?", (json.dumps(ct), row[0]))
        src = c.execute("SELECT * FROM direction_revisions WHERE direction_id=? AND revision=?", (x["id"], x["revision"])).fetchone()
        cols = [r[1] for r in c.execute("PRAGMA table_info(direction_revisions)") if r[1] != "id"]
        vals = dict(zip([r[1] for r in c.execute("PRAGMA table_info(direction_revisions)")], src))
        vals["note"] = "another note at the same revision"
        c.execute(f"INSERT INTO direction_revisions ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [vals[k] for k in cols])
        c.commit()
        c.close()
        out = {}
        for name, r in (("digest mismatch", r1), ("inconsistent revision", r2)):
            got = self.part(cv, r["id"])
            self.assertEqual((got["trusted"], got["outcome"], "content" in got, "diagnostic_content" in got), (False, "unverified", False, False), name)
            diag = self.part(cv, r["id"], diagnostic=True)
            self.assertEqual((diag["outcome"], diag["diagnostic_label"], "content" in diag), ("diagnostic", "not verified; not context", False), name)
            man = next(m for m in self.R.pinned_context(a.A, cv)["references"] if m["id"] == r["id"])
            self.assertEqual((man["trusted"], "inconsistent" in man["states"]), (False, True), name)
            out[name] = {"outcome": got["outcome"], "diagnostic": diag["diagnostic_label"]}
        note("k4_untrusted.json", out)

    def test_k5_k6_structured_permissions(self):
        a = self.a
        cv = self.conversation()
        im, im2 = self.add(), self.add(T.dirty_png("Y"))
        link = {**a.reference(a.A, a.pA), "ref": "fr_1"}
        other = {**a.reference(a.A, a.pA, name="other.mp4"), "ref": "fr_1"}
        text = f"Mentions {im['id']}0, x{im['id']}, {im2['id']} and {other['asset_id']} {other['job_id']} fr_1"
        ct = content(scenes=[scene(1, voiceover=text)], cards=[card(1, image={"kind": "upload", "image_id": im["id"]}), card(2, image={"kind": "reference", "link": link})])
        ct["treatment"]["references"] = [link]
        ct["treatment"]["fields"]["key_message"]["text"] = text
        d = self.save(self.draft(), ct)
        refs = {s_: self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": s_}) for s_ in ("section:scenes", "field:key_message", "item:sb_c0001", "section:cards", "section:treatment")}
        x = self.direction()
        ch = copy.deepcopy(x["choices"])
        ch["composition"]["frame"] = link
        x = self.dsave(x, ch, text, made_in="page")
        refs["group:composition"] = self.R.create(a.A, cv, {"kind": "direction", "record": x["id"], "scope": "group:composition"})
        refs["group:note"] = self.R.create(a.A, cv, {"kind": "direction", "record": x["id"], "scope": "group:note"})
        lk = "/".join((link["asset_id"], link["job_id"], "fr_1"))
        man = {m["id"]: m for m in self.R.pinned_context(a.A, cv)["references"]}
        got = {s_: (sorted(man[r["id"]]["permissions_now"]["pictures"]), sorted(man[r["id"]]["permissions_now"]["references"])) for s_, r in refs.items()}
        self.assertEqual(got, {"section:scenes": ([], []), "field:key_message": ([], []), "item:sb_c0001": ([im["id"]], []), "section:cards": ([im["id"]], [lk]),
                               "section:treatment": ([], [lk]), "group:composition": ([], [lk]), "group:note": ([], [])})
        self.assertEqual(self.part(cv, refs["section:scenes"]["id"])["content"][0]["voiceover"], text)  # founder text exactly as written
        # K6: withdrawn and deleted pictures, blocked evidence
        self.withdraw(im["id"])
        self.withdraw_ref(link)
        man = {m["id"]: m for m in self.R.pinned_context(a.A, cv)["references"]}
        p = man[refs["section:cards"]["id"]]["permissions_now"]
        self.assertEqual((p["pictures"][im["id"]]["unavailable_reason"], p["references"][lk]["available"]), ("withdrawn", False))
        dd = a.pics.deletion(a.A, a.pA, im["id"])
        a.pics.delete(a.A, a.pA, im["id"], {"confirm": dd["confirm_phrase"], "code": dd["code"]})
        p = self.part(cv, refs["item:sb_c0001"]["id"])["permissions_now"]
        self.assertEqual(p["pictures"][im["id"]]["available"], False)
        self.assertNotIn("/bytes", json.dumps(self.part(cv, refs["section:cards"]["id"])))
        note("k5_k6_permissions.json", {"by_scope": got, "after_withdraw_delete": p})

    def test_k7_frozen(self):
        a = self.a
        d, cv = self.save(self.draft(), rich()), self.conversation()
        C = T3.conversations.Conversations(a.store, T3.NoRuntime())
        with a.store._conn() as c:
            conv = C._conv(c, a.A, cv)
            before = json.dumps(C.context(c, a.A, conv), sort_keys=True, default=str)
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        with a.store._conn() as c:
            self.assertEqual(json.dumps(C.context(c, a.A, conv), sort_keys=True, default=str), before)
        out = C.pinned_records(a.A, cv)
        self.assertEqual(out["sent_to_ai"], False)
        self.assertEqual(self.R.pinned_part(a.A, cv, out["references"][0]["id"])["sent_to_ai"], False)
        from cw import capabilities
        self.assertEqual((len(capabilities.REGISTRY), capabilities.VERSION), (31, "f3a1-31"))


# ---------------------------------------------------------------- routes: grants, pages and parts over HTTP (isolation, methods)
class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a = T.App().seed()
        cls.server = Server(cls.a.root)
        cls.c = Client(cls.server)
        cls.c.login()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.a.close()

    def test_routes(self):
        a, c = self.a, self.c
        P = f"/api/brands/{a.A}/projects/{a.pA}"
        st, d = c.call("POST", f"{P}/planning/plans", {"from": "new"})
        st, d = c.call("PUT", f"{P}/planning/plans/{d['id']}", {"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": rich(), "made_in": "page"})
        self.assertEqual(st, 200, d)
        st, cv = c.call("POST", f"/api/brands/{a.A}/conversations", {"project_id": a.pA})
        cv = cv["id"]
        st, g = c.call("GET", f"/api/brands/{a.A}/conversations/{cv}/edit-grant?kind=plan&record={d['id']}&scope=section:scenes")
        self.assertEqual(st, 200, g)
        ct = copy.deepcopy(d["content"])
        ct["script"]["scenes"][0]["title"] = "over http"
        body = {"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": ct, "made_in": cv, "scope": {"section": "scenes"}}
        st, r = c.call("PUT", f"{P}/planning/plans/{d['id']}", body)
        self.assertEqual(st, 409, r)  # no grant
        st, r = c.call("PUT", f"{P}/planning/plans/{d['id']}", {**body, "grant": g["grant"]})
        self.assertEqual((st, r["revision"]), (200, d["revision"] + 1))
        st, ref = c.call("POST", f"/api/brands/{a.A}/conversations/{cv}/record-refs", {"kind": "plan", "record": d["id"]})
        self.assertEqual(st, 201, ref)
        dump = a.state()[0]
        for path in (f"/api/brands/{a.B}/conversations/{cv}/edit-grant?kind=plan&record={d['id']}&scope=", f"/api/brands/{a.B}/conversations/{cv}/pinned-context/{ref['id']}",
                     f"/api/brands/{a.B}/conversations/{cv}/record-refs?part=history"):
            self.assertEqual(c.call("GET", path)[0], 404, path)
        for path in (f"/api/brands/{a.A}/conversations/{cv}/record-refs?part=history&before=zz", f"/api/brands/{a.A}/conversations/{cv}/record-refs?x=1",
                     f"/api/brands/{a.A}/conversations/{cv}/pinned-context/{ref['id']}?diagnostic=yes"):
            self.assertEqual(c.call("GET", path)[0], 400, path)
        for m in ("POST", "PUT", "DELETE"):
            self.assertEqual(c.call(m, f"/api/brands/{a.A}/conversations/{cv}/edit-grant", {} if m != "DELETE" else None)[0], 405)
        st, part = c.call("GET", f"/api/brands/{a.A}/conversations/{cv}/pinned-context/{ref['id']}?portion=item:sc_s0001")
        self.assertEqual((st, part["outcome"], part["content"]["id"]), (200, "content", "sc_s0001"))
        self.assertEqual(a.state()[0], dump)


if __name__ == "__main__":
    unittest.main()

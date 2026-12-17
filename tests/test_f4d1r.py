"""F4-D.1R server side: R1-R10 (docs/F4D1R_ACCEPTANCE.md). Synthetic records and fictional workspaces only. No Resolve, model or network.
Structural measurement: snapshot deserialisations are counted by replacing the `json` name inside cw/versions.py; statements are traced."""
import json
import re
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import consultation, planning, versions  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict  # noqa: E402
from cw.versions import Versions  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4d1 as D  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4d1r"
text = D.text
SNAP_COLS = re.compile(r"\b(content|deliverables|sources|choices|evidence_links|previous_values)\b")
MARKS = ("SECRETUPLOAD", "SECRETPICKED", "SECRETSTILLCLIP", "SECRETREFASSET", "SECRETCREATOR", "SECRETFOUND", "SECRETLICENCE", "SECRETNOTE", "f000001.jpg")


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Counting:
    """Stands in for `json` inside cw/versions.py: counts deserialised snapshots by what they are."""
    def __init__(self):
        self.n = {"plan": 0, "direction": 0, "board": 0, "brand_step": 0}

    def loads(self, s, *a, **k):
        x = json.loads(s, *a, **k)
        if isinstance(x, dict):
            if "treatment" in x:
                self.n["plan"] += 1
            elif "composition" in x:
                self.n["direction"] += 1
            elif "items" in x and "language" in x:
                self.n["board"] += 1
            elif set(x) & set(v.BRAND_TEXT) | set(x) & set(v.BRAND_LISTS):
                self.n["brand_step"] += 1
        return x

    dumps = staticmethod(json.dumps)

    def __getattr__(self, k):
        return getattr(json, k)


class Measure:
    """Counts and statements of one call."""
    def __init__(self, store):
        self.store, self.sql = store, []

    def __call__(self, fn):
        cnt, orig, real = Counting(), versions.json, self.store._conn
        self.sql = []

        def traced():
            cm = real()
            cm.c.set_trace_callback(self.sql.append)
            return cm
        versions.json, self.store._conn = cnt, traced
        try:
            out = fn()
        finally:
            versions.json = orig
            del self.store._conn
        return out, cnt.n, [s for s in self.sql if SNAP_COLS.search(s)]


HISTORY_TABLES = ("plan_revisions", "direction_revisions", "moodboard_revisions", "moodboard_decisions", "brand_revisions")


def query_plans(root, sqls):
    """EXPLAIN QUERY PLAN of every distinct SELECT, and the history tables it scans without an index."""
    c = sqlite3.connect(root / "cw.sqlite3")
    out, scans = {}, []
    try:
        for s in dict.fromkeys(x for x in sqls if x.lstrip().upper().startswith("SELECT")):
            rows = [r[3] for r in c.execute("EXPLAIN QUERY PLAN " + s)]
            out[re.sub(r"'[^']*'", "?", s)[:300]] = rows
            scans += [r for r in rows if re.match(r"SCAN (%s)\b(?!.*INDEX)" % "|".join(HISTORY_TABLES), r)]
    finally:
        c.close()
    return out, scans


def big_scenes(k, n=20):
    return [D.scene(i, f"T{k}", voiceover=("slow clay " * 220)[:2000]) for i in range(1, n + 1)]


class Large(unittest.TestCase):
    """Two plans chains (40 and 400 revisions), two direction chains (40, 200), two boards (40, 400), one event-heavy board, one brand with 300 steps."""
    @classmethod
    def setUpClass(cls):
        cls.a = a = T.App().seed()
        cls.V = Versions(a.store)
        cls.dirs = consultation.Consultation(a.store)
        cls.plans, cls.drs, cls.boards = {}, {}, {}
        for p, n in ((a.pA, 40), (a.pA2, 400)):
            d = a.plans.create_draft(a.A, p, "new")
            for i in range(n - 1):
                rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": "storyboard"}], "content": D.content(big_scenes(i))})
                d = a.plans.save_draft(a.A, p, d["id"], rev, dv, ct)
            cls.plans[n] = (p, d)
            dr = cls.dirs.create_draft(a.A, p, "brand_records")
            for i in range(n // 2 if n > 40 else n - 1):
                ch = {**dr["choices"], "atmosphere": {**dr["choices"]["atmosphere"], "words": [f"w{i}"]}}
                rev, ch, nt, links = consultation.draft_save({"revision": dr["revision"], "choices": ch, "note": ("kiln " * 400)[:2000]})
                dr = cls.dirs.save_draft(a.A, p, dr["id"], rev, ch, nt, links)
            cls.drs[n] = (p, dr)
            m = a.boards.create(a.A, p, T.board(*[text(j, f"{j} " + "glaze " * 300) for j in range(1, 21)]))
            for i in range(n - 1):
                ct = {**m["content"], "intent": f"take {i}"}
                m = a.boards.save(a.A, p, m["id"], {"revision": m["current_revision"], "content": ct})
            cls.boards[n] = (p, m)
        cls.heavy = a.boards.create(a.A, a.pA, T.board(text(1, "events")))
        for i in range(150):
            a.boards.decide(a.A, a.pA, cls.heavy["id"], {"kind": "approved", "revision": 1})
            a.boards.decide(a.A, a.pA, cls.heavy["id"], {"kind": "approval_withdrawn", "revision": 1})
        for i in range(300):
            a.store.update_brand(a.A, i + 1, {"story": f"{i} " + "hand made " * 200})
        cls.before = a.state()

    @classmethod
    def tearDownClass(cls):
        try:
            assert cls.a.state() == cls.before, "R10: a D.1R call changed the database"
        finally:
            cls.a.close()

    def m(self, fn):
        me = Measure(self.a.store)
        out = me(fn)
        self.__class__.seen_sql = getattr(self.__class__, "seen_sql", []) + me.sql
        return out

    def query_evidence(self, name):
        plans, scans = query_plans(self.a.root, self.__class__.seen_sql)
        self.__class__.seen_sql = []
        note(f"{name}_query_plans.json", {"plans": plans, "history_table_scans_without_index": scans})
        self.assertEqual(scans, [])

    def test_r1_page_retrieval(self):
        a, rows = self.a, {}
        for kind, src in (("plan", self.plans), ("direction", self.drs), ("board", self.boards)):
            for n, (p, rec) in src.items():
                out, cnt, sql = self.m(lambda: self.V.history(kind, a.A, p, rec["id"] if kind == "board" else None))
                rows[f"{kind}_{n}"] = {"deserialised": cnt, "entries": len(out["entries"]), "total": out["total"], "snapshot_statements": sql}
                self.assertEqual(sum(cnt.values()), 0, (kind, n, cnt))
        out, cnt, sql = self.m(lambda: self.V.history("brand", a.A, None))
        rows["brand_301"] = {"deserialised": cnt, "entries": len(out["entries"]), "snapshot_statements": sql}
        self.assertEqual(sum(cnt.values()), 0, cnt)
        note("r1_pages.json", rows)
        self.query_evidence("r1")

    def test_r2_r3_resolution_and_compare(self):
        a, rows = self.a, {}
        for kind, src in (("plan", self.plans), ("direction", self.drs), ("board", self.boards)):
            got = []
            for n, (p, rec) in src.items():
                rid = rec["id"] if kind == "board" else None
                top = rec["current_revision"] if kind == "board" else rec["revision"]
                pre = f"{kind}:{rec['id']}"
                _, c1, s1 = self.m(lambda: self.V.at(kind, a.A, p, rid, f"{pre}@{top - 1}"))
                _, c2, s2 = self.m(lambda: self.V.compare(kind, a.A, p, rid, f"{pre}@2", f"{pre}@{top}"))
                got.append((c1[kind], c2[kind]))
                rows[f"{kind}_{n}"] = {"at": c1, "compare": c2, "at_statements": s1, "compare_statements": s2}
            self.assertEqual(got, [(1, 2), (1, 2)], (kind, got))
        note("r2_r3_resolution.json", rows)
        self.query_evidence("r2_r3")

    def test_r4_events(self):
        a, mid = self.a, self.heavy["id"]
        h = self.V.history("board", a.A, a.pA, mid)
        e = h["entries"][0]
        self.assertLessEqual(len(e["events"]), 20)
        self.assertEqual(e["events_total"], 301)
        seen, after = [], None
        for _ in range(10):
            pg = self.V.events("board", a.A, a.pA, mid, f"board:{mid}@1", after, 200)
            seen += [x["address"] for x in pg["events"]]
            after = pg["next_after"]
            if after is None:
                break
        dec = [r[0] for r in a.q("SELECT id FROM moodboard_decisions WHERE board_id=? ORDER BY id", mid)]
        self.assertEqual(seen, [f"board:{mid}#r1"] + [f"board:{mid}#d{i}" for i in dec])
        for bad in (0, 201, "x"):
            with self.assertRaises(v.ValidationError):
                self.V.events("board", a.A, a.pA, mid, f"board:{mid}@1", None, bad)
        note("r4_events.json", {"entry_events": len(e["events"]), "events_total": e["events_total"], "paged": len(seen)})

    def test_r5_brand(self):
        a, A = self.a, self.a.A
        cur = a.store.get_brand(A)["version"]
        _, c, _ = self.m(lambda: self.V.history("brand", A, None))
        self.assertEqual(c["brand_step"], 0)
        res = {}
        for n in (cur, cur - 1, cur - 50, 1):
            _, c, _ = self.m(lambda: self.V.at("brand", A, None, None, f"brand:{A}@{n}"))
            res[n] = c["brand_step"]
        self.assertEqual(res, {cur: 0, cur - 1: 1, cur - 50: 50, 1: cur - 1})
        _, c, _ = self.m(lambda: self.V.compare("brand", A, None, None, f"brand:{A}@{cur - 10}", f"brand:{A}@{cur - 40}"))
        self.assertEqual(c["brand_step"], 40)
        note("r5_brand.json", {"current": cur, "steps_parsed_by_at": res, "compare_steps": c["brand_step"]})

    def test_r5_step_limit(self):
        old = versions.BRAND_STEPS_MAX
        versions.BRAND_STEPS_MAX = 100
        try:
            A = self.a.A
            with self.assertRaisesRegex(Conflict, "299 recorded steps"):
                self.V.at("brand", A, None, None, f"brand:{A}@2")
            self.assertIsNotNone(self.V.at("brand", A, None, None, f"brand:{A}@250")["content"])
        finally:
            versions.BRAND_STEPS_MAX = old

    def test_r6_stable_pages(self):
        a = self.a
        p, d = self.plans[40]
        one = self.V.history("plan", a.A, p, limit=10)
        two = self.V.history("plan", a.A, p, limit=10, before=one["next_before"])
        self.assertEqual(self.V.history("plan", a.A, p, limit=10, before=one["next_before"]), two)
        self.assertFalse({e["address"] for e in one["entries"]} & {e["address"] for e in two["entries"]})
        self.assertEqual(len(one["entries"]) + len(two["entries"]), 20)


class Payloads(D.Base):
    """R8-R10: what leaves through history, events, at and compare when sources are withdrawn or deleted."""
    def allow(self, iid, **k):
        return self.a.allow(self.a.A, self.a.pA, iid, **k)

    def test_r8_r9_r10_no_restricted_metadata(self):
        a = self.a
        marks = {"creator": "SECRETCREATOR", "found_at": "SECRETFOUND", "licence_note": "SECRETLICENCE", "note": "SECRETNOTE"}
        up, pk, st, dl = (self.add(T.flat(60 + i, 36, (30 * i, 9, 9)), name=f"{n}.png") for i, n in enumerate(("SECRETUPLOAD", "SECRETPICKED", "SECRETSTILL", "SECRETDELETED")))
        for im in (up, pk, st, dl):
            self.allow(im["id"], **marks)
        c = sqlite3.connect(a.root / "cw.sqlite3")
        pid = c.execute("SELECT picture_id FROM board_images WHERE id=?", (st["id"],)).fetchone()[0]
        c.execute("INSERT INTO picture_stills (picture_id, brand_id, project_id, source, ref, file_name, clip_sha256, clip_identity, frame, time_s, created_at)"
                  " VALUES (?,?,?,'upload','clip1','SECRETSTILLCLIP.mp4',?,'{}',0,0,'2026-01-01T00:00:00.000+00:00')", (pid, a.A, a.pA, "a" * 64))
        c.commit(), c.close()
        link = a.reference(a.A, a.pA, name="SECRETREFASSET.mp4")
        sha_ref = a.q("SELECT sha256 FROM assets WHERE id=?", link["asset_id"])[0][0]
        # plan: upload card, reference card, treatment reference, founder caption
        d = a.plan(a.A, a.pA, [T.up(up["id"]), {"kind": "reference", "link": link}, T.up(dl["id"])])
        ct = d["content"]
        ct["treatment"]["references"] = [link]
        ct["storyboard"]["cards"][0]["caption"] = "Founder caption stays"
        d = self.put(d, ct)
        # direction: evidence link and frame
        dr = self.direction()
        ch = {**dr["choices"], "composition": {**dr["choices"]["composition"], "frame": link}}
        rev, ch, nt, links = consultation.draft_save({"revision": dr["revision"], "choices": ch, "note": "Founder note stays", "evidence_links": [link]})
        dr = self.dirs.save_draft(a.A, a.pA, dr["id"], rev, ch, nt, links)
        # board: upload, still, frame, measured and picked colours, annotation
        m = self.make(T.item(1, image_id=up["id"], annotations=[{"id": "mn_000001", "area": {"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2}, "text": "Founder annotation stays"}]),
                      T.item(2, image_id=st["id"]), T.item(3, "frame", link=link),
                      T.item(4, "palette", colours=[{"hex": "#B5533C", "source": {"kind": "measured", "link": {**link, "ref": "sh_1"}}}, {"hex": "#223344", "source": {"kind": "picked", "image_id": pk["id"], "x": 0.5, "y": 0.5}}]))
        self.save(m, items=[text(5, "second")])
        # withdraw and delete
        for im in (up, pk, st):
            self.allow(im["id"], state="withdrawn")
        x = a.pics.deletion(a.A, a.pA, dl["id"])
        a.pics.delete(a.A, a.pA, dl["id"], {"confirm": x["confirm_phrase"], "code": x["code"]})
        self.withdraw_ref(link)
        before = a.state()
        shas = [r[0] for r in a.q("SELECT sha256 FROM board_images")] + [sha_ref]
        outs = {"plan_history": self.h("plan"), "plan_at": self.at("plan", f"plan:{d['id']}@{d['revision']}"),
                "plan_compare": self.cmp("plan", f"plan:{d['id']}@1", f"plan:{d['id']}@{d['revision']}"),
                "dir_history": self.h("direction"), "dir_at": self.at("direction", f"direction:{dr['id']}@{dr['revision']}"),
                "dir_compare": self.cmp("direction", f"direction:{dr['id']}@1", f"direction:{dr['id']}@{dr['revision']}"),
                "board_history": self.h("board", m["id"]), "board_at": self.at("board", f"board:{m['id']}@1", m["id"]),
                "board_compare": self.cmp("board", f"board:{m['id']}@1", f"board:{m['id']}@2", m["id"])}
        if hasattr(self.V, "events"):
            outs["board_events"] = self.V.events("board", a.A, a.pA, m["id"], f"board:{m['id']}@1", None, None)
        blob = json.dumps(outs)
        found = sorted({k for k in MARKS if k in blob} | {"sha256:" + s[:8] for s in shas if s in blob})
        note("r8_payload_scan.json", {"markers_found": found, "responses": sorted(outs)})
        self.assertEqual(found, [])
        for keep in ("Founder caption stays", "Founder note stays", "Founder annotation stays", "#B5533C", "#223344"):
            self.assertIn(keep, blob)
        # R9: every picture and reference of both sides, in at() and compare()
        want_p = {"plan": {up["id"], dl["id"]}, "board": {up["id"], st["id"], pk["id"]}}
        key = "/".join((link["asset_id"], link["job_id"], link["ref"]))
        for name, kind in (("plan_at", "plan"), ("plan_compare", "plan"), ("board_at", "board"), ("board_compare", "board"), ("dir_at", "direction"), ("dir_compare", "direction")):
            pn = outs[name].get("permissions_now")
            self.assertIsNotNone(pn, name)
            self.assertEqual(set(pn["pictures"]), want_p.get(kind, set()), name)
            self.assertEqual(set(pn["references"]), {key, key[:-4] + "sh_1"} if kind == "board" else {key}, name)
            for u in pn["pictures"].values():
                self.assertEqual(set(u), {"id", "available", "unavailable_reason", "label"})
                self.assertFalse(u["available"])
            self.assertEqual({r["available"] for r in pn["references"].values()}, {False})
        self.assertEqual(a.state(), before)


class Insertion(D.Base):
    """R6: a revision saved between two page reads neither repeats nor skips older entries."""
    def test_r6_insert_between_reads(self):
        a = self.a
        d = a.plan(a.A, a.pA, [{"kind": "none"}])
        for i in range(9):
            d = self.put(d, d["content"])
        one = self.V.history("plan", a.A, a.pA, limit=4)
        d = self.put(d, d["content"])
        two = self.V.history("plan", a.A, a.pA, limit=4, before=one["next_before"])
        three = self.V.history("plan", a.A, a.pA, limit=4, before=two["next_before"])
        got = [e["revision"] for e in one["entries"] + two["entries"] + three["entries"]]
        self.assertEqual(got, list(range(11, 0, -1)))  # a.plan() saves once: 11 revisions before the insertion
        self.assertEqual(self.V.history("plan", a.A, a.pA, limit=4)["entries"][0]["revision"], 12)


class Http(unittest.TestCase):
    """R10: versions routes answer JSON only."""
    @classmethod
    def setUpClass(cls):
        cls.a = a = T.App().seed()
        cls.server = Server(a.root)
        cls.c = Client(cls.server)
        cls.c.timeout = 30
        cls.c.login()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        cls.a.close()

    def test_r10_json_only(self):
        a, c = self.a, self.c
        d = a.plan(a.A, a.pA, [{"kind": "none"}])
        m = a.boards.create(a.A, a.pA, T.board(text(1, "x")))
        P = f"/api/brands/{a.A}/projects/{a.pA}/versions"
        for u in (f"{P}/plan", f"{P}/plan/at?address=plan:{d['id']}@1", f"{P}/plan/events?address=plan:{d['id']}@1", f"{P}/moodboards/{m['id']}/at?address=board:{m['id']}@1",
                  f"/api/brands/{a.A}/versions/brand/at?address=brand:{a.A}@1"):
            st, hd, body = c.raw("GET", u)
            self.assertEqual(st, 200, (u, body[:200]))
            self.assertTrue(dict(hd).get("Content-Type", "").startswith("application/json"), (u, hd))


if __name__ == "__main__":
    unittest.main()

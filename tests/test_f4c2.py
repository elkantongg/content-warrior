"""F4-C.2 criteria M13-M17, U4 (server side), U8, U9, U12, U13, U15 (docs/F4C2_ACCEPTANCE.md). Synthetic pictures and fictional workspaces only.
The page itself is tested in tests/test_f4c2_browser.py."""
import json
import re
import subprocess
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import capabilities, moodboard_export, pictures as P  # noqa: E402
from cw import store as SM  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict, NotFound  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests.harness import REPO, Client, Server  # noqa: E402

OUT = REPO / "evidence/f4c2"
SECRET = "PRIVATEMARK"


def setUpModule():
    T.STARTED.clear()
    subprocess.Popen = T.Recorder


def tearDownModule():
    subprocess.Popen = T._popen
    kinds = {Path(a[0]).name if Path(a[0]).name == "ffmpeg" else "server" if a[1:3] == ["-m", "cw"] else " ".join(a[:3]) for a in T.STARTED}
    note("u15_processes.json", sorted(kinds))
    if kinds - {"ffmpeg", "server"}:
        raise AssertionError(f"U15: other processes were started: {kinds}")


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True))


def text(n, t, **k):
    return T.item(n, "text", text=t, **k)


def colour(hexs, kind="founder", **k):
    return {"hex": hexs, "name": "", "source": {"kind": kind, **k}}


class Base(T.Base):
    def make(self, *items, b=None, p="pA", **k):
        a = self.a
        return a.boards.create(b or a.A, getattr(a, p) if p else None, T.board(*items, **k))

    def save(self, m, p="pA", **k):
        ct = {**m["content"], **k}
        return self.a.boards.save(self.a.A, getattr(self.a, p) if p else None, m["id"], {"revision": m["current_revision"], "content": ct})

    def export(self, mid, kind="html", p="pA", revision=None, boards=None):
        a = self.a
        return moodboard_export.export_file(boards or a.boards, a.pics, a.paths, a.A, getattr(a, p) if p else None, mid, revision, kind)[1]


class Compare(Base):
    def test_m15_revisions_exact(self):
        S = [{"id": "ms_aaaaaa", "name": "Opening"}]
        m = self.make(*[text(i, f"t{i}") for i in range(1, 7)], sections=S, language={"lighting": {"text": "low"}})
        I = {it["id"]: it for it in m["content"]["items"]}
        g = lambda n, **k: {**I[f"mi_{n:06d}"], **k}  # noqa: E731
        # 1 goes to the end (moved), 2 removed, 3 changed, 4 other section, 7 added
        n = self.save(m, items=[g(3, reason="why", stance="take"), g(4, section="ms_aaaaaa"), g(5), g(6), g(1), T.item(7, "palette", colours=[colour("#102030")])],
                      language={"lighting": {"text": "high"}}, intent="x")
        d = self.a.boards.compare(self.a.A, self.a.pA, f"{m['id']}.1-{m['id']}")["differences"]
        self.assertEqual(d, {"kind": "revisions", "parts": ["intent", "language.lighting"], "colours": {"everywhere": [], "only": [[], ["#102030"]]},
                             "items": {"added": ["mi_000007"], "removed": ["mi_000002"], "moved": ["mi_000001"],
                                       "changed": [{"id": "mi_000003", "fields": ["reason", "stance"]}, {"id": "mi_000004", "fields": ["section"]}]}})
        same = self.a.boards.compare(self.a.A, self.a.pA, f"{m['id']}.{n['revision']}-{m['id']}")["differences"]
        self.assertEqual((same["parts"], same["items"], same["colours"]["only"]), ([], {"added": [], "removed": [], "moved": [], "changed": []}, [[], []]))

    def test_m15_boards_exact(self):
        a = self.a
        x, y, z = (self.add(T.flat(64, 36, c))["id"] for c in ((9, 9, 9), (99, 9, 9), (9, 99, 9)))
        m1 = self.make(T.item(1, image_id=x), T.item(2, image_id=y), text(3, "same words"), T.item(4, "palette", colours=[colour("#111111"), colour("#222222")]))
        m2 = self.make(T.item(5, image_id=x), T.item(6, image_id=z), text(7, "same words"), T.item(8, "palette", colours=[colour("#222222"), colour("#333333")]), intent="cold")
        m3 = self.make(T.item(9, image_id=x))
        r = a.boards.compare(a.A, a.pA, f"{m1['id']}-{m2['id']}-{m3['id']}")
        self.assertEqual(r["differences"], {"kind": "boards", "parts": ["intent"], "colours": {"everywhere": [], "only": [["#111111"], ["#333333"], []]},
                                            "items": {"shared": [[["mi_000001"], ["mi_000005"], ["mi_000009"]], [["mi_000003"], ["mi_000007"], []]],
                                                      "only": [["mi_000002", "mi_000004"], ["mi_000006", "mi_000008"], []]}})
        self.assertNotRegex(json.dumps(r["differences"]).lower(), r"score|rank|best|better|similar|recommend")
        for bad in ("", m1["id"], "-".join([m1["id"]] * 5), f"{m1['id']}.x-{m2['id']}"):
            with self.assertRaises(v.ValidationError):
                a.boards.compare(a.A, a.pA, bad)
        with self.assertRaises(NotFound):
            a.boards.compare(a.A, a.pA, f"{m1['id']}.9-{m2['id']}")


class Combine(Base):
    def test_m16_u9_combine_and_duplicate(self):
        a = self.a
        x = self.add(T.flat(64, 36, (9, 9, 9)))["id"]
        src = self.make(T.item(1, image_id=x, reason="side light", locked=True, annotations=[{"id": "mn_000001", "area": {"x": 0.1, "y": 0.1}, "text": "here"}]), text(2, "not chosen"),
                        T.item(3, "palette", colours=[colour("#123456", "picked", image_id=x, x=0.5, y=0.5)]))
        dst = self.make(text(1, "own"))
        before = a.q("SELECT content FROM moodboard_revisions WHERE board_id=?", src["id"])
        out = a.boards.combine(a.A, a.pA, dst["id"], {"revision": 1, "from": {"board": src["id"], "revision": 1}, "items": ["mi_000001", "mi_000003"]})
        items = out["content"]["items"]
        self.assertEqual([i.get("copied_from") for i in items], [None, {"board": src["id"], "revision": 1, "item": "mi_000001"}, {"board": src["id"], "revision": 1, "item": "mi_000003"}])
        self.assertEqual((out["revision"], items[1]["reason"], items[1]["image_id"], items[1].get("locked"), len({i["id"] for i in items})), (2, "side light", x, None, 3))
        self.assertIn(src["id"], out["detail"])
        # editing the copy keeps its origin and changes nothing in the source
        items[1]["reason"] = "my own"
        out = self.save(out, items=items)
        self.assertEqual(out["content"]["items"][1]["copied_from"]["item"], "mi_000001")
        self.assertEqual(a.q("SELECT content FROM moodboard_revisions WHERE board_id=?", src["id"]), before)
        # forged, changed, dropped
        for change in (lambda i: i[0].update(copied_from={"board": src["id"], "revision": 1, "item": "mi_000002"}), lambda i: i[1]["copied_from"].update(item="mi_000002"), lambda i: i[1].pop("copied_from"),
                       lambda i: i[1].update(copied_from=None)):
            ct = json.loads(json.dumps(out["content"]))
            change(ct["items"])
            self.same(lambda: self.save({**out, "content": ct}), v.ValidationError, "copied")
        self.same(lambda: self.make({**items[1]}), v.ValidationError, "copied")
        # removed, then brought back from the history
        less = self.save(out, items=items[:1])
        back = self.save(less, items=[items[0], out["content"]["items"][1]])
        self.assertEqual(back["content"]["items"][1]["copied_from"]["board"], src["id"])
        # duplicate: origin on the board, the copy is independent
        dup = a.boards.duplicate(a.A, a.pA, src["id"], {"revision": 1, "title": "Alt"})
        self.assertEqual(dup["derived_from"], {"board": src["id"], "revision": 1})
        self.save(dup, title="Changed")
        self.assertEqual(a.q("SELECT content FROM moodboard_revisions WHERE board_id=?", src["id"]), before)

    def test_u9_refusals(self):
        a = self.a
        x = self.add(T.flat(64, 36, (9, 9, 9)))["id"]
        src, dst = self.make(T.item(1, image_id=x), text(2, "w")), self.make(text(1, "own"))
        full = self.make(*[text(i, "t") for i in range(1, 61)])
        ws = self.make(text(1, "w"), p=None)
        go = lambda to, items, n=1, frm=None, rev=1: a.boards.combine(a.A, a.pA, to, {"revision": n, "from": {"board": frm or src["id"], "revision": rev}, "items": items})  # noqa: E731
        self.same(lambda: go(full["id"], ["mi_000002"]), v.ValidationError, "61 items")
        self.same(lambda: go(dst["id"], ["mi_000009"]), NotFound)
        self.same(lambda: go(dst["id"], ["mi_000002"], 2), Conflict, "changed since")
        self.same(lambda: go(dst["id"], ["mi_000002"], rev=5), NotFound)
        self.same(lambda: go(dst["id"], ["mi_000001"], frm=dst["id"]), v.ValidationError, "already")
        self.same(lambda: go(dst["id"], []), v.ValidationError)
        self.same(lambda: go(dst["id"], ["mi_000002", "mi_000002"]), v.ValidationError)
        self.same(lambda: go(dst["id"], ["mi_000001"], frm=ws["id"]), NotFound)
        a.allow(a.A, a.pA, x, state="withdrawn")
        self.same(lambda: go(dst["id"], ["mi_000002", "mi_000001"]), Conflict, "withdrawn")  # the harmless item is not copied either
        a.boards.decide(a.A, a.pA, dst["id"], {"kind": "set_aside", "revision": 1})
        self.same(lambda: go(dst["id"], ["mi_000002"]), Conflict, "set aside")

    def test_u5_two_saves_at_once(self):
        a, m = self.a, self.make(text(1, "start"))
        res, gate = [], threading.Barrier(8)

        def one(i):
            gate.wait()
            try:
                res.append(a.boards.save(a.A, a.pA, m["id"], {"revision": 1, **T.board(text(1, f"editor {i}"))})["content"]["items"][0]["text"])
            except Conflict as e:
                res.append(e)
        ts = [threading.Thread(target=one, args=(i,)) for i in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        won = [r for r in res if isinstance(r, str)]
        self.assertEqual((len(res), len(won), a.q("SELECT count(*) FROM moodboard_revisions WHERE board_id=?", m["id"])[0][0]), (8, 1, 2))
        # the work that lost becomes an alternative which names its origin
        alt = a.boards.create(a.A, a.pA, {**T.board(text(1, "mine")), "from": {"board": m["id"], "revision": 1}})
        self.assertEqual((alt["derived_from"], alt["content"]["items"][0]["text"]), ({"board": m["id"], "revision": 1}, "mine"))
        self.same(lambda: a.boards.create(a.A, a.pA2, {**T.board(), "from": {"board": m["id"], "revision": 1}}), NotFound)
        self.same(lambda: a.boards.create(a.A, a.pA, {**T.board(), "from": {"board": m["id"], "revision": 7}}), NotFound)


class Export(Base):
    def test_m17_gaps_escaping_labels(self):
        a = self.a
        ok, unknown, no = (self.add(T.flat(64, 36, c), name=n)["id"] for c, n in (((9, 9, 9), "a.png"), ((99, 9, 9), "b.png"), ((9, 99, 9), "c.png")))
        a.allow(a.A, a.pA, ok, share="yes", creator="<b>Ida</b>", origin="third_party", certainty="not_certain")
        a.allow(a.A, a.pA, no, share="no", creator="Hidden Person")
        link = a.reference(a.A, a.pA)
        X = "<img src=https://evil.example/x onerror=alert(1)>"
        note1 = {"id": "mn_000001", "area": {"x": 0.1, "y": 0.2, "w": 0.3, "h": 0.4}, "aspect": X[:40], "stance": "avoid", "text": X}
        m = self.make(T.item(1, image_id=ok, reason=X, aspects=[X[:40]], annotations=[note1], crop={"x": 0, "y": 0, "w": 0.5, "h": 0.5}), T.item(2, image_id=unknown), T.item(3, image_id=no, section="ms_aaaaaa"),
                      T.item(4, "frame", link=link), text(5, X), T.item(6, "palette", colours=[{**colour("#B5533C", "brand", version=1), "name": X[:60]}, colour("#010203"), colour("#0A0B0C", "picked", image_id=unknown, x=0, y=0),
                                                                                              colour("#B5533C", "measured", link={**link, "ref": "sh_1"})]),
                      title=X, intent=X, language={"lighting": {"text": X}}, sections=[{"id": "ms_aaaaaa", "name": X}])
        h = self.export(m["id"]).decode()
        self.assertEqual((len(T.embedded(h.encode())), h.count("data-left-out>"), re.findall(r'data-left-out-count="(\d+)"', h)), (1, 3, ["3"]))
        self.assertNotIn("<img src=https", h)
        self.assertNotRegex(h, r"<script|<link|@import|url\(|<iframe|(?:src|href)=\"(?!data:)")
        self.assertEqual(h.count("data-source>"), 4)  # every picture, shown or left out, has its label
        for t in ("Third-party reference · not certain", "creator: &lt;b&gt;Ida&lt;/b&gt;", "Your upload · origin not stated", "Measured reference frame", "brand record", "chosen by the founder", "not measured", "mean colour of a reference shot",
                  "Exploring; not approved", "revision 1", "whole picture", "Avoid"):
            self.assertIn(t, h)
        self.assertNotIn("Hidden Person", h)
        j = json.loads(self.export(m["id"], "json"))
        self.assertEqual([i.get("may_be_shown_outside") for i in j["items"]], [True, False, False, False, None, None])
        self.assertNotIn("Hidden Person", json.dumps(j))
        a.allow(a.A, a.pA, unknown)
        self.assertIn('data-left-out-count="2"', self.export(m["id"]).decode())

    def test_u12_private_data(self):
        a = self.a
        i1 = self.add(T.dirty_jpeg(SECRET, 6), name=SECRET + ".jpg")["id"]
        i2 = self.add(T.dirty_png(SECRET), name=SECRET + ".png")["id"]
        link = a.reference(a.A, a.pA, SECRET + ".mp4", secret=SECRET)
        for i in (i1, i2):
            a.allow(a.A, a.pA, i, share="yes", found_at=SECRET + "-place", licence_note=SECRET + "-licence", note=SECRET + "-note")
        sha = a.q("SELECT sha256 FROM assets WHERE id=?", link["asset_id"])[0][0]
        P.add_source(a.store, a.A, sha, {"base": 0, "share": "yes", "found_at": SECRET})
        other = self.make(text(1, "x"), title=SECRET + " other board")
        m = self.make(T.item(1, image_id=i1), T.item(2, image_id=i2), T.item(3, "frame", link=link))
        m = a.boards.combine(a.A, a.pA, m["id"], {"revision": 1, "from": {"board": other["id"], "revision": 1}, "items": ["mi_000001"]})
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 2, "note": SECRET + "-decision"})
        h, j = self.export(m["id"]), self.export(m["id"], "json")
        pics = T.embedded(h)
        self.assertEqual((len(pics), [T.leaks(d, SECRET) for d in pics], [P.audit(d) for d in pics]), (3, [[]] * 3, [None] * 3))
        for out in (h, j):
            for s in (SECRET, "original_filename", "found_at", "licence", "copied_from", other["id"], i1, link["asset_id"]):
                self.assertFalse(s.encode() in out, s)
        note("u12_private_data.json", {"pictures_checked": len(pics), "markers_found": 0, "html_bytes": len(h), "json_bytes": len(j)})

    def test_u12_revisions_and_overtaken(self):
        a = self.a
        i = self.add()["id"]
        a.allow(a.A, a.pA, i)
        m = self.make(T.item(1, image_id=i), text(2, "first"))
        a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 1})
        n = self.save(m, items=[m["content"]["items"][0], text(2, "second")])
        n = self.save(n, items=[n["content"]["items"][0], text(2, "third")])
        for rev, words, state in (("approved", "first", "Approved; edited since (revision 3 is newer"), ("2", "second", "Earlier revision, not approved. Current: 3; approved: 1"), ("", "third", "Not approved. Revision 1 is approved")):
            h = self.export(m["id"], revision=rev).decode()
            self.assertIn(words, h)
            self.assertIn(state, h)
        real, act = moodboard_export.render, {}

        def slow(*x, **k):
            out = real(*x, **k)
            act["do"]()
            return out
        moodboard_export.render = slow
        try:
            for do in ({"state": "withdrawn"}, {"state": "active"}, {"share": "no"}):
                act["do"] = lambda do=do: a.allow(a.A, a.pA, i, **do)
                with self.assertRaisesRegex(Conflict, "nothing was exported"):
                    self.export(m["id"])
        finally:
            moodboard_export.render = real
        a.allow(a.A, a.pA, i, state="withdrawn", share="yes")
        for rev in ("1", "2", "3"):
            h = self.export(m["id"], revision=rev)
            self.assertEqual((T.embedded(h), b"permission withdrawn" in h), ([], True))

    def test_export_budget(self):
        a = self.a
        ids = [self.add(T.flat(64, 36, (c, 9, 9)))["id"] for c in (1, 2, 3)]
        for i in ids:
            a.allow(a.A, a.pA, i)
        m = self.make(*[T.item(n, image_id=i) for n, i in enumerate(ids, 1)])
        size = len(a.pics.bytes(a.A, a.pA, ids[0], "export")[1])
        d = a.boards.get(a.A, a.pA, m["id"])
        h = moodboard_export.render(d, {"workspace": "w", "project": None}, lambda i, n: a.pics.export_bytes(a.A, a.pA, i, n), None, budget=size * 2 + 5)
        self.assertEqual((h.count("data:image"), h.count("export size limit"), 'data-left-out-count="1"' in h), (2, 1, True))


class Places(Base):
    def test_library_and_covers(self):
        a = self.a
        x = self.add(T.flat(64, 36, (1, 1, 1)), name="here.png")
        y = self.add(T.flat(64, 36, (2, 2, 2)), p="pA2", name="other.png")
        w = self.add(T.flat(64, 36, (3, 3, 3)), p=None, name="ws.png")
        self.add(T.flat(64, 36, (4, 4, 4)), b=a.B, p="pB", name="foreign.png")
        gone = self.add(T.flat(64, 36, (5, 5, 5)), name="gone.png")
        a.pics.reuse(a.A, a.pA, {"image_id": y["id"]})
        a.allow(a.A, a.pA, gone["id"], state="withdrawn")
        L = {u["original_filename"]: u for u in a.pics.library(a.A, a.pA)}
        self.assertEqual({k: u["here"] for k, u in L.items()}, {"here.png": True, "other.png": True, "ws.png": False})
        self.assertEqual({k: u["here"] for k, u in ((u["original_filename"], u) for u in a.pics.library(a.A, None))}, {"here.png": False, "other.png": False, "ws.png": True})
        m = self.make(T.item(1, image_id=x["id"]))
        self.assertEqual(a.boards.list(a.A, a.pA)[0]["covers"], [{"image_id": x["id"], "label": "Your upload · origin not stated", "crop": None}])
        a.allow(a.A, a.pA, x["id"], state="withdrawn")
        self.assertEqual((a.boards.list(a.A, a.pA)[0]["covers"], a.boards.compare(a.A, a.pA, f"{m['id']}-{m['id']}")["sides"][0]["images"][x["id"]]["available"]), ([], False))
        self.assertTrue(w["id"])

    def test_labels(self):
        for o in P.ORIGINS:
            for c in P.CERTAINTY:
                t = P.source_label({"origin": o, "certainty": c})
                self.assertEqual("not certain" in t, c == "not_certain" and o != "not_known", t)
        self.assertIn("not stated", P.source_label({"origin": "not_known", "certainty": "not_known"}))

    def test_u15_frozen(self):
        self.assertEqual((len(capabilities.REGISTRY), capabilities.VERSION, self.a.q("PRAGMA user_version")[0][0]), (31, "f3a1-31", SM.SCHEMA_VERSION))  # F4-C.3 contract change: C.2 itself added no schema; C.3 adds v24
        src = (REPO / "cw/moodboard_export.py").read_text() + (REPO / "cw/moodboards.py").read_text()
        self.assertNotRegex(src, r"(?m)^\s*(?:from|import) .*(?:runtime|proposals|conversations|urllib|http|socket)")
        self.assertNotRegex((REPO / "cw/web/moodboard.js").read_text(), r"https?://|innerHTML|insertAdjacentHTML|setInterval|eval\(")


class Routes(unittest.TestCase):
    setUpClass, tearDownClass, up = T.Routes.__dict__["setUpClass"], T.Routes.__dict__["tearDownClass"], T.Routes.up

    def test_u13_isolation(self):
        a, c = self.a, self.c
        A, A2, WA, B, WB = (f"/api/brands/{a.A}/projects/{a.pA}", f"/api/brands/{a.A}/projects/{a.pA2}", f"/api/brands/{a.A}", f"/api/brands/{a.B}/projects/{a.pB}", f"/api/brands/{a.B}")
        im = self.up(A, T.flat(77, 51))[1]
        m1, m2 = (c.call("POST", A + "/moodboards", T.board(T.item(1, image_id=im["id"])))[1]["id"] for _ in "ab")
        own = {x: c.call("POST", x + "/moodboards", T.board(text(1, "own")))[1]["id"] for x in (A2, WA, B, WB)}
        n, before = 0, a.state()[:2]
        for base, mine in own.items():
            for m, p, body in (("GET", f"/moodboards/compare?boards={m1}-{m2}", None), ("GET", f"/moodboards/compare?boards={mine}-{m1}", None), ("GET", f"/moodboards/{m1}/export.html", None), ("GET", f"/moodboards/{m1}/export.json?revision=1", None),
                               ("POST", f"/moodboards/{m1}/combine", {"revision": 1, "from": {"board": mine, "revision": 1}, "items": ["mi_000001"]}),
                               ("POST", f"/moodboards/{mine}/combine", {"revision": 1, "from": {"board": m1, "revision": 1}, "items": ["mi_000001"]}),
                               ("POST", "/moodboards", {**T.board(), "from": {"board": m1, "revision": 1}})):
                st, out = c.call(m, base + p, body)
                self.assertEqual(st, 404, (m, base, p, out))
                n += 1
        for base in (f"/api/brands/{a.B}/projects/{a.pA}", "/api/brands/br_" + "0" * 16):
            for p in ("/board-images/library", f"/moodboards/compare?boards={m1}-{m2}", f"/moodboards/{m1}/export.html"):
                self.assertEqual(c.call("GET", base + p)[0], 404)
                n += 1
        self.assertEqual(a.state()[:2], before)
        for x in (B, WB):
            self.assertNotIn(im["id"], json.dumps(c.call("GET", x + "/board-images/library")[1]))
        note("u13_isolation.json", {"requests": n, "not_404": 0, "database_changed": False})

    def test_export_http(self):
        a, c = self.a, self.c
        A = f"/api/brands/{a.A}/projects/{a.pA2}"
        im = self.up(A, T.dirty_jpeg(SECRET, 6), SECRET + ".jpg")[1]
        c.call("POST", f"{A}/board-images/{im['id']}/source", {"base": 1, "share": "yes"})
        m = c.call("POST", A + "/moodboards", T.board(T.item(1, image_id=im["id"])))[1]["id"]
        st, h, d = c.raw("GET", f"{A}/moodboards/{m}/export.html")
        self.assertEqual((st, h["Cache-Control"], "default-src 'none'" in h["Content-Security-Policy"], "script-src" in h["Content-Security-Policy"]), (200, "no-store", True, False))
        self.assertEqual((len(T.embedded(d)), T.leaks(T.embedded(d)[0], SECRET), SECRET.encode() in d), (1, [], False))
        st, h, d = c.raw("GET", f"{A}/moodboards/{m}/export.json")
        self.assertEqual((st, h["Content-Disposition"], json.loads(d)["revision"]), (200, 'attachment; filename="moodboard-revision-1.json"', 1))
        self.assertEqual((c.raw("GET", f"{A}/moodboards/{m}/export.html?revision=approved")[0], c.raw("GET", f"{A}/moodboards/{m}/export.html?revision=0")[0], c.raw("GET", f"{A}/moodboards/{m}/export.pdf")[0]), (404, 400, 404))


if __name__ == "__main__":
    unittest.main()

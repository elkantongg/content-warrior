"""F4-C.1R criteria R1-R7 (docs/F4C1R_ACCEPTANCE.md). Written before the corrections and first run against the unchanged code.
Synthetic pictures, fictional workspaces. Two steps are put in a fixed order by wrapping the step between them; only R1's last test uses chance."""
import os
import shutil
import struct
import sys
import tempfile
import threading
import time
import unittest
import zlib
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import media, moodboards, pictures as P  # noqa: E402
from cw import validation as v  # noqa: E402
from cw.store import Conflict  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests.harness import Client, Server  # noqa: E402

REFUSED = (v.ValidationError, media.UploadRejected, Conflict)
GOOD = T.GOOD
noise = lambda n=640: T.png(n, n, lambda x, y: os.urandom(4), ct=6)  # noqa: E731


def setUpModule():
    T.setUpModule()  # records every process that is started


def tearDownModule():
    T.subprocess.Popen = T._popen
    kinds = {Path(x[0]).name if Path(x[0]).name == "ffmpeg" else "server" if x[1:3] == ["-m", "cw"] else x[0] for x in T.STARTED}
    if kinds - {"ffmpeg", "server"}:
        raise AssertionError(f"other processes were started: {kinds}")


class Case(T.Base):
    def before(self, obj, name, act):
        """Run `act` once, immediately before the next call of obj.name."""
        real, todo = getattr(obj, name), [act]

        def call(*a, **k):
            if todo:
                todo.pop()()
            return real(*a, **k)
        p = mock.patch.object(obj, name, call)
        p.start()
        self.addCleanup(p.stop)

    def after(self, obj, name, act):
        real = getattr(obj, name)

        def call(*a, **k):
            out = real(*a, **k)
            act()
            return out
        p = mock.patch.object(obj, name, call)
        p.start()
        self.addCleanup(p.stop)

    def withdraw(self, im):
        self.a.allow(self.a.A, self.a.pA, im["id"], state="withdrawn")

    def delete(self, im):
        d = self.a.pics.deletion(self.a.A, self.a.pA, im["id"])
        self.a.pics.delete(self.a.A, self.a.pA, im["id"], {"confirm": d["confirm_phrase"], "code": d["code"]})

    def uses(self):
        return self.a.q("SELECT count(*) FROM board_images")[0][0]

    def nothing_left(self, files):
        a = self.a
        self.assertEqual((a.files(), list(a.paths.part_up.iterdir()), a.space.held, a.pics.child), (files, [], 0, None))
        self.assertFalse(media.GATE.busy() or a.pics.turn.locked())


class R1Atomic(Case):
    def between(self, blockers, action):
        a = self.a
        for n, name in enumerate(blockers):
            im = self.add(T.flat(rgb=(n, 9, 9)))
            self.before(a.pics, "_place", lambda: getattr(self, name)(im))
            with self.subTest(name):
                with self.assertRaises(Conflict):
                    action(im, T.flat(rgb=(n, 9, 9)))
                self.assertEqual(len(a.pics._uses(sqlite(a), im["picture_id"])), 1)

    def test_reuse(self):
        self.between(("withdraw", "delete"), lambda im, d: self.a.pics.reuse(self.a.A, self.a.pA2, {"image_id": im["id"]}))

    def test_repeated_upload(self):
        self.between(("withdraw", "delete"), lambda im, d: self.a.pics.add(self.a.A, self.a.pA2, d, "x.png"))

    def test_duplicate_into_project(self):
        """The check and the new use share one write transaction: a withdrawal waits for it."""
        a = self.a
        im = a.pics.add(a.A, None, T.flat(), "x.png")[0]
        mb = a.boards.create(a.A, None, T.board(T.item(1, image_id=im["id"])))
        done, seen = threading.Event(), []

        def withdraw():
            a.pics.source(a.A, None, im["id"], {"base": 1, "state": "withdrawn"})
            done.set()

        def race():
            t = threading.Thread(target=withdraw)
            t.start()
            seen.append((done.wait(0.4), t))
        self.before(moodboards, "place", race)
        a.boards.duplicate(a.A, None, mb["id"], {"revision": 1, "project_id": a.pA})
        seen[0][1].join()
        self.assertEqual((seen[0][0], done.is_set()), (False, True))
        self.same(lambda: a.boards.duplicate(a.A, None, mb["id"], {"revision": 1, "project_id": a.pA2}), Conflict, "withdrawn")

    def test_copies_after_withdrawal(self):
        a, im = self.a, self.add()
        old = self.legacy(im)
        self.before(a.pics, "_publish", lambda: self.withdraw(im))
        with self.assertRaises(Conflict):
            a.pics.prepare(a.A, a.pA, im["id"])
        self.nothing_left(old)

    def legacy(self, im):
        """As a picture stored before v23: no derived copies."""
        a = self.a
        c = sqlite(a)
        c.execute("DROP TRIGGER picture_files_no_delete")
        for (n,) in c.execute("SELECT name FROM picture_files WHERE picture_id=? AND kind<>'original'", (im["picture_id"],)).fetchall():
            (a.root / "boards" / n).unlink()
        c.execute("DELETE FROM picture_files WHERE picture_id=? AND kind<>'original'", (im["picture_id"],))
        c.commit()
        c.close()
        return a.files()

    def test_truly_simultaneous(self):
        a, late = self.a, 0
        for n in range(20):
            im, gate = self.add(T.flat(rgb=(n, 1, 2))), threading.Barrier(2)

            def w():
                gate.wait()
                self.withdraw(im)

            def r():
                gate.wait()
                try:
                    a.pics.reuse(a.A, a.pA2, {"image_id": im["id"]})
                except Conflict:
                    pass
            ts = [threading.Thread(target=f) for f in (w, r)]
            [t.start() for t in ts]
            [t.join() for t in ts]
            # both times are taken inside write transactions, so their order is the order of storing (equal times prove nothing)
            late += a.q("SELECT count(*) FROM board_images u JOIN media_sources s ON s.sha256=u.sha256 WHERE u.picture_id=? AND s.state='withdrawn' AND u.created_at>s.created_at", im["picture_id"])[0][0]
        self.assertEqual(late, 0)


def sqlite(a):
    import sqlite3
    c = sqlite3.connect(a.root / "cw.sqlite3")
    c.row_factory = sqlite3.Row
    return c


class R2Readings(Case):
    def test_memory_unreadable_while_running(self):
        files = self.a.files()
        with mock.patch("cw.footage.resident_bytes", lambda pid: None):
            with self.assertRaises(media.HeavyWork):
                self.add(T.flat(7000, 7000))
        self.nothing_left(files)

    def test_decoder_that_just_ended_is_fine(self):
        a = self.a

        def ended(pid):
            a.pics.child.wait()
            return None
        a.pics.bounds = P.Bounds(poll_s=0.001)
        with mock.patch("cw.footage.resident_bytes", ended):
            self.assertEqual(self.add()["copies"], ["export", "preview"])

    def test_readings_before_publication(self):
        a = self.a

        def broken():
            raise OSError("no reading")
        bad = [lambda: dict(GOOD, thermal=1), lambda: dict(GOOD, pressure=2), lambda: dict(GOOD, thermal=None), broken]
        im = self.add()
        files = R1Atomic.legacy(self, im)
        self.after(a.pics, "_run", lambda: setattr(a.pics, "read", now[0]))
        for n, b in enumerate(bad):
            now = [b]
            for what in (lambda: self.add(T.flat(rgb=(3, 3, n))), lambda: a.pics.prepare(a.A, a.pA, im["id"])):
                a.pics.read = lambda: dict(GOOD)
                with self.subTest(n), self.assertRaises(media.HeavyWork):
                    what()
                with self.subTest(n):
                    self.nothing_left(files)


class R3Admission(Case):
    def test_order(self):
        a, seen = self.a, []
        state = lambda: (a.pics.turn.locked(), media.GATE.inspecting)  # noqa: E731
        a.pics.read = lambda: seen.append(("reading", *state())) or dict(GOOD)
        for name in ("read_picture", "_png_complete"):
            self.before(P, name, lambda name=name: seen.append((name, *state())))
        self.add()
        self.assertEqual(seen[:3], [("reading", True, True), ("read_picture", True, True), ("_png_complete", True, True)])

    def test_no_parsing_under_pressure(self):
        called = []
        self.before(P, "read_picture", lambda: called.append(1))
        self.a.pics.read = lambda: dict(GOOD, thermal=1)
        self.same(self.add, media.HeavyWork, "thermal")
        self.assertEqual(called, [])

    def test_readings_and_time_during_preprocessing(self):
        a = self.a
        d = T.flat(7000, 7000)
        n = len(T.STARTED)
        k = iter([dict(GOOD)])
        a.pics.bounds, a.pics.read = P.Bounds(check_s=0.0), lambda: next(k, dict(GOOD, thermal=1))
        self.same(lambda: self.add(d), media.HeavyWork, "stopped")
        self.assertEqual(len(T.STARTED), n, "the decoder must not have been started")
        a.pics.bounds, a.pics.read = P.Bounds(wall_s=0.0), lambda: dict(GOOD)
        self.same(lambda: self.add(d), v.ValidationError, "longer")
        self.assertEqual(len(T.STARTED), n, "the decoder must not have been started")


@unittest.skipIf(os.environ.get("CW_SMALL_ONLY"), "full-size hostile files would block the unchanged code for hours")
class R3Hostile(Case):
    def test_full_size_files(self):
        most = P.MAX_BYTES
        j, ihdr = T.jpg(T.flat(64, 36)), P._chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 36, 8, 2, 0, 0, 0))
        idat = P._chunk(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(192) for _ in range(36))))
        fill = lambda part, *pre: P.PNG_SIG + ihdr + b"".join(pre) + part * ((most - 2000) // len(part))  # noqa: E731
        end, one = P._chunk(b"IEND", b""), P._chunk(b"IDAT", b"x")
        cases = {"jpeg: FF run then 00": j[:-2] + b"\xff" * (most - len(j) - 1) + b"\0" + j[-2:],
                 "jpeg: FF run then end": j[:-2] + b"\xff" * (most - len(j)) + j[-2:],
                 "jpeg: empty comments": j[:2] + b"\xff\xfe\0\2" * ((most - len(j)) // 4) + j[2:],
                 "jpeg: many scans": j[:-2] + j[j.index(b"\xff\xda"):-2] * ((most - len(j)) // len(j[j.index(b"\xff\xda"):-2])) + j[-2:],
                 "png: parts after the end": fill(one, idat)[:-len(one)] + end,
                 "png: empty parts": fill(P._chunk(b"IDAT", b"")) + idat + end,
                 "png: text parts": fill(P._chunk(b"tEXt", b"")) + idat + end,
                 "png: profile parts": fill(P._chunk(b"iCCP", b"x\0\0" + zlib.compress(bytes(4 << 20)))) + idat + end}
        gaps, stop, res = [0.0], threading.Event(), {}

        def beat():
            t = time.monotonic()
            while not stop.wait(0.005):
                n = time.monotonic()
                gaps[0], t = max(gaps[0], n - t), n
        b = threading.Thread(target=beat)
        b.start()
        try:
            for k, d in cases.items():
                self.assertLessEqual(len(d), most, k)
                gaps[0], t = 0.0, time.monotonic()
                try:
                    self.add(d)
                    r = "accepted"
                except REFUSED as e:
                    r = str(getattr(e, "message", e))
                s = time.monotonic() - t
                res[k] = {"bytes": len(d), "seconds": round(s, 2), "longest_pause_of_another_thread": round(gaps[0], 3), "result": r}
                self.assertLess(s, self.a.pics.bounds.wall_s + 2, k)
                self.assertLess(gaps[0], 1.0, k)
        finally:
            stop.set()
            b.join()
            OUT.mkdir(parents=True, exist_ok=True)
            T.note("../f4c1r/r3_hostile.json", res)


OUT = T.REPO / "evidence/f4c1r"


class R4Space(Case):
    def test_reservation_covers_the_peak(self):
        a, peak, held = self.a, [], []
        real = a.space.reserve
        a.space.reserve = lambda *x, **k: held.append(sum(x) + sum(k.values())) or real(*x, **k)
        measure = lambda: peak.append(sum(f.stat().st_size for f in a.paths.part_up.rglob("*") if f.is_file()))  # noqa: E731
        self.after(a.pics, "_run", measure)
        a.pics.step = lambda n: measure()
        for d in (noise(), T.png(640, 640, lambda x, y: os.urandom(3)), T.jpg(T.png(900, 900, lambda x, y: os.urandom(3)))):
            peak.clear(), held.clear()
            im = self.add(d)
            self.assertGreaterEqual(held[0], max(peak))
        files = R1Atomic.legacy(self, im)
        peak.clear(), held.clear()
        a.pics.prepare(a.A, a.pA, im["id"])
        self.assertGreaterEqual(held[0], max(peak))
        self.assertNotEqual(files, a.files())

    def test_space_lost_during_processing(self):
        a = self.a
        im = self.add()
        files = R1Atomic.legacy(self, im)
        real, low = shutil.disk_usage, []
        usage = lambda p: type(real(p))(1 << 40, 0, a.limits.min_free_after_bytes - 1 if low else 1 << 39)  # noqa: E731
        p = mock.patch.object(shutil, "disk_usage", usage)
        p.start()
        self.addCleanup(p.stop)
        self.after(a.pics, "_run", lambda: low.append(1))
        for what in (lambda: self.add(T.flat(rgb=(8, 8, 8))), lambda: a.pics.prepare(a.A, a.pA, im["id"])):
            low.clear()
            with self.assertRaises(media.UploadRejected):
                what()
            self.nothing_left(files)


class R5Impact(Case):
    def test_every_card_that_ever_held_it(self):
        a, im, other = self.a, self.add(), self.add(T.flat(rgb=(1, 1, 1)))
        pl = a.plan(a.A, a.pA, [T.up(im["id"]), T.up(im["id"]), T.up(other["id"])])  # revision 2: cards 0 and 1

        def save(change):
            nonlocal pl
            ct = pl["content"]
            change(ct["storyboard"]["cards"])
            pl = a.plans.save_draft(a.A, a.pA, pl["id"], pl["revision"], pl["deliverables"], ct)
        cards = lambda: {(x["plan"], x["id"], tuple(x["revisions"])) for x in a.pics.deletion(a.A, a.pA, im["id"])["impact"]["cards"]}  # noqa: E731
        c0 = a.pics.deletion(a.A, a.pA, im["id"])["code"]
        save(lambda c: c.pop(0))                                              # 3: card 0 removed
        save(lambda c: c[0].update(image=T.up(other["id"])))                  # 4: card 1 shows another picture
        save(lambda c: c[1].update(image=T.up(im["id"]), caption="now here"))  # 5: card 2
        save(lambda c: c[0].update(caption=f"I typed {im['id']}"))            # 6: a text only
        self.assertEqual(cards(), {(pl["id"], "sb_card000", (2,)), (pl["id"], "sb_card001", (2, 3)), (pl["id"], "sb_card002", (5, 6))})
        d = a.pics.deletion(a.A, a.pA, im["id"])
        self.assertNotEqual(d["code"], c0)
        self.same(lambda: a.pics.delete(a.A, a.pA, im["id"], {"confirm": d["confirm_phrase"], "code": c0}), Conflict, "changed")
        a.pics.delete(a.A, a.pA, im["id"], {"confirm": d["confirm_phrase"], "code": d["code"]})
        self.assertEqual(a.pics.deletion(a.A, a.pA, im["id"])["impact"]["cards"], d["impact"]["cards"])  # the tombstone keeps it


class R6Labels(Case):
    def test_export_names_uploader_creator_and_origin_apart(self):
        a, im = self.a, self.add()
        pl = a.plan(a.A, a.pA, [T.up(im["id"])])
        html = lambda: a.export(a.A, a.pA, pl["id"]).decode()  # noqa: E731
        a.allow(a.A, a.pA, im["id"])
        self.assertNotIn("Founder-uploaded", html())
        self.assertIn("Uploaded by the founder · creator: not stated · origin: not stated", html())
        a.allow(a.A, a.pA, im["id"], creator="M. <Example> (fictional)", origin="third_party", certainty="not_certain")
        self.assertIn("Uploaded by the founder · creator: M. &lt;Example&gt; (fictional) · origin: third-party reference (not certain)", html())
        a.allow(a.A, a.pA, im["id"], share="no")  # what is left out is not described either
        self.assertNotIn("Example", html())


class R7Decision(Case):
    def test_picture_bytes(self):
        a, im = self.a, self.add()
        real = Path.read_bytes

        def late(p):
            d = real(p)
            self.withdraw(im)
            return d
        with mock.patch.object(Path, "read_bytes", late), self.assertRaises(P.Gone):  # stored before the decision
            a.pics.bytes(a.A, a.pA, im["id"])
        a.allow(a.A, a.pA, im["id"], state="active")
        mime, d = a.pics.bytes(a.A, a.pA, im["id"])
        self.withdraw(im)  # stored after the decision: these bytes may still arrive
        self.assertTrue(d)
        with self.assertRaises(P.Gone):
            a.pics.bytes(a.A, a.pA, im["id"])

    def test_export_is_one_decision(self):
        """Two pictures. Whatever is stored before the final comparison starts is refused; during it, the comparison sees one moment."""
        a = self.a
        ims = sorted((self.add(T.flat(rgb=(n, 5, 5))) for n in range(2)), key=lambda i: i["sha256"])
        [a.allow(a.A, a.pA, i["id"]) for i in ims]
        pl = a.plan(a.A, a.pA, [T.up(i["id"]) for i in ims])
        from cw import planning_export as X
        for im in ims:
            self.before(X, "stamp", lambda im=im: a.allow(a.A, a.pA, im["id"], share="no"))
            with self.assertRaisesRegex(Conflict, "nothing was exported"):
                a.export(a.A, a.pA, pl["id"])
            a.allow(a.A, a.pA, im["id"])
        # the second picture changes after the first was compared: one moment means either both old or a refusal, never a mix
        calls, real = [], P.permission

        def spy(c, b, sha):
            out = real(c, b, sha)
            calls.append((sha, out["seq"], c.in_transaction))
            return out
        real_stamp = X.stamp

        def final(c, b, shas):
            calls.clear()
            return real_stamp(c, b, shas)
        with mock.patch.object(X, "stamp", final), mock.patch.object(P, "permission", spy):
            self.assertEqual(len(T.embedded(a.export(a.A, a.pA, pl["id"]))), 2)
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(x[2] for x in calls), "the pictures were not judged in one snapshot")


class R7Routes(unittest.TestCase):
    """Frames and video: every request is decided anew, also the later parts of one video."""

    def test_frames_and_video(self):
        a = T.App().seed()
        self.addCleanup(a.close)
        link = a.reference(a.A, a.pA)
        s = Server(a.root)
        self.addCleanup(s.stop)
        c = Client(s)
        c.login()
        R = f"/api/brands/{a.A}/projects/{a.pA}/assets/{link['asset_id']}"
        gets = [(f"{R}/jobs/{link['job_id']}/frames/f000001.jpg", None), (R + "/video", {"Range": "bytes=0-7"}), (R + "/video", {"Range": "bytes=8-15"})]
        self.assertEqual([c.raw("GET", u, headers=h)[0] for u, h in gets], [200, 206, 206])
        self.assertEqual(c.raw("GET", *gets[1][:1], headers=gets[1][1])[0], 206)
        self.assertEqual(c.call("POST", R + "/source", {"base": 0, "state": "withdrawn"})[0], 201)
        self.assertEqual([c.raw("GET", u, headers=h)[0] for u, h in gets], [410, 410, 410])


if __name__ == "__main__":
    unittest.main(verbosity=2)

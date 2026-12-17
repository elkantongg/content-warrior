"""W1c acceptance tests (criteria: docs/W1C_ACCEPTANCE.md, fixed before implementation) against the
real server process. Brands are FICTIONAL; media is SYNTHETIC (exp 005 fixtures and files generated
here with ffmpeg). Fixture-based verification only.
"""
import copy
import json
import os
import random
import re
import shutil
import signal
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN, HALDEN_BRIEF, HALDEN_PROJECTS, NORTHBOUND  # noqa: E402
from harness import REPO, Client, Server  # noqa: E402
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from test_w1b import MEDIA, T1, T3, Base, ff  # noqa: E402

T2 = MEDIA / "t2_hard_25.mp4"


def dbdump(d):
    c = sqlite3.connect(f"file:{d}/cw.sqlite3?mode=ro", uri=True)
    try:
        return "\n".join(c.iterdump())
    finally:
        c.close()


def files(d):
    """Every path under the workspace with its size (DB/WAL excluded: SQLite may checkpoint)."""
    out = {}
    for p in sorted(Path(d).rglob("*")):
        rel = str(p.relative_to(d))
        if rel.startswith("cw.sqlite3"):
            continue
        out[rel] = p.stat().st_size if p.is_file() else -1
    return out


def dir_bytes(p):
    return sum(os.lstat(os.path.join(dp, f)).st_size for dp, _, fs in os.walk(p) for f in fs)


def launch(d, port, timeout=10):
    """A second `python3 -m cw` that is expected to refuse; returns (exit code, stderr)."""
    r = subprocess.run([sys.executable, "-m", "cw", "--data-dir", str(d), "--port", str(port)], cwd=REPO,
                       capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stderr + r.stdout


def tail_corrupt(src, dst):
    """Synthetic: valid structure and first second; the last 15 % of mdat overwritten with noise."""
    data = bytearray(Path(src).read_bytes())
    pos = 0
    while pos < len(data):
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if kind == b"mdat":
            a, b = pos + 8, pos + size
        pos += size
    rnd = random.Random(7)
    for i in range(a + int((b - a) * 0.85), b):
        data[i] = rnd.randrange(256)
    Path(dst).write_bytes(bytes(data))


def link(asset, job, ref):
    return {"asset_id": asset, "job_id": job, "ref": ref}


def js_hex(rgb):
    import math
    return "#" + "".join(f"{max(0, min(255, math.floor(float(x) + 0.5))):02X}" for x in rgb)


class Seeded(Base):
    """One server with fictional brands A/B, a brief, and analysed synthetic references."""

    @classmethod
    def seed(cls):
        cls.tmp = tempfile.mkdtemp(prefix="cw-w1c-")
        cls.server = Server(cls.tmp)
        cls.c = Client(cls.server)
        cls.c.login()
        c = cls.c
        cls.A = c.call("POST", "/api/brands", HALDEN)[1]["id"]
        cls.B = c.call("POST", "/api/brands", NORTHBOUND)[1]["id"]
        cls.pA = c.call("POST", f"/api/brands/{cls.A}/projects", HALDEN_PROJECTS[0])[1]["id"]
        cls.pA2 = c.call("POST", f"/api/brands/{cls.A}/projects", HALDEN_PROJECTS[1])[1]["id"]
        cls.pB = c.call("POST", f"/api/brands/{cls.B}/projects", {"name": "Winter commuting (fictional)"})[1]["id"]
        c.call("POST", f"/api/brands/{cls.A}/projects/{cls.pA}/briefs", {**HALDEN_BRIEF, "base_version": 0})
        cls.ref = {}
        for key, (b, p, f) in {"A": (cls.A, cls.pA, T2), "A2": (cls.A, cls.pA2, T3), "B": (cls.B, cls.pB, T3)}.items():
            st, r = cls.upload(c, b, p, f)
            assert st == 201, r
            j = cls.wait_job(c, b, p, r["job"]["id"])
            assert j["state"] == "completed", j
            view = c.call("GET", f"/api/brands/{b}/projects/{p}/assets/{r['asset']['id']}")[1]
            cls.ref[key] = {"asset": r["asset"]["id"], "job": j["id"], "view": view,
                            "shots": [e for e in view["analysis"]["evidence"] if e["type"] == "shot"]}

    def cbase(self, b=None, p=None):
        return f"/api/brands/{b or self.A}/projects/{p or self.pA}/consultation"


class W1cConsultation(unittest.TestCase, Seeded):
    @classmethod
    def setUpClass(cls):
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, *a, **k):
        return self.c.call(*a, **k)

    def brand_state(self, b):
        return self.call("GET", f"/api/brands/{b}")[1], self.call("GET", f"/api/brands/{b}/revisions")[1]

    def rejected(self, method, path, body, status):
        before = dbdump(self.tmp)
        st, r = self.call(method, path, body)
        self.assertEqual(st, status, (path, r))
        self.assertEqual(dbdump(self.tmp), before, f"{method} {path} changed the database")
        return r

    # ---------- K8, K9, K11 ----------

    def rejected_approval(self, path, body, status):  # F4-D.4 I5d: preview first, as the UI; refused and nothing written
        before = dbdump(self.tmp)
        st, r = approve_via_preview(self.call, path, body)
        self.assertEqual(st, status, (path, r))
        self.assertEqual(dbdump(self.tmp), before, f"approval {path} changed the database")
        return r
    def test_k08_k09_k11_lifecycle_lock_supersede_and_no_brand_change(self):
        A, pA, R = self.A, self.pA, self.ref["A"]
        brand_before = self.brand_state(A)
        st, d = self.call("POST", self.cbase() + "/directions", {"from": "brand_records"})
        self.assertEqual(st, 201, d)
        # starting values copied from founder records, and say so
        self.assertEqual(d["choices"]["typography"]["headline"]["family"], "Iowan Old Style")
        self.assertEqual(d["choices"]["typography"]["body"]["family"], "Helvetica Neue")
        self.assertEqual((d["choices"]["colour"]["background"], d["choices"]["colour"]["text"], d["choices"]["colour"]["accent"]),
                         ("#E9E4DA", "#1E1D1B", "#8A3B22"))
        self.assertEqual(d["choices"]["typography"]["headline_text"], HALDEN_BRIEF["key_message"])
        self.assertIsNone(d["choices"]["rhythm"]["target_median_s"])  # no invented target
        self.rejected("POST", self.cbase() + "/directions", {"from": "brand_records"}, 409)  # one draft per project
        ch = copy.deepcopy(d["choices"])
        s3 = R["shots"][2]
        frame = next(e for e in R["view"]["analysis"]["evidence"] if e["type"] == "frame_image" and e["value"]["frame"] == s3["value"]["representative_frame"])
        pacing = next(e for e in R["view"]["analysis"]["evidence"] if e["type"] == "pacing")
        ch["typography"]["headline"].update(family="Futura", weight=700, size_px=64, tracking_em=0.05, leading=1.0, case="upper", source="founder")
        ch["colour"]["accent"] = js_hex(s3["value"]["mean_rgb"])
        ch["colour"]["sources"]["accent"] = {"kind": "reference", "label": "Shot 3 mean colour", "link": link(R["asset"], R["job"], s3["ref"])}
        ch["colour"]["alternatives"] = [{"name": "Winter shore (founder)", "colours": ["#2E3B44", "#D8D2C4"]}]
        ch["composition"].update(aspect="9:16", layout="left", scale=1.4, focus_x=30, focus_y=60, grid=False, frame=link(R["asset"], R["job"], frame["ref"]))
        ch["rhythm"] = {"target_median_s": 2.5, "pattern": "accelerating", "reference": link(R["asset"], R["job"], pacing["ref"])}
        ch["transitions"] = {"preferred": ["dissolve", "hard_cut"], "avoid": ["wipe"], "duration_s": 0.8}
        ch["atmosphere"] = {"words": ["unhurried", "tactile"], "note": "Morning light (fictional).", "frames": [link(R["asset"], R["job"], frame["ref"])]}
        st, d2 = self.call("PUT", f"{self.cbase()}/directions/{d['id']}", {"revision": 1, "choices": ch, "note": "First pass (fictional).",
                                                                          "evidence_links": [link(R["asset"], R["job"], R["shots"][0]["ref"])]})
        self.assertEqual(st, 200, d2)
        self.assertEqual(d2["revision"], 2)
        self.assertEqual(d2["choices"], ch)
        refs = {l["ref"] for l in d2["evidence_links"]}
        self.assertEqual(refs, {frame["ref"], pacing["ref"], s3["ref"], R["shots"][0]["ref"]})  # every link it relies on
        # K8: identical after a restart
        snap = self.call("GET", self.cbase())[1]
        self.assertEqual(self.server.stop(), 0)
        type(self).server = Server(self.tmp)
        cookie, csrf = self.c.cookie, self.c.csrf
        type(self).c = Client(self.server)
        self.c.cookie, self.c.csrf = cookie, csrf
        self.assertEqual(self.call("GET", self.cbase())[1], snap)
        # K9: approve; then locked in the API and in the database
        self.rejected_approval(f"{self.cbase()}/directions/{d['id']}/approve", {"revision": 1}, 409)  # stale
        st, ap = approve_via_preview(self.call, f"{self.cbase()}/directions/{d['id']}/approve", {"revision": 2})
        self.assertEqual((st, ap["status"]), (200, "approved"))
        self.rejected("PUT", f"{self.cbase()}/directions/{d['id']}", {"revision": 2, "choices": ch}, 409)
        self.rejected("POST", f"{self.cbase()}/directions/{d['id']}/discard", {"revision": 2}, 409)
        con = sqlite3.connect(f"{self.tmp}/cw.sqlite3")
        for sql in ("UPDATE directions SET choices='{}' WHERE id=?", "UPDATE directions SET status='draft' WHERE id=?",
                    "DELETE FROM directions WHERE id=?"):
            with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                con.execute(sql, (d["id"],))
        con.close()
        self.rejected("POST", self.cbase() + "/directions", {"from": "brand_records"}, 409)  # must supersede explicitly
        st, d3 = self.call("POST", self.cbase() + "/directions", {"from": "approved"})
        self.assertEqual((st, d3["supersedes"], d3["choices"]), (201, d["id"], ch))
        ch3 = copy.deepcopy(ch)
        ch3["rhythm"]["target_median_s"] = 1.2
        d3 = self.call("PUT", f"{self.cbase()}/directions/{d3['id']}", {"revision": 1, "choices": ch3})[1]
        st, ap3 = approve_via_preview(self.call, f"{self.cbase()}/directions/{d3['id']}/approve", {"revision": d3["revision"]})
        self.assertEqual(st, 200, ap3)
        dirs = {x["id"]: x for x in self.call("GET", self.cbase())[1]["directions"]}
        self.assertEqual(dirs[d["id"]]["status"], "superseded")
        self.assertEqual(dirs[d["id"]]["superseded_by"], d3["id"])
        self.assertEqual(dirs[d["id"]]["choices"], ch)  # content unchanged by superseding
        revs = [r["action"] for r in self.call("GET", f"{self.cbase()}/directions/{d['id']}/revisions")[1]["revisions"]]
        self.assertEqual(revs, ["superseded", "approved", "saved", "created"])
        # K11: none of this touched the brand
        self.assertEqual(self.brand_state(A), brand_before)
        type(self).approved_id = d3["id"]

    # ---------- K10 ----------
    def test_k10_stale_cross_brand_and_foreign_evidence_rejected(self):
        A2, R, RB = self.pA2, self.ref["A2"], self.ref["B"]
        d = self.call("POST", self.cbase(p=A2) + "/directions", {"from": "brand_records"})[1]
        ch = d["choices"]
        base = self.cbase(p=A2)
        self.rejected("PUT", f"{base}/directions/{d['id']}", {"revision": 7, "choices": ch}, 409)
        # brand A's direction under brand B, and under another project of A
        for b, p in ((self.B, self.pB), (self.B, A2), (self.A, self.pA)):
            self.rejected("PUT", f"/api/brands/{b}/projects/{p}/consultation/directions/{d['id']}", {"revision": 1, "choices": ch}, 404)
            self.rejected_approval(f"/api/brands/{b}/projects/{p}/consultation/directions/{d['id']}/approve", {"revision": 1}, 404)
            self.assertEqual(self.call("GET", f"/api/brands/{b}/projects/{p}/consultation/directions/{d['id']}/revisions")[0], 404)
        # evidence of brand B (and of another project of A) cannot be linked
        for foreign in (link(RB["asset"], RB["job"], RB["shots"][0]["ref"]), link(self.ref["A"]["asset"], self.ref["A"]["job"], self.ref["A"]["shots"][0]["ref"])):
            self.rejected("PUT", f"{base}/directions/{d['id']}", {"revision": 1, "choices": ch, "evidence_links": [foreign]}, 404)
        # a reference colour must equal the measured colour it cites
        bad = copy.deepcopy(ch)
        bad["colour"]["accent"] = "#123456"
        bad["colour"]["sources"]["accent"] = {"kind": "reference", "label": "x", "link": link(R["asset"], R["job"], R["shots"][0]["ref"])}
        self.rejected("PUT", f"{base}/directions/{d['id']}", {"revision": 1, "choices": bad}, 400)
        # schema: unknown fields, unsafe font names, out-of-range values
        for mutate in (lambda x: x.update(extra=1), lambda x: x["typography"]["headline"].update(family='Futura"; x'),
                       lambda x: x["composition"].update(scale=9), lambda x: x["transitions"].update(preferred=["dissolve", "dissolve"]),
                       lambda x: x["transitions"].update(preferred=["morph"]), lambda x: x["rhythm"].update(target_median_s=0)):
            bad = copy.deepcopy(ch)
            mutate(bad)
            self.rejected("PUT", f"{base}/directions/{d['id']}", {"revision": 1, "choices": bad}, 400)
        # annotations: cross-brand asset, other brand's job, cross-brand list
        self.rejected("POST", f"/api/brands/{self.B}/projects/{self.pB}/assets/{R['asset']}/annotations",
                      {"job_id": R["job"], "t_s": 0.1, "kind": "note", "text": "x"}, 404)
        self.rejected("POST", f"/api/brands/{self.A}/projects/{A2}/assets/{R['asset']}/annotations",
                      {"job_id": RB["job"], "t_s": 0.1, "kind": "note", "text": "x"}, 404)
        self.assertEqual(self.call("GET", f"/api/brands/{self.B}/projects/{self.pB}/assets/{R['asset']}/annotations")[0], 404)
        self.call("POST", f"{base}/directions/{d['id']}/discard", {"revision": 1})

    # ---------- K7 ----------
    def test_k07_annotations_saved_ordered_and_bounded(self):
        R, A, pA = self.ref["A"], self.A, self.pA
        url = f"/api/brands/{A}/projects/{pA}/assets/{R['asset']}/annotations"
        s1, s4 = R["shots"][0], R["shots"][3]
        st, a2 = self.call("POST", url, {"job_id": R["job"], "shot_ref": s4["ref"], "t_s": round(s4["t_start"] + 0.1, 3), "kind": "avoid", "text": "Too abrupt (fictional)."})
        self.assertEqual(st, 201, a2)
        st, a1 = self.call("POST", url, {"job_id": R["job"], "shot_ref": s1["ref"], "t_s": 0.2, "kind": "keep", "text": "Opening hold (fictional)."})
        self.assertEqual(st, 201, a1)
        self.assertEqual((a1["source"], a1["kind"]), ("founder", "keep"))
        got = self.call("GET", url)[1]["annotations"]
        mine = [a for a in got if a["id"] in (a1["id"], a2["id"])]
        self.assertEqual([a["id"] for a in mine], [a1["id"], a2["id"]])  # timestamp order
        self.rejected("POST", url, {"job_id": R["job"], "shot_ref": s1["ref"], "t_s": s4["t_start"], "kind": "note", "text": "x"}, 400)  # outside shot
        self.rejected("POST", url, {"job_id": R["job"], "t_s": 999, "kind": "note", "text": "x"}, 400)  # after the end
        self.rejected("POST", url, {"job_id": R["job"], "t_s": 1, "kind": "love", "text": "x"}, 400)
        self.rejected("POST", url, {"job_id": R["job"], "t_s": 1, "kind": "note", "text": "  "}, 400)
        st, r = self.call("POST", f"{url}/{a2['id']}/retract", {})
        self.assertEqual(st, 200)
        self.assertIsNotNone(r["retracted_at"])
        self.rejected("POST", f"{url}/{a2['id']}/retract", {}, 409)
        con = sqlite3.connect(f"{self.tmp}/cw.sqlite3")
        with self.assertRaises(sqlite3.DatabaseError):
            con.execute("UPDATE annotations SET text='changed' WHERE id=?", (a1["id"],))
        with self.assertRaises(sqlite3.DatabaseError):
            con.execute("DELETE FROM annotations WHERE id=?", (a1["id"],))
        con.close()

    # ---------- K12 ----------
    def test_k12_promotion_needs_approved_direction_confirmation_and_current_version(self):
        if not getattr(self, "approved_id", None):
            self.test_k08_k09_k11_lifecycle_lock_supersede_and_no_brand_change()
        A, did = self.A, self.approved_id
        url = self.cbase() + "/promote"
        brand, revs = self.brand_state(A)
        v = brand["version"]
        self.rejected("POST", url, {"direction_id": did, "item": "typography", "brand_version": v}, 400)  # no confirmation
        self.rejected("POST", url, {"direction_id": did, "item": "typography", "brand_version": v, "confirm": "yes"}, 400)
        self.rejected("POST", url, {"direction_id": did, "item": "typography", "brand_version": v - 1 if v > 1 else v + 5,
                                    "confirm": "promote-to-brand"}, 409)  # stale brand version
        draft = self.call("POST", self.cbase(p=self.pA2) + "/directions", {"from": "brand_records"})[1]
        self.rejected("POST", self.cbase(p=self.pA2) + "/promote", {"direction_id": draft["id"], "item": "typography", "brand_version": v,
                                                                   "confirm": "promote-to-brand"}, 409)  # not approved
        self.rejected("POST", f"/api/brands/{self.B}/projects/{self.pB}/consultation/promote",
                      {"direction_id": did, "item": "typography", "brand_version": v, "confirm": "promote-to-brand"}, 404)  # cross-brand
        st, r = self.call("POST", url, {"direction_id": did, "item": "typography", "brand_version": v, "confirm": "promote-to-brand"})
        self.assertEqual(st, 200, r)
        self.assertEqual(r["changed_fields"], ["typography"])
        after, revs2 = self.brand_state(A)
        self.assertEqual(after["version"], v + 1)
        self.assertEqual(after["typography"][0], {"role": "Headline", "family": "Futura", "notes": after["typography"][0]["notes"]})
        for k in brand:  # only the promoted field (and version bookkeeping) changed
            if k not in ("typography", "version", "updated_at"):
                self.assertEqual(after[k], brand[k], k)
        self.assertEqual(len(revs2["revisions"]), len(revs["revisions"]) + 1)
        self.assertEqual(revs2["revisions"][0]["previous_values"], {"typography": brand["typography"]})
        dec = r["decision"]
        self.assertEqual(dec["status"], "approved")
        self.assertIn(did, dec["rationale"])
        self.rejected("POST", url, {"direction_id": did, "item": "typography", "brand_version": v + 1, "confirm": "promote-to-brand"}, 409)  # no-op
        hist = self.call("GET", f"{self.cbase()}/directions/{did}/revisions")[1]["revisions"]
        self.assertEqual(hist[0]["action"], "promoted")
        self.call("POST", f"{self.cbase(p=self.pA2)}/directions/{draft['id']}/discard", {"revision": 1})

    def test_r3_integrity_states_are_separate(self):
        R = self.ref["A"]
        integ = R["view"]["integrity"]
        self.assertEqual(integ["ingest"]["state"], "validated")
        self.assertIn("decode of the last second", integ["ingest"]["checks"])
        self.assertIn("does not prove that every frame decodes", integ["ingest"]["scope"])
        self.assertEqual(integ["full_decode"]["state"], "verified")
        self.assertEqual(integ["full_decode"]["frames_decoded"], R["view"]["analysis"]["summary"]["frame_count"])

    def test_z_no_server_errors_logged(self):
        self.assertEqual(self.server.stop(), 0)
        log = getattr(self.server, "tail", "")
        type(self).server = Server(self.tmp)
        self.assertNotIn("Traceback", log)


class W1cReliability(unittest.TestCase, Base):
    @classmethod
    def setUpClass(cls):
        cls.mdir = Path(tempfile.mkdtemp(prefix="cw-w1c-media-"))
        cls.long = cls.mdir / "synthetic_long_60s.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=60", "-c:v", "libx264", "-preset", "ultrafast", cls.long)
        cls.tail = cls.mdir / "synthetic_tail_corrupt.mp4"
        clean = cls.mdir / "clean.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=size=640x360:rate=25:duration=6", "-c:v", "libx264", "-preset", "ultrafast", "-g", "25", clean)
        tail_corrupt(clean, cls.tail)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.mdir, ignore_errors=True)

    def brand_project(self, c):
        b = c.call("POST", "/api/brands", {"name": "Reliability (fictional)"})[1]["id"]
        return b, c.call("POST", f"/api/brands/{b}/projects", {"name": "P (fictional)"})[1]["id"]

    def test_r1_busy_port_start_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as other:
            s = Server(d)
            c = Client(s)
            c.login()
            b, p = self.brand_project(c)
            st, r = self.upload(c, b, p, self.long)
            self.wait_processing(c, b, p, r["job"]["id"])
            s.stop(signal.SIGKILL)  # our own server: leaves a 'processing' job and a partial job folder
            time.sleep(1.0)
            self.assertTrue(any(k.startswith("partial/jobs/jb_") for k in files(d)), files(d))
            before_db, before_files = dbdump(d), files(d)
            blocker = Server(other)  # holds a port
            try:
                code, err = launch(d, blocker.port)
                self.assertEqual(code, 2, err)
                self.assertIn("nothing was stopped or changed", err)
                self.assertEqual(dbdump(d), before_db)
                after = files(d)
                after.pop("workspace.lock", None), before_files.pop("workspace.lock", None)
                self.assertEqual(after, before_files)
            finally:
                blocker.stop()
            s = Server(d)  # a normal start then does recover (the state really was pending)
            try:
                self.assertIn("marked failed (interrupted)", "".join(s.lines))
            finally:
                s.stop()

    def test_r2_second_instance_cannot_touch_a_running_workspace(self):
        with tempfile.TemporaryDirectory() as d:
            s = Server(d)
            try:
                c = Client(s)
                c.login()
                b, p = self.brand_project(c)
                st, r = self.upload(c, b, p, self.long)
                jid = r["job"]["id"]
                self.wait_processing(c, b, p, jid)
                code_url = re.search(r"(http://\S+)", subprocess.run([sys.executable, "-m", "cw", "--new-link", "--data-dir", d], cwd=REPO,
                                                                     capture_output=True, text=True).stdout).group(1)
                server_json = (Path(d) / "server.json").read_text()
                for port in (0, s.port):  # different port and the same port
                    code, err = launch(d, port)
                    self.assertEqual(code, 3, err)
                    self.assertIn(f"pid {s.pid}", err)
                    self.assertIn("Nothing was changed", err)
                    self.assertTrue((Path(d) / "partial" / "jobs" / jid).is_dir(), "partial job folder was removed")
                    self.assertEqual(c.call("GET", f"/api/brands/{b}/projects/{p}/jobs/{jid}")[1]["state"], "processing")
                self.assertEqual((Path(d) / "server.json").read_text(), server_json)
                self.assertEqual(c.call("GET", "/api/session")[0], 200)  # session intact
                c2 = Client(s)
                c2.server.url = code_url
                c2.login()  # the outstanding launch code still redeems (codes were not cleared)
                self.assertEqual(self.wait_job(c, b, p, jid, timeout=180)["state"], "completed")
            finally:
                s.stop()

    def test_r2_simultaneous_starts_and_lock_release_after_sigkill(self):
        with tempfile.TemporaryDirectory() as d:
            procs = [subprocess.Popen([sys.executable, "-m", "cw", "--data-dir", d, "--port", "0"], cwd=REPO,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
            time.sleep(3)
            states = [p.poll() for p in procs]
            try:
                self.assertEqual(sorted(x is None for x in states), [False, True], states)
                loser = procs[states.index(3)] if 3 in states else None
                self.assertIsNotNone(loser, states)
                winner = procs[states.index(None)]
                os.kill(winner.pid, signal.SIGKILL)  # our own process, by exact PID
                winner.wait()
            finally:
                for p in procs:
                    if p.poll() is None:
                        os.kill(p.pid, signal.SIGINT)
                        p.wait(5)
                    p.stdout.close(), p.stderr.close()
            s = Server(d)  # the OS released the lock with the killed process
            s.stop()

    def test_r3_tail_corruption_rejected_at_ingest(self):
        with tempfile.TemporaryDirectory() as d:
            s = Server(d)
            try:
                c = Client(s)
                c.login()
                b, p = self.brand_project(c)
                st, r = self.upload(c, b, p, self.tail)
                self.assertEqual(st, 422, r)
                self.assertIn("last second", r["error"])
                self.assertEqual(Base.leftovers(d), ["partial/jobs", "partial/uploads"])
                self.assertEqual([x for x in (Path(d) / "media").iterdir()], [])
            finally:
                s.stop()

    def test_r5_r6_quota_counts_analysis_and_storage_is_visible(self):
        with tempfile.TemporaryDirectory() as d:
            quota_mb = 1044  # = 1 GiB job-output cap + 20 MiB: the first job (T2, 17.2 MiB) fits; after it, a second cannot
            s = Server(d, extra=("--max-workspace-mb", str(quota_mb)))
            try:
                c = Client(s)
                c.login()
                b, p = self.brand_project(c)
                st, r = self.upload(c, b, p, T2)
                self.assertEqual(st, 201, r)
                self.assertEqual(self.wait_job(c, b, p, r["job"]["id"])["state"], "completed")
                # W1.5 contract change: per-reference detail is returned only for the named workspace.
                stg = c.call("GET", f"/api/storage?workspace={b}")[1]
                jdir = Path(d) / "analysis" / r["asset"]["id"] / r["job"]["id"]
                self.assertEqual(stg["usage"]["analysis"], dir_bytes(jdir))
                self.assertEqual(stg["usage"]["originals"], T2.stat().st_size)
                self.assertEqual(stg["quota_bytes"], quota_mb << 20)
                self.assertEqual(stg["brands"][0]["projects"][0]["assets"][0]["analysis_bytes"], dir_bytes(jdir))
                self.assertIn("not built", stg["deletion"])
                # an upload that fits next to the originals alone, but not next to originals + analysis
                room = stg["quota_bytes"] - stg["usage"]["originals"]
                declared = room - stg["usage"]["analysis"] + 1
                sock = socket.create_connection(("127.0.0.1", s.port))
                sock.sendall(("POST /api/brands/%s/projects/%s/assets HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nCookie: cw_session=%s\r\n"
                              "Origin: %s\r\nX-CW-CSRF: %s\r\nContent-Type: application/octet-stream\r\nX-CW-Filename: q.mp4\r\n"
                              "X-CW-Authorisation: confirmed\r\nContent-Length: %d\r\n\r\n" % (b, p, s.port, c.cookie, s.origin, c.csrf, declared)).encode())
                sock.settimeout(5)
                resp = b""
                while True:  # W3-C run 1: one recv() could return the headers before the body; the server closes after replying
                    chunk = sock.recv(4096)
                    if not chunk:
                        break
                    resp += chunk
                sock.close()
                self.assertIn(b" 507 ", resp)
                self.assertIn(b"originals + analysis outputs", resp)
                # a job is refused before it starts when its output cap could break the quota
                st, r2 = self.upload(c, b, p, T3)
                self.assertEqual(st, 201, r2)
                j2 = self.wait_job(c, b, p, r2["job"]["id"])
                self.assertEqual(j2["state"], "failed")
                self.assertIn("not started: the workspace storage quota", j2["error"])
            finally:
                s.stop()
            # startup accounting: pre-W1c jobs are measured once; untracked items are reported, never deleted
            con = sqlite3.connect(f"{d}/cw.sqlite3")
            con.execute("DELETE FROM job_storage")
            con.commit()
            con.close()
            orphan = Path(d) / "media" / "as_00000000000000aa"
            orphan.mkdir()
            (orphan / "original.mp4").write_bytes(b"x" * 1234)
            s = Server(d, extra=("--max-workspace-mb", str(quota_mb)))
            try:
                c = Client(s)
                c.login()
                stg2 = c.call("GET", "/api/storage")[1]
                self.assertEqual(stg2["usage"]["analysis"], stg["usage"]["analysis"])
                self.assertEqual((stg2["scan"]["unaccounted_count"], stg2["scan"]["unaccounted_bytes"]), (1, 1234))
                self.assertEqual(stg2["scan"]["unaccounted"][0]["name"], "as_00000000000000aa")
                self.assertTrue((orphan / "original.mp4").exists())
            finally:
                s.stop()


if __name__ == "__main__":
    unittest.main(verbosity=2)

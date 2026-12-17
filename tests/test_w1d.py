"""W1d acceptance tests (criteria: docs/W1D_ACCEPTANCE.md, fixed before implementation) against the
real server process. Brands are FICTIONAL; media is SYNTHETIC (exp 005 fixtures, images generated
here with ffmpeg). Fixture-based verification only.
"""
import copy
import json
import shutil
import sqlite3
import struct
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fictional import HALDEN_BRIEF  # noqa: E402
from harness import Client, Server  # noqa: E402
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from test_w1b import ff  # noqa: E402
from test_w1c import Seeded, dbdump, link  # noqa: E402

FUZZ_VALUES = [None, [], {}, [{}], [[]], "x", True, 1e999, -1]


def png_bytes(w=64, h=36, rgb=(200, 120, 60)):
    """A tiny valid PNG (synthetic, solid colour)."""
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def cs(x):
    return None if x is None else int(round(x * 100))


def py_totals(ct):
    """Independent re-computation of D6 (centiseconds)."""
    def tot(items):
        k = [cs(i["duration_s"]) for i in items if i["duration_s"] is not None]
        return sum(k), len(k), len(items) - len(k)
    sc, sh = ct["script"]["scenes"], ct["shot_list"]["shots"]
    return tot(sc), tot(sh), {s["id"]: tot([x for x in sh if x["scene_id"] == s["id"]]) for s in sc}


def paths(obj, prefix=()):
    """Every nested path in a JSON value (dict keys and list indices)."""
    out = []
    if isinstance(obj, dict):
        for k, val in obj.items():
            out.append(prefix + (k,))
            out += paths(val, prefix + (k,))
    elif isinstance(obj, list):
        for i, val in enumerate(obj):
            out.append(prefix + (i,))
            out += paths(val, prefix + (i,))
    return out


def set_path(obj, path, val):
    o = copy.deepcopy(obj)
    cur = o
    for k in path[:-1]:
        cur = cur[k]
    cur[path[-1]] = val
    return o


class PlanSeed(Seeded):
    @classmethod
    def seed_plans(cls):
        cls.seed()
        c = cls.c
        for b, p in ((cls.A, cls.pA), (cls.B, cls.pB)):
            st, d = c.call("POST", f"/api/brands/{b}/projects/{p}/consultation/directions", {"from": "brand_records"})
            assert st == 201, d
            ch = d["choices"]
            ch["atmosphere"] = {"words": ["unhurried", "tactile"], "note": "Morning light (fictional).", "frames": []}
            ch["rhythm"]["target_median_s"] = 2.5
            st, d = c.call("PUT", f"/api/brands/{b}/projects/{p}/consultation/directions/{d['id']}", {"revision": 1, "choices": ch})
            assert st == 200, d
            st, d = approve_via_preview(c.call, f"/api/brands/{b}/projects/{p}/consultation/directions/{d['id']}/approve", {"revision": 2})
            assert st == 200, d
        cls.ev = {}
        for key in ("A", "A2", "B"):
            e = cls.ref[key]["view"]["analysis"]["evidence"]
            cls.ev[key] = {"frame": next(x for x in e if x["type"] == "frame_image"), "pacing": next(x for x in e if x["type"] == "pacing"),
                           "shot": next(x for x in e if x["type"] == "shot"), "cut": next((x for x in e if x["type"] == "hard_cut"), None)}

    def pbase(self, b=None, p=None):
        return f"/api/brands/{b or self.A}/projects/{p or self.pA}/planning"

    def lnk(self, key, kind):
        return link(self.ref[key]["asset"], self.ref[key]["job"], self.ev[key][kind]["ref"])

    def upload_image(self, b, p, data, auth=True, name="board.png", length=None):
        h = {"Content-Length": str(length)} if length else {}
        h |= {"Origin": self.c.server.origin, "X-CW-CSRF": self.c.csrf, "Content-Type": "application/octet-stream",
             "X-CW-Filename": name}
        if auth:
            h["X-CW-Authorisation"] = "confirmed"
        st, _, out = self.c.raw("POST", f"/api/brands/{b}/projects/{p}/board-images", data, h)
        return st, json.loads(out)


class W1dPlanning(unittest.TestCase, PlanSeed):
    @classmethod
    def setUpClass(cls):
        cls.seed_plans()

    @classmethod
    def tearDownClass(cls):
        cls.server.stop()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, *a, **k):
        return self.c.call(*a, **k)

    def rejected(self, method, path, body, status):
        before = dbdump(self.tmp)
        st, r = self.call(method, path, body)
        self.assertEqual(st, status, (method, path, r))
        self.assertEqual(dbdump(self.tmp), before, f"{method} {path} changed the database")
        return r


    def rejected_approval(self, path, body, status):  # F4-D.4 I5d: preview first, as the UI; refused and nothing written
        before = dbdump(self.tmp)
        st, r = approve_via_preview(self.call, path, body)
        self.assertEqual(st, status, (path, r))
        self.assertEqual(dbdump(self.tmp), before, f"approval {path} changed the database")
        return r
    def full_content(self, base, image_id):
        ct = copy.deepcopy(base)
        ct["treatment"]["fields"]["visual_direction"] = {"text": "Hands, clay and daylight (fictional).", "source": None}
        ct["treatment"]["references"] = [self.lnk("A", "shot"), self.lnk("A", "pacing")]
        ct["script"]["scenes"] = [
            {"id": "sc_open1", "title": "Opening", "voiceover": "Three new glazes.", "on_screen_text": "Spring glazes",
             "visual": "Glaze tests on the wheel.", "duration_s": 4.25, "origin": "founder"},
            {"id": "sc_shore", "title": "Shoreline", "voiceover": "", "on_screen_text": "Named after our coast",
             "visual": "Coast at dawn.", "duration_s": 6.1, "origin": "founder"},
            {"id": "sc_close", "title": "Close", "voiceover": "Pre-order now.", "on_screen_text": "", "visual": "Logo.",
             "duration_s": None, "origin": "founder"}]
        ct["storyboard"]["cards"] = [
            {"id": "sb_ref1", "scene_id": "sc_open1", "caption": "Wheel close-up", "origin": "founder",
             "image": {"kind": "reference", "link": self.lnk("A", "frame")}},
            {"id": "sb_up01", "scene_id": "sc_shore", "caption": "Founder sketch", "origin": "founder",
             "image": {"kind": "upload", "image_id": image_id}},
            {"id": "sb_none", "scene_id": None, "caption": "Logo card", "origin": "founder", "image": {"kind": "none"}}]
        ct["shot_list"]["shots"] = [
            {"id": "sh_a001", "scene_id": "sc_open1", "framing": "Close-up", "movement": "Static (tripod)", "subject": "Hands glazing",
             "duration_s": 2.33, "assets": "Bowl, glaze bucket", "notes": "Window light", "origin": "founder"},
            {"id": "sh_a002", "scene_id": "sc_open1", "framing": "Wide", "movement": "Handheld", "subject": "Studio",
             "duration_s": 1.92, "assets": "", "notes": "", "origin": "founder"},
            {"id": "sh_a003", "scene_id": "sc_shore", "framing": "Extreme wide", "movement": "Pan", "subject": "Shoreline",
             "duration_s": None, "assets": "", "notes": "Weather dependent", "origin": "founder"},
            {"id": "sh_a004", "scene_id": None, "framing": "", "movement": "", "subject": "Pick-up", "duration_s": 0.1,
             "assets": "", "notes": "", "origin": "founder"}]
        ct["schedule"]["tasks"] = [
            {"id": "tk_shoot", "title": "Studio shoot", "date": "2027-03-08", "depends_on": [], "footage": ["sh_a001", "sh_a002"],
             "done": True, "origin": "founder"},
            {"id": "tk_coast", "title": "Coast shoot", "date": "2027-03-05", "depends_on": ["tk_shoot"], "footage": ["sh_a003"],
             "done": False, "origin": "founder"}]
        return ct

    DELIV = [{"key": "treatment"}, {"key": "script"}, {"key": "storyboard"}, {"key": "shot_list"}, {"key": "schedule"},
             {"key": "final_export", "aspect": "9:16", "target_length_s": 30, "notes": "Reel"}]

    # ---------- A: precondition ----------
    def test_a_plan_needs_an_approved_direction(self):
        # W1f contract change (R5, D1 / Scenario B): no mandatory consultation stage. A plan starts without an approved
        # direction and pins "none" for it.
        st, d = self.call("POST", self.pbase(p=self.pA2) + "/plans", {"from": "new"})
        self.assertEqual(st, 201, d)
        self.assertIsNone(d["sources"]["direction"])
        self.assertEqual(self.call("POST", self.pbase(p=self.pA2) + f"/plans/{d['id']}/discard", {"revision": d["revision"]})[0], 200)

    # ---------- B: the whole lifecycle (D2, D4, D6, D7, D8, D9, D10, D11, D12, D16, F1) ----------
    def test_b_lifecycle(self):
        A, pA = self.A, self.pA
        brand0 = self.call("GET", f"/api/brands/{A}")[1]
        ov = self.call("GET", self.pbase())[1]
        st, pl = self.call("POST", self.pbase() + "/plans", {"from": "new"})
        self.assertEqual(st, 201, pl)
        # D4: pins and labelled copies of founder records
        self.assertEqual(pl["sources"]["brand"]["version"], brand0["version"])
        self.assertEqual(pl["sources"]["brief"]["version"], 1)
        self.assertEqual(pl["sources"]["direction"]["id"], ov["direction"]["id"])
        f = pl["content"]["treatment"]["fields"]
        self.assertEqual(f["objective"], {"text": HALDEN_BRIEF["objective"], "source": {"key": "brief.objective", "version": 1}})
        self.assertEqual(f["key_message"]["source"]["key"], "brief.key_message")
        self.assertEqual(f["typography"]["source"]["key"], "direction.typography")
        self.assertIn("Iowan Old Style", f["typography"]["text"])
        self.assertEqual(f["pacing"]["text"].split(";")[0], "Target median shot length 2.5 s")
        self.assertEqual(pl["content"]["script"]["scenes"], [])  # nothing invented
        self.assertEqual(pl["deliverables"], [])
        self.assertEqual(pl["outdated"], [])
        self.rejected("POST", self.pbase() + "/plans", {"from": "new"}, 409)  # one draft

        st, img = self.upload_image(A, pA, png_bytes())
        self.assertEqual(st, 201, img)
        ct = self.full_content(pl["content"], img["id"])
        url = f"{self.pbase()}/plans/{pl['id']}"
        # D16 / label honesty / F1 / D7 / D11: each rejected with the DB unchanged
        bad = set_path(ct, ("script", "scenes", 0, "origin"), "ai")
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 400)
        bad = set_path(ct, ("treatment", "fields", "objective", "text"), "Edited but still labelled")
        self.assertIn("must equal that source", self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 400)["error"])
        bad = set_path(ct, ("treatment", "fields", "audience", "source"), {"key": "brand.audience", "version": 1})
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 400)  # text != brand audience
        bad = set_path(ct, ("storyboard", "cards", 0, "image", "link"), self.lnk("A", "shot"))  # a shot is not a still
        self.assertIn("frame_image", self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 400)["error"])
        bad = set_path(ct, ("treatment", "references", 0), self.lnk("A", "cut") if self.ev["A"]["cut"] else self.lnk("A", "frame"))
        if self.ev["A"]["cut"]:
            self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 400)  # hard_cut not allowed
        bad = set_path(ct, ("storyboard", "cards", 0, "image", "link"), self.lnk("B", "frame"))
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 404)  # other brand's evidence
        bad = set_path(ct, ("treatment", "references", 0), self.lnk("A2", "shot"))
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 404)  # other project's evidence
        st, imgB = self.upload_image(self.B, self.pB, png_bytes(rgb=(1, 2, 3)))
        self.assertEqual(st, 201)
        bad = set_path(ct, ("storyboard", "cards", 1, "image", "image_id"), imgB["id"])
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 404)  # other brand's image
        bad = set_path(ct, ("schedule", "tasks", 0, "depends_on"), ["tk_coast"])
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": bad}, 400)  # cycle
        self.rejected("PUT", url, {"revision": 1, "deliverables": [{"key": "script", "aspect": "16:9"}], "content": ct}, 400)
        # valid save
        st, s1 = self.call("PUT", url, {"revision": 1, "deliverables": list(reversed(self.DELIV)), "content": ct})
        self.assertEqual(st, 200, s1)
        self.assertEqual(s1["revision"], 2)
        self.assertEqual(s1["content"], ct)
        self.assertEqual([d["key"] for d in s1["deliverables"]], [d["key"] for d in self.DELIV])  # catalogue order
        fe = next(d for d in s1["deliverable_status"] if d["key"] == "final_export")
        self.assertEqual((fe["status"], fe["label"]), ("planned", "Planned output · not produced (production is not built)"))
        self.rejected("PUT", url, {"revision": 1, "deliverables": self.DELIV, "content": ct}, 409)  # stale
        # D6: totals equal an independent sum, unestimated counted
        (sct, sce, scu), (sht, she, shu), per = py_totals(ct)
        T = s1["totals"]
        self.assertEqual((T["script"]["total_cs"], T["script"]["estimated"], T["script"]["unestimated"]), (sct, sce, scu))
        self.assertEqual((sct, scu), (1035, 1))
        self.assertEqual((T["shots"]["total_cs"], T["shots"]["unestimated"]), (sht, shu))
        self.assertEqual(sht, 435)
        for sid, (t, e, u) in per.items():
            self.assertEqual((T["per_scene"][sid]["total_cs"], T["per_scene"][sid]["estimated"], T["per_scene"][sid]["unestimated"]), (t, e, u))
        self.assertEqual(s1["rules"], [{"task": "tk_coast", "depends_on": "tk_shoot", "rule": "dated before a task it depends on"}])
        self.assertEqual(T["tasks"], {"total": 2, "done": 1})

        # D8: identical after a restart
        snap = self.call("GET", url)[1]
        self.assertEqual(self.server.stop(), 0)
        type(self).server = Server(self.tmp)
        cookie, csrf = self.c.cookie, self.c.csrf
        type(self).c = Client(self.server)
        self.c.cookie, self.c.csrf = cookie, csrf
        self.assertEqual(self.call("GET", url)[1], snap)

        # D9: approve, then locked in the API and the DB
        self.rejected_approval(url + "/approve", {"revision": 1}, 409)
        st, ap = approve_via_preview(self.call, url + "/approve", {"revision": 2})
        self.assertEqual((st, ap["status"]), (200, "approved"), ap)
        self.rejected("PUT", url, {"revision": 2, "deliverables": self.DELIV, "content": ct}, 409)
        self.rejected("POST", url + "/discard", {"revision": 2}, 409)
        con = sqlite3.connect(f"{self.tmp}/cw.sqlite3")
        for sql in ("UPDATE plans SET content='{}' WHERE id=?", "UPDATE plans SET status='draft' WHERE id=?",
                    "UPDATE plans SET sources='{}' WHERE id=?", "DELETE FROM plans WHERE id=?",
                    "DELETE FROM plan_revisions WHERE plan_id=?", "UPDATE plan_revisions SET content='{}' WHERE plan_id=?"):
            with self.assertRaises(sqlite3.DatabaseError, msg=sql):
                con.execute(sql, (pl["id"],))
        con.close()
        self.rejected("POST", self.pbase() + "/plans", {"from": "new"}, 409)  # must revise explicitly

        # D12: exports contain exactly the saved content
        st, ej = self.call("GET", url + "/export.json")
        self.assertEqual(st, 200)
        self.assertEqual(ej["plan"]["content"], ap["content"])
        self.assertEqual(ej["plan"]["deliverables"], ap["deliverables"])
        self.assertEqual(ej["plan"]["sources"], ap["sources"])
        self.assertEqual(set(ej["evidence"]), {f"{l['asset_id']}/{l['job_id']}/{l['ref']}" for l in
                                               ct["treatment"]["references"] + [ct["storyboard"]["cards"][0]["image"]["link"]]})
        stt, hdr, html = self.c.raw("GET", url + "/export.html")
        html = html.decode()
        self.assertEqual(stt, 200)
        self.assertIn("default-src 'none'", hdr["Content-Security-Policy"])
        self.assertNotIn("<script", html.lower())
        from html import escape
        for sc in ct["script"]["scenes"]:
            for k in ("title", "voiceover", "on_screen_text", "visual"):
                if sc[k]:
                    self.assertIn(escape(sc[k]), html, (sc["id"], k))
        for fld in ct["treatment"]["fields"].values():
            if fld["text"]:
                self.assertIn(escape(fld["text"]), html)
        for shot in ct["shot_list"]["shots"]:
            self.assertIn(f'data-shot="{shot["id"]}"', html)
        self.assertIn("Copied from brief version 1 · objective", html)
        self.assertIn("Planned output · not produced (production is not built)", html)
        self.assertIn("Estimated total 10.35 s (2 scenes estimated, 1 not estimated)", html)
        self.assertIn("Empty placeholder (no image)", html)
        # F4-C.1 contract change (§12.1): unknown permission means neither picture is embedded; after an explicit yes for each, both are
        self.assertEqual((html.count("data:image/"), html.count("data-left-out>")), (0, 2))
        shown = html
        self.assertEqual(self.call("POST", f"/api/brands/{A}/projects/{pA}/board-images/{img['id']}/source", {"base": 1, "share": "yes"})[0], 201)
        self.assertEqual(self.call("POST", f"/api/brands/{A}/projects/{pA}/assets/{self.ref['A']['asset']}/source", {"base": 0, "share": "yes"})[0], 201)
        html = self.c.raw("GET", url + "/export.html")[2].decode()
        self.assertEqual(html.count("data:image/"), 2)  # reference frame + uploaded image embedded
        html += shown
        for word in ("generated", "AI-written", "suggested", "rendered"):
            self.assertNotIn(word, html.replace("Nothing is AI-generated", ""))

        # D10: source changes flag the plan, never change it
        b = self.call("GET", f"/api/brands/{A}")[1]
        st, _ = self.call("PUT", f"/api/brands/{A}", {"version": b["version"], "tone_of_voice": b["tone_of_voice"] + " Updated (fictional)."})
        self.assertEqual(st, 200)
        g = self.call("GET", url)[1]
        self.assertEqual(g["outdated"], [{"source": "brand", "pinned": f"version {b['version']}", "current": f"version {b['version'] + 1}"}])
        self.assertEqual((g["content"], g["sources"], g["revision"], g["status"]), (ap["content"], ap["sources"], 2, "approved"))
        # a revision starts from the approved plan, pinned to the current sources
        st, r2 = self.call("POST", self.pbase() + "/plans", {"from": pl["id"]})
        self.assertEqual(st, 201, r2)
        self.assertEqual((r2["number"], r2["supersedes"], r2["outdated"]), (2, pl["id"], []))
        self.assertEqual(r2["content"], ap["content"])
        url2 = f"{self.pbase()}/plans/{r2['id']}"
        # carried-over copied labels are accepted unchanged
        ct2 = set_path(r2["content"], ("script", "scenes", 2, "duration_s"), 3.0)
        st, s2 = self.call("PUT", url2, {"revision": 1, "deliverables": r2["deliverables"], "content": ct2})
        self.assertEqual(st, 200, s2)
        # a new brief version makes the draft outdated; approval refused until re-pinned
        st, _ = self.call("POST", f"/api/brands/{A}/projects/{pA}/briefs", {**HALDEN_BRIEF, "objective": "Revised objective (fictional).", "base_version": 1})
        self.assertEqual(st, 201)
        g2 = self.call("GET", url2)[1]
        self.assertEqual([o["source"] for o in g2["outdated"]], ["brief"])
        self.assertEqual(g2["content"]["treatment"]["fields"]["objective"]["text"], HALDEN_BRIEF["objective"])  # not rewritten
        self.assertIn("re-pin", self.rejected_approval(url2 + "/approve", {"revision": 2}, 409)["error"])
        st, rp = self.call("POST", url2 + "/repin", {"revision": 2})
        self.assertEqual((st, rp["outdated"], rp["sources"]["brief"]["version"], rp["revision"]), (200, [], 2, 3))
        hist = self.call("GET", url2 + "/revisions")[1]["revisions"]
        self.assertEqual(hist[0]["action"], "repinned")
        self.assertIn("brief version 1 -> version 2", hist[0]["detail"])
        # the old copied objective (brief v1) is kept and still labelled v1: the page flags it field by field
        self.assertEqual(rp["content"]["treatment"]["fields"]["objective"]["source"]["version"], 1)
        st, ap2 = approve_via_preview(self.call, url2 + "/approve", {"revision": 3})
        self.assertEqual((st, ap2["status"]), (200, "approved"), ap2)
        old = self.call("GET", url)[1]
        self.assertEqual((old["status"], old["superseded_by"], old["content"]), ("superseded", r2["id"], ap["content"]))
        # reopen the earlier approved version as the basis of a new draft
        st, r3 = self.call("POST", self.pbase() + "/plans", {"from": pl["id"]})
        self.assertEqual((st, r3["content"], r3["supersedes"]), (201, ap["content"], r2["id"]))
        st, _ = self.call("POST", f"{self.pbase()}/plans/{r3['id']}/discard", {"revision": 1})
        self.assertEqual(st, 200)
        # a new approved direction marks the approved plan outdated
        cb = f"/api/brands/{A}/projects/{pA}/consultation"
        st, nd = self.call("POST", cb + "/directions", {"from": "approved"})
        self.assertEqual(st, 201)
        st, _ = approve_via_preview(self.call, f"{cb}/directions/{nd['id']}/approve", {"revision": 1})
        self.assertEqual(st, 200)
        self.assertEqual([o["source"] for o in self.call("GET", url2)[1]["outdated"]], ["direction"])
        # brand untouched by planning
        self.assertEqual(self.call("GET", f"/api/brands/{A}")[1]["version"], b["version"] + 1)

    # ---------- C: cross-brand and cross-project (D11) ----------
    def test_c_cross_scope_rejected(self):
        st, pB = self.call("POST", self.pbase(self.B, self.pB) + "/plans", {"from": "new"})
        self.assertEqual(st, 201, pB)
        for b, p in ((self.A, self.pB), (self.A, self.pA), (self.B, self.pA), (self.A, self.pA2)):
            for m, suffix, body in (("GET", "", None), ("PUT", "", {"revision": 1, "deliverables": [], "content": pB["content"]}),
                                    ("POST", "/approve", {"revision": 1}), ("GET", "/export.json", None), ("GET", "/revisions", None)):
                self.rejected(m, f"{self.pbase(b, p)}/plans/{pB['id']}{suffix}", body, 404)
        st, img = self.upload_image(self.B, self.pB, png_bytes())
        self.assertEqual(st, 201)
        st, _, _ = self.c.raw("GET", f"/api/brands/{self.A}/projects/{self.pA}/board-images/{img['id']}")
        self.assertEqual(st, 404)
        st, _, data = self.c.raw("GET", f"/api/brands/{self.B}/projects/{self.pB}/board-images/{img['id']}")
        self.assertEqual((st, data), (200, png_bytes()))

    # ---------- D: image upload validation and quota accounting (D15) ----------
    def test_d_image_upload_rules(self):
        before = dbdump(self.tmp)
        self.assertEqual(self.upload_image(self.A, self.pA2, png_bytes(), auth=False)[0], 403)
        self.assertEqual(self.upload_image(self.A, self.pA2, b"GIF89a" + b"\x00" * 40)[0], 400)
        self.assertEqual(self.upload_image(self.A, self.pA2, png_bytes()[:-12])[0], 400)  # truncated
        self.assertEqual(self.upload_image(self.A, self.pA2, b"\x00" * 16, length=5 * 2 ** 20 + 1)[0], 413)  # refused before the body is read
        self.assertEqual(dbdump(self.tmp), before)
        tmp = Path(tempfile.mkdtemp(prefix="cw-w1d-img-"))
        try:
            ff("-f", "lavfi", "-i", "color=c=0x336699:s=320x180", "-frames:v", "1", tmp / "synthetic.jpg")
            st, im = self.upload_image(self.A, self.pA2, (tmp / "synthetic.jpg").read_bytes(), name="synthetic.jpg")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        self.assertEqual((st, im["mime"], im["width"], im["height"]), (201, "image/jpeg", 320, 180))
        usage = self.call("GET", "/api/storage")[1]["usage"]
        self.assertGreaterEqual(usage["board_images"], im["bytes"])
        self.assertEqual(usage["total"], usage["originals"] + usage["analysis"] + usage["board_images"])

    # ---------- F1: consultation evidence must fit its use ----------
    def test_f1_consultation_links_must_fit_their_use(self):
        cb = f"/api/brands/{self.A}/projects/{self.pA2}/consultation"
        st, d = self.call("POST", cb + "/directions", {"from": "brand_records"})
        self.assertEqual(st, 201, d)
        url = f"{cb}/directions/{d['id']}"
        ch = d["choices"]
        for path, val in ((("composition", "frame"), self.lnk("A2", "shot")), (("composition", "frame"), self.lnk("A2", "pacing")),
                          (("rhythm", "reference"), self.lnk("A2", "shot")), (("rhythm", "reference"), self.lnk("A2", "frame")),
                          (("atmosphere", "frames"), [self.lnk("A2", "pacing")])):
            r = self.rejected("PUT", url, {"revision": 1, "choices": set_path(ch, path, val)}, 400)
            self.assertIn("must cite", r["error"])
        good = set_path(set_path(set_path(ch, ("composition", "frame"), self.lnk("A2", "frame")), ("rhythm", "reference"),
                                 self.lnk("A2", "pacing")), ("atmosphere", "frames"), [self.lnk("A2", "frame")])
        st, s = self.call("PUT", url, {"revision": 1, "choices": good})
        self.assertEqual(st, 200, s)
        type(self).f1_direction = (url, s)

    # ---------- F2: malformed nested input never causes a server error ----------
    def test_f2_fuzz_nested_input(self):
        if not hasattr(self, "f1_direction"):
            self.test_f1_consultation_links_must_fit_their_use()
        url, d = self.f1_direction
        body = {"revision": d["revision"], "choices": d["choices"], "note": "", "evidence_links": []}
        ov = self.call("GET", self.pbase(self.B, self.pB))[1]
        draft = next((x for x in ov["plans"] if x["status"] == "draft"), None)
        if not draft:
            draft = self.call("POST", self.pbase(self.B, self.pB) + "/plans", {"from": "new"})[1]
        purl = f"{self.pbase(self.B, self.pB)}/plans/{draft['id']}"
        pcontent = copy.deepcopy(draft["content"])
        pcontent["script"]["scenes"] = [{"id": "sc_fz01", "title": "t", "voiceover": "", "on_screen_text": "", "visual": "",
                                         "duration_s": 1.5, "origin": "founder"}]
        pcontent["storyboard"]["cards"] = [{"id": "sb_fz01", "scene_id": "sc_fz01", "caption": "", "origin": "founder",
                                            "image": {"kind": "reference", "link": self.lnk("B", "frame")}}]
        pcontent["shot_list"]["shots"] = [{"id": "sh_fz01", "scene_id": "sc_fz01", "framing": "", "movement": "", "subject": "",
                                           "duration_s": 1.0, "assets": "", "notes": "", "origin": "founder"}]
        pcontent["schedule"]["tasks"] = [{"id": "tk_fz01", "title": "", "date": "2027-01-01", "depends_on": [], "footage": ["sh_fz01"],
                                          "done": False, "origin": "founder"}]
        pbody = {"revision": draft["revision"], "deliverables": [{"key": "video_project", "aspect": "16:9", "target_length_s": 20, "notes": ""}],
                 "content": pcontent}
        st, ok = self.call("PUT", purl, pbody)
        self.assertEqual(st, 200, ok)
        pbody["revision"] = ok["revision"]
        con = sqlite3.connect(f"file:{self.tmp}/cw.sqlite3?mode=ro", uri=True)
        def history():
            return con.execute("SELECT (SELECT count(*) FROM direction_revisions), (SELECT count(*) FROM plan_revisions),"
                               " (SELECT group_concat(revision) FROM directions), (SELECT group_concat(revision) FROM plans)").fetchone()
        n, bad, accepted = 0, [], []
        for target, b in ((url, body), (purl, pbody)):
            for path in paths(b):
                if path == ("revision",):
                    continue
                for val in FUZZ_VALUES:
                    mutated = set_path(b, path, val)
                    if mutated == b:
                        continue
                    payload = json.dumps(mutated, allow_nan=True).replace("Infinity", "1e999").encode()
                    h0 = history()
                    st, out = self.c.call("PUT", target, raw_body=payload)
                    n += 1
                    if st == 200:  # a valid mutation (e.g. free text replaced by "x") is a legitimate save
                        accepted.append((path, val))
                        b["revision"] = out["revision"]
                    elif st not in (400, 404, 409):
                        bad.append((target[-30:], path, val, st, out))
                    elif history() != h0:
                        bad.append((target[-30:], path, val, st, "rejected but the database changed"))
        con.close()
        self.assertEqual(bad, [], f"{len(bad)} of {n} mutations were not rejected cleanly")
        self.assertGreater(n, 1000)
        type(self).fuzz_accepted = accepted
        print(f"\nF2 fuzz: {n} mutations, {n - len(accepted)} rejected cleanly, {len(accepted)} valid and saved, 0 server errors",
              file=sys.stderr)
        type(self).fuzz_count = n

    def test_z_no_server_errors_logged(self):
        self.assertEqual(self.server.stop(), 0)
        log = getattr(self.server, "tail", "")
        type(self).server = Server(self.tmp)
        cookie, csrf = self.c.cookie, self.c.csrf
        type(self).c = Client(self.server)
        self.c.cookie, self.c.csrf = cookie, csrf
        self.assertNotIn("Traceback", log)


if __name__ == "__main__":
    unittest.main()

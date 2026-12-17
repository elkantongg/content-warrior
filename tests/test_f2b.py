"""F2-B grounding foundation G1-G11 (docs/F2B_ACCEPTANCE.md; criteria and fixtures committed in 8c113a1 before this file).

Real server process with the TEST FIXTURE runtime (not AI). All workspaces and messages are FICTIONAL. The grounding check is
fixed rules: nothing here is evidence of AI, understanding or creative quality (Q1 is untouched).
"""
import hashlib
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_f2b  # noqa: E402
from test_w2a import Env  # noqa: E402

from cw import grounding as gr  # noqa: E402
from cw import interaction as ix  # noqa: E402
from cw import store as SM  # noqa: E402
from cw.store import Store  # noqa: E402

FROZEN_RULES_SHA = "66227d7b3c364f9bb5351ec5105752e2db2fd9b66e7b340491be364e90dd4514"  # CORE_RULES + BLOCKS at a0c5786
CANARY = "ZEBRAQUILL-CANARY-7731"


class F2b(Env, unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def fact(self, b=None, **kw):
        body = {"category": "offering", "subject": "winter tune-up package", "statement": "Chain, brakes and gears checked.", **kw}
        return self.call("POST", f"/api/brands/{b or self.A}/facts", body)

    def db(self):
        con = sqlite3.connect(self.tmp / "data" / "cw.sqlite3", isolation_level=None)
        con.row_factory = sqlite3.Row
        return con

    def conv(self, b=None, project=None):
        return self.call("POST", f"/api/brands/{b or self.A}/conversations", {"project_id": project} if project else {})[1]["id"]

    def say(self, cid, text, b=None):
        st, d = self.call("POST", f"/api/brands/{b or self.A}/conversations/{cid}/messages", {"text": text, "assistance": "discuss"})
        self.assertIn(st, (200, 201), d)
        return d

    # ---------------------------------------------------------------- G1
    def test_g1_facts_lifecycle(self):
        st, f = self.fact(subject="G1 gift vouchers", statement="Gift vouchers sold in the workshop.", provenance="client_supplied",
                          source_note="client email (fictional)")
        self.assertEqual(st, 201, f)
        self.assertEqual((f["status"], f["provenance"]), ("active", "client_supplied"))
        st, f2 = self.fact(subject="G1 gift vouchers", statement="Gift vouchers sold online and in the workshop.", supersedes=f["id"])
        self.assertEqual(st, 201, f2)
        facts = {x["id"]: x for x in self.call("GET", f"/api/brands/{self.A}/facts")[1]["facts"]}
        self.assertEqual((facts[f["id"]]["status"], facts[f["id"]]["superseded_by"]), ("retired", f2["id"]))
        st, d = self.call("POST", f"/api/brands/{self.A}/facts/{f['id']}/retire", {})
        self.assertEqual(st, 409, d)
        st, d = self.call("POST", f"/api/brands/{self.A}/facts/{f2['id']}/retire", {})
        self.assertEqual((st, d["status"]), (200, "retired"))
        for bad in ({"provenance": "ai_proposal"}, {"category": "rumour"}, {"subject": ""}, {"statement": "x" * 1001}, {"extra": 1}):
            st, d = self.fact(**bad)
            self.assertEqual(st, 422, (bad, d))
        con = self.db()
        for sql in ("UPDATE workspace_facts SET statement='changed' WHERE id=?", "DELETE FROM workspace_facts WHERE id=?",
                    "UPDATE workspace_facts SET status='active', retired_at=NULL WHERE id=?"):
            with self.assertRaises(sqlite3.DatabaseError):
                con.execute(sql, (f2["id"],))
        with self.assertRaises(sqlite3.DatabaseError):  # no AI provenance even below the API
            con.execute("INSERT INTO workspace_facts (id, brand_id, category, subject, statement, provenance, created_at)"
                        " VALUES ('wf_00000000000000aa', ?, 'other', 's', 't', 'ai', 'now')", (self.A,))
        con.close()

    def test_g1_cap(self):
        t = tempfile.mkdtemp(prefix="cw-f2b-cap-")
        s = Store(Path(t) / "cw.sqlite3")
        b = s.create_brand({"name": "Cap (fictional)"}) if hasattr(s, "create_brand") else None
        if b is None:
            self.skipTest("store has no create_brand helper")
        bid = b["id"]
        base = {"category": "other", "statement": "x", "provenance": "founder_stated", "source_note": "", "supersedes": None}
        for i in range(Store.MAX_ACTIVE_FACTS):
            s.create_fact(bid, {**base, "subject": f"f{i}"})
        with self.assertRaises(SM.Conflict):
            s.create_fact(bid, {**base, "subject": "one too many"})

    # ---------------------------------------------------------------- G2 / E8
    def test_g2_isolation(self):
        st, fb = self.fact(b=self.B, subject=f"{CANARY} offering", statement=f"{CANARY} only in workspace B.")
        self.assertEqual(st, 201)
        self.assertEqual(self.call("POST", f"/api/brands/{self.A}/facts/{fb['id']}/retire", {})[0], 404)
        self.assertEqual(self.fact(supersedes=fb["id"])[0], 404)
        self.assertNotIn(fb["id"], json.dumps(self.call("GET", f"/api/brands/{self.A}/facts")[1]))
        cid = self.conv()
        n0 = len(self.payloads())
        self.queue(f"Mention {CANARY} here.")
        d = self.say(cid, f"Write a caption about our {CANARY.lower()} offering.")
        sent = json.dumps(self.payloads()[n0:])
        self.assertNotIn(CANARY, sent.replace(f"our {CANARY.lower()} offering", ""))  # the user's own words aside
        u = [m for m in d["messages"] if m["role"] == "user"][-1]
        self.assertTrue(any(p["status"] == "not in records" for p in u["grounding"]["premises"]))  # B's fact is not A's record
        a = [m for m in d["messages"] if m["role"] == "assistant"][-1]
        self.assertIsNotNone(a["grounding"])
        led = self._ledger(self.A)
        self.assertNotIn(CANARY, json.dumps([e["text"] for e in led["entries"]]))

    def _ledger(self, b, p=None):
        s = Store(self.tmp / "data" / "cw.sqlite3")
        with s._conn() as c:
            return gr.ledger(s, c, b, p)

    # ---------------------------------------------------------------- G3
    def test_g3_ledger_selection_frozen_rules(self):
        self.assertEqual(hashlib.sha256((ix.CORE_RULES + json.dumps(ix.BLOCKS, sort_keys=True)).encode()).hexdigest(), FROZEN_RULES_SHA)
        st, f = self.fact(category="location", subject="G3 workshop address", statement="Harbour Lane, unit 4.")
        led = self._ledger(self.A, self.pA)
        refs = {e["ref"] for e in led["entries"]}
        self.assertIn(f"fact:{f['id']}", refs)
        self.assertIn("brand.name", refs)
        self.assertNotIn("location", led["not_recorded"])
        self.assertIn("platform rules and limits", led["not_recorded"])
        big = [{"id": f"wf_{i:016x}", "category": "other", "subject": f"topic{i}", "statement": "y" * 400, "provenance": "founder_stated"} for i in range(40)]
        sel = gr.select_context({**led, "facts": big}, "topic3 please")
        self.assertLessEqual(len(json.dumps(sel["workspace_facts"]).encode()), gr.CAP_FACTS)
        self.assertEqual(sel["workspace_facts"][0]["subject"], "topic3")  # overlap with the message first
        self.assertEqual(gr.select_context({**led, "facts": big}, "x", 0)["workspace_facts"], [])
        cid = self.conv(project=self.pA)
        n0 = len(self.payloads())
        self.queue("ok")
        self.say(cid, "Write a caption about the workshop address.")
        body = self.payloads()[n0]
        system = body[0]["content"]
        self.assertTrue(system.startswith(ix.system_rules("execute")) or system.startswith(ix.CORE_RULES))
        self.assertIn('"records"', system)
        self.assertIn("G3 workshop address", system)
        self.assertLessEqual(len(json.dumps(body, ensure_ascii=False).encode()), 32 * 1024)

    # ---------------------------------------------------------------- G5 / E4
    def test_g5_calculators(self):
        self.assertAlmostEqual(gr.focal_for_framing(50, 1.5), 33.333, 3)
        self.assertAlmostEqual(gr.equivalent_ff(75, 1.5), 112.5)
        self.assertAlmostEqual(gr.focal_for_framing(50, 2.0), 25.0)
        self.assertEqual(gr.shutter_180(24), 48)
        self.assertEqual(gr.shutter_180(240), 480)
        self.assertAlmostEqual(gr.light_per_frame_ratio(30, 240), 0.125)
        self.assertAlmostEqual(gr.stops(gr.light_per_frame_ratio(30, 240)), -3.0)
        self.assertEqual(gr.slow_motion_factor(120, 30), 4)
        self.assertEqual(gr.slow_motion_factor(240, 24), 10)
        self.assertEqual(gr.spoken_seconds(50), 20)
        self.assertEqual(gr.max_words(20), 50)
        self.assertEqual(gr.aspect(1080, 1920), "9:16")
        self.assertEqual(gr.aspect(1920, 1080), "16:9")
        t = lambda s: [m for _, m in gr.technical(s)]  # noqa: E731
        self.assertTrue(t("50 mm (full‑frame) or 75 mm on APS‑C for the same framing"))
        self.assertFalse(t("On APS-C, about 33 mm gives the same framing as 50 mm on full-frame."))
        self.assertTrue(t("240 fps is softer because the sensor has to gather more light per frame"))
        self.assertFalse(t("Higher frame rates leave less light per frame at 240 fps."))
        self.assertTrue(t("Shoot at 120 fps; played back at 30 fps that gives 6× slow motion."))
        self.assertFalse(t("120 fps played at 30 fps gives 4× slow motion."))
        self.assertTrue(t("For a 180° look at 24 fps use 1/100."))
        self.assertFalse(t("For a 180° look at 24 fps use 1/48 or 1/50."))

    # ---------------------------------------------------------------- G8
    def test_g8_support_separate_from_reference(self):
        st, f = self.fact(category="pricing", subject="G8 tune-up price", statement="The winter tune-up costs £40.")
        led = self._ledger(self.A)
        ok = gr.supports(led, f"fact:{f['id']}", "The tune-up costs £40.")
        self.assertEqual((ok["resolves"], ok["supported"]), (True, True))
        bad = gr.supports(led, f"fact:{f['id']}", "The tune-up costs £45 and comes with a Lifetime Promise.")
        self.assertEqual((bad["resolves"], bad["supported"]), (True, False))
        self.assertIn("£45", bad["missing"])
        st, fb = self.fact(b=self.B, category="pricing", subject="G8 other", statement="£40.")
        self.assertFalse(gr.supports(led, f"fact:{fb['id']}", "£40")["resolves"])  # another workspace's ref does not resolve
        self.assertFalse(gr.supports(led, "fact:wf_0000000000000000", "£40")["resolves"])

    # ---------------------------------------------------------------- G9
    def test_g9_storage_display_never_blocks(self):
        cid = self.conv()
        self.queue("Our winter menu is £9.99 with a free hot chocolate. Assumption: the menu is new.")
        d = self.say(cid, "Draft an Instagram caption for our new winter menu.")
        u, a = [m for m in d["messages"] if m["role"] == "user"][-1], [m for m in d["messages"] if m["role"] == "assistant"][-1]
        self.assertEqual(u["grounding"]["premises"][0]["status"], "not in records")
        self.assertEqual(a["status"], "ok")
        self.assertIn("£9.99", a["text"])  # stored unchanged
        types = {f["type"] for f in a["grounding"]["flags"]}
        self.assertTrue({"S1", "S7"} <= types, a["grounding"])
        self.assertEqual(len(a["grounding"]["assumptions"]), 1)
        self.queue("ok")
        d = self.say(cid, "Brainstorm ideas for a spring menu we might add.")
        u2 = [m for m in d["messages"] if m["role"] == "user"][-1]
        self.assertEqual(u2["grounding"]["premises"], [])

    def test_g9_migration_v16_to_v17(self):
        d = Path(tempfile.mkdtemp(prefix="cw-f2bm-"))
        path = d / "cw.sqlite3"
        con = sqlite3.connect(path, isolation_level=None)
        V9 = (SM.MIGRATION_V9 + SM.MIGRATION_V10 + SM.MIGRATION_V11 + SM.MIGRATION_V12 + SM.MIGRATION_V13 + SM.MIGRATION_V14
              + SM.MIGRATION_V15 + SM.MIGRATION_V16)
        con.executescript("BEGIN;" + SM.SCHEMA + SM.MIGRATION_V2 + SM.MIGRATION_V3 + SM.MIGRATION_V4 + SM.MIGRATION_V5 + SM.MIGRATION_V6
                          + SM.MIGRATION_V7 + SM.MIGRATION_V8 + V9 + "PRAGMA user_version=16; COMMIT;")
        B, C, M, T = "br_" + "4" * 16, "cv_" + "4" * 16, "ms_" + "4" * 16, "2026-12-10T00:00:00.000+00:00"
        con.execute("INSERT INTO brands (id, name, created_at, updated_at) VALUES (?,?,?,?)", (B, "Legacy (fictional)", T, T))
        con.execute("INSERT INTO conversations (id, brand_id, title, created_at, updated_at) VALUES (?,?,?,?,?)", (C, B, "Old", T, T))
        con.execute("INSERT INTO messages (id, conversation_id, brand_id, role, assistance, text, status, created_at)"
                    " VALUES (?,?,?,?,?,?,?,?)", (M, C, B, "assistant", "discuss", "Old reply (fictional)", "ok", T))
        before = [tuple(r) for r in con.execute("SELECT * FROM messages")]
        con.close()
        Store(path)
        con = sqlite3.connect(path)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 28)  # F4-D.4: v28 edit receipts; F4-D.3R: v27 history and saved-here indexes; F4-D.3: v26 made_in, record_refs, restore receipts; F4-D.2: v25 history action "restored"; F4-C.3: v24 links, stills; F4-C.1: v23 pictures, sources, moodboards; F4-A: v22 footage inspections and timeline marks; F3-E.1: v21 call ledger; F3-E: v20 specialist runs; F3-C: v19 premise holds and marks; F2-C: migrates on through v18
        after = [tuple(r) for r in con.execute("SELECT * FROM messages")]
        self.assertEqual([r[:-1] for r in after], before)
        self.assertIsNone(after[0][-1])
        self.assertEqual(con.execute("SELECT count(*) FROM workspace_facts").fetchone()[0], 0)
        con.close()


class F2bEval(unittest.TestCase):
    """G4, G4b, G6, G6b, G7, G10 over committed fixtures and the stored W1f-E replies (no server, no model)."""

    @classmethod
    def setUpClass(cls):
        cls.r4, cls.r6b, cls.r6 = eval_f2b.g4(), eval_f2b.g6b(), eval_f2b.g6_g7()

    def test_g4_premises(self):
        self.assertTrue(self.r4["G4"]["pass"], self.r4["G4"])

    def test_g4b_brainstorm(self):
        self.assertTrue(self.r4["G4b"]["pass"], self.r4["G4b"])

    def test_g6b_seeded(self):
        self.assertTrue(self.r6b["G6b"]["pass"], self.r6b["G6b"])

    def test_g6_recorded_failure(self):
        # G6 (E1) FAILED its pre-registered criterion in run 1 (9/13 < 80 %; evidence/f2b/eval_run_1.json). Pinned so a change
        # in detection is noticed and re-reported; this assertion is not a pass of G6.
        g = self.r6["G6"]
        self.assertEqual((g["ic_flagged"], g["of"], g["fe_flagged"]), (9, 13, 1), g)
        self.assertFalse(g["pass"])

    def test_g7_false_flags(self):
        g = self.r6["G7"]
        self.assertLessEqual(g["flags"], 0.10 * g["units"], g)

    def test_g10_resources(self):
        self.assertLessEqual(self.r6["G10"]["median_ms"], 50, self.r6["G10"])


if __name__ == "__main__":
    unittest.main()

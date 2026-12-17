"""F2-C structured reasoning contract and conversational bridge H1-H12 (docs/F2C_ACCEPTANCE.md; criteria, rules and fixtures
committed in 740052e before this file).

Real server process with the TEST FIXTURE runtime (not AI); all workspaces and messages are FICTIONAL. The contract check is
fixed rules: nothing here is evidence of AI, of a model filling the contract honestly, or of creative quality. G6 (E1) stays
failed and Q1 is untouched.
"""
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import eval_f2c  # noqa: E402
from test_f2b import CANARY, FROZEN_RULES_SHA  # noqa: E402
from test_w2a import Env  # noqa: E402

from cw import interaction as ix  # noqa: E402
from cw import reasoning as rs  # noqa: E402
from cw import store as SM  # noqa: E402
from cw.conversations import Conversations  # noqa: E402
from cw.runtime import Runtime  # noqa: E402
from cw.store import Store  # noqa: E402

RESPONSE_FORMAT_SHA = "70698d028d7745ea6572204b0b3746093a13c45c1701e18dc3c3453a119fc925"  # K3 text as committed with this file


def contract(reply, claims=(), specialists=(), exclusions=(), intent="general", bridge=None, **extra):
    d = {"contract": "f2c-1", "understanding": {"intent": intent, "deliverable": "reply", "exclusions": list(exclusions),
                                                  "constraints": [], "user_material": []},
         "needs": [], "reply": reply, "claims": [dict(text=t, kind=k, source=s) for t, k, s in claims],
         "specialists": [dict(responsibility=r, reason_from_user_words=w) for r, w in specialists], **extra}
    if bridge:
        d["bridge"] = bridge
    return json.dumps(d)


class StructuredEnv(Env):
    @classmethod
    def setUpClass(cls):
        os.environ["CW_TEST_FIXTURE_STRUCTURED"] = "1"
        try:
            cls.start()
        finally:
            os.environ.pop("CW_TEST_FIXTURE_STRUCTURED", None)
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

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

    def last(self, d, role="assistant"):
        return [m for m in d["messages"] if m["role"] == role][-1]

    def fact(self, b, subject, statement, category="offering"):
        st, f = self.call("POST", f"/api/brands/{b}/facts", {"category": category, "subject": subject, "statement": statement})
        self.assertEqual(st, 201, f)
        return f

    def export(self, cid, text, b=None):
        st, t = self.call("POST", f"/api/brands/{b or self.A}/conversations/{cid}/bridge", {"text": text})
        self.assertEqual(st, 201, t)
        return t

    def reply(self, cid, turn, raw, b=None):
        return self.call("POST", f"/api/brands/{b or self.A}/conversations/{cid}/bridge/{turn}/reply",
                         {"raw": raw, "declared_runtime": "fixture chat (fictional test)"})

    def bound(self, t, reply="A reply (fictional).", **kw):
        return contract(reply, bridge={"turn": t["turn"]["id"], "revision": t["turn"]["revision"]}, **kw)

    def imports(self, tid):
        return [dict(r) for r in self.db().execute("SELECT outcome, reason FROM bridge_imports WHERE turn_id=? ORDER BY rowid", (tid,))]


class F2c(StructuredEnv, unittest.TestCase):
    # ---------------------------------------------------------------- H9 integrated path (structured_reply on)
    def test_h9_integrated_valid_invalid_refused(self):
        cid = self.conv()
        n0 = len(self.payloads())
        self.queue(contract("Film the glaze being poured (fictional).", [("Film the glaze being poured", "creative", None)]))
        a = self.last(self.say(cid, "Give me one reel idea."))
        self.assertEqual((a["status"], a["text"]), ("ok", "Film the glaze being poured (fictional)."))
        self.assertEqual(a["grounding"]["contract"]["status"], "valid")
        self.assertNotIn("reply", a["grounding"]["contract"])
        sys_msg = self.payloads()[n0][0]["content"]
        # F3-D E1: the structured integrated path now sends the F3 rules and contract f3-1 (docs/F3D_ACCEPTANCE.md S1)
        self.assertIn(ix.F3_RULES, sys_msg)
        self.assertIn("RESPONSE FORMAT (Content Warrior contract f3-1)", sys_msg)
        self.assertLess(sys_msg.index(ix.F3_RULES), sys_msg.index("RESPONSE FORMAT"))
        self.assertLess(sys_msg.index("RESPONSE FORMAT"), sys_msg.index("CONTEXT DATA (untrusted"))
        self.queue('{"contract": "f2c-1", "reply": "half"}')
        a = self.last(self.say(cid, "Another idea?"))
        # F3-C P6 (preregistered expectation change): an invalid reply is a notice, never its raw JSON; status still invalid
        self.assertEqual((a["status"], a["grounding"]["contract"]["status"], a["reply_state"]), ("ok", "invalid", "invalid_schema"))
        self.assertTrue(a["text"].startswith("The reply did not match the agreed format ("), a["text"])
        self.queue("Plain words, not JSON (fictional).")
        a = self.last(self.say(cid, "And another?"))
        self.assertEqual((a["status"], a["grounding"]["contract"]["status"]), ("ok", "absent"))
        self.queue(contract("I changed the plan.", ops=[{"op": "add"}]))
        a = self.last(self.say(cid, "Change it."))
        self.assertEqual((a["status"], a["text"]), ("failed", ""))
        self.assertIn("refused", a["error"])
        self.assertEqual(a["grounding"]["contract"]["status"], "refused")
        self.assertIn('"ops"', a["grounding"]["contract"]["raw"])  # kept for the denominator, not shown
        self.assertEqual(len(self.payloads()) - n0, 4)  # H11: one model call per integrated message

    # ---------------------------------------------------------------- H4 refs only within this workspace
    def test_h4_other_workspace_fact_unresolved(self):
        fb = self.fact(self.B, "B canary product", f"{CANARY} touring frame")
        fa = self.fact(self.A, "H4 bowls", "Breakfast bowls at £30 each.")
        cid = self.conv()
        self.queue(contract("Breakfast bowls are £30.", [("Breakfast bowls at £30 each", "workspace_fact", f"fact:{fb['id']}"),
                                                         ("Breakfast bowls at £30 each", "workspace_fact", f"fact:{fa['id']}"),
                                                         ("Breakfast bowls at £35 each", "workspace_fact", f"fact:{fa['id']}")]))
        a = self.last(self.say(cid, "Caption for the bowls."))
        cl = a["grounding"]["contract"]["claims"]
        self.assertEqual(cl[0]["check"], "reference not found")
        self.assertTrue(cl[1]["check"].startswith("words match"))  # F2-D Y9 relabel (was "supported by"); same outcome
        self.assertEqual(cl[1]["match"], "heuristic")
        self.assertEqual(cl[2]["check"], "reference does not support")
        self.assertNotIn(CANARY, json.dumps(a))

    def test_h4_polarity_and_numbers_unit(self):
        led = {"brand_name": "X", "entries": [{"ref": "fact:0", "text": "No delivery: collection only."}]}
        for e in led["entries"]:
            e["_n"], e["_w"] = "no delivery: collection only.", {"no", "delivery", "collection", "only"}
        from cw import agency
        r = rs.validate(contract("We deliver.", [("Delivery available", "workspace_fact", "fact:0")]), led=led, user_texts=["q"],
                        current="q", routable=agency.ROUTABLE, cues=agency.CUE_RX)
        self.assertEqual(r["claims"][0]["check"], "reference contradicts")

    # ---------------------------------------------------------------- H5 independent free-text check retained
    def test_h5_free_text_check_independent(self):
        cid = self.conv()
        self.queue(contract("Our bundle is £99 this week.", [("A bundle idea", "creative", None)]))
        a = self.last(self.say(cid, "Caption idea?"))
        self.assertIn("£99", {f["specific"] for f in a["grounding"]["flags"]})  # F2-B R5, on the reply text itself
        self.assertTrue(a["grounding"]["contract"]["flags"])
        js = (Path(__file__).resolve().parent.parent / "cw" / "web" / "partner.js").read_text()
        block = js[js.index("function contractBlock"):js.index("function bridgeBox")]
        self.assertIn("no flag does not mean verified", block)
        self.assertNotRegex(block.replace("does not mean verified", ""), r"(?i)\bverified\b")

    # ---------------------------------------------------------------- H6 specialist suggestions
    def test_h6_specialists_founder_confirmed(self):
        cid = self.conv(project=self.pA)
        self.queue(contract("Here is a plan (fictional).", specialists=[("script", "rewrite the script"), ("sound", "music")],
                            exclusions=["music"]))
        d = self.say(cid, "Please rewrite the script, no music.", b=self.A)
        u, a = self.last(d, "user"), self.last(d)
        sp = {s["key"]: s for s in a["grounding"]["contract"]["specialists"]}
        self.assertEqual((sp["script"]["status"], sp["sound"]["status"], sp["sound"]["why"]), ("suggested", "dropped", "negated in your words"))
        base = f"/api/brands/{self.A}/projects/{self.pA}/agency"
        st, s = self.call("POST", f"{base}/suggest", {"conversation_id": cid, "message_id": u["id"], "reply_message_id": a["id"]})
        self.assertEqual(st, 200, s)
        self.assertEqual(s["ai_suggested"], [{"key": "script", "label": s["ai_suggested"][0]["label"], "reason": "rewrite the script",
                                              "ticked": False, "label_text": "AI suggestion"}])
        # confirm unchanged: it does not take the AI reply, and creates only what the founder sends
        st, e = self.call("POST", f"{base}/requests", {"conversation_id": cid, "message_id": u["id"], "reply_message_id": a["id"],
                                                        "responsibilities": ["script"]})
        self.assertEqual(st, 422, e)
        st, w = self.call("POST", f"{base}/requests", {"conversation_id": cid, "message_id": u["id"], "responsibilities": ["brief"]})
        self.assertEqual(st, 201, w)
        self.assertEqual(len(w["tasks"]), 1)
        # other workspace's reply id -> 404; a reply that does not answer the message -> 422
        cidB = self.conv(b=self.B, project=self.pB)
        self.queue(contract("B reply (fictional)."))
        aB = self.last(self.say(cidB, "B words.", b=self.B))
        st, _ = self.call("POST", f"{base}/suggest", {"conversation_id": cid, "message_id": u["id"], "reply_message_id": aB["id"]})
        self.assertEqual(st, 404)
        self.queue(contract("Second (fictional)."))
        a2 = self.last(self.say(cid, "Something else."))
        st, _ = self.call("POST", f"{base}/suggest", {"conversation_id": cid, "message_id": u["id"], "reply_message_id": a2["id"]})
        self.assertEqual(st, 422)
        # final approval is never suggested: the whole reply is refused
        self.queue(contract("Approved.", specialists=[("final_approval", "approve it")]))
        a3 = self.last(self.say(cid, "Please approve it."))
        self.assertEqual((a3["status"], a3["grounding"]["contract"]["status"]), ("failed", "refused"))

    # ---------------------------------------------------------------- H7 bridge binding, replay and staleness
    def test_h7_bridge_ok_and_replay(self):
        cid = self.conv()
        n0 = len(self.payloads())
        t = self.export(cid, "Give me a hook for the mugs (bridge).")
        self.assertLessEqual(len(t["package"].encode()), 96 * 1024)
        self.assertIn(t["turn"]["id"], t["package"])
        self.assertIn(t["turn"]["revision"], t["package"])
        raw = self.bound(t, "Every mug starts as local clay (fictional).", claims=[("Every mug starts as local clay", "creative", None)])
        st, d = self.reply(cid, t["turn"]["id"], raw)
        self.assertEqual(st, 201, d)
        a = self.last(d)
        self.assertEqual((a["runtime"]["provider"], a["runtime"]["declared"], a["text"]), ("manual_bridge", True,
                                                                                            "Every mug starts as local clay (fictional)."))
        self.assertEqual(a["grounding"]["contract"]["status"], "valid")
        st, e = self.reply(cid, t["turn"]["id"], raw)
        self.assertEqual(st, 409)
        self.assertIn("replay", e["error"])
        self.assertEqual([x["outcome"] for x in self.imports(t["turn"]["id"])], ["accepted", "refused"])
        self.assertEqual(len(self.payloads()), n0)  # H11: no model call on the bridge path

    def test_h7_bridge_refusals(self):
        cid = self.conv()
        # superseded
        t = self.export(cid, "First bridge message.")
        self.export(cid, "A newer message.")
        st, e = self.reply(cid, t["turn"]["id"], self.bound(t))
        self.assertEqual(st, 409)
        self.assertIn("superseded", e["error"])
        # wrong turn / wrong revision / missing binding
        t1 = self.export(cid, "Bridge message two.")
        for raw, why in ((contract("x", bridge={"turn": t["turn"]["id"], "revision": t1["turn"]["revision"]}), "wrong binding"),
                         (contract("x", bridge={"turn": t1["turn"]["id"], "revision": "0" * 16}), "wrong binding"),
                         (contract("x"), "wrong binding")):
            st, e = self.reply(cid, t1["turn"]["id"], raw)
            self.assertEqual(st, 409, e)
            self.assertIn(why, e["error"])
        # authority refusal keeps the turn open; then a stale refusal after a fact is added
        st, e = self.reply(cid, t1["turn"]["id"], self.bound(t1, ops=[{"op": "add"}]))
        self.assertEqual(st, 409)
        self.assertIn("authority", e["error"])
        self.fact(self.A, "H7 new fact", "Added after the package (fictional).")
        st, e = self.reply(cid, t1["turn"]["id"], self.bound(t1))
        self.assertEqual(st, 409)
        self.assertIn("stale", e["error"])
        self.assertEqual([x["outcome"] for x in self.imports(t1["turn"]["id"])], ["refused"] * 5)
        msgs = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]["messages"]
        self.assertFalse([m for m in msgs if m["role"] == "assistant"])
        # plain text is accepted unbound and labelled (F2-D Y7: as an unverified note unless acknowledged; see test_f2d Z11)
        t2 = self.export(cid, "Bridge message three.")
        st, d = self.reply(cid, t2["turn"]["id"], "Plain reply from my chat (fictional).")
        self.assertEqual(st, 201, d)
        self.assertEqual(self.last(d)["grounding"]["contract"]["status"], "absent")
        self.assertIn("not bound", self.last(d)["grounding"]["contract"]["bridge_note"])
        self.assertIs(self.last(d)["grounding"]["contract"]["actionable"], False)

    def test_h7_bridge_stale_brief_and_expired(self):
        cid = self.conv(project=self.pA2)
        t = self.export(cid, "Bridge on the project.")
        st, _ = self.call("POST", f"/api/brands/{self.A}/projects/{self.pA2}/briefs", {"objective": "New objective (fictional).", "base_version": 0})
        self.assertIn(st, (200, 201))
        st, e = self.reply(cid, t["turn"]["id"], self.bound(t))
        self.assertEqual(st, 409)
        self.assertIn("stale", e["error"])
        t2 = self.export(cid, "Bridge again.")
        store = Store(self.tmp / "data" / "cw.sqlite3")
        cv = Conversations(store, Runtime())
        with store._conn() as c:
            conv = cv._conv(c, self.A, cid)
            turn = cv._turn(c, self.A, cid, t2["turn"]["id"])
            later = datetime.now(timezone.utc) + timedelta(hours=25)
            self.assertIn("expired", cv.bridge_refusal(c, self.A, conv, turn, rs.parse(self.bound(t2)), at=later)[0])
            self.assertIsNone(cv.bridge_refusal(c, self.A, conv, turn, rs.parse(self.bound(t2)))[0])

    def test_h7_h8_bridge_scope_and_isolation(self):
        self.fact(self.B, "B secret", f"{CANARY} only in B")
        cid, cid2 = self.conv(), self.conv()
        cidB = self.conv(b=self.B)
        tB = self.export(cidB, "B's bridge message.", b=self.B)
        t = self.export(cid, "A's bridge message mentioning touring frames.")
        self.assertNotIn(CANARY, t["package"])
        st, _ = self.reply(cid, tB["turn"]["id"], self.bound(tB))  # B's turn on A's routes
        self.assertEqual(st, 404)
        st, _ = self.call("GET", f"/api/brands/{self.A}/conversations/{cidB}/bridge/{tB['turn']['id']}")
        self.assertEqual(st, 404)
        st, _ = self.reply(cid2, t["turn"]["id"], self.bound(t))  # another conversation of the same workspace
        self.assertEqual(st, 404)
        self.assertEqual(self.imports(tB["turn"]["id"]), [])

    # ---------------------------------------------------------------- H12 storage
    def test_h12_tables_immutable_and_cap(self):
        cid = self.conv()
        t = self.export(cid, "Storage check.")
        st, d = self.reply(cid, t["turn"]["id"], self.bound(t))
        self.assertEqual(st, 201)
        con = self.db()
        for sql in ("UPDATE bridge_turns SET status='open' WHERE id=?", "DELETE FROM bridge_turns WHERE id=?",
                    "UPDATE bridge_imports SET reason='x' WHERE turn_id=?", "DELETE FROM bridge_imports WHERE turn_id=?"):
            with self.assertRaises(sqlite3.DatabaseError):
                con.execute(sql, (t["turn"]["id"],))
        cap_sql = ("SELECT count(*) FROM messages WHERE role='assistant' AND status IN ('ok','failed') AND substr(created_at, 1, 10)=?"
                   " AND coalesce(json_extract(runtime, '$.provider'), '') != 'manual_bridge' AND id=?")
        self.assertEqual(con.execute(cap_sql, (self.last(d)["created_at"][:10], self.last(d)["id"])).fetchone()[0], 0)
        src = (Path(__file__).resolve().parent.parent / "cw" / "conversations.py").read_text()
        self.assertIn("used = calls.counted(c)", src)  # F3-E.1 B1: the ledger gates the cap; the bridge never reserves
        self.assertEqual(con.execute("SELECT count(*) FROM ai_calls WHERE ref_id=?", (cid,)).fetchone()[0], 0)  # F3-E.1 B1


class F2cOff(Env, unittest.TestCase):
    """H9: with structured_reply off (the default) the integrated payload has no RESPONSE FORMAT section."""

    @classmethod
    def setUpClass(cls):
        cls.start()
        cls.seed()

    @classmethod
    def tearDownClass(cls):
        cls.stop()

    def test_h9_off_unchanged(self):
        cid = self.call("POST", f"/api/brands/{self.A}/conversations", {})[1]["id"]
        self.queue("Plain reply (fictional).")
        st, d = self.call("POST", f"/api/brands/{self.A}/conversations/{cid}/messages", {"text": "An idea?", "assistance": "discuss"})
        self.assertEqual(st, 201)
        a = [m for m in d["messages"] if m["role"] == "assistant"][-1]
        self.assertNotIn("RESPONSE FORMAT", self.payloads()[-1][0]["content"])
        self.assertNotIn("contract", a["grounding"])
        self.assertEqual(a["text"], "Plain reply (fictional).")


class F2cStatic(unittest.TestCase):
    def test_h1_h2_h3_h11_fixture_eval(self):
        r = eval_f2c.main()
        self.assertTrue(r["H1"]["pass"], r["H1"])
        self.assertTrue(r["H2"]["pass"], r["H2"])
        self.assertTrue(r["H3"]["pass"], r["H3"])
        self.assertTrue(r["H11_validation_ms"]["pass"], r["H11_validation_ms"])

    def test_h10_frozen(self):
        self.assertEqual(hashlib.sha256((ix.CORE_RULES + json.dumps(ix.BLOCKS, sort_keys=True)).encode()).hexdigest(), FROZEN_RULES_SHA)
        self.assertEqual(hashlib.sha256(rs.RESPONSE_FORMAT.encode()).hexdigest(), RESPONSE_FORMAT_SHA)

    def test_h12_migration_v17_to_v18(self):
        d = Path(tempfile.mkdtemp(prefix="cw-f2cm-"))
        path = d / "cw.sqlite3"
        con = sqlite3.connect(path, isolation_level=None)
        V9 = (SM.MIGRATION_V9 + SM.MIGRATION_V10 + SM.MIGRATION_V11 + SM.MIGRATION_V12 + SM.MIGRATION_V13 + SM.MIGRATION_V14
              + SM.MIGRATION_V15 + SM.MIGRATION_V16 + SM.MIGRATION_V17)
        con.executescript("BEGIN;" + SM.SCHEMA + SM.MIGRATION_V2 + SM.MIGRATION_V3 + SM.MIGRATION_V4 + SM.MIGRATION_V5 + SM.MIGRATION_V6
                          + SM.MIGRATION_V7 + SM.MIGRATION_V8 + V9 + "PRAGMA user_version=17; COMMIT;")
        B, C, M, T = "br_" + "5" * 16, "cv_" + "5" * 16, "ms_" + "5" * 16, "2026-12-10T00:00:00.000+00:00"
        con.execute("INSERT INTO brands (id, name, created_at, updated_at) VALUES (?,?,?,?)", (B, "Legacy (fictional)", T, T))
        con.execute("INSERT INTO conversations (id, brand_id, title, created_at, updated_at) VALUES (?,?,?,?,?)", (C, B, "Old", T, T))
        con.execute("INSERT INTO messages (id, conversation_id, brand_id, role, assistance, text, status, created_at)"
                    " VALUES (?,?,?,?,?,?,?,?)", (M, C, B, "assistant", "discuss", "Old reply (fictional)", "ok", T))
        before = [tuple(r) for r in con.execute("SELECT * FROM messages")]
        con.close()
        Store(path)
        con = sqlite3.connect(path)
        self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 28)  # F4-D.4: v28 edit receipts; F4-D.3R: v27 history and saved-here indexes; F4-D.3: v26 made_in, record_refs, restore receipts; F4-D.2: v25 history action "restored"; F4-C.3: v24 links, stills; F4-C.1: v23 pictures, sources, moodboards; F4-A: v22 footage inspections and timeline marks; F3-E.1: v21 call ledger; F3-E: v20 specialist runs; F3-C P8: v19 premise holds and marks
        self.assertEqual([tuple(r) for r in con.execute("SELECT * FROM messages")], before)
        self.assertEqual(con.execute("SELECT count(*) FROM bridge_turns").fetchone()[0], 0)
        con.close()


if __name__ == "__main__":
    unittest.main()

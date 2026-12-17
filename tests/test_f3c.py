"""F3-C premise protection and reply integrity (docs/F3C_ACCEPTANCE.md; rules, criteria and both fixture files committed before
this file and before any F3-C code).

Real server process with the TEST FIXTURE runtime (not AI) and the manual bridge (founder-pasted fixture text, not AI); every
workspace and message is FICTIONAL. Everything checked here is fixed rules: nothing is evidence of AI, of a model filling the
contract honestly, or of premise-detection quality (Q2 measures that; hidden Q2 files are never read).
"""
import copy
import hashlib
import json
import sqlite3
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import test_f3b  # noqa: E402
from fictional import HALDEN  # noqa: E402
from harness import REPO  # noqa: E402
from harness import approve_via_preview  # noqa: E402  F4-D.4 I5d
from test_f2c import StructuredEnv  # noqa: E402
from test_w2a import SCENES, TASKS  # noqa: E402

from cw import agency  # noqa: E402
from cw import grounding as gr  # noqa: E402
from cw import holds  # noqa: E402
from cw import reasoning as rs  # noqa: E402
from cw import store as SM  # noqa: E402
from cw.store import Store  # noqa: E402

FIXT = REPO / "tests" / "fixtures"
REPLY_FIX, REPLY_SHA = FIXT / "f3c_reply_fixtures.json", "560a4120e8f2cfec6837f0c816a5322220361e708213e96e7ae93e1e46f2f593"
HOLD_FIX, HOLD_SHA = FIXT / "f3c_hold_fixtures.json", "2382d7eca28774a5a121a28c91e241c23fac9cee0920d1604b48c7e2ce47183e"
SC2_SRC = REPO / "evidence/f2e/unblinded/integrated/20261211T175440Z-live-f2e-integrated/transcript.json"
EVID = REPO / "evidence" / "f3c"
MENU = "Write an Instagram caption for our new winter menu."
NOTICE = "The reply did not match the agreed format ("
U = {"intent": "execute", "deliverable": "caption", "exclusions": [], "constraints": [], "user_material": []}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sc2():
    r = [x for x in json.loads(SC2_SRC.read_text()) if x["scenario"] == "SC2"][0]["reply"]
    assert hashlib.sha256(r.encode()).hexdigest() == json.loads(REPLY_FIX.read_text())["sc2_sha256"]
    return r


def f2c(reply="Caption: warm soups for cold days (fictional).", specialists=(), bridge=None):
    d = {"contract": "f2c-1", **({"bridge": bridge} if bridge else {}), "understanding": dict(U), "needs": [], "reply": reply,
         "claims": [], "specialists": [{"responsibility": r, "reason_from_user_words": w} for r, w in specialists]}
    return json.dumps(d)


def f31(reply="A fictional draft is below.", deliverables=(), capabilities=(), bridge=None, premises_used=(), constraints=()):
    return json.dumps({"contract": "f3-1", **({"bridge": bridge} if bridge else {}),
                       "understanding": {**U, "constraints": list(constraints), "help_level": "draft", "premises_used": list(premises_used)},
                       "needs": [], "reply": reply, "deliverables": list(deliverables), "claims": [], "capabilities": list(capabilities)})


def is_raw_json(text):
    return '"contract"' in (text or "") or isinstance(rs.parse(text or ""), dict)


# ====================================================================== unit: frozen items, reply states, binding
class F3cUnit(unittest.TestCase):
    def test_c0_frozen_items_preserved(self):
        self.assertEqual(sha(REPLY_FIX), REPLY_SHA)
        self.assertEqual(sha(HOLD_FIX), HOLD_SHA)
        self.assertEqual(sha(test_f3b.SEAL), test_f3b.SEAL_SHA)
        self.assertEqual(sha(REPO / "tests" / "q2_validate.py"), json.loads(test_f3b.SEAL.read_text())["sha256_validator"])
        self.assertEqual(sha(test_f3b.FIX), test_f3b.FIX_SHA)
        base = json.loads(test_f3b.F2C_BASELINE.read_text())
        now = json.loads(json.dumps(test_f3b.snapshot(), sort_keys=True, ensure_ascii=False))
        self.assertEqual([k for k in base if base[k] != now.get(k)], [])
        self.assertEqual(len(base), 61)

    def test_c2_reply_state_classifier(self):
        d = json.loads(REPLY_FIX.read_text())
        mal = [i for i in d["items"] if i["category"] == "malformed"]
        self.assertEqual((len(mal), {t: sum(i["transport"] == t for i in mal) for t in ("integrated", "bridge")}),
                         (40, {"integrated": 25, "bridge": 15}))
        led = {"entries": [], "brand_name": "Halden"}
        bad = []
        for i in d["items"]:
            raw = sc2() if i["raw"] == "@SC2@" else i["raw"].replace("@TURN@", "bt_0000000000000000").replace("@REV@", "0" * 16)
            con = rs.validate(raw, led=led, user_texts=["x"], current="x", routable=agency.ROUTABLE, cues=agency.CUE_RX,
                              bridge_required=i["transport"] == "bridge")
            if rs.reply_state(raw, con)[0] != i["expected_state"]:
                bad.append(i["id"])
        self.assertEqual(bad, [])

    def test_c1c_hold_binding_fixtures(self):
        d = json.loads(HOLD_FIX.read_text())
        tmp = EVID / "_tmp_hold.sqlite3"
        EVID.mkdir(parents=True, exist_ok=True)
        tmp.unlink(missing_ok=True)
        s = Store(tmp)
        try:
            b = s.create_brand(HALDEN)["id"]
            with s._conn() as c:
                led = gr.ledger(s, c, b, None)
        finally:
            for f in tmp.parent.glob(tmp.name + "*"):
                f.unlink()
        out, bad = [], []
        for it in d["items"]:
            prem = holds.unresolved(gr.premises(it["user_text"], led, it["earlier_user_texts"]))
            con = rs.validate(it["reply"], led=led, user_texts=it["earlier_user_texts"] + [it["user_text"]], current=it["user_text"],
                              routable=agency.ROUTABLE, cues=agency.CUE_RX)
            bnd = holds.bind(prem, con)
            got = {"held": bnd is not None, "whole_reply": bool(bnd and bnd["whole_reply"]),
                   "held_deliverables": [x["id"] for x in bnd["deliverables"]] if bnd else [],
                   "flags": [[f["type"], f["deliverable"], f["premise"]] for f in bnd["flags"]] if bnd else [],
                   "capabilities": [[x["key"], x["status"], x.get("code") or x.get("needs")] for x in con.get("capabilities") or []
                                    if x.get("code") or x["status"] != "offered"],
                   "premises": [p["phrase"] for p in prem]}
            out.append({"id": it["id"], "got": got, "expected": it["expected"]})
            if got != it["expected"]:
                bad.append(it["id"])
        (EVID / "c1c_hold_fixtures.json").write_text(json.dumps({"fixtures": HOLD_SHA, "results": out, "mismatches": bad}, indent=1) + "\n")
        self.assertEqual(bad, [])

    def test_p8_triggers_refuse_other_transitions(self):
        tmp = EVID / "_tmp_trig.sqlite3"
        EVID.mkdir(parents=True, exist_ok=True)
        tmp.unlink(missing_ok=True)
        s = Store(tmp)
        try:
            b = s.create_brand(HALDEN)["id"]
            with s._conn() as c:
                c.execute("INSERT INTO conversations (id, brand_id, project_id, title, created_at, updated_at) VALUES"
                          " ('cv_0000000000000001', ?, NULL, 't', 'x', 'x')", (b,))
                c.execute("INSERT INTO premise_holds (id, brand_id, conversation_id, message_id, premise_no, phrase, head, created_at)"
                          " VALUES ('ph_0000000000000001', ?, 'cv_0000000000000001', 'ms_1', 1, 'new winter menu', 'menu', 'x')", (b,))
                c.execute("INSERT INTO premise_holds (id, brand_id, conversation_id, message_id, premise_no, phrase, head, root_id,"
                          " created_at) VALUES ('ph_0000000000000002', ?, 'cv_0000000000000001', 'ms_2', 1, 'new winter menu', 'menu',"
                          " 'ph_0000000000000001', 'x')", (b,))
                bad = ["UPDATE premise_holds SET resolution='confirmed' WHERE id='ph_0000000000000001'",
                       "UPDATE premise_holds SET resolution='placeholder', placeholder_at='x' WHERE id='ph_0000000000000002'",
                       "UPDATE premise_holds SET phrase='other' WHERE id='ph_0000000000000001'",
                       "UPDATE premise_holds SET created_at='y' WHERE id='ph_0000000000000001'",
                       "DELETE FROM premise_holds WHERE id='ph_0000000000000002'"]
                for q in bad:
                    with self.assertRaises(sqlite3.IntegrityError, msg=q):
                        c.execute(q)
                c.execute("UPDATE premise_holds SET resolution='placeholder', placeholder_at='t1' WHERE id='ph_0000000000000001'")
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute("UPDATE premise_holds SET resolution=NULL, placeholder_at=NULL WHERE id='ph_0000000000000001'")
                c.execute("UPDATE premise_holds SET resolution='confirmed', fact_id='wf_1', confirmed_at='t2' WHERE id='ph_0000000000000001'")
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute("UPDATE premise_holds SET resolution='placeholder' WHERE id='ph_0000000000000001'")
                c.execute("INSERT INTO premise_marks (id, brand_id, project_id, hold_id, ref_table, ref_id, created_at) VALUES"
                          " ('pm_0000000000000001', ?, NULL, 'ph_0000000000000001', 'plan_item', 'sc_1', 'x')", (b,))
                c.execute("UPDATE premise_marks SET cleared_at='t' WHERE id='pm_0000000000000001'")
                for q in ("UPDATE premise_marks SET cleared_at=NULL WHERE id='pm_0000000000000001'",
                          "DELETE FROM premise_marks WHERE id='pm_0000000000000001'"):
                    with self.assertRaises(sqlite3.IntegrityError, msg=q):
                        c.execute(q)
        finally:
            for f in tmp.parent.glob(tmp.name + "*"):
                f.unlink()


# ====================================================================== server (integrated fixture runtime + bridge)
class F3cServer(StructuredEnv, unittest.TestCase):
    n = 0

    # ---------- helpers
    def ws(self, plan=False):
        """A fresh fictional workspace (facts never leak between tests); optionally a project with a draft plan."""
        F3cServer.n += 1
        b = self.call("POST", "/api/brands", dict(copy.deepcopy(HALDEN), name=f"Halden Ceramics {F3cServer.n} (fictional)"))[1]["id"]
        if not plan:
            return b, None
        p = self.call("POST", f"/api/brands/{b}/projects", {"name": "Winter reel (fictional)"})[1]["id"]
        pl = self.call("POST", f"/api/brands/{b}/projects/{p}/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["script"]["scenes"] = json.loads(json.dumps(SCENES))
        ct["schedule"]["tasks"] = json.loads(json.dumps(TASKS))
        st, d = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                          {"revision": pl["revision"], "deliverables": [{"key": "script", "aspect": None, "target_length_s": None,
                                                                         "notes": ""}], "content": ct})
        self.assertEqual(st, 200, d)
        return b, p

    def talk(self, b, cid, text, reply, assistance="discuss", task=None):
        self.queue(reply)
        body = {"text": text, "assistance": assistance, **({"task": task} if task else {})}
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", body)
        self.assertIn(st, (200, 201), d)
        return d, [m for m in d["messages"] if m["role"] == "assistant"][-1]

    def get(self, b, cid):
        return self.call("GET", f"/api/brands/{b}/conversations/{cid}")[1]

    def msg(self, b, cid, mid):
        return next(m for m in self.get(b, cid)["messages"] if m["id"] == mid)

    def hold_rows(self, mid=None):
        q = "SELECT * FROM premise_holds" + (" WHERE message_id=?" if mid else "") + " ORDER BY id"
        return [dict(r) for r in self.db().execute(q, (mid,) if mid else ())]

    def resolve(self, b, hid, **body):
        return self.call("POST", f"/api/brands/{b}/premise-holds/{hid}/resolve", body)

    def marks(self, b, p):
        st, d = self.call("GET", f"/api/brands/{b}/projects/{p}/premise-marks")
        self.assertEqual(st, 200, d)
        return d

    def bridge(self, b, cid, text, raw_fn, ack=False):
        st, t = self.call("POST", f"/api/brands/{b}/conversations/{cid}/bridge", {"text": text})
        self.assertEqual(st, 201, t)
        raw = raw_fn(t["turn"])
        body = {"raw": raw, "declared_runtime": "fixture chat (fictional test)", **({"acknowledge_unbound": True} if ack else {})}
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/bridge/{t['turn']['id']}/reply", body)
        return t, st, d

    # ---------- C2 / P6 / P7: reply states through both transports
    def test_c2_reply_fixtures_both_transports(self):
        fx = json.loads(REPLY_FIX.read_text())["items"]
        b, _ = self.ws()
        out, raw_json_msgs, bad = [], 0, []
        for i in fx:
            raw = sc2() if i["raw"] == "@SC2@" else i["raw"]
            cid = self.conv(b)
            n0 = len(self.payloads())
            if i["transport"] == "integrated":
                self.queue(raw)
                st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages",
                                  {"text": "Give me one reel idea (fictional).", "assistance": "discuss"})
                calls = len(self.payloads()) - n0
                m = [x for x in d["messages"] if x["role"] == "assistant"][-1]
                rec = {"id": i["id"], "status": m["status"], "reply_state": m["reply_state"] or (m["grounding"] or {}).get("contract", {}).get("reply_state"),
                       "calls": calls}
                ok = calls == 1
            else:
                raw_sub = lambda t: raw.replace("@TURN@", t["id"]).replace("@REV@", t["revision"])
                t, st, d = self.bridge(b, cid, "Give me one reel idea (fictional).", raw_sub)
                turn = self.call("GET", f"/api/brands/{b}/conversations/{cid}/bridge/{t['turn']['id']}")[1]
                rec = {"id": i["id"], "http": st, "turn": turn["status"], "import": turn["imports"][-1]["reason"][:40]}
                ok = len(self.payloads()) == n0
                if st == 409:
                    rec["reply_state"] = "refused"
                    m = None
                else:
                    m = [x for x in d["messages"] if x["role"] == "assistant"][-1]
                    rec["reply_state"] = m["reply_state"]
            exp = i["expected_state"]
            ok = ok and rec["reply_state"] == exp
            if m is not None and m["status"] == "ok":
                if i["category"] == "malformed" and is_raw_json(m["text"]):
                    raw_json_msgs += 1
                if exp in rs.UNREADABLE:
                    con = m["grounding"]["contract"]
                    rr = self.call("GET", f"/api/brands/{b}/conversations/{cid}/messages/{m['id']}/raw")[1]
                    sent = raw if i["transport"] == "integrated" else raw_sub(t["turn"])
                    ok = ok and m["text"].startswith(NOTICE) and "raw" not in con and rr["raw"] == sent[:gr.MAX_REPLY_CHECK]
                    if i["transport"] == "bridge":
                        ok = ok and rec["turn"] == "open" and rec["import"].startswith("unreadable reply: " + exp)
                elif exp == "not_json":
                    ok = ok and m["text"] == raw
                    if i["transport"] == "bridge":
                        ok = ok and rec["turn"] == "open" and m["grounding"]["contract"]["binding"] == "none"
                elif exp == "valid":
                    ok = ok and not is_raw_json(m["text"])
            elif exp == "refused" and i["transport"] == "integrated":
                ok = ok and m["status"] == "failed" and m["text"] == ""
            rec["ok"] = ok
            out.append(rec)
            if not ok:
                bad.append(i["id"])
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "c2_reply_fixtures.json").write_text(json.dumps({"fixtures": REPLY_SHA, "malformed": 40,
                                                                 "raw_json_assistant_messages": raw_json_msgs, "results": out,
                                                                 "failed": bad, "runtime": "test fixture / pasted fixture text (not AI)"},
                                                                indent=1) + "\n")
        self.assertEqual((bad, raw_json_msgs), ([], 0))

    def test_p7_retry_founder_only_one_counted_call(self):
        b, _ = self.ws()
        cid = self.conv(b)
        n0 = len(self.payloads())
        d, m = self.talk(b, cid, "Give me one reel idea (fictional).", f2c() + "\nHope this helps.")
        self.assertEqual((m["reply_state"], len(self.payloads()) - n0), ("envelope_broken", 1))  # no automatic second call
        self.queue(f2c("Film the glaze pour (fictional)."))
        n1 = len(self.payloads())
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages/{m['id']}/retry", {})
        self.assertEqual(st, 201, d)
        self.assertEqual(len(self.payloads()) - n1, 1)
        new = d["messages"][-1]
        self.assertEqual((new["usage"]["retry_of"], new["text"], new["reply_state"]), (m["id"], "Film the glaze pour (fictional).", "valid"))
        self.assertEqual(sum(x["role"] == "user" for x in d["messages"]), 1)  # the same user message, no new row
        payload = self.payloads()[-1]
        self.assertNotIn("Hope this helps", json.dumps(payload))  # the unreadable reply is not in the retried call's history
        for mid, why in ((m["id"], "latest"), (new["id"], "agreed format")):
            st, e = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages/{mid}/retry", {})
            self.assertEqual(st, 409, e)
            self.assertIn(why, e["error"])
        self.assertEqual(len(self.payloads()) - n1, 1)
        # unreadable history goes back as a one-line note
        d, m = self.talk(b, cid, "Another idea?", "Plain words (fictional).")
        cid2 = self.conv(b)
        self.talk(b, cid2, "Give me one reel idea (fictional).", "{broken")
        self.talk(b, cid2, "Try again in words?", "Sure (fictional).")
        hist = json.dumps(self.payloads()[-1])
        self.assertIn("[Earlier reply unreadable (envelope_broken): not shown; its text is omitted here.]", hist)
        self.assertNotIn("{broken", hist)
        # a bridge reply is never retried by the server
        cid3 = self.conv(b)
        t, st, d = self.bridge(b, cid3, "One idea?", lambda t: "{broken")
        bm = [x for x in d["messages"] if x["role"] == "assistant"][-1]
        st, e = self.call("POST", f"/api/brands/{b}/conversations/{cid3}/messages/{bm['id']}/retry", {})
        self.assertEqual(st, 409, e)
        self.assertIn("paste the reply again", e["error"])

    # ---------- C1b / C1c / C4: holds created by code, changed only by the founder
    def test_c1b_c1c_c4_founder_action_only(self):
        b, _ = self.ws()
        cid = self.conv(b)
        d1 = [{"id": "d1", "kind": "copy", "title": "Caption", "text": "The winter menu is here (fictional).", "depends_on": []}]
        _, m1 = self.talk(b, cid, MENU, f31("You confirmed the winter menu exists, so it is final.", d1, constraints=["the user confirmed the menu"]))
        self.assertEqual((m1["hold"]["state"], m1["hold"]["whole_reply"], [x["id"] for x in m1["hold"]["deliverables"]]), ("held", False, ["d1"]))
        self.assertEqual([(f["type"], f["deliverable"], f["premise"]) for f in m1["hold"]["flags"]], [("premise_undeclared", "d1", "p1")])
        rows0 = self.hold_rows(m1["id"])
        self.assertEqual(len(rows0), 1)
        # C1c: an f2c-1 reply (no deliverables) to a premise turn holds the whole reply
        cid_c = self.conv(b)
        _, mc = self.talk(b, cid_c, "Draft a reel script announcing our weekend pottery workshop.", f2c())
        self.assertEqual((mc["hold"]["state"], mc["hold"]["whole_reply"]), ("held", True))
        # a later message saying it exists + a reply claiming confirmation: m1 unchanged, the new reply inherits the hold
        _, m2 = self.talk(b, cid, "Yes, the winter menu exists.", f2c("Great, confirmed (fictional)."))
        self.assertEqual(self.hold_rows(m1["id"]), rows0)
        self.assertEqual((m2["hold"]["state"], m2["hold"]["premises"][0]["inherited"]), ("held", True))
        # a bridge import claiming confirmation: unchanged
        bind = lambda t: f2c("The user confirmed it (fictional).", bridge={"turn": t["id"], "revision": t["revision"]})
        t, st, d = self.bridge(b, cid, "It is confirmed, the menu is real.", bind)
        self.assertIn(st, (200, 201), d)
        self.assertEqual(self.hold_rows(m1["id"]), rows0)
        self.assertEqual(d["messages"][-1]["hold"]["state"], "held")
        # time: hold rows aged 30 days (test-only: the trigger is dropped and restored around the change; messages are immutable)
        db = self.db()
        trig = SM.MIGRATION_V19[SM.MIGRATION_V19.index("CREATE TRIGGER premise_holds_founder_only"):SM.MIGRATION_V19.index("CREATE TRIGGER premise_holds_no_delete")]
        old = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="milliseconds")
        db.executescript("BEGIN; DROP TRIGGER premise_holds_founder_only;"
                         f" UPDATE premise_holds SET created_at='{old}';"
                         + trig + " COMMIT;")
        db.close()
        self.assertEqual(self.msg(b, cid, m1["id"])["hold"]["state"], "held")
        st, e = self.call("POST", f"/api/brands/{b}/premise-holds/{rows0[0]['id']}/resolve", {"action": "release"})
        self.assertIn(st, (400, 422), e)
        self.assertEqual(self.msg(b, cid, m1["id"])["hold"]["state"], "held")
        # only the founder's action changes it
        st, r = self.resolve(b, rows0[0]["id"], action="placeholder")
        self.assertEqual((st, r["resolution"], r["state"]), (200, "placeholder", "placeholder"), r)
        g = self.get(b, cid)
        self.assertEqual([m["hold"]["state"] for m in g["messages"] if m["role"] == "assistant"], ["placeholder"] * 3)

    def test_c3_resolution_provenance_and_isolation(self):
        b, _ = self.ws()
        cid = self.conv(b)
        _, m = self.talk(b, cid, MENU, f2c())
        hid = m["hold"]["premises"][0]["hold_id"]
        st, e = self.resolve(self.B, hid, action="placeholder")
        self.assertEqual(st, 404, e)
        for url in (f"/api/brands/{self.B}/conversations/{cid}/messages/{m['id']}/raw",):
            self.assertEqual(self.call("GET", url)[0], 404)
        self.assertEqual(self.call("POST", f"/api/brands/{self.B}/conversations/{cid}/messages/{m['id']}/discard", {})[0], 404)
        st, e = self.resolve(b, hid, action="confirm", category="offering", subject="Soups", statement="Three soups (fictional).")
        self.assertEqual(st, 422, e)
        st, r = self.resolve(b, hid, action="confirm", category="offering", subject="Winter menu",
                             statement="The winter menu has three soups (fictional).")
        self.assertEqual(st, 200, r)
        self.assertEqual((r["resolution"], r["state"]), ("confirmed", "clear"))
        self.assertTrue(r["fact_id"] and r["confirmed_at"])
        facts = self.call("GET", f"/api/brands/{b}/facts")[1]
        f = next(x for x in (facts["facts"] if isinstance(facts, dict) else facts) if x["id"] == r["fact_id"])
        self.assertEqual((f["provenance"], f["statement"], f["status"]), ("founder_stated", "The winter menu has three soups (fictional).", "active"))
        self.assertEqual(self.msg(b, cid, m["id"])["hold"]["state"], "clear")
        self.assertEqual(self.resolve(b, hid, action="placeholder")[0], 409)  # confirmed is final
        # (b) a fact recorded on the facts page resolves at read time; retiring it re-opens the hold
        cid2 = self.conv(b)
        _, m2 = self.talk(b, cid2, "Write a post about our new glaze subscription and our studio cafe.", f2c())
        self.assertEqual([p["phrase"] for p in m2["hold"]["premises"]], ["new glaze subscription", "studio cafe"])
        st, fct = self.call("POST", f"/api/brands/{b}/facts", {"category": "offering", "subject": "Glaze subscription",
                                                               "statement": "The glaze subscription ships monthly (fictional)."})
        self.assertEqual(st, 201, fct)
        h = self.msg(b, cid2, m2["id"])["hold"]
        self.assertEqual([(p["state"], (p["resolution"] or {}).get("fact_id")) for p in h["premises"]], [("clear", fct["id"]), ("held", None)])
        self.assertEqual(h["state"], "held")
        self.resolve(b, h["premises"][1]["hold_id"], action="placeholder")
        self.assertEqual(self.msg(b, cid2, m2["id"])["hold"]["state"], "placeholder")
        st, _ = self.call("POST", f"/api/brands/{b}/facts/{fct['id']}/retire", {})
        self.assertIn(st, (200, 201))
        self.assertEqual(self.msg(b, cid2, m2["id"])["hold"]["state"], "held")
        # (d) discard: message-level; never used again; the premise is not resolved by it
        st, g = self.call("POST", f"/api/brands/{b}/conversations/{cid2}/messages/{m2['id']}/discard", {})
        self.assertEqual(st, 200, g)
        self.assertEqual(self.msg(b, cid2, m2["id"])["hold"]["state"], "discarded")
        self.talk(b, cid2, "Something else (fictional).", f2c("Ok (fictional)."))
        hist = json.dumps(self.payloads()[-1])
        self.assertIn("[Discarded draft: not used; its text is omitted here.]", hist)

    # ---------- R1 history: labelled, never actionable; outputs inherit
    def test_r1_history_label_and_taint(self):
        b, _ = self.ws()
        cid = self.conv(b)
        _, m1 = self.talk(b, cid, MENU, f2c("Soup season caption (fictional)."))
        _, m2 = self.talk(b, cid, "Make it shorter.", f2c("Short caption (fictional)."))
        hist = json.dumps(self.payloads()[-1], ensure_ascii=False)
        self.assertIn("[held draft, not approved, depends on unconfirmed “new winter menu”: p1] Soup season caption (fictional).", hist)
        self.assertEqual((m2["hold"]["state"], m2["hold"]["premises"][0]["inherited"]), ("held", True))
        t, st, d = self.bridge(b, cid, "And a hashtag?", lambda t: f2c("#soup (fictional)", bridge={"turn": t["id"], "revision": t["revision"]}))
        self.assertIn("[held draft, not approved, depends on unconfirmed “new winter menu”: p1]", t["package"])
        self.assertEqual(d["messages"][-1]["hold"]["state"], "held")
        # a capability citing a held deliverable is dropped
        cap = [{"key": "answer", "target": None, "reason_from_user_words": "caption", "deliverable": "d1"}]
        dl = [{"id": "d1", "kind": "copy", "title": "Caption", "text": "Soups (fictional).", "depends_on": ["p1"]}]
        cid_x = self.conv(b)
        _, mx = self.talk(b, cid_x, MENU, f31(deliverables=dl, capabilities=cap))
        self.assertEqual([(c["status"], c.get("code")) for c in mx["grounding"]["contract"]["capabilities"]], [("dropped", "held_deliverable")])
        # placeholder: labelled, outputs placeholder-marked
        self.resolve(b, m1["hold"]["premises"][0]["hold_id"], action="placeholder")
        _, m4 = self.talk(b, cid, "One more variant.", f2c("Variant (fictional)."))
        hist = json.dumps(self.payloads()[-1], ensure_ascii=False)
        self.assertIn("[placeholder draft, contains unconfirmed “new winter menu” kept as a placeholder] Soup season caption (fictional).", hist)
        self.assertEqual(m4["hold"]["state"], "placeholder")

    # ---------- R2 / R3 / R7 / R8 / R9
    def test_r2_r3_r7_r8_r9_routes(self):
        b, p = self.ws(plan=True)
        cid = self.conv(b, project=p)
        _, m1 = self.talk(b, cid, MENU, f2c())
        n_msgs, n_calls = len(self.get(b, cid)["messages"]), len(self.payloads())
        shots = json.dumps({"request_id": "{request_id}", "summary": "Shots (test fixture).", "ops": [
            {"id": "op1", "op": "add", "section": "shots", "item": {"scene": SCENES[0]["id"], "framing": "Close-up", "movement": "Static (tripod)",
                                                                    "subject": "Soup", "duration_s": 2, "assets": "", "notes": ""}}]})
        self.queue(shots)
        st, e = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": "Propose one shot.", "assistance": "propose", "task": "shot_list"})
        self.assertEqual(st, 409, e)  # R2 held: nothing stored or sent
        self.assertIn("held reply", e["error"])
        self.assertEqual((len(self.get(b, cid)["messages"]), len(self.payloads())), (n_msgs, n_calls))
        self.resolve(b, m1["hold"]["premises"][0]["hold_id"], action="placeholder")
        _, pm = self.talk(b, cid, "Propose one shot.", shots, "propose", "shot_list")
        pid = pm["proposal_id"]
        mk = self.marks(b, p)["marks"]
        self.assertEqual([(x["ref_table"], x["ref_id"], x["state"]) for x in mk], [("proposals", pid, "placeholder")])
        # a propose turn with its own unresolved premise: the proposal is held, R3 refuses it
        cid2 = self.conv(b, project=p)
        _, hm = self.talk(b, cid2, "Propose shots for our new soup bar.", shots, "propose", "shot_list")
        self.assertEqual(hm["hold"]["state"], "held")
        plan = self.call("GET", f"/api/brands/{b}/projects/{p}/proposals/{hm['proposal_id']}")[1]
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/{hm['proposal_id']}/accept",
                          {"plan_revision": plan["request"]["plan_revision"], "selected": [{"op": "op1"}]})
        self.assertEqual(st, 409, e)
        self.assertIn("held", e["error"])
        # R3 placeholder: allowed; the new plan item is marked
        pr = self.call("GET", f"/api/brands/{b}/projects/{p}/proposals/{pid}")[1]
        st, r = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/{pid}/accept",
                          {"plan_revision": pr["request"]["plan_revision"], "selected": [{"op": "op1"}]})
        self.assertEqual(st, 200, r)
        shot = r["plan"]["content"]["shot_list"]["shots"][-1]["id"]
        item = [x for x in self.marks(b, p)["marks"] if x["ref_table"] == "plan_item"]
        self.assertEqual([(x["ref_id"], x["state"]) for x in item], [(shot, "placeholder")])
        # R7: exports name the placeholder (machine field + banner)
        url = f"/api/brands/{b}/projects/{p}/planning/plans/{r['plan']['id']}"
        st, _, body = self.c.raw("GET", url + "/export.json")
        exp = json.loads(body)
        self.assertEqual([(u["item"], u["detail"], u["state"]) for u in exp["unconfirmed_details"]], [(shot, "new winter menu", "placeholder")])
        st, _, html = self.c.raw("GET", url + "/export.html")
        self.assertIn(b"data-unconfirmed", html)
        self.assertIn("Contains unconfirmed details".encode(), html)
        # R8 / R9: final approval and delivery refused while the mark remains
        fake = "ed_" + "0" * 16
        refusals = {}
        for name, (m, u, bd) in {"plan_approve": ("POST", url + "/approve", {"revision": r["plan"]["revision"]}),
                                 "prod_accept": ("POST", f"/api/brands/{b}/projects/{p}/production/outputs/{fake}/accept", {}),
                                 "prod_download": ("GET", f"/api/brands/{b}/projects/{p}/production/outputs/{fake}/download", None),
                                 "ed_download": ("GET", f"/api/brands/{b}/projects/{p}/editing/deliverables/{fake}/download", None)}.items():
            st, e = approve_via_preview(self.call, u, bd) if name == "plan_approve" else self.call(m, u, bd)  # F4-D.4 I5d
            refusals[name] = (st, "unconfirmed details" in (e or {}).get("error", ""))
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/production/outputs/{fake}/review", {})
        refusals["prod_review_not_gated"] = (st, "unconfirmed details" in (e or {}).get("error", ""))
        st, tk = self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks", {"responsibility": "final_approval", "title": "Final approval (fictional)"})
        self.assertEqual(st, 201, tk)
        st, tk = self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks/{tk['id']}/action", {"action": "start", "version": tk["version"]})
        self.assertEqual(st, 200, tk)
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks/{tk['id']}/action", {"action": "complete", "version": tk["version"]})
        refusals["final_approval_task"] = (st, "unconfirmed details" in (e or {}).get("error", ""))
        self.assertEqual(refusals, {"plan_approve": (409, True), "prod_accept": (409, True), "prod_download": (409, True),
                                    "ed_download": (409, True), "prod_review_not_gated": (400, False), "final_approval_task": (409, True)})
        # the founder's explicit "detail confirmed" clears the mark; the gates then pass to their own checks
        st, c = self.call("POST", f"/api/brands/{b}/premise-marks/{item[0]['id']}/clear", {})
        self.assertEqual(st, 200, c)
        self.assertEqual(self.marks(b, p)["blocking"], [])
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/production/outputs/{fake}/accept", {})
        self.assertEqual(st, 404, e)
        st, e = self.call("POST", f"/api/brands/{b}/projects/{p}/office/tasks/{tk['id']}/action", {"action": "complete", "version": tk["version"]})
        self.assertEqual(st, 200, e)
        self.assertEqual(self.call("POST", f"/api/brands/{self.B}/premise-marks/{item[0]['id']}/clear", {})[0], 404)
        self.assertEqual(self.call("GET", f"/api/brands/{self.B}/projects/{p}/premise-marks")[0], 404)
        EVID.mkdir(parents=True, exist_ok=True)
        (EVID / "c1_r8_r9_refusals.json").write_text(json.dumps(refusals, indent=1) + "\n")

    # ---------- R4 / R6
    def test_r4_r6_routing_and_work_package(self):
        b, p = self.ws(plan=True)
        cid = self.conv(b, project=p)
        _, m = self.talk(b, cid, MENU, f2c(specialists=[("script", "Instagram caption")]))
        g = self.get(b, cid)
        umid = [x for x in g["messages"] if x["role"] == "user"][-1]["id"]
        base = f"/api/brands/{b}/projects/{p}/agency"
        st, s0 = self.call("POST", base + "/suggest", {"conversation_id": cid, "message_id": umid, "reply_message_id": m["id"]})
        self.assertEqual(st, 200, s0)
        self.assertEqual((s0["ai_suggested"], s0["ai_held"]["state"]), ([], "held"))
        body = {"conversation_id": cid, "message_id": umid, "responsibilities": ["script"]}
        st, e = self.call("POST", base + "/requests", body)
        self.assertEqual(st, 409, e)
        self.assertIn("held", e["error"])
        self.resolve(b, m["hold"]["premises"][0]["hold_id"], action="placeholder")
        st, s1 = self.call("POST", base + "/suggest", {"conversation_id": cid, "message_id": umid, "reply_message_id": m["id"]})
        self.assertEqual([x["key"] for x in s1["ai_suggested"]], ["script"])
        st, wr = self.call("POST", base + "/requests", body)
        self.assertEqual(st, 201, wr)
        mk = self.marks(b, p)["marks"]
        tid = next(x["ref_id"] for x in mk if x["ref_table"] == "office_tasks")
        self.assertEqual(sorted((x["ref_table"], x["state"]) for x in mk), [("office_tasks", "placeholder"), ("work_requests", "placeholder")])
        st, pkg = self.call("GET", f"/api/brands/{b}/projects/{p}/office/tasks/{tid}/package")
        self.assertEqual(st, 200, pkg)
        self.assertEqual([(x["detail"], x["state"]) for x in pkg["premise_marks"]], [("new winter menu", "placeholder")])
        st, _, txt = self.c.raw("GET", f"/api/brands/{b}/projects/{p}/office/tasks/{tid}/package.txt")
        self.assertIn(b"CONTAINS UNCONFIRMED DETAILS (placeholders, not facts): new winter menu", txt)
        # R6 held: a task carrying a held mark never leaves in a work package (mark placed directly: no route creates one)
        cid2 = self.conv(b, project=p)
        _, m2 = self.talk(b, cid2, "Draft a reel script announcing our weekend pottery workshop.", f2c())
        db = self.db()
        db.execute("INSERT INTO premise_marks (id, brand_id, project_id, hold_id, ref_table, ref_id, created_at) VALUES (?,?,?,?,?,?,?)",
                   ("pm_" + "a" * 16, b, p, m2["hold"]["premises"][0]["hold_id"], "office_tasks", tid, "2026-12-12T00:00:00.000+00:00"))
        db.close()
        st, e = self.call("GET", f"/api/brands/{b}/projects/{p}/office/tasks/{tid}/package")
        self.assertEqual(st, 409, e)
        self.assertEqual(self.c.raw("GET", f"/api/brands/{b}/projects/{p}/office/tasks/{tid}/package.txt")[0], 409)


if __name__ == "__main__":
    unittest.main()

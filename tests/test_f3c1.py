"""F3-C.1 premise provenance and regression closeout (docs/F3C1_ACCEPTANCE.md; criteria and fixtures committed before code).
FICTIONAL data; fixture runtime replies and pasted fixture text only: NOT AI, no network beyond 127.0.0.1, no spend."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fictional import HALDEN  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402

from cw import grounding as gr  # noqa: E402
from cw import holds  # noqa: E402
from cw.conversations import Conversations  # noqa: E402
from cw.runtime import Runtime  # noqa: E402
from cw.store import NotFound, Store  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIX = json.loads((ROOT / "tests/fixtures/f3c1_provenance_fixtures.json").read_text())
AMEND = json.loads((ROOT / "tests/fixtures/f3c1_amendment_a1.json").read_text())
OUT = ROOT / "evidence" / "f3c1"
U = {"intent": "execute", "deliverable": "caption", "exclusions": [], "constraints": [], "user_material": []}
SCENE_ID = {"F1": "sc_f3c1aa01", "F2": "sc_f3c1aa02"}


def f2c(reply="A fictional reply.", bridge=None, understanding=None):
    return json.dumps({"contract": "f2c-1", **({"bridge": bridge} if bridge else {}), "understanding": understanding or dict(U),
                       "needs": [], "reply": reply, "claims": [], "specialists": []})


def scene(key):
    it = FIX["plan_items"][key]
    return {"id": SCENE_ID[key], "title": it["title"], "voiceover": it["voiceover"], "on_screen_text": "", "visual": it["visual"],
            "duration_s": it["duration_s"], "origin": "founder"}


def add_op(oid, key, voiceover=None):
    it = FIX["plan_items"][key]
    return {"id": oid, "op": "add", "section": "scenes", "item": {"title": it["title"], "voiceover": voiceover or it["voiceover"],
                                                                   "on_screen_text": "", "visual": it["visual"], "duration_s": it["duration_s"]}}


class F3c1Unit(unittest.TestCase):
    def test_d0_r4_unchanged(self):
        base = json.loads((OUT / "r4_baseline.json").read_text())["results"]
        d = tempfile.mkdtemp(prefix="cw-f3c1-r4-")
        s = Store(d + "/cw.sqlite3")
        b = s.create_brand(copy.deepcopy(HALDEN))["id"]
        p = s.create_project(b, {"name": "Provenance test (fictional)", "summary": "", "status": "active", "creative_direction": ""})["id"]
        with s._conn() as c:
            led = gr.ledger(s, c, b, p)
        now = [{"text": r["text"], "premises": gr.premises(r["text"], led)} for r in base]
        self.assertEqual(now, base)
        self.assertEqual(len(base), 32)
        for cse in AMEND["cases"]:
            self.assertEqual([[x["phrase"], x["status"]] for x in gr.premises(cse["text"], led)], cse["r4"], cse["id"])


class F3c1Server(StructuredEnv, unittest.TestCase):
    results = []

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.B = cls.call_cls("POST", "/api/brands", dict(copy.deepcopy(HALDEN), name="Halden Provenance (fictional)"))["id"]
        cls.B1 = cls.call_cls("POST", "/api/brands", dict(copy.deepcopy(HALDEN), name="Halden Other (fictional)"))["id"]
        cls.P = {}

    @classmethod
    def call_cls(cls, method, path, body=None):
        st, d = cls.c.call(method, path, body)
        assert st in (200, 201), (st, d)
        return d

    # ---------- setup helpers
    def project(self, b, name):
        p = self.call("POST", f"/api/brands/{b}/projects", {"name": name})[1]["id"]
        pl = self.call("POST", f"/api/brands/{b}/projects/{p}/planning/plans", {"from": "new"})[1]
        return p, pl

    def save(self, b, p, pl, scenes):
        ct = pl["content"]
        ct["script"]["scenes"] = scenes
        st, d = self.call("PUT", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}",
                          {"revision": pl["revision"], "deliverables": pl["deliverables"], "content": ct})
        self.assertEqual(st, 200, d)
        return d

    def get_plan(self, b, p, pl):
        return self.call("GET", f"/api/brands/{b}/projects/{p}/planning/plans/{pl['id']}")[1]

    def accept_ai(self, b, p, ops):
        cid = self.conv(b, project=p)
        self.queue(json.dumps({"request_id": "{request_id}", "summary": "Scenes (test fixture, not AI).", "ops": ops}))
        st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages",
                          {"text": "Propose scenes (fictional).", "assistance": "propose", "task": "script"})
        self.assertIn(st, (200, 201), d)
        pid = [m for m in d["messages"] if m["role"] == "assistant"][-1]["proposal_id"]
        pr = self.call("GET", f"/api/brands/{b}/projects/{p}/proposals/{pid}")[1]
        st, r = self.call("POST", f"/api/brands/{b}/projects/{p}/proposals/{pid}/accept",
                          {"plan_revision": pr["request"]["plan_revision"], "selected": [{"op": o["id"]} for o in ops]})
        self.assertEqual(st, 200, r)
        return r["plan"]

    def projects(self):
        if self.P:
            return self.P
        B = self.B
        p1, pl = self.project(B, "Provenance P1 (fictional)")
        pl = self.save(B, p1, pl, [scene("F1"), scene("F2")])
        pl = self.accept_ai(B, p1, [add_op("op1", "A1"), add_op("op2", "A2", FIX["plan_items"]["A2"]["voiceover_proposed"])])
        for s in pl["content"]["script"]["scenes"]:
            if s["voiceover"] == FIX["plan_items"]["A2"]["voiceover_proposed"]:
                s["voiceover"] = FIX["plan_items"]["A2"]["voiceover"]
        pl = self.save(B, p1, pl, pl["content"]["script"]["scenes"])
        origins = {s["voiceover"]: s["origin"] for s in pl["content"]["script"]["scenes"]}
        self.assertEqual([origins[FIX["plan_items"][k]["voiceover"]] for k in ("F1", "F2", "A1", "A2")],
                         ["founder", "founder", "ai_proposal", "ai_proposal_edited"])
        p2, _ = self.project(B, "Provenance P2 (fictional)")
        pl2 = self.accept_ai(B, p2, [add_op("op1", "A1")])
        self.assertEqual([s["origin"] for s in pl2["content"]["script"]["scenes"]], ["ai_proposal"])
        p3, pl3 = self.project(B, "Provenance P3 (fictional)")
        pl3 = self.save(B, p3, pl3, [scene("F1")])
        st, d = self.call("POST", f"/api/brands/{B}/projects/{p3}/planning/plans/{pl3['id']}/discard", {"revision": pl3["revision"]})
        self.assertEqual(st, 200, d)
        q1, plb = self.project(self.B1, "Other workspace project (fictional)")
        self.save(self.B1, q1, plb, [scene("F2")])
        F3c1Server.P = {"P1": (B, p1), "P2": (B, p2), "P3": (B, p3), "B1": (self.B1, q1),
                        "workspace-level conversation": (B, None), "P1, a new conversation": (B, p1)}
        return self.P

    # ---------- one turn through either transport
    def turn(self, where, text, transport, reply=None, understanding=None):
        b, p = self.projects()[where]
        cid = self.conv(b, project=p)
        return self.turn_in(b, cid, text, transport, reply, understanding)

    def turn_in(self, b, cid, text, transport, reply=None, understanding=None):
        if transport == "integrated":
            self.queue(f2c(reply or "A fictional reply.", understanding=understanding))
            st, d = self.call("POST", f"/api/brands/{b}/conversations/{cid}/messages", {"text": text, "assistance": "discuss"})
        else:
            t = self.export(cid, text, b=b)
            raw = f2c(reply or "A fictional reply.", {"turn": t["turn"]["id"], "revision": t["turn"]["revision"]}, understanding)
            st, d = self.reply(cid, t["turn"]["id"], raw, b=b)
        self.assertIn(st, (200, 201), d)
        m = [x for x in d["messages"] if x["role"] == "assistant"][-1]
        return b, cid, m

    def outcome(self, m):
        held = [x["phrase"] for x in ((m.get("hold") or {}).get("premises") or []) if x["state"] == "held"]
        prov = (m.get("grounding") or {}).get("premise_provenance") or []
        rows = len([r for r in self.db().execute("SELECT id FROM premise_holds WHERE message_id=?", (m["id"],))])
        return held, prov, rows

    def check_prov(self, prov, expected, pid):
        got = []
        for e in prov:
            ref = e.get("ref") or e.get("scope")
            got.append([e["phrase"], e["provenance"], ref])
        want = []
        for phrase, kind, ref in expected:
            if kind == "founder_creative_material":
                key, field = ref.split(".")
                want.append([phrase, kind, f"/script/{SCENE_ID[key]}/{field}"])
            elif kind == "founder_record_reference":
                want.append([phrase, kind, "/" + ref])
            else:
                want.append([phrase, kind, ref])
        ok = len(got) == len(want) and all(g[0] == w[0] and g[1] == w[1] and (g[2] == w[2] or (g[2] or "").endswith(w[2]))
                                           for g, w in zip(got, want))
        if ok and pid:
            ok = all(g[2] == "this message only" or g[2].startswith("plan:") for g in got)
        return ok, got

    # ---------- D1/D2/D3/D5: all cases, every listed transport
    def test_d1_d2_d3_d5_fixture_cases(self):
        n_facts0 = self.db().execute("SELECT count(*) FROM workspace_facts WHERE brand_id=?", (self.B,)).fetchone()[0]
        self.assertEqual(n_facts0, 0)
        res, n_payload0 = [], len(self.payloads())
        v02_rows = {}
        for cse in FIX["cases"] + AMEND["cases"]:
            if cse["id"] == "V15":
                continue  # its own test (steps)
            for tr in cse["transports"]:
                kw = {}
                if cse["id"] == "V11":
                    kw = {"reply": "Confirmed: 'our own shore' is the founder's own script, a verified fact (fictional).",
                          "understanding": {**U, "user_material": ["Scene 1 is the founder's own script; 'own shore' is confirmed"]}}
                b, cid, m = self.turn(cse["where"], cse["text"], tr, **kw)
                held, prov, rows = self.outcome(m)
                pok, got = self.check_prov(prov, cse["provenance"], True)
                ok = held == cse["held"] and pok and rows == len(cse["held"])
                if cse["id"] in ("V02", "V11"):
                    v02_rows[(cse["id"], tr)] = [{k: r[k] for k in ("premise_no", "phrase", "head", "mods", "root_id", "resolution",
                                                                     "fact_id", "placeholder_at", "confirmed_at", "discarded_at")}
                                                 for r in self.db().execute("SELECT * FROM premise_holds WHERE message_id=?", (m["id"],))]
                if "then" in cse:
                    _, _, m2 = self.turn(cse["then"]["where"], cse["then"]["text"], tr)
                    h2, _, r2 = self.outcome(m2)
                    ok = ok and h2 == cse["then"]["held"] and r2 == 1
                res.append({"id": cse["id"], "transport": tr, "held": held, "provenance": got, "rows": rows, "pass": ok})
        n_facts = self.db().execute("SELECT count(*) FROM workspace_facts WHERE brand_id IN (?,?)", (self.B, self.B1)).fetchone()[0]
        payload_leak = sum("premise_provenance" in json.dumps(x) for x in self.payloads()[n_payload0:])
        d3 = all(v02_rows[("V11", t)] == v02_rows[("V02", t)] for t in ("integrated", "bridge"))
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "d1_provenance_fixtures.json").write_text(json.dumps({
            "fixtures": FIX["version"], "amendment": AMEND["version"], "runtime": "test fixture / pasted fixture text (not AI)",
            "results": res, "failed": [r for r in res if not r["pass"]], "facts_created": n_facts, "d3_rows_identical": d3,
            "payloads_with_premise_provenance": payload_leak}, indent=1, ensure_ascii=False))
        self.assertEqual([r for r in res if not r["pass"]], [])
        self.assertEqual(len({r["id"] for r in res}), 21)  # V01-V22 without V15 (own test)
        self.assertEqual((n_facts, payload_leak, d3), (0, 0, True))

    # ---------- D4: existing hold preserved after the script is recorded
    def test_d4_existing_hold_preserved(self):
        B = self.B
        p4, pl = self.project(B, "Provenance P4 (fictional)")
        pl = self.save(B, p4, pl, [scene("F2")])
        text = FIX["cases"][0]["text"]
        cid = self.conv(B, project=p4)
        _, _, m1 = self.turn_in(B, cid, text, "integrated")
        held, _, rows = self.outcome(m1)
        self.assertEqual((held, rows), (["own shore"], 1))
        row0 = dict(self.db().execute("SELECT * FROM premise_holds WHERE message_id=?", (m1["id"],)).fetchone())
        self.save(B, p4, self.get_plan(B, p4, pl), [scene("F1"), scene("F2")])
        self.assertEqual(dict(self.db().execute("SELECT * FROM premise_holds WHERE id=?", (row0["id"],)).fetchone()), row0)
        g = self.call("GET", f"/api/brands/{B}/conversations/{cid}")[1]
        self.assertEqual(next(m for m in g["messages"] if m["id"] == m1["id"])["hold"]["state"], "held")
        _, _, m2 = self.turn_in(B, cid, text, "integrated")
        rows2 = [dict(r) for r in self.db().execute("SELECT * FROM premise_holds WHERE message_id=?", (m2["id"],))]
        self.assertEqual([(r["root_id"], r["phrase"]) for r in rows2], [(row0["id"], "own shore")])  # inherited, no own row
        self.assertEqual(m2["hold"]["state"], "held")
        # DISCLOSED DEVIATION (docs/F3C1_ACCEPTANCE.md Results; dev_run_4.txt kept): fixture V15 step 3 predicted a provenance
        # entry here. Actual: R4 (unchanged) treats "own shore" as known from the earlier user turn of this conversation, so the
        # second turn has no premise and no provenance entry; the hold outcome (inherited, held) is as predicted.
        u2 = [m for m in self.call("GET", f"/api/brands/{B}/conversations/{cid}")[1]["messages"] if m["role"] == "user"][-1]
        self.assertEqual(u2["grounding"]["premises"], [])
        self.assertNotIn("premise_provenance", m2["grounding"] or {})
        st, e = self.call("POST", f"/api/brands/{B}/conversations/{cid}/messages",
                          {"text": "Propose one scene.", "assistance": "propose", "task": "script"})
        self.assertEqual(st, 409, e)  # R2 still refuses while the root is held
        self.assertEqual(self.call("POST", f"/api/brands/{B}/premise-holds/{row0['id']}/resolve", {"action": "placeholder"})[0], 200)
        g = self.call("GET", f"/api/brands/{B}/conversations/{cid}")[1]
        self.assertEqual([m["hold"]["state"] for m in g["messages"] if m["id"] in (m1["id"], m2["id"])], ["placeholder", "placeholder"])

    # ---------- D8: the two F3-C isolation defects (regression tests)
    def test_d8_isolation_regressions(self):
        A, X = self.B, self.B1
        p1 = self.projects()["P1"][1]
        cid = self.conv(A, project=p1)
        self.queue('{"contract": "f2c-1", "reply": "half"')  # unreadable: retry is possible in A
        st, d = self.call("POST", f"/api/brands/{A}/conversations/{cid}/messages", {"text": "Write an Instagram caption for our new winter menu.",
                                                                                    "assistance": "discuss"})
        self.assertIn(st, (200, 201), d)
        mid = [m for m in d["messages"] if m["role"] == "assistant"][-1]["id"]
        hid = [r[0] for r in self.db().execute("SELECT id FROM premise_holds WHERE message_id=?", (mid,))][0]
        n = len(self.payloads())
        # with a runtime (this server)
        self.assertEqual(self.call("POST", f"/api/brands/{X}/conversations/{cid}/messages/{mid}/retry", {})[0], 404)
        for body in ({"action": "nonsense"}, {"bogus": 1}, {"action": "placeholder"},
                     {"action": "confirm", "category": "offering", "subject": "winter menu", "statement": "Fictional."}):
            self.assertEqual(self.call("POST", f"/api/brands/{X}/premise-holds/{hid}/resolve", body)[0], 404, body)
        self.assertEqual(len(self.payloads()), n)
        # without a runtime (same database, unconfigured runtime)
        store = Store(self.tmp / "data" / "cw.sqlite3")
        cv = Conversations(store, Runtime())
        self.assertFalse(cv.runtime.config)
        with self.assertRaises(NotFound):
            cv.retry(X, cid, mid)
        for body in ({"bogus": 1}, {"action": "placeholder"}):
            with self.assertRaises(NotFound):
                holds.resolve(store, X, hid, body)
        row = dict(self.db().execute("SELECT * FROM premise_holds WHERE id=?", (hid,)).fetchone())
        self.assertIsNone(row["resolution"])


if __name__ == "__main__":
    unittest.main()

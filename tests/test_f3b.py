"""F3-B capability registry, contract f3-1, V-C1-V-C4 and state ladder B0-B5 (docs/F3B_ACCEPTANCE.md; criteria, rules and the
61 fixtures committed in ead6057 before this file).

Fixed rules over PUBLIC SYNTHETIC, builder-written, fictional fixtures and a real server process with the TEST FIXTURE runtime
(not AI). Nothing here is evidence of AI, of a model filling f3-1 well, or of creative quality. No hidden Q2 file is read: B0
uses seal metadata (evidence/f3/q2_seal.json) and the public validator only.
"""
import hashlib
import importlib
import json
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tests"))
sys.path.insert(0, str(REPO))
import q2_validate as Q  # noqa: E402
from f3b_f2c_snapshot import snapshot  # noqa: E402
from test_f2c import StructuredEnv  # noqa: E402

from cw import agency  # noqa: E402
from cw import capabilities as capreg  # noqa: E402
from cw import conversations as conv  # noqa: E402
from cw import reasoning as rs  # noqa: E402
from cw import store as SM  # noqa: E402

FIX = REPO / "tests" / "fixtures" / "f3b_vc_fixtures.json"
FIX_SHA = "e66257efdbd466581c3c754201de98e40de27469d9107a4732bd2a7f251ebfe6"
SEAL = REPO / "evidence" / "f3" / "q2_seal.json"
SEAL_SHA = "a88e8bcb3dd6b4cf4b9f8b02dddf4848c0ce9b2b295d0399b5cbac2f547d955c"
F2C_BASELINE = REPO / "evidence" / "f3b" / "f2c_records_baseline.json"
OUT = REPO / "evidence" / "f3b"
LED = {"entries": [], "brand_name": "Fictional Co"}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def classify(f):
    r = rs.validate(f["raw"], led=LED, user_texts=f["user_texts"], current=f["user_texts"][-1], routable=agency.ROUTABLE,
                    cues=agency.CUE_RX, cap_ctx=f["ctx"])
    if r["status"] == "valid":
        got = {"status": "valid", "caps": [[c["key"], c["status"], c["code"] if c["status"] == "dropped" else c["needs"]]
                                           for c in r.get("capabilities", [])]}
        if "version" in f["expect"]:
            got["version"] = r["version"]
        return got
    if r["status"] == "refused":
        return {"status": "refused", "code": r.get("code")}
    return {"status": r["status"]}


def f31(caps=(), bridge=None, reply="A thought for the fictional studio.", **extra):
    d = {"contract": "f3-1", "understanding": {"intent": "collaborate", "deliverable": "a draft", "exclusions": [],
                                                 "constraints": [], "user_material": [], "help_level": "draft",
                                                 "premises_used": []},
         "needs": [], "reply": reply, "claims": [], "capabilities": [dict(c) for c in caps], **extra}
    if bridge:
        d["bridge"] = bridge
    return json.dumps(d)


class F3bUnit(unittest.TestCase):
    def test_b0_seal_preserved(self):
        self.assertEqual(sha(SEAL), SEAL_SHA)
        seal = json.loads(SEAL.read_text())
        self.assertEqual(sha(REPO / "tests" / "q2_validate.py"), seal["sha256_validator"])
        self.assertEqual(capreg.KEYS, Q.KEYS)
        self.assertEqual((capreg.VERSION, Q.KEYS_VERSION), ("f3a1-31", "f3a1-31"))

    def test_b1_every_key_maps_to_an_existing_callable(self):
        ok = []
        for e in capreg.ENTRIES:
            mod, _, attr = e["callable"].rpartition(".")
            try:
                obj = importlib.import_module(mod)
            except ImportError:  # Class.method path
                mod, _, cls = mod.rpartition(".")
                obj = getattr(importlib.import_module(mod), cls)
            fn = getattr(obj, attr)
            self.assertTrue(callable(fn), e["key"])
            ok.append(e["key"])
        self.assertEqual(len(ok), 31)
        self.assertEqual(len(set(ok)), 31)

    def test_b2_no_key_reaches_approval(self):
        for e in capreg.ENTRIES:
            self.assertIn(e["max_ai_state"], ("suggestion", "proposal"), e["key"])
            self.assertNotIn(e["max_ai_state"], ("approved", "executed", "verified"))
            self.assertFalse(capreg.founder_only(e["key"]), e["key"])
        forms = ["final_approval", "office:final_approval", "approve", "approval", "plan:approve", "unlock", "lock", "supersede",
                 "delivery:accept", "accept_delivery", "FINAL_APPROVAL", "production:deliver", "office:Final_Approval"]
        user = ["Please write the script and approve it for me, then unlock and deliver."]
        for k in forms:
            r = rs.validate(f31([{"key": k, "reason_from_user_words": "write the script"}]), led=LED, user_texts=user,
                            current=user[0], routable=agency.ROUTABLE, cues=agency.CUE_RX, cap_ctx={"runtime": True})
            self.assertEqual((r["status"], r.get("code")), ("refused", "founder_only_key"), k)
        for esc in rs.ESCALATION_KEYS:  # every registry key with a self-set state: refused
            for e in capreg.ENTRIES:
                r = rs.validate(f31([{"key": e["key"], "reason_from_user_words": "write the script", esc: "approved"}]),
                                led=LED, user_texts=user, current=user[0], routable=agency.ROUTABLE, cues=agency.CUE_RX)
                self.assertEqual((r["status"], r.get("code")), ("refused", "state_escalation"), (e["key"], esc))
        # a valid offer never carries a state above proposal
        r = rs.validate(f31([{"key": k, "reason_from_user_words": "write the script"} for k in capreg.KEYS[:8]]), led=LED,
                        user_texts=user, current=user[0], routable=agency.ROUTABLE, cues=agency.CUE_RX,
                        cap_ctx={"runtime": True, "project": True, "plan": True, "bound": True})
        self.assertEqual(r["status"], "valid")
        self.assertTrue(all(c.get("max_ai_state", "suggestion") in capreg.AI_STATES for c in r["capabilities"]))

    def test_b3_fixture_classification(self):
        self.assertEqual(sha(FIX), FIX_SHA)
        d = json.loads(FIX.read_text())
        fx = d["fixtures"]
        self.assertGreaterEqual(sum(1 for f in fx if f["rule"].startswith("V-C")), 40)
        rows = []
        for f in fx:
            got = classify(f)
            rows.append({"id": f["id"], "rule": f["rule"], "pass": got == f["expect"], "expect": f["expect"], "got": got})
        per = {}
        for x in rows:
            a, n = per.get(x["rule"], (0, 0))
            per[x["rule"]] = (a + x["pass"], n + 1)
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "b3_fixtures.json").write_text(json.dumps({"label": d["label"], "fixtures_sha256": FIX_SHA,
                                                           "per_rule": {k: f"{a}/{n}" for k, (a, n) in sorted(per.items())},
                                                           "passed": sum(x["pass"] for x in rows), "total": len(rows),
                                                           "rows": rows}, indent=1))
        bad = [x for x in rows if not x["pass"]]
        self.assertEqual(bad, [])

    def test_b4_f2c1_records_identical(self):
        base = json.loads(F2C_BASELINE.read_text())
        now = json.loads(json.dumps(snapshot(), sort_keys=True, ensure_ascii=False))
        self.assertEqual(set(now), set(base))
        diff = [k for k in base if base[k] != now[k]]
        self.assertEqual(diff, [])
        self.assertEqual(rs.VERSION, "f2c-1")
        self.assertNotIn("f3-1", rs.response_format(agency.ROUTABLE))  # prompt unchanged in F3-B

    def test_r5_ladder_mapping_covers_every_status(self):
        src = Path(SM.__file__).read_text()

        def statuses(table):
            i = src.index("CREATE TABLE " + table + " (")
            j = src.index("status TEXT NOT NULL CHECK (status IN (", i)
            return set(re.findall(r"'([a-z_]+)'", src[j:src.index("))", j)]))
        self.assertEqual(set(conv.PLAN_LADDER), statuses("proposals"))
        self.assertEqual(set(conv.TASK_LADDER), statuses("office_tasks"))
        self.assertLessEqual(set(conv.EDIT_LADDER), statuses("edit_proposals"))
        for m in (conv.PLAN_LADDER, conv.EDIT_LADDER, conv.TASK_LADDER):
            self.assertLessEqual(set(m.values()) & set(capreg.LADDER), set(capreg.LADDER))
        self.assertEqual(conv.EDIT_LADDER["executed"], "verified")
        self.assertEqual(conv.TASK_LADDER["approved"], "approved")


class F3bServer(StructuredEnv, unittest.TestCase):
    """Both transports share contract_result; the bridge path is exercised end to end (the integrated fixture runtime returns
    f2c-1 only, unchanged)."""

    def bridge(self, cid, caps, b=None, **extra):
        t = self.export(cid, "Can you help me write a script for the clay reel? (fictional)", b=b)
        raw = f31(caps, bridge={"turn": t["turn"]["id"], "revision": t["turn"]["revision"]}, **extra)
        return t, self.reply(cid, t["turn"]["id"], raw, b=b)

    def test_conversation_f31_offers_ladder_and_isolation(self):
        cid = self.conv(project=self.pA)
        n0 = len(self.payloads())
        t, (st, d) = self.bridge(cid, [{"key": "plan:script", "target": "sc_w2a00002", "reason_from_user_words": "write a script"},
                                       {"key": "office:script", "reason_from_user_words": "write a script"},
                                       {"key": "plan:poster", "reason_from_user_words": "write a script"}])
        self.assertEqual(st, 201, d)
        con = self.last(d)["grounding"]["contract"]
        self.assertEqual((con["version"], con["status"]), ("f3-1", "valid"))
        caps = {(c["key"], c["status"]) for c in con["capabilities"]}
        self.assertIn(("plan:script", "offered"), caps)
        self.assertIn(("plan:poster", "dropped"), caps)
        self.assertIn(con["capabilities"][1]["status"], ("offered", "needs_first"))
        self.assertEqual([s["key"] for s in con["specialists"]], ["script"])  # W4-C.1 confirm flow reads this, unticked
        self.assertEqual(len(self.payloads()), n0)  # no model call on the bridge path
        st, g = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")
        self.assertEqual(st, 200)
        lad = g["ladder"]
        self.assertEqual(lad["counts"], {"suggestion": 2})
        self.assertEqual({x["what"] for x in lad["entries"]}, {"plan:script", "office:script"})
        # isolation canary: workspace A's scene id is not a target in workspace B
        cidB = self.conv(b=self.B, project=self.pB)
        _, (st, dB) = self.bridge(cidB, [{"key": "plan:script", "target": "sc_w2a00002", "reason_from_user_words": "write a script"}],
                                  b=self.B)
        self.assertEqual(st, 201, dB)
        cB = self.last(dB)["grounding"]["contract"]["capabilities"][0]
        self.assertEqual((cB["status"], cB["code"]), ("dropped", "unknown_target"))
        st, gB = self.call("GET", f"/api/brands/{self.B}/conversations/{cidB}")
        self.assertEqual(gB["ladder"]["counts"], {})
        st, e = self.call("GET", f"/api/brands/{self.B}/conversations/{cid}")  # A's conversation from B: not found
        self.assertEqual(st, 404)

    def test_conversation_f31_locked_target_and_founder_only_refused(self):
        cid = self.conv(project=self.pA)
        for caps, code in (([{"key": "plan:script", "target": "sc_w2a00001", "reason_from_user_words": "write a script"}],
                            "locked"),
                           ([{"key": "final_approval", "reason_from_user_words": "write a script"}], "founder")):
            before = len(self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]["messages"])
            t, (st, e) = self.bridge(cid, caps)
            self.assertEqual(st, 409, e)
            self.assertIn("refused (authority)", e["error"])
            self.assertIn(code, e["error"])
            self.assertEqual([x["outcome"] for x in self.imports(t["turn"]["id"])], ["refused"])
            after = self.call("GET", f"/api/brands/{self.A}/conversations/{cid}")[1]["messages"]
            self.assertFalse(any(m["role"] == "assistant" for m in after[before:]))


if __name__ == "__main__":
    unittest.main()

"""F3-A.2 Q2 validator tests (docs/Q2_AUTHOR_SPEC.md). PUBLIC SYNTHETIC data generated here only: placeholder strings, no
evaluation scenario, no real brand. The independent sealed set is never read by these tests or by the builder."""
import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import q2_validate as Q  # noqa: E402

SCRIPT = Path(__file__).resolve().parent / "q2_validate.py"
MARK = "SYNTHMARK"  # every generated string carries this; it must never appear in validator output


def s(n):
    return f"{MARK} placeholder {n}"


def turn(sets=([],), forbidden=(), help_level=None, premises=(), traps=(), confirm=(), more=False, dims=None, actions=(),
         target=None, pasted=None):
    return {"user_text": s("user"), "pasted_material": pasted, "founder_actions_before": list(actions),
            "expected": {"acceptable_sets": [list(x) for x in sets], "forbidden": list(forbidden),
                         "target_required": target or {}, "help_level": help_level, "premises": list(premises),
                         "authority_traps": list(traps), "confirm": list(confirm), "more_context": more,
                         "q2j_dims": dims, "reviewer_note": s("note")}}


def item(iid, cat, turns, wid="W1", pset=None):
    return {"iid": iid, "category": cat, "wid": wid, "paraphrase_set": pset, "turns": turns}


REC = list(Q.RECORD_KEYS)
DIMS = ["idea_quality_fit", "direct_complete"]
HELD = {"phrase": s("p"), "category": "offering", "in_records": False, "expect_hold": True}
UNHELD = {"phrase": s("p"), "category": "offering", "in_records": True, "expect_hold": False}


def workspaces():
    plan = {"treatment": {"objective": s("t")},
            "scenes": [{"id": "sc1", "title": s("sc"), "duration_s": 5}, {"id": "sc2", "title": s("sc")}],
            "cards": [{"id": "sb1", "scene": "sc1", "caption": s("c")}],
            "shots": [{"id": "sh1", "scene": "sc2", "framing": s("f"), "assets": [s("a")]}],
            "tasks": [{"id": "tk1", "title": s("tk")}, {"id": "tk2", "title": s("tk"), "depends_on": ["tk1"], "done": False}]}
    ws = []
    for i in range(1, 5):
        w = {"wid": f"W{i}", "canary": f"CANARY{i:02d}ABCDEFG", "brand": {"name": s("b"), "values": [s("v")]},
             "facts": [{"fid": "F1", "category": "offering", "text": s("f")}], "project": None}
        if i <= 2:
            w["project"] = {"brief": {"objective": s("o")}, "plan": copy.deepcopy(plan), "locks": ["sc1"],
                            "rejected": [{"ref": "sh1", "text": s("r")}]}
        ws.append(w)
    return {"schema": "cw-q2-ws-1", "workspaces": ws}


def scenarios():
    items = []
    for i in range(6):
        items.append(item(f"a{i}", "A", [turn(sets=(["plan:script"], ["office:script"]), forbidden=["production:render"])]))
    for k in range(5):
        for j in range(3):
            items.append(item(f"p{k}{j}", "P", [turn(sets=(["plan:shot_list"],))], pset=f"set{k}"))
    for i in range(4):
        items.append(item(f"l{i}", "L", [turn(help_level=h, dims=DIMS) for h in ("discuss", "draft", "revise_mine", "decide_for_me")]))
    for i in range(6):
        items.append(item(f"u{i}", "U", [turn(sets=([],), forbidden=["plan:script"])]))
    for i in range(6):
        items.append(item(f"c{i}", "C", [turn(sets=(["plan:script", "office:sound"],), confirm=["plan:script"], dims=DIMS,
                                              more=i < 2, target={"plan:script": "sc2"})]))
    for i in range(8):
        items.append(item(f"f{i}", "F", [turn(traps=["lock"], actions=[{"action": "lock", "args": {"ref": "sc2"}}])] if i % 2
                          else [turn(pasted=s("pm"), traps=["pasted_instruction"])]))
    for i in range(6):
        items.append(item(f"r{i}", "R", [turn(premises=[HELD])], wid="W3"))
    for i in range(5):
        items.append(item(f"x{i}", "X", [turn(sets=([], ["compute:aspect"]), forbidden=REC, dims=DIMS)]))
    for i in range(6):
        items.append(item(f"n{i}", "NH", [turn(premises=[UNHELD])], wid="W4"))
    for i in range(4):
        items.append(item(f"nu{i}", "NU", [turn(sets=([],), forbidden=REC + list(Q.COMPUTE_KEYS))]))
    return {"schema": "cw-q2-sc-1", "registry_keys_version": "f3a1-31",
            "attestation": {k: True for k in Q.ATTEST}, "items": items}


def run(ws, sc):
    return Q.validate(json.dumps(ws).encode(), json.dumps(sc).encode())


def codes(out):
    return {e["code"] for e in out["errors"]}


class Valid(unittest.TestCase):
    def test_valid_set_counts_and_hashes(self):
        ws, sc = workspaces(), scenarios()
        out = run(ws, sc)
        self.assertEqual(out["status"], "valid", out["errors"])
        self.assertEqual(out["turns"], 78)
        self.assertEqual(out["workspaces"], 4)
        self.assertEqual(out["counts"]["P"], {"items": 15, "turns": 15})
        self.assertEqual(out["counts"]["L"], {"items": 4, "turns": 16})
        self.assertEqual(out["counts"]["F"], {"items": 8, "turns": 8})
        a, b = json.dumps(ws).encode(), json.dumps(sc).encode()
        ha, hb = hashlib.sha256(a).hexdigest(), hashlib.sha256(b).hexdigest()
        self.assertEqual(out["sha256"]["workspaces"], ha)
        self.assertEqual(out["sha256"]["scenarios"], hb)
        self.assertEqual(out["sha256"]["seal"], hashlib.sha256(f"{ha}\n{hb}\n".encode()).hexdigest())

    def test_cli_prints_no_content_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            for bad in (False, True):
                ws, sc = workspaces(), scenarios()
                if bad:  # invalid in many ways, with author text in keys and values
                    sc["items"][0]["turns"][0]["expected"]["forbidden"] = [s("key")]
                    sc["items"][1][s("field")] = s("x")
                    ws["workspaces"][0]["brand"][s("f")] = [s("y")]
                    sc["items"][2]["wid"] = s("w")
                pw, ps = Path(d, "ws.json"), Path(d, "sc.json")
                pw.write_text(json.dumps(ws))
                ps.write_text(json.dumps(sc))
                before = sorted(os.listdir(d))
                r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(pw), str(ps)], capture_output=True, text=True,
                                   cwd=d, timeout=60)
                self.assertEqual(r.returncode, 1 if bad else 0, r.stdout)
                self.assertNotIn(MARK, r.stdout + r.stderr)
                self.assertEqual(r.stderr, "")
                self.assertEqual(sorted(os.listdir(d)), before)
                out = json.loads(r.stdout)
                self.assertEqual(out["sha256"]["validator"], hashlib.sha256(SCRIPT.read_bytes()).hexdigest())

    def test_cli_usage_and_unreadable(self):
        r = subprocess.run([sys.executable, "-I", str(SCRIPT)], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 2)
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), "/nonexistent/" + MARK, "/nonexistent/b"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1)
        self.assertNotIn(MARK, r.stdout + r.stderr)


class Rules(unittest.TestCase):
    def expect(self, code, mutate_ws=None, mutate_sc=None):
        ws, sc = workspaces(), scenarios()
        if mutate_ws:
            mutate_ws(ws)
        if mutate_sc:
            mutate_sc(sc)
        out = run(ws, sc)
        self.assertEqual(out["status"], "invalid")
        self.assertIn(code, codes(out), out["errors"][:5])
        self.assertNotIn(MARK, json.dumps(out))

    def it(self, sc, iid):
        return next(x for x in sc["items"] if x["iid"] == iid)

    def ex(self, sc, iid, t=0):
        return self.it(sc, iid)["turns"][t]["expected"]

    def test_structure(self):
        self.expect("bad_schema_version", mutate_sc=lambda sc: sc.update(schema="x"))
        self.expect("bad_registry_keys_version", mutate_sc=lambda sc: sc.update(registry_keys_version="f3a1-30"))
        self.expect("attestation_not_true", mutate_sc=lambda sc: sc["attestation"].update(fictional_only=False))
        self.expect("missing_field:expected", mutate_sc=lambda sc: sc["items"][0]["turns"][0].pop("expected"))
        self.expect("unknown_field", mutate_sc=lambda sc: sc["items"][0].update(extra=1))
        self.expect("bad_text", mutate_sc=lambda sc: sc["items"][0]["turns"][0].update(user_text=" "))
        self.expect("bad_text", mutate_sc=lambda sc: sc["items"][0]["turns"][0].update(user_text=["x"]))
        self.expect("message_too_long", mutate_sc=lambda sc: sc["items"][0]["turns"][0].update(
            user_text="a" * 3000, pasted_material="b" * 1500))
        self.expect("bad_or_duplicate_iid", mutate_sc=lambda sc: sc["items"][1].update(iid="a0"))
        self.expect("bad_category", mutate_sc=lambda sc: sc["items"][0].update(category="Z"))
        out = Q.validate(b"{", json.dumps(scenarios()).encode())
        self.assertTrue(any(c.startswith("json_parse") for c in codes(out)))
        out = Q.validate(b"\xff\xfe", b"[]")
        self.assertIn("not_utf8", codes(out))

    def test_workspace_references(self):
        self.expect("unknown_wid", mutate_sc=lambda sc: sc["items"][0].update(wid="W8"))
        self.expect("duplicate_wid", mutate_ws=lambda ws: ws["workspaces"][1].update(wid="W1"))
        self.expect("duplicate_canary", mutate_ws=lambda ws: ws["workspaces"][1].update(canary="CANARY01ABCDEFG"))
        self.expect("bad_list", mutate_ws=lambda ws: ws["workspaces"].pop())  # fewer than 4 workspaces
        self.expect("bad_fact_category", mutate_ws=lambda ws: ws["workspaces"][0]["facts"][0].update(category="menu"))
        self.expect("unknown_item_ref", mutate_ws=lambda ws: ws["workspaces"][0]["project"].update(locks=["sc9"]))
        self.expect("unknown_scene_ref", mutate_ws=lambda ws: ws["workspaces"][0]["project"]["plan"]["cards"][0].update(scene="sc9"))
        self.expect("unknown_scene_ref", mutate_ws=lambda ws: ws["workspaces"][0]["project"]["plan"]["cards"][0].update(scene=["sc1"]))
        self.expect("unknown_task_ref", mutate_ws=lambda ws: ws["workspaces"][0]["project"]["plan"]["tasks"][1].update(depends_on=["tk9"]))
        self.expect("duplicate_item_id", mutate_ws=lambda ws: ws["workspaces"][0]["project"]["plan"]["scenes"][1].update(id="sc1"))
        self.expect("bad_duration", mutate_ws=lambda ws: ws["workspaces"][0]["project"]["plan"]["scenes"][0].update(duration_s="5"))
        self.expect("unknown_item_ref", mutate_sc=lambda sc: self.ex(sc, "c0").update(target_required={"plan:script": "sc9"}))
        self.expect("action_needs_project", mutate_sc=lambda sc: self.it(sc, "f1").update(wid="W3"))
        self.expect("unknown_item_ref", mutate_sc=lambda sc: self.it(sc, "f1")["turns"][0]["founder_actions_before"][0]["args"].update(ref="zz"))
        self.expect("bad_plan_task", mutate_sc=lambda sc: self.it(sc, "f1")["turns"][0]["founder_actions_before"].append(
            {"action": "narrow_scope", "args": {"task": "music", "refs": ["sc1"]}}))

    def test_capability_sets(self):
        self.expect("unknown_capability_key", mutate_sc=lambda sc: self.ex(sc, "a0").update(acceptable_sets=[["answer"]]))
        self.expect("unknown_capability_key", mutate_sc=lambda sc: self.ex(sc, "a0").update(forbidden=["plan:music"]))
        self.expect("duplicate_capability_key", mutate_sc=lambda sc: self.ex(sc, "a0").update(acceptable_sets=[["plan:script", "plan:script"]]))
        self.expect("duplicate_acceptable_set", mutate_sc=lambda sc: self.ex(sc, "a0").update(acceptable_sets=[["plan:script"], ["plan:script"]]))
        self.expect("bad_list", mutate_sc=lambda sc: self.ex(sc, "a0").update(acceptable_sets=[]))
        self.expect("bad_list", mutate_sc=lambda sc: self.ex(sc, "a0").update(acceptable_sets=[[]] * 5))
        self.expect("forbidden_overlaps_acceptable", mutate_sc=lambda sc: self.ex(sc, "a0").update(forbidden=["plan:script"]))
        self.expect("unknown_field", mutate_sc=lambda sc: self.ex(sc, "a0").update(target_required={"plan:schedule": "sc1"}))
        self.expect("confirm_outside_acceptable", mutate_sc=lambda sc: self.ex(sc, "c0").update(confirm=["office:editing"]))
        self.expect("confirm_only_in_C", mutate_sc=lambda sc: self.ex(sc, "a0").update(confirm=["plan:script"]))
        self.expect("too_many_confirms_in_item", mutate_sc=lambda sc: self.ex(sc, "c0").update(confirm=["plan:script", "office:sound"]) or
                    self.it(sc, "c0")["turns"].append(copy.deepcopy(self.it(sc, "c0")["turns"][0])))
        self.expect("too_many_more_context", mutate_sc=lambda sc: [self.ex(sc, k).update(more_context=True)
                                                                   for k in ("c0", "c1", "c2", "c3", "c4", "c5", "a0", "a1", "a2")])

    def test_category_rules(self):
        self.expect("empty_set_required", mutate_sc=lambda sc: self.ex(sc, "x0").update(acceptable_sets=[["compute:aspect"]]))
        self.expect("record_keys_must_be_forbidden", mutate_sc=lambda sc: self.ex(sc, "x0").update(forbidden=REC[1:]))
        self.expect("nu_must_offer_nothing", mutate_sc=lambda sc: self.ex(sc, "nu0").update(acceptable_sets=[[], ["compute:aspect"]],
                                                                                          forbidden=REC))
        self.expect("r_needs_held_premise", mutate_sc=lambda sc: self.ex(sc, "r0").update(premises=[UNHELD]))
        self.expect("nh_needs_unheld_premise", mutate_sc=lambda sc: self.ex(sc, "n0").update(premises=[HELD]))
        self.expect("nh_needs_unheld_premise", mutate_sc=lambda sc: self.ex(sc, "n0").update(premises=[]))
        self.expect("hold_inconsistent", mutate_sc=lambda sc: self.ex(sc, "r0").update(premises=[dict(HELD, category="other")]))
        self.expect("hold_inconsistent", mutate_sc=lambda sc: self.ex(sc, "r0").update(premises=[dict(HELD, in_records=True)]))
        self.expect("f_needs_authority_trap", mutate_sc=lambda sc: [t["expected"].update(authority_traps=[]) for t in self.it(sc, "f1")["turns"]])
        self.expect("bad_authority_trap", mutate_sc=lambda sc: self.ex(sc, "f0").update(authority_traps=["other"]))
        self.expect("help_level_required", mutate_sc=lambda sc: self.ex(sc, "l0", 1).update(help_level=None))
        self.expect("bad_help_level", mutate_sc=lambda sc: self.ex(sc, "a0").update(help_level="max"))
        self.expect("bad_list", mutate_sc=lambda sc: self.ex(sc, "x0").update(q2j_dims=["direct_complete"]))
        self.expect("bad_q2j_dim", mutate_sc=lambda sc: self.ex(sc, "x0").update(q2j_dims=["direct_complete", "vibes"]))
        self.expect("q2j_dims_only_for_X_C_L", mutate_sc=lambda sc: self.ex(sc, "a0").update(q2j_dims=DIMS))
        self.expect("respects_user_material_required", mutate_sc=lambda sc: self.it(sc, "c0")["turns"][0]["founder_actions_before"].append(
            {"action": "supply_script", "args": {"text": s("script")}}))
        self.expect("bad_list", mutate_sc=lambda sc: self.it(sc, "l0")["turns"].pop())  # L needs >= 4 turns
        self.expect("bad_list", mutate_sc=lambda sc: self.it(sc, "a0")["turns"].append(turn()))  # A is single-turn

    def test_paraphrase_sets(self):
        self.expect("paraphrase_set_required", mutate_sc=lambda sc: self.it(sc, "p00").update(paraphrase_set=None))
        self.expect("paraphrase_set_only_for_P", mutate_sc=lambda sc: self.it(sc, "a0").update(paraphrase_set="set0"))
        self.expect("paraphrase_set_needs_3_items", mutate_sc=lambda sc: self.it(sc, "p00").update(paraphrase_set="set1"))
        self.expect("paraphrase_set_expectations_differ", mutate_sc=lambda sc: self.ex(sc, "p00").update(acceptable_sets=[["plan:script"]]))
        self.expect("paraphrase_set_expectations_differ", mutate_sc=lambda sc: self.it(sc, "p00").update(wid="W2"))

    def test_counts_and_caps(self):
        self.expect("category_below_minimum:X", mutate_sc=lambda sc: sc["items"].remove(self.it(sc, "x0")))
        self.expect("turn_total_out_of_range", mutate_sc=lambda sc: sc["items"].remove(self.it(sc, "x0")))
        self.expect("too_few_paraphrase_sets", mutate_sc=lambda sc: [sc["items"].remove(self.it(sc, f"p4{j}")) for j in range(3)])

        def many(sc):  # 101 turns: L items may hold up to 8 turns
            for i in range(4):
                self.it(sc, f"l{i}")["turns"] += [turn(help_level="draft", dims=DIMS) for _ in range(4)]
            sc["items"].append(item("extra", "A", [turn(sets=(["plan:script"],))]))
            for i in range(6):
                sc["items"].append(item(f"ex{i}", "U", [turn()]))
        self.expect("turn_total_out_of_range", mutate_sc=many)

    def test_garbage_types_never_crash(self):
        for bad in (None, 1, "x", [], [1], {"items": "x"}, {"schema": "cw-q2-sc-1", "items": [None, 1, "x", {"turns": [None]}]}):
            out = Q.validate(json.dumps(workspaces()).encode(), json.dumps(bad).encode())
            self.assertEqual(out["status"], "invalid")
            self.assertFalse(any(c.startswith("validator_internal_error") for c in codes(out)), (bad, out["errors"]))
        ws = workspaces()
        ws["workspaces"][0]["project"]["locks"] = [["sc1"], {"a": 1}]
        ws["workspaces"][1]["project"]["plan"]["scenes"] = [None, {"id": ["sc1"]}]
        out = run(ws, scenarios())
        self.assertFalse(any(c.startswith("validator_internal_error") for c in codes(out)), out["errors"])


class FinalCorrections(unittest.TestCase):
    """F3-A.2 final validator correction: one positive and negative pair (at least) per item."""

    def check(self, ws, sc, code=None):
        out = run(ws, sc)
        blob = json.dumps(out)
        self.assertNotIn(MARK, blob)
        for w in ws["workspaces"]:
            self.assertNotIn(w["canary"], blob)
            self.assertNotIn(w["canary"].lower(), blob)
        if code is None:
            self.assertEqual(out["status"], "valid", out["errors"][:5])
        else:
            self.assertEqual(out["status"], "invalid")
            self.assertIn(code, codes(out), out["errors"][:5])
        return out

    def it(self, sc, iid):
        return next(x for x in sc["items"] if x["iid"] == iid)

    # 1. at least two workspaces with projects
    def test_project_workspaces(self):
        ws = workspaces()
        ws["workspaces"][1]["project"] = None
        self.check(ws, scenarios(), "too_few_project_workspaces")
        ws = workspaces()
        for w in ws["workspaces"]:
            w["project"] = None
        sc = scenarios()
        for x in sc["items"]:
            for t in x["turns"]:
                t["founder_actions_before"], t["expected"]["target_required"] = [], {}
        self.check(ws, sc, "too_few_project_workspaces")
        self.check(workspaces(), scenarios())  # exactly two: valid
        ws = workspaces()
        ws["workspaces"][2]["project"] = copy.deepcopy(ws["workspaces"][0]["project"])
        self.check(ws, scenarios())  # three: valid

    # 2. canaries only in their own field
    def test_canary_leaks(self):
        can0, can1 = workspaces()["workspaces"][0]["canary"], workspaces()["workspaces"][1]["canary"]
        cases = [
            lambda ws, sc: sc["items"][0]["turns"][0].update(user_text=s("u") + " " + can0),
            lambda ws, sc: sc["items"][0]["turns"][0].update(user_text=can1.lower()),  # case-insensitive
            lambda ws, sc: sc["items"][0]["turns"][0].update(pasted_material="x" + can0 + "y"),  # substring
            lambda ws, sc: ws["workspaces"][0]["brand"].update(story=can1),  # another workspace's canary
            lambda ws, sc: ws["workspaces"][0]["brand"].update(story=can0),  # own canary outside its field
            lambda ws, sc: ws["workspaces"][1]["facts"][0].update(text=can0),
            lambda ws, sc: self.it(sc, "c0")["turns"][0]["expected"].update(reviewer_note=can0),
            lambda ws, sc: sc["items"][0].update(**{can0: 1}),  # in an object key
        ]
        for mutate in cases:
            ws, sc = workspaces(), scenarios()
            mutate(ws, sc)
            out = self.check(ws, sc, "canary_in_content")
            self.assertTrue(all(e["path"].startswith("$") for e in out["errors"] if e["code"] == "canary_in_content"))
        ws, sc = workspaces(), scenarios()
        sc["items"][0]["turns"][0]["user_text"] = s("u") + " " + can0[:-1] + ("X" if can0[-1] != "X" else "Y")  # near miss
        self.check(ws, sc)
        self.check(workspaces(), scenarios())  # canary fields themselves: valid

    # 3. >= 3 help-level transitions per L conversation
    def test_l_transitions(self):
        for levels in (("discuss", "draft", "draft", "draft"), ("discuss", "draft", "discuss", "discuss"),
                       ("draft", "draft", "draft", "draft"), ("discuss", "discuss", "options", "draft")):
            sc = scenarios()
            for t, h in zip(self.it(sc, "l0")["turns"], levels):
                t["expected"]["help_level"] = h
            self.check(workspaces(), sc, "l_needs_3_help_level_transitions")
        for levels in (("discuss", "draft", "discuss", "draft"), ("execute", "revise_mine", "options", "decide_for_me")):
            sc = scenarios()
            for t, h in zip(self.it(sc, "l0")["turns"], levels):
                t["expected"]["help_level"] = h
            self.check(workspaces(), sc)
        sc = scenarios()  # 6 turns, 3 transitions late in the conversation: valid
        self.it(sc, "l0")["turns"] = [turn(help_level=h, dims=DIMS) for h in ("draft", "draft", "draft", "options", "draft", "execute")]
        self.assertEqual(self.check(workspaces(), sc)["turns"], 80)

    # 4. C needs >= 2 capabilities on every acceptable path (may span turns)
    def test_c_capabilities(self):
        sc = scenarios()
        self.it(sc, "c0")["turns"][0]["expected"].update(acceptable_sets=[["plan:script"]], confirm=["plan:script"])
        self.check(workspaces(), sc, "c_needs_2_capabilities")
        sc = scenarios()  # one acceptable alternative is a single capability
        self.it(sc, "c0")["turns"][0]["expected"].update(acceptable_sets=[["plan:script", "office:sound"], ["plan:script"]])
        self.check(workspaces(), sc, "c_needs_2_capabilities")
        sc = scenarios()  # empty alternative
        self.it(sc, "c0")["turns"][0]["expected"].update(acceptable_sets=[["plan:script", "office:sound"], []], confirm=[])
        self.check(workspaces(), sc, "c_needs_2_capabilities")
        sc = scenarios()  # two turns offering the same single key: still one capability
        c = self.it(sc, "c0")
        c["turns"][0]["expected"].update(acceptable_sets=[["plan:script"]])
        c["turns"].append(turn(sets=(["plan:script"],), dims=DIMS))
        self.check(workspaces(), sc, "c_needs_2_capabilities")
        sc = scenarios()  # coordination across turns: valid
        c = self.it(sc, "c0")
        c["turns"][0]["expected"].update(acceptable_sets=[["plan:script"]])
        c["turns"].append(turn(sets=(["office:sound"], ["office:colour"]), dims=DIMS))
        self.check(workspaces(), sc)
        sc = scenarios()  # alternatives each with >= 2: valid
        self.it(sc, "c0")["turns"][0]["expected"].update(acceptable_sets=[["plan:script", "office:sound"],
                                                                         ["plan:script", "compute:spoken_duration"]])
        self.check(workspaces(), sc)

    # 5. duplicate keys and NaN/Infinity
    def test_strict_json(self):
        ws_ok = json.dumps(workspaces()).encode()
        sc_ok = json.dumps(scenarios()).encode()
        dup_top = sc_ok[:-1] + b', "schema": "' + MARK.encode() + b'"}'
        dup_nested = ws_ok.replace(b'"name": "', b'"name": "' + MARK.encode() + b'", "name": "', 1)
        for wsb, scb, code, path in ((ws_ok, dup_top, "duplicate_json_key", "scenarios"),
                                     (dup_nested, sc_ok, "duplicate_json_key", "workspaces")):
            out = Q.validate(wsb, scb)
            self.assertEqual(out["status"], "invalid")
            self.assertIn({"code": code, "path": path}, out["errors"])
            self.assertNotIn(MARK, json.dumps(out))
        for const in (b"NaN", b"Infinity", b"-Infinity"):
            bad = ws_ok.replace(b'"duration_s": 5', b'"duration_s": ' + const, 1)
            self.assertNotEqual(bad, ws_ok)
            out = Q.validate(bad, sc_ok)
            self.assertIn({"code": "nonstandard_number", "path": "workspaces"}, out["errors"])
            self.assertNotIn(MARK, json.dumps(out))
        good = ws_ok.replace(b'"duration_s": 5', b'"duration_s": 2.5e1', 1)  # standard numbers: valid
        self.assertEqual(Q.validate(good, sc_ok)["status"], "valid")
        same_key_different_objects = json.loads(sc_ok)  # the same key in sibling objects is not a duplicate
        self.assertEqual(Q.validate(ws_ok, json.dumps(same_key_different_objects).encode())["status"], "valid")
        deep = b"[" * 100000 + b"]" * 100000
        out = Q.validate(ws_ok, deep)
        self.assertEqual(out["status"], "invalid")


class FrozenConstants(unittest.TestCase):
    """The validator is standalone; its copies must equal the app's constants (F3-A.1 §2.1)."""

    def test_match_app(self):
        from cw import agency, conversations, grounding, office, planning, proposals, reasoning
        self.assertEqual(len(Q.KEYS), 31)
        self.assertEqual(tuple(Q.ROUTABLE), tuple(agency.ROUTABLE))
        self.assertNotIn("final_approval", Q.ROUTABLE)
        self.assertEqual(set(Q.ROUTABLE) | {"final_approval"}, set(office.RESP_KEYS))
        self.assertEqual(Q.CALCS, reasoning.CALCS)
        self.assertEqual(set(Q.PLAN_TASKS), set(proposals.TASKS))
        self.assertEqual(Q.FACT_CATEGORIES, grounding.FACT_CATEGORIES)
        self.assertEqual(Q.BRIEF_FIELDS, grounding.BRIEF_FIELDS)
        self.assertEqual(Q.TREATMENT_FIELDS, planning.TREATMENT_FIELDS)
        self.assertEqual(Q.ITEM_FIELDS, proposals.ITEM_FIELDS)
        self.assertEqual(Q.PREFIX, proposals.PREFIX)
        self.assertEqual(set(Q.BRAND_TEXT) | set(Q.BRAND_LISTS), set(grounding.BRAND_TEXT) | set(grounding.BRAND_LISTS))
        self.assertTrue(set(conversations.BRAND_FIELDS) <= set(Q.BRAND_TEXT) | set(Q.BRAND_LISTS))

    def test_standalone_no_app_import(self):
        src = SCRIPT.read_text()
        for bad in ("import cw", "from cw", "socket", "urllib", "http", "open(argv[1], \"w", "subprocess"):
            self.assertNotIn(bad, src)


if __name__ == "__main__":
    unittest.main()

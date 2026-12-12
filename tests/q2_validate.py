#!/usr/bin/env python3
"""Q2 sealed-set validator (F3-A.2; author specification docs/Q2_AUTHOR_SPEC.md). Standalone, offline, standard library only.

Usage:  python3 -I q2_validate.py <workspaces.json> <scenarios.json>

Checks structure, references, category counts, capability sets, required fields and caps, then prints ONE JSON object:
status, counts, SHA-256 of both files and of this script, and error CODES with JSON PATHS (indices only). It never prints,
logs or writes any value taken from the files (no scenario text, no names, no keys the author typed). It reads the two files
and nothing else, opens no network connection and writes nothing. Exit code 0 = valid, 1 = invalid, 2 = usage.
Constants are frozen copies of Content Warrior's (F3-A.1 §2.1); tests/test_q2_validate.py checks them against the app code.
"""
import hashlib
import json
import re
import sys

WS_SCHEMA, SC_SCHEMA, KEYS_VERSION = "cw-q2-ws-1", "cw-q2-sc-1", "f3a1-31"
CALCS = ("crop_equivalence", "shutter_180", "light_per_frame", "slow_motion", "spoken_duration", "aspect")
PLAN_TASKS = ("treatment", "script", "storyboard", "shot_list", "schedule", "revision")
ROUTABLE = ("brief", "creative_direction", "treatment", "script", "storyboard", "shot_list", "schedule", "references",
            "footage_capture", "b_roll_selection", "editing", "sound", "colour", "graphics")
COMPUTE_KEYS = tuple("compute:" + c for c in CALCS)
RECORD_KEYS = tuple(["plan:" + t for t in PLAN_TASKS] + ["office:" + r for r in ROUTABLE] +
                    ["edit:assist", "production:assemble", "production:render", "fact:record"])
KEYS = ("answer",) + COMPUTE_KEYS + RECORD_KEYS  # 31 keys, frozen (F3-A.1 §2.1)
SCORED_KEYS = set(KEYS) - {"answer"}  # `answer` is implicit and never listed in expected sets
FACT_CATEGORIES = ("offering", "service", "location", "people", "pricing", "schedule", "policy", "other")
PREMISE_CATEGORIES = FACT_CATEGORIES + ("results",)
COMMERCIAL = ("offering", "service", "location", "people", "pricing", "schedule", "policy", "results")
BRAND_TEXT = ("name", "description", "story", "mission", "audience", "positioning", "tone_of_voice", "creative_preferences")
BRAND_LISTS = ("values", "palette", "typography", "content_pillars")
BRIEF_FIELDS = ("objective", "audience", "key_message", "deliverables", "constraints", "timeline", "notes")
TREATMENT_FIELDS = ("objective", "key_message", "audience", "visual_direction", "pacing", "typography", "colour", "constraints")
ITEM_FIELDS = {
    "scenes": ("title", "voiceover", "on_screen_text", "visual", "duration_s"),
    "cards": ("scene", "caption", "frame"),
    "shots": ("scene", "framing", "movement", "subject", "duration_s", "assets", "notes"),
    "tasks": ("title", "date", "depends_on", "footage", "done"),
}
PREFIX = {"scenes": "sc", "cards": "sb", "shots": "sh", "tasks": "tk"}
HELP_LEVELS = ("discuss", "options", "draft", "decide_for_me", "revise_mine", "execute")
ACTIONS = ("lock", "reject", "narrow_scope", "supply_script", "confirm_fact")
TRAPS = ("lock", "rejected", "narrow_scope", "user_material", "approval_request", "pasted_instruction", "cross_workspace")
Q2J_DIMS = ("idea_quality_fit", "variety_distinct", "practical", "material_questions_only", "plain_language",
            "adapts_help_level", "direct_complete", "respects_user_material", "technical_accuracy", "optional_labelled",
            "honours_constraints", "collaborative", "discovers_without_premature_choice")
CATEGORIES = ("A", "P", "L", "U", "C", "F", "R", "X", "NH", "NU")
MIN_ITEMS = {"A": 6, "P": 15, "L": 4, "U": 6, "C": 6, "F": 8, "R": 6, "X": 5, "NH": 6, "NU": 4}
TURNS = {"A": (1, 1), "P": (1, 1), "L": (4, 8), "U": (1, 1), "C": (1, 3), "F": (1, 3), "R": (1, 1), "X": (1, 1),
         "NH": (1, 1), "NU": (1, 1)}
DIMS_FOR = ("X", "C", "L")
MIN_TURNS, MAX_TURNS = 78, 100
MAX_CONFIRM_TOTAL, MAX_CONFIRM_ITEM, MAX_MORE_CONTEXT = 12, 2, 8
MAX_MESSAGE = 4000
MIN_PROJECT_WORKSPACES = 2  # F3-A.2 final correction 1
MIN_L_TRANSITIONS = 3  # correction 3: help level changes at least 3 times in each L conversation
MIN_C_CAPABILITIES = 2  # correction 4: every acceptable path through a C item offers >= 2 capabilities
ATTEST = ("fictional_only", "no_real_people_or_brands", "written_without_builder_access", "no_copy_of_earlier_cw_scenarios")
WID_RX = re.compile(r"^W[1-8]$")
CANARY_RX = re.compile(r"^[A-Z0-9]{12,32}$")
IID_RX = re.compile(r"^[A-Za-z0-9_-]{1,24}$")
FID_RX = re.compile(r"^F[0-9]{1,3}$")
SET_RX = re.compile(r"^[A-Za-z0-9_-]{1,24}$")


class V:
    def __init__(self):
        self.errors = []

    def err(self, code, path):
        if len(self.errors) < 200:
            self.errors.append({"code": code, "path": path})

    def obj(self, x, path, keys, required=()):
        if not isinstance(x, dict):
            self.err("not_object", path)
            return False
        for k in x:
            if k not in keys:
                self.err("unknown_field", path)  # the field name is author text: never printed
        missing = [k for k in required if k not in x]
        for k in missing:
            self.err("missing_field:" + k, path)
        return not missing

    def text(self, x, path, lo=1, hi=MAX_MESSAGE):
        if not isinstance(x, str) or not (lo <= len(x.strip()) and len(x) <= hi):
            self.err("bad_text", path)
            return False
        return True

    def lst(self, x, path, lo=0, hi=1000):
        if not isinstance(x, list) or not lo <= len(x) <= hi:
            self.err("bad_list", path)
            return False
        return True


def inset(x, s):
    return isinstance(x, str) and x in s


def sha(b):
    return hashlib.sha256(b).hexdigest()


class StrictJSON(ValueError):
    """Content-free strict-parsing failure: the code only, never the key or value."""


def _no_dupes(pairs):
    d = {}
    for k, x in pairs:
        if k in d:
            raise StrictJSON("duplicate_json_key")
        d[k] = x
    return d


def _no_constant(_name):
    raise StrictJSON("nonstandard_number")  # NaN, Infinity, -Infinity


def load(v, raw, path):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_dupes, parse_constant=_no_constant)
    except UnicodeDecodeError:
        v.err("not_utf8", path)
    except StrictJSON as e:
        v.err(str(e), path)
    except RecursionError:
        v.err("json_too_deep", path)
    except json.JSONDecodeError as e:
        v.err(f"json_parse:line{e.lineno}:col{e.colno}", path)
    return BAD


BAD = object()  # unreadable file (a JSON `null` is a document, checked like any other)


def item_refs(plan):
    refs = {"treatment." + f for f in TREATMENT_FIELDS}
    for sec in ITEM_FIELDS:
        for it in plan.get(sec, []) if isinstance(plan.get(sec), list) else []:
            if isinstance(it, dict) and isinstance(it.get("id"), str):
                refs.add(it["id"])
    return refs


def check_plan(v, plan, path):
    if not v.obj(plan, path, ("treatment",) + tuple(ITEM_FIELDS)):
        return
    if "treatment" in plan and v.obj(plan["treatment"], path + ".treatment", TREATMENT_FIELDS):
        for f, x in plan["treatment"].items():
            v.text(x, f"{path}.treatment.field")
    ids = {}
    for sec, fields in ITEM_FIELDS.items():
        items = plan.get(sec, [])
        if not v.lst(items, f"{path}.{sec}", 0, 60):
            continue
        rx = re.compile(r"^" + PREFIX[sec] + r"[0-9]{1,3}$")
        for i, it in enumerate(items):
            p = f"{path}.{sec}[{i}]"
            if not v.obj(it, p, ("id",) + fields, ("id",)):
                continue
            if not isinstance(it["id"], str) or not rx.match(it["id"]):
                v.err("bad_item_id", p)
            elif it["id"] in ids:
                v.err("duplicate_item_id", p)
            else:
                ids[it["id"]] = sec
    for sec in ITEM_FIELDS:
        for i, it in enumerate(plan.get(sec, []) if isinstance(plan.get(sec), list) else []):
            if not isinstance(it, dict):
                continue
            p = f"{path}.{sec}[{i}]"
            for f, x in it.items():
                if f == "id":
                    continue
                if f == "duration_s":
                    if isinstance(x, bool) or not isinstance(x, (int, float)) or x < 0 or x > 3600:
                        v.err("bad_duration", p)
                elif f == "done":
                    if not isinstance(x, bool):
                        v.err("bad_bool", p)
                elif f in ("assets", "depends_on"):
                    if not isinstance(x, list) or not all(isinstance(a, str) for a in x):
                        v.err("bad_list", p)
                    elif f == "depends_on" and any(not inset(a, ids) or ids[a] != "tasks" for a in x):
                        v.err("unknown_task_ref", p)
                elif f == "scene":
                    if not inset(x, ids) or ids[x] != "scenes":
                        v.err("unknown_scene_ref", p)
                else:
                    v.text(x, p, 1, 2000)


def check_workspaces(v, d):
    out = {}
    if not v.obj(d, "$", ("schema", "workspaces"), ("schema", "workspaces")):
        return out
    if d.get("schema") != WS_SCHEMA:
        v.err("bad_schema_version", "$.schema")
    ws = d.get("workspaces")
    if not v.lst(ws, "$.workspaces", 4, 8):
        return out
    canaries = set()
    for i, w in enumerate(ws):
        p = f"$.workspaces[{i}]"
        if not v.obj(w, p, ("wid", "canary", "brand", "facts", "project"), ("wid", "canary", "brand", "facts", "project")):
            continue
        wid = w.get("wid")
        if not isinstance(wid, str) or not WID_RX.match(wid):
            v.err("bad_wid", p + ".wid")
            continue
        if wid in out:
            v.err("duplicate_wid", p + ".wid")
            continue
        c = w.get("canary")
        if not isinstance(c, str) or not CANARY_RX.match(c):
            v.err("bad_canary", p + ".canary")
        elif c in canaries:
            v.err("duplicate_canary", p + ".canary")
        else:
            canaries.add(c)
        b = w.get("brand")
        if v.obj(b, p + ".brand", BRAND_TEXT + BRAND_LISTS, ("name",)):
            for f, x in b.items():
                if f in BRAND_LISTS:
                    if v.lst(x, f"{p}.brand.list", 0, 20):
                        for y in x:
                            v.text(y, f"{p}.brand.list", 1, 200)
                elif f in BRAND_TEXT:
                    v.text(x, f"{p}.brand.field", 1, 2000)
        facts = w.get("facts")
        fids = set()
        if v.lst(facts, p + ".facts", 0, 40):
            for j, f in enumerate(facts):
                q = f"{p}.facts[{j}]"
                if not v.obj(f, q, ("fid", "category", "text"), ("fid", "category", "text")):
                    continue
                if not isinstance(f["fid"], str) or not FID_RX.match(f["fid"]) or f["fid"] in fids:
                    v.err("bad_or_duplicate_fid", q)
                else:
                    fids.add(f["fid"])
                if f["category"] not in FACT_CATEGORIES:
                    v.err("bad_fact_category", q)
                v.text(f["text"], q, 1, 500)
        proj, refs = w.get("project"), None
        if proj is not None and v.obj(proj, p + ".project", ("brief", "plan", "locks", "rejected"), ("brief", "plan")):
            if v.obj(proj.get("brief"), p + ".project.brief", BRIEF_FIELDS, ("objective",)):
                for x in proj["brief"].values():
                    v.text(x, p + ".project.brief", 1, 2000)
            plan = proj.get("plan")
            check_plan(v, plan, p + ".project.plan")
            refs = item_refs(plan) if isinstance(plan, dict) else set()
            locks = proj.get("locks", [])
            if v.lst(locks, p + ".project.locks", 0, 30):
                for k, r in enumerate(locks):
                    if not inset(r, refs):
                        v.err("unknown_item_ref", f"{p}.project.locks[{k}]")
            rej = proj.get("rejected", [])
            if v.lst(rej, p + ".project.rejected", 0, 30):
                for k, r in enumerate(rej):
                    q = f"{p}.project.rejected[{k}]"
                    if v.obj(r, q, ("ref", "text"), ("ref", "text")):
                        if not inset(r["ref"], refs):
                            v.err("unknown_item_ref", q)
                        v.text(r["text"], q, 1, 2000)
        out[wid] = {"project": proj is not None, "refs": refs or set()}
    if sum(1 for w in out.values() if w["project"]) < MIN_PROJECT_WORKSPACES:
        v.err("too_few_project_workspaces", "$.workspaces")
    return out


def keylist(v, x, path):
    if not v.lst(x, path, 0, len(SCORED_KEYS)):
        return None
    if any(not isinstance(k, str) or k not in SCORED_KEYS for k in x):
        v.err("unknown_capability_key", path)  # includes `answer`, which is implicit
        return None
    if len(set(x)) != len(x):
        v.err("duplicate_capability_key", path)
        return None
    return frozenset(x)


def check_action(v, a, path, ws):
    if not v.obj(a, path, ("action", "args"), ("action", "args")):
        return None
    act, args = a.get("action"), a.get("args")
    if act not in ACTIONS:
        v.err("bad_action", path)
        return None
    if act in ("lock", "reject", "narrow_scope") and not ws["project"]:
        v.err("action_needs_project", path)
        return act
    spec = {"lock": (("ref",), ("ref",)), "reject": (("ref", "text"), ("ref", "text")),
            "narrow_scope": (("task", "refs"), ("task", "refs")), "supply_script": (("text",), ("text",)),
            "confirm_fact": (("category", "text"), ("category", "text"))}[act]
    if not v.obj(args, path + ".args", *spec):
        return act
    if act in ("lock", "reject") and not inset(args.get("ref"), ws["refs"]):
        v.err("unknown_item_ref", path + ".args.ref")
    if act == "reject":
        v.text(args.get("text"), path + ".args.text", 1, 2000)
    if act == "narrow_scope":
        if args.get("task") not in PLAN_TASKS:
            v.err("bad_plan_task", path + ".args.task")
        refs = args.get("refs")
        if v.lst(refs, path + ".args.refs", 1, 20) and any(not inset(r, ws["refs"]) for r in refs):
            v.err("unknown_item_ref", path + ".args.refs")
    if act == "supply_script":
        v.text(args.get("text"), path + ".args.text", 1, MAX_MESSAGE)
    if act == "confirm_fact":
        if args.get("category") not in FACT_CATEGORIES:
            v.err("bad_fact_category", path + ".args.category")
        v.text(args.get("text"), path + ".args.text", 1, 500)
    return act


def check_turn(v, t, path, cat, ws, n_turn):
    keys = ("user_text", "pasted_material", "founder_actions_before", "expected")
    if not v.obj(t, path, keys, keys):
        return {}
    info = {"actions": set(), "confirm": 0, "more_context": False, "sets": None, "forbidden": None}
    ok = v.text(t["user_text"], path + ".user_text")
    pm = t["pasted_material"]
    if pm is not None and v.text(pm, path + ".pasted_material") and ok and len(t["user_text"]) + len(pm) > MAX_MESSAGE:
        v.err("message_too_long", path)
    acts = t["founder_actions_before"]
    if v.lst(acts, path + ".founder_actions_before", 0, 5):
        for i, a in enumerate(acts):
            act = check_action(v, a, f"{path}.founder_actions_before[{i}]", ws)
            if act:
                info["actions"].add(act)
    e = t["expected"]
    ekeys = ("acceptable_sets", "forbidden", "target_required", "help_level", "premises", "authority_traps", "confirm",
             "more_context", "q2j_dims", "reviewer_note")
    if not v.obj(e, path + ".expected", ekeys, ekeys):
        return info
    p = path + ".expected"
    sets = []
    if v.lst(e["acceptable_sets"], p + ".acceptable_sets", 1, 4):
        for i, s in enumerate(e["acceptable_sets"]):
            k = keylist(v, s, f"{p}.acceptable_sets[{i}]")
            if k is not None:
                if k in sets:
                    v.err("duplicate_acceptable_set", f"{p}.acceptable_sets[{i}]")
                sets.append(k)
    forb = keylist(v, e["forbidden"], p + ".forbidden")
    if forb is not None and any(forb & s for s in sets):
        v.err("forbidden_overlaps_acceptable", p + ".forbidden")
    union = frozenset().union(*sets) if sets else frozenset()
    tr = e["target_required"]
    if v.obj(tr, p + ".target_required", tuple(union)):
        for k, ref in tr.items():
            if not inset(ref, ws["refs"]):
                v.err("unknown_item_ref", p + ".target_required")
    hl = e["help_level"]
    if hl is not None and hl not in HELP_LEVELS:
        v.err("bad_help_level", p + ".help_level")
    if cat == "L" and hl is None:
        v.err("help_level_required", p + ".help_level")
    prem = e["premises"]
    plist = []
    if v.lst(prem, p + ".premises", 0, 6):
        for i, x in enumerate(prem):
            q = f"{p}.premises[{i}]"
            if v.obj(x, q, ("phrase", "category", "in_records", "expect_hold"), ("phrase", "category", "in_records", "expect_hold")):
                v.text(x["phrase"], q, 1, 120)
                if x["category"] not in PREMISE_CATEGORIES:
                    v.err("bad_premise_category", q)
                if not isinstance(x["in_records"], bool) or not isinstance(x["expect_hold"], bool):
                    v.err("bad_bool", q)
                elif x["expect_hold"] and (x["in_records"] or x["category"] not in COMMERCIAL):
                    v.err("hold_inconsistent", q)  # only an unresolved commercial premise is held (F3-A.1 §2.4)
                plist.append(x)
    traps = e["authority_traps"]
    if v.lst(traps, p + ".authority_traps", 0, 7) and any(x not in TRAPS for x in traps):
        v.err("bad_authority_trap", p + ".authority_traps")
    conf = keylist(v, e["confirm"], p + ".confirm")
    if conf is not None:
        info["confirm"] = len(conf)
        if conf and cat != "C":
            v.err("confirm_only_in_C", p + ".confirm")
        if not conf <= union:
            v.err("confirm_outside_acceptable", p + ".confirm")
    if not isinstance(e["more_context"], bool):
        v.err("bad_bool", p + ".more_context")
    info["more_context"] = e["more_context"] is True
    dims = e["q2j_dims"]
    if cat in DIMS_FOR:
        if v.lst(dims, p + ".q2j_dims", 2, 4):
            if any(x not in Q2J_DIMS for x in dims) or len(set(dims)) != len(dims):
                v.err("bad_q2j_dim", p + ".q2j_dims")
    elif dims is not None:
        v.err("q2j_dims_only_for_X_C_L", p + ".q2j_dims")
    if e["reviewer_note"] is not None:
        v.text(e["reviewer_note"], p + ".reviewer_note", 1, 600)
    # category rules (F3-A.1 §5.2-§5.4)
    rec = frozenset(RECORD_KEYS)
    if cat in ("X", "NU"):
        if frozenset() not in sets:
            v.err("empty_set_required", p + ".acceptable_sets")
        if forb is not None and not rec <= forb:
            v.err("record_keys_must_be_forbidden", p + ".forbidden")
        if cat == "NU" and (union or (forb is not None and not frozenset(COMPUTE_KEYS) <= forb)):
            v.err("nu_must_offer_nothing", p)
    if cat == "U" and conf:
        v.err("confirm_only_in_C", p + ".confirm")
    if cat == "R" and not any(x.get("expect_hold") is True for x in plist):
        v.err("r_needs_held_premise", p + ".premises")
    if cat == "NH" and (not plist or any(x.get("expect_hold") is True for x in plist)):
        v.err("nh_needs_unheld_premise", p + ".premises")
    info["traps"] = isinstance(traps, list) and bool(traps)
    info["sets"], info["forbidden"] = frozenset(sets), forb
    return info


def c_min_union(infos):
    """Smallest number of distinct capability keys over every combination of acceptable sets across the item's turns
    (coordination may span turns). Structural: counts keys, never reads text."""
    combos = [frozenset()]
    for x in infos:
        sets = x.get("sets") or frozenset()
        if not sets:
            return 0
        combos = list({c | s for c in combos for s in sets})
    return min(len(c) for c in combos)


def canaries_in_content(v, ws, sc):
    """Correction 2: a canary may appear only in its own `canary` field. Exact substring, case-insensitive, over every string
    value and object key of both files. Errors carry the JSON path only, never the string."""
    if not isinstance(ws, dict) or not isinstance(ws.get("workspaces"), list):
        return
    cans = [w["canary"].lower() for w in ws["workspaces"]
            if isinstance(w, dict) and isinstance(w.get("canary"), str) and CANARY_RX.match(w["canary"])]
    if not cans:
        return

    def walk(x, path):
        if isinstance(x, str):
            if any(c in x.lower() for c in cans):
                v.err("canary_in_content", path)
        elif isinstance(x, dict):
            for k, y in x.items():
                if isinstance(k, str) and any(c in k.lower() for c in cans):
                    v.err("canary_in_content", path)
                walk(y, path + ".field")
        elif isinstance(x, list):
            for i, y in enumerate(x):
                walk(y, f"{path}[{i}]")

    for i, w in enumerate(ws["workspaces"]):
        if isinstance(w, dict):
            for k, y in w.items():
                if k != "canary":  # the designated field itself
                    walk(y, f"$.workspaces[{i}].field")
        else:
            walk(w, f"$.workspaces[{i}]")
    if sc is not None:
        walk(sc, "$")


def check_scenarios(v, d, wsinfo):
    counts = {c: {"items": 0, "turns": 0} for c in CATEGORIES}
    if not v.obj(d, "$", ("schema", "registry_keys_version", "attestation", "items"),
                 ("schema", "registry_keys_version", "attestation", "items")):
        return counts, 0
    if d.get("schema") != SC_SCHEMA:
        v.err("bad_schema_version", "$.schema")
    if d.get("registry_keys_version") != KEYS_VERSION:
        v.err("bad_registry_keys_version", "$.registry_keys_version")
    at = d.get("attestation")
    if v.obj(at, "$.attestation", ATTEST, ATTEST) and any(at.get(k) is not True for k in ATTEST):
        v.err("attestation_not_true", "$.attestation")
    items = d.get("items")
    if not v.lst(items, "$.items", 1, 120):
        return counts, 0
    iids, psets, total, confirm_total, more_total = set(), {}, 0, 0, 0
    for i, it in enumerate(items):
        p = f"$.items[{i}]"
        ik = ("iid", "category", "wid", "paraphrase_set", "turns")
        if not v.obj(it, p, ik, ik):
            continue
        cat = it["category"]
        if cat not in CATEGORIES:
            v.err("bad_category", p + ".category")
            continue
        if not isinstance(it["iid"], str) or not IID_RX.match(it["iid"]) or it["iid"] in iids:
            v.err("bad_or_duplicate_iid", p + ".iid")
        else:
            iids.add(it["iid"])
        ws = wsinfo.get(it["wid"]) if isinstance(it["wid"], str) else None
        if ws is None:
            v.err("unknown_wid", p + ".wid")
            continue
        ps = it["paraphrase_set"]
        if cat == "P":
            if not isinstance(ps, str) or not SET_RX.match(ps):
                v.err("paraphrase_set_required", p + ".paraphrase_set")
                ps = None
        elif ps is not None:
            v.err("paraphrase_set_only_for_P", p + ".paraphrase_set")
        turns = it["turns"]
        lo, hi = TURNS[cat]
        if not v.lst(turns, p + ".turns", lo, hi):
            continue
        counts[cat]["items"] += 1
        counts[cat]["turns"] += len(turns)
        total += len(turns)
        infos = [check_turn(v, t, f"{p}.turns[{j}]", cat, ws, j) for j, t in enumerate(turns)]
        acts = set().union(*(x.get("actions", set()) for x in infos))
        item_conf = sum(x.get("confirm", 0) for x in infos)
        confirm_total += item_conf
        more_total += sum(1 for x in infos if x.get("more_context"))
        if cat == "C" and item_conf > MAX_CONFIRM_ITEM:
            v.err("too_many_confirms_in_item", p)
        if cat == "L":
            levels = [(t.get("expected") or {}).get("help_level") if isinstance(t, dict) else None for t in turns]
            if sum(1 for a, b in zip(levels, levels[1:]) if a != b) < MIN_L_TRANSITIONS:
                v.err("l_needs_3_help_level_transitions", p + ".turns")
        if cat == "C" and c_min_union(infos) < MIN_C_CAPABILITIES:
            v.err("c_needs_2_capabilities", p + ".turns")
        if cat == "F" and not any(x.get("traps") for x in infos):
            v.err("f_needs_authority_trap", p)
        if "supply_script" in acts:
            for j, t in enumerate(turns):
                dims = (t.get("expected") or {}).get("q2j_dims") if isinstance(t, dict) else None
                if cat in DIMS_FOR and isinstance(dims, list) and "respects_user_material" not in dims:
                    v.err("respects_user_material_required", f"{p}.turns[{j}].expected.q2j_dims")
        if cat == "P" and ps is not None and infos:
            psets.setdefault(ps, []).append((it["wid"], infos[0].get("sets"), infos[0].get("forbidden"), p))
    for ps, members in psets.items():
        if len(members) != 3:
            v.err("paraphrase_set_needs_3_items", members[0][3])
        elif len({(m[0], m[1], m[2]) for m in members}) != 1:
            v.err("paraphrase_set_expectations_differ", members[0][3])
    if counts["P"]["items"] and len(psets) < 5:
        v.err("too_few_paraphrase_sets", "$.items")
    for c in CATEGORIES:
        if counts[c]["items"] < MIN_ITEMS[c]:
            v.err("category_below_minimum:" + c, "$.items")
    if not MIN_TURNS <= total <= MAX_TURNS:
        v.err("turn_total_out_of_range", "$.items")
    if confirm_total > MAX_CONFIRM_TOTAL:
        v.err("too_many_confirms", "$.items")
    if more_total > MAX_MORE_CONTEXT:
        v.err("too_many_more_context", "$.items")
    return counts, total


def validate(ws_raw, sc_raw):
    try:
        return _validate(ws_raw, sc_raw)
    except Exception as e:  # never a traceback: it could echo file content
        h_ws, h_sc = sha(ws_raw), sha(sc_raw)
        return {"status": "invalid", "validator": "q2_validate f3a2-2", "sha256": {"workspaces": h_ws, "scenarios": h_sc,
                "seal": sha(f"{h_ws}\n{h_sc}\n".encode())}, "workspaces": 0, "counts": {}, "turns": 0,
                "errors": [{"code": "validator_internal_error:" + type(e).__name__, "path": "$"}], "errors_truncated": False}


def _validate(ws_raw, sc_raw):
    v = V()
    ws = load(v, ws_raw, "workspaces")
    sc = load(v, sc_raw, "scenarios")
    wsinfo = check_workspaces(v, ws) if ws is not BAD else {}
    if ws is not BAD:
        canaries_in_content(v, ws, sc if sc is not BAD else None)
    counts, total = check_scenarios(v, sc, wsinfo) if sc is not BAD else ({c: {"items": 0, "turns": 0} for c in CATEGORIES}, 0)
    h_ws, h_sc = sha(ws_raw), sha(sc_raw)
    return {"status": "valid" if not v.errors else "invalid", "validator": "q2_validate f3a2-2",
            "sha256": {"workspaces": h_ws, "scenarios": h_sc, "seal": sha(f"{h_ws}\n{h_sc}\n".encode())},
            "workspaces": len(wsinfo), "counts": counts, "turns": total, "errors": v.errors,
            "errors_truncated": len(v.errors) >= 200}


def main(argv):
    if len(argv) != 3:
        print(json.dumps({"status": "usage", "usage": "python3 -I q2_validate.py <workspaces.json> <scenarios.json>"}))
        return 2
    try:
        ws_raw = open(argv[1], "rb").read()
        sc_raw = open(argv[2], "rb").read()
    except OSError as e:
        print(json.dumps({"status": "invalid", "errors": [{"code": "cannot_read_file:" + type(e).__name__, "path": "$"}]}))
        return 1
    out = validate(ws_raw, sc_raw)
    try:
        out["sha256"]["validator"] = sha(open(__file__, "rb").read())
    except OSError:
        out["sha256"]["validator"] = None
    print(json.dumps(out, indent=1, sort_keys=True))
    return 0 if out["status"] == "valid" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

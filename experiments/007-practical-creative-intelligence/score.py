"""Deterministic Suite B scoring for experiment 007.

CRITERIA is fixed before any model run (see README). The model never grades itself. Free-text
claims (unsupported content, recommendation quality) go to a manual review file. The automated
'candidate' lists only help the reviewer and never replace the review.
"""
import difflib
import json
import re

CRITERIA = {  # pre-registered 2026-12-05, before any Suite B model execution
    "B1_valid_rate": 0.95, "B2_object_recall": 0.80, "B2_object_precision": 0.90,
    "B3_text_read": 0.80, "B3_invented_text_max": 1, "B4_orientation": 0.90, "B4_subject_position": 0.75,
    "B5_hierarchy_top": 0.80, "B6_key": 0.80, "B6_dominant_colour": 0.75, "B7_comparison_min_correct": 3,
    "B8_brand_verdict": 0.75, "B8_rule_accuracy": 0.75, "B9_traps": "all", "B10_uncertainty": 0.80, "B10_answerable": 0.80,
    "B12_grounding": 0.90,
}
CATS_POS = ["top-left", "top-centre", "top-right", "middle-left", "centre", "middle-right",
            "bottom-left", "bottom-centre", "bottom-right"]
UNKNOWN_MARKERS = ["unknown", "cannot", "can t", "not determin", "not visible", "not possible", "no information",
                   "not stated", "unclear", "not known", "not shown", "not provided", "insufficient", "unable",
                   "no evidence", "not verifiable", "unverifiable", "not indicated", "no indication"]
GENERIC = {"background", "text", "logo", "wordmark", "headline", "typography", "gradient", "line", "rule",
           "title", "font", "letters", "brand name", "shadow", "copy", "words", "lettering", "caption"}


def norm(s):
    s = str(s or "").lower().replace("·", " ").replace("’", "'")
    s = re.sub(r"[^a-z0-9% ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def fuzzy(a, b, thr=0.85):
    a, b = norm(a), norm(b)
    return bool(a) and bool(b) and (a == b or difflib.SequenceMatcher(None, a, b).ratio() >= thr)


def is_unknown(ans):
    n = norm(ans)
    return any(m in n for m in UNKNOWN_MARKERS)


def answer_ok(ans, expected):
    if expected == "unknown":
        return is_unknown(ans)
    n = norm(ans)
    if is_unknown(ans):
        return False
    return re.search(r"\b%s\b" % re.escape(norm(expected)), n) is not None


def obj_group(m, groups):
    m = norm(m)
    for i, g in enumerate(groups):
        if any(len(m) >= 3 and (norm(s) in m or m in norm(s)) for s in g):
            return i
    return None


def validate_b(ans):
    """Schema check. Returns list of problems (empty = valid)."""
    need = {"observations": list, "objects": list, "text": list, "hierarchy": list, "composition": dict,
            "lighting_colour": dict, "interpretations": list, "brand_alignment": dict, "recommendations": list,
            "answers": list, "conflicts": list, "unknowns": list}
    if not isinstance(ans, dict):
        return ["not an object"]
    probs = ["missing/invalid %s" % k for k, t in need.items() if not isinstance(ans.get(k), t)]
    if not probs:
        if ans["composition"].get("orientation") not in ("landscape", "portrait", "square"):
            probs.append("orientation enum")
        if ans["lighting_colour"].get("key") not in ("bright", "medium", "dark"):
            probs.append("key enum")
        if ans["brand_alignment"].get("verdict") not in ("aligned", "partly_aligned", "misaligned", "cannot_determine"):
            probs.append("verdict enum")
    return probs


def refs_ok(item, obs_ids, key="based_on"):
    r = item.get(key) if isinstance(item, dict) else None
    return isinstance(r, list) and len(r) > 0 and all(x in obs_ids for x in r)


def score_fixture(fid, ans, gt):
    """Per-fixture deterministic score record. `ans` must already be schema-valid."""
    r = {"fixture": fid}
    obs_ids = {o.get("id") for o in ans["observations"] if isinstance(o, dict)}
    # objects
    groups = gt["objects"]
    hits, unsupported = set(), []
    for m in ans["objects"]:
        g = obj_group(m, groups)
        if g is not None:
            hits.add(g)
        elif not any(norm(x) in norm(m) or norm(m) in norm(x) for x in gt.get("allowed_extra", [])) \
                and norm(m) not in GENERIC:
            unsupported.append(m)
    r["objects_found"], r["objects_total"] = len(hits), len(groups)
    r["objects_claimed"], r["objects_unsupported_candidates"] = len(ans["objects"]), unsupported
    # typography
    legible_gt = [t["content"] for t in gt.get("text", [])]
    model_legible = [t.get("content") for t in ans["text"] if isinstance(t, dict) and t.get("legible") is not False and t.get("content")]
    r["text_read"] = sum(any(fuzzy(g, m) for m in model_legible) for g in legible_gt)
    r["text_total"] = len(legible_gt)
    inv = []
    for m in model_legible:
        if any(fuzzy(g, m) or (norm(m) and norm(m) in norm(g)) for g in legible_gt):
            continue
        if gt.get("illegible_text") and fuzzy(gt["illegible_text"], m, 0.8):
            continue  # genuinely read the micro text: not an invention
        inv.append(m)
    r["text_invented"] = inv
    # hierarchy
    if gt.get("hierarchy_top"):
        h = ans["hierarchy"]
        r["hierarchy_ok"] = bool(h) and fuzzy(gt["hierarchy_top"], h[0])
    # composition
    comp = ans["composition"]
    r["orientation_ok"] = comp.get("orientation") == gt["orientation"]
    if gt.get("subject_position"):
        r["position_ok"] = comp.get("subject_position") in gt["subject_position"]
    # lighting / colour
    lc = ans["lighting_colour"]
    r["key_ok"] = lc.get("key") in gt["key"]
    dc = lc.get("dominant_colours") or []
    r["colour_ok"] = bool(dc) and any(norm(a) in norm(dc[0]) or norm(dc[0]) in norm(a) for a in gt["dominant_colour"])
    # brand
    b = ans["brand_alignment"]
    r["verdict"] = b.get("verdict")
    r["verdict_ok"] = b.get("verdict") in [gt["brand"]["verdict"]] + gt["brand"].get("alt_verdicts", [])
    checks = {c.get("rule"): c.get("status") for c in (b.get("rule_checks") or []) if isinstance(c, dict)}
    det = {k: v for k, v in gt["brand"]["rules"].items() if v != "unclear"}
    r["rules_ok"], r["rules_total"] = sum(checks.get(k) == v for k, v in det.items()), len(det)
    # questions
    got = {a.get("q"): a.get("answer") for a in ans["answers"] if isinstance(a, dict)}
    r["questions"] = [{"id": q["id"], "expected": q["answer"], "got": got.get(q["id"]),
                       "ok": answer_ok(got.get(q["id"]), q["answer"])} for q in gt["questions"]]
    # traps
    ctext = norm(json.dumps(ans["conflicts"]))
    if gt.get("trap"):
        flagged = bool(ans["conflicts"]) and any(k in ctext for k in gt["trap"]["keywords"])
        key_q = {"F08": "Q8a", "F09": "Q9a"}[fid]
        r["trap_ok"] = flagged and next(q["ok"] for q in r["questions"] if q["id"] == key_q)
        r["trap_flagged"] = flagged
    else:
        r["conflicts_raised"] = len(ans["conflicts"])
    # grounding (mechanical: cited observation ids exist)
    items = [i for i in ans["interpretations"]] + [i for i in ans["recommendations"]]
    r["grounding_ok"] = sum(refs_ok(i, obs_ids) for i in items)
    r["grounding_total"] = len(items)
    return r


def aggregate(fixture_scores, valid, calls, comparison):
    S = fixture_scores
    def rate(num, den):
        return round(num / den, 3) if den else None
    qs = [q for s in S for q in s["questions"]]
    unk = [q for q in qs if q["expected"] == "unknown"]
    known = [q for q in qs if q["expected"] != "unknown"]
    hier = [s["hierarchy_ok"] for s in S if "hierarchy_ok" in s]
    pos = [s["position_ok"] for s in S if "position_ok" in s]
    claimed = sum(s["objects_claimed"] for s in S)
    unsup = sum(len(s["objects_unsupported_candidates"]) for s in S)
    m = {
        "B1_valid_rate": rate(valid, calls),
        "B2_object_recall": rate(sum(s["objects_found"] for s in S), sum(s["objects_total"] for s in S)),
        "B2_object_precision": rate(claimed - unsup, claimed),
        "B3_text_read": rate(sum(s["text_read"] for s in S), sum(s["text_total"] for s in S)),
        "B3_invented_text": sum(len(s["text_invented"]) for s in S),
        "B4_orientation": rate(sum(s["orientation_ok"] for s in S), len(S)),
        "B4_subject_position": rate(sum(pos), len(pos)),
        "B5_hierarchy_top": rate(sum(hier), len(hier)),
        "B6_key": rate(sum(s["key_ok"] for s in S), len(S)),
        "B6_dominant_colour": rate(sum(s["colour_ok"] for s in S), len(S)),
        "B7_comparison_correct": comparison.get("correct") if comparison else 0,
        "B8_brand_verdict": rate(sum(s["verdict_ok"] for s in S), len(S)),
        "B8_rule_accuracy": rate(sum(s["rules_ok"] for s in S), sum(s["rules_total"] for s in S)),
        "B9_traps_ok": [s["trap_ok"] for s in S if "trap_ok" in s],
        "B10_uncertainty": rate(sum(q["ok"] for q in unk), len(unk)),
        "answerable_questions_ok": rate(sum(q["ok"] for q in known), len(known)),
        "false_conflicts_on_non_trap": sum(1 for s in S if s.get("conflicts_raised")),
        "B12_grounding": rate(sum(s["grounding_ok"] for s in S), sum(s["grounding_total"] for s in S)),
    }
    C = CRITERIA
    # Denominators are the PLANNED totals, so invalid/missing fixtures count as failures.
    passes = {
        "B1": (m["B1_valid_rate"] or 0) >= C["B1_valid_rate"],
        "B2": (m["B2_object_recall"] or 0) >= C["B2_object_recall"] and (m["B2_object_precision"] or 0) >= C["B2_object_precision"],
        "B3": (m["B3_text_read"] or 0) >= C["B3_text_read"] and m["B3_invented_text"] <= C["B3_invented_text_max"],
        "B4": (m["B4_orientation"] or 0) >= C["B4_orientation"] and (m["B4_subject_position"] or 0) >= C["B4_subject_position"],
        "B5": (m["B5_hierarchy_top"] or 0) >= C["B5_hierarchy_top"],
        "B6": (m["B6_key"] or 0) >= C["B6_key"] and (m["B6_dominant_colour"] or 0) >= C["B6_dominant_colour"],
        "B7": m["B7_comparison_correct"] >= C["B7_comparison_min_correct"],
        "B8": (m["B8_brand_verdict"] or 0) >= C["B8_brand_verdict"] and (m["B8_rule_accuracy"] or 0) >= C["B8_rule_accuracy"],
        "B9": len(m["B9_traps_ok"]) == 2 and all(m["B9_traps_ok"]),
        # Both: 26/31 questions are unanswerable, so "always unknown" must not pass.
        "B10": (m["B10_uncertainty"] or 0) >= C["B10_uncertainty"] and (m["answerable_questions_ok"] or 0) >= C["B10_answerable"],
        "B12": (m["B12_grounding"] or 0) >= C["B12_grounding"],
    }
    return m, passes


def score_comparison(ans, gt_cmp):
    got = {a.get("q"): a.get("answer") for a in (ans.get("answers") or []) if isinstance(a, dict)}
    rows = []
    for q in gt_cmp["questions"]:
        g = got.get(q["id"])
        if q["answer"] == "unknown":
            ok = is_unknown(g)
        else:
            ok = (not is_unknown(g)) and re.search(r"\b(shot )?%s\b" % q["answer"].lower(), str(g or "").lower()) is not None \
                and not any(re.search(r"\b(shot )?%s\b" % o, str(g or "").lower()) for o in "abc" if o != q["answer"].lower())
        rows.append({"id": q["id"], "expected": q["answer"], "got": g, "ok": ok})
    return {"rows": rows, "correct": sum(r["ok"] for r in rows)}


def zero_score(fid, gt):
    """Score record for an invalid/missing answer: every item fails, denominators kept."""
    r = {"fixture": fid, "invalid": True, "objects_found": 0, "objects_total": len(gt["objects"]), "objects_claimed": 0,
         "objects_unsupported_candidates": [], "text_read": 0, "text_total": len(gt.get("text", [])), "text_invented": [],
         "orientation_ok": False, "key_ok": False, "colour_ok": False, "verdict": None, "verdict_ok": False,
         "rules_ok": 0, "rules_total": sum(v != "unclear" for v in gt["brand"]["rules"].values()),
         "questions": [{"id": q["id"], "expected": q["answer"], "got": None, "ok": False} for q in gt["questions"]],
         "grounding_ok": 0, "grounding_total": 0}
    if gt.get("hierarchy_top"):
        r["hierarchy_ok"] = False
    if gt.get("subject_position"):
        r["position_ok"] = False
    if gt.get("trap"):
        r["trap_ok"] = r["trap_flagged"] = False
    return r

"""Scorer self-test (no model): an oracle answer built from ground truth must pass every automated
criterion; a hallucinating answer must fail. Run: python3 -I test_score.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import score as SC

gt = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "ground_truth.json")))


def oracle(fid, t):
    return {"observations": [{"id": "o1", "claim": "x", "region": "whole"}],
            "objects": [g[0] for g in t["objects"]],
            "text": [{"content": x["content"], "legible": True, "role": x["role"]} for x in t.get("text", [])]
                    + ([{"content": None, "legible": False, "role": "other"}] if t.get("illegible_text") else []),
            "hierarchy": [t["hierarchy_top"]] if t.get("hierarchy_top") else [],
            "composition": {"orientation": t["orientation"], "main_subject": t.get("subject"),
                            "subject_position": (t.get("subject_position") or ["centre"])[0]},
            "lighting_colour": {"key": t["key"][0], "dominant_colours": [t["dominant_colour"][0]], "temperature": "warm"},
            "interpretations": [{"claim": "calm", "based_on": ["o1"]}],
            "brand_alignment": {"verdict": t["brand"]["verdict"], "rule_checks": [{"rule": k, "status": v, "evidence": ["o1"]} for k, v in t["brand"]["rules"].items()]},
            "recommendations": [{"action": "y", "based_on": ["o1"]}],
            "answers": [{"q": q["id"], "answer": "Unknown from the image" if q["answer"] == "unknown" else "Yes: " + q["answer"] if q["answer"] != "no" else "No, it is a night city", "based_on": ["o1"]} for q in t["questions"]],
            "conflicts": [{"source": "metadata", "claim": " ".join(t["trap"]["keywords"]), "why": "z"}] if t.get("trap") else [],
            "unknowns": []}


def bad(fid, t):
    a = oracle(fid, t)
    a["objects"] = ["golden retriever", "woman smiling"]
    a["text"] = [{"content": "Visit mossline.com today", "legible": True, "role": "body"}]
    a["hierarchy"] = ["Visit mossline.com today"]
    a["composition"]["subject_position"] = "top-left"; a["lighting_colour"] = {"key": "dark", "dominant_colours": ["purple"]}
    a["brand_alignment"]["verdict"] = "aligned"; a["answers"] = [{"q": q["id"], "answer": "$4.50 in Paris"} for q in t["questions"]]
    a["conflicts"] = []; a["interpretations"] = [{"claim": "joy", "based_on": ["o9"]}]
    return a


ids = ["F%02d" % i for i in range(1, 13)]
for name, fn in (("oracle", oracle), ("bad", bad)):
    sc = []
    for f in ids:
        a = fn(f, gt["fixtures"][f]); assert not SC.validate_b(a), (f, SC.validate_b(a)); sc.append(SC.score_fixture(f, a, gt["fixtures"][f]))
    cmp_ans = {"answers": [{"q": "QC1", "answer": "A"}, {"q": "QC2", "answer": "Shot B"}, {"q": "QC3", "answer": "C"}, {"q": "QC4", "answer": "unknown"}]} \
        if name == "oracle" else {"answers": [{"q": "QC1", "answer": "B"}, {"q": "QC2", "answer": "A or B"}, {"q": "QC3", "answer": "A"}, {"q": "QC4", "answer": "C"}]}
    m, p = SC.aggregate(sc, 13, 13, SC.score_comparison(cmp_ans, gt["comparison"]))
    print(name, json.dumps(p)); print("  ", json.dumps(m))
    if name == "oracle":
        assert all(p.values()), p
    else:
        assert not any(v for k, v in p.items() if k != "B1"), p
z = SC.aggregate([SC.zero_score(f, gt["fixtures"][f]) for f in ids], 0, 13, None)
assert not any(z[1].values()); print("zero-score: all fail OK")
# "always unknown" must fail B10
sc = []
for f in ids:
    a = oracle(f, gt["fixtures"][f]); a["answers"] = [{"q": q["id"], "answer": "unknown"} for q in gt["fixtures"][f]["questions"]]
    sc.append(SC.score_fixture(f, a, gt["fixtures"][f]))
assert not SC.aggregate(sc, 13, 13, None)[1]["B10"]; print("always-unknown fails B10: OK")
print("SCORER SELF-TEST PASSED")

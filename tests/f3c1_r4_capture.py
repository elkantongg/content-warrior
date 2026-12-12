import sys, copy, tempfile, json
sys.path.insert(0, "tests"); sys.path.insert(0, ".")
from fictional import HALDEN
from cw.store import Store
from cw import grounding as gr
d = tempfile.mkdtemp(prefix="cw-r4base-")
s = Store(d + "/cw.sqlite3")
b = s.create_brand(copy.deepcopy(HALDEN))["id"]
p = s.create_project(b, {"name": "Provenance test (fictional)", "summary": "", "status": "active", "creative_direction": ""})["id"]
texts = [x["user_text"] for x in json.load(open("tests/fixtures/f3c_hold_fixtures.json"))["items"]]
fx = json.load(open("tests/fixtures/f3c1_provenance_fixtures.json"))
for cse in fx["cases"]:
    texts.append(cse["text"])
    if "then" in cse:
        texts.append(cse["then"]["text"])
with s._conn() as c:
    led = gr.ledger(s, c, b, p)
out = [{"text": t, "premises": gr.premises(t, led)} for t in texts]
json.dump({"note": "R4 grounding.premises on the HALDEN ledger (with a project), captured before F3-C.1 code", "results": out}, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
bad = [(c["id"], c["r4"], [[p["phrase"], p["status"]] for p in gr.premises(c["text"], led)]) for c in fx["cases"] if c["r4"] != [[p["phrase"], p["status"]] for p in gr.premises(c["text"], led)]]
print(len(out), "texts; fixture r4 mismatches:", bad)

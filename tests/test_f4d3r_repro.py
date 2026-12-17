"""F4-D.3R reproductions F1-F3 (server), fixed in docs/F4D3R_ACCEPTANCE.md before any correction. Each test asserts the corrected behaviour, so a
failure at `2686fe2` is the reproduction; observations go to evidence/f4d3r/repro_*.json whatever the outcome. Synthetic records only."""
import json
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw import recordrefs as rr  # noqa: E402
from cw.store import Conflict  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d3r"
scene, card, content = S.scene, S.card, S.content


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Repro(S.Base):
    def test_f1_scope_dropped_or_widened(self):
        a = self.a
        d = self.save(self.draft(), S.rich())
        cv = self.conversation()
        out = {}
        for name, scope in (("no scope", None), ("broader scope", {"section": "shots"})):
            ct = json.loads(json.dumps(d["content"]))
            ct["shot_list"]["shots"][0]["subject"] = "changed outside scene sc_s0001 by " + name
            try:
                got = self.save(d, ct, scope=scope, made_in=cv, grant_scope={"section": "scenes", "item": "sc_s0001"})  # the editor's own grant (after D.3R)
                out[name] = f"saved revision {got['revision']} (an editor opened on item sc_s0001)"
                d = got
            except Conflict as e:
                out[name] = "refused: " + str(e)
        note("repro_f1.json", out)
        self.assertTrue(all(x.startswith("refused") for x in out.values()), out)

    def test_f2a_list_resolves_every_withdrawn_row(self):
        a = self.a
        d = self.save(self.draft(), S.rich())
        cv = self.conversation()
        for i in range(200):
            r = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "item:sc_s0003"})
            self.R.withdraw(a.A, cv, r["id"], {})
        for s in ("section:scenes", "section:cards", "section:shots", "section:tasks", "item:sc_s0001"):
            self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": s})
        calls, real = [0], rr.RecordRefs._view

        def counting(self_, *k, **kw):
            calls[0] += 1
            return real(self_, *k, **kw)
        rr.RecordRefs._view = counting
        try:
            got = self.R.list(a.A, cv)
        finally:
            rr.RecordRefs._view = real
        note("repro_f2a.json", {"views_resolved": calls[0], "rows_returned": len(got["refs"]), "active": 5, "withdrawn": 200})
        self.assertLessEqual(calls[0], 5 + 50)

    def test_f2b_saved_here_beyond_200(self):
        a = self.a
        cv = self.conversation()
        d = self.save(self.draft(), content(scenes=[scene(1)]))
        dv = [x["key"] for x in d["deliverables"]]
        for i in range(250):
            d = self.save(d, content(scenes=[scene(1, title=f"t{i}")]), made_in=cv, deliv=dv)
        first = self.R.list(a.A, cv)
        got, nxt = first["saved_here"], first.get("saved_next")
        while nxt:  # after D.3R: further pages (any request that reaches them counts)
            pg = self.R.list(a.A, cv, "saved", nxt)
            got, nxt = got + pg["saved_here"], pg["saved_next"]
        revs = sorted(x["revision"] for x in got if x["kind"] == "plan")
        note("repro_f2b.json", {"saved": 250, "listed": len(revs), "oldest_listed": revs[0], "continuation": [k for k in first if "next" in k]})
        self.assertEqual(len(revs), 250)

    def test_f3a_context_size(self):
        a = self.a
        cv = self.conversation()
        d = self.save(self.draft(), S.Performance.big(None))
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"]})
        size = len(json.dumps(self.R.pinned_context(a.A, cv)))
        note("repro_f3a.json", {"one_whole_reference_bytes": size, "budget": 65536})
        self.assertLessEqual(size, 65536)

    def test_f3b_unverified_content_returned(self):
        a = self.a
        cv = self.conversation()
        d = self.save(self.draft(), S.rich())
        r = self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
        c = sqlite3.connect(a.root / "cw.sqlite3")
        c.execute("DROP TRIGGER plan_revisions_immutable")  # test only: a stored row changed outside the application
        row = c.execute("SELECT id, content FROM plan_revisions WHERE plan_id=? AND revision=?", (d["id"], d["revision"])).fetchone()
        ct = json.loads(row[1])
        ct["script"]["scenes"][0]["title"] = "Altered in storage"
        c.execute("UPDATE plan_revisions SET content=? WHERE id=?", (json.dumps(ct), row[0]))
        c.commit()
        c.close()
        x = self.R.pinned_context(a.A, cv)["references"][0]
        note("repro_f3b.json", {"digest_verified": x.get("digest_verified"), "content_returned": "pinned" in x,
                                "altered_text_returned": "Altered in storage" in json.dumps(x)})
        self.assertEqual(r["digest_verified"], True)
        self.assertNotIn("Altered in storage", json.dumps(x.get("pinned")))

    def test_f3c_substring_permissions(self):
        a = self.a
        cv = self.conversation()
        im = self.add()
        d = self.save(self.draft(), content(scenes=[scene(1, voiceover=f"See {im['id']} later")], cards=[card(1, image={"kind": "upload", "image_id": im["id"]})]))  # on a card, outside the pinned scenes
        self.R.create(a.A, cv, {"kind": "plan", "record": d["id"], "scope": "section:scenes"})
        x = self.R.pinned_context(a.A, cv)["references"][0]
        note("repro_f3c.json", {"listed_pictures": list(x["permissions_now"]["pictures"]), "id_only_in_founder_text": im["id"]})
        self.assertEqual(x["permissions_now"]["pictures"], {})


if __name__ == "__main__":
    unittest.main()

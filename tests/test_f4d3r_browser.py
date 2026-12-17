"""F4-D.3R in a real headless Chrome (docs/F4D3R_ACCEPTANCE.md N1-N2, Q1-Q6): historical pinning through the Versions pages, and inline editor
coordination (uncertain saves and their check, refresh and reload while saving or typing, close and workspace switch while pending, several
editors, 409). Responses are held by the HOLD3 wrapper of the reproductions. Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4d3_browser as I  # noqa: E402
import test_f4d3r_repro_browser as RB  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402

PLAN, DIR, note = I.PLAN, I.DIR, RB.note


class Pinning(RB.Base):
    def chooser(self):
        cv = self.conv()
        self.talk(cv)
        self.js(RB.HOLD3)
        self.click("#rr-open")
        self.br.wait("document.querySelector('#rr-version') && document.querySelector('#rr-version').options.length > 0 && document.querySelector('#rr-scope').options.length > 0")
        return cv

    def options(self):
        return self.js("[...document.querySelector('#rr-version').options].map(o => o.value)")

    def test_n1_older_versions(self):
        d = self.d
        for i in range(59):
            d = self.put_plan(d, S.content(scenes=[S.scene(1, title=f"v{i}"), S.scene(2, title="two")]))
        self.chooser()
        first, chosen = f"plan:{d['id']}@1", f"plan:{d['id']}@40"
        self.js(f"(() => {{ const s = document.querySelector('#rr-version'); s.value = {json.dumps(chosen)}; s.dispatchEvent(new Event('change')); }})()")
        self.br.wait("document.querySelector('#rr-scope').options.length > 0")
        before = self.options()
        self.click("#rr-older")
        self.br.wait(f"[...document.querySelector('#rr-version').options].some(o => o.value === {json.dumps(first)})")
        after = self.options()
        out = {"revisions": d["revision"], "first_page": len(before), "after_older": len(after), "selected": self.js("document.querySelector('#rr-version').value"),
               "older_hidden": self.js("document.querySelector('#rr-older').hidden"), "historical_labels": self.js("[...document.querySelector('#rr-version').options].filter(o => o.text.includes('(historical)')).length")}
        self.assertEqual(out["selected"], chosen)
        self.assertEqual(len(after), len(set(after)))
        self.assertEqual(sorted(after, key=lambda x: -int(x.split("@")[1])), after)
        self.assertEqual({x for x in after if x.startswith(f"plan:{d['id']}@")}, {f"plan:{d['id']}@{n}" for n in range(1, d["revision"] + 1)})
        self.assertTrue(out["older_hidden"])
        # parts of revision 1 match revision 1
        self.js(f"(() => {{ const s = document.querySelector('#rr-version'); s.value = {json.dumps(first)}; s.dispatchEvent(new Event('change')); }})()")
        rev1 = self.c.call("GET", f"{self.base()}/versions/plan/at?address={first.replace(':', '%3A').replace('@', '%40')}")[1]["content"]
        want = sorted("item:" + x["id"] for x in rev1["content"]["script"]["scenes"])
        self.br.wait(f"document.querySelector('#rr-version').value === {json.dumps(first)} && document.querySelector('#rr-scope').options.length > 0")
        out["parts_rev1"] = self.js("[...document.querySelector('#rr-scope').options].map(o => o.value)")
        self.assertEqual(sorted(x for x in out["parts_rev1"] if x.startswith("item:sc_")), want)  # the parts of revision 1, not of the latest
        note("n1_older.json", out)

    def test_n2_slow_parts_answer(self):
        d = self.d
        d = self.put_plan(d, S.content(scenes=[S.scene(1)]))
        d = self.put_plan(d, S.content(scenes=[S.scene(1), S.scene(2), S.scene(3)]))
        self.chooser()
        old, new = f"plan:{d['id']}@{d['revision'] - 1}", f"plan:{d['id']}@{d['revision']}"
        self.hold("GET", "/versions/plan/at\\?address=" + old.replace(":", "%3A").replace("@", "%40"))
        self.js(f"(() => {{ const s = document.querySelector('#rr-version'); s.value = {json.dumps(old)}; s.dispatchEvent(new Event('change')); }})()")
        self.br.wait("window.__q.length === 1")
        self.js(f"(() => {{ const s = document.querySelector('#rr-version'); s.value = {json.dumps(new)}; s.dispatchEvent(new Event('change')); }})()")
        self.br.wait("[...document.querySelector('#rr-scope').options].some(o => o.value === 'item:sc_s0003')")
        self.release("ok")
        out = {"parts": self.js("[...document.querySelector('#rr-scope').options].map(o => o.value)"), "selected": self.js("document.querySelector('#rr-version').value"),
               "errors": self.js("window.__errs")}
        self.assertEqual(out["selected"], new)
        self.assertIn("item:sc_s0003", out["parts"])
        self.assertEqual(out["errors"], [])
        note("n2_slow_parts.json", out)


class Coordination(RB.Base):
    def puts(self):
        return self.js("window.__log.filter(x => x.startsWith('PUT ')).length")

    def test_q1_lost_answer_then_check(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Written, answer lost")
        base = self.plan_now()["revision"]
        self.hold("PUT", "/planning/plans/")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.release("lost")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-uncertain]')")
        out = {"uncertain": self.ed("plan", "uncertain"), "save_disabled": self.js(f"document.querySelector('{PLAN} [data-ie-save]').disabled")}
        self.click(f"{PLAN} [data-ie-check]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-checked]')")
        out |= {"checked": self.js(f"document.querySelector('{PLAN} [data-ie-checked]').dataset.ieChecked"), "revision": self.plan_now()["revision"], "puts": self.puts(),
                "base": self.ed("plan", "base"), "dirty": self.ed("plan", "dirty")}
        note("q1_lost_then_check.json", out)
        self.assertEqual((out["uncertain"], out["save_disabled"]), ("yes", True))
        self.assertEqual((out["checked"], out["revision"], out["puts"], out["base"], out["dirty"]), ("applied", base + 1, 1, str(base + 1), "no"))

    def test_q2_lost_before_write(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Never sent")
        base = self.plan_now()["revision"]
        self.hold("PUT", "/planning/plans/", send=False)
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.release("net")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-uncertain]')")
        self.click(f"{PLAN} [data-ie-check]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-checked]')")
        out = {"checked": self.js(f"document.querySelector('{PLAN} [data-ie-checked]').dataset.ieChecked"), "revision_after_check": self.plan_now()["revision"],
               "title_kept": self.title(0)}
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        now = self.plan_now()
        out |= {"revision_after_save": now["revision"], "stored_title": now["content"]["script"]["scenes"][0]["title"],
                "rows": self.a.q("SELECT COUNT(*) FROM plan_revisions WHERE plan_id=?", self.d["id"])[0][0]}
        note("q2_lost_before_write.json", out)
        self.assertEqual((out["checked"], out["revision_after_check"], out["title_kept"]), ("not_applied", base, "Never sent"))
        self.assertEqual((out["revision_after_save"], out["stored_title"], out["rows"]), (base + 1, "Never sent", base + 1))

    def test_q3_refresh_and_reload(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Saving")
        self.hold("PUT", "/planning/plans/")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        out = {"refresh_disabled_while_saving": self.js(f"document.querySelector('{PLAN} [data-ie-refresh]').disabled"),
               "reload_disabled_while_saving": self.js(f"document.querySelector('{PLAN} [data-ie-reload]').disabled")}
        gets = self.js("window.__log.filter(x => x.startsWith('GET ') && x.includes('/planning/plans/')).length")
        self.js(f"document.querySelector('{PLAN} [data-ie-refresh]').click()")
        self.br.pump(0.4)
        out["refresh_requests_while_saving"] = self.js("window.__log.filter(x => x.startsWith('GET ') && x.includes('/planning/plans/')).length") - gets
        self.release("ok")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        # refresh while typing keeps the typed text
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Typing")
        self.click(f"{PLAN} [data-ie-refresh]")
        self.br.pump(0.8)
        out["after_refresh_typing"] = self.title(0)
        note("q3_refresh_reload.json", out)
        self.assertEqual((out["refresh_disabled_while_saving"], out["reload_disabled_while_saving"], out["refresh_requests_while_saving"]), (True, True, 0))
        self.assertEqual(out["after_refresh_typing"], "Typing")

    def test_q4_close_and_switch_while_pending(self):
        a = self.a
        out = {}
        for way in ("close", "workspace"):
            self.scenes_editor()
            rev = self.plan_now()["revision"]
            self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", f"Pending {way}")
            self.hold("PUT", "/planning/plans/")
            self.click(f"{PLAN} [data-ie-save]")
            self.br.wait("window.__q.length === 1")
            if way == "close":
                self.click(f"{PLAN} [data-ie-close]")
            else:
                self.js(f"document.querySelector('#rail [data-ws={a.B}]').click()")
            self.br.wait("document.querySelector('[data-testid=unsaved-warning]')")
            self.dialog_ok()
            self.br.wait(f"!document.querySelector('{PLAN}')")
            self.release("ok")
            self.br.pump(0.6)
            out[way] = {"editors": self.js("document.querySelectorAll('[data-editor]').length"), "errors": self.js("window.__errs"), "revision": self.plan_now()["revision"]}
            self.assertEqual(out[way], {"editors": 0, "errors": [], "revision": rev + 1}, way)
        note("q4_close_switch.json", out)

    def test_q5_two_editors(self):
        self.scenes_editor()
        self.opened("direction", "group:atmosphere")
        self.br.type_into(f"{DIR} #atmo-note", "Direction words")
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Plan words")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        self.click(f"{PLAN} [data-ie-refresh]")
        self.br.pump(0.6)
        out = {"direction_after_plan_save_refresh": self.js(f"document.querySelector('{DIR} #atmo-note').value"), "direction_dirty": self.ed("direction", "dirty")}
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Plan again")
        self.hold("PUT", "/consultation/directions/")
        self.click(f"{DIR} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.release("lost")
        self.br.wait(f"document.querySelector('{DIR} [data-ie-uncertain]')")
        out |= {"plan_text": self.title(0), "plan_dirty": self.ed("plan", "dirty"), "plan_uncertain": self.ed("plan", "uncertain"),
                "direction_uncertain": self.ed("direction", "uncertain"), "direction_text": self.js(f"document.querySelector('{DIR} #atmo-note').value")}
        note("q5_two_editors.json", out)
        self.assertEqual((out["direction_after_plan_save_refresh"], out["direction_dirty"]), ("Direction words", "yes"))
        self.assertEqual((out["plan_text"], out["plan_dirty"], out["plan_uncertain"], out["direction_uncertain"], out["direction_text"]),
                         ("Plan again", "yes", "no", "yes", "Direction words"))

    def test_q6_conflict_marks_stale(self):
        self.scenes_editor()
        ct = self.plan_now()["content"]
        ct["script"]["scenes"][1]["title"] = "Page wins"
        page = self.put_plan(self.plan_now(), ct)
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Mine")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait(f"document.querySelector('{PLAN}').dataset.stale === 'yes'")
        out = {"title": self.title(0), "revision": self.plan_now()["revision"], "uncertain": self.ed("plan", "uncertain")}
        note("q6_conflict.json", out)
        self.assertEqual(out, {"title": "Mine", "revision": page["revision"], "uncertain": "no"})


if __name__ == "__main__":
    unittest.main()

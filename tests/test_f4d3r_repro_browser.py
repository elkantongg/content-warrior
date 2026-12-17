"""F4-D.3R reproductions F4 and F5 (browser), fixed in docs/F4D3R_ACCEPTANCE.md before any correction. Each test asserts the corrected behaviour, so
a failure at `2686fe2` is the reproduction. Responses are held by a fetch wrapper (HOLD3: one rule, by method and URL; the request may be sent at once
and only its answer held). Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4d3_browser as I  # noqa: E402
from tests import test_f4d3 as S  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d3r"
PLAN = I.PLAN
HOLD3 = r"""(() => {
  window.__f = window.__f || window.fetch; window.__q = []; window.__rule = null; window.__log = []; window.__errs = window.__errs || [];
  if (!window.__errHooked3) { window.__errHooked3 = true;
    window.addEventListener('error', e => window.__errs.push(String(e.message)));
    window.addEventListener('unhandledrejection', e => window.__errs.push(String(e.reason))); }
  window.fetch = (u, o) => {
    const s = String(u), m = (o && o.method) || 'GET', r = window.__rule;
    window.__log.push(m + ' ' + s);
    if (r && r.m === m && new RegExp(r.rx).test(s)) {
      if (r.once) window.__rule = null;
      const sent = r.send ? window.__f(u, o) : null;
      return new Promise((res, rej) => window.__q.push({ u: s, m, go: mode =>
        mode === 'lost' ? (sent || window.__f(u, o)).then(() => rej(new TypeError('connection lost')), () => rej(new TypeError('connection lost')))
        : mode === 'net' ? rej(new TypeError('network failure'))
        : mode === 'garbled' ? (sent || window.__f(u, o)).then(() => res(new Response('<html>proxy</html>', { status: 200 })))
        : res(sent || window.__f(u, o)) }));
    }
    return window.__f(u, o);
  };
})()"""


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Base(I.InlineBase):
    def tearDown(self):
        self.js("(() => { window.__rule = null; (window.__q || []).forEach(x => x.go('ok')); window.__q = []; })()")
        self.br.pump(0.3)
        super().tearDown()

    def hold(self, m, rx, send=True):
        self.js(f"window.__rule = {{m: {json.dumps(m)}, rx: {json.dumps(rx)}, send: {'true' if send else 'false'}, once: true}}")

    def release(self, mode="ok", i=0):
        self.js(f"window.__q[{i}].go('{mode}')")
        self.br.pump(0.6)

    def title(self, i=0):
        return self.js(f"document.querySelectorAll('{PLAN} .sc-title')[{i}].value")

    def scenes_editor(self):
        cv = self.conv()
        self.talk(cv)
        self.js(HOLD3)
        self.opened("plan", "section:scenes")
        return cv


class Repro(Base):
    def test_f4_older_versions(self):
        d = self.d
        for i in range(59):
            d = self.put_plan(d, S.content(scenes=[S.scene(1, title=f"v{i}")]))
        cv = self.conv()
        self.talk(cv)
        self.click("#rr-open")
        self.br.wait("document.querySelector('#rr-version') && document.querySelector('#rr-version').options.length > 0")
        first = f"plan:{d['id']}@1"
        out = {"revisions": d["revision"], "options": self.js("document.querySelector('#rr-version').options.length"),
               "older_button": self.js("!!document.querySelector('#rr-older')")}
        if out["older_button"]:
            self.click("#rr-older")
            self.br.wait(f"[...document.querySelector('#rr-version').options].some(o => o.value === {json.dumps(first)})")
        out["revision_1_choosable"] = self.js(f"[...document.querySelector('#rr-version').options].some(o => o.value === {json.dumps(first)})")
        note("repro_f4.json", out)
        self.assertTrue(out["revision_1_choosable"], out)

    def test_f5a_lost_save_answer(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Written, answer lost")
        base = self.plan_now()["revision"]
        self.hold("PUT", "/planning/plans/")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.release("lost")
        msg = self.text(f"{PLAN} [data-ie-msg]")
        out = {"revision_before": base, "revision_now": self.plan_now()["revision"], "message": msg, "head": self.text(f"{PLAN} [data-ie-state]")}
        note("repro_f5a.json", out)
        self.assertEqual(out["revision_now"], base + 1)
        self.assertNotIn("Not saved", msg)
        self.assertIn("unknown", (msg + out["head"]).lower())

    def test_f5b_refresh_while_saving(self):
        self.scenes_editor()
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Saving")
        self.hold("PUT", "/planning/plans/")  # sent at once; only the answer waits
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__q.length === 1")
        self.br.pump(0.5)
        self.js(f"document.querySelector('{PLAN} [data-ie-refresh]').click()")
        self.br.pump(0.8)
        during = self.text(f"{PLAN} [data-ie-msg]")
        self.release("ok")
        out = {"during": during, "stale_after": self.ed("plan", "stale"), "base_after": self.ed("plan", "base"), "revision_now": self.plan_now()["revision"]}
        note("repro_f5b.json", out)
        self.assertEqual((out["stale_after"], out["base_after"]), ("no", str(out["revision_now"])))
        self.assertNotIn("Up to date", during)

    def test_f5c_reload_after_typing(self):
        self.scenes_editor()
        ct = self.plan_now()["content"]
        ct["script"]["scenes"][2]["title"] = "From the page"
        self.put_plan(self.plan_now(), ct)
        self.hold("GET", "/planning$")  # the reload's read of the plan
        self.click(f"{PLAN} [data-ie-refresh]")
        self.br.wait("window.__q.length === 1")
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Typed while reloading")
        self.release("ok")
        self.br.pump(0.6)
        out = {"title_after": self.title(0), "stale": self.ed("plan", "stale"), "errors": self.js("window.__errs")}
        note("repro_f5c.json", out)
        self.assertEqual(out["title_after"], "Typed while reloading")

    def test_f5d_stale_refresh_after_newer_save(self):
        self.scenes_editor()
        self.hold("GET", "/planning/plans/")  # the refresh answer (old revision) is held
        self.click(f"{PLAN} [data-ie-refresh]")
        self.br.wait("window.__q.length === 1")
        self.br.pump(0.3)
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "Saved first")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-saved]')")
        new_base = self.ed("plan", "base")
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", "More after the save")
        self.release("ok")
        out = {"base_after_save": new_base, "base_after_old_answer": self.ed("plan", "base"), "stale": self.ed("plan", "stale"),
               "title": self.title(0), "state": self.text(f"{PLAN} [data-ie-state]")}
        note("repro_f5d.json", out)
        self.assertEqual((out["base_after_old_answer"], out["stale"], out["title"]), (new_base, "no", "More after the save"))


if __name__ == "__main__":
    unittest.main()

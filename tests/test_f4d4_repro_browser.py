"""F4-D.4 reproductions U-r1 and U-r2 (browser), fixed in docs/F4D4_ACCEPTANCE.md §3 before any correction. Each test asserts the corrected
behaviour, so a failure at the criteria commit is the reproduction. A fetch wrapper (HOLD4) keeps one inline save request unsent, tells the editor its
answer was lost, and can send that same request later (a delayed write) or never. Synthetic records and fictional workspaces only."""
import json
import sys
import unittest
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
import test_f4d3r_repro_browser as RB  # noqa: E402
from tests.harness import REPO  # noqa: E402

OUT = REPO / "evidence/f4d4"
PLAN = RB.PLAN
HOLD4 = r"""(() => {
  window.__f4 = window.__f4 || window.fetch; window.__k = []; window.__log4 = [];
  window.fetch = (u, o) => {
    const s = String(u), m = (o && o.method) || 'GET';
    window.__log4.push(m + ' ' + s);
    if (window.__rule4 && m === 'PUT' && s.includes('/planning/plans/')) {
      window.__rule4 = null;
      return new Promise((res, rej) => window.__k.push({ u: s, o, lose: () => rej(new TypeError('connection lost')),
        late: async () => { const r = await window.__f4(u, o); return [r.status, await r.text()]; } }));
    }
    return window.__f4(u, o);
  };
})()"""


def note(name, data):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(data, indent=1, sort_keys=True, default=str))


class Repro(RB.Base):
    def lost_save(self, text):
        self.scenes_editor()
        self.js(HOLD4)
        self.br.type_into(f"{PLAN} [data-item=sc_s0001] .sc-title", text)
        base = self.plan_now()["revision"]
        self.js("window.__rule4 = true")
        self.click(f"{PLAN} [data-ie-save]")
        self.br.wait("window.__k.length === 1")
        self.js("window.__k[0].lose()")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-uncertain]')")
        return base

    def checked(self):
        self.click(f"{PLAN} [data-ie-check]")
        self.br.wait(f"document.querySelector('{PLAN} [data-ie-checked]')")
        return self.js(f"document.querySelector('{PLAN} [data-ie-checked]').dataset.ieChecked")

    def later(self, body_js="window.__k[0].o.body"):
        self.js(f"(async () => {{ const k = window.__k[0]; const r = await window.__f4(k.u, Object.assign({{}}, k.o, {{ body: {body_js} }})); "
                "window.__late = [r.status, await r.text()]; })()")
        self.br.wait("window.__late")
        return self.js("window.__late")

    def test_ur1_delayed_write_after_not_saved(self):
        base = self.lost_save("Delayed write")
        shown = self.checked()
        late = self.later()
        now = self.plan_now()
        out = {"check_said": shown, "late_status": late[0], "revision_after_late": now["revision"], "base": base,
               "stored_title": now["content"]["script"]["scenes"][0]["title"], "typed_kept": self.title(0)}
        note("repro_ur1.json", out)
        self.assertEqual(out["typed_kept"], "Delayed write")
        # corrected: a "not applied" outcome is proven (the operation is fenced), so the delayed write cannot land afterwards
        self.assertEqual((shown, now["revision"]), ("not_applied", base), out)

    def test_ur2_identical_content_by_another_operation(self):
        base = self.lost_save("Same words")
        other = ("(() => { const b = JSON.parse(window.__k[0].o.body); if (b.operation) b.operation = 'eo_' + '00000000000000b2'; "
                 "return JSON.stringify(b); })()")  # another tab or editor of this conversation sending identical content: its own operation
        late = self.later(other)
        shown = self.checked()
        now = self.plan_now()
        out = {"other_status": late[0], "revision": now["revision"], "base": base, "check_said": shown,
               "stale": self.ed("plan", "stale"), "typed_kept": self.title(0)}
        note("repro_ur2.json", out)
        self.assertEqual(out["typed_kept"], "Same words")
        self.assertNotEqual(shown, "applied", out)  # the original save was never written; another operation must not be taken for it


if __name__ == "__main__":
    unittest.main()

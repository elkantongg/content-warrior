"""F4-C.3 in a real headless Chrome (docs/F4C3_ACCEPTANCE.md X2, X5, X6, M19-M21, M23, Y1, Y2, Y4-Y7, Y13). Real mouse and key events; lists (select) are set by
script with a change event. Pictures and clips are synthetic, workspaces fictional. With CW_CAPTURE=1 screenshots are written to evidence/f4c3/screenshots/."""
import hashlib
import json
import random
import sqlite3
import struct
import subprocess
import sys
import time
import unittest
import zlib
from contextlib import closing
from pathlib import Path

REPO_ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO_), str(REPO_ / "tests")]
from cw import store as SM  # noqa: E402
from tests import test_f4c1 as T  # noqa: E402
from tests import test_f4c3 as S3  # noqa: E402
from tests import test_f4c2_browser as B2  # noqa: E402
from tests import test_w1b as W1B  # noqa: E402
from tests.harness import REPO  # noqa: E402
from tests.harness import approve_via_preview  # noqa: E402  F4-D.4 I5d

B2.OUT = OUT = REPO / "evidence/f4c3"  # screenshots and notes of this file go to its own folder
note, noisy = B2.note, B2.noisy


def text(n, t, **k):
    return T.item(n, "text", text=t, **k)


class Base(B2.Base):
    def dialog_ok(self):
        self.click("#dialog-confirm")
        self.br.wait("!document.querySelector('.cw-dialog')")

    def decide(self, mid, kind, rev, p="pA"):
        path, body = f"{self.base(p)}/moodboards/{mid}/decisions", {"kind": kind, "revision": rev}
        st, out = approve_via_preview(self.c.call, path, body) if kind == "approved" else self.c.call("POST", path, body)  # F4-D.4 I5d
        self.assertEqual(st, 201, out)

    def conflict(self):
        self.br.wait("document.querySelector('[data-testid=mb-conflict]')")


class Closeout(Base):
    def test_x2_decision_does_not_adopt_a_newer_revision(self):
        br = self.br
        m = self.make(text(1, "one"), text(2, "two"), title="Shared")
        self.decide(m["id"], "approved", 1)
        self.open(m["id"])
        br.type_into("#mb-intent", "my unsaved words")
        self.save(m["id"], title="Changed by the other page")
        self.click("#mb-more")
        self.click("#mb-unapprove")
        self.dialog_ok()
        self.assertEqual(self.js("document.querySelector('#mb-intent').value"), "my unsaved words")
        self.assertIn("Unsaved", self.text("[data-testid=mb-unsaved]"))
        self.click("#mb-save")
        br.wait("document.querySelector('[data-testid=mb-conflict], [data-testid=mb-saved]')")
        now = self.stored(m["id"])
        self.assertEqual((now["current_revision"], now["content"]["title"], now["approved_revision"]), (2, "Changed by the other page", None))
        self.conflict()

    def test_x5_export_summary_is_of_the_saved_revision(self):
        ids = [self.upload(noisy(40, 30, n), f"s{n}.png")["id"] for n in (1, 2, 3)]
        self.c.call("POST", f"{self.base()}/board-images/{ids[2]}/source", {"base": 1, "share": "yes"})
        m = self.make(*[T.item(n, image_id=i) for n, i in enumerate(ids, 1)], title="Summary")
        self.open(m["id"])
        note_ = lambda: self.js("document.querySelector('[data-testid=mb-export-note]').textContent")  # noqa: E731
        count = lambda r: self.c.raw("GET", f"{self.base()}/moodboards/{m['id']}/export.html?revision={r}")[2].decode().count("data-left-out>")  # noqa: E731
        self.assertEqual((note_()[:1], count(1)), ("2", 2))
        self.click("[data-item=mi_000001] .mb-open")
        self.br.wait("document.querySelector('#mb-remove')")
        self.click("#mb-remove")
        self.br.wait("document.querySelectorAll('.mb-tile').length === 2")
        self.assertEqual((note_()[:1], count(1)), ("2", 2))
        self.assertIn("revision 1", note_())
        self.saved(2)
        self.assertEqual((note_()[:1], count(2)), ("1", 1))
        self.assertIn("revision 2", note_())

    def test_x2_newer_revision_in_between_unlock_and_words_during_a_save(self):
        br = self.br
        m = self.make(text(1, "one", locked=True), text(2, "two"), title="Between")
        self.open(m["id"])
        br.type_into("#mb-intent", "mine")
        self.save(m["id"], title="Second")
        self.click("#mb-save")
        self.conflict()
        self.save(m["id"], title="Third")
        self.click("#mb-save-on-top")  # it offers revision 3, which exists by now
        br.wait("(document.querySelector('[data-testid=mb-conflict]') || {innerText: ''}).innerText.includes('Revision 3 was saved elsewhere')")
        now = self.stored(m["id"])
        self.assertEqual((now["current_revision"], now["content"]["title"], self.js("document.querySelector('#mb-intent').value")), (3, "Third", "mine"))
        # unlocking is a save and meets the same conflict; the item stays locked
        self.click("[data-item=mi_000001] .mb-open")
        self.click("#mb-arrange")
        self.click("[data-lock=mi_000001]")
        self.conflict()
        self.assertTrue(self.stored(m["id"])["content"]["items"][0]["locked"])
        self.assertIn("Unlock", self.text("[data-lock=mi_000001]"))
        self.click("#mb-save-on-top")
        br.wait("document.querySelector('[data-testid=mb-saved]')")
        self.assertEqual(self.stored(m["id"])["content"]["intent"], "mine")
        # words written while a save is on its way stay, unsaved, on the new revision; a save made elsewhere meanwhile is a conflict
        self.js("window.__f = window.fetch; window.__go = null; window.fetch = (u, o) => o && o.method === 'PUT' && u.includes('/moodboards/') ? new Promise(r => { window.__go = r; }).then(() => window.__f(u, o)) : window.__f(u, o)")
        try:
            br.type_into("#mb-intent", "sent")
            self.click("#mb-save")
            br.wait("window.__go")
            br.type_into("#mb-intent", "sent and more")
            self.js("window.__go()")
            br.wait("document.querySelector('[data-testid=mb-saved]') && !document.querySelector('#mb-save').disabled")
            self.assertEqual((self.stored(m["id"])["content"]["intent"], self.js("document.querySelector('#mb-intent').value")), ("sent", "sent and more"))
            self.js("window.__go = null")
            self.click("#mb-save")
            br.wait("window.__go")
            self.save(m["id"], title="Elsewhere")
            br.type_into("#mb-intent", "the last words")
            self.js("window.__go()")
            self.conflict()
            now = self.stored(m["id"])
            self.assertEqual((now["content"]["title"], now["content"]["intent"], self.js("document.querySelector('#mb-intent').value")), ("Elsewhere", "sent", "the last words"))
        finally:
            self.js("window.fetch = window.__f")

    def test_x6_sixty_demanding_pictures(self):
        br, ids, orig = self.br, [], 0
        for n in range(60):
            d = demanding(640, n)
            orig += len(d)
            ids.append(self.upload(d, f"d{n}.png", p="pA2")["id"])
        sizes = [len(self.c.raw("GET", f"{self.base('pA2')}/board-images/{i}?copy=preview")[2]) for i in ids]
        m = self.make(*[T.item(n, image_id=i) for n, i in enumerate(ids, 1)], title="Demanding", p="pA2")
        self.js("location.hash = '#/projects'")
        br.wait_route("#/projects")
        br.send("Network.setCacheDisabled", {"cacheDisabled": True})
        before = chrome_rss(br.proc.pid)
        n0, t0 = len(br.events), time.monotonic()
        self.open(m["id"], p="pA2")
        for y in range(0, 14000, 600):
            self.js(f"window.scrollTo(0, {y})")
            br.pump(0.05)
        br.wait("[...document.querySelectorAll('.mb-tile img')].length === 60 && [...document.querySelectorAll('.mb-tile img')].every(i => i.complete && i.naturalWidth)", timeout=90)
        seen = time.monotonic() - t0
        br.pump(0.3)
        pics = [u for u in self.requests(n0) if "/board-images/" in u]
        sent = sum(e["params"]["encodedDataLength"] for e in br.events[n0:] if e.get("method") == "Network.loadingFinished")
        after = chrome_rss(br.proc.pid)
        self.assertEqual((len(pics), len(set(pics)), [u for u in pics if not u.endswith("?copy=preview")]), (60, 60, []))
        decoded = self.js("[...document.querySelectorAll('.mb-tile img')].reduce((a, i) => a + i.naturalWidth * i.naturalHeight * 4, 0)")
        n0 = len(br.events)
        self.js("window.scrollTo(0, 0)")
        br.type_into("#mb-intent", "still works")
        self.saved(2)
        self.assertEqual([u for u in self.requests(n0) if "/board-images/" in u], [])
        self.assertLessEqual(max(sizes), 2 << 20)
        br.send("Network.setCacheDisabled", {"cacheDisabled": False})
        note("x6_sixty_demanding.json", {"pictures": 60, "kind": "640 x 640 random RGBA, the least compressible input for a preview", "originals_bytes": orig, "measured_transfer_bytes": sent, "largest_preview_bytes": max(sizes),
                                         "guaranteed_bound_bytes": 60 * (2 << 20), "decoded_bytes_computed_from_natural_sizes": decoded, "seconds_until_all_were_shown": round(seen, 1),
                                         "browser_resident_bytes_before": before, "browser_resident_bytes_with_60_shown": after,
                                         "how_resident_was_measured": "ps rss of this test's own Chrome processes, added up: one sample each; shared memory counts several times, memory on the graphics side may be missing",
                                         "decoded_is_computed": "width x height x 4, not measured",
                                         "c2_figure": "1.7 MiB in evidence/f4c2/m18_sixty.json was measured with simple pictures and is no bound"})


def chrome_rss(pid):
    """Resident memory of the Chrome started by this test and everything under it."""
    rows = [tuple(map(int, x.split())) for x in subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True).stdout.splitlines()]
    own, n = {pid}, 0
    while len(own) != n:
        n = len(own)
        own |= {a for a, b, _ in rows if b in own}
    return 1024 * sum(r for a, _, r in rows if a in own)


def demanding(side, seed):
    r = random.Random(seed)
    raw = b"".join(b"\0" + r.randbytes(side * 4) for _ in range(side))
    chunk = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))  # noqa: E731
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b"")


class Conversation(Base):
    def conv(self, p="pA"):
        st, cv = self.c.call("POST", f"/api/brands/{self.a.A}/conversations", {"project_id": getattr(self.a, p)} if p else {})
        self.assertEqual(st, 201, cv)
        return cv["id"]

    def hash(self, cv, p="pA"):
        return f"#/partner?brand={self.a.A}" + (f"&project={getattr(self.a, p)}" if p else "") + f"&conv={cv}"

    def talk(self, cv, p="pA"):
        self.js(f"location.hash = {json.dumps(self.hash(cv, p))}")
        self.br.wait_route(self.hash(cv, p))
        self.br.wait("document.querySelector('#conv-moodboard')")

    def start(self, title):
        self.click("#conv-moodboard")
        self.br.wait("document.querySelector('#ml-new-title')")
        self.br.type_into("#ml-new-title", title)
        self.click("#ml-conv-new")
        self.br.wait("document.querySelector('.ml-inline [data-testid=mb-root]')")
        return self.a.q("SELECT board_id FROM moodboard_links ORDER BY rowid DESC LIMIT 1")[0][0]

    def say(self, t):
        nav = self.js("document.querySelector('#main').dataset.nav")
        self.br.type_into("#conv-text", t)
        self.click("#conv-send")
        self.br.wait(f"document.querySelector('#main').dataset.nav !== '{nav}' && document.querySelector('#conv-text')")

    def mood(self):
        return (self.a.q("SELECT count(*) FROM moodboards")[0][0], self.a.q("SELECT count(*) FROM moodboard_links")[0][0])

    def test_m19_y1_one_board_three_places(self):
        br, cv = self.br, self.conv()
        self.talk(cv)
        self.say("Let us look at this together")
        messages = self.a.q("SELECT * FROM messages WHERE conversation_id=?", cv)
        n = self.mood()
        mid = self.start("Kitchen <b>light</b>")
        self.assertEqual(self.mood(), (n[0] + 1, n[1] + 1))
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=conv-messages] > li')].map(x => x.dataset.message ? 'message' : 'board')"), ["message"] * len(messages) + ["board"])
        br.type_into("#mb-intent", "written in the conversation")
        self.saved(2)
        br.wait("document.querySelector('.ml-ref').dataset.states === 'board_changed'")
        self.shot("c1_inline_editor")
        n_ = len(br.events)  # M27: an open board in a conversation asks for nothing by itself
        br.pump(2)
        self.assertEqual(self.requests(n_), [])
        self.say("And now a message after the board")
        self.assertEqual(self.js("[...document.querySelectorAll('[data-testid=conv-messages] > li:not(.rr-saved)')].map(x => x.dataset.message ? 'message' : 'board').lastIndexOf('board')"), len(messages))  # F4-D.3: 'saved here' entries left out
        self.click("#mb-own-page")
        br.wait_route(f"#/moodboards?brand={self.a.A}&project={self.a.pA}&board={mid}")
        br.type_into("#mb-intent", "written on its page")
        self.saved(3)
        self.talk(cv)
        self.click(f"[data-work={mid}]")
        br.wait("document.querySelector('.ml-inline #mb-intent')")
        self.assertEqual(self.js("document.querySelector('#mb-intent').value"), "written on its page")
        br.type_into("#mb-intent", "again in the conversation")
        self.saved(4)
        self.assertEqual(self.a.q("SELECT revision FROM moodboard_revisions WHERE board_id=? ORDER BY revision", mid), [(1,), (2,), (3,), (4,)])
        self.assertEqual((self.mood(), self.a.q("SELECT board_revision FROM moodboard_links WHERE target_id=?", cv)), ((n[0] + 1, n[1] + 1), [(1,)]))
        # the reference still opens what was there
        self.click("#ml-close")
        br.wait("!document.querySelector('.ml-inline [data-testid=mb-root]')")
        self.click(".ml-ref [data-open-revision]")
        br.wait("document.querySelector('.ml-inline [data-testid=mb-readonly]')")
        self.assertIn("Revision 1", self.text("[data-testid=mb-readonly]"))
        self.assertNotIn("conversation", self.text(".mb-top .prose, .mb-top .empty"))
        self.assertIn("now at revision 4, none approved", self.text(".ml-ref"))
        self.assertEqual(self.js("document.querySelectorAll('.ml-ref b, .mb-top b').length"), 0)
        self.assertIn("<b>light</b>", self.text(".ml-ref"))
        self.click("#mb-to-current")
        br.wait("document.querySelector('.ml-inline #mb-intent')")
        # renewed, then withdrawn: both stay in the history
        self.click(".ml-ref [data-renew]")
        br.wait("document.querySelectorAll('.ml-ref').length === 2")
        self.click(".ml-ref [data-unlink]")
        br.wait("document.querySelectorAll('.ml-ref[data-withdrawn=yes]').length === 2")
        self.assertIn("renewed at revision 4", self.text(".ml-ref").lower())  # capitals come from the style
        self.shot("c2_references_in_the_thread")
        self.assertEqual(self.a.q("SELECT * FROM messages WHERE conversation_id=? LIMIT ?", cv, len(messages)), messages)
        # duplicating, restoring and the history stay inside the conversation
        self.click("#mb-history")
        br.wait("document.querySelector('[data-testid=mb-history-list]')")
        self.click("[data-revision='2'] a")
        br.wait("document.querySelector('.ml-inline [data-testid=mb-readonly]')")
        self.click("#mb-restore")
        br.wait("(document.querySelector('.ml-inline #mb-intent') || {}).value === 'written in the conversation'")
        self.click("#mb-more")
        self.click("#mb-duplicate")
        self.dialog_ok()
        br.wait("(document.querySelector('.ml-inline .mb-title') || {value: ''}).value.includes('(alternative)')")
        self.assertEqual(self.js("location.hash"), self.hash(cv))

    def test_m20_from_a_workspace_conversation(self):
        cv = self.conv(None)
        self.talk(cv, None)
        mid = self.start("No project needed")
        self.br.type_into("#mb-intent", "only a thought")
        self.saved(2)
        self.assertEqual(self.a.q("SELECT project_id FROM moodboards WHERE id=?", mid), [(None,)])
        self.assertEqual(self.js("document.querySelectorAll('#mb-add-frame, #mb-add-still').length"), 0)

    def test_m23_words_create_nothing(self):
        cv, n = self.conv(), self.mood()
        self.talk(cv)
        self.say("make a moodboard")
        self.assertEqual((self.mood(), self.js("document.querySelectorAll('.ml-ref, .ml-inline .mb').length")), (n, 0))
        # opening the chooser stores nothing either
        self.click("#conv-moodboard")
        self.br.wait("document.querySelector('[data-testid=ml-chooser]')")
        self.assertEqual(self.mood(), n)

    def test_y2_unsaved_work(self):
        br, cv, other = self.br, self.conv(), self.conv()
        self.talk(cv)
        mid = self.start("Kept")
        br.type_into("#mb-intent", "unsaved thought")
        self.js("window.__root = document.querySelector('[data-testid=mb-root]')")
        self.say("a message while the board is open")
        self.assertEqual(self.js("[document.querySelector('#mb-intent').value, document.querySelector('[data-testid=mb-root]') === window.__root, document.querySelector('#conv-text').value, document.querySelector('[data-testid=mb-unsaved]').textContent]"),
                         ["unsaved thought", True, "", "Unsaved changes"])
        self.assertEqual(self.stored(mid)["current_revision"], 1)
        br.type_into("#conv-text", "half a mess")
        # another conversation, another page, another workspace: each asks, staying keeps both
        for go in (f"document.querySelector('[data-conv={other}] button').click()", "location.hash = '#/projects'", f"document.querySelector('#rail [data-ws={self.a.B}]').click()"):
            self.js(go)
            br.wait("document.querySelector('[data-testid=unsaved-warning]')")
            self.click("#dialog-cancel")
            br.wait("!document.querySelector('.cw-dialog')")
            self.assertEqual(self.js("[location.hash, document.querySelector('#mb-intent').value, document.querySelector('#conv-text').value]"), [self.hash(cv), "unsaved thought", "half a mess"], go)
        # a conflict here offers the same three ways
        self.save(mid, title="Changed elsewhere")
        self.click("#mb-save")
        self.conflict()
        self.assertEqual(self.js("['mb-save-on-top', 'mb-keep-alternative', 'mb-take-theirs'].map(i => !!document.getElementById(i))"), [True] * 3)
        self.shot("c3_conflict_in_the_conversation")
        self.click("#mb-keep-alternative")
        self.dialog_ok()
        br.wait("(document.querySelector('.ml-inline .mb-title') || {value: ''}).value === 'Kept (alternative)'")
        self.assertEqual((self.js("document.querySelector('#mb-intent').value"), self.stored(mid)["content"]["title"]), ("unsaved thought", "Changed elsewhere"))
        # the half-written message comes back after a visit to the page of the board
        self.click("#mb-own-page")
        br.wait("location.hash.startsWith('#/moodboards') && document.querySelector('[data-testid=mb-root]') && !document.querySelector('#conv-text')")
        self.talk(cv)
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "half a mess")
        self.talk(other)
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "")
        # words written while a message is on its way
        self.talk(cv)
        self.say("sent")
        self.assertEqual(self.js("document.querySelector('#conv-text').value"), "")
        self.js(f"location.hash = '#/projects'")
        br.wait_route("#/projects")


class Connected(Base):
    def records(self):
        """Everything stored, without the remembered page of the app itself (every page visit has been noted there since W1.5)."""
        s = self.a.state()
        return "\n".join(x for x in s[0].splitlines() if not x.startswith(('INSERT INTO "ui_state"', 'INSERT INTO "workspace_ui"'))), s[1:]

    def visit(self, h, wait):
        self.js(f"location.hash = {json.dumps(h)}")
        self.br.wait_route(h)
        self.br.wait(wait)

    def q(self, p="pA"):
        return f"brand={self.a.A}&project={getattr(self.a, p)}"

    def pick(self, title):
        """The board in the dialog that takes something from it (boards of other tests may be listed too)."""
        self.br.wait("document.querySelector('#ml-from')")
        self.choose("#ml-from", self.js(f"[...document.querySelectorAll('#ml-from option')].find(o => o.textContent.startsWith({json.dumps(title)})).value"))

    def test_y4_y5_direction(self):
        a, br, b = self.a, self.br, self.base()
        m = self.make(T.item(1, "palette", colours=[{"hex": "#2E7D5B", "name": "Leaf", "source": {"kind": "founder"}}]), title="Colour board")
        st, d = self.c.call("POST", b + "/consultation/directions", {"from": "brand_records"})
        self.assertEqual(st, 201, d)
        H = f"#/consult?{self.q()}"
        self.visit(H, "document.querySelector('[data-testid=direction-moodboards]')")
        self.click(f"[data-link-board={d['id']}]")
        self.choose("#ml-board", m["id"])
        br.type_into("#ml-note", "only the green")
        self.dialog_ok()
        br.wait("document.querySelector('[data-testid=direction-moodboards] [data-states=current]')")
        self.click("[data-tab=colour]")
        br.wait("document.querySelector('[data-role=accent]')")
        self.click("[data-role=accent]")
        self.click("#colour-from-board")
        self.pick("Colour board")
        br.wait("document.querySelector('[data-take-colour]')")
        self.shot("c4_take_a_colour")
        rows = a.q("SELECT choices, revision FROM directions WHERE id=?", d["id"])
        self.click("[data-take-colour='#2E7D5B'] button")
        br.wait("!document.querySelector('.cw-dialog') && document.querySelector('[data-testid=unsaved]')")
        self.assertIn("from moodboard “Colour board”, revision 1", self.text("[data-role=accent]"))
        self.assertEqual(a.q("SELECT choices, revision FROM directions WHERE id=?", d["id"]), rows)  # nothing before Save
        self.click("#save-draft")
        br.wait("!document.querySelector('[data-testid=unsaved]')")
        d = self.c.call("GET", b + "/consultation")[1]["directions"][0]
        self.assertEqual((d["choices"]["colour"]["accent"], d["choices"]["colour"]["sources"]["accent"]["kind"]), ("#2E7D5B", "founder"))
        self.shot("c5_direction_with_board")
        st, d = approve_via_preview(self.c.call, f"{b}/consultation/directions/{d['id']}/approve", {"revision": d["revision"]})
        self.assertEqual(st, 200, d)
        st, e = self.c.call("POST", b + "/consultation/directions", {"from": "approved"})
        self.js("location.hash = '#/projects'")
        br.wait_route("#/projects")
        self.visit(H, "document.querySelector('#ml-carry')")
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=direction-moodboards] [data-link]').length"), 0)
        self.click("#ml-carry")
        br.wait("document.querySelector('[data-testid=direction-moodboards] [data-link]') && !document.querySelector('#ml-carry')")
        self.assertEqual(a.q("SELECT target_id, withdrawn_at FROM moodboard_links WHERE target_kind='direction' AND board_id=? ORDER BY rowid", m["id"]), [(d["id"], None), (e["id"], None)])

    def test_y4_y5_y6_plan_production_overview(self):
        a, br, b = self.a, self.br, self.base()
        pic = self.upload(T.flat(64, 36, (9, 99, 9)), "leaf.png")
        m = self.make(T.item(1, image_id=pic["id"]), title="Shot board", language={"lighting": {"text": "One window"}})
        pl = a.plan(a.A, a.pA, [{"kind": "none"}])
        ct = pl["content"]
        ct["shot_list"]["shots"] = [{"id": "sh_hands1", "scene_id": None, "framing": "", "movement": "", "subject": "Hands", "duration_s": 2, "assets": "", "notes": "", "origin": "founder"}]
        ct["treatment"]["fields"]["visual_direction"] = {"text": "Calm", "source": None}
        st, pl = self.c.call("PUT", f"{b}/planning/plans/{pl['id']}", {"revision": pl["revision"], "content": ct, "deliverables": [{"key": k} for k in ("treatment", "storyboard", "shot_list")]})
        self.assertEqual(st, 200, pl)
        H = f"#/plan?{self.q()}"
        self.visit(H, "document.querySelector('[data-testid=plan-status]')")
        tab = lambda k: self.click(f"[data-tab={k}]")  # noqa: E731
        tab("treatment")
        br.wait("document.querySelector('[data-links=visual_direction]')")
        self.click("[data-links=visual_direction] [data-take=note]")
        self.pick("Shot board")
        br.wait("document.querySelector('[data-take-note=lighting]')")
        self.click("[data-take-note=lighting] button")
        br.wait("!document.querySelector('.cw-dialog')")
        self.assertEqual(self.js("document.querySelector('#tf-visual_direction').value"), "Calm\nOne window")
        tab("storyboard")
        self.click("[data-links=sb_card000] [data-take=image]")
        self.pick("Shot board")
        br.wait("document.querySelector('[data-take-item] img')")
        self.click("[data-take-item=mi_000001] button")
        br.wait("!document.querySelector('.cw-dialog') && document.querySelector('[data-item=sb_card000] img[data-img=upload]')")
        self.assertEqual(self.c.call("GET", f"{b}/planning")[1]["plans"][0]["content"]["storyboard"]["cards"][0]["image"], {"kind": "none"})
        self.click("#plan-save")
        br.wait("document.querySelector('[data-testid=plan-saved]')")
        cur = self.c.call("GET", f"{b}/planning")[1]["plans"][0]
        self.assertEqual((cur["content"]["storyboard"]["cards"][0]["image"], cur["content"]["treatment"]["fields"]["visual_direction"]["source"]), (T.up(pic["id"]), None))
        tab("shot_list")
        self.click("[data-link-board=sh_hands1]")
        self.choose("#ml-board", m["id"])
        self.dialog_ok()
        br.wait("document.querySelector('[data-links=sh_hands1] [data-states=current]')")
        self.shot("c6_shot_with_board")
        # production and overview only read
        self.js("document.querySelector('#plan-save').disabled")
        before = self.records()
        self.visit(f"#/production?{self.q()}", "document.querySelector('[data-testid=shot-boards-sh_hands1]')")
        self.assertIn("revision 1, exploring", self.text("[data-testid=shot-boards-sh_hands1]"))
        self.assertEqual(self.js("document.querySelectorAll('[data-testid=shot-boards-sh_hands1] button, [data-testid=shot-boards-sh_hands1] select').length"), 0)
        self.shot("c7_production")
        self.visit(f"#/overview?{self.q()}", "document.querySelector('[data-testid=ov-moodboards]')")
        self.assertEqual(self.js("[document.querySelectorAll('[data-entry=moodboards]').length, document.querySelectorAll('[data-testid=ov-moodboards] button').length]"), [1, 0])
        self.shot("c8_overview")
        self.assertEqual(self.records(), before)
        self.decide(m["id"], "approved", 1)
        self.save(m["id"], title="Later")
        self.js("location.hash = '#/projects'")
        br.wait_route("#/projects")
        self.visit(f"#/production?{self.q()}", "document.querySelector('[data-testid=shot-boards-sh_hands1]')")
        self.assertIn("approved revision 1", self.text("[data-testid=shot-boards-sh_hands1]"))
        self.assertIn("board changed since", self.text("[data-testid=shot-boards-sh_hands1]").lower())
        # the next plan version still shows the link
        st, cur = approve_via_preview(self.c.call, f"{b}/planning/plans/{cur['id']}/approve", {"revision": cur["revision"]})
        self.assertEqual(st, 200, cur)
        st, nxt = self.c.call("POST", f"{b}/planning/plans", {"from": cur["id"]})
        nxt["content"]["shot_list"]["shots"][0]["subject"] = "Other hands"
        st, nxt = self.c.call("PUT", f"{b}/planning/plans/{nxt['id']}", {"revision": nxt["revision"], "content": nxt["content"], "deliverables": nxt["deliverables"]})
        self.assertEqual(st, 200, nxt)
        for pid, want in ((nxt["id"], "board_changed target_changed"), (cur["id"], "board_changed")):
            self.visit(f"{H}&plan={pid}", "document.querySelector('[data-tab=shot_list]')")
            tab("shot_list")
            br.wait("document.querySelector('[data-links=sh_hands1] [data-link]')")
            self.assertEqual(self.js("document.querySelector('[data-links=sh_hands1] [data-link]').dataset.states"), want)
        self.click("[data-links=sh_hands1] [data-renew]")
        br.wait("document.querySelector('[data-links=sh_hands1] [data-states=current]')")

    def test_m21_without_boards(self):
        """A workspace that never had a board: no page mentions one as missing, every page works."""
        br, q = self.br, f"brand={self.a.B}&project={self.a.pB}"
        self.assertEqual(self.a.q("SELECT count(*) FROM moodboards WHERE brand_id=?", self.a.B), [(0,)])
        b = self.base("pB", self.a.B)
        st, d = self.c.call("POST", b + "/consultation/directions", {"from": "brand_records"})
        pl = self.a.plan(self.a.B, self.a.pB, [{"kind": "none"}])
        for h, sel in (("partner", "[data-testid=conversation]"), ("consult", "[data-testid=panel] *"), ("plan", "[data-testid=plan-status]"), ("production", "[data-testid=prod-shots]"), ("overview", "[data-testid=ov-entry]"), ("editing", "#main *"), ("office", "#main *"), ("references", "#main *")):
            self.visit(f"#/{h}?{q}", f"document.querySelector({json.dumps(sel)})")
            t = self.text().lower()
            self.assertEqual(self.js("document.querySelectorAll('.ml a, .ml button, [data-testid=direction-moodboards], [data-testid=ov-moodboards], .error').length"), 0, h)
            self.assertLessEqual(t.count("moodboard"), {"overview": 2}.get(h, 0), h)
        self.assertEqual(approve_via_preview(self.c.call, f"{b}/planning/plans/{pl['id']}/approve", {"revision": pl["revision"]})[0], 200)
        self.assertEqual(approve_via_preview(self.c.call, f"{b}/consultation/directions/{d['id']}/approve", {"revision": d["revision"]})[0], 200)

    def test_y7_frame_to_board(self):
        a, br = self.a, self.br
        S3.clip(self.dir / "ref.mp4", n=30)  # a real measured analysis of a synthetic clip, made by the app itself
        st, up = W1B.Base.upload(self.c, a.A, a.pA, self.dir / "ref.mp4")
        self.assertEqual(st, 201, up)
        up = up["asset"]
        jobs = self.c.call("GET", f"{self.base()}/assets/{up['id']}")[1]["jobs"]
        st, job = (200, jobs[0]) if jobs else self.c.call("POST", f"{self.base()}/assets/{up['id']}/jobs", {})
        self.assertEqual(W1B.Base.wait_job(self.c, a.A, a.pA, job["id"])["state"], "completed")
        m = self.make(text(1, "before"), title="Frame target")
        before = self.records()
        h = f"#/brand/{a.A}/project/{a.pA}/asset/{up['id']}"
        self.visit(h, "document.querySelector('[data-shot-index]')")
        self.click("[data-shot-index='0']")
        br.wait("document.querySelector('#frame-to-board')")
        self.click("#frame-to-board")
        br.wait("document.querySelector('#ml-frame-board')")
        self.choose("#ml-frame-board", m["id"])
        self.click("#dialog-confirm")
        br.wait("document.querySelector('[data-testid=mb-carried]')")
        self.assertIn("not stored yet", self.text("[data-testid=mb-carried]"))
        self.assertEqual((self.js("document.querySelectorAll('.mb-tile').length"), self.records()), (2, before))
        self.saved(2)
        it = self.stored(m["id"])["content"]["items"][1]
        self.assertEqual((it["kind"], it["link"]["asset_id"], it["link"]["job_id"]), ("frame", up["id"], job["id"]))
        br.wait("document.querySelector('.mb-tile[data-kind=frame] img').naturalWidth > 0")

    def test_m26_y13_still_in_the_editor(self):
        a, br = self.a, self.br
        aid, d = SM.new_id("as"), a.paths.media
        (d / aid).mkdir()
        f = d / aid / "original.mp4"
        S3.clip(f)
        sha = hashlib.sha256(f.read_bytes()).hexdigest()
        with closing(sqlite3.connect(a.root / "cw.sqlite3", isolation_level=None)) as c:
            c.execute("INSERT INTO assets (id, brand_id, project_id, original_filename, storage_name, container, bytes, sha256, media, authorisation, authorised_at, upload_id, created_at)"
                      " VALUES (?,?,?,'clip <i>one</i>.mp4','original.mp4','mp4',?,?,'{\"duration_s\": 1}','fictional',?,?,?)", (aid, a.A, a.pA, f.stat().st_size, sha, SM.now(), SM.new_id("up"), SM.now()))
        m = self.make(title="Stills")
        self.open(m["id"])
        self.click("#mb-add-still")
        br.wait(f"document.querySelector('[data-still-file={aid}]')")
        self.click(f"[data-inspect-still={aid}]")
        br.wait(f"document.querySelector('[data-take-still={aid}]')")
        self.assertIn("of 0 to 24", self.text(f"[data-still-file={aid}]"))
        br.type_into(f"[data-still-frame={aid}]", "13")
        self.click(f"[data-take-still={aid}]")
        br.wait("document.querySelector('[data-testid=mb-still-result] .error')")
        self.click("#mb-still-auth")
        self.click(f"[data-take-still={aid}]")
        br.wait("document.querySelectorAll('.mb-tile img').length === 1")
        self.click(".mb-tile .mb-open")
        self.shot("c9_still")
        t = self.text("[data-testid=mb-source]")
        self.assertIn("Source frame, not the edit", t)
        self.assertIn("frame 13 of clip <i>one</i>.mp4, taken by you", t)
        self.assertNotIn("uploaded", t)
        self.assertEqual(self.js("document.querySelectorAll('#main i').length"), 0)
        self.saved(2)
        u = a.q("SELECT frame, clip_sha256, source FROM picture_stills")
        self.assertEqual(u, [(13, sha, "upload")])
        # Y13: nothing on these pages claims judgement
        src = "".join((REPO / "cw/web" / x).read_text() for x in ("moodlink.js", "moodboard.js"))
        for word in ("suggested", "recognis", "matching", "match score"):
            hits = [line for line in src.splitlines() if word in line.lower() and not line.lstrip().startswith("//")]
            self.assertEqual(hits, [], word)


del B2.Base  # its test classes are not run again here

if __name__ == "__main__":
    unittest.main()

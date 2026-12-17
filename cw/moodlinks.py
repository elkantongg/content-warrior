"""F4-C.3 links from a moodboard revision to what it informs, and taking board content into a draft (docs/F4C3_ACCEPTANCE.md N2-N6).

A link is its own row. It changes neither side, blocks nothing and enters no plan source or AI package. Its states are worked out at reading from the
records as they are now. Adopting answers with a value that the draft's own save can store; nothing is written into the draft here."""
import json

from . import validation as v
from .consultation import _enum, _keys
from .editing import digest
from .moodboards import ITEM_ID, LANGUAGE, Moodboards, _links_of, images_of
from .pictures import blocked, place
from .planning import TREATMENT_FIELDS
from .production import shot_digest
from .store import Conflict, NotFound, new_id, now

KINDS = ("conversation", "direction", "treatment_field", "card", "shot")
PLAN = ("treatment_field", "card", "shot")
PREFIX = {"conversation": "cv", "direction": "cd", "treatment_field": "pl", "card": "pl", "shot": "pl"}
STATE_TEXT = {"current": "Current", "board_changed": "Board changed since", "target_changed": "Target changed since", "target_superseded": "Target superseded", "target_gone": "Target gone",
              "board_set_aside": "Board set aside", "source_withdrawn": "Source withdrawn"}
STANDING = {"approved": "approved revision {}", "approval_replaced": "revision {}, its approval was replaced by another revision", "approval_withdrawn": "revision {}, its approval was withdrawn", "exploring": "revision {}, exploring"}
FIELD = {"key_message": "Key message", "visual_direction": "Visual direction", "constraints": "Creative constraints"}


class Links:
    def __init__(self, store):
        self.store, self.boards = store, Moodboards(store)

    # ---- targets
    @staticmethod
    def _plan(c, b, p, plan):
        """The plan a link is read against: the named one, else the draft, else the approved one."""
        q = "SELECT * FROM plans WHERE brand_id=? AND project_id=?"
        r = c.execute(q + " AND id=?", (b, p, plan)).fetchone() if plan else c.execute(q + " AND status IN ('draft', 'approved') ORDER BY (status='draft') DESC, number DESC LIMIT 1", (b, p)).fetchone()
        return dict(r, content=json.loads(r["content"])) if r else None

    @staticmethod
    def _part(plan, kind, item):
        """(digest, label) of one part of a plan, or None."""
        ct = plan["content"]
        if kind == "treatment_field":
            return (digest({"text": ct["treatment"]["fields"][item]["text"]}), f"Plan {plan['number']}, treatment: {FIELD.get(item, item.replace('_', ' ').capitalize())}") if item in TREATMENT_FIELDS else None
        L = ct["storyboard"]["cards"] if kind == "card" else ct["shot_list"]["shots"]
        for i, x in enumerate(L):
            if x["id"] == item:
                return (digest({k: x[k] for k in ("scene_id", "caption", "image")}) if kind == "card" else shot_digest(x)), f"Plan {plan['number']}, {kind} {i + 1}"
        return None

    def _target(self, c, b, p, kind, tid, item, plan=None):
        """(digest, label, state) now. State: None, "target_superseded" or "target_gone"."""
        if kind == "conversation":
            r = c.execute("SELECT title FROM conversations WHERE id=? AND brand_id=? AND project_id IS ?", (tid, b, p)).fetchone()
            return ("", f"Conversation “{r['title']}”", None) if r else None
        if kind == "direction":
            r = c.execute("SELECT number, status, choices, note FROM directions WHERE id=? AND brand_id=? AND project_id=?", (tid, b, p)).fetchone()
            return (digest([json.loads(r["choices"]), r["note"]]), f"Direction {r['number']}", {"superseded": "target_superseded", "discarded": "target_gone"}.get(r["status"])) if r else None
        own = self._plan(c, b, p, tid)
        if not own:
            return None
        at = self._plan(c, b, p, plan) or own
        got = self._part(at, kind, item)
        if not got or at["status"] == "discarded":
            return (got or ("", None))[0], got[1] if got else None, "target_gone"
        return (*got, None)

    # ---- reading
    def _view(self, c, r, plan=None):
        b, p = r["brand_id"], r["project_id"]
        m = c.execute("SELECT * FROM moodboards WHERE id=?", (r["board_id"],)).fetchone()
        head = self.boards._head(c, m)
        ct = json.loads(self.boards._revision(c, m["id"], r["board_revision"])["content"])
        shas = {c.execute("SELECT sha256 FROM board_images WHERE id=?", (i,)).fetchone()[0] for i in images_of(ct)} | {c.execute("SELECT sha256 FROM assets WHERE id=?", (x["asset_id"],)).fetchone()[0] for x in _links_of(ct)}
        t = self._target(c, b, p, r["target_kind"], r["target_id"], r["target_item"], plan) or ("", None, "target_gone")
        gone = sum(1 for s in shas if blocked(c, b, s))
        states = ((["board_set_aside"] if head["state"] == "set_aside" else []) + (["board_changed"] if head["current_revision"] != r["board_revision"] else [])
                  + ([t[2]] if t[2] else []) + (["target_changed"] if t[2] != "target_gone" and t[0] != r["target_digest"] else []) + (["source_withdrawn"] if gone else [])) or ["current"]
        return {"id": r["id"], "project_id": p, "states": states, "state_labels": [STATE_TEXT[s] for s in states], "note": r["note"], "created_at": r["created_at"],
                "withdrawn_at": r["withdrawn_at"], "withdraw_reason": r["withdraw_reason"], "sources_withdrawn": gone,
                "board": {"id": m["id"], "project_id": m["project_id"], "title": ct["title"], "revision": r["board_revision"], **{k: head[k] for k in ("current_revision", "approved_revision", "state", "state_label")}},
                "target": {"kind": r["target_kind"], "id": r["target_id"], "item": r["target_item"], "label": r["target_label"], "label_now": t[1]},
                "production": self._informs(c, m, r["board_revision"])}

    def _informs(self, c, m, n):
        """The linked revision and its own standing; it stays the linked one whatever is approved later. `latest_approved` names another
        revision that is approved now. It is information, not what was linked (docs/F4C_FINAL_ACCEPTANCE.md R1, R2)."""
        ok, _, decisions = self.boards._standing(c, m)
        at, ended = None, None  # the last approval of revision n, and what ended it
        for d in decisions:
            if d["kind"] == "approved" and d["revision"] == n:
                at, ended = d, None
            elif at and not ended and d["kind"] in ("approved", "approval_withdrawn"):
                ended = d["kind"]
        standing = "exploring" if not at else {None: "approved", "approved": "approval_replaced", "approval_withdrawn": "approval_withdrawn"}[ended]
        return {"revision": n, "approved": standing == "approved", "standing": standing, "label": STANDING[standing].format(n), "latest_approved": ok if ok != n else None}

    def list(self, b, p, target=None, plan=None):
        """Links of one place. With `target` (a conversation or direction) also the withdrawn ones, as its history. `plan`: read plan parts against this version."""
        self.boards._scope(b, p)
        with self.store._conn() as c:
            if plan and not (p and self._plan(c, b, p, v.check_id(plan, "pl"))):
                raise NotFound("plan")
            q, a = "SELECT * FROM moodboard_links WHERE brand_id=? AND project_id IS ?", [b, p]
            if target:
                q, a = q + " AND target_id=?", a + [target]
            else:
                q += " AND withdrawn_at IS NULL"
            return [self._view(c, r, plan) for r in c.execute(q + " ORDER BY created_at, rowid", a).fetchall()]

    def of_board(self, b, p, mid):
        """What this board informs, in every project of its workspace."""
        self.boards.get(b, p, mid)
        with self.store._conn() as c:
            return [self._view(c, r) for r in c.execute("SELECT * FROM moodboard_links WHERE board_id=? AND brand_id=? AND withdrawn_at IS NULL ORDER BY created_at, rowid", (mid, b)).fetchall()]

    # ---- writing
    @staticmethod
    def _board(c, b, p, mid, n):
        """A board of this project or of the workspace itself, and one of its revisions."""
        r = c.execute("SELECT * FROM moodboards WHERE id=? AND brand_id=? AND (project_id IS NULL OR project_id IS ?)", (v.check_id(mid, "mb"), b, p)).fetchone()
        if not r:
            raise NotFound("moodboard")
        return r, json.loads(Moodboards._revision(c, r["id"], n)["content"])

    def create(self, b, p, body):
        self.boards._scope(b, p)
        v._check_keys(body, ["board", "revision", "target", "note", "renews"], required=("board", "revision", "target"))
        n, t = v._int("revision", body["revision"], 1), body["target"]
        _keys("target", t, ("kind", "id", "item"), ("kind", "id"))
        kind, note = _enum("target.kind", t["kind"], KINDS), v._str("note", body.get("note"), 300)
        tid, item = v.check_id(t["id"], PREFIX[kind]), t.get("item") or ""
        if not isinstance(item, str) or bool(item) != (kind in PLAN):
            raise v.ValidationError("target.item names the field, card or shot of a plan, and nothing else")
        renews = v.check_id(body["renews"], "ml") if body.get("renews") is not None else None

        def run(c):
            m, _ = self._board(c, b, p, body["board"], n)
            got = self._target(c, b, p, kind, tid, item, tid) if p or kind == "conversation" else None
            if not got or got[1] is None:
                raise NotFound("what this board should be linked to")
            if got[2]:
                raise Conflict("this is no longer there to be linked to" if got[2] == "target_gone" else "this version was superseded; link the current one")
            if kind in PLAN and self._plan(c, b, p, tid)["status"] not in ("draft", "approved"):
                raise Conflict("this plan version is closed; link the current one")
            if self.boards._standing(c, m)[1] == "set_aside":
                raise Conflict("this board is set aside; reopen it first")
            # a plan part is the same one in every version of the plan
            same = [x for x in c.execute("SELECT * FROM moodboard_links WHERE board_id=? AND brand_id=? AND project_id IS ? AND target_kind=? AND target_item=? AND withdrawn_at IS NULL",
                                         (m["id"], b, p, kind, item)) if kind in PLAN or x["target_id"] == tid]
            if renews and [x["id"] for x in same] != [renews]:
                raise Conflict("the link to renew is not the active one; look at it again")
            if same and not renews:
                raise Conflict(f"this board is already linked here (revision {same[0]['board_revision']})")
            if renews:
                c.execute("UPDATE moodboard_links SET withdrawn_at=?, withdraw_reason=? WHERE id=?", (now(), f"renewed at revision {n}", renews))
            lid = new_id("ml")
            c.execute("INSERT INTO moodboard_links (id, brand_id, project_id, board_id, board_revision, target_kind, target_id, target_item, target_digest, target_label, note, created_at)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (lid, b, p, m["id"], n, kind, tid, item, got[0], got[1], note, now()))
            return lid
        return self.get(b, p, self.boards._tx(run))

    def get(self, b, p, lid):
        with self.store._conn() as c:
            return self._view(c, self._row(c, b, p, lid))

    @staticmethod
    def _row(c, b, p, lid):
        r = c.execute("SELECT * FROM moodboard_links WHERE id=? AND brand_id=? AND project_id IS ?", (v.check_id(lid, "ml"), b, p)).fetchone()
        if not r:
            raise NotFound("moodboard link")
        return r

    def withdraw(self, b, p, lid, body):
        self.boards._scope(b, p)

        def run(c):
            r = self._row(c, b, p, lid)
            v._check_keys(body, ["reason"])
            if r["withdrawn_at"]:
                raise Conflict("this link is already withdrawn")
            c.execute("UPDATE moodboard_links SET withdrawn_at=?, withdraw_reason=? WHERE id=?", (now(), v._str("reason", body.get("reason"), 300) or "withdrawn", r["id"]))
        self.boards._tx(run)
        return self.get(b, p, lid)

    # ---- taking board content into a draft (N5, N6)
    def adopt(self, b, p, mid, body):
        self.boards._scope(b, p)
        with self.store._conn() as c:  # 404 before the body is looked at
            if not c.execute("SELECT 1 FROM moodboards WHERE id=? AND brand_id=? AND (project_id IS NULL OR project_id IS ?)", (v.check_id(mid, "mb"), b, p)).fetchone():
                raise NotFound("moodboard")
        v._check_keys(body, ["revision", "item", "colour", "note"], required=("revision",))
        n, what = v._int("revision", body["revision"], 1), [k for k in ("item", "note") if body.get(k) is not None]
        if len(what) != 1 or (body.get("colour") is not None and what != ["item"]):
            raise v.ValidationError("name one item (with colour = its place in the palette), or one note of the visual language")

        def run(c):
            m, ct = self._board(c, b, p, mid, n)
            src = {"board": m["id"], "revision": n, "title": ct["title"]}
            if what == ["note"]:
                k = _enum("note", body["note"], LANGUAGE)
                if not ct["language"].get(k, {}).get("text"):
                    raise NotFound(f"{k} note on revision {n}")
                return {"text": ct["language"][k]["text"], "from": src}
            if not isinstance(body["item"], str) or not ITEM_ID.match(body["item"]):
                raise v.ValidationError("item is invalid")
            it = next((x for x in ct["items"] if x["id"] == body["item"]), None)
            if not it:
                raise NotFound(f"item on revision {n}")
            if it["kind"] == "palette":
                i = v._int("colour", body.get("colour"), 0)
                if i >= len(it["colours"]):
                    raise NotFound("colour")
                return {"colour": self._colour(c, b, p, it["colours"][i], src), "from": src}
            if body.get("colour") is not None:
                raise v.ValidationError("only a palette has colours")
            if it["kind"] == "image":
                return {"image": {"kind": "upload", "image_id": self._use(c, b, p, it["image_id"])}, "from": src}
            if it["kind"] == "frame":
                self.boards._evidence(c, b, p, it["link"], ("frame_image",), "item")
                return {"image": {"kind": "reference", "link": it["link"]}, "from": src}
            raise v.ValidationError("a text item has no picture or colour to take")
        return self.boards._tx(run)

    @staticmethod
    def _use(c, b, p, i):
        u = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (i, b)).fetchone()
        if u["project_id"] == p:
            Moodboards._image(c, b, p, i)
            return i
        return place(c, b, p, u["picture_id"], u["original_filename"], i)[0]

    def _colour(self, c, b, p, x, src):
        s, tail = x["source"], f"moodboard “{src['title'][:34]}{'…' if len(src['title']) > 34 else ''}”, revision {src['revision']}"
        if s["kind"] == "measured":
            self.boards._measured(c, b, p, x["hex"], s["link"], "colour")
            return {"hex": x["hex"], "source": {"kind": "reference", "label": f"Mean colour of {s['link']['ref']} (measured)", "link": s["link"]}}
        if s["kind"] == "brand":
            q = next((q for q in self.store.get_brand(b)["palette"] if q["hex"] == x["hex"]), None)
            if q:
                return {"hex": x["hex"], "source": {"kind": "brand", "label": f"{q['name']} (brand palette)"[:80], "link": None}}
        if s["kind"] == "picked" and (why := blocked(c, b, c.execute("SELECT sha256 FROM board_images WHERE id=? AND brand_id=?", (s["image_id"], b)).fetchone()[0])):
            raise Conflict(f"the picture this colour was picked from is {why}; it cannot be taken")
        return {"hex": x["hex"], "source": {"kind": "founder", "label": f"from {tail}", "link": None}}

    # ---- for the project overview (Y6)
    def summary(self, b, p):
        with self.store._conn() as c:
            rows = c.execute("SELECT * FROM moodboards WHERE brand_id=? AND project_id=? ORDER BY updated_at DESC, rowid DESC", (b, p)).fetchall()
            out = []
            for r in rows:
                h = self.boards._head(c, r)
                if h["state"] != "set_aside":
                    out.append({"id": r["id"], "title": json.loads(self.boards._revision(c, r["id"], r["current_revision"])["content"])["title"], **{k: h[k] for k in ("state", "current_revision", "approved_revision")}})
        return {"boards": out[:10], "boards_total": len(out), "links": [x for x in self.list(b, p) if x["target"]["kind"] != "conversation"][:50]}



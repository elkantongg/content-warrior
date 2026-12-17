"""F4-D.1 unified version browser (docs/F4D_ARCHITECTURE.md §3, §12; docs/F4D1_ACCEPTANCE.md). READ ONLY: nothing here writes.

One adapter per kind over the existing history tables; no second store. A content revision (`kind:id@n`) names content; an event
(`kind:id#e<row>`, boards `#r<n>` or `#d<decision>`) names one history row. Several events can share one revision number (approval,
supersession, discard, promotion act on the content they find), so revisions are de-duplicated and every event is kept.
Historical content is judged by today's picture and reference permissions; versions routes serve no picture bytes.
"""
import bisect
import difflib
import json
import re

from . import validation as v
from .consultation import links_in
from .moodboards import STATES, Moodboards, compare as board_compare
from .pictures import Pictures, blocked
from .store import Conflict, NotFound

KINDS = ("plan", "direction", "board", "brand")
ADDRESS = re.compile(r"^(plan|direction|board|brand):([a-z]{2}_[0-9a-f]{16})(?:@([1-9][0-9]{0,8})|#([erd])([1-9][0-9]{0,11}))$")
PREFIX = {"plan": "pl", "direction": "cd", "board": "mb", "brand": "br"}
PAGE, PAGE_MAX = 50, 100
WORD_PRODUCT_MAX = 4_000_000  # amendment 9: decided before comparing, never by cutting a result
BRAND_RECORDED = tuple(v.BRAND_TEXT) + tuple(v.BRAND_LISTS)  # recorded creative fields (§12.2)
BRAND_UNVERSIONED = ("id", "created_at", "updated_at", "source", "version") + tuple(v.WS_FIELDS)
SECTIONS = (("scenes", "script", "scenes"), ("cards", "storyboard", "cards"), ("shots", "shot_list", "shots"), ("tasks", "schedule", "tasks"))
MARKS = ("locked", "origin", "provenance")  # reported apart from content changes
CONTENT_ACTIONS = {"plan": ("created", "saved", "repinned", "proposal_accepted", "restored"), "direction": ("created", "saved", "restored")}  # D.2: restored

matcher_calls = 0  # D6: how often a word comparison actually ran


def parse(address, kind):
    m = ADDRESS.match(address or "")
    if not m or m.group(1) != kind or not m.group(2).startswith(PREFIX[kind] + "_"):
        raise v.ValidationError(f"address must be a {kind} revision ({kind}:<id>@<n>) or event ({kind}:<id>#e<n>)")
    rid, n, ek, en = m.group(2), m.group(3), m.group(4), m.group(5)
    if n:
        return rid, ("revision", int(n))
    if (kind == "board") != (ek in "rd"):
        raise v.ValidationError("this kind has no such event")
    return rid, ("event", ek, int(en))


def words(text):
    return re.findall(r"\S+", text or "")


def word_diff(a, b):
    """Word-level differences of two texts, or None when the comparison would be too large (decided before running it)."""
    global matcher_calls
    wa, wb = words(a), words(b)
    if len(wa) * len(wb) > WORD_PRODUCT_MAX:
        return None
    matcher_calls += 1
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wa, wb, autojunk=False).get_opcodes():
        if tag == "equal":
            out.append({"op": "=", "n": i2 - i1})
        else:
            if i2 > i1:
                out.append({"op": "-", "words": wa[i1:i2]})
            if j2 > j1:
                out.append({"op": "+", "words": wb[j1:j2]})
    return out


def text_change(a, b):
    d = word_diff(a, b)
    return {"words": d} if d is not None else {"words": None, "note": "changed, word comparison not run (too long)"}


def _steady(old, new):
    """Ids that kept their order: the longest common subsequence of two orderings of the same ids (patience-free, O(n log n))."""
    pos = {x: i for i, x in enumerate(old)}
    seq = [pos[x] for x in new]
    tails, prev, idx = [], [None] * len(seq), []
    for i, s in enumerate(seq):
        k = bisect.bisect_left(tails, s)
        if k == len(tails):
            tails.append(s), idx.append(i)
        else:
            tails[k], idx[k] = s, i
        prev[i] = idx[k - 1] if k else None
    out, i = set(), idx[-1] if idx else None
    while i is not None:
        out.add(new[i])
        i = prev[i]
    return out


def items_diff(a_items, b_items):
    a, b = {x["id"]: x for x in a_items}, {x["id"]: x for x in b_items}
    both = [i for i in b if i in a]
    stay = _steady([i for i in a if i in b], both)
    changed, marks = [], []
    for i in both:
        f = sorted(k for k in set(a[i]) | set(b[i]) if k not in MARKS and a[i].get(k) != b[i].get(k))
        if f:
            changed.append({"id": i, "fields": f})
        m = {k: {"from": a[i].get(k), "to": b[i].get(k)} for k in MARKS if a[i].get(k) != b[i].get(k)}
        if m:
            marks.append({"id": i, **m})
    return {"added": [i for i in b if i not in a], "removed": [i for i in a if i not in b], "moved": [i for i in both if i not in stay],
            "changed": changed, "marks": marks}


def _lkey(x):
    return "/".join((x["asset_id"], x["job_id"], x["ref"]))


def plan_diff(A, B):
    ca, cb = A["content"], B["content"]
    out = {"sections": {k: items_diff(ca[top][key], cb[top][key]) for k, top, key in SECTIONS}, "treatment": {}}
    for f in sorted(set(ca["treatment"]["fields"]) | set(cb["treatment"]["fields"])):
        x, y = ca["treatment"]["fields"].get(f, {}), cb["treatment"]["fields"].get(f, {})
        d = {}
        if x.get("text", "") != y.get("text", ""):
            d["text"] = text_change(x.get("text", ""), y.get("text", ""))
        if x.get("source") != y.get("source"):
            d["source"] = {"from": x.get("source"), "to": y.get("source")}
        d.update({k: {"from": x.get(k), "to": y.get(k)} for k in MARKS if x.get(k) != y.get(k)})
        if d:
            out["treatment"][f] = d
    ra, rb = [_lkey(x) for x in ca["treatment"]["references"]], [_lkey(x) for x in cb["treatment"]["references"]]
    out["references"] = {"added": [x for x in rb if x not in ra], "removed": [x for x in ra if x not in rb]}
    out["deliverables"] = None if A["deliverables"] == B["deliverables"] else {"from": A["deliverables"], "to": B["deliverables"]}
    out["sources"] = sorted(k for k in set(A["sources"]) | set(B["sources"]) if A["sources"].get(k) != B["sources"].get(k))
    return out


def paths_diff(a, b, at=""):
    """Paths whose values differ; dicts are followed, other values compared whole."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            out += paths_diff(a.get(k), b.get(k), f"{at}.{k}" if at else k)
        return out
    return [] if a == b else [at]


def direction_diff(A, B):
    ea, eb = [_lkey(x) for x in A["evidence_links"]], [_lkey(x) for x in B["evidence_links"]]
    return {"choices": paths_diff(A["choices"], B["choices"]), "note": text_change(A["note"], B["note"]) if A["note"] != B["note"] else None,
            "evidence_links": {"added": [x for x in eb if x not in ea], "removed": [x for x in ea if x not in eb]}}


def brand_diff(A, B):
    out = {}
    for f in BRAND_RECORDED:
        x, y = A["fields"][f], B["fields"][f]
        if x != y:
            out[f] = text_change(x, y) if isinstance(x, str) and isinstance(y, str) else {"from": x, "to": y}
    return {"fields": out}


# ---------------------------------------------------------------- permission decorations (amendment 6): ids, labels and state only
def _picture(c, b, iid):
    r = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (iid, b)).fetchone()
    if not r:
        return {"id": iid, "available": False, "unavailable_reason": "not found", "label": None}
    u = Pictures.view(c, dict(r))
    return {"id": iid, "available": u["available"], "unavailable_reason": u["unavailable_reason"], "label": u["label"]}


def _reference(c, b, link):
    r = c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (link["asset_id"], b)).fetchone()
    why = blocked(c, b, r["sha256"]) if r else "not found"
    return {"key": _lkey(link), "available": why is None, "unavailable_reason": why}


def refs_of(kind, snap):
    """(picture ids, reference links) a snapshot refers to: uploads, picked-colour sources, storyboard and treatment references, direction
    evidence, colour and frame links, board frames and measured colours (D.1R R9)."""
    if snap is None:
        return [], []
    if kind == "plan":
        ct = snap["content"]
        cards = ct["storyboard"]["cards"]
        return ([cd["image"]["image_id"] for cd in cards if cd["image"]["kind"] == "upload"],
                [cd["image"]["link"] for cd in cards if cd["image"]["kind"] == "reference"] + list(ct["treatment"]["references"]))
    if kind == "direction":
        return [], links_in(snap["choices"], snap["evidence_links"])
    if kind == "board":
        its = snap["items"]
        cols = [col["source"] for it in its for col in it.get("colours", [])]
        return ([it["image_id"] for it in its if it["kind"] == "image"] + [s["image_id"] for s in cols if s["kind"] == "picked"],
                [it["link"] for it in its if it["kind"] == "frame"] + [s["link"] for s in cols if s["kind"] == "measured"])
    return [], []


def _decorate(c, b, kind, *snaps):
    pics, links = [], []
    for s in snaps:
        p, lk = refs_of(kind, s)
        pics += p
        links += lk
    return {"pictures": {i: _picture(c, b, i) for i in sorted(set(pics))},
            "references": {x["key"]: x for x in (_reference(c, b, link) for link in sorted({_lkey(x): x for x in links}.values(), key=_lkey))}}


# ---------------------------------------------------------------- bounded reading (D.1R): identities first, then only what a page or an address needs
EVENTS_PER_ENTRY = 20   # events carried in one history entry; the rest through events()
EVENTS_PAGE, EVENTS_PAGE_MAX = 100, 200
BRAND_STEPS_MAX = 5000  # recorded brand steps replayed in one request; beyond it the answer says so (409), nothing is guessed
CHAIN = {"plan": ("plans", "plan_revisions", "plan_id", ("deliverables", "content", "sources")),
         "direction": ("directions", "direction_revisions", "direction_id", ("choices", "note", "evidence_links"))}


def _snapshot(kind, row):
    if kind == "plan":
        return {"deliverables": json.loads(row["deliverables"]), "content": json.loads(row["content"]), "sources": json.loads(row["sources"])}
    return {"choices": json.loads(row["choices"]), "note": row["note"], "evidence_links": json.loads(row["evidence_links"])}


def _int_param(name, x, lo, hi, default):
    if x in (None, ""):
        return default
    if not (isinstance(x, int) or re.fullmatch(r"-?[0-9]{1,12}", str(x))):
        raise v.ValidationError(f"{name} must be a number")
    n = int(x)
    if not lo <= n <= hi:
        raise v.ValidationError(f"{name} must be {lo} to {hi}")
    return n


class Versions:
    def __init__(self, store):
        self.store = store

    def _read(self, fn):
        with self.store._conn() as c:
            c.execute("BEGIN")  # one consistent snapshot; nothing is written
            try:
                return fn(c)
            finally:
                c.execute("ROLLBACK")

    def _scope(self, kind, b, p):
        if kind == "brand":
            self.store.get_brand(b)
        elif kind == "board":
            self.store.get_project(b, p) if p else self.store.get_brand(b)
        else:
            if not p:
                raise NotFound(kind)
            self.store.get_project(b, p)

    @staticmethod
    def _page(limit, before):
        lim = _int_param("limit", limit, 1, PAGE_MAX, PAGE)
        if before in (None, ""):
            return lim, None
        if not re.fullmatch(r"[1-9][0-9]{0,11}", str(before)):
            raise v.ValidationError("before must be a positive number")
        return lim, int(before)

    # ------------------------------------------------------------ chains: plans and directions of one project
    @staticmethod
    def _recs(c, kind, b, p, rid=None):
        rt = CHAIN[kind][0]
        q = f"SELECT id, number, status, revision FROM {rt} WHERE brand_id=? AND project_id=?" + (" AND id=?" if rid else "")
        return {r["id"]: dict(r) for r in c.execute(q, (b, p, rid) if rid else (b, p))}

    @staticmethod
    def _chain_events(c, kind, rid, n, after=None, limit=EVENTS_PER_ENTRY):
        _, t, fk, _ = CHAIN[kind]
        rows = c.execute(f"SELECT id, action, status, detail, created_at, made_in FROM {t} WHERE {fk}=? AND revision=?" + (" AND id>?" if after else "") + " ORDER BY id LIMIT ?",
                         (rid, n, after, limit) if after else (rid, n, limit)).fetchall()
        return [{"key": r["id"], "address": f"{kind}:{rid}#e{r['id']}", "action": r["action"], "status_then": r["status"], "detail": r["detail"], "at": r["created_at"],
                 "made_in": r["made_in"]} for r in rows]  # F4-D.3R Q-d: where the revision was saved (NULL: unknown or not a save)

    @staticmethod
    def _inconsistent(c, kind, rid, n, count, first=None):
        """Rows at one revision that hold other content. Stored text is compared first; only differing texts are deserialised."""
        if count < 2:
            return False
        _, t, fk, cols = CHAIN[kind]
        cat = " || char(0) || ".join(cols)
        if c.execute(f"SELECT COUNT(DISTINCT {cat}) FROM {t} WHERE {fk}=? AND revision=?", (rid, n)).fetchone()[0] < 2:
            return False
        rows = c.execute(f"SELECT {', '.join(cols)} FROM {t} WHERE {fk}=? AND revision=? GROUP BY {cat} ORDER BY MIN(id)", (rid, n)).fetchall()
        base = first if first is not None else _snapshot(kind, rows[0])
        return any(_snapshot(kind, r) != base for r in rows[1:])

    def _chain_entry(self, c, kind, rec, n, key, count, snap=None):
        evs = self._chain_events(c, kind, rec["id"], n)
        return {"address": f"{kind}:{rec['id']}@{n}", "record": {"id": rec["id"], "number": rec["number"]}, "revision": n, "key": key,
                "created_at": evs[0]["at"], "action": evs[0]["action"], "inconsistent": self._inconsistent(c, kind, rec["id"], n, count, snap),
                "standing_now": {"record_status": rec["status"], "is_latest_of_record": rec["revision"] == n,
                                 "is_current_work": rec["status"] == "draft" and rec["revision"] == n,
                                 "is_approved": rec["status"] == "approved" and rec["revision"] == n},
                "events": evs, "events_total": count}

    def _chain_history(self, c, kind, b, p, lim, bef):
        recs = self._recs(c, kind, b, p)
        pointers = {"current_work": None, "approved": None}
        for r in recs.values():
            if r["status"] == "draft":
                pointers["current_work"] = f"{kind}:{r['id']}@{r['revision']}"
            elif r["status"] == "approved":
                pointers["approved"] = f"{kind}:{r['id']}@{r['revision']}"
        if not recs:
            return pointers, 0, [], None
        _, t, fk, _ = CHAIN[kind]
        ids = sorted(recs)
        marks = ",".join("?" * len(ids))
        base = f"FROM {t} WHERE {fk} IN ({marks}) AND brand_id=? AND project_id=? GROUP BY {fk}, revision"
        total = c.execute(f"SELECT COUNT(*) FROM (SELECT 1 {base})", (*ids, b, p)).fetchone()[0]
        rows = c.execute(f"SELECT {fk} AS rid, revision, MIN(id) AS k, COUNT(*) AS n {base}" + (" HAVING MIN(id) < ?" if bef else "") + " ORDER BY k DESC LIMIT ?",
                         (*ids, b, p, *((bef,) if bef else ()), lim + 1)).fetchall()
        more = len(rows) > lim
        rows = rows[:lim]
        entries = [self._chain_entry(c, kind, recs[r["rid"]], r["revision"], r["k"], r["n"]) for r in rows]
        return pointers, total, entries, rows[-1]["k"] if more else None

    def _chain_resolve(self, c, kind, b, p, aid, what):
        recs = self._recs(c, kind, b, p, aid)
        if aid not in recs:
            raise NotFound(f"{kind} {aid}")
        _, t, fk, cols = CHAIN[kind]
        ev = None
        if what[0] == "revision":
            n = what[1]
        else:
            r = c.execute(f"SELECT revision FROM {t} WHERE id=? AND {fk}=? AND brand_id=? AND project_id=?", (what[2], aid, b, p)).fetchone()
            if not r:
                raise NotFound(f"event {kind}:{aid}#e{what[2]}")
            n = r["revision"]
            e = c.execute(f"SELECT id, action, status, detail, created_at FROM {t} WHERE id=?", (what[2],)).fetchone()
            ev = {"address": f"{kind}:{aid}#e{e['id']}", "action": e["action"], "status_then": e["status"], "detail": e["detail"], "at": e["created_at"]}
        head = c.execute(f"SELECT MIN(id) AS k, COUNT(*) AS n FROM {t} WHERE {fk}=? AND revision=?", (aid, n)).fetchone()
        if not head["n"]:
            raise NotFound(f"revision {n} of {kind} {aid}")
        snap = _snapshot(kind, c.execute(f"SELECT {', '.join(cols)} FROM {t} WHERE id=?", (head["k"],)).fetchone())
        return self._chain_entry(c, kind, recs[aid], n, head["k"], head["n"], snap), snap, ev

    # ------------------------------------------------------------ boards
    @staticmethod
    def _board_standing(c, r):
        """Moodboards._standing, read as the two last relevant decisions instead of all of them."""
        last = c.execute("SELECT kind, revision FROM moodboard_decisions WHERE board_id=? AND kind IN ('approved','approval_withdrawn') ORDER BY id DESC LIMIT 1", (r["id"],)).fetchone()
        aside = c.execute("SELECT kind FROM moodboard_decisions WHERE board_id=? AND kind IN ('set_aside','reopened') ORDER BY id DESC LIMIT 1", (r["id"],)).fetchone()
        approved = last["revision"] if last and last["kind"] == "approved" else None
        state = "set_aside" if aside and aside["kind"] == "set_aside" else "exploring" if approved is None else "approved" if approved == r["current_revision"] else "approved_edited_since"
        return approved, state

    @staticmethod
    def _board_events(c, mid, n, rev_row=None, after=None, limit=EVENTS_PER_ENTRY):
        """Order: the revision row (key 0), then decisions by id."""
        out = []
        if after is None and rev_row is not None and limit > 0:
            out.append({"key": 0, "address": f"board:{mid}#r{n}", "action": rev_row["action"], "detail": rev_row["detail"], "at": rev_row["created_at"]})
        left = limit - len(out)
        if left > 0:
            out += [{"key": d["id"], "address": f"board:{mid}#d{d['id']}", "action": d["kind"], "detail": d["note"], "at": d["created_at"]} for d in c.execute(
                "SELECT id, kind, note, created_at FROM moodboard_decisions WHERE board_id=? AND revision=? AND id>? ORDER BY id LIMIT ?", (mid, n, after or 0, left))]
        return out

    def _board_entry(self, c, r, approved, state, rev_row):
        mid, n = r["id"], rev_row["revision"]
        count = 1 + c.execute("SELECT COUNT(*) FROM moodboard_decisions WHERE board_id=? AND revision=?", (mid, n)).fetchone()[0]
        return {"address": f"board:{mid}@{n}", "record": {"id": mid}, "revision": n, "key": n, "created_at": rev_row["created_at"], "action": rev_row["action"], "inconsistent": False,
                "standing_now": {"board_state": state, "board_state_label": STATES[state], "is_current_work": n == r["current_revision"], "is_approved": n == approved},
                "events": self._board_events(c, mid, n, rev_row), "events_total": count}

    def _board_history(self, c, b, p, mid, lim, bef):
        r = Moodboards._row(c, b, p, mid)
        approved, state = self._board_standing(c, r)
        pointers = {"current_work": f"board:{r['id']}@{r['current_revision']}", "approved": f"board:{r['id']}@{approved}" if approved else None}
        total = c.execute("SELECT COUNT(*) FROM moodboard_revisions WHERE board_id=?", (r["id"],)).fetchone()[0]
        rows = c.execute("SELECT revision, action, detail, created_at FROM moodboard_revisions WHERE board_id=?" + (" AND revision < ?" if bef else "") + " ORDER BY revision DESC LIMIT ?",
                         (r["id"], *((bef,) if bef else ()), lim + 1)).fetchall()
        more = len(rows) > lim
        rows = rows[:lim]
        return pointers, total, [self._board_entry(c, r, approved, state, x) for x in rows], rows[-1]["revision"] if more else None

    def _board_resolve(self, c, b, p, rid, aid, what):
        if aid != rid:
            raise NotFound(f"board {aid}")
        r = Moodboards._row(c, b, p, rid)
        approved, state = self._board_standing(c, r)
        ev = None
        if what[0] == "revision" or what[1] == "r":
            n = what[1] if what[0] == "revision" else what[2]
        else:
            d = c.execute("SELECT id, revision, kind, note, created_at FROM moodboard_decisions WHERE id=? AND board_id=?", (what[2], r["id"])).fetchone()
            if not d:
                raise NotFound(f"board:{aid}#d{what[2]}")
            n = d["revision"]
            ev = {"address": f"board:{aid}#d{d['id']}", "action": d["kind"], "detail": d["note"], "at": d["created_at"]}
        x = c.execute("SELECT revision, action, detail, created_at FROM moodboard_revisions WHERE board_id=? AND revision=?", (r["id"], n)).fetchone()
        if not x:
            raise NotFound(f"board:{aid}@{n}")
        entry = self._board_entry(c, r, approved, state, x)
        if what[0] == "event" and what[1] == "r":
            ev = entry["events"][0]
        snap = json.loads(Moodboards._revision(c, r["id"], n)["content"])  # format check included
        return entry, snap, ev

    # ------------------------------------------------------------ brand (§12.2): steps are replayed, one running state, nothing kept per version
    def _brand_head(self, c, b):
        row = c.execute("SELECT * FROM brands WHERE id=?", (b,)).fetchone()
        if not row:
            raise NotFound("brand")
        cur = self.store._brand_row(row)
        counts = dict(c.execute("SELECT replaced_version, COUNT(*) FROM brand_revisions WHERE brand_id=? GROUP BY replaced_version", (b,)).fetchall())
        floor = cur["version"]
        while floor > 1 and counts.get(floor - 1) == 1:
            floor -= 1
        return cur, floor  # versions floor..current are reconstructable by their recorded steps

    def _brand_entry(self, c, cur, floor, n):
        es = c.execute("SELECT id, changed_fields, created_at FROM brand_revisions WHERE brand_id=? AND replaced_version=? ORDER BY id LIMIT ?", (cur["id"], n - 1, EVENTS_PER_ENTRY)).fetchall()
        total = c.execute("SELECT COUNT(*) FROM brand_revisions WHERE brand_id=? AND replaced_version=?", (cur["id"], n - 1)).fetchone()[0]
        evs = []
        for e in es:
            ch = json.loads(e["changed_fields"])
            evs.append({"key": e["id"], "address": f"brand:{cur['id']}#e{e['id']}", "action": "changed", "changed_fields": ch,
                        "recorded_creative_change": any(k in BRAND_RECORDED for k in ch), "at": e["created_at"]})
        return {"address": f"brand:{cur['id']}@{n}", "record": {"id": cur["id"]}, "revision": n, "key": n, "created_at": evs[0]["at"] if evs else None,
                "available": n >= floor, "unavailable_reason": None if n >= floor else "history incomplete", "inconsistent": False,
                "standing_now": {"is_current_work": n == cur["version"], "is_approved": None}, "events": evs, "events_total": total}

    def _brand_fields(self, c, cur, floor, wanted):
        """Recorded creative fields at each version in `wanted`, replaying steps backwards from the current row with one running state.
        Returns {n: fields or None}; None when that version lies below the incomplete part or a step lacks a previous value."""
        lo, out = min(wanted), {}
        steps = cur["version"] - lo
        if steps > BRAND_STEPS_MAX:
            raise Conflict(f"version {lo} is {steps} recorded steps back; at most {BRAND_STEPS_MAX} are replayed in one request. "
                           "Open or compare a nearer version; nothing is guessed")
        run, ok = {k: cur[k] for k in BRAND_RECORDED}, True
        if cur["version"] in wanted:
            out[cur["version"]] = dict(run)
        # D.2 F3: versions below the floor are answered None at the end; they never invalidate newer wanted versions
        cursor = c.execute("SELECT replaced_version, changed_fields, previous_values FROM brand_revisions WHERE brand_id=? AND replaced_version >= ? AND replaced_version < ?"
                           " ORDER BY replaced_version DESC", (cur["id"], max(lo, floor), cur["version"]))
        for s in cursor:
            try:  # D.2 F3: an unreadable step is a broken step (this version and older unavailable), never a failure of newer ones
                prev, changed = json.loads(s["previous_values"]), json.loads(s["changed_fields"])
                if not isinstance(prev, dict) or not isinstance(changed, list):
                    raise ValueError
            except (ValueError, TypeError):
                ok, prev, changed = False, {}, []
            for k in changed:
                if k in BRAND_RECORDED:
                    if k not in prev:
                        ok = False
                    else:
                        run[k] = prev[k]
            if s["replaced_version"] in wanted:
                out[s["replaced_version"]] = dict(run) if ok else None
        return {n: out.get(n) if n >= floor else None for n in wanted}

    def _brand_resolve(self, c, b, aid, what, extra=()):
        if aid != b:
            raise NotFound(f"brand {aid}")
        cur, floor = self._brand_head(c, b)
        ev = None
        if what[0] == "revision":
            n = what[1]
        else:  # D.2 F4: the event row itself, never searched among the first events of its version
            s = c.execute("SELECT id, replaced_version, changed_fields, created_at FROM brand_revisions WHERE id=? AND brand_id=?", (what[2], b)).fetchone()
            if not s:
                raise NotFound(f"brand:{aid}#e{what[2]}")
            n = s["replaced_version"] + 1
            ch = json.loads(s["changed_fields"])
            ev = {"address": f"brand:{aid}#e{s['id']}", "action": "changed", "changed_fields": ch,
                  "recorded_creative_change": any(k in BRAND_RECORDED for k in ch), "at": s["created_at"]}
        if not 1 <= n <= cur["version"]:
            raise (NotFound if what[0] == "revision" else Conflict)(f"version {n} of this brand" + ("" if what[0] == "revision" else " is not in its recorded history; the event is inconsistent"))
        if what[0] == "event" and n < floor:
            raise Conflict(f"brand:{aid}#e{what[2]} belongs to version {n}, which cannot be reconstructed (history incomplete); nothing is guessed")
        entry = self._brand_entry(c, cur, floor, n)
        return entry, n, ev, cur, floor

    def _brand_snapshot(self, cur, fields, n):
        if fields is None:
            return None
        return {"fields": fields, **({"current_only": {k: cur[k] for k in BRAND_UNVERSIONED}} if n == cur["version"] else {})}

    # ------------------------------------------------------------ public reading
    def history(self, kind, b, p, rid=None, limit=None, before=None):
        lim, bef = self._page(limit, before)
        self._scope(kind, b, p)

        def run(c):
            if kind in CHAIN:
                pointers, total, entries, nxt = self._chain_history(c, kind, b, p, lim, bef)
            elif kind == "board":
                pointers, total, entries, nxt = self._board_history(c, b, p, rid, lim, bef)
            else:
                if rid and rid != b:
                    raise NotFound("brand")
                cur, floor = self._brand_head(c, b)
                pointers, total = {"current_work": f"brand:{b}@{cur['version']}", "approved": None}, cur["version"]
                top = min(cur["version"], bef - 1) if bef else cur["version"]
                ns = list(range(top, max(0, top - lim - 1), -1))
                entries = [self._brand_entry(c, cur, floor, n) for n in ns[:lim]]
                nxt = ns[lim - 1] if len(ns) > lim else None
            for e in entries:
                e.pop("key", None)
                for x in e["events"]:
                    x.pop("key", None)
            return {"kind": kind, "pointers": pointers, "total": total, "entries": entries, "next_before": nxt}
        return self._read(run)

    def _resolve(self, c, kind, b, p, rid, address):
        aid, what = parse(address, kind)
        if kind in CHAIN:
            return self._chain_resolve(c, kind, b, p, aid, what)
        if kind == "board":
            return self._board_resolve(c, b, p, rid, aid, what)
        entry, n, ev, cur, floor = self._brand_resolve(c, b, aid, what)
        return entry, self._brand_snapshot(cur, self._brand_fields(c, cur, floor, {n})[n], n), ev

    @staticmethod
    def _clean(entry):
        entry.pop("key", None)
        for x in entry["events"]:
            x.pop("key", None)
        return entry

    def at(self, kind, b, p, rid, address):
        self._scope(kind, b, p)

        def run(c):
            entry, snap, ev = self._resolve(c, kind, b, p, rid, address)
            out = {**self._clean(entry), "event": ev, "content": snap}
            if snap is None:
                out["note"] = "This version cannot be reconstructed: its brand history is incomplete. Nothing is guessed."
            else:
                out["permissions_now"] = _decorate(c, b, kind, snap)
            if entry["inconsistent"]:
                out["warning"] = "History rows at this revision hold different content; the first one is shown. Comparison with it is refused."
            return out
        return self._read(run)

    def events(self, kind, b, p, rid, address, after=None, limit=None):
        """Every event of one content revision, in order, page by page (D.1R R4)."""
        lim = _int_param("limit", limit, 1, EVENTS_PAGE_MAX, EVENTS_PAGE)
        aft = _int_param("after", after, 0, 10 ** 12, None)
        aid, what = parse(address, kind)
        if what[0] != "revision":
            raise v.ValidationError("events are listed for a revision address (kind:id@n)")
        self._scope(kind, b, p)

        def run(c):
            n = what[1]
            if kind in CHAIN:
                entry = self._chain_resolve_head(c, kind, b, p, aid, n)
                evs = self._chain_events(c, kind, aid, n, aft, lim + 1)
            elif kind == "board":
                if aid != rid:
                    raise NotFound(f"board {aid}")
                r = Moodboards._row(c, b, p, rid)
                x = c.execute("SELECT revision, action, detail, created_at FROM moodboard_revisions WHERE board_id=? AND revision=?", (r["id"], n)).fetchone()
                if not x:
                    raise NotFound(address)
                total = 1 + c.execute("SELECT COUNT(*) FROM moodboard_decisions WHERE board_id=? AND revision=?", (r["id"], n)).fetchone()[0]
                entry = {"events_total": total}
                evs = self._board_events(c, r["id"], n, x if aft is None else None, aft, lim + 1)
            else:
                e, n2, _, cur, floor = self._brand_resolve(c, b, aid, what)
                entry = {"events_total": e["events_total"]}
                evs = [{"key": s["id"], "address": f"brand:{b}#e{s['id']}", "action": "changed", "changed_fields": json.loads(s["changed_fields"]), "at": s["created_at"]}
                       for s in c.execute("SELECT id, changed_fields, created_at FROM brand_revisions WHERE brand_id=? AND replaced_version=? AND id>? ORDER BY id LIMIT ?",
                                          (b, n - 1, aft or 0, lim + 1))]
            more = len(evs) > lim
            evs = evs[:lim]
            nxt = evs[-1]["key"] if more else None
            for x in evs:
                x.pop("key", None)
            return {"address": f"{kind}:{aid}@{n}", "total": entry["events_total"], "events": evs, "next_after": nxt}
        return self._read(run)

    def _chain_resolve_head(self, c, kind, b, p, aid, n):
        if aid not in self._recs(c, kind, b, p, aid):
            raise NotFound(f"{kind} {aid}")
        _, t, fk, _ = CHAIN[kind]
        k = c.execute(f"SELECT COUNT(*) FROM {t} WHERE {fk}=? AND revision=?", (aid, n)).fetchone()[0]
        if not k:
            raise NotFound(f"revision {n} of {kind} {aid}")
        return {"events_total": k}

    def compare(self, kind, b, p, rid, a, bb):
        self._scope(kind, b, p)

        def run(c):
            if kind == "brand":
                (aa, wa), (ab, wb) = parse(a, kind), parse(bb, kind)
                ea, na, _, cur, floor = self._brand_resolve(c, b, aa, wa)
                eb, nb, _, _, _ = self._brand_resolve(c, b, ab, wb)
                got = self._brand_fields(c, cur, floor, {na, nb})
                sa, sb = self._brand_snapshot(cur, got[na], na), self._brand_snapshot(cur, got[nb], nb)
            else:
                (ea, sa, _), (eb, sb, _) = self._resolve(c, kind, b, p, rid, a), self._resolve(c, kind, b, p, rid, bb)
            for e, s in ((ea, sa), (eb, sb)):
                if e["inconsistent"]:
                    raise Conflict(f"{e['address']} is inconsistent in the history; it is not compared")
                if s is None:
                    raise Conflict(f"{e['address']} cannot be reconstructed (history incomplete); it is not compared")
            if kind == "plan":
                d = plan_diff(sa, sb)
            elif kind == "direction":
                d = direction_diff(sa, sb)
            elif kind == "board":
                d = board_compare([(rid, sa), (rid, sb)], {})
                d.pop("kind", None)
            else:
                d = brand_diff(sa, sb)
            return {"kind": kind, "a": ea["address"], "b": eb["address"], "differences": d, "permissions_now": _decorate(c, b, kind, sa, sb)}
        return self._read(run)

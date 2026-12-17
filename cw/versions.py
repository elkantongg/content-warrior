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
CONTENT_ACTIONS = {"plan": ("created", "saved", "repinned", "proposal_accepted"), "direction": ("created", "saved")}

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


def _decorate(c, b, pictures, links):
    return {"pictures": {i: _picture(c, b, i) for i in sorted(set(pictures))},
            "references": {x["key"]: x for x in (_reference(c, b, link) for link in links)}}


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

    # ------------------------------------------------------------ chains: plans and directions of one project
    @staticmethod
    def _chain_rows(c, kind, b, p):
        if kind == "plan":
            recs = {r["id"]: dict(r) for r in c.execute("SELECT id, number, status, revision FROM plans WHERE brand_id=? AND project_id=?", (b, p))}
            hist = c.execute("SELECT id, plan_id AS rid, revision, action, status, deliverables, content, sources, detail, created_at FROM plan_revisions"
                             " WHERE brand_id=? AND project_id=? ORDER BY id", (b, p)).fetchall()
        else:
            recs = {r["id"]: dict(r) for r in c.execute("SELECT id, number, status, revision FROM directions WHERE brand_id=? AND project_id=?", (b, p))}
            hist = c.execute("SELECT id, direction_id AS rid, revision, action, status, choices, note, evidence_links, detail, created_at FROM direction_revisions"
                             " WHERE brand_id=? AND project_id=? ORDER BY id", (b, p)).fetchall()
        return recs, [dict(h) for h in hist]

    @staticmethod
    def _snap(kind, h):
        if kind == "plan":
            return {"deliverables": json.loads(h["deliverables"]), "content": json.loads(h["content"]), "sources": json.loads(h["sources"])}
        return {"choices": json.loads(h["choices"]), "note": h["note"], "evidence_links": json.loads(h["evidence_links"])}

    def _chain(self, c, kind, b, p):
        """Content revisions (oldest first), each with every event at its number; plus the two pointers."""
        recs, hist = self._chain_rows(c, kind, b, p)
        revs, order = {}, []
        for h in hist:
            k = (h["rid"], h["revision"])
            ev = {"address": f"{kind}:{h['rid']}#e{h['id']}", "action": h["action"], "status_then": h["status"], "detail": h["detail"], "at": h["created_at"]}
            if k not in revs:
                revs[k] = {"key": h["id"], "rid": h["rid"], "revision": h["revision"], "first": h, "snap": self._snap(kind, h), "events": [], "inconsistent": False}
                order.append(k)
            elif self._snap(kind, h) != revs[k]["snap"]:
                revs[k]["inconsistent"] = True
            revs[k]["events"].append(ev)
        pointers = {"current_work": None, "approved": None}
        for r in recs.values():
            if r["status"] == "draft":
                pointers["current_work"] = f"{kind}:{r['id']}@{r['revision']}"
            elif r["status"] == "approved":
                pointers["approved"] = f"{kind}:{r['id']}@{r['revision']}"
        return recs, revs, order, pointers

    def _chain_entry(self, kind, recs, x):
        rec = recs[x["rid"]]
        return {"address": f"{kind}:{x['rid']}@{x['revision']}", "record": {"id": rec["id"], "number": rec["number"]}, "revision": x["revision"],
                "created_at": x["first"]["created_at"], "action": x["first"]["action"], "inconsistent": x["inconsistent"],
                "standing_now": {"record_status": rec["status"], "is_latest_of_record": rec["revision"] == x["revision"],
                                 "is_current_work": rec["status"] == "draft" and rec["revision"] == x["revision"],
                                 "is_approved": rec["status"] == "approved" and rec["revision"] == x["revision"]},
                "events": x["events"]}

    # ------------------------------------------------------------ boards
    @staticmethod
    def _board(c, b, p, mid):
        r = Moodboards._row(c, b, p, mid)
        approved, state, _ = Moodboards._standing(c, r)
        revs = [dict(x) for x in c.execute("SELECT id, revision, action, format_version, content, detail, created_at FROM moodboard_revisions WHERE board_id=? ORDER BY revision", (r["id"],))]
        decs = [dict(x) for x in c.execute("SELECT id, revision, kind, note, created_at FROM moodboard_decisions WHERE board_id=? ORDER BY id", (r["id"],))]
        return r, approved, state, revs, decs

    def _board_entry(self, r, approved, state, x, decs):
        mid, n = r["id"], x["revision"]
        ev = [{"address": f"board:{mid}#r{n}", "action": x["action"], "detail": x["detail"], "at": x["created_at"]}]
        ev += [{"address": f"board:{mid}#d{d['id']}", "action": d["kind"], "detail": d["note"], "at": d["created_at"]} for d in decs if d["revision"] == n]
        return {"address": f"board:{mid}@{n}", "record": {"id": mid}, "revision": n, "created_at": x["created_at"], "action": x["action"], "inconsistent": False,
                "standing_now": {"board_state": state, "board_state_label": STATES[state], "is_current_work": n == r["current_revision"], "is_approved": n == approved},
                "events": ev}

    # ------------------------------------------------------------ brand (§12.2)
    def _brand(self, c, b):
        row = c.execute("SELECT * FROM brands WHERE id=?", (b,)).fetchone()
        if not row:
            raise NotFound("brand")
        cur = self.store._brand_row(row)
        steps = [dict(x) for x in c.execute("SELECT id, replaced_version, changed_fields, previous_values, created_at FROM brand_revisions WHERE brand_id=? ORDER BY id", (b,))]
        by = {}
        for s in steps:
            by.setdefault(s["replaced_version"], []).append(s)
        versions, fields, broken = {cur["version"]: {k: cur[k] for k in BRAND_RECORDED}}, {k: cur[k] for k in BRAND_RECORDED}, False
        for n in range(cur["version"] - 1, 0, -1):
            got = by.get(n, [])
            if broken or len(got) != 1:
                broken = True
                versions[n] = None
                continue
            ch, prev = json.loads(got[0]["changed_fields"]), json.loads(got[0]["previous_values"])
            rec = [k for k in ch if k in BRAND_RECORDED]
            if any(k not in prev for k in rec):
                broken = True
                versions[n] = None
                continue
            fields = {**fields, **{k: prev[k] for k in rec}}
            versions[n] = dict(fields)
        events = {}
        for s in steps:
            events.setdefault(s["replaced_version"] + 1, []).append(s)
        return cur, versions, events, steps

    def _brand_entry(self, cur, versions, events, n):
        es = events.get(n, [])
        return {"address": f"brand:{cur['id']}@{n}", "record": {"id": cur["id"]}, "revision": n, "created_at": es[0]["created_at"] if es else None,
                "available": versions[n] is not None, "unavailable_reason": None if versions[n] is not None else "history incomplete",
                "inconsistent": False, "standing_now": {"is_current_work": n == cur["version"], "is_approved": None},
                "events": [{"address": f"brand:{cur['id']}#e{e['id']}", "action": "changed", "changed_fields": json.loads(e["changed_fields"]),
                            "recorded_creative_change": any(k in BRAND_RECORDED for k in json.loads(e["changed_fields"])), "at": e["created_at"]} for e in es]}

    # ------------------------------------------------------------ public reading
    @staticmethod
    def _page(limit, before):
        if limit in (None, ""):
            lim = PAGE
        elif isinstance(limit, int) or re.fullmatch(r"-?[0-9]{1,6}", str(limit)):
            lim = int(limit)
        else:
            raise v.ValidationError("limit must be a number")
        if not 1 <= lim <= PAGE_MAX:
            raise v.ValidationError(f"limit must be 1 to {PAGE_MAX}")
        if before in (None, ""):
            return lim, None
        if not re.fullmatch(r"[1-9][0-9]{0,11}", str(before)):
            raise v.ValidationError("before must be a positive number")
        return lim, int(before)

    def _scope(self, kind, b, p):
        if kind == "brand":
            self.store.get_brand(b)
        elif kind == "board":
            self.store.get_project(b, p) if p else self.store.get_brand(b)
        else:
            if not p:
                raise NotFound(kind)
            self.store.get_project(b, p)

    def history(self, kind, b, p, rid=None, limit=None, before=None):
        lim, bef = self._page(limit, before)
        self._scope(kind, b, p)

        def run(c):
            if kind in ("plan", "direction"):
                recs, revs, order, pointers = self._chain(c, kind, b, p)
                rows = [(revs[k]["key"], self._chain_entry(kind, recs, revs[k])) for k in order]
            elif kind == "board":
                r, approved, state, rv, decs = self._board(c, b, p, rid)
                pointers = {"current_work": f"board:{r['id']}@{r['current_revision']}", "approved": f"board:{r['id']}@{approved}" if approved else None}
                rows = [(x["revision"], self._board_entry(r, approved, state, x, decs)) for x in rv]
            else:
                if rid and rid != b:
                    raise NotFound("brand")
                cur, versions, events, _ = self._brand(c, b)
                pointers = {"current_work": f"brand:{b}@{cur['version']}", "approved": None}
                rows = [(n, self._brand_entry(cur, versions, events, n)) for n in sorted(versions)]
            rows.reverse()  # newest first
            total = len(rows)
            if bef is not None:
                rows = [x for x in rows if x[0] < bef]
            page = rows[:lim]
            return {"kind": kind, "pointers": pointers, "total": total, "entries": [e for _, e in page],
                    "next_before": page[-1][0] if len(rows) > lim else None}
        return self._read(run)

    def _resolve(self, c, kind, b, p, rid, address):
        """(entry, snapshot, event or None) for one address, scoped; never a fallback to another revision."""
        aid, what = parse(address, kind)
        if kind in ("board", "brand") and aid != (rid if kind == "board" else b):
            raise NotFound(f"{kind} {aid}")
        if kind in ("plan", "direction"):
            recs, revs, order, _ = self._chain(c, kind, b, p)
            if aid not in recs:
                raise NotFound(f"{kind} {aid}")
            if what[0] == "revision":
                x = revs.get((aid, what[1]))
                if not x:
                    raise NotFound(f"revision {what[1]} of {kind} {aid}")
                return self._chain_entry(kind, recs, x), x["snap"], None
            for x in revs.values():
                for e in x["events"]:
                    if e["address"] == address:
                        return self._chain_entry(kind, recs, x), x["snap"], e
            raise NotFound(f"event {address}")
        if kind == "board":
            r, approved, state, rv, decs = self._board(c, b, p, rid)
            n = what[1] if what[0] == "revision" else what[2] if what[1] == "r" else next((d["revision"] for d in decs if d["id"] == what[2]), None)
            x = next((y for y in rv if y["revision"] == n), None)
            if x is None:
                raise NotFound(f"{address}")
            entry = self._board_entry(r, approved, state, x, decs)
            ev = None if what[0] == "revision" else next(e for e in entry["events"] if e["address"] == address)
            Moodboards._revision(c, r["id"], n)  # format check
            return entry, json.loads(x["content"]), ev
        cur, versions, events, steps = self._brand(c, b)
        if what[0] == "revision":
            n = what[1]
        else:
            s = next((s for s in steps if s["id"] == what[2]), None)
            if not s:
                raise NotFound(f"{address}")
            n = s["replaced_version"] + 1
        if n not in versions:
            raise NotFound(f"version {n} of this brand")
        entry = self._brand_entry(cur, versions, events, n)
        ev = None if what[0] == "revision" else next((e for e in entry["events"] if e["address"] == address), None)
        if what[0] == "event" and ev is None:
            raise NotFound(f"{address}")
        snap = None if versions[n] is None else {"fields": versions[n], **({"current_only": {k: cur[k] for k in BRAND_UNVERSIONED}} if n == cur["version"] else {})}
        return entry, snap, ev

    def _decorations(self, c, kind, b, snap):
        if kind == "plan":
            ct = snap["content"]
            pics = [cd["image"]["image_id"] for cd in ct["storyboard"]["cards"] if cd["image"]["kind"] == "upload"]
            links = [cd["image"]["link"] for cd in ct["storyboard"]["cards"] if cd["image"]["kind"] == "reference"] + list(ct["treatment"]["references"])
            return _decorate(c, b, pics, links)
        if kind == "direction":
            return _decorate(c, b, [], links_in(snap["choices"], snap["evidence_links"]))
        if kind == "board":
            pics = [it["image_id"] for it in snap["items"] if it["kind"] == "image"]
            links = [it["link"] for it in snap["items"] if it["kind"] == "frame"] + [col["source"]["link"] for it in snap["items"] for col in it.get("colours", []) if col["source"]["kind"] == "measured"]
            return _decorate(c, b, pics, links)
        return {"pictures": {}, "references": {}}

    def at(self, kind, b, p, rid, address):
        self._scope(kind, b, p)

        def run(c):
            entry, snap, ev = self._resolve(c, kind, b, p, rid, address)
            out = {**entry, "event": ev, "content": snap}
            if snap is None:
                out["note"] = "This version cannot be reconstructed: its brand history is incomplete. Nothing is guessed."
            else:
                out["permissions_now"] = self._decorations(c, kind, b, snap)
            if entry["inconsistent"]:
                out["warning"] = "History rows at this revision hold different content; the first one is shown. Comparison with it is refused."
            return out
        return self._read(run)

    def compare(self, kind, b, p, rid, a, bb):
        self._scope(kind, b, p)

        def run(c):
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
            return {"kind": kind, "a": ea["address"], "b": eb["address"], "differences": d}
        return self._read(run)

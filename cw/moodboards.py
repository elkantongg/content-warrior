"""F4-C.1 moodboard records (docs/F4C_ARCHITECTURE.md §2, §4, §12; docs/F4C1_ACCEPTANCE.md). F4-C.2 (docs/F4C2_ACCEPTANCE.md): comparison and
selective copying between boards. The page is cw/web/moodboard.js, the export cw/moodboard_export.py.

A board is optional, belongs to a workspace and perhaps to one project of it. Every save is a new revision that can never change. A decision
(approved, approval withdrawn, set aside, reopened) is a separate row about one revision. Production reads the APPROVED revision; the founder edits the
CURRENT one, and both are always reported.

Everything here is founder input. Nothing is suggested, ranked or described by the app, and AI origin or provenance is refused.
"""
import json
import re

from . import validation as v
from .consultation import _enum, _keys, _link, _num, check_evidence_use, mean_rgb_hex
from .pictures import Pictures, blocked, permission, place
from .store import Conflict, NotFound, new_id, now

FORMAT = 1
MAX_ITEMS, MAX_SECTIONS, MAX_NOTES, MAX_CONTENT, MAX_OPEN = 60, 20, 20, 256 << 10, 30
LANGUAGE = ("composition", "framing", "lighting", "colour", "atmosphere", "texture", "movement", "typography")
KINDS, SIZES, STANCES = ("image", "frame", "palette", "text"), ("S", "M", "L"), ("take", "avoid", "unsure")
ITEM_ID, SECTION_ID, NOTE_ID = (re.compile(p + r"_[A-Za-z0-9]{6,20}\Z") for p in ("mi", "ms", "mn"))
STATES = {"exploring": "Exploring", "approved": "Approved", "approved_edited_since": "Approved, edited since", "set_aside": "Set aside"}


class NeedsConfirmation(Conflict):
    def __init__(self, msg, data):
        super().__init__(msg)
        self.data = data


# ---------------------------------------------------------------- shape
def _id(name, rx, x, seen):
    if not isinstance(x, str) or not rx.match(x):
        raise v.ValidationError(f"{name}.id is invalid")
    if x in seen:
        raise v.ValidationError(f"{name}: duplicate id {x}")
    seen.add(x)
    return x


def _flag(name, x):
    if not isinstance(x, bool):
        raise v.ValidationError(f"{name} must be true or false")
    return x


def _area(name, a, point_ok):
    _keys(name, a, ("x", "y", "w", "h"), ("x", "y"))
    out = {k: _num(f"{name}.{k}", a[k], 0, 1) for k in ("x", "y")}
    if "w" in a or "h" in a or not point_ok:
        _keys(name, a, ("x", "y", "w", "h"), ("x", "y", "w", "h"))
        out.update({k: _num(f"{name}.{k}", a[k], 0.001, 1) for k in ("w", "h")})
        if out["x"] + out["w"] > 1.000001 or out["y"] + out["h"] > 1.000001:
            raise v.ValidationError(f"{name} lies outside the picture")
    return out


def _aspects(name, x):
    if not isinstance(x, list) or len(x) > 8:
        raise v.ValidationError(f"{name} must be a list of at most 8 labels")
    return [v._str(f"{name}[{i}]", a, 40, required=True) for i, a in enumerate(x)]


def _stance(name, x):
    return None if x is None else _enum(name, x, STANCES)


def _colour(name, c):
    _keys(name, c, ("hex", "name", "source"), ("hex", "source"))
    s = c["source"]
    if not isinstance(s, dict):
        raise v.ValidationError(f"{name}.source must be an object")
    kind = _enum(f"{name}.source.kind", s.get("kind"), ("founder", "brand", "measured", "picked"))
    _keys(f"{name}.source", s, *(({"founder": ("kind",), "brand": ("kind", "version"), "measured": ("kind", "link"), "picked": ("kind", "image_id", "x", "y")}[kind],) * 2))
    src = {"kind": kind}
    if kind == "brand":
        src["version"] = v._int(f"{name}.source.version", s["version"], 1)
    elif kind == "measured":
        src["link"] = _link(f"{name}.source.link", s["link"])
    elif kind == "picked":
        src.update(image_id=v.check_id(s["image_id"], "im"), **{k: _num(f"{name}.source.{k}", s[k], 0, 1) for k in ("x", "y")})
    return {"hex": v._hex(f"{name}.hex", v._str(f"{name}.hex", c["hex"], 7, required=True)), "name": v._str(f"{name}.name", c.get("name"), 60), "source": src}


def _item(n, it, sections, seen):
    _keys(n, it, ("id", "kind", "section", "size", "text", "aspects", "stance", "reason", "annotations", "crop", "locked", "origin", "copied_from", "image_id", "link", "colours"), ("id", "kind"))
    kind = _enum(f"{n}.kind", it["kind"], KINDS)
    if it.get("origin", "founder") != "founder":
        raise v.ValidationError(f"{n}.origin: board items are founder input; no AI proposal path exists for boards")
    sec = it.get("section")
    if sec is not None and (not isinstance(sec, str) or sec not in sections):
        raise v.ValidationError(f"{n}.section must name a section of this board")
    out = {"id": _id(n, ITEM_ID, it["id"], seen), "kind": kind, "section": sec, "size": _enum(f"{n}.size", it.get("size", "M"), SIZES), "text": v._str(f"{n}.text", it.get("text"), 2000),
           "aspects": _aspects(f"{n}.aspects", it.get("aspects", [])), "stance": _stance(f"{n}.stance", it.get("stance")), "reason": v._str(f"{n}.reason", it.get("reason"), 1000),
           "origin": "founder"}
    for field, kinds in (("image_id", ("image",)), ("link", ("frame",)), ("colours", ("palette",)), ("crop", ("image", "frame")), ("annotations", ("image", "frame"))):
        if it.get(field) not in (None, []) and kind not in kinds:
            raise v.ValidationError(f"{n}: a {kind} item has no {field}")
    if kind == "image":
        out["image_id"] = v.check_id(it.get("image_id"), "im")
    elif kind == "frame":
        out["link"] = _link(f"{n}.link", it.get("link"))
    elif kind == "palette":
        cs = it.get("colours")
        if not isinstance(cs, list) or not 1 <= len(cs) <= 12:
            raise v.ValidationError(f"{n}.colours must be a list of 1 to 12 colours")
        out["colours"] = [_colour(f"{n}.colours[{i}]", c) for i, c in enumerate(cs)]
    elif not out["text"]:
        raise v.ValidationError(f"{n}: a text item needs words")
    if kind in ("image", "frame"):
        notes, ids = it.get("annotations") or [], set()
        if not isinstance(notes, list) or len(notes) > MAX_NOTES:
            raise v.ValidationError(f"{n}.annotations must be a list of at most {MAX_NOTES}")
        out["crop"] = None if it.get("crop") is None else _area(f"{n}.crop", it["crop"], False)
        out["annotations"] = []
        for i, a in enumerate(notes):
            m = f"{n}.annotations[{i}]"
            _keys(m, a, ("id", "area", "aspect", "stance", "text"), ("id", "area", "text"))
            out["annotations"].append({"id": _id(m, NOTE_ID, a["id"], ids), "area": _area(f"{m}.area", a["area"], True), "aspect": v._str(f"{m}.aspect", a.get("aspect"), 40),
                                       "stance": _stance(f"{m}.stance", a.get("stance")), "text": v._str(f"{m}.text", a["text"], 1000, required=True)})
    if _flag(f"{n}.locked", it.get("locked", False)):
        out["locked"] = True
    if it.get("copied_from") is not None:  # F4-C.2 L4: the shape only; _origins() decides whether it is true
        f = it["copied_from"]
        _keys(f"{n}.copied_from", f, *(("board", "revision", "item"),) * 2)
        if not isinstance(f["item"], str) or not ITEM_ID.match(f["item"]):
            raise v.ValidationError(f"{n}.copied_from.item is invalid")
        out["copied_from"] = {"board": v.check_id(f["board"], "mb"), "revision": v._int(f"{n}.copied_from.revision", f["revision"], 1), "item": f["item"]}
    return out


def content(ct):
    """The whole board as it will be stored. Unknown fields are refused, never dropped."""
    _keys("content", ct, ("title", "intent", "language", "sections", "items"), ("title",))
    lang = ct.get("language", {})
    _keys("content.language", lang, LANGUAGE)
    out = {"title": v._str("content.title", ct["title"], 120, required=True), "intent": v._str("content.intent", ct.get("intent"), 600), "language": {}, "sections": [], "items": []}
    for k in LANGUAGE:
        if k in lang:
            n = f"content.language.{k}"
            _keys(n, lang[k], ("text", "locked"), ("text",))
            x = {"text": v._str(f"{n}.text", lang[k]["text"], 1000)}
            if _flag(f"{n}.locked", lang[k].get("locked", False)):
                x["locked"] = True
            out["language"][k] = x
    for key, most in (("sections", MAX_SECTIONS), ("items", MAX_ITEMS)):
        if not isinstance(ct.get(key, []), list) or len(ct.get(key, [])) > most:
            raise v.ValidationError(f"content.{key} must be a list of at most {most}")
    ids = set()
    for i, s in enumerate(ct.get("sections", [])):
        n = f"content.sections[{i}]"
        _keys(n, s, ("id", "name"), ("id", "name"))
        out["sections"].append({"id": _id(n, SECTION_ID, s["id"], ids), "name": v._str(f"{n}.name", s["name"], 80, required=True)})
    seen = set()
    out["items"] = [_item(f"content.items[{i}]", it, ids, seen) for i, it in enumerate(ct.get("items", []))]
    size = len(json.dumps(out, ensure_ascii=False).encode())
    if size > MAX_CONTENT:
        raise v.ValidationError(f"the board has {size} bytes of content; the limit is {MAX_CONTENT}")
    return out


def images_of(ct):
    """Ids of uploaded pictures that a board's content names."""
    out = {it["image_id"] for it in ct["items"] if it["kind"] == "image"}
    return out | {c["source"]["image_id"] for it in ct["items"] for c in it.get("colours", []) if c["source"]["kind"] == "picked"}


def _links_of(ct):
    out = [it["link"] for it in ct["items"] if it["kind"] == "frame"]
    return out + [c["source"]["link"] for it in ct["items"] for c in it.get("colours", []) if c["source"]["kind"] == "measured"]


def _key(link):
    return (link["asset_id"], link["job_id"], link["ref"])


def _bare(x):
    return {k: val for k, val in x.items() if k != "locked"}


def locked_changes(old, new):
    """Locked parts of `old` that are not the same in `new` (the lock itself may be taken off)."""
    out = []
    for k, x in old["language"].items():
        if x.get("locked") and _bare(new["language"].get(k, {})) != _bare(x):
            out.append({"part": "language", "id": k, "text": x["text"][:80]})
    now_ = {it["id"]: it for it in new["items"]}
    for it in old["items"]:
        if it.get("locked") and _bare(now_.get(it["id"], {})) != _bare(it):
            out.append({"part": "item", "id": it["id"], "text": (it["text"] or it["kind"])[:80]})
    return out


# ---------------------------------------------------------------- comparison (F4-C.2 L5: differences only; nothing is scored or ranked)
def _steady(old, new):
    """Ids that kept their place: the longest common order of two lists of the same ids."""
    pos = {x: i for i, x in enumerate(old)}
    best = []  # best[i] = longest increasing run ending at new[i]
    for i, x in enumerate(new):
        run = max((best[j] for j in range(i) if pos[new[j]] < pos[x]), key=len, default=[])
        best.append(run + [x])
    return set(max(best, key=len, default=[]))


def _hexes(ct):
    return list(dict.fromkeys(c["hex"] for it in ct["items"] for c in it.get("colours", [])))


def compare(sides, shas):
    """Differences between 2 to 4 board contents. `sides` = [(board id, content)], `shas` = {image id: content hash}. Two revisions of one board are
    compared item by item (same id); different boards by what an item holds (same picture, frame, words or colours)."""
    cts = [ct for _, ct in sides]
    differ = lambda f: len({json.dumps(f(ct), sort_keys=True) for ct in cts}) > 1  # noqa: E731
    hexes = [_hexes(ct) for ct in cts]
    out = {"parts": [k for k in ("title", "intent") if differ(lambda ct: ct[k])]
           + [f"language.{k}" for k in LANGUAGE if differ(lambda ct: ct["language"].get(k, {}).get("text", ""))]
           + (["sections"] if differ(lambda ct: [s["name"] for s in ct["sections"]]) else []),
           "colours": {"everywhere": [x for x in hexes[0] if all(x in h for h in hexes)],
                       "only": [[x for x in h if not any(x in o for j, o in enumerate(hexes) if j != i)] for i, h in enumerate(hexes)]}}
    if len(sides) == 2 and sides[0][0] == sides[1][0]:
        a, b = ({it["id"]: it for it in ct["items"]} for ct in cts)
        both = [i for i in b if i in a]
        stay = _steady([i for i in a if i in b], both)
        changed = []
        for i in both:
            fields = sorted(k for k in set(a[i]) | set(b[i]) if k != "section" and a[i].get(k) != b[i].get(k))
            if a[i]["section"] != b[i]["section"]:
                fields.append("section")
            if fields:
                changed.append({"id": i, "fields": fields})
        return {"kind": "revisions", **out, "items": {"added": [i for i in b if i not in a], "removed": [i for i in a if i not in b], "moved": [i for i in both if i not in stay], "changed": changed}}

    def key(it):
        return {"image": lambda: shas[it["image_id"]], "frame": lambda: _key(it["link"]), "text": lambda: it["text"], "palette": lambda: tuple(sorted({c["hex"] for c in it["colours"]}))}[it["kind"]]()
    found = {}
    for i, ct in enumerate(cts):
        for it in ct["items"]:
            found.setdefault((it["kind"], key(it)), [[] for _ in cts])[i].append(it["id"])
    return {"kind": "boards", **out, "items": {"shared": [x for x in found.values() if sum(map(bool, x)) > 1],
                                               "only": [[i for x in found.values() if x[n] and sum(map(bool, x)) == 1 for i in x[n]] for n in range(len(cts))]}}


# ---------------------------------------------------------------- records
class Moodboards:
    """`p` None = a board of the workspace itself."""

    def __init__(self, store):
        self.store = store

    def _tx(self, fn):
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                out = fn(c)
                c.execute("COMMIT")
                return out
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    def _scope(self, b, p):
        self.store.get_project(b, p) if p else self.store.get_brand(b)

    @staticmethod
    def _row(c, b, p, mid):
        r = c.execute("SELECT * FROM moodboards WHERE id=? AND brand_id=? AND project_id IS ?", (v.check_id(mid, "mb"), b, p)).fetchone()
        if not r:
            raise NotFound("moodboard")
        return r

    @staticmethod
    def _revision(c, mid, n):
        r = c.execute("SELECT * FROM moodboard_revisions WHERE board_id=? AND revision=?", (mid, n)).fetchone()
        if not r:
            raise NotFound(f"revision {n} of this board")
        if r["format_version"] != FORMAT:
            raise Conflict(f"this board revision uses format {r['format_version']}, which this version of the app cannot read")
        return r

    @staticmethod
    def _standing(c, row):
        """Approved revision and state, derived from the decisions only."""
        ds = [dict(d) for d in c.execute("SELECT revision, kind, note, created_at FROM moodboard_decisions WHERE board_id=? ORDER BY id", (row["id"],))]
        approved, aside = None, False
        for d in ds:
            if d["kind"] == "approved":
                approved = d["revision"]
            elif d["kind"] == "approval_withdrawn":
                approved = None
            else:
                aside = d["kind"] == "set_aside"
        state = "set_aside" if aside else "exploring" if approved is None else "approved" if approved == row["current_revision"] else "approved_edited_since"
        return approved, state, ds

    # ---- reading
    def list(self, b, p):
        self._scope(b, p)
        with self.store._conn() as c:
            out = []
            for r in c.execute("SELECT * FROM moodboards WHERE brand_id=? AND project_id IS ? ORDER BY created_at, rowid", (b, p)).fetchall():
                ct = json.loads(self._revision(c, r["id"], r["current_revision"])["content"])
                covers = []  # F4-C.2: up to four pictures that may be shown, each with its source label
                for it in ct["items"]:
                    if it["kind"] == "image" and len(covers) < 4:
                        u = Pictures.view(c, dict(c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (it["image_id"], b)).fetchone()))
                        if u["available"] and "preview" in u["copies"]:
                            covers.append({"image_id": u["id"], "label": u["label"], "crop": it["crop"]})
                out.append({**self._head(c, r), "title": ct["title"], "intent": ct["intent"], "items": len(ct["items"]), "covers": covers})
            return out

    def _head(self, c, r):
        approved, state, _ = self._standing(c, r)
        return {"id": r["id"], "brand_id": r["brand_id"], "project_id": r["project_id"], "current_revision": r["current_revision"], "approved_revision": approved,
                "state": state, "state_label": STATES[state], "created_at": r["created_at"], "updated_at": r["updated_at"],
                "derived_from": {"board": r["derived_board"], "revision": r["derived_revision"]} if r["derived_board"] else None}

    def get(self, b, p, mid, revision=None):
        """The board at its current revision, at a numbered one, or at "approved". Pictures are judged by what is true NOW, also in old revisions."""
        self._scope(b, p)
        with self.store._conn() as c:
            r = self._row(c, b, p, mid)
            head = self._head(c, r)
            if revision in (None, ""):
                n = r["current_revision"]
            elif revision == "approved":
                n = head["approved_revision"]
                if n is None:
                    raise NotFound("an approved revision of this board")
            elif re.fullmatch(r"[1-9][0-9]{0,8}", str(revision)):
                n = int(revision)
            else:
                raise v.ValidationError("revision must be a number or 'approved'")
            rev = self._revision(c, r["id"], n)
            ct = json.loads(rev["content"])
            pics = {}
            for i in sorted(images_of(ct)):
                u = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (i, b)).fetchone()
                pics[i] = Pictures.view(c, dict(u))
            refs, evidence = {}, {}
            for link in _links_of(ct):
                a = c.execute("SELECT sha256, original_filename FROM assets WHERE id=? AND brand_id=?", (link["asset_id"], b)).fetchone()
                refs[link["asset_id"]] = {"available": blocked(c, b, a["sha256"]) is None, "permission": permission(c, b, a["sha256"]), "file": a["original_filename"]}
                e = c.execute("SELECT type, t_start, value FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND ref=?", (link["job_id"], link["asset_id"], b, link["ref"])).fetchone()
                evidence["/".join(_key(link))] = {"type": e["type"], "t_start": e["t_start"], "jpg": json.loads(e["value"]).get("jpg")}
            return {**head, "revision": n, "is_current": n == r["current_revision"], "is_approved": n == head["approved_revision"], "action": rev["action"], "detail": rev["detail"],
                    "saved_at": rev["created_at"], "content": ct, "source_entries": json.loads(rev["source_entries"]), "images": pics, "references": refs, "evidence": evidence}

    def history(self, b, p, mid):
        self._scope(b, p)
        with self.store._conn() as c:
            r = self._row(c, b, p, mid)
            revs = [dict(x) for x in c.execute("SELECT revision, action, detail, created_at FROM moodboard_revisions WHERE board_id=? ORDER BY revision DESC", (r["id"],))]
            return {**self._head(c, r), "revisions": revs, "decisions": self._standing(c, r)[2][::-1]}

    def compare(self, b, p, spec):
        """`spec` = "mb_….3-mb_…": 2 to 4 boards of this place, each with an optional revision number."""
        self._scope(b, p)
        parts = (spec or "").split("-")
        if not 2 <= len(parts) <= 4:
            raise v.ValidationError("compare needs 2 to 4 boards or revisions")
        views = [self.get(b, p, *((x.split(".", 1) + [None])[:2])) for x in parts]
        shas = {i: u["sha256"] for x in views for i, u in x["images"].items()}
        return {"sides": views, "differences": compare([(x["id"], x["content"]) for x in views], shas)}

    # ---- writing
    @staticmethod
    def _origins(c, prev, it, n, known):
        """F4-C.2 L4: an origin is accepted only as a record of the app already holds it, for this very item."""
        held = [x for x in (prev or {"items": []})["items"] if x["id"] == it["id"]]
        for mid in known if not held else ():  # an item that was removed and is brought back from the history
            for r in c.execute("SELECT content FROM moodboard_revisions WHERE board_id=?", (mid,)):
                held += [x for x in json.loads(r["content"])["items"] if x["id"] == it["id"]]
        if not any(x.get("copied_from") == it["copied_from"] for x in held):
            raise v.ValidationError(f"{n}.copied_from is written by the app only, when an item is copied")

    def _check(self, c, b, p, prev, ct, known=()):
        """Everything NEW must exist here and now. What the previous revision already held may stay, also when its picture was withdrawn since."""
        had = images_of(prev) if prev else set()
        for i in sorted(images_of(ct) - had):
            u = c.execute("SELECT sha256 FROM board_images WHERE id=? AND brand_id=? AND project_id IS ?", (i, b, p)).fetchone()
            if not u:
                raise NotFound(f"image {i} in this {'project' if p else 'workspace'}")
            why = blocked(c, b, u["sha256"])
            if why:
                raise Conflict(f"image {i} is {why}; it cannot be placed")
        had_origin = {x["id"] for x in prev["items"] if x.get("copied_from")} if prev else set()
        old_links = {_key(x) for x in _links_of(prev)} if prev else set()
        brand = self.store.get_brand(b)
        old_colours = [x for it in (prev["items"] if prev else []) for x in it.get("colours", [])]
        for i, it in enumerate(ct["items"]):
            n = f"content.items[{i}]"
            if it["kind"] == "frame" and _key(it["link"]) not in old_links:
                self._evidence(c, b, p, it["link"], ("frame_image",), n)
            if it.get("copied_from"):
                self._origins(c, prev, it, n, known)
            elif it["id"] in had_origin:
                raise v.ValidationError(f"{n}.copied_from is missing; where an item was copied from stays recorded")
            for j, x in enumerate(it.get("colours", [])):
                if x in old_colours:
                    continue
                s = x["source"]
                if s["kind"] == "brand" and (s["version"] != brand["version"] or x["hex"] not in [q["hex"] for q in brand["palette"]]):
                    raise v.ValidationError(f"{n}.colours[{j}] is not a colour of the brand record at version {brand['version']}")
                if s["kind"] == "measured":
                    r = self._evidence(c, b, p, s["link"], ("shot",), f"{n}.colours[{j}]")
                    if mean_rgb_hex(json.loads(r["value"])["mean_rgb"]) != x["hex"]:
                        raise v.ValidationError(f"{n}.colours[{j}] does not equal the measured mean colour of {s['link']['ref']}")

    @staticmethod
    def _evidence(c, b, p, link, types, name):
        if p is None:
            raise v.ValidationError(f"{name}: reference evidence belongs to a project; a workspace board cannot cite it")
        r = check_evidence_use(c, b, p, link, types, name)
        why = blocked(c, b, c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (link["asset_id"], b)).fetchone()[0])
        if why:
            raise Conflict(f"{name}: this reference is {why}; it cannot be placed")
        return r

    @staticmethod
    def _sources(c, b, ct):
        """Which source entry was current for each picture and reference at this save (a note for the history, never the permission)."""
        out = {}
        for i in images_of(ct):
            out[i] = permission(c, b, c.execute("SELECT sha256 FROM board_images WHERE id=? AND brand_id=?", (i, b)).fetchone()[0])["seq"]
        for x in _links_of(ct):
            out[x["asset_id"]] = permission(c, b, c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (x["asset_id"], b)).fetchone()[0])["seq"]
        return out

    def _store(self, c, b, mid, n, action, ct, detail=""):
        c.execute("INSERT INTO moodboard_revisions (board_id, brand_id, revision, action, format_version, content, source_entries, detail, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                  (mid, b, n, action, FORMAT, json.dumps(ct, ensure_ascii=False), json.dumps(self._sources(c, b, ct), sort_keys=True), detail, now()))

    def _new(self, c, b, p, action, ct, origin=None, detail=""):
        rows = c.execute("SELECT * FROM moodboards WHERE brand_id=? AND project_id IS ?", (b, p)).fetchall()
        if sum(self._standing(c, r)[1] != "set_aside" for r in rows) >= MAX_OPEN:
            raise Conflict(f"there are already {MAX_OPEN} open boards here; set one aside first")
        mid, ts = new_id("mb"), now()
        c.execute("INSERT INTO moodboards (id, brand_id, project_id, derived_board, derived_revision, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
                  (mid, b, p, *(origin or (None, None)), ts, ts))
        self._store(c, b, mid, 1, action, ct, detail)
        return mid

    def create(self, b, p, body):
        self._scope(b, p)
        v._check_keys(body, ["content", "from"], required=("content",))
        ct, src = content(body["content"]), body.get("from")
        if src is not None:  # F4-C.2 U5: work that could not be saved becomes an alternative of the board it was made on
            _keys("from", src, *(("board", "revision"),) * 2)
            src = (v.check_id(src["board"], "mb"), v._int("from.revision", src["revision"], 1))

        def run(c):
            prev = None
            if src:
                self._row(c, b, p, src[0])
                prev = json.loads(self._revision(c, *src)["content"])
            self._check(c, b, p, prev, ct, src[:1] if src else ())
            return self._new(c, b, p, "created", ct, src, f"own version of board {src[0]}, made from revision {src[1]}" if src else "")
        return self.get(b, p, self._tx(run))

    def _current(self, c, b, p, mid, revision):
        """The board row, for a change that names the revision it was made on."""
        r = self._row(c, b, p, mid)
        if r["current_revision"] != revision:
            raise Conflict(f"the board changed since revision {revision} (now {r['current_revision']}); reload before saving")
        if self._standing(c, r)[1] == "set_aside":
            raise Conflict("this board is set aside; reopen it first")
        return r

    def _advance(self, c, b, r, action, ct, detail=""):
        n = r["current_revision"] + 1
        self._store(c, b, r["id"], n, action, ct, detail)
        c.execute("UPDATE moodboards SET current_revision=?, updated_at=? WHERE id=? AND current_revision=?", (n, now(), r["id"], r["current_revision"]))

    def save(self, b, p, mid, body):
        self.get(b, p, mid)  # 404 before the body is looked at
        v._check_keys(body, ["revision", "content"], required=("revision", "content"))
        n, ct = v._int("revision", body["revision"], 1), content(body["content"])

        def run(c):
            r = self._current(c, b, p, mid, n)
            prev = json.loads(self._revision(c, mid, n)["content"])
            if ct == prev:
                raise Conflict("nothing changed; no revision was made")
            hit = locked_changes(prev, ct)
            if hit:
                raise Conflict("locked: " + ", ".join(h["id"] for h in hit) + ". Unlock first, then change or remove")
            self._check(c, b, p, prev, ct, (mid,))
            self._advance(c, b, r, "saved", ct)
        self._tx(run)
        return self.get(b, p, mid)

    def restore(self, b, p, mid, body):
        """The content of an earlier revision as a NEW revision. Pictures withdrawn or deleted since stay so."""
        self.get(b, p, mid)
        v._check_keys(body, ["revision", "from", "confirm_locked"], required=("revision", "from"))
        n, frm = v._int("revision", body["revision"], 1), v._int("from", body["from"], 1)
        ok = body.get("confirm_locked", [])
        if not isinstance(ok, list) or not all(isinstance(x, str) for x in ok):
            raise v.ValidationError("confirm_locked must be a list of ids")

        def run(c):
            r = self._current(c, b, p, mid, n)
            old, cur = json.loads(self._revision(c, mid, frm)["content"]), json.loads(self._revision(c, mid, n)["content"])
            if old == cur:
                raise Conflict("the board already has this content")
            hit = locked_changes(cur, old)
            if {h["id"] for h in hit} != set(ok):
                raise NeedsConfirmation("restoring this revision changes locked parts; confirm exactly these" if hit else "nothing locked would change; confirm_locked must be empty",
                                        {"locked_changes": hit})
            self._advance(c, b, r, "restored", old, f"content of revision {frm}" + (f"; locked parts changed with confirmation: {', '.join(sorted(ok))}" if ok else ""))
        self._tx(run)
        return self.get(b, p, mid)

    def duplicate(self, b, p, mid, body):
        """A new board from one revision, in the same place or from the workspace into one of its projects. Pictures gain a use there, never a copy."""
        self.get(b, p, mid)
        v._check_keys(body, ["revision", "title", "project_id"], required=("revision",))
        n, to = v._int("revision", body["revision"], 1), p
        if body.get("project_id") is not None:
            to = v.check_id(body["project_id"], "pr")
            if p is not None and to != p:
                raise v.ValidationError("a project board can only be duplicated inside its project")
            self.store.get_project(b, to)
        title = v._str("title", body.get("title"), 120)

        def run(c):
            ct = json.loads(self._revision(c, mid, n)["content"])
            if title:
                ct["title"] = title
            if to != p:
                new = {}
                for i in sorted(images_of(ct)):
                    u = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (i, b)).fetchone()
                    why = blocked(c, b, u["sha256"])
                    if why:
                        raise Conflict(f"image {i} ({u['original_filename']}) is {why} and cannot be placed in another project; remove it from the board first")
                    new[i] = place(c, b, to, u["picture_id"], u["original_filename"], i)[0]
                for it in ct["items"]:
                    if it["kind"] == "image":
                        it["image_id"] = new[it["image_id"]]
                    for x in it.get("colours", []):
                        if x["source"]["kind"] == "picked":
                            x["source"]["image_id"] = new[x["source"]["image_id"]]
            return self._new(c, b, to, "duplicated", ct, (mid, n), f"from board {mid}, revision {n}")
        return self.get(b, to, self._tx(run))

    def combine(self, b, p, mid, body):
        """F4-C.2 U9: copies chosen items of another board of this place to the end of this one, as a new revision."""
        self.get(b, p, mid)
        v._check_keys(body, ["revision", "from", "items"], required=("revision", "from", "items"))
        n, src, ids = v._int("revision", body["revision"], 1), body["from"], body["items"]
        _keys("from", src, *(("board", "revision"),) * 2)
        sid, rev = v.check_id(src["board"], "mb"), v._int("from.revision", src["revision"], 1)
        if not isinstance(ids, list) or not ids or len(ids) > MAX_ITEMS or not all(isinstance(x, str) for x in ids) or len(set(ids)) != len(ids):
            raise v.ValidationError(f"items must be a list of 1 to {MAX_ITEMS} different item ids")
        if sid == mid:
            raise v.ValidationError("these items are already on this board")

        def run(c):
            r = self._current(c, b, p, mid, n)
            self._row(c, b, p, sid)
            have = {it["id"]: it for it in json.loads(self._revision(c, sid, rev)["content"])["items"]}
            missing = [x for x in ids if x not in have]
            if missing:
                raise NotFound(f"item {missing[0]} on revision {rev} of that board")
            ct, uses = json.loads(self._revision(c, mid, n)["content"]), {}
            if len(ct["items"]) + len(ids) > MAX_ITEMS:
                raise v.ValidationError(f"the board would have {len(ct['items']) + len(ids)} items; the limit is {MAX_ITEMS}")

            def use(i):  # every copy is a new placement: judged here, in the transaction that stores it
                u = c.execute("SELECT * FROM board_images WHERE id=? AND brand_id=?", (i, b)).fetchone()
                uses[i] = place(c, b, p, u["picture_id"], u["original_filename"], i)[0]
                return uses[i]
            for x in ids:
                it = {k: val for k, val in have[x].items() if k != "locked"}
                it.update(id="mi_" + new_id("mb")[3:], section=None, copied_from={"board": sid, "revision": rev, "item": x})
                if it["kind"] == "image":
                    it["image_id"] = use(it["image_id"])
                elif it["kind"] == "frame":
                    self._evidence(c, b, p, it["link"], ("frame_image",), f"item {x}")
                for col in it.get("colours", []):
                    if col["source"]["kind"] == "picked":
                        col["source"]["image_id"] = use(col["source"]["image_id"])
                ct["items"].append(it)
            ct = content(ct)  # size limits
            self._advance(c, b, r, "saved", ct, f"{len(ids)} item{'s' if len(ids) != 1 else ''} copied from board {sid}, revision {rev}")
        self._tx(run)
        return self.get(b, p, mid)

    def decide(self, b, p, mid, body):
        self.get(b, p, mid)
        v._check_keys(body, ["kind", "revision", "note"], required=("kind", "revision"))
        kind, n = _enum("kind", body["kind"], ("approved", "approval_withdrawn", "set_aside", "reopened")), v._int("revision", body["revision"], 1)
        note = v._str("note", body.get("note"), 1000)

        def run(c):
            r = self._row(c, b, p, mid)
            approved, state, _ = self._standing(c, r)
            if kind == "approval_withdrawn":
                if approved is None or n != approved:
                    raise Conflict(f"revision {n} is not the approved one" + (f" (that is {approved})" if approved else "; no revision is approved"))
            elif n != r["current_revision"]:
                raise Conflict(f"the board changed since revision {n} (now {r['current_revision']}); look at it again first")
            if kind == "reopened" and state != "set_aside":
                raise Conflict("this board is not set aside")
            if kind != "reopened" and state == "set_aside":
                raise Conflict("this board is set aside; reopen it first")
            if kind == "approved" and approved == n:
                raise Conflict(f"revision {n} is already approved")
            c.execute("INSERT INTO moodboard_decisions (board_id, brand_id, revision, kind, note, created_at) VALUES (?,?,?,?,?,?)", (mid, b, n, kind, note, now()))
        self._tx(run)
        return self.get(b, p, mid)

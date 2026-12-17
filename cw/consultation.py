"""Creative consultation (W1c): per-project creative directions, founder annotations on reference
shots, and explicit promotion of an approved choice into brand knowledge.

Rules enforced here and in the schema (store.MIGRATION_V3), not in the page:
- every query is scoped by brand_id AND project_id;
- a direction is draft -> approved -> superseded (or draft -> discarded); approved content is locked
  by a trigger; a project has at most one draft and one approved direction;
- drafts use optimistic concurrency (`revision`); every change appends an immutable history row;
- evidence links must name existing evidence of the same brand and project, and a colour taken
  from a reference must equal that shot's measured mean colour;
- nothing here writes to the brands table except `promote`, which needs an approved direction,
  the current brand version and an explicit confirmation, and records a brand decision.
Nothing is generated: starting values are copied from founder records (brand, brief) and say so.
"""
import json
import re

from . import validation as v
from .store import Conflict, NotFound, new_id, now

ASPECTS = ("16:9", "9:16", "1:1", "4:5")
LAYOUTS = ("centre", "left", "right", "lower_third", "top")
CASES = ("none", "upper", "lower")
PATTERNS = ("steady", "varied", "accelerating", "decelerating")
TRANSITIONS = ("hard_cut", "dissolve", "fade_black", "dip_white", "wipe", "push")
COLOUR_ROLES = ("background", "text", "accent")
SOURCE_KINDS = ("brand", "alternative", "founder", "reference")
ANNOTATION_KINDS = ("note", "keep", "avoid")
REF_RE = re.compile(r"^[A-Za-z0-9_.:-]{1,40}$")
CONFIRM_PHRASE = "promote-to-brand"
PROMOTE_ITEMS = ("palette", "typography", "preference_note")


# ---------------------------------------------------------------- validation
def _num(name, val, lo, hi, integer=False):
    if isinstance(val, bool) or not isinstance(val, (int, float)) or (integer and not isinstance(val, int)):
        raise v.ValidationError(f"{name} must be a{'n integer' if integer else ' number'}")
    if val != val or not lo <= val <= hi:
        raise v.ValidationError(f"{name} must be between {lo} and {hi}")
    return val


def _enum(name, val, allowed):
    if not isinstance(val, str) or val not in allowed:
        raise v.ValidationError(f"{name} must be one of {list(allowed)}")
    return val


def _keys(name, obj, allowed, required=()):
    if not isinstance(obj, dict):
        raise v.ValidationError(f"{name} must be an object")
    unknown = set(obj) - set(allowed)
    if unknown:
        raise v.ValidationError(f"{name}: unknown field(s) {sorted(unknown)}")
    for k in required:
        if k not in obj:
            raise v.ValidationError(f"{name}.{k} is required")


def _link(name, obj):
    _keys(name, obj, ("asset_id", "job_id", "ref"), ("asset_id", "job_id", "ref"))
    ref = obj["ref"]
    if not isinstance(ref, str) or not REF_RE.match(ref):
        raise v.ValidationError(f"{name}.ref is invalid")
    return {"asset_id": v.check_id(obj["asset_id"], "as"), "job_id": v.check_id(obj["job_id"], "jb"), "ref": ref}


def _opt_link(name, obj):
    return None if obj is None else _link(name, obj)


def _type_style(name, obj):
    _keys(name, obj, ("family", "weight", "size_px", "tracking_em", "leading", "case", "source"),
          ("family", "weight", "size_px", "tracking_em", "leading", "case", "source"))
    weight = _num(f"{name}.weight", obj["weight"], 100, 900, integer=True)
    if weight % 100:
        raise v.ValidationError(f"{name}.weight must be a multiple of 100")
    family = v._str(f"{name}.family", obj["family"], 120, required=True)
    if any(c in family for c in "\"';{}<>\\"):
        raise v.ValidationError(f"{name}.family contains characters that are not allowed in a font name")
    return {"family": family, "weight": weight, "size_px": _num(f"{name}.size_px", obj["size_px"], 8, 200),
            "tracking_em": _num(f"{name}.tracking_em", obj["tracking_em"], -0.1, 0.5),
            "leading": _num(f"{name}.leading", obj["leading"], 0.8, 2.5), "case": _enum(f"{name}.case", obj["case"], CASES),
            "source": _enum(f"{name}.source", obj["source"], ("brand", "founder"))}


def _colour_source(name, obj):
    _keys(name, obj, ("kind", "label", "link"), ("kind", "label"))
    kind = _enum(f"{name}.kind", obj["kind"], SOURCE_KINDS)
    link = _opt_link(f"{name}.link", obj.get("link"))
    if (kind == "reference") != (link is not None):
        raise v.ValidationError(f"{name}: a reference colour needs an evidence link, and only a reference colour has one")
    return {"kind": kind, "label": v._str(f"{name}.label", obj["label"], 80), "link": link}


def choices(obj):
    """Strict schema for a direction's choices. Unknown fields, wrong types and out-of-range values
    are rejected; strings are bounded."""
    _keys("choices", obj, ("typography", "colour", "composition", "rhythm", "transitions", "atmosphere"),
          ("typography", "colour", "composition", "rhythm", "transitions", "atmosphere"))
    t = obj["typography"]
    _keys("typography", t, ("headline", "body", "headline_text", "body_text"), ("headline", "body", "headline_text", "body_text"))
    typ = {"headline": _type_style("typography.headline", t["headline"]), "body": _type_style("typography.body", t["body"]),
           "headline_text": v._str("typography.headline_text", t["headline_text"], 140),
           "body_text": v._str("typography.body_text", t["body_text"], 500)}
    c = obj["colour"]
    _keys("colour", c, ("background", "text", "accent", "sources", "alternatives"),
          ("background", "text", "accent", "sources", "alternatives"))
    col = {r: v._hex(f"colour.{r}", v._str(f"colour.{r}", c[r], 7, required=True)) for r in COLOUR_ROLES}
    _keys("colour.sources", c["sources"], COLOUR_ROLES, COLOUR_ROLES)
    col["sources"] = {r: _colour_source(f"colour.sources.{r}", c["sources"][r]) for r in COLOUR_ROLES}
    alts = c["alternatives"]
    if not isinstance(alts, list) or len(alts) > 6:
        raise v.ValidationError("colour.alternatives must be a list of at most 6 palettes")
    col["alternatives"] = []
    for i, a in enumerate(alts):
        _keys(f"colour.alternatives[{i}]", a, ("name", "colours"), ("name", "colours"))
        cols = a["colours"]
        if not isinstance(cols, list) or not 1 <= len(cols) <= 8:
            raise v.ValidationError(f"colour.alternatives[{i}].colours must hold 1 to 8 colours")
        col["alternatives"].append({"name": v._str(f"colour.alternatives[{i}].name", a["name"], 60, required=True),
                                    "colours": [v._hex(f"colour.alternatives[{i}].colours[{k}]",
                                                       v._str("hex", x, 7, required=True)) for k, x in enumerate(cols)]})
    m = obj["composition"]
    _keys("composition", m, ("aspect", "layout", "scale", "focus_x", "focus_y", "grid", "frame"),
          ("aspect", "layout", "scale", "focus_x", "focus_y", "grid", "frame"))
    if not isinstance(m["grid"], bool):
        raise v.ValidationError("composition.grid must be true or false")
    comp = {"aspect": _enum("composition.aspect", m["aspect"], ASPECTS), "layout": _enum("composition.layout", m["layout"], LAYOUTS),
            "scale": _num("composition.scale", m["scale"], 1.0, 2.5), "focus_x": _num("composition.focus_x", m["focus_x"], 0, 100),
            "focus_y": _num("composition.focus_y", m["focus_y"], 0, 100), "grid": m["grid"],
            "frame": _opt_link("composition.frame", m["frame"])}
    r = obj["rhythm"]
    _keys("rhythm", r, ("target_median_s", "pattern", "reference"), ("target_median_s", "pattern", "reference"))
    rhy = {"target_median_s": None if r["target_median_s"] is None else _num("rhythm.target_median_s", r["target_median_s"], 0.2, 30),
           "pattern": _enum("rhythm.pattern", r["pattern"], PATTERNS), "reference": _opt_link("rhythm.reference", r["reference"])}
    tr = obj["transitions"]
    _keys("transitions", tr, ("preferred", "avoid", "duration_s"), ("preferred", "avoid", "duration_s"))
    for k, mx in (("preferred", 3), ("avoid", 6)):
        if not isinstance(tr[k], list) or len(tr[k]) > mx:
            raise v.ValidationError(f"transitions.{k} must be a list of at most {mx} distinct kinds")
        for x in tr[k]:  # W1d F2: check each item's kind before hashing it (a nested list/object raised TypeError)
            _enum(f"transitions.{k}", x, TRANSITIONS)
        if len(set(tr[k])) != len(tr[k]):
            raise v.ValidationError(f"transitions.{k} must be a list of at most {mx} distinct kinds")
    if set(tr["preferred"]) & set(tr["avoid"]):
        raise v.ValidationError("a transition cannot be both preferred and avoided")
    tra = {"preferred": list(tr["preferred"]), "avoid": list(tr["avoid"]),
           "duration_s": _num("transitions.duration_s", tr["duration_s"], 0, 3)}
    at = obj["atmosphere"]
    _keys("atmosphere", at, ("words", "note", "frames"), ("words", "note", "frames"))
    if not isinstance(at["words"], list) or len(at["words"]) > 6:
        raise v.ValidationError("atmosphere.words must be a list of at most 6 words")
    if not isinstance(at["frames"], list) or len(at["frames"]) > 6:
        raise v.ValidationError("atmosphere.frames must be a list of at most 6 frames")
    atm = {"words": [v._str(f"atmosphere.words[{i}]", w, 40, required=True) for i, w in enumerate(at["words"])],
           "note": v._str("atmosphere.note", at["note"], 1000),
           "frames": [_link(f"atmosphere.frames[{i}]", f) for i, f in enumerate(at["frames"])]}
    return {"typography": typ, "colour": col, "composition": comp, "rhythm": rhy, "transitions": tra, "atmosphere": atm}


def links_in(ch, extra):
    """Every evidence link a direction relies on (choices + founder-listed links), de-duplicated."""
    found = [ch["composition"]["frame"], ch["rhythm"]["reference"], *ch["atmosphere"]["frames"],
             *(ch["colour"]["sources"][r]["link"] for r in COLOUR_ROLES), *extra]
    out, seen = [], set()
    for link in found:
        if link and (key := (link["asset_id"], link["job_id"], link["ref"])) not in seen:
            seen.add(key)
            out.append(link)
    return out


def reference_uses(ch, links):
    """Where a direction uses which reference evidence (F4-C.3 N6): a use that the saved draft does not have is a new one."""
    key = lambda x: (x["asset_id"], x["job_id"], x["ref"])  # noqa: E731
    at = [("frame", ch["composition"]["frame"]), ("rhythm", ch["rhythm"]["reference"]), *(("atmosphere", f) for f in ch["atmosphere"]["frames"]),
          *((r, ch["colour"]["sources"][r]["link"]) for r in COLOUR_ROLES), *(("cited", x) for x in links)]
    return {(where, *key(x)) for where, x in at if x}


def draft_save(body):
    v._check_keys(body, ["revision", "choices", "note", "evidence_links", "scope", "made_in", "grant", "operation"], required=("revision", "choices"))  # F4-D.3: save_options; F4-D.3R: grant
    rev = v._int("revision", body["revision"], 1)
    links = body.get("evidence_links", [])
    if not isinstance(links, list) or len(links) > 60:
        raise v.ValidationError("evidence_links must be a list of at most 60 links")
    return rev, choices(body["choices"]), v._str("note", body.get("note"), 2000), [
        _link(f"evidence_links[{i}]", x) for i, x in enumerate(links)]


def save_options(body):
    from . import recordrefs as rr
    return rr.direction_scope(body.get("scope")), rr.made_in_value(body)


def draft_create(body):
    v._check_keys(body, ["from"], required=("from",))
    return _enum("from", body["from"], ("brand_records", "approved"))


def revision_only(body):
    v._check_keys(body, ["revision"], required=("revision",))
    return v._int("revision", body["revision"], 1)


def annotation_create(body):
    v._check_keys(body, ["job_id", "shot_ref", "t_s", "kind", "text"], required=("job_id", "t_s", "kind", "text"))
    ref = body.get("shot_ref")
    if ref is not None and (not isinstance(ref, str) or not REF_RE.match(ref)):
        raise v.ValidationError("shot_ref is invalid")
    return {"job_id": v.check_id(body["job_id"], "jb"), "shot_ref": ref, "t_s": _num("t_s", body["t_s"], 0, 100000),
            "kind": _enum("kind", body["kind"], ANNOTATION_KINDS), "text": v._str("text", body["text"], 2000, required=True)}


def promote_request(body):
    v._check_keys(body, ["direction_id", "item", "brand_version", "confirm"],
                  required=("direction_id", "item", "brand_version", "confirm"))
    if body["confirm"] != CONFIRM_PHRASE:
        raise v.ValidationError(f"promotion needs explicit confirmation (confirm = '{CONFIRM_PHRASE}')")
    return (v.check_id(body["direction_id"], "cd"), _enum("item", body["item"], PROMOTE_ITEMS),
            v._int("brand_version", body["brand_version"], 1))


FRAME_TYPES = ("frame_image",)


def check_evidence_use(c, b, p, link, allowed_types, name):
    """W1d F1: an evidence link must exist in this brand+project AND be the kind of evidence its use
    needs (e.g. a still needs a frame_image whose image was actually extracted). Returns the row."""
    r = c.execute("SELECT type, value FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=? AND ref=?",
                  (link["job_id"], link["asset_id"], b, p, link["ref"])).fetchone()
    if not r:
        raise NotFound(f"evidence {link['ref']} in this project")
    if r["type"] not in allowed_types:
        raise v.ValidationError(f"{name} must cite {' or '.join(allowed_types)} evidence; {link['ref']} is {r['type']}")
    if r["type"] == "frame_image":
        val = json.loads(r["value"])
        if "error" in val or not isinstance(val.get("jpg"), str):
            raise v.ValidationError(f"{name}: frame {link['ref']} has no extracted image")
    return r


# ---------------------------------------------------------------- deterministic helpers
def mean_rgb_hex(rgb):
    """Same rounding as FMT.hex in app.js (Math.round: half up), so stored hexes match the page."""
    import math
    return "#" + "".join(f"{max(0, min(255, math.floor(float(x) + 0.5))):02X}" for x in rgb)


def _lum(hexs):
    r, g, b = (int(hexs[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return r, g, b


def default_choices(brand, project, brief):
    """Starting values copied from founder records. No inference: a role is matched by the words the
    founder used in the palette/typography role field; otherwise the first entries are used."""
    typo = brand["typography"]
    def pick_type(word, idx):
        for t in typo:
            if word in t["role"].lower():
                return t
        return typo[idx] if len(typo) > idx else (typo[0] if typo else None)
    head, body = pick_type("head", 0), pick_type("body", 1)
    def style(t, size, weight, leading):
        return {"family": t["family"] if t else "Georgia", "weight": weight, "size_px": size, "tracking_em": 0,
                "leading": leading, "case": "none", "source": "brand" if t else "founder"}
    pal = brand["palette"]
    def pick_col(words, fallback):
        for p in pal:
            if any(w in (p.get("role") or "").lower() for w in words):
                return p
        return fallback
    def by_light(rev):
        return sorted(pal, key=lambda p: sum(_lum(p["hex"])), reverse=rev)
    bg = pick_col(("background",), by_light(True)[0] if pal else None)
    tx = pick_col(("text", "primary"), by_light(False)[0] if pal else None)
    ac = pick_col(("accent",), next((p for p in pal if p not in (bg, tx)), None))
    def src(p, default_hex):
        if p:
            return p["hex"], {"kind": "brand", "label": f"{p['name']} (brand palette)", "link": None}
        return default_hex, {"kind": "founder", "label": "no brand colour recorded", "link": None}
    (bgh, bgs), (txh, txs), (ach, acs) = src(bg, "#F4F1EA"), src(tx, "#1C1B18"), src(ac, "#8A3B22")
    headline = (brief or {}).get("key_message") or project["name"]
    body_text = (brief or {}).get("objective") or project.get("summary") or ""
    return {
        "typography": {"headline": style(head, 56, 400, 1.1), "body": style(body, 18, 400, 1.5),
                       "headline_text": headline[:140], "body_text": body_text[:500]},
        "colour": {"background": bgh, "text": txh, "accent": ach,
                   "sources": {"background": bgs, "text": txs, "accent": acs}, "alternatives": []},
        "composition": {"aspect": "16:9", "layout": "lower_third", "scale": 1.0, "focus_x": 50, "focus_y": 50,
                        "grid": True, "frame": None},
        "rhythm": {"target_median_s": None, "pattern": "steady", "reference": None},
        "transitions": {"preferred": [], "avoid": [], "duration_s": 0.5},
        "atmosphere": {"words": [], "note": "", "frames": []},
    }


# ---------------------------------------------------------------- persistence
class Consultation:
    def __init__(self, store):
        self.store = store

    @staticmethod
    def _dir_row(r):
        d = dict(r)
        for k in ("choices", "evidence_links"):
            d[k] = json.loads(d[k])
        return d

    def _get(self, c, b, p, did):
        r = c.execute("SELECT * FROM directions WHERE id=? AND brand_id=? AND project_id=?", (did, b, p)).fetchone()
        if not r:
            raise NotFound("direction")
        return self._dir_row(r)

    def get(self, b, p, did):
        with self.store._conn() as c:
            return self._get(c, b, p, did)

    def list(self, b, p):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            rows = c.execute("SELECT * FROM directions WHERE brand_id=? AND project_id=? ORDER BY number DESC", (b, p)).fetchall()
        return [self._dir_row(r) for r in rows]

    def revisions(self, b, p, did):
        with self.store._conn() as c:
            self._get(c, b, p, did)
            rows = c.execute("SELECT revision, action, status, choices, note, evidence_links, detail, created_at"
                             " FROM direction_revisions WHERE direction_id=? AND brand_id=? AND project_id=? ORDER BY id DESC",
                             (did, b, p)).fetchall()
        return [{**dict(r), "choices": json.loads(r["choices"]), "evidence_links": json.loads(r["evidence_links"])} for r in rows]

    def _history(self, c, d, action, detail="", made_in=None):
        m = (", made_in", ",?", (made_in,)) if made_in is not None else ("", "", ())  # F4-D.3: written only when known (MI-c); NULL otherwise
        c.execute("INSERT INTO direction_revisions (direction_id, brand_id, project_id, revision, action, status, choices,"
                  f" note, evidence_links, detail, created_at{m[0]}) VALUES (?,?,?,?,?,?,?,?,?,?,?{m[1]})",
                  (d["id"], d["brand_id"], d["project_id"], d["revision"], action, d["status"], json.dumps(d["choices"]),
                   d["note"], json.dumps(d["evidence_links"]), detail, now(), *m[2]))

    def _check_links(self, c, b, p, links, colour, ch=None):
        for link in links:
            r = c.execute("SELECT type, value FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=? AND ref=?",
                          (link["job_id"], link["asset_id"], b, p, link["ref"])).fetchone()
            if not r:
                raise NotFound(f"evidence {link['ref']} in this project")
        if ch is not None:  # W1d F1: existence is not enough; each use needs a specific kind of evidence
            uses = [("composition.frame", ch["composition"]["frame"], FRAME_TYPES),
                    ("rhythm.reference", ch["rhythm"]["reference"], ("pacing",)),
                    *((f"atmosphere.frames[{i}]", f, FRAME_TYPES) for i, f in enumerate(ch["atmosphere"]["frames"]))]
            for name, link, allowed in uses:
                if link:
                    check_evidence_use(c, b, p, link, allowed, name)
        for role in COLOUR_ROLES:  # a reference colour must be exactly the measured colour it cites
            s = colour["sources"][role]
            if s["kind"] == "reference":
                r = c.execute("SELECT type, value FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=? AND ref=?",
                              (s["link"]["job_id"], s["link"]["asset_id"], b, p, s["link"]["ref"])).fetchone()
                val = json.loads(r["value"])
                if r["type"] != "shot" or mean_rgb_hex(val["mean_rgb"]) != colour[role]:
                    raise v.ValidationError(f"colour.{role} does not equal the measured mean colour of {s['link']['ref']}")

    @staticmethod
    def _check_permission(c, b, uses):
        """F4-C.3 Y5: what is newly taken from a reference needs one that may still be used. What the draft already held may stay."""
        from .pictures import blocked
        for where, asset, _, ref in sorted(uses):
            why = blocked(c, b, c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (asset, b)).fetchone()[0])
            if why:
                raise Conflict(f"{where}: the reference of {ref} is {why}; it cannot be used anew")

    def create_draft(self, b, p, source):
        brand = self.store.get_brand(b)
        project = self.store.get_project(b, p)
        briefs = self.store.list_briefs(b, p)
        ts = now()
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                if c.execute("SELECT 1 FROM directions WHERE project_id=? AND brand_id=? AND status='draft'", (p, b)).fetchone():
                    raise Conflict("this project already has a draft direction; open it instead")
                approved = c.execute("SELECT * FROM directions WHERE project_id=? AND brand_id=? AND status='approved'",
                                     (p, b)).fetchone()
                if source == "approved":
                    if not approved:
                        raise Conflict("there is no approved direction to start from")
                    a = self._dir_row(approved)
                    ch, note, links, supersedes = a["choices"], a["note"], a["evidence_links"], a["id"]
                else:
                    if approved:
                        raise Conflict("an approved direction exists; start the new draft from it so that approving "
                                       "the draft explicitly supersedes it")
                    ch, note, links, supersedes = default_choices(brand, project, briefs[0] if briefs else None), "", [], None
                number = c.execute("SELECT coalesce(max(number), 0) + 1 FROM directions WHERE project_id=?", (p,)).fetchone()[0]
                did = new_id("cd")
                c.execute("INSERT INTO directions (id, brand_id, project_id, number, status, revision, choices, note,"
                          " evidence_links, supersedes, created_at, updated_at) VALUES (?,?,?,?, 'draft', 1, ?,?,?,?,?,?)",
                          (did, b, p, number, json.dumps(ch), note, json.dumps(links), supersedes, ts, ts))
                d = self._get(c, b, p, did)
                self._history(c, d, "created", "from the approved direction" if supersedes else "starting values copied from brand records and the latest brief")
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get(b, p, did)

    def _locked_draft(self, c, b, p, did, revision):
        d = self._get(c, b, p, did)
        if d["status"] != "draft":
            raise Conflict(f"this direction is {d['status']}; it cannot be changed. Start a new draft from the approved direction")
        if d["revision"] != revision:
            raise Conflict(f"the draft changed since revision {revision} (now {d['revision']}); reload before saving")
        return d

    def save_draft(self, b, p, did, revision, ch, note, extra_links, scope=None, made_in=None, grant=None, operation=None):
        from . import recordrefs as rr
        links = links_in(ch, extra_links)
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                rr.receipt_before(c, b, p, rr.check_made_in(c, b, p, made_in) if operation else made_in, "direction", did, operation)  # F4-D.4 U1
                d = self._locked_draft(c, b, p, did, revision)
                where = rr.check_made_in(c, b, p, made_in)
                rr.check_grant(grant, where, b, p, "direction", did, revision, scope)  # F4-D.3R
                rr.direction_outside(d, ch, note, links, scope)
                self._check_links(c, b, p, links, ch["colour"], ch)
                self._check_permission(c, b, reference_uses(ch, links) - reference_uses(d["choices"], d["evidence_links"]))
                c.execute("UPDATE directions SET choices=?, note=?, evidence_links=?, revision=revision+1, updated_at=?"
                          " WHERE id=? AND brand_id=? AND project_id=? AND status='draft' AND revision=?",
                          (json.dumps(ch), note, json.dumps(links), now(), did, b, p, revision))
                self._history(c, self._get(c, b, p, did), "saved", made_in=where)
                rr.receipt_applied(c, b, p, where, "direction", did, revision, operation)  # F4-D.4 U1
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        out = self.get(b, p, did)
        if grant is not None:  # G-d
            out["edit_grant"] = rr.grant_make(b, p, made_in, "direction", did, rr.scope_text("direction", scope), out["revision"])
        return out

    def approve(self, b, p, did, revision, fingerprint=None):
        """F4-D.4 I3/I5: see Planning.approve; `fingerprint=None` exists only for test fixtures (I5c)."""
        from . import approval
        from .planning import Planning
        ts = now()
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                d = self._locked_draft(c, b, p, did, revision)
                if fingerprint is not None:
                    approval.check_fingerprint(fingerprint, approval.direction(self, Planning(self.store), c, b, p, did, revision))
                cur = c.execute("SELECT id FROM directions WHERE project_id=? AND brand_id=? AND status='approved'", (p, b)).fetchone()
                if cur and d["supersedes"] != cur["id"]:
                    raise Conflict("another direction is approved; this draft does not supersede it. Start a new draft from the approved direction")
                if cur:
                    c.execute("UPDATE directions SET status='superseded', superseded_by=?, updated_at=? WHERE id=? AND brand_id=? AND project_id=?",
                              (did, ts, cur["id"], b, p))
                    self._history(c, self._get(c, b, p, cur["id"]), "superseded", f"superseded by direction {d['number']}")
                c.execute("UPDATE directions SET status='approved', approved_at=?, updated_at=? WHERE id=? AND brand_id=? AND project_id=?",
                          (ts, ts, did, b, p))
                self._history(c, self._get(c, b, p, did), "approved", "approved by the founder")
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get(b, p, did)

    def approval_preview(self, b, p, did, revision):  # F4-D.4 I1
        from . import approval
        from .planning import Planning
        return approval.preview_read(self.store, lambda c: approval.direction(self, Planning(self.store), c, b, p, did, revision))

    def discard(self, b, p, did, revision):
        with self.store._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                self._locked_draft(c, b, p, did, revision)
                c.execute("UPDATE directions SET status='discarded', updated_at=? WHERE id=? AND brand_id=? AND project_id=?",
                          (now(), did, b, p))
                self._history(c, self._get(c, b, p, did), "discarded", "discarded by the founder")
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get(b, p, did)

    # ----- annotations (founder comments on reference shots)
    def annotate(self, b, p, asset_id, f):
        with self.store._conn() as c:
            job = c.execute("SELECT state, summary FROM jobs WHERE id=? AND asset_id=? AND brand_id=? AND project_id=?",
                            (f["job_id"], asset_id, b, p)).fetchone()
            if not job:
                raise NotFound("analysis job for this asset")
            if job["state"] != "completed":
                raise Conflict("annotations attach to a completed analysis")
            if f["t_s"] > json.loads(job["summary"])["duration_s"] + 0.001:
                raise v.ValidationError("t_s is after the end of the video")
            if f["shot_ref"]:
                ev = c.execute("SELECT type, t_start, t_end FROM evidence WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=? AND ref=?",
                               (f["job_id"], asset_id, b, p, f["shot_ref"])).fetchone()
                if not ev or ev["type"] != "shot":
                    raise NotFound("shot evidence in this project")
                if not ev["t_start"] - 0.001 <= f["t_s"] <= ev["t_end"] + 0.001:
                    raise v.ValidationError("t_s is outside the selected shot")
            aid = new_id("an")
            c.execute("INSERT INTO annotations (id, brand_id, project_id, asset_id, job_id, shot_ref, t_s, kind, text, created_at)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?)", (aid, b, p, asset_id, f["job_id"], f["shot_ref"], f["t_s"], f["kind"], f["text"], now()))
            return dict(c.execute("SELECT * FROM annotations WHERE id=?", (aid,)).fetchone())

    def annotations(self, b, p, asset_id=None):
        self.store.get_project(b, p)
        q, a = "SELECT * FROM annotations WHERE brand_id=? AND project_id=?", [b, p]
        if asset_id:
            q, a = q + " AND asset_id=?", a + [asset_id]
        with self.store._conn() as c:
            return [dict(r) for r in c.execute(q + " ORDER BY asset_id, t_s, created_at", a).fetchall()]

    def retract(self, b, p, asset_id, ann_id):
        with self.store._conn() as c:
            n = c.execute("UPDATE annotations SET retracted_at=? WHERE id=? AND brand_id=? AND project_id=? AND asset_id=?"
                          " AND retracted_at IS NULL", (now(), ann_id, b, p, asset_id)).rowcount
            if n != 1:
                if not c.execute("SELECT 1 FROM annotations WHERE id=? AND brand_id=? AND project_id=? AND asset_id=?",
                                 (ann_id, b, p, asset_id)).fetchone():
                    raise NotFound("annotation")
                raise Conflict("this annotation is already retracted")
            return dict(c.execute("SELECT * FROM annotations WHERE id=?", (ann_id,)).fetchone())

    # ----- promotion into permanent brand knowledge (separate, explicit founder action)
    def promote(self, b, p, did, item, brand_version):
        d = self.get(b, p, did)
        if d["status"] != "approved":
            raise Conflict("only an approved direction can be promoted into brand knowledge")
        brand = self.store.get_brand(b)
        project = self.store.get_project(b, p)
        ch = d["choices"]
        label = f"{project['name']}, direction {d['number']}"
        if item == "palette":
            names = {"background": "Background", "text": "Text", "accent": "Accent"}
            new = list(brand["palette"])
            have = {x["hex"] for x in new}
            for role in COLOUR_ROLES:
                if ch["colour"][role] not in have:
                    new.append({"name": f"{names[role]} ({label})"[:60], "hex": ch["colour"][role], "role": role})
                    have.add(ch["colour"][role])
            if len(new) > 24:
                raise Conflict("the brand palette would exceed 24 colours")
            fields, summary = {"palette": new}, "Added the direction's background, text and accent colours to the brand palette."
        elif item == "typography":
            t = ch["typography"]
            new = [x for x in brand["typography"] if x["role"].lower() not in ("headline", "body")]
            new = [{"role": "Headline", "family": t["headline"]["family"], "notes": f"Weight {t['headline']['weight']}; from {label}"[:500]},
                   {"role": "Body", "family": t["body"]["family"], "notes": f"Weight {t['body']['weight']}; from {label}"[:500]}, *new][:12]
            fields, summary = {"typography": new}, "Set the brand's Headline and Body typography to the direction's families."
        else:
            r, tr, m, at = ch["rhythm"], ch["transitions"], ch["composition"], ch["atmosphere"]
            parts = [f"Creative preferences approved in {label}:"]
            if r["target_median_s"] is not None:
                parts.append(f"target median shot length {r['target_median_s']:g} s ({r['pattern']})")
            if tr["preferred"]:
                parts.append("preferred transitions " + ", ".join(x.replace("_", " ") for x in tr["preferred"]))
            if tr["avoid"]:
                parts.append("avoid " + ", ".join(x.replace("_", " ") for x in tr["avoid"]))
            parts.append(f"composition {m['aspect']} {m['layout'].replace('_', ' ')}")
            if at["words"]:
                parts.append("atmosphere words " + ", ".join(at["words"]))
            line = parts[0] + " " + "; ".join(parts[1:]) + "."
            text = (brand["creative_preferences"] + ("\n" if brand["creative_preferences"] else "") + line)
            if len(text) > v.BRAND_TEXT["creative_preferences"]:
                raise Conflict("brand creative preferences would exceed their length limit")
            fields, summary = {"creative_preferences": text}, line
        new_brand, changed = self.store.update_brand(b, brand_version, fields)  # stale version -> Conflict
        if not changed:
            raise Conflict("nothing to promote: the brand already holds these values")
        decision = self.store.create_decision(b, {"title": f"Promoted to brand knowledge: {item.replace('_', ' ')}",
                                                  "decision": summary[:4000],
                                                  "rationale": f"Explicit founder promotion from project '{project['name']}', "
                                                               f"approved direction {d['number']} ({d['id']}).",
                                                  "status": "approved", "supersedes": None})
        with self.store._conn() as c:
            self._history(c, d, "promoted", f"{item} promoted to brand (brand version {new_brand['version']}, decision {decision['id']})")
        return {"brand": new_brand, "changed_fields": changed, "decision": decision}

"""Creative production planning (W1d): one versioned planning document per project version.

Source-of-truth contract (docs/W1D_ACCEPTANCE.md, docs/WORKSPACE_PROPOSAL.md §W1d):
- The brand record, the project's briefs and its approved creative direction stay authoritative for
  what they hold. A plan never writes to them.
- A plan PINS the versions it was made from (brand version, brief version, approved direction id).
  When a source changes, the plan is reported as potentially outdated (computed on read); the plan
  itself is never changed. Approving an outdated draft is refused until the founder re-pins it.
- Text copied from a source carries a label {key, version}. A label is accepted only if the text
  equals the current source value, or is carried over unchanged from the plan's previous revision.
- Treatment, script, storyboard, shot list and schedule are sections of ONE document (`content`),
  linked by stable item ids (shots and cards name a scene; tasks name shots and other tasks).
- Plans are draft -> approved -> superseded (or discarded); approved content is locked by a trigger;
  every change appends an immutable history row; drafts use optimistic concurrency (`revision`).
- Every item's `origin` is 'founder', unless it came from an AI proposal the founder accepted (W1e):
  then `origin` is 'ai_proposal' (as accepted) or 'ai_proposal_edited' (founder changed it since) and
  `provenance` names the proposal and op. Only the acceptance path (cw/proposals.py) may introduce a
  provenance; a founder save keeps it (the server re-attaches it) and can neither forge nor strip it.
- "Editable video project" and "Final video export" are planned outputs only: production is not built.
"""
import json
import re
from datetime import date

from . import validation as v
from .consultation import FRAME_TYPES, _enum, _keys, _link, _num, check_evidence_use
from .pictures import Pictures, allows, blocked, credit, permission, stamp, still_of
from .store import Conflict, NotFound, new_id, now

LEFT_OUT = "(name left out: not marked as allowed outside Content Warrior)"

DELIVERABLES = [  # (key, label, kind)
    ("treatment", "Creative treatment", "document"),
    ("script", "Video script", "document"),
    ("storyboard", "Storyboard", "document"),
    ("shot_list", "Shot list", "document"),
    ("schedule", "Production schedule", "document"),
    ("video_project", "Editable video project", "planned_output"),
    ("final_export", "Final video export", "planned_output"),
    # W4-B closeout (founder decision, session 36): two separate intended deliverables, each optional. Their resolution and
    # aspect are the format's own definition; final_export stays for existing plans and declares no resolution.
    ("final_landscape", "Landscape export (1920×1080, 16:9)", "planned_output"),
    ("final_vertical", "Vertical export (1080×1920, 9:16)", "planned_output"),
]
FORMATS = {"final_landscape": {"width": 1920, "height": 1080, "aspect": "16:9"},
           "final_vertical": {"width": 1080, "height": 1920, "aspect": "9:16"}}
DELIV_KEYS = [k for k, _, _ in DELIVERABLES]
DELIV_KIND = {k: kind for k, _, kind in DELIVERABLES}
PLANNED_TEXT = "Planned output · not produced (production is not built)"
ASPECTS = ("16:9", "9:16", "1:1", "4:5")

TREATMENT_FIELDS = ("objective", "key_message", "audience", "visual_direction", "pacing", "typography", "colour",
                    "constraints")
FIELD_SOURCES = {
    "objective": ("brief.objective",),
    "key_message": ("brief.key_message",),
    "audience": ("brief.audience", "brand.audience"),
    "visual_direction": ("direction.composition", "direction.atmosphere", "brand.creative_preferences"),
    "pacing": ("direction.rhythm",),
    "typography": ("direction.typography",),
    "colour": ("direction.colour",),
    "constraints": ("brief.constraints", "brand.tone_of_voice"),
}
TREATMENT_REF_TYPES = ("shot", "frame_image", "pacing")
FRAMINGS = ("Extreme close-up", "Close-up", "Medium close-up", "Medium", "Medium wide", "Wide", "Extreme wide",
            "Insert / detail", "Over the shoulder", "Top-down")
MOVEMENTS = ("Static (tripod)", "Handheld", "Pan", "Tilt", "Push in", "Pull out", "Tracking", "Gimbal", "Slider",
             "Crane / jib")
ITEM_RE = re.compile(r"^(sc|sb|sh|tk)_[0-9a-z]{4,16}$")
MAX_ITEMS = 200
ORIGINS = ("founder", "ai_proposal", "ai_proposal_edited")  # ai_* only via an accepted proposal (W1e)
AI_ORIGINS = ORIGINS[1:]
PROPOSAL_RE = re.compile(r"^pp_[0-9a-f]{16}$")
OP_RE = re.compile(r"^op[0-9a-z_]{1,16}$")
SECTIONS = {"scenes": ("script", "scenes"), "cards": ("storyboard", "cards"), "shots": ("shot_list", "shots"),
            "tasks": ("schedule", "tasks")}


# ---------------------------------------------------------------- validation
def _prov(name, obj):
    """Optional AI provenance: present iff origin is ai_*. Returns the cleaned extra keys."""
    origin, pv = obj.get("origin", "founder"), obj.get("provenance")
    origin = _enum(f"{name}.origin", origin, ORIGINS)
    if pv is None:
        if origin != "founder":
            raise v.ValidationError(f"{name}: an AI origin needs its provenance")
        return {}
    if origin == "founder":
        raise v.ValidationError(f"{name}: provenance applies only to AI-proposed content")
    _keys(f"{name}.provenance", pv, ("proposal_id", "op"), ("proposal_id", "op"))
    if not isinstance(pv["proposal_id"], str) or not PROPOSAL_RE.match(pv["proposal_id"]) \
            or not isinstance(pv["op"], str) or not OP_RE.match(pv["op"]):
        raise v.ValidationError(f"{name}.provenance is invalid")
    return {"origin": origin, "provenance": {"proposal_id": pv["proposal_id"], "op": pv["op"]}}


def _lock(name, obj):
    """W1f: optional item lock, set and cleared only by a founder save. Stored only when true."""
    x = obj.get("locked", False)
    if not isinstance(x, bool):
        raise v.ValidationError(f"{name}.locked must be true or false")
    return {"locked": True} if x else {}


def _dur(name, x):
    if x is None:
        return None
    _num(name, x, 0, 3600)
    if abs(round(x * 100) - x * 100) > 1e-6:
        raise v.ValidationError(f"{name} allows at most two decimals")
    return round(x, 2)


def _item_id(name, x, prefix):
    if not isinstance(x, str) or not ITEM_RE.match(x) or not x.startswith(prefix + "_"):
        raise v.ValidationError(f"{name} must be an id like {prefix}_xxxx")
    return x


def _items(name, x):
    if not isinstance(x, list) or len(x) > MAX_ITEMS:
        raise v.ValidationError(f"{name} must be a list of at most {MAX_ITEMS} items")
    return x


def _date(name, x):
    if x is None:
        return None
    if not isinstance(x, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", x):
        raise v.ValidationError(f"{name} must be a YYYY-MM-DD date")
    try:
        date.fromisoformat(x)
    except ValueError:
        raise v.ValidationError(f"{name} is not a real date")
    return x


def deliverables(x):
    if not isinstance(x, list) or len(x) > len(DELIVERABLES):
        raise v.ValidationError("deliverables must be a list")
    out = {}
    for i, d in enumerate(x):
        n = f"deliverables[{i}]"
        _keys(n, d, ("key", "notes", "aspect", "target_length_s"), ("key",))
        key = _enum(f"{n}.key", d["key"], DELIV_KEYS)
        if key in out:
            raise v.ValidationError(f"{n}: {key} is selected twice")
        aspect, length = d.get("aspect"), d.get("target_length_s")
        if DELIV_KIND[key] == "document" and (aspect is not None or length is not None):
            raise v.ValidationError(f"{n}: aspect and length apply only to video outputs")
        if key in FORMATS:
            if aspect is not None and aspect != FORMATS[key]["aspect"]:
                raise v.ValidationError(f"{n}: the {key} format is {FORMATS[key]['aspect']}; another aspect is a different deliverable")
            aspect = FORMATS[key]["aspect"]
        out[key] = {"key": key, "notes": v._str(f"{n}.notes", d.get("notes"), 500),
                    "aspect": None if aspect is None else _enum(f"{n}.aspect", aspect, ASPECTS),
                    "target_length_s": _dur(f"{n}.target_length_s", length)}
    return [out[k] for k in DELIV_KEYS if k in out]  # catalogue order


def _source(name, s, field):
    if s is None:
        return None
    _keys(name, s, ("key", "version", "direction_id"), ("key", "version"))
    key = _enum(f"{name}.key", s["key"], FIELD_SOURCES[field])
    out = {"key": key, "version": v._int(f"{name}.version", s["version"], 1)}
    if key.startswith("direction."):
        out["direction_id"] = v.check_id(s.get("direction_id"), "cd")
    elif s.get("direction_id") is not None:
        raise v.ValidationError(f"{name}.direction_id applies only to direction sources")
    return out


def _image(name, im):
    _keys(name, im, ("kind", "link", "image_id"), ("kind",))
    kind = _enum(f"{name}.kind", im["kind"], ("none", "reference", "upload"))
    if kind == "none":
        if im.get("link") is not None or im.get("image_id") is not None:
            raise v.ValidationError(f"{name}: an empty placeholder has no image")
        return {"kind": "none"}
    if kind == "reference":
        if im.get("image_id") is not None:
            raise v.ValidationError(f"{name}: a reference image has no image_id")
        return {"kind": "reference", "link": _link(f"{name}.link", im.get("link"))}
    if im.get("link") is not None:
        raise v.ValidationError(f"{name}: an uploaded image has no evidence link")
    return {"kind": "upload", "image_id": v.check_id(im.get("image_id"), "im")}


def content(x):
    """Strict schema for the planning document. Unknown fields, wrong types, unknown references
    between sections and duplicate ids are rejected."""
    _keys("content", x, ("treatment", "script", "storyboard", "shot_list", "schedule"),
          ("treatment", "script", "storyboard", "shot_list", "schedule"))
    t = x["treatment"]
    _keys("treatment", t, ("fields", "references"), ("fields", "references"))
    _keys("treatment.fields", t["fields"], TREATMENT_FIELDS, TREATMENT_FIELDS)
    fields = {}
    for f in TREATMENT_FIELDS:
        n = f"treatment.fields.{f}"
        _keys(n, t["fields"][f], ("text", "source", "origin", "provenance", "locked"), ("text", "source"))
        fields[f] = {"text": v._str(f"{n}.text", t["fields"][f]["text"], 4000),
                     "source": _source(f"{n}.source", t["fields"][f]["source"], f), **_prov(n, t["fields"][f]),
                     **_lock(n, t["fields"][f])}
        if fields[f]["source"] and not fields[f]["text"]:
            raise v.ValidationError(f"{n}: copied text cannot be empty")
        if fields[f]["source"] and "provenance" in fields[f]:
            raise v.ValidationError(f"{n}: copied text is not AI-proposed")
    refs = _items("treatment.references", t["references"])
    if len(refs) > 30:
        raise v.ValidationError("treatment.references allows at most 30 links")
    treatment = {"fields": fields, "references": [_link(f"treatment.references[{i}]", r) for i, r in enumerate(refs)]}

    ids = set()
    def uniq(n, i):
        if i in ids:
            raise v.ValidationError(f"{n}: duplicate id {i}")
        ids.add(i)
        return i

    s = x["script"]
    _keys("script", s, ("scenes",), ("scenes",))
    scenes = []
    for i, sc in enumerate(_items("script.scenes", s["scenes"])):
        n = f"script.scenes[{i}]"
        _keys(n, sc, ("id", "title", "voiceover", "on_screen_text", "visual", "duration_s", "origin", "provenance", "locked"),
              ("id", "title", "voiceover", "on_screen_text", "visual", "duration_s", "origin"))
        scenes.append({"id": uniq(n, _item_id(f"{n}.id", sc["id"], "sc")), "title": v._str(f"{n}.title", sc["title"], 120),
                       "voiceover": v._str(f"{n}.voiceover", sc["voiceover"], 2000),
                       "on_screen_text": v._str(f"{n}.on_screen_text", sc["on_screen_text"], 500),
                       "visual": v._str(f"{n}.visual", sc["visual"], 2000),
                       "duration_s": _dur(f"{n}.duration_s", sc["duration_s"]),
                       "origin": _enum(f"{n}.origin", sc["origin"], ORIGINS), **_prov(n, sc), **_lock(n, sc)})
    scene_ids = {sc["id"] for sc in scenes}
    def scene_ref(n, r):
        if r is None:
            return None
        if not isinstance(r, str) or r not in scene_ids:
            raise v.ValidationError(f"{n} must name a scene of this script")
        return r

    b = x["storyboard"]
    _keys("storyboard", b, ("cards",), ("cards",))
    cards = []
    for i, cd in enumerate(_items("storyboard.cards", b["cards"])):
        n = f"storyboard.cards[{i}]"
        _keys(n, cd, ("id", "scene_id", "caption", "image", "origin", "provenance", "locked"), ("id", "scene_id", "caption", "image", "origin"))
        cards.append({"id": uniq(n, _item_id(f"{n}.id", cd["id"], "sb")), "scene_id": scene_ref(f"{n}.scene_id", cd["scene_id"]),
                      "caption": v._str(f"{n}.caption", cd["caption"], 500), "image": _image(f"{n}.image", cd["image"]),
                      "origin": _enum(f"{n}.origin", cd["origin"], ORIGINS), **_prov(n, cd), **_lock(n, cd)})

    sl = x["shot_list"]
    _keys("shot_list", sl, ("shots",), ("shots",))
    shots = []
    for i, sh in enumerate(_items("shot_list.shots", sl["shots"])):
        n = f"shot_list.shots[{i}]"
        keys = ("id", "scene_id", "framing", "movement", "subject", "duration_s", "assets", "notes", "origin")
        _keys(n, sh, keys + ("provenance", "locked"), keys)
        shots.append({"id": uniq(n, _item_id(f"{n}.id", sh["id"], "sh")), "scene_id": scene_ref(f"{n}.scene_id", sh["scene_id"]),
                      "framing": v._str(f"{n}.framing", sh["framing"], 80), "movement": v._str(f"{n}.movement", sh["movement"], 80),
                      "subject": v._str(f"{n}.subject", sh["subject"], 300), "duration_s": _dur(f"{n}.duration_s", sh["duration_s"]),
                      "assets": v._str(f"{n}.assets", sh["assets"], 500), "notes": v._str(f"{n}.notes", sh["notes"], 1000),
                      "origin": _enum(f"{n}.origin", sh["origin"], ORIGINS), **_prov(n, sh), **_lock(n, sh)})
    shot_ids = {sh["id"] for sh in shots}

    sd = x["schedule"]
    _keys("schedule", sd, ("tasks",), ("tasks",))
    raw_tasks = _items("schedule.tasks", sd["tasks"])
    task_ids = set()
    for i, tk in enumerate(raw_tasks):
        _keys(f"schedule.tasks[{i}]", tk, ("id", "title", "date", "depends_on", "footage", "done", "origin", "provenance", "locked",
                                           "suggested_date"),
              ("id", "title", "date", "depends_on", "footage", "done", "origin"))
        task_ids.add(_item_id(f"schedule.tasks[{i}].id", tk["id"], "tk"))
    tasks = []
    for i, tk in enumerate(raw_tasks):
        n = f"schedule.tasks[{i}]"
        dep, foot = tk["depends_on"], tk["footage"]
        if not isinstance(dep, list) or len(dep) > 20 or not all(isinstance(d, str) and d in task_ids and d != tk["id"] for d in dep) \
                or len(set(dep)) != len(dep):
            raise v.ValidationError(f"{n}.depends_on must list other tasks of this schedule, once each")
        if not isinstance(foot, list) or len(foot) > 50 or not all(isinstance(f, str) and f in shot_ids for f in foot) \
                or len(set(foot)) != len(foot):
            raise v.ValidationError(f"{n}.footage must list shots of this shot list, once each")
        if not isinstance(tk["done"], bool):
            raise v.ValidationError(f"{n}.done must be true or false")
        sug = _date(f"{n}.suggested_date", tk.get("suggested_date"))  # W2-A: an AI date suggestion, not an established date
        tasks.append({"id": uniq(n, tk["id"]), "title": v._str(f"{n}.title", tk["title"], 160), "date": _date(f"{n}.date", tk["date"]),
                      "depends_on": list(dep), "footage": list(foot), "done": tk["done"],
                      "origin": _enum(f"{n}.origin", tk["origin"], ORIGINS), **_prov(n, tk), **_lock(n, tk),
                      **({"suggested_date": sug} if sug else {})})
    _no_cycles(tasks)
    return {"treatment": treatment, "script": {"scenes": scenes}, "storyboard": {"cards": cards},
            "shot_list": {"shots": shots}, "schedule": {"tasks": tasks}}


def _no_cycles(tasks):
    deps = {t["id"]: t["depends_on"] for t in tasks}
    state = {}
    def visit(n):
        if state.get(n) == 1:
            raise v.ValidationError("schedule dependencies form a cycle")
        if state.get(n) == 2:
            return
        state[n] = 1
        for d in deps[n]:
            visit(d)
        state[n] = 2
    for t in deps:
        visit(t)


def save_request(body):
    v._check_keys(body, ["revision", "deliverables", "content", "scope", "made_in", "grant", "operation"], required=("revision", "deliverables", "content"))  # F4-D.3: scope, made_in (save_options); F4-D.3R: grant; F4-D.4: operation
    return v._int("revision", body["revision"], 1), deliverables(body["deliverables"]), content(body["content"])


def save_options(body):
    """F4-D.3: the optional editing scope and the claimed place of a save (checked inside the save transaction)."""
    from . import recordrefs as rr
    return rr.plan_scope(body.get("scope")), rr.made_in_value(body)


def create_request(body):
    v._check_keys(body, ["from"], required=("from",))
    f = body["from"]
    return "new" if f == "new" else v.check_id(f, "pl")


# ---------------------------------------------------------------- deterministic helpers
def empty_content():
    return {"treatment": {"fields": {f: {"text": "", "source": None} for f in TREATMENT_FIELDS}, "references": []},
            "script": {"scenes": []}, "storyboard": {"cards": []}, "shot_list": {"shots": []}, "schedule": {"tasks": []}}


def _cs(x):
    return None if x is None else int(round(x * 100))


def totals(ct):
    """Durations in centiseconds (exact integer sums); unestimated items are counted, never summed as 0."""
    def tot(items):
        known = [_cs(i["duration_s"]) for i in items if i["duration_s"] is not None]
        return {"total_cs": sum(known), "estimated": len(known), "unestimated": len(items) - len(known)}
    scenes, shots = ct["script"]["scenes"], ct["shot_list"]["shots"]
    per_scene = {sc["id"]: {**tot([s for s in shots if s["scene_id"] == sc["id"]]), "scene_cs": _cs(sc["duration_s"])}
                 for sc in scenes}
    tasks = ct["schedule"]["tasks"]
    return {"script": tot(scenes), "shots": tot(shots), "per_scene": per_scene,
            "unassigned_shots": tot([s for s in shots if s["scene_id"] is None]),
            "tasks": {"total": len(tasks), "done": sum(t["done"] for t in tasks)}}


def schedule_rules(ct):
    """Rule checks shown to the founder (never auto-fixed): a task dated before a task it depends on."""
    by = {t["id"]: t for t in ct["schedule"]["tasks"]}
    out = []
    for t in ct["schedule"]["tasks"]:
        for d in t["depends_on"]:
            if t["date"] and by[d]["date"] and t["date"] < by[d]["date"]:
                out.append({"task": t["id"], "depends_on": d, "rule": "dated before a task it depends on"})
    return out


def _fmt(x):
    return f"{x:g}"


def source_values(brand, brief, direction):
    """Every value a treatment field may copy, with its source label. Deterministic formatting of
    founder records only; empty values are not offered."""
    out = {}
    def put(key, text, version, did=None):
        text = (text or "").strip()
        if text:
            src = {"key": key, "version": version}
            if did:
                src["direction_id"] = did
            out[key] = {"text": text[:4000], "source": src}
    if brief:
        for f in ("objective", "key_message", "audience", "constraints"):
            put(f"brief.{f}", brief[f], brief["version"])
    for f in ("audience", "creative_preferences", "tone_of_voice"):
        put(f"brand.{f}", brand[f], brand["version"])
    if direction:
        ch, n, did = direction["choices"], direction["number"], direction["id"]
        t = ch["typography"]
        def ts(x):
            return (f"{x['family']} {x['weight']}, {_fmt(x['size_px'])} px, tracking {_fmt(x['tracking_em'])} em, "
                    f"leading {_fmt(x['leading'])}" + ("" if x["case"] == "none" else f", {x['case']}case"))
        put("direction.typography", f"Headline: {ts(t['headline'])}. Body: {ts(t['body'])}.", n, did)
        c = ch["colour"]
        put("direction.colour", f"Background {c['background']} ({c['sources']['background']['label']}); text {c['text']} "
                                f"({c['sources']['text']['label']}); accent {c['accent']} ({c['sources']['accent']['label']}).", n, did)
        r, tr = ch["rhythm"], ch["transitions"]
        parts = [f"Target median shot length {_fmt(r['target_median_s'])} s" if r["target_median_s"] is not None
                 else "No target median shot length", f"{r['pattern']} pattern"]
        if tr["preferred"]:
            parts.append("preferred transitions " + ", ".join(x.replace("_", " ") for x in tr["preferred"]))
        if tr["avoid"]:
            parts.append("avoid " + ", ".join(x.replace("_", " ") for x in tr["avoid"]))
        parts.append(f"transition duration {_fmt(tr['duration_s'])} s")
        put("direction.rhythm", "; ".join(parts) + ".", n, did)
        m = ch["composition"]
        put("direction.composition", f"Aspect {m['aspect']}, {m['layout'].replace('_', ' ')} layout, framing scale "
                                     f"{_fmt(m['scale'])}x.", n, did)
        a = ch["atmosphere"]
        if a["words"] or a["note"]:
            put("direction.atmosphere", " ".join(x for x in (("Atmosphere: " + ", ".join(a["words"]) + ".") if a["words"] else "",
                                                               a["note"]) if x), n, did)
    return out


def _bare(x):
    return {k: x[k] for k in x if k not in ("origin", "provenance", "locked")}


def provenance_rules(prev, ct, granted):
    """W1e A11. Normalises `ct` in place against the previous revision `prev`:
    - an item or treatment field that had AI provenance keeps it (re-attached if the client dropped
      it); it becomes 'ai_proposal_edited' once its content differs from the accepted version;
    - a provenance not in the previous revision is refused (forgery), except the ids in `granted`
      ({(section, id)}), which only the proposal acceptance path passes;
    - a treatment field replaced by a labelled source copy or cleared is no longer AI text."""
    for f in TREATMENT_FIELDS:
        new, old = ct["treatment"]["fields"][f], prev["treatment"]["fields"].get(f) or {}
        if ("treatment", f) in granted:
            continue
        if "provenance" in new and new.get("provenance") != old.get("provenance"):
            raise v.ValidationError(f"treatment.fields.{f}: AI provenance can only come from an accepted proposal")
        if "provenance" in old:
            if new["source"] or not new["text"]:
                new.pop("origin", None), new.pop("provenance", None)
            else:
                same = new["text"] == old["text"] and old["origin"] == "ai_proposal"
                new.update(origin="ai_proposal" if same else "ai_proposal_edited", provenance=dict(old["provenance"]))
    old_sug = {i["id"]: i.get("suggested_date") for i in prev["schedule"]["tasks"]}
    for item in ct["schedule"]["tasks"]:  # W2-A (E): only an accepted AI proposal adds a suggested date; a save may clear it
        if ("tasks", item["id"]) not in granted and item.get("suggested_date") and item["suggested_date"] != old_sug.get(item["id"]):
            raise v.ValidationError(f"tasks item {item['id']}: a suggested date comes only from an accepted AI proposal; "
                                    "set the date itself instead")
    for sec, (top, key) in SECTIONS.items():
        before = {i["id"]: i for i in prev[top][key]}
        for item in ct[top][key]:
            if (sec, item["id"]) in granted:
                continue
            old = before.get(item["id"])
            if old is None or "provenance" not in old:
                if "provenance" in item or item["origin"] != "founder":
                    raise v.ValidationError(f"{key} item {item['id']}: AI provenance can only come from an accepted proposal")
                continue
            if "provenance" in item and item["provenance"] != old["provenance"]:
                raise v.ValidationError(f"{key} item {item['id']}: AI provenance cannot be changed")
            same = _bare(item) == _bare(old) and old["origin"] == "ai_proposal"
            item.update(origin="ai_proposal" if same else "ai_proposal_edited", provenance=dict(old["provenance"]))


# ---------------------------------------------------------------- persistence
class Planning:
    def __init__(self, store):
        self.store = store

    @staticmethod
    def _row(r):
        d = dict(r)
        for k in ("deliverables", "content", "sources"):
            d[k] = json.loads(d[k])
        return d

    def _get(self, c, b, p, pid):
        r = c.execute("SELECT * FROM plans WHERE id=? AND brand_id=? AND project_id=?", (pid, b, p)).fetchone()
        if not r:
            raise NotFound("plan")
        return self._row(r)

    # ----- current sources
    def _current(self, c, b, p):
        brand = self.store.get_brand(b)
        briefs = self.store.list_briefs(b, p)
        r = c.execute("SELECT * FROM directions WHERE brand_id=? AND project_id=? AND status='approved'", (b, p)).fetchone()
        direction = None
        if r:
            direction = {**dict(r), "choices": json.loads(r["choices"]), "evidence_links": json.loads(r["evidence_links"])}
        return brand, (briefs[0] if briefs else None), direction

    @staticmethod
    def _pins(brand, brief, direction):
        return {"brand": {"id": brand["id"], "version": brand["version"]},
                "brief": {"version": brief["version"]} if brief else None,
                "direction": {"id": direction["id"], "number": direction["number"], "approved_at": direction["approved_at"]}
                if direction else None}

    @staticmethod
    def staleness(sources, current_pins):
        out = []
        pb, cb = sources["brand"], current_pins["brand"]
        if pb["version"] != cb["version"]:
            out.append({"source": "brand", "pinned": f"version {pb['version']}", "current": f"version {cb['version']}"})
        pr, cr = sources["brief"], current_pins["brief"]
        if (pr or {}).get("version") != (cr or {}).get("version"):
            out.append({"source": "brief", "pinned": f"version {pr['version']}" if pr else "none",
                        "current": f"version {cr['version']}" if cr else "none"})
        pd, cd = sources["direction"], current_pins["direction"]
        if (pd or {}).get("id") != (cd or {}).get("id"):
            out.append({"source": "direction", "pinned": f"direction {pd['number']}" if pd else "none",
                        "current": f"direction {cd['number']}" if cd else "none approved"})
        return out

    def _decorate(self, d, pins):
        d["outdated"] = self.staleness(d["sources"], pins)
        d["totals"] = totals(d["content"])
        d["rules"] = schedule_rules(d["content"])
        d["deliverable_status"] = [{"key": x["key"], "status": "planned" if DELIV_KIND[x["key"]] == "planned_output"
                                    else "document", "label": PLANNED_TEXT if DELIV_KIND[x["key"]] == "planned_output" else
                                    "Planning document (this plan)"} for x in d["deliverables"]]
        return d

    def overview(self, b, p):
        with self.store._conn() as c:
            brand, brief, direction = self._current(c, b, p)
            pins = self._pins(brand, brief, direction)
            rows = c.execute("SELECT * FROM plans WHERE brand_id=? AND project_id=? ORDER BY number DESC", (b, p)).fetchall()
            imgs = [Pictures.view(c, dict(r)) for r in c.execute("SELECT * FROM board_images WHERE brand_id=? AND project_id=? ORDER BY created_at, rowid", (b, p)).fetchall()]
        plans = [self._decorate(self._row(r), pins) for r in rows]
        return {"brand": brand, "brief": brief, "direction": direction, "current_sources": pins,
                "source_values": source_values(brand, brief, direction), "plans": plans, "images": imgs}

    def get(self, b, p, pid):
        self.store.get_project(b, p)
        with self.store._conn() as c:
            d = self._get(c, b, p, pid)
            pins = self._pins(*self._current(c, b, p))
        return self._decorate(d, pins)

    def revisions(self, b, p, pid):
        with self.store._conn() as c:
            self._get(c, b, p, pid)
            rows = c.execute("SELECT revision, action, status, deliverables, content, sources, detail, created_at FROM plan_revisions"
                             " WHERE plan_id=? AND brand_id=? AND project_id=? ORDER BY id DESC", (pid, b, p)).fetchall()
        return [{**dict(r), **{k: json.loads(r[k]) for k in ("deliverables", "content", "sources")}} for r in rows]

    def _history(self, c, d, action, detail="", made_in=None):
        m = (", made_in", ",?", (made_in,)) if made_in is not None else ("", "", ())  # F4-D.3: written only when known (MI-c); NULL otherwise
        c.execute("INSERT INTO plan_revisions (plan_id, brand_id, project_id, revision, action, status, deliverables, content,"
                  f" sources, detail, created_at{m[0]}) VALUES (?,?,?,?,?,?,?,?,?,?,?{m[1]})",
                  (d["id"], d["brand_id"], d["project_id"], d["revision"], action, d["status"], json.dumps(d["deliverables"]),
                   json.dumps(d["content"]), json.dumps(d["sources"]), detail, now(), *m[2]))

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

    def create_draft(self, b, p, source):
        self.store.get_project(b, p)
        def run(c):
            src = self._get(c, b, p, source) if source != "new" else None  # W1.5: scoped lookup first (404 for another workspace's plan)
            brand, brief, direction = self._current(c, b, p)
            # W1f R5 (D1, Scenario B): no mandatory consultation stage. A plan may start without an approved direction;
            # its pins then record "none" and later approval of a direction marks it potentially outdated.
            if c.execute("SELECT 1 FROM plans WHERE brand_id=? AND project_id=? AND status='draft'", (b, p)).fetchone():
                raise Conflict("this project already has a draft plan; open it instead")
            cur = c.execute("SELECT id FROM plans WHERE brand_id=? AND project_id=? AND status='approved'", (b, p)).fetchone()
            if source == "new":
                if cur:
                    raise Conflict("an approved plan exists; create a revision of it (or of an earlier version) instead")
                ct, deliv = empty_content(), []
                vals = source_values(brand, brief, direction)
                for f in TREATMENT_FIELDS:  # deterministic copy of founder records, labelled with source and version
                    k = next((k for k in FIELD_SOURCES[f] if k in vals), None)
                    if k:
                        ct["treatment"]["fields"][f] = dict(vals[k])
                detail = "new plan; treatment fields copied from founder records (labelled)"
            else:
                if src["status"] not in ("approved", "superseded"):
                    raise Conflict("a revision starts from an approved or earlier approved plan")
                ct, deliv = src["content"], src["deliverables"]
                detail = f"revision of plan {src['number']}"
            number = c.execute("SELECT coalesce(max(number), 0) + 1 FROM plans WHERE project_id=?", (p,)).fetchone()[0]
            pid, ts = new_id("pl"), now()
            c.execute("INSERT INTO plans (id, brand_id, project_id, number, status, revision, deliverables, content, sources,"
                      " supersedes, created_at, updated_at) VALUES (?,?,?,?, 'draft', 1, ?,?,?,?,?,?)",
                      (pid, b, p, number, json.dumps(deliv), json.dumps(ct), json.dumps(self._pins(brand, brief, direction)),
                       cur["id"] if cur else None, ts, ts))
            self._history(c, self._get(c, b, p, pid), "created", detail)
            return pid
        return self.get(b, p, self._tx(run))

    def _locked_draft(self, c, b, p, pid, revision):
        d = self._get(c, b, p, pid)
        if d["status"] != "draft":
            raise Conflict(f"this plan is {d['status']}; it cannot be changed. Create a new revision instead")
        if d["revision"] != revision:
            raise Conflict(f"the plan changed since revision {revision} (now {d['revision']}); reload before saving")
        return d

    def _check(self, c, b, p, prev, ct, granted=None):
        provenance_rules(prev, ct, granted or set())
        brand, brief, direction = self._current(c, b, p)
        vals = source_values(brand, brief, direction)
        for f in TREATMENT_FIELDS:
            fld = ct["treatment"]["fields"][f]
            s = fld["source"]
            if not s:
                continue
            cur = vals.get(s["key"])
            if cur and cur["source"] == s and cur["text"] == fld["text"]:
                continue
            if prev["treatment"]["fields"][f] == fld:
                continue  # carried over unchanged from the previous revision
            raise v.ValidationError(f"treatment.fields.{f}: text labelled as copied from {s['key']} must equal that source; "
                                    "edited text is founder text and carries no source label")
        for i, link in enumerate(ct["treatment"]["references"]):
            check_evidence_use(c, b, p, link, TREATMENT_REF_TYPES, f"treatment.references[{i}]")
            why = link not in prev["treatment"]["references"] and blocked(c, b, c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (link["asset_id"], b)).fetchone()[0])
            if why:  # F4-C.3 Y5
                raise Conflict(f"treatment.references[{i}]: this reference is {why}; it cannot be linked anew")
        had = [(cd["id"], cd["image"]) for cd in prev["storyboard"]["cards"]]  # F4-C.3 N6: a picture stays on the card that had it
        for i, cd in enumerate(ct["storyboard"]["cards"]):
            im = cd["image"]
            if im["kind"] == "none":
                continue
            if im["kind"] == "reference":
                check_evidence_use(c, b, p, im["link"], FRAME_TYPES, f"storyboard.cards[{i}].image")
                r = c.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=?", (im["link"]["asset_id"], b)).fetchone()
            else:
                r = c.execute("SELECT sha256 FROM board_images WHERE id=? AND brand_id=? AND project_id=?", (im["image_id"], b, p)).fetchone()
                if not r:
                    raise NotFound(f"image {im['image_id']} in this project")
            why = blocked(c, b, r["sha256"])
            if why and (cd["id"], im) not in had:  # F4-C.1 S2, S6: what was already there may stay (and stays hidden); nothing new is placed
                raise Conflict(f"storyboard.cards[{i}]: this picture is {why}; it cannot be placed")

    def save_draft(self, b, p, pid, revision, deliv, ct, scope=None, made_in=None, grant=None, operation=None):
        """F4-D.3: `scope` (recordrefs.plan_scope) limits what may differ from the base; `made_in` is 'page' or a conversation of this project.
        F4-D.3R: a save made in a conversation carries the editing grant of its editor (recordrefs.check_grant); it cannot widen its scope."""
        from . import recordrefs as rr

        def run(c):
            rr.receipt_before(c, b, p, rr.check_made_in(c, b, p, made_in) if operation else made_in, "plan", pid, operation)  # F4-D.4 U1
            d = self._locked_draft(c, b, p, pid, revision)
            where = rr.check_made_in(c, b, p, made_in)
            rr.check_grant(grant, where, b, p, "plan", pid, revision, scope)
            self._check(c, b, p, d["content"], ct)
            rr.plan_outside(d["deliverables"], d["content"], deliv, ct, scope)
            c.execute("UPDATE plans SET deliverables=?, content=?, revision=revision+1, updated_at=? WHERE id=? AND brand_id=?"
                      " AND project_id=? AND status='draft' AND revision=?", (json.dumps(deliv), json.dumps(ct), now(), pid, b, p, revision))
            self._history(c, self._get(c, b, p, pid), "saved", made_in=where)
            rr.receipt_applied(c, b, p, where, "plan", pid, revision, operation)  # F4-D.4 U1: same transaction as the revision
        self._tx(run)
        out = self.get(b, p, pid)
        if grant is not None:  # G-d: the next save of this editor names the new revision
            out["edit_grant"] = rr.grant_make(b, p, made_in, "plan", pid, rr.scope_text("plan", scope), out["revision"])
        return out

    def repin(self, b, p, pid, revision):
        def run(c):
            d = self._locked_draft(c, b, p, pid, revision)
            pins = self._pins(*self._current(c, b, p))
            stale = self.staleness(d["sources"], pins)
            if not stale:
                raise Conflict("the plan's sources are already current")
            if not pins["direction"]:
                raise Conflict("no creative direction is approved; approve one before re-pinning")
            c.execute("UPDATE plans SET sources=?, revision=revision+1, updated_at=? WHERE id=? AND brand_id=? AND project_id=?"
                      " AND status='draft'", (json.dumps(pins), now(), pid, b, p))
            self._history(c, self._get(c, b, p, pid), "repinned",
                          "; ".join(f"{s['source']} {s['pinned']} -> {s['current']}" for s in stale))
        self._tx(run)
        return self.get(b, p, pid)

    def approve(self, b, p, pid, revision, fingerprint=None):
        """F4-D.4 I3/I5: over HTTP the founder's approval carries the fingerprint of the preview it confirmed (approval.approve_request); the impact is
        recomputed here, inside this transaction, and a difference refuses. `fingerprint=None` exists only for test fixtures (I5c)."""
        from . import approval

        def run(c):
            d = self._locked_draft(c, b, p, pid, revision)
            if fingerprint is not None:
                approval.check_fingerprint(fingerprint, approval.plan(self, c, b, p, pid, revision))
            stale = self.staleness(d["sources"], self._pins(*self._current(c, b, p)))
            if stale:
                raise Conflict("sources changed since this draft was pinned (" + ", ".join(s["source"] for s in stale)
                               + "); review the plan and re-pin its sources before approving")
            if not d["deliverables"]:
                raise Conflict("select at least one deliverable before approving")
            from . import holds
            holds.check_final(c, b, p, "approving this plan")  # F3-C R9
            cur = c.execute("SELECT id, number FROM plans WHERE brand_id=? AND project_id=? AND status='approved'", (b, p)).fetchone()
            if cur and d["supersedes"] != cur["id"]:
                raise Conflict("another plan is approved and this draft does not supersede it")
            ts = now()
            if cur:
                c.execute("UPDATE plans SET status='superseded', superseded_by=?, updated_at=? WHERE id=? AND brand_id=? AND project_id=?",
                          (pid, ts, cur["id"], b, p))
                self._history(c, self._get(c, b, p, cur["id"]), "superseded", f"superseded by plan {d['number']}")
            c.execute("UPDATE plans SET status='approved', approved_at=?, updated_at=? WHERE id=? AND brand_id=? AND project_id=?",
                      (ts, ts, pid, b, p))
            self._history(c, self._get(c, b, p, pid), "approved", "approved by the founder")
        self._tx(run)
        return self.get(b, p, pid)

    def approval_preview(self, b, p, pid, revision):  # F4-D.4 I1
        from . import approval
        return approval.preview_read(self.store, lambda c: approval.plan(self, c, b, p, pid, revision))

    def discard(self, b, p, pid, revision):
        def run(c):
            self._locked_draft(c, b, p, pid, revision)
            c.execute("UPDATE plans SET status='discarded', updated_at=? WHERE id=? AND brand_id=? AND project_id=?", (now(), pid, b, p))
            self._history(c, self._get(c, b, p, pid), "discarded", "discarded by the founder")
        self._tx(run)
        return self.get(b, p, pid)

    # ----- export
    def export(self, b, p, pid):
        """The saved plan exactly as stored, plus what a reader needs offline: pinned and current source
        versions, outdated state, totals, deliverable status and resolved evidence (times, type).
        F4-C.1: `_judged` (internal, never written out) is what the permissions were at the start."""
        d = self.get(b, p, pid)
        project = self.store.get_project(b, p)
        brand = self.store.get_brand(b)
        links = list(d["content"]["treatment"]["references"]) + [cd["image"]["link"] for cd in d["content"]["storyboard"]["cards"]
                                                               if cd["image"]["kind"] == "reference"]
        ups = [cd["image"]["image_id"] for cd in d["content"]["storyboard"]["cards"] if cd["image"]["kind"] == "upload"]
        ev = {}
        with self.store._conn() as c:
            judged = stamp(c, b, [r[0] for t, x in [("assets", l["asset_id"]) for l in links] + [("board_images", i) for i in ups]
                                  for r in c.execute(f"SELECT sha256 FROM {t} WHERE id=? AND brand_id=? AND project_id=?", (x, b, p))])
            for l in links:
                r = c.execute("SELECT e.type, e.t_start, e.t_end, e.value, a.original_filename, a.sha256 FROM evidence e JOIN assets a ON a.id=e.asset_id"
                              " WHERE e.job_id=? AND e.asset_id=? AND e.brand_id=? AND e.project_id=? AND e.ref=?",
                              (l["job_id"], l["asset_id"], b, p, l["ref"])).fetchone()
                if r:
                    ok = blocked(c, b, r["sha256"]) is None and allows(permission(c, b, r["sha256"]), "share")  # F4-C.1 12.1
                    ev[f"{l['asset_id']}/{l['job_id']}/{l['ref']}"] = {"type": r["type"], "t_start": r["t_start"], "t_end": r["t_end"],
                                                                        "may_be_exported": ok,
                                                                        "reference_file": r["original_filename"] if ok else LEFT_OUT,
                                                                        "frame_image": json.loads(r["value"]).get("jpg") if r["type"] == "frame_image" else None}
            credits = {}  # F4-C.1R R6: what is stated about each picture that may leave; the uploader is not the creator
            for i in ups:
                r = c.execute("SELECT sha256 FROM board_images WHERE id=? AND brand_id=? AND project_id=?", (i, b, p)).fetchone()
                perm = permission(c, b, r["sha256"])
                if blocked(c, b, r["sha256"]) is None and allows(perm, "share"):
                    credits[i] = {"taken_from": "source footage, not the edit", "credit": credit(perm)} if still_of(c, b, r["sha256"]) else {"uploaded_by": "founder", "credit": credit(perm)}
            from . import holds  # F3-C R7: placeholder details are named in every export
            unconf = holds.unconfirmed_details(c, b, p, d["content"])
        return {"format": "content-warrior.production-plan", "format_version": 1, "exported_at": now(),
                **({"unconfirmed_details": unconf} if unconf else {}),
                "labels": {"origin": "Founder-entered or copied from founder records (labelled), unless an item is labelled as an "
                                     "accepted AI proposal (origin ai_proposal; ai_proposal_edited when the founder changed it since). "
                                     "AI proposals are suggestions the founder accepted, not verified facts.",
                           "planned_outputs": PLANNED_TEXT},
                "brand": {"id": brand["id"], "name": brand["name"]}, "project": {"id": project["id"], "name": project["name"]},
                "catalogue": [{"key": k, "label": lbl, "kind": kind} for k, lbl, kind in DELIVERABLES],
                "plan": d, "evidence": ev, "uploads": credits, "_judged": judged}

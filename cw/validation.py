"""Request schemas and validation. Deterministic, stdlib only.

Every request body is checked against an explicit schema: unknown fields, wrong types,
over-length strings, too many list items and malformed colours are rejected before any
database access.
"""
import re

ID_RE = re.compile(r"^(br|pr|dc|as|jb|up|cd|an|pl|im|rq|pp|cv|ms|dl|ot|eb|eo|ed|xr|xp|fl|pa|wr|wf|bt|ph|pm|sb|sr|rw|ac|mb|ml|rr)_[0-9a-f]{16}$")  # F4-D.3: rr; F4-C.3: ml; F3-E.1: ac; F3-E: sb, sr, rw; W3-B: eb, eo, ed; W3-C: xr, xp; W4-B: fl, pa; W4-C: wr; F2-B: wf; F2-C: bt; F3-C: ph, pm
HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class ValidationError(ValueError):
    pass


def check_id(value, prefix):
    if not isinstance(value, str) or not ID_RE.match(value) or not value.startswith(prefix + "_"):
        raise ValidationError("invalid identifier")
    return value


def _clean_text(s):
    try:
        s.encode("utf-8")  # rejects lone surrogates, which SQLite cannot store
    except UnicodeEncodeError:
        raise ValidationError("text must be valid Unicode")
    # Reject control characters other than tab/newline/carriage return.
    if any((ord(c) < 32 and c not in "\t\n\r") or ord(c) == 127 for c in s):
        raise ValidationError("control characters are not allowed")
    return s


def _str(name, value, max_len, required=False, allow_empty=True):
    if value is None:
        if required:
            raise ValidationError(f"{name} is required")
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{name} must be a string")
    value = _clean_text(value.strip())
    if len(value) > max_len:
        raise ValidationError(f"{name} exceeds {max_len} characters")
    if (required or not allow_empty) and not value.strip():
        raise ValidationError(f"{name} must not be empty")
    return value


def _list(name, value, max_items, item_fn):
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(f"{name} must be a list")
    if len(value) > max_items:
        raise ValidationError(f"{name} allows at most {max_items} items")
    return [item_fn(f"{name}[{i}]", v) for i, v in enumerate(value)]


def _obj(name, value, fields):
    """fields: {key: (max_len, required, extra_check)}"""
    if not isinstance(value, dict):
        raise ValidationError(f"{name} must be an object")
    unknown = set(value) - set(fields)
    if unknown:
        raise ValidationError(f"{name}: unknown field(s) {sorted(unknown)}")
    out = {}
    for key, (max_len, required, check) in fields.items():
        v = _str(f"{name}.{key}", value.get(key), max_len, required=required)
        if check and v:
            v = check(f"{name}.{key}", v)
        out[key] = v
    return out


def _hex(name, v):
    if not HEX_RE.match(v):
        raise ValidationError(f"{name} must be a #RRGGBB colour")
    return v.upper()


def _palette_item(name, v):
    item = _obj(name, v, {"name": (60, True, None), "hex": (7, True, _hex), "role": (60, False, None)})
    return item


def _type_item(name, v):
    return _obj(name, v, {"role": (60, True, None), "family": (120, True, None), "notes": (500, False, None)})


def _pillar_item(name, v):
    return _obj(name, v, {"title": (120, True, None), "description": (1000, False, None)})


def _value_item(name, v):
    return _str(name, v, 200, required=True)


# Brand profile: text fields and list fields with explicit limits.
BRAND_TEXT = {
    "name": 120, "description": 2000, "story": 10000, "mission": 4000,
    "audience": 4000, "positioning": 4000, "tone_of_voice": 4000, "creative_preferences": 6000,
}
BRAND_LISTS = {
    "values": (20, _value_item),
    "palette": (24, _palette_item),
    "typography": (12, _type_item),
    "content_pillars": (12, _pillar_item),
}
WS_ICONS = ("monogram", "spark", "chart", "quote", "bag", "camera", "person", "bolt", "leaf", "globe")
WS_FIELDS = ("ws_color", "ws_icon")  # W1.5: workspace identity, stored on the brand record
BRAND_FIELDS = list(BRAND_TEXT) + list(BRAND_LISTS) + list(WS_FIELDS)


def _check_keys(body, allowed, required=()):
    if not isinstance(body, dict):
        raise ValidationError("body must be a JSON object")
    unknown = set(body) - set(allowed)
    if unknown:
        raise ValidationError(f"unknown field(s) {sorted(unknown)}")
    for k in required:
        if k not in body:
            raise ValidationError(f"{k} is required")


def brand_create(body):
    _check_keys(body, BRAND_FIELDS, required=("name",))
    return _brand_fields(body, partial=False)


def brand_update(body):
    _check_keys(body, BRAND_FIELDS + ["version"], required=("version",))
    version = body["version"]
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise ValidationError("version must be a positive integer")
    fields = _brand_fields({k: v for k, v in body.items() if k != "version"}, partial=True)
    if not fields:
        raise ValidationError("no fields to update")
    return version, fields


def _brand_fields(body, partial):
    out = {}
    for k, max_len in BRAND_TEXT.items():
        if k in body or not partial:
            out[k] = _str(k, body.get(k), max_len, required=(k == "name"))
    for k, (max_items, fn) in BRAND_LISTS.items():
        if k in body or not partial:
            out[k] = _list(k, body.get(k), max_items, fn)
    if "ws_color" in body:
        c = body["ws_color"]
        if not isinstance(c, str) or not re.fullmatch(r"#[0-9A-Fa-f]{6}", c):
            raise ValidationError("ws_color must be #RRGGBB")
        out["ws_color"] = c.upper()
    if "ws_icon" in body:
        if body["ws_icon"] not in WS_ICONS:
            raise ValidationError("ws_icon must be one of: " + ", ".join(WS_ICONS))
        out["ws_icon"] = body["ws_icon"]
    return out


ROUTE_RE = re.compile(r"#/[A-Za-z0-9_/?=&.\-]{0,298}")


def ui_state(body):
    """{active: br_id, route?: '#/...', project?: pr_id} — the route may reference no other workspace."""
    _check_keys(body, ["active", "route", "project"], required=("active",))
    active = check_id(body["active"], "br")
    project = body.get("project")  # W4-B P10a: the workspace's active project (checked against the workspace in the store)
    if project is not None:
        check_id(project, "pr")
    route = body.get("route")
    if route is not None:
        if not isinstance(route, str) or not ROUTE_RE.fullmatch(route):
            raise ValidationError("route must be an app route starting with #/")
        if any(b != active for b in re.findall(r"br_[0-9a-f]{16}", route)):
            raise ValidationError("route names another workspace")
    return active, route, project


DECISION_STATUSES_CREATE = ("proposed", "approved")


def decision_create(body):
    _check_keys(body, ["title", "decision", "rationale", "status", "supersedes"], required=("title", "decision"))
    out = {
        "title": _str("title", body.get("title"), 200, required=True),
        "decision": _str("decision", body.get("decision"), 4000, required=True),
        "rationale": _str("rationale", body.get("rationale"), 4000),
        "status": body.get("status", "proposed"),
        "supersedes": body.get("supersedes"),
    }
    if out["status"] not in DECISION_STATUSES_CREATE:
        raise ValidationError("status must be 'proposed' or 'approved'")
    if out["supersedes"] is not None:
        check_id(out["supersedes"], "dc")
        if out["status"] != "approved":
            raise ValidationError("a superseding decision must be approved")
    return out


def decision_update(body):
    """Only proposed decisions may be edited."""
    _check_keys(body, ["title", "decision", "rationale"])
    out = {}
    for k, n in (("title", 200), ("decision", 4000), ("rationale", 4000)):
        if k in body:
            out[k] = _str(k, body[k], n, required=k != "rationale")
    if not out:
        raise ValidationError("no fields to update")
    return out


def decision_transition(body):
    _check_keys(body, ["action"], required=("action",))
    if body["action"] not in ("approve", "withdraw"):
        raise ValidationError("action must be 'approve' or 'withdraw'")
    return body["action"]


PROJECT_STATUSES = ("draft", "active", "on_hold", "complete", "archived")


def project_create(body):
    _check_keys(body, ["name", "summary", "status", "creative_direction"], required=("name",))
    return _project_fields(body, partial=False)


def _int(name, v, lo):
    if not isinstance(v, int) or isinstance(v, bool) or v < lo:
        raise ValidationError(f"{name} must be an integer >= {lo}")
    return v


def project_update(body):
    _check_keys(body, ["name", "summary", "status", "creative_direction", "version"], required=("version",))
    version = _int("version", body["version"], 1)
    out = _project_fields({k: v for k, v in body.items() if k != "version"}, partial=True)
    if not out:
        raise ValidationError("no fields to update")
    return version, out


def _project_fields(body, partial):
    out = {}
    if "name" in body or not partial:
        out["name"] = _str("name", body.get("name"), 160, required=True)
    if "summary" in body or not partial:
        out["summary"] = _str("summary", body.get("summary"), 2000)
    if "creative_direction" in body or not partial:
        out["creative_direction"] = _str("creative_direction", body.get("creative_direction"), 6000)
    if "status" in body or not partial:
        status = body.get("status", "draft")
        if status not in PROJECT_STATUSES:
            raise ValidationError(f"status must be one of {list(PROJECT_STATUSES)}")
        out["status"] = status
    return out


BRIEF_FIELDS = {
    "objective": 4000, "audience": 4000, "key_message": 2000, "deliverables": 4000,
    "constraints": 4000, "timeline": 500, "notes": 6000,
}


def brief_create(body):
    _check_keys(body, list(BRIEF_FIELDS) + ["base_version"], required=("base_version",))
    base = _int("base_version", body["base_version"], 0)
    out = {k: _str(k, body.get(k), n) for k, n in BRIEF_FIELDS.items()}
    if not any(v.strip() for v in out.values()):
        raise ValidationError("a brief needs at least one non-empty field")
    return base, out


FRAME_NAME_RE = re.compile(r"^f[0-9]{6}\.(png|jpg)$")


def upload_filename(raw):
    """Original filename, kept as metadata only (never used as a path). Percent-encoded UTF-8."""
    from urllib.parse import unquote
    if not isinstance(raw, str) or not raw or len(raw) > 1024:
        raise ValidationError("X-CW-Filename header is required")
    try:
        name = unquote(raw, encoding="utf-8", errors="strict")
    except UnicodeDecodeError:
        raise ValidationError("filename must be UTF-8")
    name = _str("filename", name, 255, required=True)
    if any(c in name for c in "\t\n\r"):
        raise ValidationError("filename must not contain control characters")
    return name


FOUNDER_PREF_FIELDS = {"working_style": 4000, "taste_notes": 6000, "review_preferences": 4000}


def founder_prefs(body):
    _check_keys(body, list(FOUNDER_PREF_FIELDS))
    return {k: _str(k, body.get(k), n) for k, n in FOUNDER_PREF_FIELDS.items()}

FACT_CATEGORIES = ("offering", "service", "location", "people", "pricing", "schedule", "policy", "other")
FACT_PROVENANCE = ("founder_stated", "client_supplied")  # F2-B R1: user-supplied only; there is no AI provenance


def fact_create(body):
    _check_keys(body, ["category", "subject", "statement", "provenance", "source_note", "supersedes"],
                required=("category", "subject", "statement"))
    out = {"category": body.get("category"), "subject": _str("subject", body.get("subject"), 120, required=True, allow_empty=False),
           "statement": _str("statement", body.get("statement"), 1000, required=True, allow_empty=False),
           "provenance": body.get("provenance", "founder_stated"), "source_note": _str("source_note", body.get("source_note"), 300),
           "supersedes": body.get("supersedes")}
    if out["category"] not in FACT_CATEGORIES:
        raise ValidationError("category must be one of: " + ", ".join(FACT_CATEGORIES))
    if out["provenance"] not in FACT_PROVENANCE:
        raise ValidationError("provenance must be founder_stated or client_supplied (facts are user-supplied only)")
    if out["supersedes"] is not None:
        check_id(out["supersedes"], "wf")
    return out

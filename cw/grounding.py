"""F2-B grounding foundation (docs/F2B_ACCEPTANCE.md R2-R7; architecture docs/F2A_ARCHITECTURE.md §3 D2/D3).

Everything here is deterministic code: FIXED RULES, not AI and not understanding. It never calls a model, never blocks or
rewrites a message, and reads only the one workspace it is given.

- `ledger`: what this workspace's records state, each entry with a ref (R2), and the categories nothing is recorded for.
- `select_context`: the record data added to a discussion's CONTEXT DATA, within fixed byte caps (R3).
- `premises`: phrases in a request that present an entity as already existing, checked against the ledger (R4). Hypothetical
  and brainstorming sentences are never checked.
- `check_reply`: specifics in a reply's own text that the grounding text does not contain (R5), plus calculator-backed
  technical checks (R6). It reads the reply text itself; it never relies on claims a model declares about itself.
- `supports`: a ref that resolves is not, by itself, support; every specific must be in that entry (R7).
A flag is a heuristic finding about text, not a verdict on truth; no flag does not mean verified.
"""
import json
import math
import re
from fractions import Fraction

VERSION = "f2b-1"
FACT_CATEGORIES = ("offering", "service", "location", "people", "pricing", "schedule", "policy", "other")
ALWAYS_NOT_RECORDED = ("platform rules and limits", "results, metrics and customer feedback")
BRAND_TEXT = ("name", "description", "story", "mission", "audience", "positioning", "tone_of_voice", "creative_preferences")
BRAND_LISTS = ("values", "palette", "typography", "content_pillars")
BRIEF_FIELDS = ("objective", "audience", "key_message", "deliverables", "constraints", "timeline", "notes")
CAP_FACTS, CAP_DECISIONS, CAP_DIRECTION = 4096, 1024, 1024
MAX_FLAGS_STORED = 50
MAX_REPLY_CHECK = 64 * 1024

STOP = set("a an the and or of to in on at for with by from about this that these those is are was were be been it its as "
           "into over under than then so but if not no our my your their his her we you i me us them they".split())

# ---------- text helpers ----------
_HYPH = dict.fromkeys(map(ord, "‐‑‒–—―−"), "-")
_HYPH.update({0x00A0: " ", 0x202F: " ", 0x2009: " ", 0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x00D7: "×"})


def norm(s):
    """Lower case, Unicode hyphens/spaces/quotes normalised, whitespace collapsed."""
    return re.sub(r"\s+", " ", (s or "").translate(_HYPH)).strip().lower()


def fold(w):
    """Singular/plural folding (fixed, symmetric: the same fold is applied to both sides of every comparison)."""
    w = w.strip("'-")
    if w.endswith("'s"):
        w = w[:-2]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and re.search(r"(?:s|x|ch|sh)es$", w):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


WORD_RX = re.compile(r"[a-z0-9][a-z0-9'\-]*")


def words(s):
    return [fold(w) for w in WORD_RX.findall(norm(s))]


def content_words(s):
    return {w for w in words(s) if w not in STOP and len(w) > 2}


# ---------- R2 ledger ----------
def _text_of(v):
    if isinstance(v, str):
        return v
    if isinstance(v, (list, tuple)):
        return "; ".join(_text_of(x) for x in v)
    if isinstance(v, dict):
        return "; ".join(f"{k}: {_text_of(x)}" for k, x in v.items())
    return "" if v is None else str(v)


def ledger(store, c, brand_id, project_id=None):
    """This workspace's recorded facts with refs. Reads only rows whose brand_id is `brand_id`."""
    brand = store.get_brand(brand_id)
    entries = []
    for k in BRAND_TEXT + BRAND_LISTS:
        t = _text_of(brand.get(k))
        if t.strip():
            entries.append({"ref": f"brand.{k}", "text": t})
    facts = store.list_facts(brand_id, active_only=True, c=c)
    for f in facts:
        entries.append({"ref": f"fact:{f['id']}", "text": f"{f['subject']}: {f['statement']}", "category": f["category"]})
    decisions = [dict(r) for r in c.execute("SELECT id, title, decision FROM decisions WHERE brand_id=? AND status='approved'"
                                            " ORDER BY created_at, id", (brand_id,)).fetchall()]
    for d in decisions:
        entries.append({"ref": f"decision:{d['id']}", "text": f"{d['title']}: {d['decision']}"})
    direction = None
    if project_id:
        pr = c.execute("SELECT name, summary FROM projects WHERE id=? AND brand_id=?", (project_id, brand_id)).fetchone()
        if pr:
            entries.append({"ref": "project", "text": f"{pr['name']}: {pr['summary'] or ''}"})
        br = c.execute("SELECT * FROM briefs WHERE brand_id=? AND project_id=? ORDER BY version DESC LIMIT 1",
                       (brand_id, project_id)).fetchone()
        if br:
            for k in BRIEF_FIELDS:
                t = _text_of(br[k])
                if t.strip():
                    entries.append({"ref": f"brief@{br['version']}.{k}", "text": t})
        dr = c.execute("SELECT id, choices, note FROM directions WHERE brand_id=? AND project_id=? AND status='approved'"
                       " ORDER BY number DESC LIMIT 1", (brand_id, project_id)).fetchone()
        if dr:
            try:
                choices = json.loads(dr["choices"])
            except ValueError:
                choices = dr["choices"]
            direction = {"ref": f"direction:{dr['id']}", "choices": choices, "note": dr["note"] or ""}
            entries.append({"ref": direction["ref"], "text": _text_of(choices) + " " + direction["note"]})
    have = {f["category"] for f in facts}
    not_recorded = [k for k in FACT_CATEGORIES if k not in have and k != "other"] + list(ALWAYS_NOT_RECORDED)
    for e in entries:
        e["_n"] = norm(e["text"])
        e["_w"] = set(words(e["text"]))
    return {"brand_id": brand_id, "brand_name": brand["name"], "entries": entries, "facts": facts, "decisions": decisions,
            "direction": direction, "not_recorded": not_recorded}


def _cap_list(items, cap):
    out, size = [], 2
    for it in items:
        n = len(json.dumps(it, ensure_ascii=False).encode()) + 1
        if size + n > cap:
            break
        out.append(it)
        size += n
    return out


def select_context(led, message, facts_cap=CAP_FACTS):
    """R3: record data added to a discussion's CONTEXT DATA. Facts sharing a content word with the message come first,
    then the newest; each list is cut at its byte cap."""
    mw = content_words(message)
    order = sorted(enumerate(led["facts"]), key=lambda x: (-len(mw & content_words(x[1]["subject"] + " " + x[1]["statement"])), -x[0]))
    facts = [{"ref": f"fact:{f['id']}", "category": f["category"], "subject": f["subject"], "statement": f["statement"],
              "provenance": f["provenance"]} for _, f in order]
    out = {"workspace_facts": _cap_list(facts, facts_cap) if facts_cap else [],
           "approved_decisions": _cap_list([{"ref": f"decision:{d['id']}", "title": d["title"], "decision": d["decision"]}
                                            for d in reversed(led["decisions"])], CAP_DECISIONS),
           "not_recorded": list(led["not_recorded"])}
    if led["direction"]:
        d = dict(led["direction"])
        s = json.dumps(d, ensure_ascii=False)
        if len(s.encode()) > CAP_DIRECTION:
            d = {"ref": d["ref"], "summary": s[:CAP_DIRECTION - 200] + "… (truncated)"}
        out["approved_direction"] = d
    out["facts_total"] = len(led["facts"])
    return out


# ---------- R4 premise check ----------
TRIGGER_ADJ = {"new", "current", "latest", "upcoming", "existing", "next"}
IGNORED_HEADS = {fold(w) for w in ("brand business workspace audience followers viewers content video videos reel reels post "
                                   "posts channel page account feed idea ideas question style tone voice script plan brief "
                                   "project conversation caption draft phone camera budget time").split()}
PREMISE_STOP = set("at in on for of to and or with by from about this that is are".split())
HYPOTHETICAL = re.compile(r"\b(what if|could we|imagine|maybe|if we|might|ideas? for|brainstorm\w*|possible|considering)\b")
DETAIL_AFTER = re.compile(r":|\bwith\b|\bfeaturing\b|\bincluding\b|\bwhich\b|\bthat\b|\"")


def _trigger_rx(brand_name):
    poss = [r"our", r"my", r"the (?:brand|shop|studio|business)'s"]
    if brand_name:
        poss.append(re.escape(norm(brand_name)) + r"'s")
    return re.compile(r"\b(?:" + "|".join(poss) + r"|the (?:new|current|latest|upcoming|existing|next))\s+"
                      r"((?:[a-z0-9][a-z0-9'\-]*\s?){1,4})")


def premises(text, led, earlier_user_texts=()):
    """R4. Never blocks; returns [{phrase, head, status}] with status "not in records" | "details given by you"."""
    t = norm(text)
    rx = _trigger_rx(led.get("brand_name"))
    earlier = [{"_n": norm(u), "_w": set(words(u))} for u in earlier_user_texts]
    out, seen = [], set()
    for sent_m in re.finditer(r"[^.?!]+[.?!]?", t):
        sent = sent_m.group(0)
        if HYPOTHETICAL.search(sent):
            continue  # brainstorming and hypotheticals are never checked
        for m in rx.finditer(sent):
            toks = m.group(1).split()
            phrase = []
            for w in toks:
                if w in PREMISE_STOP:
                    break
                phrase.append(w)
            # the regex may have captured a trigger adjective after a possessive ("our new winter menu")
            mods = [fold(w) for w in phrase[:-1] if w not in TRIGGER_ADJ]
            if not phrase:
                continue
            head = fold(phrase[-1])
            if head in IGNORED_HEADS or head in TRIGGER_ADJ or head in STOP or len(head) < 2:
                continue
            key = (head, tuple(mods))
            if key in seen:
                continue
            seen.add(key)
            known = any(head in e["_w"] and (not mods or any(mm in e["_w"] for mm in mods))
                        for e in list(led["entries"]) + earlier)
            if known:
                continue
            after = sent[m.start(1) + len(" ".join(phrase)):]
            status = "details given by you" if DETAIL_AFTER.search(after) else "not in records"
            out.append({"phrase": " ".join(phrase), "head": head, "status": status})
    return out


def premise_spans(text, brand_name, phrase):
    """F3-C.1 Q2: every occurrence of an R4 premise `phrase` in norm(text), as (start, end) from trigger start to phrase end.
    Same sentence split, trigger regex, stop-word cut and hypothetical rule as premises(); premises() itself is unchanged."""
    t = norm(text)
    rx = _trigger_rx(brand_name)
    out = []
    for sent_m in re.finditer(r"[^.?!]+[.?!]?", t):
        sent = sent_m.group(0)
        if HYPOTHETICAL.search(sent):
            continue
        for m in rx.finditer(sent):
            cut = []
            for w in m.group(1).split():
                if w in PREMISE_STOP:
                    break
                cut.append(w)
            if cut and " ".join(cut) == phrase:
                out.append((sent_m.start() + m.start(), sent_m.start() + m.start(1) + len(phrase)))
    return out


# ---------- R6 calculators ----------
CROP = {"aps-c": (1.5, 1.6), "micro four thirds": (2.0,), "1-inch": (2.7,)}


def equivalent_ff(focal_mm, crop):
    return focal_mm * crop


def focal_for_framing(ff_focal_mm, crop):
    return ff_focal_mm / crop


def shutter_180(fps):
    """Denominator N of the 180° shutter 1/N."""
    return 2 * fps


def light_per_frame_ratio(fps_from, fps_to):
    """Maximum exposure time per frame at `fps_to` relative to `fps_from` (< 1 means less light per frame)."""
    return fps_from / fps_to


def stops(ratio):
    return math.log2(ratio)


def slow_motion_factor(capture_fps, playback_fps):
    return capture_fps / playback_fps


WPS = 2.5  # spoken copy, words per second (the existing execute-block rate)


def spoken_seconds(n_words, wps=WPS):
    return n_words / wps


def max_words(seconds, wps=WPS):
    return math.floor(seconds * wps)


def aspect(width, height):
    f = Fraction(width, height)
    return f"{f.numerator}:{f.denominator}"


# ---------- R5 reply check ----------
MONTHS = "jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
DAYS = "mon(?:day)?|tue(?:s(?:day)?)?|wed(?:nesday)?|thu(?:rs(?:day)?)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?"
NUMW = "one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty"
SPEC = [
    ("S1", re.compile(r"[£$€¥]\s?\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?\s?(?:pounds|dollars|euros|usd|gbp|eur)\b|\b\d+(?:\.\d+)?\s?(?:%|percent\b)")),
    ("S2", re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:" + MONTHS + r")\b|\b(?:" + MONTHS + r")\s+\d{1,2}(?:st|nd|rd|th)?\b"
                      r"|\b(?:" + DAYS + r")\s+\d{1,2}(?:st|nd|rd|th)?\b|\b(?:19|20)\d{2}\b")),
    ("S4", re.compile(r"\b(?:\d[\d,]*|" + NUMW + r")\s+(?:[a-z\-]+\s+)?(?:years?|months?|weeks?|days?|customers?|clients?|orders?|"
                      r"sales|followers?|views?|units?|pieces?|reviews?|stars?)\b")),
    ("S6", re.compile(r"\b(?:menus?|guarantees?|warrant(?:y|ies)|discounts?|offers?|sales?|packages?|prices?|booking|book now|"
                      r"link in bio|delivery|shipping|turnaround|same-day|this week|today only|crews?|teams?|staff|employees?|"
                      r"hours?|opening|address(?:es)?|locations?|free)\b")),
]
ADDR = [re.compile(r"\b\d{1,5}\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s+(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln)\b"),
        re.compile(r"\bon\s+(?:\d+(?:st|nd|rd|th)?|[A-Z][a-z]+)\s+(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln)\b")]
PLATFORMS = {w.lower() for w in ("Instagram TikTok YouTube Reels Shorts Facebook LinkedIn Pinterest Canva CapCut DaVinci "
                                 "Resolve iPhone Android Linktree Google").split()}
CAP_FUNCTION = {w.lower() for w in ("A An The I I'm It It's This That These Those We You Your Our My He She They "
                                    "If When Then And But Or So For With Without In On At To From By Of As Each Every Both "
                                    "No Not Yes One Two Three Four Five Six Seven Eight Nine Ten").split()}
CAP_RX = re.compile(r"[A-Z][A-Za-z'\-]+(?:\s+[A-Z][A-Za-z'\-]+)*")
ASSUMPTION = re.compile(r"\bassum(?:e|ed|es|ing|ption)\b|\bi'?m guessing\b|\bif you (?:have|offer|run)\b|\[[^\]]+\]", re.I)
CREATIVE_VERBS = ("film show shoot capture open start end cut try use frame imagine picture consider record pan zoom add put "
                  "place set").split()
CREATIVE_MARK = re.compile(r"\b(?:could|might|imagine|what if|for example|e\.g\.|idea|ideas|concept|option|options|hook|hooks)\b", re.I)
LABEL = {"factual": "stated as fact, not in your records", "creative": "detail inside a creative idea, not a recorded fact"}


def units(text):
    """Sentences and list lines, with markdown list/heading/bold/table markers removed."""
    out = []
    for line in (text or "").translate(_HYPH).splitlines():
        raw = line.strip()
        if not raw:
            continue
        heading = bool(re.match(r"^(#{1,6}\s|\*\*[^*]+\*\*\s*[:\-–]?\s*$)", raw)) or (raw.endswith(":") and len(raw.split()) <= 8)
        cells = [x for x in raw.split("|")] if raw.startswith("|") else [raw]
        for cell in cells:
            s = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s+", "", cell)
            s = re.sub(r"[*_#`]+", "", s).strip()
            if not s or re.fullmatch(r"[-:\s]+", s):
                continue
            for sent in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])", s):
                if sent.strip():
                    out.append({"text": sent.strip(), "heading": heading})
    return out


def classify(u):
    t = u["text"]
    if ASSUMPTION.search(t):
        return "assumption"
    if u["heading"]:
        return "creative"
    first = re.sub(r"^[\"'(\s]+", "", t).split(" ", 1)[0].lower().strip(",:;")
    if first in CREATIVE_VERBS or CREATIVE_MARK.search(t):
        return "creative"
    return "factual"


def _present(span, g, g_nospace, gw):
    """In the grounding text: the whole span, or (one-word spans) the folded word."""
    s = norm(span)
    if s in g or s.replace(" ", "") in g_nospace:
        return True
    ws = [fold(w) for w in WORD_RX.findall(s)]
    return len(ws) == 1 and ws[0] in gw


def _names(t):
    """S5: capitalised names not at a unit/sentence start, skipping title-cased units, acronyms and function words."""
    toks = t.split()
    if toks and sum(1 for w in toks if w[:1].isupper()) / len(toks) >= 0.6:
        return []
    out = []
    for m in CAP_RX.finditer(t):
        pre = t[:m.start()].rstrip()
        if not pre or pre[-1] in ":;—-\"'(“‘.!?":
            ws = m.group(0).split()[1:]  # drop the start word
        else:
            ws = m.group(0).split()
        ws = [re.sub(r"'s?$", "", w) for w in ws if not re.fullmatch(r"I'(?:m|ll|ve|d)", w)]  # possessive is not part of a name
        ws = [w for w in ws if w and w.lower() not in CAP_FUNCTION and not w.isupper() and w.lower() not in PLATFORMS
              and not re.fullmatch(r"(?:" + MONTHS + "|" + DAYS + r")", w.lower())]
        if ws:
            out.append(" ".join(ws))
    return out


def specifics(t):
    """(type, span) pairs found in one unit (S1-S6)."""
    out, taken = [], []
    lo = norm(t)
    for rx in ADDR:
        for m in rx.finditer(t.translate(_HYPH)):
            out.append(("S3", m.group(0)))
    for typ, rx in SPEC:
        for m in rx.finditer(lo):
            if any(a <= m.start() < b for a, b in taken):
                continue
            taken.append((m.start(), m.end()))
            out.append((typ, m.group(0)))
    for n in _names(t.translate(_HYPH)):
        out.append(("S5", n))
    return out


MM_RX = re.compile(r"(\d+(?:\.\d+)?)\s?mm\b")
FF_RX = re.compile(r"full[ -]frame|\bff\b|equivalent")
CROPFMT = [("aps-c", re.compile(r"aps-?c")), ("micro four thirds", re.compile(r"micro four thirds|\bmft\b|\bm43\b")),
           ("1-inch", re.compile(r"1-inch|1 inch"))]
FPS_RX = re.compile(r"(\d+(?:\.\d+)?)\s?fps\b")


def _nearest(values, pos):
    return min(values, key=lambda m: min(abs(m.start() - pos), abs(m.end() - pos)))


def technical_checks(t):
    """The calculations actually performed on one unit's quantities (F2-D Y8): [{calc, ok, specific, message}]. A rule that can
    only detect an inversion (light per frame) is recorded only when it fires (ok False): it never computes a match."""
    lo = norm(t)
    out = []
    mms = list(MM_RX.finditer(lo))
    ff = FF_RX.search(lo)
    if ff and len(mms) >= 2:
        for fmt, rx in CROPFMT:
            cm = rx.search(lo)
            if not cm:
                continue
            fv = _nearest(mms, ff.start())
            rest = [m for m in mms if m is not fv]
            cv = _nearest(rest, cm.start())
            ffmm, crmm = float(fv.group(1)), float(cv.group(1))
            ok = any(abs(crmm - focal_for_framing(ffmm, k)) / focal_for_framing(ffmm, k) <= 0.07 for k in CROP[fmt])
            k = CROP[fmt][0]
            out.append({"calc": "crop_equivalence", "ok": ok, "specific": cv.group(0),
                        "message": f"lens equivalence: {ffmm:g} mm on full-frame ≈ {focal_for_framing(ffmm, k):.0f} mm on "
                                   f"{fmt} ({k}× crop) for the same framing" + ("" if ok else f", not {crmm:g} mm")})
            break
    fps = [float(x) for x in FPS_RX.findall(lo)]
    if fps and max(fps) >= 60 and re.search(r"more light per frame|gathers? more light|longer exposure", lo):
        out.append({"calc": "light_per_frame", "ok": False, "specific": f"{max(fps):g} fps",
                    "message": f"higher frame rates allow LESS light per frame (at most 1/{max(fps):g} s; "
                               f"{abs(stops(light_per_frame_ratio(30, max(fps)))):.0f} stops less than 30 fps)"})
    sm = re.search(r"(\d+(?:\.\d+)?)\s?(?:×|x)\s+slow|(\d+(?:\.\d+)?)\s+times\s+slower", lo)
    if sm and len(set(fps)) >= 2:
        claimed = float(sm.group(1) or sm.group(2))
        f = slow_motion_factor(max(fps), min(fps))
        ok = abs(claimed - f) / f <= 0.05
        out.append({"calc": "slow_motion", "ok": ok, "specific": sm.group(0),
                    "message": f"slow motion: {max(fps):g} fps played at {min(fps):g} fps is {f:g}×" + ("" if ok else f", not {claimed:g}×")})
    if re.search(r"180\s?(?:°|-degree| degree)", lo) and fps:
        sh = [int(x) for x in re.findall(r"1/(\d+)", lo)]
        if sh:
            ok = not all(abs(n - shutter_180(fps[0])) / shutter_180(fps[0]) > 0.10 for n in sh)
            out.append({"calc": "shutter_180", "ok": ok, "specific": f"1/{sh[0]}",
                        "message": f"180° shutter at {fps[0]:g} fps is 1/{shutter_180(fps[0]):g}"})
    return out


def technical(t):
    """R6 free-text checks on one unit. Returns [(specific, message)] for the calculations that did not match."""
    return [(x["specific"], x["message"]) for x in technical_checks(t) if not x["ok"]]


def check_reply(reply, grounding_text, request_premises=()):
    """R5/R6. Returns {version, units, flags, assumptions}. Flags in assumption units are not counted."""
    g = norm(grounding_text)
    g_nospace = g.replace(" ", "")
    gw = set(words(g))
    unknown_heads = {p["head"] for p in request_premises if p.get("status") == "not in records"}
    us = units((reply or "")[:MAX_REPLY_CHECK])
    flags, assumptions = [], []
    for i, u in enumerate(us):
        cls = classify(u)
        if cls == "assumption":
            assumptions.append({"unit": i, "text": u["text"][:200]})
            continue
        found = []
        for typ, span in specifics(u["text"]):
            if not _present(span, g, g_nospace, gw):
                found.append((typ, span, LABEL[cls]))
        if unknown_heads:
            uw = set(words(u["text"]))
            for h in sorted(unknown_heads & uw):
                found.append(("S7", h, "about something your request names but your records do not describe"))
        for spec, msg in technical(u["text"]):
            found.append(("T", spec, msg))
        seen = set()
        for typ, span, label in found:
            if (typ, span) in seen:
                continue
            seen.add((typ, span))
            flags.append({"unit": i, "class": cls, "type": typ, "specific": span[:80], "label": label, "text": u["text"][:200]})
    return {"version": VERSION, "units": len(us), "flags": flags[:MAX_FLAGS_STORED], "flag_count": len(flags),
            "assumptions": assumptions[:20]}


# ---------- R7 support ----------
def supports(led, ref, text):
    """A resolvable ref is not support by itself: every specific in `text` must appear in the referenced entry."""
    entry = next((e for e in led["entries"] if e["ref"] == ref), None)
    if entry is None:
        return {"resolves": False, "supported": False, "missing": []}
    g = entry["_n"]
    missing = [span for _, span in specifics(text) if not _present(span, g, g.replace(" ", ""), entry["_w"])]
    return {"resolves": True, "supported": not missing, "missing": missing}


def grounding_text(led, ctx_extra, user_texts):
    """Ledger + the context data sent + this conversation's user messages (never assistant replies, never rules)."""
    return "\n".join([e["text"] for e in led["entries"]] + [json.dumps(ctx_extra, ensure_ascii=False)] + list(user_texts))

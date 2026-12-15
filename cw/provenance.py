"""F3-I where each statement of an AI reply comes from (docs/F3I_ACCEPTANCE.md T1-T6). Fixed rules, never AI.

The contract checks (cw/reasoning.py, cw/grounding.py) look for specific problems in what a reply says or declares. This module
answers a simpler question for EVERY sentence: what stands behind it? The default is `undeclared`: nothing does. So a reply that
declares nothing is shown as a reply that declares nothing, not as a clean one.

No origin means that model text is true. The only authority is the application's own records, read from the database
(`records_now`) and shown beside the reply, never rebuilt from it. Computed when a conversation is read; nothing is stored.
"""
from . import grounding as gr
from . import reasoning as rs
from .office import Office

VERSION = "f3i-1"
ORIGINS = {
    "user_statement": "the same words appear in one of your messages; not checked",
    "computed_value": "a calculation in it was run and matched; the rest is not checked",
    "creative_suggestion": "declared as a creative idea",
    "assumption": "declared as an assumption",
    "external_unverified": "declared as general or technical knowledge; not checked",
    "model_assertion": "declared as a fact about this workspace; at most a word match with a record, not verification",
    "question": "a question",
    "undeclared": "stated by the AI without saying what it rests on; not checked",
}
NOTE = ("Fixed rules, not AI. This shows what the AI declared about each sentence, not whether it is true. No AI sentence is "
        "verified. What Content Warrior knows is in its records.")
COVER = 0.6          # share of words that must match for a declared claim to speak for a sentence (and the sentence for the claim)
MIN_QUOTE_WORDS = 4  # shorter runs of words are too common to count as a quotation
MAX_UNITS = 200


def _covering(text, claims):
    """The declared claims that speak for this sentence: each mostly contained in it, and together covering most of it."""
    mine = [c for c in claims if rs._overlap(c["text"], text) >= COVER]
    if not mine or rs._overlap(text, " ".join(c["text"] for c in mine)) < COVER:
        return []
    return mine if set().union(*(rs._numbers(c["text"]) for c in mine)) >= rs._numbers(text) else []


def _origin(text, claims, user_norm, flagged):
    n = rs._wnorm(text)
    if len(n.split()) >= MIN_QUOTE_WORDS and any(n.strip(" .!?") in u for u in user_norm):
        return "user_statement"
    if text.rstrip(" \"')").endswith("?"):
        return "question"
    cov = _covering(text, claims)
    if not cov:
        return "undeclared"
    kinds = {c["kind"] for c in cov}
    if flagged or "workspace_fact" in kinds:
        return "model_assertion"
    if "technical" in kinds:
        ran = gr.technical_checks(text) + rs._spoken_checks(text)
        return "computed_value" if ran and all(x["ok"] for x in ran) and any(c.get("computed") for c in cov) else "external_unverified"
    return "assumption" if "assumption" in kinds else "creative_suggestion"


def statements(reply, grounding, user_texts):
    """Every sentence of a reply and its deliverables with exactly one origin, and the counts."""
    con = (grounding or {}).get("contract") or {}
    valid = con.get("status") == "valid"
    claims = (con.get("claims") or []) if valid else []
    flagged = {f["unit"] for f in con.get("flags") or [] if valid and f.get("unit") is not None} \
        | {f["unit"] for f in (grounding or {}).get("flags") or [] if f.get("class") == "factual"}
    user_norm = [rs._wnorm(t) for t in user_texts]
    parts = [("reply", reply or "", flagged)] + \
        [(d["id"], d["text"], set()) for d in (con.get("deliverables") or []) if valid]
    units, counts, total = [], {k: 0 for k in ORIGINS}, 0
    in_reply = {"total": 0, "undeclared": 0}
    for part, text, fl in parts:
        for i, u in enumerate(gr.units(text)):
            total += 1
            o = _origin(u["text"], claims, user_norm, i in fl)
            counts[o] += 1
            if part == "reply":
                in_reply["total"] += 1
                in_reply["undeclared"] += o == "undeclared"
            if len(units) < MAX_UNITS:
                units.append({"part": part, "text": u["text"][:300], "origin": o})
    return {"version": VERSION, "units": units, "total": total, "reply": in_reply, "counts": counts, "claims_declared": len(claims), "labels": ORIGINS,
            "verified": 0, "note": NOTE}


def deliverable_checks(con, gtext, prem):
    """T4: the F2-B free-text check on each deliverable (flags only; it never blocks). Called while the reply is checked."""
    out = []
    for d in (con.get("deliverables") or []) if con.get("status") == "valid" else []:
        r = gr.check_reply(d["text"], gtext, prem)
        out.append({"id": d["id"], "flags": r["flags"], "flag_count": r["flag_count"]})
    return out


def text_flags(led, texts, extra=()):
    """T4 for other AI text (proposal changes, specialist advice): {key: flags}. `extra` is founder material the text may rest on."""
    g = gr.grounding_text(led, {}, extra)
    return {k: gr.check_reply(t, g)["flags"] for k, t in texts.items() if t}


def records_now(store, c, b, p):
    """T3: what the application's records say at this moment. Read from the database only; no reply is an input."""
    r = c.execute("SELECT id, number, status, revision FROM plans WHERE brand_id=? AND project_id=? AND status IN ('draft','approved')"
                  " ORDER BY number DESC", (b, p)).fetchall()
    from .proposals import Bridge
    plans = []
    for x in r:
        ct = Bridge(store).planning._get(c, b, p, x["id"])["content"]
        items = [it for part, sec in (("script", "scenes"), ("storyboard", "cards"), ("shot_list", "shots"), ("schedule", "tasks"))
                 for it in (ct.get(part) or {}).get(sec) or []]
        items += list(((ct.get("treatment") or {}).get("fields") or {}).values())
        plans.append({"id": x["id"], "number": x["number"], "status": x["status"], "revision": x["revision"], "items": len(items),
                      "locked_items": sum(1 for it in items if isinstance(it, dict) and it.get("locked"))})
    return {"plans": plans, "state_of_play": Office(store).compact(b, p),
            "note": "Read from Content Warrior's records now. Where an AI reply says something else, these records are right."}

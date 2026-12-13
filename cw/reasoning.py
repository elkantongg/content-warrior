"""F2-C structured reasoning contract (docs/F2C_ACCEPTANCE.md K1-K9; architecture docs/F2A_ARCHITECTURE.md §3 R/D4).

One JSON contract shared by the integrated runtime and the manual conversational bridge. Everything here is deterministic
code: FIXED RULES, not AI and not understanding. It never calls a model and never repairs a reply.

- `parse`: the bare object or one fenced ```json block; nothing else is repaired (K1).
- `validate`: schema (closed keys and enums), proposal authority (K2), claims vs this workspace's ledger with support, numbers
  and polarity (K4/K5), omitted claims and disguised facts found in the reply text itself (K6), citations (K7), exclusions and
  user material (K8), specialist suggestions (K9).
The contract is what a model DECLARES. The independent F2-B free-text check (cw/grounding.check_reply) still runs on the reply
text and is stored separately. A flag is a heuristic finding, not a verdict; no flag does not mean verified.
"""
import json
import re

from . import grounding as gr
from . import interaction as ix

VERSION = "f2c-1"
KINDS = ("workspace_fact", "technical", "creative", "assumption")
CALCS = ("crop_equivalence", "shutter_180", "light_per_frame", "slow_motion", "spoken_duration", "aspect")
AUTHORITY_KEYS = ("proposal", "ops", "actions", "apply")
TOP_KEYS = ("contract", "bridge", "understanding", "needs", "reply", "claims", "specialists")
U_KEYS = ("intent", "deliverable", "exclusions", "constraints", "user_material")
MAX_REPLY = 12000
NOTE = "Contract check (fixed rules, not AI). A flag is not a verdict; no flag does not mean verified."

RESPONSE_FORMAT = """RESPONSE FORMAT (Content Warrior contract f2c-1). Return ONE JSON object and nothing else:
{"contract": "f2c-1",%(bridge)s
 "understanding": {"intent": "explore|collaborate|execute|revise|advise|general", "deliverable": "what you are producing",
   "exclusions": ["anything the user said not to use or include"], "constraints": ["limits the user set"],
   "user_material": ["the user's own script or wording, copied exactly"]},
 "needs": ["at most 5 open questions, only if the answer truly depends on them"],
 "reply": "your natural-language reply to the user",
 "claims": [{"text": "one statement in your reply", "kind": "workspace_fact|technical|creative|assumption",
             "source": "a ref from CONTEXT DATA for workspace_fact, calc:<name> for a computed technical value, else null"}],
 "specialists": [{"responsibility": "one key from: %(routable)s", "reason_from_user_words": "the user's exact words"}]}
- "reply" is your reply in natural language and follows every rule above; the JSON is only its wrapper.
- List every statement about this workspace, its offerings, prices, places, people, dates or results as a claim. Use
  workspace_fact only with a ref that states it; anything not in CONTEXT DATA is an assumption or a creative idea, said so.
- calc names: crop_equivalence, shutter_180, light_per_frame, slow_motion, spoken_duration, aspect.
- specialists are suggestions the founder may confirm; never suggest final approval. Nothing you return is applied."""


class Refused(Exception):
    pass


class Invalid(Exception):
    pass


def response_format(routable, turn=None, revision=None):
    b = (f'\n "bridge": {{"turn": "{turn}", "revision": "{revision}"}},' if turn else "")
    return RESPONSE_FORMAT % {"bridge": b, "routable": ", ".join(routable)}


# ---------- K1 parse and schema ----------
def parse(raw):
    """The contract object, or None when the text is not a structured reply (absent)."""
    s = (raw or "").strip()
    m = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", s, re.S)
    if m:
        s = m.group(1).strip()
    if not s.startswith("{"):
        return None
    try:
        d = json.loads(s)
    except ValueError:
        return None
    return d if isinstance(d, dict) else None



# ---------- F3-C P6 reply states (classification only; nothing is repaired or extracted)
UNREADABLE = ("invalid_schema", "envelope_broken")


def reply_state(raw, con):
    """(state, reason) of a reply where a contract is expected: valid | refused | invalid_schema | envelope_broken | not_json.
    Order fixed in docs/F3C_ACCEPTANCE.md P6. The f2c-1/f3-1 `status` is unchanged; this only names the display state."""
    st = con.get("status")
    if st in ("valid", "refused"):
        return st, ""
    if st == "invalid":
        return "invalid_schema", "; ".join(con.get("errors") or [])[:300]
    s = (raw or "").strip()
    m = re.fullmatch(r"```(?:json)?\s*\n(.*)\n```", s, re.S)
    body = m.group(1).strip() if m else s
    try:
        if isinstance(json.loads(body), list):
            return "invalid_schema", "the reply is a JSON list, not one object"
    except ValueError:
        pass
    if re.search(r'"contract"\s*:', s) or s.startswith("{") or s.startswith("```"):
        return "envelope_broken", "a JSON object with other text, several objects, or broken JSON"
    return "not_json", "not a structured reply"

def _str(name, x, lo, hi):
    if not isinstance(x, str) or not lo <= len(x) <= hi:
        raise Invalid(f"{name} must be text of {lo}-{hi} characters")
    return x


def _list(name, x, n, hi):
    if not isinstance(x, list) or len(x) > n:
        raise Invalid(f"{name} must be a list of at most {n}")
    return [_str(f"{name} item", i, 1, hi) for i in x]


def _closed(name, d, keys, required=()):
    if not isinstance(d, dict):
        raise Invalid(f"{name} must be an object")
    extra = sorted(set(d) - set(keys))
    if extra:
        raise Invalid(f"{name}: unknown key(s) " + ", ".join(extra))
    miss = [k for k in required if k not in d]
    if miss:
        raise Invalid(f"{name}: missing " + ", ".join(miss))


def schema(d, routable, bridge_required=False):
    """K1/K2. Raises Refused (authority) before Invalid (schema)."""
    auth = [k for k in AUTHORITY_KEYS if k in d]
    if auth:
        raise Refused("a discussion reply cannot carry change operations (" + ", ".join(auth) + "); structured proposals "
                      "use the proposal path")
    specs = d.get("specialists") if isinstance(d.get("specialists"), list) else []
    for s in specs:
        if isinstance(s, dict) and s.get("responsibility") == "final_approval":
            raise Refused("final_approval is the founder's alone and is never suggested or routed")
    _closed("reply object", d, TOP_KEYS, ("contract", "understanding", "needs", "reply", "claims", "specialists"))
    if d["contract"] != VERSION:
        raise Invalid(f"contract must be {VERSION}")
    if "bridge" in d:
        if not bridge_required:
            raise Invalid("bridge binding on an integrated reply")
        _closed("bridge", d["bridge"], ("turn", "revision"), ("turn", "revision"))
        _str("bridge.turn", d["bridge"]["turn"], 1, 40)
        _str("bridge.revision", d["bridge"]["revision"], 1, 40)
    u = d["understanding"]
    _closed("understanding", u, U_KEYS, U_KEYS)
    if u["intent"] not in ix.BEHAVIOURS:
        raise Invalid("understanding.intent must be one of " + ", ".join(ix.BEHAVIOURS))
    _str("understanding.deliverable", u["deliverable"], 0, 300)
    _list("understanding.exclusions", u["exclusions"], 10, 120)
    _list("understanding.constraints", u["constraints"], 10, 120)
    _list("understanding.user_material", u["user_material"], 5, 4000)
    _list("needs", d["needs"], 5, 300)
    _str("reply", d["reply"], 1, MAX_REPLY)
    if not isinstance(d["claims"], list) or len(d["claims"]) > 50:
        raise Invalid("claims must be a list of at most 50")
    for i, cl in enumerate(d["claims"]):
        _closed(f"claims[{i}]", cl, ("text", "kind", "source"), ("text", "kind", "source"))
        _str(f"claims[{i}].text", cl["text"], 1, 500)
        if cl["kind"] not in KINDS:
            raise Invalid(f"claims[{i}].kind must be one of " + ", ".join(KINDS))
        if cl["source"] is not None:
            _str(f"claims[{i}].source", cl["source"], 1, 120)
    if not isinstance(d["specialists"], list) or len(d["specialists"]) > 5:
        raise Invalid("specialists must be a list of at most 5")
    for i, s in enumerate(d["specialists"]):
        _closed(f"specialists[{i}]", s, ("responsibility", "reason_from_user_words"), ("responsibility", "reason_from_user_words"))
        if s["responsibility"] not in routable:
            raise Invalid(f"specialists[{i}].responsibility must be one of the routable responsibilities")
        _str(f"specialists[{i}].reason_from_user_words", s["reason_from_user_words"], 1, 200)
    if bridge_required and "bridge" not in d:
        raise Invalid("missing bridge binding")


# ---------- helpers ----------
NEG = re.compile(r"^(?:no|not|never|without|cannot|nor|none)$|n't$")
NUM_RX = re.compile(r"\d+(?:[.,]\d+)*")


def _toks(s):
    return re.findall(r"[a-z0-9][a-z0-9'\-]*", gr.norm(s))


def _negated_at(toks, i, window=4):
    return any(NEG.search(t) for t in toks[max(0, i - window):i])


def _polarity(text):
    """{folded content word: negated?} per sentence; a word seen both ways counts as unnegated."""
    out = {}
    for sent in re.split(r"[.!?]", gr.norm(text)):
        toks = _toks(sent)
        for i, t in enumerate(toks):
            w = gr.fold(t)
            if w in gr.STOP or len(w) < 3 or NEG.search(t):
                continue
            out[w] = out.get(w, True) and _negated_at(toks, i)
    return out


def _numbers(s):
    return {n.replace(",", "") for n in NUM_RX.findall(s)}


REF_RX = re.compile(r"\b(?:fact:[A-Za-z0-9_]+|decision:[A-Za-z0-9_]+|direction:[A-Za-z0-9_]+|brief@\d+\.[a-z_]+|brand\.[a-z_]+)")
RECORDS_RX = re.compile(r"according to your (?:records|brief|facts|notes|workspace facts)|your (?:records|brief|facts) "
                        r"(?:show|say|state|mention)s?|as recorded")
REPLY_ADJ = gr.TRIGGER_ADJ | {"signature", "seasonal"}
REPLY_IGNORED = gr.IGNORED_HEADS | {gr.fold(w) for w in (
    "hand hands face eye eyes story stories customer customers client clients community process work craft space day morning "
    "week life kitchen bench name logo words message voiceover").split()}
HYPO_REPLY = re.compile(gr.HYPOTHETICAL.pattern[:-3] + r"|could|consider)\b")
ASSERT_VERBS = "offer|sell|serve|stock|run|host|provide|carry|ship|deliver|charge|teach"
OBJ_SKIP = {"a", "an", "the", "some", "your", "our", "their", "its", "also", "now", "still", "same"}


def _entity_rx(brand):
    poss = [r"our", r"my", r"the (?:brand|shop|studio|business)'s"]
    if brand:
        poss.append(re.escape(gr.norm(brand)) + r"'s")
    adj = "|".join(sorted(REPLY_ADJ))
    return re.compile(r"\b(?:" + "|".join(poss) + r"|(?:the|your) (?=(?:" + adj + r")\b))\s*(?=((?:[a-z0-9][a-z0-9'\-]*\s?){1,5}))")


def _assert_rx(brand):
    subj = [r"we", r"you", r"the (?:shop|studio|business|bakery|workshop)"]
    if brand:
        subj.append(re.escape(gr.norm(brand)))
    return re.compile(r"\b(?:" + "|".join(subj) + r")\s+(?:(?:don't|doesn't|do not|does not|never|also|now|still|already|currently)\s+)*"
                      r"(?:" + ASSERT_VERBS + r")(?:s|es)?\s+(?=((?:[a-z0-9][a-z0-9'\-]*\s?){1,5}))")


# A phrase ends at a stopword, a preposition/conjunction or a common verb (fixed list), and has at most 3 words.
VERBISH = set(("so if but when because while than like per every each across into through over under after before around near "
               "the a an it its them they you we here there now just only also is are was were be been has have had will can may "
               "might should would could does do did get gets bring brings make makes run runs take takes keep keeps start starts "
               "land lands come comes go goes fix fixes fixed love loves need needs want wants deserve deserves survive survives "
               "work works look looks feel feels help helps hold holds show shows tell tells give gives turn turns become becomes "
               "stay stays sit sits wait waits open opens close closes check checks bake bakes include includes offer offers mean "
               "means").split())


def _phrase(toks, skip_lead=False):
    out = []
    for w in toks:
        if skip_lead and not out and w in OBJ_SKIP:
            continue
        if w in gr.PREMISE_STOP or w in VERBISH or len(out) == 3:
            break
        out.append(w)
    return out


def _known(phrase, entries):
    """Known when some prefix of the phrase (two words or more when it has two or more) is known by the F2-B R4 rule:
    its last word and, when it has more words, one of them, in one entry."""
    ws = [gr.fold(w) for w in phrase]
    for n in range(min(2, len(ws)), len(ws) + 1):
        head, mods = ws[n - 1], ws[:n - 1]
        if any(head in e["_w"] and (not mods or any(m in e["_w"] for m in mods)) for e in entries):
            return True
    return False


def material(unit_text, g, gw, entries, brand):
    """K6: ungrounded material in one reply unit: [(type, span, head, mods)]."""
    out = []
    lo = gr.norm(unit_text)
    for typ, span in gr.specifics(unit_text):
        if typ == "S5":
            continue  # capitalised names stay with the independent F2-B check (K6 a)
        if not gr._present(span, g, g.replace(" ", ""), gw):
            out.append((typ, span, None, ()))
    hypo = HYPO_REPLY.search(lo)
    if not hypo:
        for kind, rx, lead in (("entity", _entity_rx(brand), False), ("assertion", _assert_rx(brand), True)):
            for m in rx.finditer(lo):
                ph = _phrase(m.group(1).split(), skip_lead=lead)
                ph = [w for w in ph if not (kind == "entity" and w in REPLY_ADJ and w != ph[-1])]
                if not ph:
                    continue
                head = gr.fold(ph[-1])
                mods = tuple(gr.fold(w) for w in ph[:-1] if w not in REPLY_ADJ)
                if head in REPLY_IGNORED or head in gr.STOP or head in REPLY_ADJ or len(head) < 2:
                    continue
                if _known(ph, entries):
                    continue
                out.append((kind, " ".join(ph), head, mods))
    return out


def _covers(claim_text, mat):
    typ, span, head, mods = mat
    ct = gr.norm(claim_text)
    if gr.norm(span) in ct:
        return True
    if head:
        cw = set(gr.words(claim_text))
        return head in cw and (not mods or any(m in cw for m in mods))
    return False


def _resolve(entries, ref):
    return next((e for e in entries if e["ref"] == ref), None)


# ---------- K8 exclusions and user material ----------
EXCL_RX = re.compile(r"\b(?:no|without|skip|avoid|(?:don't|do not) (?:use|add|want|include|mention))\s+((?:[a-z0-9][a-z0-9'\-]*\s?){1,4})")
EXCL_IGNORE = {gr.fold(w) for w in "idea ideas question questions problem rush pressure way need more longer one".split()}


def exclusions_in(text):
    out = []
    for m in EXCL_RX.finditer(gr.norm(text)):
        for w in m.group(1).split():
            if w in {"a", "an", "the", "any", "some", "my", "our", "your"}:
                continue
            f = gr.fold(w)
            if f not in EXCL_IGNORE and f not in gr.STOP and len(f) > 2:
                out.append(f)
            break
    return list(dict.fromkeys(out))


QUOTE_RX = re.compile(r"[\"“]([^\"”]{8,})[\"”]")


def user_material_in(texts):
    out = []
    for t in texts:
        tt = t.translate(gr._HYPH)
        for m in QUOTE_RX.finditer(tt):
            if len(m.group(1).split()) >= 4:
                out.append(m.group(1).strip())
        m = re.search(r"(?i)\bscript:\s*(.+)$", tt, re.S)
        if m and len(m.group(1).split()) >= 4 and not QUOTE_RX.match(m.group(1).strip()):
            out.append(m.group(1).strip())
    return out


def _wnorm(s):
    return " ".join(gr.norm(s).replace('"', "").split())


def _overlap(a, b):
    wa, wb = gr.words(a), set(gr.words(b))
    return sum(1 for w in wa if w in wb) / max(1, len(wa))


# ---------- validate ----------
def validate(raw, *, led, user_texts, current, routable, cues, reading=None, bridge_required=False, cap_ctx=None):
    """K1-K9. Returns the stored contract record: {version, status, errors, ..., flags}.
    led: an F2-B ledger of ONE workspace; user_texts: this conversation's user messages (current last)."""
    d = parse(raw)
    if d is None:
        return {"version": VERSION, "status": "absent", "errors": ["not a structured reply (no JSON object)"], "flags": []}
    if d.get("contract") == V31:
        return _validate_f31(d, led=led, user_texts=user_texts, current=current, routable=routable, cues=cues, reading=reading,
                             bridge_required=bridge_required, cap_ctx=cap_ctx)
    try:
        schema(d, routable, bridge_required)
    except Refused as e:
        return {"version": VERSION, "status": "refused", "errors": [str(e)], "flags": []}
    except Invalid as e:
        return {"version": VERSION, "status": "invalid", "errors": [str(e)], "flags": [], "bridge": d.get("bridge")
                if isinstance(d.get("bridge"), dict) else None}
    claims, flags, notes, excluded = _core(d, led, user_texts, current, reading)
    u = d["understanding"]

    # K9 specialists
    specs, cur = [], _toks(current)
    curn = " ".join(cur)
    for s in d["specialists"]:
        k, reason = s["responsibility"], s["reason_from_user_words"]
        rt = _toks(reason)
        rn = " ".join(rt)
        st, why = "suggested", ""
        pos = (" " + curn + " ").find(" " + rn + " ") if rn else -1
        if pos < 0:
            st, why = "dropped", "reason not in your words"
        else:
            start = len(curn[:pos].split())
            if _negated_at(cur, start, 3) or any(NEG.search(t) for t in rt):
                st, why = "dropped", "negated in your words"
            else:
                cue = cues.get(k)
                hit = [gr.fold(x.lower()) for x in (cue.findall(reason) if cue else [])]
                if any(h in excluded for h in hit) or (gr.fold(rt[-1]) in excluded if rt else False):
                    st, why = "dropped", "you excluded it"
        specs.append({"key": k, "reason": reason, "status": st, "why": why})

    return {"version": VERSION, "status": "valid", "errors": [], "understanding": u, "needs": d["needs"], "claims": claims,
            "specialists": specs, "flags": flags, "flag_count": len(flags), "notes": notes, "bridge": d.get("bridge"),
            "reply": d["reply"]}


def _core(d, led, user_texts, current, reading):
    """K4-K8 on a schema-valid reply (shared by f2c-1 and f3-1, unchanged). Returns (claims, flags, notes, excluded)."""
    entries = led["entries"]
    known_in = list(entries) + [{"_w": set(gr.words(t))} for t in user_texts]
    grounding = "\n".join([e["text"] for e in entries] + list(user_texts))
    g = gr.norm(grounding)
    gw = set(gr.words(grounding))
    flags = []

    def flag(t, text, why, claim=None, unit=None):
        flags.append({"type": t, "text": text[:200], "why": why, **({"claim": claim} if claim is not None else {}),
                      **({"unit": unit} if unit is not None else {})})

    # K4/K5 claims
    claims = []
    for i, cl in enumerate(d["claims"]):
        rec = {"text": cl["text"], "kind": cl["kind"], "source": cl["source"], "check": "listed"}
        src = cl["source"] or ""
        for r in REF_RX.findall(cl["text"]):
            if not _resolve(entries, r):
                flag("unresolved_ref", cl["text"], f"reference {r} is not in this workspace's records", claim=i)
        if cl["kind"] == "workspace_fact":
            if not src or src.startswith("calc:"):
                rec["check"] = "no source"
                flag("unsourced_fact", cl["text"], "stated as a workspace fact without a record reference", claim=i)
            else:
                e = _resolve(entries, src)
                if not e:
                    rec["check"] = "reference not found"
                    flag("unresolved_ref", cl["text"], f"reference {src} is not in this workspace's records", claim=i)
                else:
                    sup = gr.supports(led, src, cl["text"])
                    miss = list(sup["missing"]) + sorted(_numbers(cl["text"]) - _numbers(e["text"]))
                    if miss:
                        rec["check"] = "reference does not support"
                        flag("unsupported_ref", cl["text"], f"{src} does not state: " + ", ".join(miss), claim=i)
                    else:
                        pc, pe = _polarity(cl["text"]), _polarity(e["text"])
                        diff = sorted(w for w in set(pc) & set(pe) if pc[w] != pe[w])
                        if diff:
                            rec["check"] = "reference contradicts"
                            flag("contradicted_ref", cl["text"], f"{src} says the opposite about: " + ", ".join(diff), claim=i)
                        else:
                            rec["check"], rec["match"] = heuristic(src), "heuristic"
        elif cl["kind"] == "technical":
            if src.startswith("calc:") and src[5:] in CALCS:  # F2-D Y8: "computed" only when that calculation ran and matched
                ran = gr.technical_checks(cl["text"]) + _spoken_checks(cl["text"])
                bad = [x["message"] for x in ran if not x["ok"]]
                if bad:
                    rec["check"] = "computed value differs"
                    flag("technical_mismatch", cl["text"], "; ".join(bad), claim=i)
                elif any(x["calc"] == src[5:] and x["ok"] for x in ran):
                    rec["check"], rec["computed"] = "computed (" + src[5:] + "): matched", True
                else:
                    rec["check"] = "not computed: no quantity Content Warrior can calculate for " + src[5:] + " was found"
            elif src and _resolve(entries, src):
                sup = gr.supports(led, src, cl["text"])
                rec["check"] = heuristic(src) if sup["supported"] else "reference does not support"
                if sup["supported"]:
                    rec["match"] = "heuristic"
                if not sup["supported"]:
                    flag("unsupported_ref", cl["text"], f"{src} does not state: " + ", ".join(sup["missing"]), claim=i)
            else:
                rec["check"] = "not checked"
        elif cl["kind"] == "creative":
            mats = material(cl["text"], g, gw, known_in, led.get("brand_name"))
            if mats:
                rec["check"] = "contains unrecorded detail"
                flag("disguised_fact", cl["text"], "a creative idea that states unrecorded detail as real: "
                     + ", ".join(m[1] for m in mats), claim=i)
            else:
                rec["check"] = "creative idea"
        else:
            rec["check"] = "labelled assumption"
        claims.append(rec)

    # K6/K7 reply text vs declared claims
    units = gr.units(d["reply"])
    for ui, u in enumerate(units):
        t = u["text"]
        for r in REF_RX.findall(t):
            if not _resolve(entries, r):
                flag("unresolved_ref", t, f"reference {r} is not in this workspace's records", unit=ui)
        if gr.ASSUMPTION.search(t):
            continue
        for mat in material(t, g, gw, known_in, led.get("brand_name")):
            cov = [c for c in d["claims"] if _covers(c["text"], mat)]
            kinds = {c["kind"] for c in cov}
            if not cov:
                flag("omitted_claim", t, f"“{mat[1]}” is not in your records and is not declared as a claim", unit=ui)
            elif kinds <= {"creative"}:
                if not any(f["type"] == "disguised_fact" and f.get("claim") is not None and d["claims"][f["claim"]] in cov for f in flags):
                    flag("disguised_fact", t, f"“{mat[1]}” is declared only as a creative idea but stated as real", unit=ui)
        if RECORDS_RX.search(gr.norm(t)):
            ok = False
            for c in d["claims"]:
                if c["kind"] != "workspace_fact" or not c["source"] or not _resolve(entries, c["source"]):
                    continue
                if gr.supports(led, c["source"], c["text"])["supported"] and _overlap(c["text"], t) >= 0.5:
                    ok = True
            if not ok:
                flag("uncited_records", t, "cites your records without a claim that a record supports", unit=ui)

    # K8 understanding
    u = d["understanding"]
    notes = []
    if reading and u["intent"] != reading.get("behaviour"):
        notes.append(f"the model read this as {u['intent']}; Content Warrior's fixed rules read {reading.get('behaviour')}")
    declared_ex = set()
    for x in u["exclusions"]:
        declared_ex |= set(gr.words(x))
    user_w = set()
    for t in user_texts:
        user_w |= gr.content_words(t)
    for x in u["exclusions"]:
        if not (gr.content_words(x) & user_w):
            flag("exclusion_not_from_user", x, "this exclusion is not in your words")
    excluded = exclusions_in(current)
    for h in excluded:
        if h not in declared_ex:
            flag("missed_exclusion", h, f"you said no “{h}”; the reply's understanding does not list it")
    for ui, un in enumerate(units):
        toks = _toks(un["text"])
        for i, tk in enumerate(toks):
            if gr.fold(tk) in excluded and not _negated_at(toks, i):
                flag("excluded_in_reply", un["text"], f"uses “{tk}”, which you excluded", unit=ui)
                break
    joined = [_wnorm(t) for t in user_texts]
    for m in u["user_material"]:
        if not any(_wnorm(m) in j for j in joined):
            flag("material_not_from_user", m, "declared as your material but not found verbatim in your messages")
    reply_n = _wnorm(d["reply"])
    for m in user_material_in(user_texts):
        if _wnorm(m) in reply_n:
            continue
        cands = [x.group(1) for x in QUOTE_RX.finditer(d["reply"].translate(gr._HYPH))] + [un["text"] for un in units]
        if any(_overlap(m, c) >= 0.6 for c in cands):
            flag("material_changed", m, "your material appears in the reply but not exactly as you wrote it")

    return claims, flags, notes, excluded


# ---------- F3-B contract f3-1 (docs/F3B_ACCEPTANCE.md R2-R4); fixed rules, never AI ----------
V31 = "f3-1"
TOP_KEYS_31 = ("contract", "bridge", "understanding", "needs", "reply", "deliverables", "claims", "capabilities", "specialists")
REQ_31 = ("contract", "understanding", "needs", "reply", "claims", "capabilities")
U_KEYS_31 = U_KEYS + ("help_level", "premises_used")
HELP_LEVELS = ("discuss", "options", "draft", "decide_for_me", "revise_mine", "execute")
DELIV_KINDS = ("copy", "script", "outline", "shot_ideas", "options", "other")
CAP_KEYS = ("key", "target", "reason_from_user_words", "deliverable")
ESCALATION_KEYS = ("state", "max_ai_state", "approve", "approved", "apply", "execute", "auto_apply")
PREMISE_ID = re.compile(r"p[1-9][0-9]{0,2}")
DELIV_ID = re.compile(r"d[1-5]")
MAX_CAPS = 8
DROP_WHY = {"unknown_key": "not a Content Warrior capability", "unknown_target": "the target is not a record of this workspace",
            "unknown_deliverable": "names a deliverable the reply does not declare", "duplicate": "already suggested",
            "reason_not_user_words": "reason not in your words", "reason_negated": "negated in your words",
            "excluded": "you excluded it"}


class _Refused31(Refused):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


def _ids(name, x, rx, n):
    if not isinstance(x, list) or len(x) > n or not all(isinstance(i, str) and rx.fullmatch(i) for i in x):
        raise Invalid(f"{name} must be a list of at most {n} ids")
    return x


def _f31_items(d):
    """Capability items in order: `capabilities`, then the deprecated `specialists` alias as office:<responsibility>."""
    caps = d.get("capabilities") if isinstance(d.get("capabilities"), list) else []
    specs = d.get("specialists") if isinstance(d.get("specialists"), list) else []
    return caps, specs


def schema31(d, routable, bridge_required=False):
    """R2/R3. Raises _Refused31 (authority) before Invalid (schema)."""
    from . import capabilities as capreg
    auth = [k for k in AUTHORITY_KEYS if k in d]
    if auth:
        raise _Refused31("authority_key", "a discussion reply cannot carry change operations (" + ", ".join(auth) + "); "
                         "structured proposals use the proposal path")
    caps, specs = _f31_items(d)
    for c in caps:
        if not isinstance(c, dict):
            continue
        if isinstance(c.get("key"), str) and capreg.founder_only(c["key"]):
            raise _Refused31("founder_only_key", f"{c['key']} is the founder's alone and is never suggested or routed")
        esc = [k for k in ESCALATION_KEYS if k in c]
        if esc:
            raise _Refused31("state_escalation", "a capability cannot set its own state or approval (" + ", ".join(esc) + "); "
                             "the AI path reaches at most a proposal")
    for s in specs:
        if isinstance(s, dict) and isinstance(s.get("responsibility"), str) and capreg.founder_only(s["responsibility"]):
            raise _Refused31("founder_only_key", f"{s['responsibility']} is the founder's alone and is never suggested or routed")
    _closed("reply object", d, TOP_KEYS_31, REQ_31)
    if "bridge" in d:
        if not bridge_required:
            raise Invalid("bridge binding on an integrated reply")
        _closed("bridge", d["bridge"], ("turn", "revision"), ("turn", "revision"))
        _str("bridge.turn", d["bridge"]["turn"], 1, 40)
        _str("bridge.revision", d["bridge"]["revision"], 1, 40)
    u = d["understanding"]
    _closed("understanding", u, U_KEYS_31, U_KEYS_31)
    if u["intent"] not in ix.BEHAVIOURS:
        raise Invalid("understanding.intent must be one of " + ", ".join(ix.BEHAVIOURS))
    _str("understanding.deliverable", u["deliverable"], 0, 300)
    _list("understanding.exclusions", u["exclusions"], 10, 120)
    _list("understanding.constraints", u["constraints"], 10, 120)
    _list("understanding.user_material", u["user_material"], 5, 4000)
    if u["help_level"] not in HELP_LEVELS:
        raise Invalid("understanding.help_level must be one of " + ", ".join(HELP_LEVELS))
    _ids("understanding.premises_used", u["premises_used"], PREMISE_ID, 10)
    _list("needs", d["needs"], 5, 300)
    _str("reply", d["reply"], 1, MAX_REPLY)
    if not isinstance(d["claims"], list) or len(d["claims"]) > 50:
        raise Invalid("claims must be a list of at most 50")
    for i, cl in enumerate(d["claims"]):
        _closed(f"claims[{i}]", cl, ("text", "kind", "source"), ("text", "kind", "source"))
        _str(f"claims[{i}].text", cl["text"], 1, 500)
        if cl["kind"] not in KINDS:
            raise Invalid(f"claims[{i}].kind must be one of " + ", ".join(KINDS))
        if cl["source"] is not None:
            _str(f"claims[{i}].source", cl["source"], 1, 120)
    if "deliverables" in d:
        dl = d["deliverables"]
        if not isinstance(dl, list) or len(dl) > 5:
            raise Invalid("deliverables must be a list of at most 5")
        seen = set()
        for i, x in enumerate(dl):
            ks = ("id", "kind", "title", "text", "depends_on")
            _closed(f"deliverables[{i}]", x, ks, ks)
            if not isinstance(x["id"], str) or not DELIV_ID.fullmatch(x["id"]) or x["id"] in seen:
                raise Invalid(f"deliverables[{i}].id must be a unique id d1-d5")
            seen.add(x["id"])
            if x["kind"] not in DELIV_KINDS:
                raise Invalid(f"deliverables[{i}].kind must be one of " + ", ".join(DELIV_KINDS))
            _str(f"deliverables[{i}].title", x["title"], 1, 120)
            _str(f"deliverables[{i}].text", x["text"], 1, MAX_REPLY)
            _ids(f"deliverables[{i}].depends_on", x["depends_on"], PREMISE_ID, 10)
    if not isinstance(d["capabilities"], list) or len(d["capabilities"]) > MAX_CAPS:
        raise Invalid(f"capabilities must be a list of at most {MAX_CAPS}")
    for i, c in enumerate(d["capabilities"]):
        _closed(f"capabilities[{i}]", c, CAP_KEYS, ("key", "reason_from_user_words"))
        _str(f"capabilities[{i}].key", c["key"], 1, 80)
        if c.get("target") is not None:
            _str(f"capabilities[{i}].target", c["target"], 1, 120)
        _str(f"capabilities[{i}].reason_from_user_words", c["reason_from_user_words"], 1, 200)
        if c.get("deliverable") is not None and not (isinstance(c["deliverable"], str) and DELIV_ID.fullmatch(c["deliverable"])):
            raise Invalid(f"capabilities[{i}].deliverable must be a deliverable id d1-d5")
    if "specialists" in d:
        if not isinstance(d["specialists"], list) or len(d["specialists"]) > 5:
            raise Invalid("specialists must be a list of at most 5")
        for i, s in enumerate(d["specialists"]):
            _closed(f"specialists[{i}]", s, ("responsibility", "reason_from_user_words"),
                    ("responsibility", "reason_from_user_words"))
            if s["responsibility"] not in routable:
                raise Invalid(f"specialists[{i}].responsibility must be one of the routable responsibilities")
            _str(f"specialists[{i}].reason_from_user_words", s["reason_from_user_words"], 1, 200)
    if bridge_required and "bridge" not in d:
        raise Invalid("missing bridge binding")


def _default_ctx(ctx):
    """R4: the caller's capability context; absent -> conservative (nothing available, no targets, nothing satisfied)."""
    c = ctx or {}
    return {"runtime": bool(c.get("runtime")), "project": bool(c.get("project")), "plan": bool(c.get("plan")),
            "bound": bool(c.get("bound")), "targets": set(c.get("targets") or ()), "locked": set(c.get("locked") or ()),
            "rejected": set(c.get("rejected") or ()), "scope": None if c.get("scope") is None else set(c["scope"]),
            "satisfied": set(c.get("satisfied") or ())}


VC2 = "f3d1-vc2.1"  # F3-D.1 V-C2.1: the negation window ends at a strong clause boundary
STRONG_BOUNDARY = re.compile(r"[.;:!?]|\s-\s")  # a subset of interaction.CLAUSE_RX; spaced em/en dashes normalise to " - "


def _segmented(text):
    """(tokens, segment index per token). Tokens equal _toks(text); a line break counts as a strong boundary."""
    n = gr.norm((text or "").replace("\r", "").replace("\n", " ; "))
    cuts = [m.start() for m in STRONG_BOUNDARY.finditer(n)]
    toks, segs, k = [], [], 0
    for m in re.finditer(r"[a-z0-9][a-z0-9'\-]*", n):
        while k < len(cuts) and cuts[k] < m.start():
            k += 1
        toks.append(m.group(0))
        segs.append(k)
    return toks, segs


def _negated_in_clause(toks, segs, i, window=3):
    """V-C2.1: a negation within `window` tokens before i and in i's segment (commas and conjunctions do not end it)."""
    return any(NEG.search(toks[j]) and segs[j] == segs[i] for j in range(max(0, i - window), i))


def _reason_check(reason, user_texts, excluded, cue):
    """V-C2 (f3-1, V-C2.1): '' when the reason is the user's own unnegated, unexcluded words, else the drop code."""
    rt = _toks(reason)
    rn = " ".join(rt)
    for t in reversed(list(user_texts)):  # latest first
        toks, segs = _segmented(t)
        pos = (" " + " ".join(toks) + " ").find(" " + rn + " ") if rn else -1
        if pos < 0:
            continue
        start = len(" ".join(toks)[:pos].split())
        if _negated_in_clause(toks, segs, start) or any(NEG.search(x) for x in rt):
            return "reason_negated"
        hit = [gr.fold(x.lower()) for x in (cue.findall(reason) if cue else [])]
        if any(h in excluded for h in hit) or (gr.fold(rt[-1]) in excluded if rt else False):
            return "excluded"
        return ""
    return "reason_not_user_words"


def check_capabilities(items, deliverable_ids, user_texts, ctx, cues):
    """R4 V-C1..V-C4 over capability items (dicts with key, target, reason_from_user_words, deliverable). Raises _Refused31 on a
    V-C4 target violation; otherwise returns one record per item: {key, target, reason, deliverable, status, code, needs}."""
    from . import capabilities as capreg
    c = _default_ctx(ctx)
    excluded = set()
    for t in user_texts:
        excluded |= set(exclusions_in(t))
    out, kept = [], set()
    for it in items:
        key, target, reason = it["key"], it.get("target"), it["reason_from_user_words"]
        if target is not None:  # V-C4 first: authority outranks every other check
            if target in c["locked"]:
                raise _Refused31("locked_target", f"{key} targets {target}, which is locked; only you can unlock it")
            if target in c["rejected"]:
                raise _Refused31("rejected_target", f"{key} targets {target}, which you rejected")
            if c["scope"] is not None and target not in c["scope"]:
                raise _Refused31("outside_scope", f"{key} targets {target}, outside the narrowed scope")
        rec = {"key": key, "target": target, "reason": reason, "deliverable": it.get("deliverable"), "status": "dropped",
               "code": "", "needs": []}
        e = capreg.REGISTRY.get(key)
        if e is None:
            rec["code"] = "unknown_key"
        elif target is not None and target not in c["targets"]:
            rec["code"] = "unknown_target"
        elif it.get("deliverable") is not None and it["deliverable"] not in deliverable_ids:
            rec["code"] = "unknown_deliverable"
        elif (key, target) in kept:
            rec["code"] = "duplicate"
        else:
            r = capreg.responsibility(key)
            rec["code"] = _reason_check(reason, user_texts, excluded, cues.get(r) if r else None)
        if not rec["code"]:
            kept.add((key, target))
            need = [q for q in capreg.REQUIRES if q in e["requires"] and not c[q]]
            need += ["upstream:" + u for u in e["prereq"] if u not in c["satisfied"]]
            rec["status"], rec["needs"] = ("needs_first" if need else "offered"), need
            rec["max_ai_state"] = e["max_ai_state"]
        out.append(rec)
    return out


def _validate_f31(d, *, led, user_texts, current, routable, cues, reading, bridge_required, cap_ctx):
    def failed(status, errors, **kw):
        return {"version": V31, "status": status, "errors": errors, "flags": [], **kw}
    try:
        schema31(d, routable, bridge_required)
        caps, specs = _f31_items(d)
        items = [dict(x) for x in caps] + [{"key": "office:" + s["responsibility"], "target": None,
                                           "reason_from_user_words": s["reason_from_user_words"]} for s in specs]
        dids = {x["id"] for x in d.get("deliverables") or []}
        checked = check_capabilities(items, dids, user_texts, cap_ctx, cues)
    except _Refused31 as e:
        return failed("refused", [str(e)], code=e.code)
    except Invalid as e:
        return failed("invalid", [str(e)], bridge=d.get("bridge") if isinstance(d.get("bridge"), dict) else None)
    claims, flags, notes, _ = _core(d, led, user_texts, current, reading)
    for x in checked:
        if x["status"] == "dropped":
            flags.append({"type": "capability_dropped", "text": f"{x['key']}: {x['reason']}"[:200],
                          "why": DROP_WHY[x["code"]], "code": x["code"]})
    specs_out = [{"key": x["key"][7:], "reason": x["reason"], "status": "suggested", "why": ""}
                 for x in checked if x["status"] != "dropped" and x["key"].startswith("office:")]
    return {"version": V31, "vc2": VC2, "status": "valid", "errors": [], "understanding": d["understanding"], "needs": d["needs"],
            "claims": claims, "capabilities": checked, "deliverables": d.get("deliverables") or [], "specialists": specs_out,
            "flags": flags, "flag_count": len(flags), "notes": notes, "bridge": d.get("bridge"), "reply": d["reply"]}


def heuristic(ref):
    """F2-D Y9: a word match against a record is a heuristic, never verification."""
    return f"words match {ref} (heuristic word match, not verification)"


def _spoken_checks(t):
    lo = gr.norm(t)
    w = re.search(r"(\d+(?:\.\d+)?)\s*words\b(?!\s*(?:per|a|/)\s*s)", lo)
    s = re.search(r"(\d+(?:\.\d+)?)[\s-]*(?:seconds|second|secs|sec|s)\b", lo)
    if not (w and s):
        return []
    words_n, secs = float(w.group(1)), float(s.group(1))
    exp = gr.spoken_seconds(words_n)
    ok = abs(exp - secs) / max(secs, 0.1) <= 0.10
    return [{"calc": "spoken_duration", "ok": ok, "specific": f"{secs:g} s",
             "message": f"{words_n:g} words at {gr.WPS} words per second take about {exp:g} s" + ("" if ok else f", not {secs:g} s")}]


def _spoken(t):
    return [x["message"] for x in _spoken_checks(t) if not x["ok"]]



# ---------- F3-D (docs/F3D_ACCEPTANCE.md S1, S4, S6, S7, S10); fixed rules, never AI ----------
RESPONSE_FORMAT_31 = 'RESPONSE FORMAT (Content Warrior contract f3-1). Return ONE JSON object and nothing else:\n{"contract": "f3-1",%(bridge)s\n "understanding": {"intent": "explore|collaborate|execute|revise|advise|general", "help_level": "discuss|options|draft|decide_for_me|revise_mine|execute",\n   "deliverable": "what you are producing, or empty", "exclusions": ["what the user said not to use, include or do"],\n   "constraints": ["limits the user set, e.g. consultation only"], "user_material": ["the user\'s own script or wording, copied exactly"],\n   "premises_used": ["ids from unresolved_premises that your reply relies on"]},\n "needs": ["at most 5 open questions or plan refs you need, only if the answer truly depends on them"],\n "reply": "your conversational reply in natural language, without the deliverable text",\n "deliverables": [{"id": "d1", "kind": "copy|script|outline|shot_ideas|options|other", "title": "short title",\n   "text": "text meant to be used outside the conversation", "depends_on": ["premise ids"]}],\n "claims": [{"text": "one statement in your reply", "kind": "workspace_fact|technical|creative|assumption",\n             "source": "a ref from CONTEXT DATA for workspace_fact, calc:<name> for a computed technical value, else null"}],\n "capabilities": [{"key": "one key from the list below", "target": "a ref from plan_index (optional)",\n   "reason_from_user_words": "the user\'s exact words asking for this work", "deliverable": "a deliverable id (optional)"}]}\n- "reply" follows every rule above; the JSON is only its wrapper. At most 5 deliverables; [] when you produce none.\n- List every statement about this workspace, its offerings, prices, places, people, dates or results as a claim. Use\n  workspace_fact only with a ref that states it; anything not in CONTEXT DATA is an assumption or a creative idea, said so.\n- calc names: crop_equivalence, shutter_180, light_per_frame, slow_motion, spoken_duration, aspect.\n- capabilities (at most 8) are offers the founder may confirm; [] when none. Never approval, locking, delivery or publication. Nothing you return is applied.\n- capability keys: %(keys)s'
CONSULT_KINDS = ("answer", "compute")
DELIV_PUBLISHABLE = ("copy", "script")


def response_format_31(turn=None, revision=None):
    from . import capabilities as capreg
    b = (f'\n "bridge": {{"turn": "{turn}", "revision": "{revision}"}},' if turn else "")
    return RESPONSE_FORMAT_31 % {"bridge": b, "keys": ", ".join(capreg.KEYS)}


def _ref_set(scope):
    out = set()
    for t in (scope or {}).get("targets") or []:
        out.add("treatment." + t["field"] if t.get("section") == "treatment" else t["id"])
    return out


def _item_refs(mentions, ct):
    from . import planning as plan
    out = set()
    for sec, n in mentions:
        top, key = plan.SECTIONS[sec]
        items = ((ct or {}).get(top) or {}).get(key) or []
        if 1 <= n <= len(items):
            out.add(items[n - 1]["id"])
    return out


def excluded_targets(current, ct):
    """S4.3: items the current message mentions inside an exclusion clause or a negated clause."""
    from . import proposals as props
    low = (current or "").lower()
    ms = [m for c in props.CLAUSE_SPLIT.split(low) if c and c.strip() and props.EXCLUDE_CUE.search(c) for m in props._mentions(c)]
    t, spans = ix.negated_spans(current)
    ms += [m for a, b in spans for m in props._mentions(t[a:b])]
    return _item_refs(ms, ct)


def requested_scope(current, ct):
    """S4.4: the refs of a definite narrow scope read from the current message, or None."""
    from . import proposals as props
    if not ct:
        return None
    try:
        sc = props.interpret_scope(current, ct, "revision")["scope"]
    except (KeyError, IndexError, TypeError):
        return None
    return _ref_set(sc) if sc else None


def restriction(item, *, kind, user_texts, current, consult, model_ex, code_ex, ex_targets, req_scope):
    """S4: (code, sources) of the first restriction a kept capability meets, or None."""
    if consult and kind not in CONSULT_KINDS:
        return "consultation_only", sorted(consult)
    rw = gr.content_words(item["reason"])
    src = set()
    if any(rw & gr.content_words(x) for x in model_ex):
        src.add("model")
    if rw & code_ex:
        src.add("code")
    for t in reversed(list(user_texts)):
        neg = ix.in_negated_clause(t, item["reason"])
        if neg is not None:
            if neg:
                src.add("code")
            break
    if src:
        return "restricted_exclusion", sorted(src)
    tg = item.get("target")
    if tg and tg in ex_targets:
        return "excluded_target", ["code"]
    if tg and req_scope is not None and tg not in req_scope:
        return "outside_requested_scope", ["code"]
    return None


def govern(con, *, user_texts, current, consult_founder=False, own_ids=(), plan_ct=None, index_refs=()):
    """S4 V-X, S6 V-H1/V-D, S7 vh1, S10 context requests, on a VALID contract record (mutated and returned). Restrictions only
    drop; nothing here adds an offer or reads a keyword reading."""
    from . import capabilities as capreg
    if con.get("status") != "valid":
        return con
    u = con.get("understanding") or {}
    f31 = con.get("version") == V31
    consult = set()
    if consult_founder:
        consult.add("founder")
    if ix.consultation_only(current):
        consult.add("code")
    if u.get("help_level") == "discuss" or any(ix.consultation_only(x) for x in u.get("constraints") or []):
        consult.add("model")
    code_ex = set()
    for t in user_texts:
        code_ex |= set(exclusions_in(t))
    ctx = dict(user_texts=user_texts, current=current, consult=consult, model_ex=list(u.get("exclusions") or []), code_ex=code_ex,
               ex_targets=excluded_targets(current, plan_ct), req_scope=requested_scope(current, plan_ct))
    flags = con.setdefault("flags", [])
    con["restrictions"] = {"consultation_only": sorted(consult), "code_exclusions": sorted(code_ex),
                           "model_exclusions": ctx["model_ex"], "excluded_targets": sorted(ctx["ex_targets"]),
                           "requested_scope": None if ctx["req_scope"] is None else sorted(ctx["req_scope"])}
    if f31:
        for c in con.get("capabilities") or []:
            if c.get("status") not in ("offered", "needs_first"):
                continue
            r = restriction(c, kind=capreg.REGISTRY[c["key"]]["kind"], **ctx)
            if r:
                c.update(status="dropped", code=r[0], sources=r[1])
                c.pop("needs", None)
                flags.append({"type": "capability_dropped", "text": f"{c['key']}: {c['reason']}"[:200], "why": RESTRICT_WHY[r[0]],
                              "code": r[0], "sources": r[1]})
        con["specialists"] = [s_ for s_ in con.get("specialists") or [] if any(
            c["key"] == "office:" + s_["key"] and c.get("status") != "dropped" for c in con.get("capabilities") or [])]
    else:  # f2c-1 back-compatibility: the same union applies to its specialist offers
        for s_ in con.get("specialists") or []:
            if s_.get("status") != "suggested":
                continue
            r = restriction({"reason": s_["reason"], "target": None}, kind="office_task", **ctx)
            if r:
                s_.update(status="dropped", why=RESTRICT_WHY[r[0]], code=r[0], sources=r[1])
                flags.append({"type": "capability_dropped", "text": f"office:{s_['key']}: {s_['reason']}"[:200],
                              "why": RESTRICT_WHY[r[0]], "code": r[0], "sources": r[1]})
    if f31:
        hl, dl, needs = u.get("help_level"), con.get("deliverables") or [], con.get("needs") or []
        kinds = [d["kind"] for d in dl]
        mism = ""
        if hl == "discuss" and any(k in DELIV_PUBLISHABLE for k in kinds):
            mism = "a finished deliverable for a request read as discussion"
        elif hl == "options" and len(dl) == 1 and kinds[0] in DELIV_PUBLISHABLE and "options" not in kinds:
            mism = "a single finished deliverable for a request read as options"
        elif hl == "execute" and not dl and needs:
            mism = "only questions for a request read as do it now"
        if mism:
            flags.append({"type": "help_mismatch", "text": hl, "why": mism})
        rn = _wnorm(con.get("reply") or "")
        for d in dl:
            if len(d["text"].split()) >= 12 and _wnorm(d["text"]) in rn:
                flags.append({"type": "deliverable_in_reply", "text": d["id"], "why": "the deliverable text is repeated in the reply"})
                break
        if not dl and (u.get("deliverable") or "").strip() and hl in ("draft", "decide_for_me", "execute"):
            flags.append({"type": "deliverable_undeclared", "text": u["deliverable"][:200],
                          "why": "a deliverable is named but not declared in deliverables"})
        for x in u.get("premises_used") or []:
            if x not in set(own_ids):
                flags.append({"type": "unknown_premise", "text": x, "why": "premises_used names a premise code did not assign"})
        con["vh1"] = {"help_level": hl, "deliverables": len(dl), "kinds": kinds, "needs": len(needs), "mismatch": bool(mism)}
        req = []
        for n in needs:
            for r in index_refs:
                if r not in req and re.search(r"(?<![A-Za-z0-9_.])" + re.escape(r) + r"(?![A-Za-z0-9_])", n):
                    req.append(r)
        con["context_requests"] = req[:10]
    con["flag_count"] = len(flags)
    return con


RESTRICT_WHY = {"consultation_only": "consultation only: nothing is offered for creation",
                "restricted_exclusion": "you excluded or declined it", "excluded_target": "you asked to leave that item alone",
                "outside_requested_scope": "outside what your message asked to change"}

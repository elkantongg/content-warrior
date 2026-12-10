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
def validate(raw, *, led, user_texts, current, routable, cues, reading=None, bridge_required=False):
    """K1-K9. Returns the stored contract record: {version, status, errors, ..., flags}.
    led: an F2-B ledger of ONE workspace; user_texts: this conversation's user messages (current last)."""
    d = parse(raw)
    if d is None:
        return {"version": VERSION, "status": "absent", "errors": ["not a structured reply (no JSON object)"], "flags": []}
    try:
        schema(d, routable, bridge_required)
    except Refused as e:
        return {"version": VERSION, "status": "refused", "errors": [str(e)], "flags": []}
    except Invalid as e:
        return {"version": VERSION, "status": "invalid", "errors": [str(e)], "flags": [], "bridge": d.get("bridge")
                if isinstance(d.get("bridge"), dict) else None}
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

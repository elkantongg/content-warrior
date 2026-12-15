"""F3-I runtime eligibility (docs/F3I_ACCEPTANCE.md E1-E10). Fixed rules, never AI.

Answers one question: may THIS configured runtime be sent THIS kind of work for THIS workspace? It is asked by each caller
before anything is stored or reserved, and again inside `Runtime.complete` right before sending.

Qualification is a recorded decision (`runtime_records.json`, changed only by a reviewed commit), never something the app
works out: a connection, valid JSON, a valid contract or a passing test changes nothing here. No record means unqualified.
"""
import functools
import hashlib
import inspect
import json
from pathlib import Path
from urllib.parse import urlsplit

RECORDS_PATH = Path(__file__).with_name("runtime_records.json")
EXPLORATORY = ("conversation", "retry", "more_context")
QUALITY_CRITICAL = ("proposal", "specialist_run")
ROUTES = EXPLORATORY + QUALITY_CRITICAL
DECISIONS = ("public_screening_rejected", "development_only", "independently_qualified")
COSTS = ("none", "free_tier", "metered")
ALL_FICTIONAL = "all_fictional"
LOOPBACK = ("127.0.0.1", "localhost", "::1")
STATE_TEXT = {
    "unconfigured": "no AI runtime is authorised",
    "unavailable": "the runtime is not available",
    "configured_unqualified": "configured, not qualified",
    "public_screening_rejected": "rejected by independent review",
    "development_only": "development only, not qualified",
    "independently_qualified": "independently qualified for the listed work",
}
NOTE = ("Fixed rules and recorded decisions, not AI. A connection, a valid reply or a passing test is not a qualification. "
        "Nothing is ever switched to another runtime.")
# What an answer depends on. Key names, data and workspace lists do not change the model's behaviour and are left out.
BEHAVIOUR_KEYS = ("provider", "base_url", "model", "max_output_tokens", "reasoning_effort", "max_context_kib", "timeout_s",
                  "structured_reply")


def _rec_error(r):
    if not isinstance(r, dict) or r.get("decision") not in DECISIONS:
        return "unknown decision"
    for k in ("id", "model", "decided", "evidence", "decided_by"):
        if not isinstance(r.get(k), str) or not r[k].strip():
            return f"{k} is missing"
    extra = {"config_fingerprint", "scope"} if r["decision"] == "independently_qualified" else set()
    if set(r) != {"id", "model", "decision", "decided", "evidence", "decided_by"} | extra:
        return "unexpected or missing keys"
    if extra:
        sc = r["scope"]
        if r["decided_by"] != "independent_review":
            return "a qualification must be decided by independent review"
        if not isinstance(r["config_fingerprint"], str) or len(r["config_fingerprint"]) != 64:
            return "config_fingerprint must be a SHA-256"
        if not isinstance(sc, list) or not sc or not all(isinstance(x, str) and x in ROUTES for x in sc):
            return "scope must list routes"
    return None


def load_records(path=RECORDS_PATH):
    """(records, problem). Any fault refuses every integrated call (E4): a rejection must not be lost to a damaged file."""
    try:
        d = json.loads(Path(path).read_text())
        recs = d["records"]
        if not isinstance(recs, list):
            raise ValueError("records must be a list")
        for r in recs:
            err = _rec_error(r)
            if err:
                raise ValueError(f"{r.get('id') if isinstance(r, dict) else '?'}: {err}")
        if len({r["id"] for r in recs}) != len(recs):
            raise ValueError("record ids repeat")
        return recs, None
    except (OSError, ValueError, KeyError, TypeError) as e:
        return [], f"the runtime records could not be read ({e}); no integrated request is allowed"


def norm_model(name):
    """Lower case, without a registry or namespace prefix and without the default `:latest` tag."""
    n = name.strip().lower().rsplit("/", 1)[-1]
    return n[:-7] if n.endswith(":latest") else n


def same_model(name, recorded):
    """The recorded name, or a variant tag of it (`7b` → `7b-instruct-q4_K_M`). A renamed copy is not recognised: it then has no
    record, so it is unqualified by default."""
    a, b = norm_model(name), norm_model(recorded)
    return a == b or (":" in b and a.startswith(b + "-"))


def leaves_computer(cfg):
    """True when a request goes beyond this Mac. Ollama serves cloud-backed tags (`…-cloud`, `…:cloud`) from its local address."""
    return urlsplit(cfg["base_url"]).hostname not in LOOPBACK or norm_model(cfg["model"]).endswith(("-cloud", ":cloud"))


@functools.lru_cache(maxsize=1)
def prompt_digest():
    """SHA-256 of every instruction text and format the app sends, so a changed prompt lapses a qualification."""
    from . import capabilities, conversations, interaction as ix, proposals as props, reasoning as rs, runs
    parts = [ix.F3_RULES, *(ix.system_rules(b) for b in ix.BEHAVIOURS), rs.RESPONSE_FORMAT, rs.RESPONSE_FORMAT_31, rs.VERSION, rs.V31,
             conversations.PROPOSE_RULES, runs.ADVICE_RULES, props.SCHEMA_TEXT, inspect.getsource(props.package_text),
             inspect.getsource(props.v2_rules), *capabilities.KEYS]
    return hashlib.sha256("\x00".join(parts).encode()).hexdigest()


def fingerprint(cfg):
    from . import runtime as rt
    body = {k: cfg.get(k) for k in BEHAVIOUR_KEYS}
    body.update(adapter=rt.ADAPTER_VERSION, temperature=rt.TEMPERATURE, default_max_output_tokens=rt.MAX_OUTPUT_TOKENS,
                prompts=prompt_digest())
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def qualification(cfg, records):
    """(state, record) from the records alone. A rejection wins over every other record; a qualified record needs the exact model
    and configuration, otherwise it has lapsed and the runtime is unqualified."""
    if cfg["provider"] == "test_fixture":
        return "development_only", None
    mine = [r for r in records if same_model(cfg["model"], r["model"])]
    for r in mine:
        if r["decision"] == "public_screening_rejected":
            return r["decision"], r
    for r in mine:
        if r["decision"] == "independently_qualified" and r["model"] == cfg["model"] and r["config_fingerprint"] == fingerprint(cfg):
            return r["decision"], r
    for r in mine:
        if r["decision"] == "development_only":
            return r["decision"], r
    return "configured_unqualified", None


def decide(cfg, records, problem, route, brand=None, missing=None):
    """{allowed, code, reason}. `missing`: why the runtime cannot be reached at all (for example no key), known without calling it."""
    if route not in ROUTES:
        raise ValueError(f"unknown route {route}")

    def no(code, reason):
        return {"allowed": False, "code": code, "reason": reason + "; nothing was sent"}
    if not cfg:
        return no("unconfigured", "no AI runtime is authorised")
    if problem:
        return no("records_unreadable", problem)
    state, rec = qualification(cfg, records)
    ok = {"allowed": True, "code": state, "reason": STATE_TEXT[state]}
    if cfg["provider"] == "test_fixture":
        return ok
    if state == "public_screening_rejected":
        return no(state, f"{cfg['model']} was rejected by independent review ({rec['evidence']})")
    if missing:
        return no("unavailable", missing)
    if cfg.get("cost") == "metered":
        return no("cost_not_approved", "this runtime is declared as metered, and Content Warrior has no spend control; paid use needs a "
                  "separate founder decision")
    spaces = cfg.get("workspaces")
    if leaves_computer(cfg):
        if cfg.get("cost") in (None, "none"):
            return no("cost_not_declared", 'this runtime is not on this computer and runtime.json does not declare its "cost"')
        if cfg["data"] == "local":
            return no("transfer_not_approved", "this model runs outside this computer, but runtime.json declares its data as local")
        if spaces != ALL_FICTIONAL and (not isinstance(spaces, (list, tuple)) or brand is None or brand not in spaces):
            return no("transfer_not_approved", "sending this workspace's content outside this computer is not approved (list its id under "
                      '"workspaces" in runtime.json)')
    if route in QUALITY_CRITICAL:
        if state == "independently_qualified":
            return ok if route in rec["scope"] else no("not_qualified", f"{cfg['model']} is not qualified for this kind of work")
        if not (state == "development_only" and spaces == ALL_FICTIONAL):
            return no("not_qualified", f"{cfg['model']} is {STATE_TEXT[state]}, and work that changes the project needs an independently "
                      "qualified runtime. The manual bridge is the reference route")
    return ok


def view(cfg, records, problem, brand=None, missing=None, last=None):
    """What the interface shows: one summary state, the facts behind it, and what each route may do."""
    if not cfg:
        state, rec, fp = "unconfigured", None, None
    else:
        state, rec = qualification(cfg, records)
        fp = None if cfg["provider"] == "test_fixture" else fingerprint(cfg)
    qual = state
    avail = {"state": "unavailable", "detail": missing} if missing else (last or {"state": "not_checked", "detail": ""})
    if cfg and state != "public_screening_rejected" and avail["state"] == "unavailable":
        state = "unavailable"
    return {"state": state, "text": STATE_TEXT[state], "qualification": qual, "qualification_text": STATE_TEXT[qual],
            "availability": avail, "record": rec, "config_fingerprint": fp,
            "routes": {r: decide(cfg, records, problem, r, brand, missing) for r in ROUTES}, "note": NOTE}

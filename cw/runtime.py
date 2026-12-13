"""W1f: provider-independent conversational runtime, behind the founder authorisation gate.

docs/RUNTIME_CONTRACT.md §0b and §9. Nothing here calls any model unless the founder has written
`<data dir>/runtime.json` with `"authorised_by_founder": true` (and, for a hosted provider, put the key in
the environment variable the config names). The app never creates accounts, never reads other tools'
credentials and never scrapes consumer chat apps.

One adapter shape covers every option found in the §9 review: an OpenAI-compatible
`POST {base_url}/chat/completions` (Ollama local, Groq, Gemini's OpenAI endpoint, GitHub Models).

The TEST FIXTURE adapter exists only for automated tests. It is enabled by the environment variable
`CW_TEST_FIXTURE_RUNTIME=1`, is labelled `test_fixture` everywhere, and its replies are canned text or
test-supplied text. It is never AI and never evidence of AI capability.
"""
import hashlib
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit

TIMEOUT_S = 60
MAX_EVAL_TIMEOUT_S = 120  # W1f-E Part 4: cap for the evaluation-only `timeout_s`
MAX_OUTPUT_TOKENS = 1200
RETRIES = 0
DAILY_CAP = 50
DATA_MODES = ("local", "fictional_only", "authorised_client_data")
LOCAL_HOSTS = ("127.0.0.1", "localhost", "[::1]")
MAX_OUTPUT_CAP = 4096
USER_AGENT = "content-warrior/w1f-b"
REASONING = ("low", "medium", "high")
KEYCHAIN_TOOL = "/usr/bin/security"  # macOS built-in; no install
FIXTURE_FAIL, FIXTURE_UNAVAILABLE = "__CW_FIXTURE_FAIL__", "__CW_FIXTURE_UNAVAILABLE__"  # F3-E.1 R8 (tests only)
FIXTURE_LABEL = "TEST FIXTURE — not AI. Canned text used only by automated tests."


class RuntimeUnavailable(Exception):
    """No authorised runtime: nothing was sent anywhere."""


class RuntimeFailed(Exception):
    """The authorised runtime was called and failed (stored as a failed reply)."""


def _limits(cfg=None):
    cfg = cfg or {}
    return {"timeout_s": cfg.get("timeout_s") or TIMEOUT_S, "max_output_tokens": cfg.get("max_output_tokens") or MAX_OUTPUT_TOKENS,
            "retries": RETRIES, "daily_request_cap": DAILY_CAP,
            "max_context_kib": cfg.get("max_context_kib") or 32}


def _keychain(service):
    """Read a key from the macOS login keychain (founder stores it with `security add-generic-password`). The value
    is returned to the caller only; it is never logged, stored or put in an error message."""
    try:
        r = subprocess.run([KEYCHAIN_TOOL, "find-generic-password", "-s", service, "-w"], capture_output=True,
                           text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def _provider_message(e):
    """A short, key-free description of a provider error body (e.g. 'model decommissioned')."""
    try:
        raw = e.read(16 * 1024) or b""
    except Exception:
        return ""
    try:
        d = json.loads(raw or b"{}")
        if isinstance(d, list) and d and isinstance(d[0], dict):  # W1f-E: some OpenAI-compatible endpoints wrap it in a list
            d = d[0]
        m = d.get("error", {}).get("message") if isinstance(d.get("error"), dict) else d.get("error")
    except Exception:
        m = raw.decode("utf-8", "replace")  # e.g. an edge proxy's plain "error code: 1010"
    return re.sub(r"\s+", " ", str(m)).strip()[:200] if m else ""


class Runtime:
    """Loaded once at startup. `status()` is what the UI and /api/session disclose."""

    def __init__(self, data_dir=None, env=None):
        env = os.environ if env is None else env
        self.lock = threading.Lock()
        self.config, self.problem = None, None
        # W1f-C (C10): opt-in, evaluation-only record of the exact HTTP bodies sent (never the key, which is a header).
        # Honoured only for a fictional-data config, so real workspace data is never written to it.
        self.payload_log = env.get("CW_EVAL_PAYLOAD_LOG") or None
        if env.get("CW_TEST_FIXTURE_RUNTIME") == "1":
            self.config = {"provider": "test_fixture", "model": "fixture", "data": "fictional_only",
                           "structured_reply": env.get("CW_TEST_FIXTURE_STRUCTURED") == "1"}  # F2-C K3 (tests only)
            self.replies_path = env.get("CW_TEST_FIXTURE_REPLIES")
            self.log_path = env.get("CW_TEST_FIXTURE_LOG")
            return
        if data_dir is None:
            return
        path = os.path.join(str(data_dir), "runtime.json")
        if not os.path.exists(path):
            return
        try:
            with open(path) as f:
                cfg = json.load(f)
            self.config = validate_config(cfg, env)
        except (OSError, ValueError) as e:
            self.problem = f"runtime.json was not used: {e}"

    @property
    def fixture(self):
        return bool(self.config) and self.config["provider"] == "test_fixture"

    @property
    def max_context(self):
        return ((self.config or {}).get("max_context_kib") or 32) * 1024

    def status(self):
        lim = _limits(self.config)
        if not self.config:
            return {"mode": "not_configured", "integrated": False, "model_connected": False,
                    "label": "No AI runtime authorised",
                    "detail": "No model is connected. The founder has not authorised a runtime or data transfer "
                              "(docs/RUNTIME_CONTRACT.md §9). Messages are stored but not sent anywhere. The manual "
                              "bridge on project pages still works.",
                    "problem": self.problem, "limits": lim,
                    "cost": "Nothing is sent, so nothing is charged.", "data": "Nothing leaves this computer."}
        c = self.config
        if self.fixture:
            return {"mode": "test_fixture", "integrated": True, "model_connected": False, "provider": "test_fixture",
                    "model": "fixture", "label": "Test fixture runtime", "detail": FIXTURE_LABEL, "limits": lim,
                    "cost": "None (no model).", "data": "Nothing leaves this computer."}
        local = urlsplit(c["base_url"]).hostname in ("127.0.0.1", "localhost", "::1")
        return {"mode": "integrated", "integrated": True, "model_connected": True, "provider": c["provider"],
                "model": c["model"], "label": f"{c['provider']} · {c['model']} (authorised by the founder)",
                "detail": ("Local model on this Mac; nothing leaves this computer." if local else
                           f"Hosted provider at {urlsplit(c['base_url']).hostname}. Its own terms, quotas, retention and "
                           "review policies apply."),
                "data": {"local": "Local only.", "fictional_only": "Fictional or non-confidential data only.",
                         "authorised_client_data": "Client data authorised by the founder for this provider."}[c["data"]],
                "cost": "Not metered by Content Warrior. Free tiers return 'rate limited' rather than charge; check the "
                        "provider's own usage page.", "limits": lim}

    def label(self):
        s = self.status()
        return {"provider": s.get("provider"), "model": s.get("model"), "mode": s["mode"]}

    # ----- calling
    def complete(self, messages):
        """messages: [{role: system|user|assistant, content}]. Returns {text, usage, wall_s}."""
        if not self.config:
            raise RuntimeUnavailable("no AI runtime is authorised; nothing was sent")
        if self.fixture:
            return self._fixture(messages)
        c = self.config
        req_body = {"model": c["model"], "messages": messages, "max_tokens": c.get("max_output_tokens") or MAX_OUTPUT_TOKENS,
                    "temperature": 0.7, "stream": False}
        if c.get("reasoning_effort"):
            req_body["reasoning_effort"] = c["reasoning_effort"]
        body = json.dumps(req_body).encode()
        if self.payload_log and c.get("data") == "fictional_only":
            with self.lock, open(self.payload_log, "a") as f:
                f.write(json.dumps({"messages_sha256": hashlib.sha256(json.dumps(messages, ensure_ascii=False).encode()).hexdigest(),
                                    "body": body.decode()}) + "\n")
        # W1f-B finding: Groq's edge (Cloudflare error 1010) refuses Python's default "Python-urllib" User-Agent with 403.
        headers = {"Content-Type": "application/json", "User-Agent": USER_AGENT}
        key = ""
        if c.get("key_env"):
            key = os.environ.get(c["key_env"], "")
            if not key and not c.get("key_keychain"):
                raise RuntimeUnavailable(f"the environment variable {c['key_env']} is not set; nothing was sent")
        if not key and c.get("key_keychain"):
            key = _keychain(c["key_keychain"])
            if not key:
                raise RuntimeUnavailable(f"no key found in the macOS keychain item '{c['key_keychain']}'; nothing was sent")
        if key:
            headers["Authorization"] = "Bearer " + key
        req = urllib.request.Request(c["base_url"].rstrip("/") + "/chat/completions", data=body, headers=headers,
                                     method="POST")
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=c.get("timeout_s") or TIMEOUT_S) as r:
                out = json.loads(r.read(2 * 1024 * 1024))
                # F2-E T9: the provider's quota headers, recorded only (names x-ratelimit-*, ≤ 8, values ≤ 64 chars)
                quota = dict(list({k.lower(): str(x)[:64] for k, x in r.headers.items()
                                   if k.lower().startswith("x-ratelimit-")}.items())[:8])
        except urllib.error.HTTPError as e:
            try:
                msg = self._clean(_http_error(e), key)
            finally:
                e.close()  # W2-B B17: an HTTPError holds the response and its socket until closed
            raise RuntimeFailed(msg)
        except (TimeoutError, OSError) as e:
            if "timed out" in str(e).lower() or isinstance(e, TimeoutError) or \
                    isinstance(getattr(e, "reason", None), TimeoutError):
                raise RuntimeFailed(f"no reply within {c.get('timeout_s') or TIMEOUT_S} s (timeout); nothing was retried")
            raise RuntimeFailed(f"the runtime could not be reached ({type(e).__name__}); nothing was retried")
        except ValueError:
            raise RuntimeFailed("the runtime returned a malformed response (not JSON)")
        try:
            choice = out["choices"][0]
            text = choice["message"]["content"]
            assert isinstance(text, str) and text.strip()
        except (KeyError, IndexError, TypeError, AssertionError):
            fr = out.get("choices", [{}])[0].get("finish_reason") if isinstance(out, dict) and out.get("choices") else None
            raise RuntimeFailed("the model used its output limit before giving an answer (finish_reason=length)"
                                if fr == "length" else "the runtime returned no text")
        u = out.get("usage") or {}
        details = u.get("completion_tokens_details") if isinstance(u.get("completion_tokens_details"), dict) else {}
        # finish_reason and reasoning_tokens are recorded only (W1f-C final evaluation): "length" means the visible
        # answer was cut at max_output_tokens.
        return {"text": text[:20000], "wall_s": round(time.time() - t0, 2),
                "usage": {"tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens"),
                          "reasoning_tokens": details.get("reasoning_tokens"), "finish_reason": choice.get("finish_reason"),
                          "total_tokens": u.get("total_tokens"),  # W1f-E: budget counting (may include thinking tokens)
                          **({"quota": quota} if quota else {})}}

    @staticmethod
    def _clean(msg, key):
        return msg.replace(key, "[key]") if key else msg

    def _fixture(self, messages):
        with self.lock:
            reply = None
            if self.replies_path and os.path.exists(self.replies_path):
                with open(self.replies_path) as f:
                    queue = json.load(f)
                if queue:
                    reply = queue.pop(0)
                    with open(self.replies_path, "w") as f:
                        json.dump(queue, f)
            if self.log_path and reply != FIXTURE_UNAVAILABLE:  # an unavailable runtime receives nothing
                with open(self.log_path, "a") as f:
                    f.write(json.dumps(messages) + "\n")
        last = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if reply == FIXTURE_UNAVAILABLE:  # F3-E.1 R8 (fixture mode only): nothing was sent
            raise RuntimeUnavailable("test fixture: runtime unavailable (not AI); nothing was sent")
        if reply == FIXTURE_FAIL:  # F3-E.1 R8: an attempted call that failed in transport
            raise RuntimeFailed("test fixture: transport failure (not AI); nothing was retried")
        if reply is None:
            reply = (f"[{FIXTURE_LABEL}] Received your message ({len(last)} characters). "
                     'This text contains JSON on purpose: {"ops": [{"op": "remove"}]}')
        m = re.search(r"Request id: (rq_[0-9a-f]{16})", "\n".join(x["content"] for x in messages))
        reply = reply.replace("{request_id}", m.group(1) if m else "")
        return {"text": reply, "wall_s": 0.0, "usage": {"tokens_in": None, "tokens_out": None}}


def _http_error(e):
    detail = _provider_message(e)
    tail = f": {detail}" if detail else ""
    if e.code == 429:
        ra = e.headers.get("retry-after") if e.headers else None
        return "rate limited by the provider (429, free-tier quota)" + (f"; retry after {ra} s" if ra else "") + \
            ". Nothing is charged; nothing was retried"
    if e.code == 402:  # W1f-E: e.g. a negative balance on a free tier; the app never pays
        return f"the provider asks for payment (402){tail}. Nothing is charged by the app; nothing was retried"
    if e.code == 401:
        return "the provider refused the key (401). Check the key and its permissions"
    if e.code == 403:
        return f"the provider refused the request (403){tail}"
    if e.code == 413:
        return "the request is larger than the provider allows (413). Use fewer messages or sections"
    if e.code in (500, 502, 503, 504):
        return f"the provider is unavailable ({e.code}); nothing was retried"
    return f"provider error {e.code}{tail}"


def validate_config(cfg, env):
    if not isinstance(cfg, dict):
        raise ValueError("it must be a JSON object")
    allowed = {"provider", "base_url", "model", "key_env", "key_keychain", "authorised_by_founder", "data",
               "max_output_tokens", "reasoning_effort", "max_context_kib", "timeout_s", "structured_reply"}
    extra = set(cfg) - allowed
    if extra:
        raise ValueError("unknown keys " + ", ".join(sorted(extra)))
    if cfg.get("authorised_by_founder") is not True:
        raise ValueError('"authorised_by_founder": true is required')
    for k in ("provider", "base_url", "model"):
        if not isinstance(cfg.get(k), str) or not cfg[k].strip() or len(cfg[k]) > 200:
            raise ValueError(f"{k} is required")
    if cfg["provider"] == "test_fixture":
        raise ValueError("test_fixture is reserved for automated tests")
    u = urlsplit(cfg["base_url"])
    local = u.hostname in ("127.0.0.1", "localhost", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise ValueError("base_url must be https (http is allowed only for this computer)")
    data = cfg.get("data", "local" if local else "fictional_only")
    if data not in DATA_MODES or (data == "local" and not local):
        raise ValueError("data must be local (local runtime only), fictional_only or authorised_client_data")
    key_env = cfg.get("key_env")
    if key_env is not None and (not isinstance(key_env, str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{2,63}", key_env)):
        raise ValueError("key_env must name an environment variable, not hold a key")
    kc = cfg.get("key_keychain")
    if kc is not None and (not isinstance(kc, str) or not re.fullmatch(r"[A-Za-z0-9._-]{3,64}", kc)):
        raise ValueError("key_keychain must name a keychain item, not hold a key")
    mot = cfg.get("max_output_tokens")
    if mot is not None and (type(mot) is not int or not 64 <= mot <= MAX_OUTPUT_CAP):
        raise ValueError(f"max_output_tokens must be an integer 64–{MAX_OUTPUT_CAP}")
    re_ = cfg.get("reasoning_effort")
    if re_ is not None and re_ not in REASONING:
        raise ValueError("reasoning_effort must be low, medium or high")
    to = cfg.get("timeout_s")  # W1f-E Part 4: evaluation-only; real workspaces keep the fixed 60 s
    if to is not None and (type(to) is not int or not 5 <= to <= MAX_EVAL_TIMEOUT_S or data != "fictional_only"):
        raise ValueError(f"timeout_s must be an integer 5–{MAX_EVAL_TIMEOUT_S} and is allowed only with data fictional_only")
    mck = cfg.get("max_context_kib")
    if mck is not None and (type(mck) is not int or not 4 <= mck <= 32):
        raise ValueError("max_context_kib must be an integer 4–32")
    sr = cfg.get("structured_reply", False)  # F2-C K3: request the f2c-1 contract (default off; an F2-E decision)
    if type(sr) is not bool:
        raise ValueError("structured_reply must be true or false")
    return {"provider": cfg["provider"], "base_url": cfg["base_url"], "model": cfg["model"], "key_env": key_env,
            "key_keychain": kc, "data": data, "max_output_tokens": mot, "reasoning_effort": re_,
            "max_context_kib": mck, "timeout_s": to, "structured_reply": sr}


def today():
    return datetime.now(timezone.utc).date().isoformat()

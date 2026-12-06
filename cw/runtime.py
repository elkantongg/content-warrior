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
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlsplit

TIMEOUT_S = 60
MAX_OUTPUT_TOKENS = 1200
RETRIES = 0
DAILY_CAP = 50
DATA_MODES = ("local", "fictional_only", "authorised_client_data")
LOCAL_HOSTS = ("127.0.0.1", "localhost", "[::1]")
FIXTURE_LABEL = "TEST FIXTURE — not AI. Canned text used only by automated tests."


class RuntimeUnavailable(Exception):
    """No authorised runtime: nothing was sent anywhere."""


class RuntimeFailed(Exception):
    """The authorised runtime was called and failed (stored as a failed reply)."""


def _limits():
    return {"timeout_s": TIMEOUT_S, "max_output_tokens": MAX_OUTPUT_TOKENS, "retries": RETRIES,
            "daily_request_cap": DAILY_CAP}


class Runtime:
    """Loaded once at startup. `status()` is what the UI and /api/session disclose."""

    def __init__(self, data_dir=None, env=None):
        env = os.environ if env is None else env
        self.lock = threading.Lock()
        self.config, self.problem = None, None
        if env.get("CW_TEST_FIXTURE_RUNTIME") == "1":
            self.config = {"provider": "test_fixture", "model": "fixture", "data": "fictional_only"}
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

    def status(self):
        lim = _limits()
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
        body = json.dumps({"model": c["model"], "messages": messages, "max_tokens": MAX_OUTPUT_TOKENS,
                           "temperature": 0.7, "stream": False}).encode()
        headers = {"Content-Type": "application/json"}
        if c.get("key_env"):
            key = os.environ.get(c["key_env"], "")
            if not key:
                raise RuntimeUnavailable(f"the environment variable {c['key_env']} is not set; nothing was sent")
            headers["Authorization"] = "Bearer " + key
        req = urllib.request.Request(c["base_url"].rstrip("/") + "/chat/completions", data=body, headers=headers,
                                     method="POST")
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:
                out = json.loads(r.read(2 * 1024 * 1024))
        except urllib.error.HTTPError as e:
            raise RuntimeFailed("rate limited by the provider (429)" if e.code == 429 else f"provider error {e.code}")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            raise RuntimeFailed(f"the runtime could not be reached ({type(e).__name__})")
        try:
            text = out["choices"][0]["message"]["content"]
            assert isinstance(text, str) and text.strip()
        except (KeyError, IndexError, TypeError, AssertionError):
            raise RuntimeFailed("the runtime returned no text")
        u = out.get("usage") or {}
        return {"text": text[:20000], "wall_s": round(time.time() - t0, 2),
                "usage": {"tokens_in": u.get("prompt_tokens"), "tokens_out": u.get("completion_tokens")}}

    def _fixture(self, messages):
        with self.lock:
            if self.log_path:
                with open(self.log_path, "a") as f:
                    f.write(json.dumps(messages) + "\n")
            reply = None
            if self.replies_path and os.path.exists(self.replies_path):
                with open(self.replies_path) as f:
                    queue = json.load(f)
                if queue:
                    reply = queue.pop(0)
                    with open(self.replies_path, "w") as f:
                        json.dump(queue, f)
        last = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        if reply is None:
            reply = (f"[{FIXTURE_LABEL}] Received your message ({len(last)} characters). "
                     'This text contains JSON on purpose: {"ops": [{"op": "remove"}]}')
        m = re.search(r"Request id: (rq_[0-9a-f]{16})", "\n".join(x["content"] for x in messages))
        reply = reply.replace("{request_id}", m.group(1) if m else "")
        return {"text": reply, "wall_s": 0.0, "usage": {"tokens_in": None, "tokens_out": None}}


def validate_config(cfg, env):
    if not isinstance(cfg, dict):
        raise ValueError("it must be a JSON object")
    allowed = {"provider", "base_url", "model", "key_env", "authorised_by_founder", "data"}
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
    return {"provider": cfg["provider"], "base_url": cfg["base_url"], "model": cfg["model"], "key_env": key_env,
            "data": data}


def today():
    return datetime.now(timezone.utc).date().isoformat()

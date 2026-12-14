"""F3-H.1 inference adapters (docs/F3H1_ACCEPTANCE.md M3-M5, M11, M12).

One interface, three kinds:
  * SyntheticProvider  deterministic scripted text for infrastructure tests. NOT AI; can never qualify (M4).
  * OllamaProvider     local inference through an already-running Ollama on a loopback address (M11). Standard library only.
  * planned API adapters (official provider APIs) are named in PLANNED and refused: zero spend, not authorised (F3-H.1).

A genuine adapter sends the package text only, as one user message with no system prompt: one fresh chat per package, as
in the manual bridge. Unknown measurements are None, never estimated into the same field (M12).
"""
import hashlib
import json
import socket
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

LOOPBACK = ("127.0.0.1", "localhost", "::1", "[::1]")
SYNTHETIC_TAG = "SYNTHETIC PROVIDER, NOT AI"
BYTES_PER_TOKEN = 3  # conservative (English is nearer 4): over-estimates the package, so it errs towards not sending
PLANNED = {"openai_compatible": "official API adapters are future optional adapters: not authorised in F3-H.1 (zero spend)"}


class ProviderUnavailable(Exception):
    """Nothing was generated: the runtime or the model is not reachable or not present."""


class ProviderTimeout(Exception):
    """The call exceeded its time limit; no response was captured."""


class ProviderError(Exception):
    """The transport answered with an error; no response was captured."""


class ConfigRefused(ValueError):
    """The adapter configuration is not allowed."""


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


class Request:
    """One package to one model. `context` is for synthetic scripts only; genuine adapters never read it."""

    def __init__(self, prompt, step, kind, context=None):
        self.prompt, self.step, self.kind, self.context = prompt, step, kind, context or {}


class Response:
    def __init__(self, body, latency_ms, model=None, tokens_in=None, tokens_out=None, stop_reason=None, raw=None, extra=None):
        self.body = body if isinstance(body, bytes) else body.encode()
        self.latency_ms, self.model = latency_ms, model
        self.tokens_in, self.tokens_out, self.stop_reason = tokens_in, tokens_out, stop_reason
        self.raw = raw  # exact transport body (bytes) or None
        self.extra = extra or {}


class Provider:
    kind = "abstract"
    genuine = False
    transport = None

    def identity(self):
        raise NotImplementedError

    def config(self):
        """Inference configuration as recorded and hashed (M8, M9)."""
        raise NotImplementedError

    def generate(self, req):
        raise NotImplementedError

    def preflight(self, req):
        """None if the package may be sent; otherwise a refusal code (nothing is sent)."""
        return None

    def cost(self, resp):
        return None, "unknown"

    def resources(self):
        return {}

    def declared(self):
        i = self.identity()
        return f"{i['adapter']} {i['model']} digest {(i.get('digest') or 'unknown')[:19]} (automated evaluation)"[:200]


# ---------------------------------------------------------------- synthetic (NOT AI)
class SyntheticProvider(Provider):
    """`script(req) -> str | bytes` or raises a Provider* exception. Labelled NOT AI everywhere; refused in q2 mode."""
    kind = "synthetic"
    transport = "in-process function call (no network)"

    def __init__(self, script, name="scripted", options=None):
        if not callable(script):
            raise ConfigRefused("synthetic provider needs a script")
        if options and "genuine" in options:
            raise ConfigRefused("genuine is fixed by the adapter kind and cannot be configured")
        self.script, self.name, self.options = script, name, dict(options or {})
        self.calls = 0

    @property
    def genuine(self):  # read-only: cannot be set on an instance
        return False

    def identity(self):
        return {"adapter": self.kind, "genuine": False, "model": f"synthetic:{self.name}", "version": None, "digest": None,
                "quantisation": None, "format": None, "family": None, "parameters": None, "context_length": None,
                "transport": self.transport, "label": SYNTHETIC_TAG}

    def config(self):
        return {"script": self.name, **self.options}

    def generate(self, req):
        self.calls += 1
        t0 = time.monotonic()
        out = self.script(req)
        dt = round((time.monotonic() - t0) * 1000, 3)
        return Response(out, dt, model=f"synthetic:{self.name}", raw=None)

    def cost(self, resp):
        return 0.0, "synthetic: no external call"

    def declared(self):
        return f"{SYNTHETIC_TAG}: synthetic:{self.name}"


# ---------------------------------------------------------------- Ollama (local)
OLLAMA_OPTIONS = ("temperature", "seed", "top_p", "top_k", "num_ctx", "num_predict", "repeat_penalty")
OLLAMA_KEYS = {"base_url", "model", "timeout_s", "format", "think", "keep_alive", "options"}


class OllamaProvider(Provider):
    kind = "ollama"
    transport = "HTTP /api/chat on a loopback Ollama server"

    def __init__(self, cfg):
        extra = set(cfg) - OLLAMA_KEYS
        if extra:
            raise ConfigRefused(f"unknown ollama config keys: {sorted(extra)}")
        u = urlsplit(cfg.get("base_url") or "http://127.0.0.1:11434")
        if u.scheme != "http" or u.hostname not in LOOPBACK:
            raise ConfigRefused("ollama base_url must be http on a loopback address (no data leaves this machine)")
        model = (cfg.get("model") or "").strip()
        if not model or model.lower().startswith("synthetic"):
            raise ConfigRefused("name a real local model (synthetic names are reserved for NOT-AI providers)")
        opts = dict(cfg.get("options") or {})
        bad = set(opts) - set(OLLAMA_OPTIONS)
        if bad:
            raise ConfigRefused(f"unsupported ollama options: {sorted(bad)}")
        if not isinstance(opts.get("num_ctx"), int) or opts["num_ctx"] < 2048:
            raise ConfigRefused("options.num_ctx must be set explicitly (Ollama's default window silently truncates)")
        if not isinstance(opts.get("num_predict"), int) or opts["num_predict"] < 1:
            raise ConfigRefused("options.num_predict must be set explicitly (output budget)")
        self.base = f"http://{u.netloc}"
        self.model, self.opts = model, opts
        self.timeout = float(cfg.get("timeout_s") or 600)
        self.format, self.think, self.keep_alive = cfg.get("format"), cfg.get("think"), cfg.get("keep_alive")
        self._ident = None

    @property
    def genuine(self):
        return True

    def _http(self, method, path, body=None, timeout=10):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"} if data else {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except (socket.timeout, TimeoutError):
            raise ProviderTimeout(f"{path} exceeded {timeout}s")
        except urllib.error.URLError as e:
            if isinstance(e.reason, (socket.timeout, TimeoutError)):
                raise ProviderTimeout(f"{path} exceeded {timeout}s")
            raise ProviderUnavailable(f"ollama not reachable at {self.base}: {type(e.reason).__name__}")
        except ConnectionError as e:
            raise ProviderUnavailable(f"ollama connection failed: {type(e).__name__}")

    def identity(self, refresh=False):
        if self._ident and not refresh:
            return self._ident
        st, b = self._http("GET", "/api/version")
        if st != 200:
            raise ProviderUnavailable(f"ollama /api/version http {st}")
        version = json.loads(b).get("version")
        st, b = self._http("GET", "/api/tags")
        if st != 200:
            raise ProviderUnavailable(f"ollama /api/tags http {st}")
        tags = {m.get("name") or m.get("model"): m for m in json.loads(b).get("models") or []}
        m = tags.get(self.model) or tags.get(self.model + ":latest")
        if not m:
            raise ProviderUnavailable(f"model {self.model} is not present locally (nothing is downloaded by the runner)")
        st, b = self._http("POST", "/api/show", {"model": self.model})
        show = json.loads(b) if st == 200 else {}
        det = show.get("details") or m.get("details") or {}
        info = show.get("model_info") or {}
        ctx = next((v for k, v in info.items() if k.endswith(".context_length")), None)
        self._ident = {"adapter": self.kind, "genuine": True, "model": self.model, "version": f"ollama {version}",
                       "digest": m.get("digest"), "quantisation": det.get("quantization_level"), "format": det.get("format"),
                       "family": det.get("family"), "parameters": det.get("parameter_size"), "context_length": ctx,
                       "size_bytes": m.get("size"), "license_sha256": sha(show["license"]) if show.get("license") else None,
                       "transport": self.transport, "base_url": self.base}
        return self._ident

    def config(self):
        return {"options": dict(sorted(self.opts.items())), "format": self.format, "think": self.think,
                "keep_alive": self.keep_alive, "timeout_s": self.timeout, "messages": "package as one user message, no system prompt"}

    def preflight(self, req):
        est = len(req.prompt.encode()) // BYTES_PER_TOKEN + 1
        if est + self.opts["num_predict"] > self.opts["num_ctx"]:
            return f"context_overflow: est {est} + {self.opts['num_predict']} > num_ctx {self.opts['num_ctx']}"
        return None

    def generate(self, req):
        body = {"model": self.model, "messages": [{"role": "user", "content": req.prompt}], "stream": False, "options": self.opts}
        for k in ("format", "think", "keep_alive"):
            if getattr(self, k) is not None:
                body[k] = getattr(self, k)
        t0 = time.monotonic()
        st, raw = self._http("POST", "/api/chat", body, timeout=self.timeout)
        dt = round((time.monotonic() - t0) * 1000, 3)
        if st == 404:
            raise ProviderUnavailable(f"model {self.model} not found (http 404)")
        if st != 200:
            raise ProviderError(f"ollama /api/chat http {st}")
        try:
            d = json.loads(raw)
        except ValueError:
            raise ProviderError("ollama returned a non-JSON transport body")
        msg = d.get("message") or {}
        content = msg.get("content")
        if not isinstance(content, str):
            raise ProviderError("ollama transport body has no message content")
        ns = lambda k: round(d[k] / 1e6, 3) if isinstance(d.get(k), (int, float)) else None  # noqa: E731
        extra = {"total_ms": ns("total_duration"), "load_ms": ns("load_duration"), "prompt_eval_ms": ns("prompt_eval_duration"),
                 "eval_ms": ns("eval_duration"), "thinking_sha256": sha(msg["thinking"]) if msg.get("thinking") else None,
                 "thinking_bytes": len(msg["thinking"].encode()) if msg.get("thinking") else 0}
        return Response(content, dt, model=d.get("model"), tokens_in=d.get("prompt_eval_count"), tokens_out=d.get("eval_count"),
                        stop_reason=d.get("done_reason"), raw=raw, extra=extra)

    def resources(self):
        """Loaded-model memory as reported by Ollama /api/ps (reported, not measured by the runner)."""
        try:
            st, b = self._http("GET", "/api/ps", timeout=5)
        except (ProviderUnavailable, ProviderTimeout):
            return {"model_memory_bytes": None, "model_vram_bytes": None, "basis": "ollama /api/ps unavailable"}
        if st != 200:
            return {"model_memory_bytes": None, "model_vram_bytes": None, "basis": f"ollama /api/ps http {st}"}
        m = next((x for x in json.loads(b).get("models") or [] if x.get("name") in (self.model, self.model + ":latest")), None)
        return {"model_memory_bytes": (m or {}).get("size"), "model_vram_bytes": (m or {}).get("size_vram"),
                "basis": "reported by ollama /api/ps after the call" if m else "model not listed by /api/ps"}

    def cost(self, resp):
        return 0.0, "local inference, no metered charge; electricity not measured"


def build(kind, cfg):
    if kind == "ollama":
        return OllamaProvider(cfg)
    if kind in PLANNED:
        raise ConfigRefused(PLANNED[kind])
    if kind == "synthetic":
        raise ConfigRefused("synthetic providers are built in code by tests and the sample dry run only")
    raise ConfigRefused(f"unknown adapter kind {kind}")

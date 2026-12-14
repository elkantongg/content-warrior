"""F3-H.1 / F3-H.1.1 inference adapters (docs/F3H1_ACCEPTANCE.md M3-M5, docs/F3H11_ACCEPTANCE.md N2, N5, N9, N10, N15).

One interface, three kinds:
  * SyntheticProvider  deterministic scripted text for infrastructure tests. NOT AI; can never qualify.
  * OllamaProvider     local inference through an already-running Ollama on the literal loopback address. Standard library
                       only (http.client): no proxy, no redirect following.
  * planned API adapters are named in PLANNED and refused: zero spend, not authorised.

Failures say whether the request may have left the process (`dispatched`). Only `NotDispatched` proves it did not (N2).
A genuine adapter sends the package text only, as one user message with no system prompt. Unknown measurements are None.
"""
import hashlib
import http.client
import json
import re
import socket
import time
from urllib.parse import urlsplit

LOOPBACK = {"127.0.0.1": "127.0.0.1", "localhost": "127.0.0.1", "::1": "::1"}
SYNTHETIC_TAG = "SYNTHETIC PROVIDER, NOT AI"
BYTES_PER_TOKEN = 3  # conservative (English is nearer 4): over-estimates the package, so it errs towards not sending
PLANNED = {"openai_compatible": "official API adapters are future optional adapters: not authorised (zero spend)"}
DIGEST = re.compile(r"^(sha256:)?[0-9a-f]{64}$")


class ProviderFailure(Exception):
    """No usable response. `dispatched` is True unless non-dispatch is conclusive; `raw` keeps any transport body."""

    def __init__(self, msg="", dispatched=True, raw=None, status=None):
        super().__init__(msg)
        self.dispatched, self.raw, self.status = dispatched, raw, status


class NotDispatched(ProviderFailure):
    """Conclusive: the request never left this process (e.g. the TCP connection itself failed)."""

    def __init__(self, msg=""):
        super().__init__(msg, dispatched=False)


class ProviderUnavailable(ProviderFailure):
    pass


class ProviderTimeout(ProviderFailure):
    pass


class ProviderError(ProviderFailure):
    pass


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
    transport = None

    @property
    def genuine(self):
        return False

    def identity(self, refresh=False):
        raise NotImplementedError

    def config(self):
        raise NotImplementedError

    def generate(self, req):
        raise NotImplementedError

    def preflight(self, req):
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
    """`script(req) -> str | bytes`, or raises NotDispatched (conclusively not sent) or any other exception (treated as
    dispatched: the script ran). Labelled NOT AI everywhere; refused in q2 mode."""
    kind = "synthetic"
    transport = "in-process function call (no network)"

    def __init__(self, script, name="scripted", options=None):
        if not callable(script):
            raise ConfigRefused("synthetic provider needs a script")
        if options and "genuine" in options:
            raise ConfigRefused("genuine is fixed by the adapter kind and cannot be configured")
        self.script, self.name, self.options = script, name, dict(options or {})
        self.calls = 0

    def identity(self, refresh=False):
        return {"adapter": self.kind, "genuine": False, "model": f"synthetic:{self.name}", "version": None, "digest": None,
                "quantisation": None, "format": None, "family": None, "parameters": None, "context_length": None,
                "transport": self.transport, "label": SYNTHETIC_TAG}

    def config(self):
        return {"script": self.name, **self.options}

    def generate(self, req):
        self.calls += 1
        t0 = time.monotonic()
        out = self.script(req)
        return Response(out, round((time.monotonic() - t0) * 1000, 3), model=f"synthetic:{self.name}")

    def cost(self, resp):
        return 0.0, "synthetic: no external call"

    def declared(self):
        return f"{SYNTHETIC_TAG}: synthetic:{self.name}"


# ---------------------------------------------------------------- Ollama (local)
OLLAMA_OPTIONS = ("temperature", "seed", "top_p", "top_k", "num_ctx", "num_predict", "repeat_penalty")
OLLAMA_KEYS = {"base_url", "model", "timeout_s", "format", "think", "keep_alive", "options"}
CLOUD = re.compile(r"(^|[:\-])cloud($|[:\-])", re.I)


class OllamaProvider(Provider):
    kind = "ollama"
    transport = "HTTP /api/chat on a loopback Ollama server (http.client, no proxy, no redirects)"

    def __init__(self, cfg):
        extra = set(cfg) - OLLAMA_KEYS
        if extra:
            raise ConfigRefused(f"unknown ollama config keys: {sorted(extra)}")
        u = urlsplit(cfg.get("base_url") or "http://127.0.0.1:11434")
        if u.scheme != "http" or u.hostname not in LOOPBACK or u.username or u.password or (u.path not in ("", "/")):
            raise ConfigRefused("ollama base_url must be plain http on a loopback address (no data leaves this machine)")
        try:
            port = u.port or 11434
        except ValueError:
            raise ConfigRefused("ollama base_url port is invalid")
        model = (cfg.get("model") or "").strip()
        if not model or model.lower().startswith("synthetic"):
            raise ConfigRefused("name a real local model (synthetic names are reserved for NOT-AI providers)")
        if CLOUD.search(model):
            raise ConfigRefused("cloud/remote models are refused (inference must stay on this machine)")
        opts = dict(cfg.get("options") or {})
        bad = set(opts) - set(OLLAMA_OPTIONS)
        if bad:
            raise ConfigRefused(f"unsupported ollama options: {sorted(bad)}")
        if not isinstance(opts.get("num_ctx"), int) or opts["num_ctx"] < 2048:
            raise ConfigRefused("options.num_ctx must be set explicitly (Ollama's default window silently truncates)")
        if not isinstance(opts.get("num_predict"), int) or opts["num_predict"] < 1:
            raise ConfigRefused("options.num_predict must be set explicitly (output budget)")
        self.host, self.port = LOOPBACK[u.hostname], port
        self.base = f"http://{u.hostname}:{port}"
        self.model, self.opts = model, opts
        self.timeout = float(cfg.get("timeout_s") or 600)
        self.format, self.think, self.keep_alive = cfg.get("format"), cfg.get("think"), cfg.get("keep_alive")
        self._ident = None

    @property
    def genuine(self):
        return True

    def _http(self, method, path, body=None, timeout=10.0):
        """One request to the literal loopback address. http.client neither reads proxy variables nor follows redirects.
        Connection failure → NotDispatched; anything after the connection → dispatched."""
        data = json.dumps(body).encode() if body is not None else None
        conn = http.client.HTTPConnection(self.host, self.port, timeout=timeout)
        try:
            try:
                conn.connect()
            except OSError as e:
                raise NotDispatched(f"ollama not reachable at {self.base}: {type(e).__name__}")
            try:
                conn.request(method, path, body=data, headers={"Content-Type": "application/json"} if data else {})
                r = conn.getresponse()
                raw = r.read()
            except (socket.timeout, TimeoutError):
                raise ProviderTimeout(f"{path} exceeded {timeout}s after the request was sent")
            except (OSError, http.client.HTTPException) as e:
                raise ProviderError(f"{path} transport failure after connect: {type(e).__name__}")
            return r.status, raw
        finally:
            conn.close()

    def _meta(self, method, path, body=None):
        """Metadata calls fail closed: any problem is 'identity not established' (never inference)."""
        try:
            st, raw = self._http(method, path, body)
        except ProviderFailure as e:
            raise ProviderUnavailable(f"identity: {e}", dispatched=False)
        if st != 200:
            raise ProviderUnavailable(f"identity: {path} http {st}", dispatched=False, raw=raw, status=st)
        try:
            d = json.loads(raw)
        except ValueError:
            raise ProviderUnavailable(f"identity: {path} body is not JSON", dispatched=False, raw=raw)
        if not isinstance(d, dict):
            raise ProviderUnavailable(f"identity: {path} body is not an object", dispatched=False, raw=raw)
        return d

    def identity(self, refresh=False):
        if self._ident and not refresh:
            return self._ident
        version = self._meta("GET", "/api/version").get("version")
        models = self._meta("GET", "/api/tags").get("models")
        if not isinstance(models, list):
            raise ProviderUnavailable("identity: /api/tags has no model list", dispatched=False)
        tags = {m.get("name") or m.get("model"): m for m in models if isinstance(m, dict)}
        m = tags.get(self.model) or tags.get(self.model + ":latest")
        if not m:
            raise ProviderUnavailable(f"identity: model {self.model} is not present locally (the runner downloads nothing)",
                                      dispatched=False)
        show = self._meta("POST", "/api/show", {"model": self.model})
        if any(k in x for x in (m, show) for k in ("remote_host", "remote_model")):
            raise ProviderUnavailable("identity: remote/cloud model refused (inference must stay on this machine)", dispatched=False)
        det = show.get("details") if isinstance(show.get("details"), dict) else (m.get("details") or {})
        info = show.get("model_info") if isinstance(show.get("model_info"), dict) else {}
        ctx = next((v for k, v in info.items() if k.endswith(".context_length")), None)
        ident = {"adapter": self.kind, "genuine": True, "model": self.model, "version": f"ollama {version}" if version else None,
                 "digest": m.get("digest"), "quantisation": det.get("quantization_level"), "format": det.get("format"),
                 "family": det.get("family"), "parameters": det.get("parameter_size"), "context_length": ctx,
                 "size_bytes": m.get("size"), "license_sha256": sha(show["license"]) if isinstance(show.get("license"), str) else None,
                 "transport": self.transport, "base_url": self.base}
        missing = [k for k in ("version", "quantisation", "format", "parameters") if not ident[k]]
        if not isinstance(ident["digest"], str) or not DIGEST.match(ident["digest"]):
            missing.append("digest")
        if not isinstance(ident["size_bytes"], int) or ident["size_bytes"] <= 0:
            missing.append("size_bytes")
        if missing:
            raise ProviderUnavailable(f"identity not established (fail closed): {','.join(missing)}", dispatched=False)
        self._ident = ident
        return ident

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
        if st != 200:
            raise ProviderError(f"ollama /api/chat http {st}", raw=raw, status=st)
        try:
            d = json.loads(raw)
        except ValueError:
            raise ProviderError("ollama transport body is not JSON", raw=raw, status=st)
        msg = d.get("message") if isinstance(d, dict) else None
        if not (isinstance(d, dict) and d.get("done") is True and isinstance(d.get("model"), str) and isinstance(msg, dict)
                and msg.get("role") == "assistant" and isinstance(msg.get("content"), str)):
            raise ProviderError("ollama transport body does not have the expected structure", raw=raw, status=st)
        ns = lambda k: round(d[k] / 1e6, 3) if isinstance(d.get(k), (int, float)) else None  # noqa: E731
        num = lambda k: d[k] if isinstance(d.get(k), int) else None  # noqa: E731
        th = msg.get("thinking") if isinstance(msg.get("thinking"), str) else None
        extra = {"total_ms": ns("total_duration"), "load_ms": ns("load_duration"), "prompt_eval_ms": ns("prompt_eval_duration"),
                 "eval_ms": ns("eval_duration"), "thinking_sha256": sha(th) if th else None, "thinking_bytes": len(th.encode()) if th else 0}
        return Response(msg["content"], dt, model=d["model"], tokens_in=num("prompt_eval_count"), tokens_out=num("eval_count"),
                        stop_reason=d.get("done_reason") if isinstance(d.get("done_reason"), str) else None, raw=raw, extra=extra)

    def resources(self):
        """Loaded-model memory as reported by Ollama /api/ps (reported, not measured by the runner). Never raises."""
        try:
            d = self._meta("GET", "/api/ps")
            m = next((x for x in d.get("models") or [] if isinstance(x, dict) and x.get("name") in (self.model, self.model + ":latest")), None)
            return {"model_memory_bytes": (m or {}).get("size"), "model_vram_bytes": (m or {}).get("size_vram"),
                    "basis": "reported by ollama /api/ps after the call" if m else "model not listed by /api/ps"}
        except Exception as e:  # noqa: BLE001 — telemetry is optional (N5)
            return {"model_memory_bytes": None, "model_vram_bytes": None, "basis": f"telemetry unavailable: {str(e)[:80]}"}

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

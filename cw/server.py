"""Local HTTP server (stdlib). Loopback only.

Request protections, all enforced here at execution time:
- binds 127.0.0.1 only; the Host header must be this loopback origin (blocks DNS rebinding);
- a per-launch, single-use launch code is exchanged for an HttpOnly, SameSite=Strict session
  cookie; every API call needs that session;
- state-changing requests also need a same-origin `Origin` header, a per-session CSRF token in
  `X-CW-CSRF`, `Content-Type: application/json` and a body of at most 64 KiB;
- identifiers and bodies are validated against explicit schemas before any database access;
- responses carry a strict Content-Security-Policy; the frontend writes data with textContent only.
"""
import hmac
import json
import re
import secrets
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import validation as v
from .store import Conflict, NotFound

MAX_BODY = 64 * 1024
SESSION_TTL = 12 * 3600
WEB_DIR = Path(__file__).parent / "web"
STATIC = {  # fixed whitelist; no request path ever reaches the filesystem
    "/": ("index.html", "text/html; charset=utf-8"),
    "/static/app.css": ("app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")

# What the navigation shows. Status must match reality: the A9 test calls every `api` path and
# expects 200 for available/partial items and 404 for unavailable ones.
CAPABILITIES = [
    {"key": "partner", "label": "Creative partner", "status": "partial", "api": "/api/brands",
     "detail": "Project briefs are captured and stored. Conversational AI is unavailable: "
               "no authorised AI runtime is configured, so nothing here is generated."},
    {"key": "brands", "label": "Brand knowledge", "status": "available", "api": "/api/brands",
     "detail": "Create, view and edit brand records, revision history and approved decisions."},
    {"key": "projects", "label": "Projects", "status": "available", "api": "/api/projects",
     "detail": "Projects per brand, with versioned briefs and project creative direction."},
    {"key": "references", "label": "References", "status": "unavailable", "api": "/api/references",
     "detail": "Reference video upload and measurement are not built yet (planned W1b)."},
    {"key": "consultation", "label": "Creative consultation", "status": "unavailable",
     "api": "/api/consultation",
     "detail": "Visual consultation views are not built yet (planned W1c). Interpretation needs an AI runtime."},
    {"key": "deliverables", "label": "Deliverables", "status": "unavailable", "api": "/api/deliverables",
     "detail": "Deliverable selection and production are not built yet (planned W1d)."},
]

SEG = r"([A-Za-z0-9_%.\-]{1,64})"  # captured raw; validated by check_id, never trusted
ROUTES = [  # (method, pattern, handler name)
    ("GET", r"/api/session", "session_info"),
    ("GET", r"/api/capabilities", "capabilities"),
    ("GET", r"/api/brands", "brands_list"),
    ("POST", r"/api/brands", "brand_create"),
    ("GET", rf"/api/brands/{SEG}", "brand_get"),
    ("PUT", rf"/api/brands/{SEG}", "brand_update"),
    ("GET", rf"/api/brands/{SEG}/revisions", "revisions_list"),
    ("GET", rf"/api/brands/{SEG}/decisions", "decisions_list"),
    ("POST", rf"/api/brands/{SEG}/decisions", "decision_create"),
    ("PUT", rf"/api/brands/{SEG}/decisions/{SEG}", "decision_update"),
    ("POST", rf"/api/brands/{SEG}/decisions/{SEG}/transition", "decision_transition"),
    ("GET", rf"/api/brands/{SEG}/projects", "projects_list"),
    ("POST", rf"/api/brands/{SEG}/projects", "project_create"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}", "project_get"),
    ("PUT", rf"/api/brands/{SEG}/projects/{SEG}", "project_update"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/briefs", "briefs_list"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/briefs", "brief_create"),
    ("GET", r"/api/projects", "projects_all"),
    ("GET", r"/api/founder-preferences", "prefs_get"),
    ("PUT", r"/api/founder-preferences", "prefs_put"),
]
ROUTES = [(m, re.compile(p + r"\Z"), h) for m, p, h in ROUTES]


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class AppState:
    def __init__(self, store, port):
        self.store = store
        self.port = port
        self.origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        self.launch_codes = set()
        self.sessions = {}  # token -> {"csrf": str, "expires": float}
        self.lock = threading.Lock()

    def new_launch_code(self):
        code = secrets.token_urlsafe(24)
        with self.lock:
            self.launch_codes.add(code)
        return code

    def redeem(self, code):
        with self.lock:
            if code not in self.launch_codes:
                return None
            self.launch_codes.discard(code)
            token = secrets.token_urlsafe(32)
            self.sessions[token] = {"csrf": secrets.token_urlsafe(32), "expires": time.time() + SESSION_TTL}
            return token

    def session(self, token):
        if not token:
            return None
        with self.lock:
            for t in list(self.sessions):  # constant-time compare; few sessions exist
                if hmac.compare_digest(t, token):
                    s = self.sessions[t]
                    if s["expires"] < time.time():
                        del self.sessions[t]
                        return None
                    return s
        return None


class Handler(BaseHTTPRequestHandler):
    server_version = "CW"
    sys_version = ""
    protocol_version = "HTTP/1.1"
    timeout = 15
    app: AppState = None  # set by make_server

    # ---------- plumbing ----------
    def log_message(self, fmt, *args):
        # Never log query strings (the launch code travels in one).
        sys.stderr.write("%s %s\n" % (self.command, urlsplit(self.path).path))

    def _headers_common(self):
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store")

    def _send(self, status, body=b"", ctype="application/json; charset=utf-8", extra=None):
        self.send_response(status)
        self._headers_common()
        for k, val in (extra or {}).items():
            self.send_header(k, val)
        if self.close_connection:
            self.send_header("Connection", "close")
        if body or status not in (204, 303):
            self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, ensure_ascii=False).encode())

    def _cookie(self, name):
        raw = self.headers.get("Cookie", "")
        for part in raw.split(";"):
            k, _, val = part.strip().partition("=")
            if k == name:
                return val
        return None

    def _check_host(self):
        if self.headers.get("Host") not in self.app.hosts:
            raise HttpError(421, "unexpected Host header")

    def _dispatch(self):
        try:
            self._check_host()
            url = urlsplit(self.path)
            path = url.path
            if self.command in ("GET", "HEAD") and path in STATIC:
                return self._static(path)
            if self.command == "GET" and path == "/launch":
                return self._launch(url.query)
            if not path.startswith("/api/"):
                raise HttpError(404, "not found")
            sess = self.app.session(self._cookie("cw_session"))
            if not sess:
                raise HttpError(401, "no valid session: open the launch link printed at startup")
            body = None
            if self.command in ("POST", "PUT"):
                self._check_mutation(sess)
                body = self._read_json()
            for method, rx, name in ROUTES:
                m = rx.match(path)
                if m:
                    if method != self.command:
                        continue
                    status, obj = getattr(self, "h_" + name)(*m.groups(), body=body, sess=sess)
                    return self._json(status, obj)
            if any(rx.match(path) for _, rx, _ in ROUTES):
                raise HttpError(405, "method not allowed")
            raise HttpError(404, "not found")
        except HttpError as e:
            self.close_connection = True  # an unread body must not leak into the next request
            self._json(e.status, {"error": e.message})
        except v.ValidationError as e:
            self._json(400, {"error": str(e)})
        except NotFound as e:
            self._json(404, {"error": f"{e} not found"})
        except Conflict as e:
            self._json(409, {"error": str(e)})
        except Exception:  # never leak internals
            traceback.print_exc()
            self._json(500, {"error": "internal error"})

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = lambda self: self._dispatch()

    def _check_mutation(self, sess):
        if self.headers.get("Origin") not in self.app.origins:
            raise HttpError(403, "cross-origin or missing Origin header")
        token = self.headers.get("X-CW-CSRF", "")
        if not hmac.compare_digest(token.encode(), sess["csrf"].encode()):
            raise HttpError(403, "missing or invalid CSRF token")
        ctype = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise HttpError(415, "Content-Type must be application/json")

    def _read_json(self):
        if self.headers.get("Transfer-Encoding"):
            raise HttpError(411, "chunked bodies are not accepted")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise HttpError(411, "Content-Length required")
        if length < 0 or length > MAX_BODY:
            self.close_connection = True
            raise HttpError(413, f"body exceeds {MAX_BODY} bytes")
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
        except (UnicodeDecodeError, ValueError, RecursionError):
            raise HttpError(400, "malformed JSON")

    def _static(self, path):
        name, ctype = STATIC[path]
        self._send(200, (WEB_DIR / name).read_bytes(), ctype)

    def _launch(self, query):
        code = parse_qs(query).get("code", [""])[0]
        token = self.app.redeem(code) if code else None
        if token:
            cookie = f"cw_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_TTL}"
            return self._send(303, extra={"Location": "/", "Set-Cookie": cookie})
        if self.app.session(self._cookie("cw_session")):
            return self._send(303, extra={"Location": "/"})
        raise HttpError(403, "launch code invalid or already used: restart the app for a new link")

    # ---------- handlers ----------
    def h_session_info(self, body, sess):
        return 200, {"csrf": sess["csrf"], "ai_runtime": None}

    def h_capabilities(self, body, sess):
        return 200, {"capabilities": CAPABILITIES}

    def h_brands_list(self, body, sess):
        return 200, {"brands": self.app.store.list_brands()}

    def h_brand_create(self, body, sess):
        return 201, self.app.store.create_brand(v.brand_create(body))

    def h_brand_get(self, bid, body, sess):
        return 200, self.app.store.get_brand(v.check_id(bid, "br"))

    def h_brand_update(self, bid, body, sess):
        version, fields = v.brand_update(body)
        brand, changed = self.app.store.update_brand(v.check_id(bid, "br"), version, fields)
        return 200, {"brand": brand, "changed_fields": changed}

    def h_revisions_list(self, bid, body, sess):
        return 200, {"revisions": self.app.store.list_revisions(v.check_id(bid, "br"))}

    def h_decisions_list(self, bid, body, sess):
        return 200, {"decisions": self.app.store.list_decisions(v.check_id(bid, "br"))}

    def h_decision_create(self, bid, body, sess):
        return 201, self.app.store.create_decision(v.check_id(bid, "br"), v.decision_create(body))

    def h_decision_update(self, bid, did, body, sess):
        return 200, self.app.store.update_decision(v.check_id(bid, "br"), v.check_id(did, "dc"),
                                                   v.decision_update(body))

    def h_decision_transition(self, bid, did, body, sess):
        return 200, self.app.store.transition_decision(v.check_id(bid, "br"), v.check_id(did, "dc"),
                                                       v.decision_transition(body))

    def h_projects_list(self, bid, body, sess):
        return 200, {"projects": self.app.store.list_projects(v.check_id(bid, "br"))}

    def h_project_create(self, bid, body, sess):
        return 201, self.app.store.create_project(v.check_id(bid, "br"), v.project_create(body))

    def h_project_get(self, bid, pid, body, sess):
        return 200, self.app.store.get_project(v.check_id(bid, "br"), v.check_id(pid, "pr"))

    def h_project_update(self, bid, pid, body, sess):
        return 200, self.app.store.update_project(v.check_id(bid, "br"), v.check_id(pid, "pr"),
                                                  v.project_update(body))

    def h_briefs_list(self, bid, pid, body, sess):
        return 200, {"briefs": self.app.store.list_briefs(v.check_id(bid, "br"), v.check_id(pid, "pr"))}

    def h_brief_create(self, bid, pid, body, sess):
        return 201, self.app.store.add_brief(v.check_id(bid, "br"), v.check_id(pid, "pr"), v.brief_create(body))

    def h_projects_all(self, body, sess):
        return 200, {"projects": self.app.store.list_all_projects()}

    def h_prefs_get(self, body, sess):
        return 200, self.app.store.get_founder_prefs()

    def h_prefs_put(self, body, sess):
        return 200, self.app.store.set_founder_prefs(v.founder_prefs(body))


def _reject_constant(name):
    raise ValueError(f"{name} is not valid JSON")


def make_server(store, port, host="127.0.0.1"):
    if host != "127.0.0.1":
        raise ValueError("Content Warrior binds to 127.0.0.1 only")
    app = AppState(store, port)
    handler = type("BoundHandler", (Handler,), {"app": app})
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    if port == 0:  # tests: learn the real port
        app.__init__(store, httpd.server_address[1])
    return httpd, app

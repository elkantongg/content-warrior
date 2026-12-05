"""SQLite store. Authoritative state for brands, projects, briefs and decisions.

Isolation is enforced here and in the schema, not in the frontend:
- every project/decision/brief query is scoped by an explicit brand_id;
- composite foreign keys make a brief or a superseding decision reference only rows of the
  same brand;
- triggers forbid moving a project or decision to another brand, mutating approved decisions,
  and editing or deleting brief versions and brand revisions.
All SQL is parameterised.
"""
import json
import secrets
import sqlite3
from datetime import datetime, timezone

from . import validation as v

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE brands (
  id TEXT PRIMARY KEY CHECK (id GLOB 'br_[0-9a-f]*' AND length(id) = 19),
  name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
  description TEXT NOT NULL DEFAULT '',
  story TEXT NOT NULL DEFAULT '',
  mission TEXT NOT NULL DEFAULT '',
  "values" TEXT NOT NULL DEFAULT '[]',
  audience TEXT NOT NULL DEFAULT '',
  positioning TEXT NOT NULL DEFAULT '',
  palette TEXT NOT NULL DEFAULT '[]',
  typography TEXT NOT NULL DEFAULT '[]',
  tone_of_voice TEXT NOT NULL DEFAULT '',
  creative_preferences TEXT NOT NULL DEFAULT '',
  content_pillars TEXT NOT NULL DEFAULT '[]',
  version INTEGER NOT NULL DEFAULT 1,
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE brand_revisions (
  id INTEGER PRIMARY KEY,
  brand_id TEXT NOT NULL REFERENCES brands(id),
  replaced_version INTEGER NOT NULL,
  changed_fields TEXT NOT NULL,
  previous_values TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE decisions (
  id TEXT PRIMARY KEY CHECK (id GLOB 'dc_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  title TEXT NOT NULL,
  decision TEXT NOT NULL,
  rationale TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('proposed','approved','superseded','withdrawn')),
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  supersedes TEXT,
  superseded_by TEXT,
  created_at TEXT NOT NULL,
  approved_at TEXT,
  updated_at TEXT NOT NULL,
  UNIQUE (id, brand_id),
  FOREIGN KEY (supersedes, brand_id) REFERENCES decisions(id, brand_id)
);

CREATE TABLE projects (
  id TEXT PRIMARY KEY CHECK (id GLOB 'pr_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  name TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 160),
  summary TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('draft','active','on_hold','complete','archived')),
  creative_direction TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (id, brand_id)
);

CREATE TABLE briefs (
  id INTEGER PRIMARY KEY,
  project_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  objective TEXT NOT NULL DEFAULT '',
  audience TEXT NOT NULL DEFAULT '',
  key_message TEXT NOT NULL DEFAULT '',
  deliverables TEXT NOT NULL DEFAULT '',
  constraints TEXT NOT NULL DEFAULT '',
  timeline TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  created_at TEXT NOT NULL,
  UNIQUE (project_id, version),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);

CREATE TABLE founder_preferences (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  working_style TEXT NOT NULL DEFAULT '',
  taste_notes TEXT NOT NULL DEFAULT '',
  review_preferences TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);

CREATE INDEX projects_brand ON projects(brand_id);
CREATE INDEX decisions_brand ON decisions(brand_id);
CREATE INDEX revisions_brand ON brand_revisions(brand_id);

CREATE TRIGGER projects_brand_immutable BEFORE UPDATE OF brand_id ON projects
  WHEN NEW.brand_id IS NOT OLD.brand_id
  BEGIN SELECT RAISE(ABORT, 'project brand_id is immutable'); END;

CREATE TRIGGER decisions_brand_immutable BEFORE UPDATE OF brand_id ON decisions
  WHEN NEW.brand_id IS NOT OLD.brand_id
  BEGIN SELECT RAISE(ABORT, 'decision brand_id is immutable'); END;

-- An approved decision may only change by being superseded (content unchanged).
CREATE TRIGGER decisions_approved_locked BEFORE UPDATE ON decisions
  WHEN OLD.status = 'approved' AND NOT (
    NEW.status = 'superseded' AND NEW.superseded_by IS NOT NULL
    AND NEW.title IS OLD.title AND NEW.decision IS OLD.decision
    AND NEW.rationale IS OLD.rationale AND NEW.approved_at IS OLD.approved_at
    AND NEW.supersedes IS OLD.supersedes)
  BEGIN SELECT RAISE(ABORT, 'approved decisions are locked'); END;

CREATE TRIGGER decisions_closed_locked BEFORE UPDATE ON decisions
  WHEN OLD.status IN ('superseded', 'withdrawn')
  BEGIN SELECT RAISE(ABORT, 'closed decisions are locked'); END;

CREATE TRIGGER decisions_no_delete BEFORE DELETE ON decisions
  WHEN OLD.status IN ('approved', 'superseded')
  BEGIN SELECT RAISE(ABORT, 'approved decisions cannot be deleted'); END;

CREATE TRIGGER briefs_immutable BEFORE UPDATE ON briefs
  BEGIN SELECT RAISE(ABORT, 'brief versions are immutable'); END;
CREATE TRIGGER briefs_no_delete BEFORE DELETE ON briefs
  BEGIN SELECT RAISE(ABORT, 'brief versions cannot be deleted'); END;
CREATE TRIGGER revisions_immutable BEFORE UPDATE ON brand_revisions
  BEGIN SELECT RAISE(ABORT, 'revisions are immutable'); END;
CREATE TRIGGER revisions_no_delete BEFORE DELETE ON brand_revisions
  BEGIN SELECT RAISE(ABORT, 'revisions cannot be deleted'); END;
"""

JSON_FIELDS = ("values", "palette", "typography", "content_pillars")


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(8)}"


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self._conn() as c:
            c.execute("PRAGMA journal_mode=WAL")
            ver = c.execute("PRAGMA user_version").fetchone()[0]
            if ver == 0:
                c.executescript("BEGIN;" + SCHEMA + f"PRAGMA user_version={SCHEMA_VERSION}; COMMIT;")
            elif ver != SCHEMA_VERSION:
                raise RuntimeError(f"unsupported database schema version {ver}")

    def _conn(self):
        c = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return _Closing(c)

    # ---------- brands ----------
    @staticmethod
    def _brand_row(row):
        d = dict(row)
        for k in JSON_FIELDS:
            d[k] = json.loads(d[k])
        return d

    def list_brands(self):
        with self._conn() as c:
            rows = c.execute(
                "SELECT b.id, b.name, b.description, b.palette, b.updated_at, b.version,"
                " (SELECT count(*) FROM projects p WHERE p.brand_id = b.id) AS project_count"
                " FROM brands b ORDER BY b.name COLLATE NOCASE, b.id").fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["palette"] = json.loads(d["palette"])
            out.append(d)
        return out

    def get_brand(self, brand_id):
        with self._conn() as c:
            row = c.execute("SELECT * FROM brands WHERE id = ?", (brand_id,)).fetchone()
        if not row:
            raise NotFound("brand")
        return self._brand_row(row)

    def create_brand(self, fields):
        bid, ts = new_id("br"), now()
        cols = list(fields)
        vals = [json.dumps(fields[k]) if k in JSON_FIELDS else fields[k] for k in cols]
        sql = (f"INSERT INTO brands (id, {', '.join(_q(k) for k in cols)}, created_at, updated_at)"
               f" VALUES (?, {', '.join('?' for _ in cols)}, ?, ?)")
        with self._conn() as c:
            c.execute(sql, [bid, *vals, ts, ts])
        return self.get_brand(bid)

    def update_brand(self, brand_id, base_version, fields):
        """Optimistic concurrency: a stale base_version is rejected, never merged silently.
        The previous values of every changed field are kept in brand_revisions."""
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                row = c.execute("SELECT * FROM brands WHERE id = ?", (brand_id,)).fetchone()
                if not row:
                    raise NotFound("brand")
                cur = self._brand_row(row)
                if cur["version"] != base_version:
                    raise Conflict(f"brand changed since version {base_version}"
                                   f" (now {cur['version']}); reload before editing")
                changed = [k for k in fields if fields[k] != cur[k]]
                if not changed:
                    c.execute("ROLLBACK")
                    return cur, []
                ts = now()
                c.execute(
                    "INSERT INTO brand_revisions (brand_id, replaced_version, changed_fields,"
                    " previous_values, created_at) VALUES (?, ?, ?, ?, ?)",
                    (brand_id, cur["version"], json.dumps(changed),
                     json.dumps({k: cur[k] for k in changed}), ts))
                sets = ", ".join(f"{_q(k)} = ?" for k in changed)
                vals = [json.dumps(fields[k]) if k in JSON_FIELDS else fields[k] for k in changed]
                c.execute(f"UPDATE brands SET {sets}, version = version + 1, updated_at = ?"
                          " WHERE id = ? AND version = ?", [*vals, ts, brand_id, base_version])
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_brand(brand_id), changed

    def list_revisions(self, brand_id):
        self.get_brand(brand_id)
        with self._conn() as c:
            rows = c.execute(
                "SELECT id, replaced_version, changed_fields, previous_values, created_at"
                " FROM brand_revisions WHERE brand_id = ? ORDER BY id DESC", (brand_id,)).fetchall()
        return [{**dict(r), "changed_fields": json.loads(r["changed_fields"]),
                 "previous_values": json.loads(r["previous_values"])} for r in rows]

    # ---------- decisions (brand-scoped) ----------
    def list_decisions(self, brand_id):
        self.get_brand(brand_id)
        with self._conn() as c:
            rows = c.execute("SELECT * FROM decisions WHERE brand_id = ? ORDER BY created_at, id",
                             (brand_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_decision(self, brand_id, decision_id, c=None):
        if c is None:
            with self._conn() as c2:
                return self.get_decision(brand_id, decision_id, c2)
        row = c.execute("SELECT * FROM decisions WHERE id = ? AND brand_id = ?",
                        (decision_id, brand_id)).fetchone()
        if not row:
            raise NotFound("decision")
        return dict(row)

    def create_decision(self, brand_id, f):
        self.get_brand(brand_id)
        did, ts = new_id("dc"), now()
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                if f["supersedes"]:
                    old = self.get_decision(brand_id, f["supersedes"], c)  # brand-scoped
                    if old["status"] != "approved":
                        raise Conflict("only an approved decision can be superseded")
                c.execute(
                    "INSERT INTO decisions (id, brand_id, title, decision, rationale, status,"
                    " supersedes, created_at, approved_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (did, brand_id, f["title"], f["decision"], f["rationale"], f["status"],
                     f["supersedes"], ts, ts if f["status"] == "approved" else None, ts))
                if f["supersedes"]:
                    c.execute("UPDATE decisions SET status = 'superseded', superseded_by = ?,"
                              " updated_at = ? WHERE id = ? AND brand_id = ?",
                              (did, ts, f["supersedes"], brand_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_decision(brand_id, did)

    def update_decision(self, brand_id, decision_id, fields):
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                cur = self.get_decision(brand_id, decision_id, c)
                if cur["status"] != "proposed":
                    raise Conflict(f"a {cur['status']} decision cannot be edited;"
                                   " record a new decision that supersedes it")
                sets = ", ".join(f"{k} = ?" for k in fields)
                c.execute(f"UPDATE decisions SET {sets}, updated_at = ? WHERE id = ? AND brand_id = ?",
                          [*fields.values(), now(), decision_id, brand_id])
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_decision(brand_id, decision_id)

    def transition_decision(self, brand_id, decision_id, action):
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                cur = self.get_decision(brand_id, decision_id, c)
                if cur["status"] != "proposed":
                    raise Conflict(f"only proposed decisions can be {action}d")
                ts = now()
                if action == "approve":
                    c.execute("UPDATE decisions SET status='approved', approved_at=?, updated_at=?"
                              " WHERE id=? AND brand_id=?", (ts, ts, decision_id, brand_id))
                else:
                    c.execute("UPDATE decisions SET status='withdrawn', updated_at=?"
                              " WHERE id=? AND brand_id=?", (ts, decision_id, brand_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_decision(brand_id, decision_id)

    # ---------- projects (brand-scoped) ----------
    def list_projects(self, brand_id):
        self.get_brand(brand_id)
        with self._conn() as c:
            rows = c.execute(
                "SELECT p.*, (SELECT max(version) FROM briefs b WHERE b.project_id = p.id"
                " AND b.brand_id = p.brand_id) AS brief_version FROM projects p"
                " WHERE p.brand_id = ? ORDER BY p.updated_at DESC, p.id", (brand_id,)).fetchall()
        return [dict(r) for r in rows]

    def list_all_projects(self):
        with self._conn() as c:
            rows = c.execute(
                "SELECT p.id, p.brand_id, p.name, p.status, p.updated_at, b.name AS brand_name,"
                " (SELECT max(version) FROM briefs x WHERE x.project_id = p.id) AS brief_version"
                " FROM projects p JOIN brands b ON b.id = p.brand_id"
                " ORDER BY b.name COLLATE NOCASE, p.updated_at DESC").fetchall()
        return [dict(r) for r in rows]

    def get_project(self, brand_id, project_id):
        with self._conn() as c:
            row = c.execute("SELECT * FROM projects WHERE id = ? AND brand_id = ?",
                            (project_id, brand_id)).fetchone()
        if not row:
            raise NotFound("project")
        return dict(row)

    def create_project(self, brand_id, f):
        self.get_brand(brand_id)
        pid, ts = new_id("pr"), now()
        with self._conn() as c:
            c.execute("INSERT INTO projects (id, brand_id, name, summary, status, creative_direction,"
                      " created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                      (pid, brand_id, f["name"], f["summary"], f["status"], f["creative_direction"], ts, ts))
        return self.get_project(brand_id, pid)

    def update_project(self, brand_id, project_id, fields):
        self.get_project(brand_id, project_id)
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self._conn() as c:
            c.execute(f"UPDATE projects SET {sets}, updated_at = ? WHERE id = ? AND brand_id = ?",
                      [*fields.values(), now(), project_id, brand_id])
        return self.get_project(brand_id, project_id)

    # ---------- briefs (versioned, append-only) ----------
    def list_briefs(self, brand_id, project_id):
        self.get_project(brand_id, project_id)
        with self._conn() as c:
            rows = c.execute("SELECT * FROM briefs WHERE project_id = ? AND brand_id = ?"
                             " ORDER BY version DESC", (project_id, brand_id)).fetchall()
        return [dict(r) for r in rows]

    def add_brief(self, brand_id, project_id, f):
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                if not c.execute("SELECT 1 FROM projects WHERE id = ? AND brand_id = ?",
                                 (project_id, brand_id)).fetchone():
                    raise NotFound("project")
                ver = c.execute("SELECT coalesce(max(version), 0) + 1 FROM briefs WHERE project_id = ?",
                                (project_id,)).fetchone()[0]
                ts = now()
                cols = list(v.BRIEF_FIELDS)
                c.execute(f"INSERT INTO briefs (project_id, brand_id, version, {', '.join(cols)}, created_at)"
                          f" VALUES (?, ?, ?, {', '.join('?' for _ in cols)}, ?)",
                          [project_id, brand_id, ver, *[f[k] for k in cols], ts])
                c.execute("UPDATE projects SET updated_at = ? WHERE id = ? AND brand_id = ?",
                          (ts, project_id, brand_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.list_briefs(brand_id, project_id)[0]

    # ---------- founder preferences (not brand data) ----------
    def get_founder_prefs(self):
        with self._conn() as c:
            row = c.execute("SELECT * FROM founder_preferences WHERE id = 1").fetchone()
        if not row:
            return {k: "" for k in v.FOUNDER_PREF_FIELDS} | {"updated_at": None}
        d = dict(row)
        d.pop("id")
        return d

    def set_founder_prefs(self, f):
        with self._conn() as c:
            c.execute("INSERT INTO founder_preferences (id, working_style, taste_notes,"
                      " review_preferences, updated_at) VALUES (1, ?, ?, ?, ?)"
                      " ON CONFLICT(id) DO UPDATE SET working_style=excluded.working_style,"
                      " taste_notes=excluded.taste_notes, review_preferences=excluded.review_preferences,"
                      " updated_at=excluded.updated_at",
                      (f["working_style"], f["taste_notes"], f["review_preferences"], now()))
        return self.get_founder_prefs()

    def dump(self):
        """Full deterministic dump, used by tests to prove rejected requests change nothing."""
        with self._conn() as c:
            return "\n".join(c.iterdump())


def _q(col):
    # Column names come only from the fixed schema in validation.py, never from requests.
    assert col in v.BRAND_FIELDS, col
    return f'"{col}"'


class _Closing:
    def __init__(self, c):
        self.c = c

    def __enter__(self):
        return self.c

    def __exit__(self, *exc):
        self.c.close()
        return False

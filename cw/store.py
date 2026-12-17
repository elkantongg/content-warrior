"""SQLite store. Authoritative state for brands, projects, briefs and decisions.

Isolation is enforced here and in the schema, not in the frontend:
- every project/decision/brief query is scoped by an explicit brand_id;
- composite foreign keys make a brief or a superseding decision reference only rows of the
  same brand;
- triggers forbid moving a project or decision to another brand, mutating approved decisions,
  and editing or deleting brief versions and brand revisions.
All SQL is parameterised.
"""
import hashlib
import json
import secrets
import sqlite3
import time
from datetime import datetime, timezone

from . import validation as v

SCHEMA_VERSION = 28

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

# v2 (W1b): project versions (optimistic concurrency), persisted hashed sessions and launch codes,
# reference uploads, assets, analysis jobs and evidence. Every media row carries brand_id and
# project_id, and composite foreign keys tie it to a project of the same brand.
MIGRATION_V2 = """
ALTER TABLE projects ADD COLUMN version INTEGER NOT NULL DEFAULT 1;

CREATE TABLE sessions (
  token_hash TEXT PRIMARY KEY CHECK (length(token_hash) = 64),
  csrf TEXT NOT NULL,
  expires REAL NOT NULL
);
CREATE TABLE launch_codes (
  code_hash TEXT PRIMARY KEY CHECK (length(code_hash) = 64),
  expires REAL NOT NULL
);

CREATE TABLE uploads (
  id TEXT PRIMARY KEY CHECK (id GLOB 'up_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  original_filename TEXT NOT NULL,
  declared_bytes INTEGER NOT NULL,
  received_bytes INTEGER NOT NULL DEFAULT 0,
  state TEXT NOT NULL CHECK (state IN ('receiving', 'completed', 'failed')),
  error TEXT,
  asset_id TEXT,
  created_at TEXT NOT NULL,
  finished_at TEXT,
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX uploads_project ON uploads(brand_id, project_id);

CREATE TABLE assets (
  id TEXT PRIMARY KEY CHECK (id GLOB 'as_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'reference_video' CHECK (kind = 'reference_video'),
  original_filename TEXT NOT NULL,
  storage_name TEXT NOT NULL CHECK (storage_name IN ('original.mp4', 'original.mov')),
  container TEXT NOT NULL CHECK (container IN ('mp4', 'mov')),
  bytes INTEGER NOT NULL CHECK (bytes > 0),
  sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
  media TEXT NOT NULL,
  authorisation TEXT NOT NULL,
  authorised_at TEXT NOT NULL,
  upload_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (id, brand_id, project_id),
  UNIQUE (project_id, sha256),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX assets_project ON assets(brand_id, project_id);
CREATE TRIGGER assets_immutable BEFORE UPDATE ON assets
  BEGIN SELECT RAISE(ABORT, 'asset records are immutable'); END;

CREATE TABLE jobs (
  id TEXT PRIMARY KEY CHECK (id GLOB 'jb_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('queued', 'processing', 'completed', 'failed', 'cancelled')),
  stages_done TEXT NOT NULL DEFAULT '[]',
  stage TEXT,
  error TEXT,
  cancel_requested INTEGER NOT NULL DEFAULT 0,
  params TEXT NOT NULL,
  analysis_version TEXT,
  summary TEXT,
  resources TEXT,
  created_at TEXT NOT NULL,
  started_at TEXT,
  finished_at TEXT,
  UNIQUE (id, asset_id),
  FOREIGN KEY (asset_id, brand_id, project_id) REFERENCES assets(id, brand_id, project_id)
);
CREATE INDEX jobs_asset ON jobs(asset_id);
CREATE UNIQUE INDEX jobs_one_active ON jobs(asset_id) WHERE state IN ('queued', 'processing');
CREATE TRIGGER jobs_terminal_locked BEFORE UPDATE ON jobs
  WHEN OLD.state IN ('completed', 'failed', 'cancelled')
  BEGIN SELECT RAISE(ABORT, 'finished jobs are locked'); END;
CREATE TRIGGER jobs_scope_immutable BEFORE UPDATE OF brand_id, project_id, asset_id ON jobs
  BEGIN SELECT RAISE(ABORT, 'job scope is immutable'); END;

CREATE TABLE evidence (
  id INTEGER PRIMARY KEY,
  ref TEXT NOT NULL,
  job_id TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  type TEXT NOT NULL,
  t_start REAL NOT NULL,
  t_end REAL NOT NULL,
  frames TEXT,
  value TEXT NOT NULL,
  method TEXT NOT NULL,
  uncertainty TEXT,
  UNIQUE (job_id, ref),
  FOREIGN KEY (job_id, asset_id) REFERENCES jobs(id, asset_id),
  FOREIGN KEY (asset_id, brand_id, project_id) REFERENCES assets(id, brand_id, project_id)
);
CREATE INDEX evidence_job ON evidence(job_id);
CREATE TRIGGER evidence_immutable BEFORE UPDATE ON evidence
  BEGIN SELECT RAISE(ABORT, 'evidence is immutable'); END;
CREATE TRIGGER evidence_no_delete BEFORE DELETE ON evidence
  BEGIN SELECT RAISE(ABORT, 'evidence cannot be deleted'); END;
"""

# v3 (W1c): measured analysis-output size per job (storage accounting), creative directions per
# project (draft -> approved -> superseded, with an append-only revision history) and founder
# annotations on reference shots. Every row carries brand_id and project_id; composite foreign keys
# tie it to a project, asset and job of the same brand. Directions never touch the brands table.
MIGRATION_V3 = """
CREATE TABLE job_storage (
  job_id TEXT PRIMARY KEY REFERENCES jobs(id),
  bytes INTEGER NOT NULL CHECK (bytes >= 0),
  measured_at TEXT NOT NULL
);

CREATE TABLE directions (
  id TEXT PRIMARY KEY CHECK (id GLOB 'cd_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  number INTEGER NOT NULL CHECK (number >= 1),
  status TEXT NOT NULL CHECK (status IN ('draft', 'approved', 'superseded', 'discarded')),
  revision INTEGER NOT NULL DEFAULT 1,
  choices TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  evidence_links TEXT NOT NULL DEFAULT '[]',
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  supersedes TEXT,
  superseded_by TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  approved_at TEXT,
  UNIQUE (id, brand_id, project_id),
  UNIQUE (project_id, number),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (supersedes, brand_id, project_id) REFERENCES directions(id, brand_id, project_id)
);
CREATE UNIQUE INDEX directions_one_draft ON directions(project_id) WHERE status = 'draft';
CREATE UNIQUE INDEX directions_one_approved ON directions(project_id) WHERE status = 'approved';
CREATE TRIGGER directions_scope_immutable BEFORE UPDATE OF brand_id, project_id, number ON directions
  BEGIN SELECT RAISE(ABORT, 'direction scope is immutable'); END;
-- An approved direction changes only by being superseded; its content never changes.
CREATE TRIGGER directions_approved_locked BEFORE UPDATE ON directions
  WHEN OLD.status = 'approved' AND NOT (
    NEW.status = 'superseded' AND NEW.superseded_by IS NOT NULL
    AND NEW.choices IS OLD.choices AND NEW.note IS OLD.note AND NEW.evidence_links IS OLD.evidence_links
    AND NEW.revision IS OLD.revision AND NEW.approved_at IS OLD.approved_at AND NEW.supersedes IS OLD.supersedes)
  BEGIN SELECT RAISE(ABORT, 'approved directions are locked'); END;
CREATE TRIGGER directions_closed_locked BEFORE UPDATE ON directions
  WHEN OLD.status IN ('superseded', 'discarded')
  BEGIN SELECT RAISE(ABORT, 'closed directions are locked'); END;
CREATE TRIGGER directions_no_delete BEFORE DELETE ON directions
  BEGIN SELECT RAISE(ABORT, 'directions cannot be deleted'); END;

CREATE TABLE direction_revisions (
  id INTEGER PRIMARY KEY,
  direction_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'saved', 'approved', 'superseded', 'discarded', 'promoted')),
  status TEXT NOT NULL,
  choices TEXT NOT NULL,
  note TEXT NOT NULL,
  evidence_links TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY (direction_id, brand_id, project_id) REFERENCES directions(id, brand_id, project_id)
);
CREATE INDEX direction_revisions_dir ON direction_revisions(direction_id);
CREATE TRIGGER direction_revisions_immutable BEFORE UPDATE ON direction_revisions
  BEGIN SELECT RAISE(ABORT, 'direction history is immutable'); END;
CREATE TRIGGER direction_revisions_no_delete BEFORE DELETE ON direction_revisions
  BEGIN SELECT RAISE(ABORT, 'direction history cannot be deleted'); END;

CREATE TABLE annotations (
  id TEXT PRIMARY KEY CHECK (id GLOB 'an_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  asset_id TEXT NOT NULL,
  job_id TEXT NOT NULL,
  shot_ref TEXT,
  t_s REAL NOT NULL CHECK (t_s >= 0),
  kind TEXT NOT NULL CHECK (kind IN ('note', 'keep', 'avoid')),
  text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 2000),
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  retracted_at TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (asset_id, brand_id, project_id) REFERENCES assets(id, brand_id, project_id),
  FOREIGN KEY (job_id, asset_id) REFERENCES jobs(id, asset_id)
);
CREATE INDEX annotations_project ON annotations(brand_id, project_id);
CREATE TRIGGER annotations_immutable BEFORE UPDATE ON annotations
  WHEN NOT (OLD.retracted_at IS NULL AND NEW.retracted_at IS NOT NULL AND NEW.text IS OLD.text
            AND NEW.t_s IS OLD.t_s AND NEW.kind IS OLD.kind AND NEW.shot_ref IS OLD.shot_ref
            AND NEW.asset_id IS OLD.asset_id AND NEW.job_id IS OLD.job_id AND NEW.brand_id IS OLD.brand_id
            AND NEW.project_id IS OLD.project_id)
  BEGIN SELECT RAISE(ABORT, 'annotations are immutable (they can only be retracted)'); END;
CREATE TRIGGER annotations_no_delete BEFORE DELETE ON annotations
  BEGIN SELECT RAISE(ABORT, 'annotations cannot be deleted'); END;
"""


# v4 (W1d): production plans. One document per plan version (treatment, script, storyboard, shot
# list, schedule as linked sections), pinned source versions, draft -> approved -> superseded with an
# append-only history; storyboard images uploaded by the founder. Plans never touch brands, briefs
# or directions.
MIGRATION_V4 = """
CREATE TABLE plans (
  id TEXT PRIMARY KEY CHECK (id GLOB 'pl_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  number INTEGER NOT NULL CHECK (number >= 1),
  status TEXT NOT NULL CHECK (status IN ('draft', 'approved', 'superseded', 'discarded')),
  revision INTEGER NOT NULL DEFAULT 1,
  deliverables TEXT NOT NULL,
  content TEXT NOT NULL,
  sources TEXT NOT NULL,
  supersedes TEXT,
  superseded_by TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  approved_at TEXT,
  UNIQUE (id, brand_id, project_id),
  UNIQUE (project_id, number),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (supersedes, brand_id, project_id) REFERENCES plans(id, brand_id, project_id)
);
CREATE UNIQUE INDEX plans_one_draft ON plans(project_id) WHERE status = 'draft';
CREATE UNIQUE INDEX plans_one_approved ON plans(project_id) WHERE status = 'approved';
CREATE TRIGGER plans_scope_immutable BEFORE UPDATE OF brand_id, project_id, number ON plans
  BEGIN SELECT RAISE(ABORT, 'plan scope is immutable'); END;
CREATE TRIGGER plans_approved_locked BEFORE UPDATE ON plans
  WHEN OLD.status = 'approved' AND NOT (
    NEW.status = 'superseded' AND NEW.superseded_by IS NOT NULL
    AND NEW.content IS OLD.content AND NEW.deliverables IS OLD.deliverables AND NEW.sources IS OLD.sources
    AND NEW.revision IS OLD.revision AND NEW.approved_at IS OLD.approved_at AND NEW.supersedes IS OLD.supersedes)
  BEGIN SELECT RAISE(ABORT, 'approved plans are locked'); END;
CREATE TRIGGER plans_closed_locked BEFORE UPDATE ON plans
  WHEN OLD.status IN ('superseded', 'discarded')
  BEGIN SELECT RAISE(ABORT, 'closed plans are locked'); END;
CREATE TRIGGER plans_no_delete BEFORE DELETE ON plans
  BEGIN SELECT RAISE(ABORT, 'plans cannot be deleted'); END;

CREATE TABLE plan_revisions (
  id INTEGER PRIMARY KEY,
  plan_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'saved', 'repinned', 'approved', 'superseded', 'discarded')),
  status TEXT NOT NULL,
  deliverables TEXT NOT NULL,
  content TEXT NOT NULL,
  sources TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY (plan_id, brand_id, project_id) REFERENCES plans(id, brand_id, project_id)
);
CREATE INDEX plan_revisions_plan ON plan_revisions(plan_id);
CREATE TRIGGER plan_revisions_immutable BEFORE UPDATE ON plan_revisions
  BEGIN SELECT RAISE(ABORT, 'plan history is immutable'); END;
CREATE TRIGGER plan_revisions_no_delete BEFORE DELETE ON plan_revisions
  BEGIN SELECT RAISE(ABORT, 'plan history cannot be deleted'); END;

CREATE TABLE board_images (
  id TEXT PRIMARY KEY CHECK (id GLOB 'im_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  bytes INTEGER NOT NULL CHECK (bytes > 0),
  width INTEGER NOT NULL,
  height INTEGER NOT NULL,
  mime TEXT NOT NULL CHECK (mime IN ('image/png', 'image/jpeg')),
  original_filename TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  created_at TEXT NOT NULL,
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE TRIGGER board_images_immutable BEFORE UPDATE ON board_images
  BEGIN SELECT RAISE(ABORT, 'images are immutable'); END;
CREATE TRIGGER board_images_no_delete BEFORE DELETE ON board_images
  BEGIN SELECT RAISE(ABORT, 'images cannot be deleted'); END;
"""


# v5 (W1e): AI proposal requests (manual bridge) and imported proposals. Proposals never write into a
# plan; accepting one goes through the normal plan save path. 'proposal_accepted' joins plan history.
MIGRATION_V5 = """
CREATE TABLE ai_requests (
  id TEXT PRIMARY KEY CHECK (id GLOB 'rq_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  plan_id TEXT NOT NULL,
  plan_revision INTEGER NOT NULL,
  task TEXT NOT NULL,
  request_text TEXT NOT NULL,
  selection TEXT NOT NULL,
  context TEXT NOT NULL,
  section_hashes TEXT NOT NULL,
  package_sha256 TEXT NOT NULL,
  package_bytes INTEGER NOT NULL,
  mode TEXT NOT NULL DEFAULT 'manual_bridge' CHECK (mode = 'manual_bridge'),
  created_at TEXT NOT NULL,
  UNIQUE (id, brand_id, project_id),
  FOREIGN KEY (plan_id, brand_id, project_id) REFERENCES plans(id, brand_id, project_id)
);
CREATE TRIGGER ai_requests_immutable BEFORE UPDATE ON ai_requests
  BEGIN SELECT RAISE(ABORT, 'requests are immutable'); END;
CREATE TRIGGER ai_requests_no_delete BEFORE DELETE ON ai_requests
  BEGIN SELECT RAISE(ABORT, 'requests cannot be deleted'); END;

CREATE TABLE proposals (
  id TEXT PRIMARY KEY CHECK (id GLOB 'pp_[0-9a-f]*' AND length(id) = 19),
  request_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('invalid', 'proposed', 'accepted', 'rejected')),
  raw_text TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  declared_runtime TEXT NOT NULL,
  parsed TEXT,
  errors TEXT NOT NULL DEFAULT '[]',
  warnings TEXT NOT NULL DEFAULT '[]',
  accepted TEXT,
  accepted_plan_revision INTEGER,
  created_at TEXT NOT NULL,
  closed_at TEXT,
  FOREIGN KEY (request_id, brand_id, project_id) REFERENCES ai_requests(id, brand_id, project_id)
);
CREATE INDEX proposals_project ON proposals(brand_id, project_id);
CREATE TRIGGER proposals_content_immutable BEFORE UPDATE OF id, request_id, brand_id, project_id, raw_text, raw_sha256,
  declared_runtime, parsed, errors, warnings, created_at ON proposals
  BEGIN SELECT RAISE(ABORT, 'proposal content is immutable'); END;
CREATE TRIGGER proposals_closed_locked BEFORE UPDATE ON proposals
  WHEN OLD.status <> 'proposed' OR NEW.status NOT IN ('accepted', 'rejected')
  BEGIN SELECT RAISE(ABORT, 'only an open proposal can be accepted or rejected, once'); END;
CREATE TRIGGER proposals_no_delete BEFORE DELETE ON proposals
  BEGIN SELECT RAISE(ABORT, 'proposals cannot be deleted'); END;

-- plan history gains 'proposal_accepted' (SQLite cannot alter a CHECK: rebuild the table, same rows).
ALTER TABLE plan_revisions RENAME TO plan_revisions_v4;
CREATE TABLE plan_revisions (
  id INTEGER PRIMARY KEY,
  plan_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'saved', 'repinned', 'approved', 'superseded', 'discarded',
                                         'proposal_accepted')),
  status TEXT NOT NULL,
  deliverables TEXT NOT NULL,
  content TEXT NOT NULL,
  sources TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY (plan_id, brand_id, project_id) REFERENCES plans(id, brand_id, project_id)
);
INSERT INTO plan_revisions SELECT * FROM plan_revisions_v4;
DROP TRIGGER plan_revisions_immutable;
DROP TRIGGER plan_revisions_no_delete;
DROP TABLE plan_revisions_v4;
CREATE INDEX plan_revisions_plan_v5 ON plan_revisions(plan_id);
CREATE TRIGGER plan_revisions_immutable BEFORE UPDATE ON plan_revisions
  BEGIN SELECT RAISE(ABORT, 'plan history is immutable'); END;
CREATE TRIGGER plan_revisions_no_delete BEFORE DELETE ON plan_revisions
  BEGIN SELECT RAISE(ABORT, 'plan history cannot be deleted'); END;
"""

# v6 (W1.5): a workspace IS a brand record (every creative row is already brand-scoped). Adds only the
# workspace colour/icon and the UI state (active/previous workspace, last route per workspace). No
# creative data is copied or moved. Existing brands get distinct colours from a fixed palette.
MIGRATION_V6 = """
ALTER TABLE brands ADD COLUMN ws_color TEXT NOT NULL DEFAULT '#3D5A80'
  CHECK (length(ws_color) = 7 AND ws_color GLOB '#[0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f][0-9A-Fa-f]');
ALTER TABLE brands ADD COLUMN ws_icon TEXT NOT NULL DEFAULT 'monogram'
  CHECK (ws_icon IN ('monogram','spark','chart','quote','bag','camera','person','bolt','leaf','globe'));
UPDATE brands SET ws_color = CASE (rowid % 8) WHEN 0 THEN '#3D5A80' WHEN 1 THEN '#B5523B' WHEN 2 THEN '#2E7D5B'
  WHEN 3 THEN '#7A4E9E' WHEN 4 THEN '#C08A1E' WHEN 5 THEN '#1F7A8C' WHEN 6 THEN '#A23B6B' ELSE '#4F5D2F' END;
CREATE TABLE ui_state (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  active_workspace TEXT REFERENCES brands(id),
  previous_workspace TEXT REFERENCES brands(id),
  updated_at TEXT NOT NULL
);
CREATE TABLE workspace_ui (
  brand_id TEXT PRIMARY KEY REFERENCES brands(id),
  last_route TEXT NOT NULL CHECK (length(last_route) BETWEEN 2 AND 300 AND substr(last_route, 1, 2) = '#/'),
  updated_at TEXT NOT NULL
);
"""

# v7 (W1f): per-workspace conversations (optional project), their messages, the founder's rejected-op
# memory, and ai_requests gains mode 'integrated' plus an optional conversation link. ai_requests is
# rebuilt with the same rows (SQLite cannot alter a CHECK); FKs are deferred to commit for the swap.
MIGRATION_V7 = """
PRAGMA defer_foreign_keys = ON;
CREATE TABLE conversations (
  id TEXT PRIMARY KEY CHECK (id GLOB 'cv_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  project_id TEXT,
  title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 120),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (id, brand_id),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX conversations_ws ON conversations(brand_id, updated_at);
CREATE TRIGGER conversations_no_delete BEFORE DELETE ON conversations
  BEGIN SELECT RAISE(ABORT, 'conversations cannot be deleted'); END;
CREATE TRIGGER conversations_scope_fixed BEFORE UPDATE OF id, brand_id, project_id, created_at ON conversations
  BEGIN SELECT RAISE(ABORT, 'a conversation keeps its workspace and project'); END;

CREATE TABLE messages (
  id TEXT PRIMARY KEY CHECK (id GLOB 'ms_[0-9a-f]*' AND length(id) = 19),
  conversation_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
  assistance TEXT NOT NULL CHECK (assistance IN ('discuss', 'propose')),
  task TEXT,
  text TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('stored', 'not_sent', 'ok', 'failed')),
  error TEXT,
  runtime TEXT,
  usage TEXT,
  context_sha256 TEXT,
  context_bytes INTEGER,
  request_id TEXT,
  proposal_id TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
CREATE INDEX messages_conv ON messages(conversation_id, created_at);
CREATE TRIGGER messages_immutable BEFORE UPDATE ON messages
  BEGIN SELECT RAISE(ABORT, 'messages are immutable'); END;
CREATE TRIGGER messages_no_delete BEFORE DELETE ON messages
  BEGIN SELECT RAISE(ABORT, 'messages cannot be deleted'); END;

CREATE TABLE rejected_ops (
  id INTEGER PRIMARY KEY,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  proposal_id TEXT NOT NULL REFERENCES proposals(id),
  op TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (brand_id, project_id, fingerprint),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE TRIGGER rejected_ops_no_delete BEFORE DELETE ON rejected_ops
  BEGIN SELECT RAISE(ABORT, 'rejections cannot be deleted'); END;

-- copy the rows aside, drop the table, recreate it, copy back: re-inserting the parent rows clears the deferred
-- FK violations the drop counted for proposals (rows inserted before the drop would not).
CREATE TEMP TABLE ai_requests_copy AS SELECT * FROM ai_requests;
DROP TABLE ai_requests;
CREATE TABLE ai_requests (
  id TEXT PRIMARY KEY CHECK (id GLOB 'rq_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  plan_id TEXT NOT NULL,
  plan_revision INTEGER NOT NULL,
  task TEXT NOT NULL,
  request_text TEXT NOT NULL,
  selection TEXT NOT NULL,
  context TEXT NOT NULL,
  section_hashes TEXT NOT NULL,
  package_sha256 TEXT NOT NULL,
  package_bytes INTEGER NOT NULL,
  mode TEXT NOT NULL DEFAULT 'manual_bridge' CHECK (mode IN ('manual_bridge', 'integrated')),
  created_at TEXT NOT NULL,
  conversation_id TEXT,
  UNIQUE (id, brand_id, project_id),
  FOREIGN KEY (plan_id, brand_id, project_id) REFERENCES plans(id, brand_id, project_id),
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
INSERT INTO ai_requests (id, brand_id, project_id, plan_id, plan_revision, task, request_text, selection, context,
  section_hashes, package_sha256, package_bytes, mode, created_at)
  SELECT id, brand_id, project_id, plan_id, plan_revision, task, request_text, selection, context, section_hashes,
  package_sha256, package_bytes, mode, created_at FROM ai_requests_copy;
DROP TABLE ai_requests_copy;
CREATE TRIGGER ai_requests_immutable BEFORE UPDATE ON ai_requests
  BEGIN SELECT RAISE(ABORT, 'requests are immutable'); END;
CREATE TRIGGER ai_requests_no_delete BEFORE DELETE ON ai_requests
  BEGIN SELECT RAISE(ABORT, 'requests cannot be deleted'); END;
"""

# v8 (W2-A): Production Office foundations. Founder-recorded delegation records with an immutable revision history, and
# project production tasks with an immutable event log. Additive only: no existing table or row changes.
MIGRATION_V8 = """
CREATE TABLE delegations (
  id TEXT PRIMARY KEY CHECK (id GLOB 'dl_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  project_id TEXT,
  responsibility TEXT NOT NULL,
  task TEXT NOT NULL DEFAULT '',
  mode TEXT NOT NULL CHECK (mode IN ('retained', 'shared', 'delegated')),
  assignee_kind TEXT NOT NULL CHECK (assignee_kind IN ('founder', 'role', 'collaborator')),
  assignee TEXT NOT NULL,
  operations TEXT NOT NULL DEFAULT '[]',
  scope TEXT,
  inputs TEXT NOT NULL DEFAULT '[]',
  deliverables TEXT NOT NULL DEFAULT '[]',
  approval TEXT NOT NULL CHECK (approval IN ('each_change', 'deliverable')),
  status TEXT NOT NULL CHECK (status IN ('active', 'ended')),
  version INTEGER NOT NULL DEFAULT 1,
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (id, brand_id),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  CHECK (responsibility <> 'final_approval' OR mode = 'retained'),
  CHECK ((mode = 'retained') = (assignee_kind = 'founder'))
);
CREATE UNIQUE INDEX delegations_one_active ON delegations(brand_id, ifnull(project_id, ''), responsibility) WHERE status = 'active';
CREATE TRIGGER delegations_scope_fixed BEFORE UPDATE OF id, brand_id, project_id, responsibility, created_at, source ON delegations
  BEGIN SELECT RAISE(ABORT, 'a delegation keeps its workspace, project and responsibility'); END;
CREATE TRIGGER delegations_ended_locked BEFORE UPDATE ON delegations WHEN OLD.status = 'ended'
  BEGIN SELECT RAISE(ABORT, 'ended delegations are locked'); END;
CREATE TRIGGER delegations_no_delete BEFORE DELETE ON delegations
  BEGIN SELECT RAISE(ABORT, 'delegations cannot be deleted'); END;

CREATE TABLE delegation_revisions (
  id INTEGER PRIMARY KEY,
  delegation_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'revised', 'reclaimed', 'ended')),
  snapshot TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  actor TEXT NOT NULL DEFAULT 'founder' CHECK (actor = 'founder'),
  created_at TEXT NOT NULL,
  UNIQUE (delegation_id, version),
  FOREIGN KEY (delegation_id, brand_id) REFERENCES delegations(id, brand_id)
);
CREATE TRIGGER delegation_revisions_immutable BEFORE UPDATE ON delegation_revisions
  BEGIN SELECT RAISE(ABORT, 'delegation history is immutable'); END;
CREATE TRIGGER delegation_revisions_no_delete BEFORE DELETE ON delegation_revisions
  BEGIN SELECT RAISE(ABORT, 'delegation history cannot be deleted'); END;

CREATE TABLE office_tasks (
  id TEXT PRIMARY KEY CHECK (id GLOB 'ot_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  responsibility TEXT NOT NULL,
  title TEXT NOT NULL CHECK (length(title) BETWEEN 1 AND 160),
  description TEXT NOT NULL DEFAULT '',
  depends_on TEXT NOT NULL DEFAULT '[]',
  inputs TEXT NOT NULL DEFAULT '[]',
  deliverables TEXT NOT NULL DEFAULT '[]',
  handoff TEXT,
  review_note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'handed_off', 'changes_requested', 'approved', 'cancelled')),
  version INTEGER NOT NULL DEFAULT 1,
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (id, brand_id, project_id),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX office_tasks_project ON office_tasks(brand_id, project_id);
CREATE TRIGGER office_tasks_scope_fixed BEFORE UPDATE OF id, brand_id, project_id, created_at, source ON office_tasks
  BEGIN SELECT RAISE(ABORT, 'a task keeps its workspace and project'); END;
CREATE TRIGGER office_tasks_closed_locked BEFORE UPDATE ON office_tasks WHEN OLD.status IN ('approved', 'cancelled')
  BEGIN SELECT RAISE(ABORT, 'approved and cancelled tasks are locked'); END;
CREATE TRIGGER office_tasks_no_delete BEFORE DELETE ON office_tasks
  BEGIN SELECT RAISE(ABORT, 'tasks cannot be deleted'); END;

CREATE TABLE office_task_events (
  id INTEGER PRIMARY KEY,
  task_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  version INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'edited', 'input_provided', 'started', 'handed_off', 'approved',
    'changes_requested', 'completed', 'cancelled')),
  from_status TEXT,
  to_status TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  snapshot TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'founder' CHECK (actor = 'founder'),
  created_at TEXT NOT NULL,
  FOREIGN KEY (task_id, brand_id, project_id) REFERENCES office_tasks(id, brand_id, project_id)
);
CREATE INDEX office_task_events_task ON office_task_events(task_id);
CREATE TRIGGER office_task_events_immutable BEFORE UPDATE ON office_task_events
  BEGIN SELECT RAISE(ABORT, 'task history is immutable'); END;
CREATE TRIGGER office_task_events_no_delete BEFORE DELETE ON office_task_events
  BEGIN SELECT RAISE(ABORT, 'task history cannot be deleted'); END;
"""

# v9 (W3-B): Editing Studio records. Resolve stays the authoritative timeline: these tables hold the binding of a CW project
# to ONE bridge-registered Resolve project, immutable snapshots (evidence of what was read), the observed revision history,
# execution history of explicit founder operations and verified render deliverables. Nothing here can rebuild a timeline.
MIGRATION_V9 = """
CREATE TABLE edit_bindings (
  id TEXT PRIMARY KEY CHECK (id GLOB 'eb_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  bridge_root TEXT NOT NULL,
  bridge_project_id TEXT NOT NULL UNIQUE,
  resolve_name TEXT NOT NULL,
  resolve_uid TEXT,
  timeline TEXT,
  version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (brand_id, project_id),
  UNIQUE (id, brand_id, project_id),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE TRIGGER edit_bindings_identity_fixed BEFORE UPDATE OF id, brand_id, project_id, bridge_root, bridge_project_id,
  resolve_name, resolve_uid, created_at ON edit_bindings
  BEGIN SELECT RAISE(ABORT, 'a binding keeps its workspace, project and Resolve project'); END;
CREATE TRIGGER edit_bindings_no_delete BEFORE DELETE ON edit_bindings
  BEGIN SELECT RAISE(ABORT, 'bindings cannot be deleted'); END;

CREATE TABLE edit_snapshots (
  id INTEGER PRIMARY KEY,
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  timeline TEXT NOT NULL,
  revision TEXT NOT NULL CHECK (length(revision) = 64),
  snapshot TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE (binding_id, timeline, revision),
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE TRIGGER edit_snapshots_immutable BEFORE UPDATE ON edit_snapshots
  BEGIN SELECT RAISE(ABORT, 'snapshots are immutable'); END;
CREATE TRIGGER edit_snapshots_no_delete BEFORE DELETE ON edit_snapshots
  BEGIN SELECT RAISE(ABORT, 'snapshots cannot be deleted'); END;

CREATE TABLE edit_revision_log (
  id INTEGER PRIMARY KEY,
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  timeline TEXT NOT NULL,
  revision TEXT NOT NULL,
  prev_revision TEXT,
  source TEXT NOT NULL CHECK (source IN ('initial', 'cw_op', 'external')),
  op_id TEXT,
  diff TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX edit_revision_log_tl ON edit_revision_log(binding_id, timeline);
CREATE TRIGGER edit_revision_log_immutable BEFORE UPDATE ON edit_revision_log
  BEGIN SELECT RAISE(ABORT, 'revision history is immutable'); END;
CREATE TRIGGER edit_revision_log_no_delete BEFORE DELETE ON edit_revision_log
  BEGIN SELECT RAISE(ABORT, 'revision history cannot be deleted'); END;

CREATE TABLE edit_ops (
  id TEXT PRIMARY KEY CHECK (id GLOB 'eo_[0-9a-f]*' AND length(id) = 19),
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  request_id TEXT NOT NULL UNIQUE,
  op TEXT NOT NULL,
  timeline TEXT,
  args TEXT NOT NULL,
  digest TEXT NOT NULL,
  expected_revision TEXT,
  confirmation TEXT NOT NULL DEFAULT '{}',
  task_id TEXT,
  status TEXT NOT NULL CHECK (status IN ('pending', 'done', 'refused', 'failed', 'cancelled', 'needs_reconciliation', 'reconciled')),
  http_status INTEGER,
  result TEXT,
  error TEXT,
  result_revision TEXT,
  bridge_instance TEXT,
  actor TEXT NOT NULL DEFAULT 'founder' CHECK (actor = 'founder'),
  created_at TEXT NOT NULL,
  finished_at TEXT,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX edit_ops_binding ON edit_ops(binding_id);
CREATE TRIGGER edit_ops_request_fixed BEFORE UPDATE OF id, binding_id, brand_id, project_id, request_id, op, timeline, args,
  digest, expected_revision, confirmation, task_id, actor, created_at ON edit_ops
  BEGIN SELECT RAISE(ABORT, 'an operation request is immutable'); END;
CREATE TRIGGER edit_ops_outcome_once BEFORE UPDATE ON edit_ops
  WHEN NOT (OLD.status = 'pending' OR (OLD.status = 'needs_reconciliation' AND NEW.status = 'reconciled'
            AND NEW.result IS OLD.result AND NEW.error IS OLD.error AND NEW.http_status IS OLD.http_status))
  BEGIN SELECT RAISE(ABORT, 'an operation outcome is recorded once'); END;
CREATE TRIGGER edit_ops_no_delete BEFORE DELETE ON edit_ops
  BEGIN SELECT RAISE(ABORT, 'operations cannot be deleted'); END;

CREATE TABLE edit_deliverables (
  id TEXT PRIMARY KEY CHECK (id GLOB 'ed_[0-9a-f]*' AND length(id) = 19),
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  op_id TEXT NOT NULL UNIQUE,
  timeline TEXT NOT NULL,
  revision TEXT NOT NULL,
  file_name TEXT NOT NULL,
  bytes INTEGER NOT NULL CHECK (bytes > 0),
  sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
  verification TEXT NOT NULL,
  task_id TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE TRIGGER edit_deliverables_immutable BEFORE UPDATE ON edit_deliverables
  BEGIN SELECT RAISE(ABORT, 'deliverables are immutable'); END;
CREATE TRIGGER edit_deliverables_no_delete BEFORE DELETE ON edit_deliverables
  BEGIN SELECT RAISE(ABORT, 'deliverables cannot be deleted'); END;

CREATE TABLE edit_events (
  id INTEGER PRIMARY KEY,
  brand_id TEXT,
  project_id TEXT,
  binding_id TEXT,
  kind TEXT NOT NULL CHECK (kind IN ('bound', 'timeline_selected', 'project_opened', 'reconciled', 'outcome_checked',
    'bridge_instance', 'bridge_stopped', 'interrupted')),
  detail TEXT NOT NULL DEFAULT '{}',
  actor TEXT NOT NULL CHECK (actor IN ('founder', 'system')),
  created_at TEXT NOT NULL
);
CREATE INDEX edit_events_project ON edit_events(brand_id, project_id);
CREATE TRIGGER edit_events_immutable BEFORE UPDATE ON edit_events
  BEGIN SELECT RAISE(ABORT, 'editing events are immutable'); END;
CREATE TRIGGER edit_events_no_delete BEFORE DELETE ON edit_events
  BEGIN SELECT RAISE(ABORT, 'editing events cannot be deleted'); END;
"""

# v10 (W3-B closeout): a timeline revision excludes Resolve unique ids (so a revert can restore it), but Resolve issues new
# ids when the same layout returns (place -> revert -> place). Snapshots stay immutable; each later observation of a stored
# revision whose ids differ appends the ids Resolve holds now, and reads use the latest map.
MIGRATION_V10 = """
CREATE TABLE edit_uid_maps (
  id INTEGER PRIMARY KEY,
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  timeline TEXT NOT NULL,
  revision TEXT NOT NULL CHECK (length(revision) = 64),
  item_unique_ids TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX edit_uid_maps_rev ON edit_uid_maps(binding_id, timeline, revision);
CREATE TRIGGER edit_uid_maps_immutable BEFORE UPDATE ON edit_uid_maps
  BEGIN SELECT RAISE(ABORT, 'unique id observations are immutable'); END;
CREATE TRIGGER edit_uid_maps_no_delete BEFORE DELETE ON edit_uid_maps
  BEGIN SELECT RAISE(ABORT, 'unique id observations cannot be deleted'); END;
"""

# v11 (W3-C targeted editing assistance, docs/W3C_ACCEPTANCE.md): founder item locks, editing-assistance requests (immutable
# context packages), imported editing proposals (status moves forward only) and rejected editing operations.
MIGRATION_V11 = """
CREATE TABLE edit_locks (
  id INTEGER PRIMARY KEY,
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  unique_id TEXT NOT NULL,
  label TEXT NOT NULL DEFAULT '',
  locked_at TEXT NOT NULL,
  released_at TEXT,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE UNIQUE INDEX edit_locks_active ON edit_locks(binding_id, unique_id) WHERE released_at IS NULL;
CREATE TRIGGER edit_locks_release_only BEFORE UPDATE ON edit_locks
  WHEN NOT (OLD.released_at IS NULL AND NEW.released_at IS NOT NULL AND NEW.unique_id = OLD.unique_id
            AND NEW.binding_id = OLD.binding_id AND NEW.locked_at = OLD.locked_at)
  BEGIN SELECT RAISE(ABORT, 'a lock is only ever released'); END;
CREATE TRIGGER edit_locks_no_delete BEFORE DELETE ON edit_locks
  BEGIN SELECT RAISE(ABORT, 'lock history cannot be deleted'); END;

CREATE TABLE edit_assist_requests (
  id TEXT PRIMARY KEY CHECK (id GLOB 'xr_[0-9a-f]*' AND length(id) = 19),
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  timeline TEXT NOT NULL,
  revision TEXT NOT NULL CHECK (length(revision) = 64),
  instruction TEXT NOT NULL,
  boundaries TEXT NOT NULL,
  context TEXT NOT NULL,
  package_sha256 TEXT NOT NULL,
  package_bytes INTEGER NOT NULL,
  conversation_id TEXT,
  refreshed_from TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX edit_assist_requests_project ON edit_assist_requests(brand_id, project_id);
CREATE INDEX edit_assist_requests_conv ON edit_assist_requests(conversation_id);
CREATE TRIGGER edit_assist_requests_immutable BEFORE UPDATE ON edit_assist_requests
  BEGIN SELECT RAISE(ABORT, 'an editing request is immutable'); END;
CREATE TRIGGER edit_assist_requests_no_delete BEFORE DELETE ON edit_assist_requests
  BEGIN SELECT RAISE(ABORT, 'editing requests cannot be deleted'); END;

CREATE TABLE edit_proposals (
  id TEXT PRIMARY KEY CHECK (id GLOB 'xp_[0-9a-f]*' AND length(id) = 19),
  request_id TEXT NOT NULL REFERENCES edit_assist_requests(id),
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('manual_ai_bridge', 'founder')),
  declared_runtime TEXT,
  raw_text TEXT NOT NULL,
  raw_sha256 TEXT NOT NULL,
  parsed TEXT,
  errors TEXT NOT NULL DEFAULT '[]',
  warnings TEXT NOT NULL DEFAULT '[]',
  fingerprint TEXT,
  status TEXT NOT NULL CHECK (status IN ('invalid', 'advisory', 'proposed', 'approved', 'rejected', 'stale', 'superseded',
    'executing', 'executed', 'verification_failed', 'failed', 'uncertain')),
  approval TEXT,
  exec_request_id TEXT UNIQUE,
  op_id TEXT,
  verification TEXT,
  status_detail TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX edit_proposals_project ON edit_proposals(brand_id, project_id);
CREATE TRIGGER edit_proposals_import_fixed BEFORE UPDATE OF id, request_id, binding_id, brand_id, project_id, source,
  declared_runtime, raw_text, raw_sha256, parsed, errors, warnings, fingerprint, created_at ON edit_proposals
  BEGIN SELECT RAISE(ABORT, 'an imported proposal is immutable'); END;
CREATE TRIGGER edit_proposals_forward_only BEFORE UPDATE OF status ON edit_proposals
  WHEN NOT ((OLD.status = 'proposed' AND NEW.status IN ('approved', 'rejected', 'stale', 'superseded'))
         OR (OLD.status = 'approved' AND NEW.status IN ('executing', 'rejected', 'stale', 'superseded'))
         OR (OLD.status = 'stale' AND NEW.status = 'superseded')
         OR (OLD.status = 'executing' AND NEW.status IN ('approved', 'executed', 'verification_failed', 'failed', 'uncertain', 'stale')))
  BEGIN SELECT RAISE(ABORT, 'proposal status moves forward only'); END;
CREATE TRIGGER edit_proposals_no_delete BEFORE DELETE ON edit_proposals
  BEGIN SELECT RAISE(ABORT, 'editing proposals cannot be deleted'); END;

CREATE TABLE edit_rejected_ops (
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  proposal_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (binding_id, fingerprint),
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE TRIGGER edit_rejected_ops_no_delete BEFORE DELETE ON edit_rejected_ops
  BEGIN SELECT RAISE(ABORT, 'rejections cannot be deleted'); END;
"""

# v12 (W3-C closeout R6): the founder's acknowledgement of an execution whose result included unauthorised changes. Set
# once; the proposal's own record (status, verification) is never rewritten.
MIGRATION_V12 = """
ALTER TABLE edit_proposals ADD COLUMN acknowledged_at TEXT;
CREATE TRIGGER edit_proposals_ack_once BEFORE UPDATE OF acknowledged_at ON edit_proposals
  WHEN OLD.acknowledged_at IS NOT NULL OR OLD.status != 'verification_failed'
  BEGIN SELECT RAISE(ABORT, 'an acknowledgement is recorded once, for a verification failure only'); END;
"""

# v13 (W4-B end-to-end production, docs/W4B_ACCEPTANCE.md): the founder's production records only. Resolve stays the timeline
# and renderer; renders stay edit_deliverables; shots stay plan items. Footage links are founder declarations (CW has not
# inspected the footage); assemblies record which shot each build_timeline segment serves; output decisions are an append-only
# log from which assignment, review, acceptance (current or superseded) and delivery are derived. workspace_ui remembers the
# active project of each workspace (W4-A limitation).
MIGRATION_V13 = """
CREATE TABLE footage_links (
  id TEXT PRIMARY KEY CHECK (id GLOB 'fl_[0-9a-f]*' AND length(id) = 19),
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  plan_id TEXT NOT NULL,
  shot_id TEXT NOT NULL,
  shot_digest TEXT NOT NULL CHECK (length(shot_digest) = 64),
  asset_id TEXT NOT NULL,
  src_in INTEGER NOT NULL CHECK (src_in >= 0),
  src_out INTEGER NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  withdrawn_at TEXT,
  withdraw_reason TEXT,
  CHECK (src_out > src_in),
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE UNIQUE INDEX footage_links_active ON footage_links(brand_id, project_id, shot_id) WHERE withdrawn_at IS NULL;
CREATE TRIGGER footage_links_withdraw_only BEFORE UPDATE ON footage_links
  WHEN NOT (OLD.withdrawn_at IS NULL AND NEW.withdrawn_at IS NOT NULL AND NEW.id = OLD.id AND NEW.binding_id = OLD.binding_id
            AND NEW.brand_id = OLD.brand_id AND NEW.project_id = OLD.project_id AND NEW.plan_id = OLD.plan_id
            AND NEW.shot_id = OLD.shot_id AND NEW.shot_digest = OLD.shot_digest AND NEW.asset_id = OLD.asset_id
            AND NEW.src_in = OLD.src_in AND NEW.src_out = OLD.src_out AND NEW.note = OLD.note AND NEW.created_at = OLD.created_at)
  BEGIN SELECT RAISE(ABORT, 'a footage link is only ever withdrawn'); END;
CREATE TRIGGER footage_links_no_delete BEFORE DELETE ON footage_links
  BEGIN SELECT RAISE(ABORT, 'footage links cannot be deleted'); END;

CREATE TABLE production_assemblies (
  id TEXT PRIMARY KEY CHECK (id GLOB 'pa_[0-9a-f]*' AND length(id) = 19),
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  plan_id TEXT NOT NULL,
  plan_number INTEGER NOT NULL,
  plan_revision INTEGER NOT NULL,
  timeline TEXT NOT NULL,
  op_id TEXT NOT NULL UNIQUE REFERENCES edit_ops(id),
  segments TEXT NOT NULL,
  gaps TEXT NOT NULL,
  preview_digest TEXT NOT NULL CHECK (length(preview_digest) = 64),
  task_id TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX production_assemblies_project ON production_assemblies(brand_id, project_id);
CREATE TRIGGER production_assemblies_immutable BEFORE UPDATE ON production_assemblies
  BEGIN SELECT RAISE(ABORT, 'assembly records are immutable'); END;
CREATE TRIGGER production_assemblies_no_delete BEFORE DELETE ON production_assemblies
  BEGIN SELECT RAISE(ABORT, 'assembly records cannot be deleted'); END;

CREATE TABLE output_decisions (
  id INTEGER PRIMARY KEY,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  deliverable_id TEXT NOT NULL REFERENCES edit_deliverables(id),
  deliverable_key TEXT NOT NULL CHECK (deliverable_key IN ('final_export')),
  kind TEXT NOT NULL CHECK (kind IN ('assigned', 'review_approved', 'changes_requested', 'accepted', 'delivered', 'integrity_failed')),
  spec_digest TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT '{}',
  actor TEXT NOT NULL DEFAULT 'founder' CHECK (actor IN ('founder', 'system')),
  created_at TEXT NOT NULL,
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX output_decisions_render ON output_decisions(deliverable_id);
CREATE INDEX output_decisions_project ON output_decisions(brand_id, project_id);
CREATE TRIGGER output_decisions_immutable BEFORE UPDATE ON output_decisions
  BEGIN SELECT RAISE(ABORT, 'output decisions are immutable'); END;
CREATE TRIGGER output_decisions_no_delete BEFORE DELETE ON output_decisions
  BEGIN SELECT RAISE(ABORT, 'output decisions cannot be deleted'); END;

ALTER TABLE workspace_ui ADD COLUMN active_project TEXT;
"""

# v14 (W4-B corrective closeout, docs/W4B_ACCEPTANCE.md S1-S9): output decisions are scoped to one of three intended
# deliverables (final_export as before, final_landscape, final_vertical) and delivery has three outcomes (started, completed by
# the server, interrupted). SQLite cannot change a CHECK in place, so the append-only table is rebuilt: every v13 row is copied
# unchanged (same ids and columns), then the table, its indexes and its triggers are recreated. DROP TABLE fires no trigger.
# v13 `delivered` rows stay as written (meaning: a download started; its outcome was not recorded); new ones are refused.
MIGRATION_V14 = """
CREATE TABLE output_decisions_v14 (
  id INTEGER PRIMARY KEY,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  deliverable_id TEXT NOT NULL REFERENCES edit_deliverables(id),
  deliverable_key TEXT NOT NULL CHECK (deliverable_key IN ('final_export', 'final_landscape', 'final_vertical')),
  kind TEXT NOT NULL CHECK (kind IN ('assigned', 'review_approved', 'changes_requested', 'accepted', 'delivered', 'integrity_failed',
                                     'download_started', 'download_completed', 'download_interrupted')),
  spec_digest TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT '{}',
  actor TEXT NOT NULL DEFAULT 'founder' CHECK (actor IN ('founder', 'system')),
  created_at TEXT NOT NULL,
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
INSERT INTO output_decisions_v14 (id, brand_id, project_id, deliverable_id, deliverable_key, kind, spec_digest, note, detail, actor,
  created_at) SELECT id, brand_id, project_id, deliverable_id, deliverable_key, kind, spec_digest, note, detail, actor, created_at
  FROM output_decisions ORDER BY id;
DROP TABLE output_decisions;
ALTER TABLE output_decisions_v14 RENAME TO output_decisions;
CREATE INDEX output_decisions_render ON output_decisions(deliverable_id);
CREATE INDEX output_decisions_project ON output_decisions(brand_id, project_id);
CREATE INDEX output_decisions_key ON output_decisions(brand_id, project_id, deliverable_key, kind);
CREATE TRIGGER output_decisions_immutable BEFORE UPDATE ON output_decisions
  BEGIN SELECT RAISE(ABORT, 'output decisions are immutable'); END;
CREATE TRIGGER output_decisions_no_delete BEFORE DELETE ON output_decisions
  BEGIN SELECT RAISE(ABORT, 'output decisions cannot be deleted'); END;
CREATE TRIGGER output_decisions_no_new_delivered BEFORE INSERT ON output_decisions WHEN NEW.kind = 'delivered'
  BEGIN SELECT RAISE(ABORT, 'delivery is recorded as download_started / download_completed / download_interrupted'); END;
"""

# v15 (W4-C): work requests. The founder's words and the responsibilities the founder chose, linked to the existing Office tasks
# created for them. Both tables are immutable; status is derived from the tasks. No existing table changes.
MIGRATION_V15 = """
CREATE TABLE work_requests (
  id TEXT PRIMARY KEY CHECK (id GLOB 'wr_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  conversation_id TEXT,
  message_id TEXT,
  text TEXT NOT NULL CHECK (length(text) BETWEEN 1 AND 2000),
  suggested TEXT NOT NULL DEFAULT '[]',
  chosen TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'founder' CHECK (actor = 'founder'),
  created_at TEXT NOT NULL,
  UNIQUE (id, brand_id, project_id),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
CREATE INDEX work_requests_project ON work_requests(brand_id, project_id, created_at);
CREATE INDEX work_requests_conv ON work_requests(conversation_id);
CREATE TRIGGER work_requests_immutable BEFORE UPDATE ON work_requests
  BEGIN SELECT RAISE(ABORT, 'work requests are immutable'); END;
CREATE TRIGGER work_requests_no_delete BEFORE DELETE ON work_requests
  BEGIN SELECT RAISE(ABORT, 'work requests cannot be deleted'); END;

CREATE TABLE work_request_tasks (
  request_id TEXT NOT NULL,
  task_id TEXT NOT NULL UNIQUE,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  responsibility TEXT NOT NULL,
  PRIMARY KEY (request_id, task_id),
  FOREIGN KEY (request_id, brand_id, project_id) REFERENCES work_requests(id, brand_id, project_id),
  FOREIGN KEY (task_id, brand_id, project_id) REFERENCES office_tasks(id, brand_id, project_id)
);
CREATE TRIGGER work_request_tasks_immutable BEFORE UPDATE ON work_request_tasks
  BEGIN SELECT RAISE(ABORT, 'work request links are immutable'); END;
CREATE TRIGGER work_request_tasks_no_delete BEFORE DELETE ON work_request_tasks
  BEGIN SELECT RAISE(ABORT, 'work request links cannot be deleted'); END;
"""

# v16 (W4-C.1): retry keys, the founder's skipped upstream stages and the stored wiring disclosure of each request (immutable rows,
# new columns only); retry keys for Office task creation in their own immutable table. No existing row changes.
MIGRATION_V16 = """
ALTER TABLE work_requests ADD COLUMN request_key TEXT;
ALTER TABLE work_requests ADD COLUMN request_digest TEXT;
ALTER TABLE work_requests ADD COLUMN skipped TEXT NOT NULL DEFAULT '[]';
ALTER TABLE work_requests ADD COLUMN wiring TEXT NOT NULL DEFAULT '{}';
CREATE UNIQUE INDEX work_requests_key ON work_requests(brand_id, project_id, request_key) WHERE request_key IS NOT NULL;
CREATE TABLE office_task_keys (
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  request_key TEXT NOT NULL,
  request_digest TEXT NOT NULL,
  task_id TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL,
  PRIMARY KEY (brand_id, project_id, request_key),
  FOREIGN KEY (task_id, brand_id, project_id) REFERENCES office_tasks(id, brand_id, project_id)
);
CREATE TRIGGER office_task_keys_immutable BEFORE UPDATE ON office_task_keys
  BEGIN SELECT RAISE(ABORT, 'task keys are immutable'); END;
CREATE TRIGGER office_task_keys_no_delete BEFORE DELETE ON office_task_keys
  BEGIN SELECT RAISE(ABORT, 'task keys cannot be deleted'); END;
"""

# v17 (F2-B): persistent workspace facts with user-only provenance (immutable text; the only change is active -> retired; a
# correction supersedes) and the deterministic grounding record of each new message (NULL on older messages = not checked).
MIGRATION_V17 = """
CREATE TABLE workspace_facts (
  id TEXT PRIMARY KEY CHECK (id GLOB 'wf_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  category TEXT NOT NULL CHECK (category IN ('offering','service','location','people','pricing','schedule','policy','other')),
  subject TEXT NOT NULL CHECK (length(subject) BETWEEN 1 AND 120),
  statement TEXT NOT NULL CHECK (length(statement) BETWEEN 1 AND 1000),
  provenance TEXT NOT NULL CHECK (provenance IN ('founder_stated','client_supplied')),
  source_note TEXT NOT NULL DEFAULT '' CHECK (length(source_note) <= 300),
  status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','retired')),
  supersedes TEXT,
  superseded_by TEXT,
  created_at TEXT NOT NULL,
  retired_at TEXT,
  UNIQUE (id, brand_id),
  FOREIGN KEY (supersedes, brand_id) REFERENCES workspace_facts(id, brand_id)
);
CREATE INDEX workspace_facts_brand ON workspace_facts(brand_id, status, created_at);
CREATE TRIGGER workspace_facts_immutable BEFORE UPDATE ON workspace_facts
  WHEN NEW.id IS NOT OLD.id OR NEW.brand_id IS NOT OLD.brand_id OR NEW.category IS NOT OLD.category
    OR NEW.subject IS NOT OLD.subject OR NEW.statement IS NOT OLD.statement OR NEW.provenance IS NOT OLD.provenance
    OR NEW.source_note IS NOT OLD.source_note OR NEW.supersedes IS NOT OLD.supersedes OR NEW.created_at IS NOT OLD.created_at
    OR OLD.status != 'active' OR NEW.status != 'retired' OR NEW.retired_at IS NULL
  BEGIN SELECT RAISE(ABORT, 'workspace facts are immutable; a fact can only be retired once'); END;
CREATE TRIGGER workspace_facts_no_delete BEFORE DELETE ON workspace_facts
  BEGIN SELECT RAISE(ABORT, 'workspace facts cannot be deleted'); END;
ALTER TABLE messages ADD COLUMN grounding TEXT;
"""

# v18 (F2-C K10): manual conversational bridge turns, bound to one founder message, its context revision, conversation and
# workspace (open -> answered once; no delete), and every import attempt for a resolvable turn (immutable, no delete).
MIGRATION_V18 = """
CREATE TABLE bridge_turns (
  id TEXT PRIMARY KEY CHECK (id GLOB 'bt_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  user_message_id TEXT NOT NULL,
  revision TEXT NOT NULL CHECK (length(revision) = 16),
  package TEXT NOT NULL,
  package_sha256 TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','answered')),
  reply_message_id TEXT,
  created_at TEXT NOT NULL,
  answered_at TEXT,
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
CREATE INDEX bridge_turns_conv ON bridge_turns(brand_id, conversation_id, created_at);
CREATE TRIGGER bridge_turns_once BEFORE UPDATE ON bridge_turns
  WHEN NEW.id IS NOT OLD.id OR NEW.brand_id IS NOT OLD.brand_id OR NEW.conversation_id IS NOT OLD.conversation_id
    OR NEW.user_message_id IS NOT OLD.user_message_id OR NEW.revision IS NOT OLD.revision OR NEW.package IS NOT OLD.package
    OR NEW.package_sha256 IS NOT OLD.package_sha256 OR NEW.created_at IS NOT OLD.created_at
    OR OLD.status != 'open' OR NEW.status != 'answered' OR NEW.reply_message_id IS NULL OR NEW.answered_at IS NULL
  BEGIN SELECT RAISE(ABORT, 'a bridge turn is answered once and is otherwise immutable'); END;
CREATE TRIGGER bridge_turns_no_delete BEFORE DELETE ON bridge_turns
  BEGIN SELECT RAISE(ABORT, 'bridge turns cannot be deleted'); END;
CREATE TABLE bridge_imports (
  id TEXT PRIMARY KEY CHECK (id GLOB 'bi_[0-9a-f]*' AND length(id) = 19),
  turn_id TEXT NOT NULL REFERENCES bridge_turns(id),
  brand_id TEXT NOT NULL,
  outcome TEXT NOT NULL CHECK (outcome IN ('accepted','refused')),
  reason TEXT NOT NULL DEFAULT '',
  raw_sha256 TEXT NOT NULL,
  raw_bytes INTEGER NOT NULL,
  declared_runtime TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX bridge_imports_turn ON bridge_imports(turn_id, created_at);
CREATE TRIGGER bridge_imports_immutable BEFORE UPDATE ON bridge_imports
  BEGIN SELECT RAISE(ABORT, 'bridge imports are immutable'); END;
CREATE TRIGGER bridge_imports_no_delete BEFORE DELETE ON bridge_imports
  BEGIN SELECT RAISE(ABORT, 'bridge imports cannot be deleted'); END;
"""

# v19 (F3-C P8): premise holds (one row per unresolved premise per stored assistant message, or inherited from a root; changed only
# by founder resolution, never deleted) and taint marks on derived rows (only cleared once by the founder).
MIGRATION_V19 = """
CREATE TABLE premise_holds (
  id TEXT PRIMARY KEY CHECK (id GLOB 'ph_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  message_id TEXT NOT NULL,
  user_message_id TEXT,
  premise_no INTEGER NOT NULL CHECK (premise_no >= 1),
  phrase TEXT NOT NULL,
  head TEXT NOT NULL,
  mods TEXT NOT NULL DEFAULT '[]',
  root_id TEXT,
  resolution TEXT CHECK (resolution IN ('placeholder','confirmed')),
  fact_id TEXT,
  placeholder_at TEXT,
  confirmed_at TEXT,
  discarded_at TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
CREATE INDEX premise_holds_conv ON premise_holds(brand_id, conversation_id, message_id);
CREATE TRIGGER premise_holds_founder_only BEFORE UPDATE ON premise_holds
  WHEN NEW.id IS NOT OLD.id OR NEW.brand_id IS NOT OLD.brand_id OR NEW.conversation_id IS NOT OLD.conversation_id
    OR NEW.message_id IS NOT OLD.message_id OR NEW.user_message_id IS NOT OLD.user_message_id
    OR NEW.premise_no IS NOT OLD.premise_no OR NEW.phrase IS NOT OLD.phrase OR NEW.head IS NOT OLD.head
    OR NEW.mods IS NOT OLD.mods OR NEW.root_id IS NOT OLD.root_id OR NEW.created_at IS NOT OLD.created_at
    OR (NEW.resolution IS NOT NULL AND NEW.root_id IS NOT NULL)
    OR (OLD.resolution = 'confirmed' AND (NEW.resolution IS NOT OLD.resolution OR NEW.fact_id IS NOT OLD.fact_id
        OR NEW.confirmed_at IS NOT OLD.confirmed_at))
    OR (OLD.resolution = 'placeholder' AND NEW.resolution IS NULL)
    OR (NEW.resolution = 'confirmed' AND (NEW.fact_id IS NULL OR NEW.confirmed_at IS NULL))
    OR (NEW.resolution = 'placeholder' AND NEW.placeholder_at IS NULL)
    OR (NEW.resolution IS NULL AND (NEW.fact_id IS NOT NULL OR NEW.confirmed_at IS NOT NULL OR NEW.placeholder_at IS NOT NULL))
    OR (OLD.placeholder_at IS NOT NULL AND NEW.placeholder_at IS NOT OLD.placeholder_at)
    OR (OLD.discarded_at IS NOT NULL AND NEW.discarded_at IS NOT OLD.discarded_at)
  BEGIN SELECT RAISE(ABORT, 'premise holds change only by founder resolution'); END;
CREATE TRIGGER premise_holds_no_delete BEFORE DELETE ON premise_holds
  BEGIN SELECT RAISE(ABORT, 'premise holds cannot be deleted'); END;
CREATE TABLE premise_marks (
  id TEXT PRIMARY KEY CHECK (id GLOB 'pm_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT,
  hold_id TEXT NOT NULL REFERENCES premise_holds(id),
  ref_table TEXT NOT NULL CHECK (ref_table IN ('proposals','plan_item','work_requests','office_tasks','edit_assist_requests')),
  ref_id TEXT NOT NULL,
  created_at TEXT NOT NULL,
  cleared_at TEXT,
  UNIQUE (hold_id, ref_table, ref_id, project_id)
);
CREATE INDEX premise_marks_ref ON premise_marks(brand_id, ref_table, ref_id);
CREATE INDEX premise_marks_project ON premise_marks(brand_id, project_id);
CREATE TRIGGER premise_marks_clear_once BEFORE UPDATE ON premise_marks
  WHEN NEW.id IS NOT OLD.id OR NEW.brand_id IS NOT OLD.brand_id OR NEW.project_id IS NOT OLD.project_id
    OR NEW.hold_id IS NOT OLD.hold_id OR NEW.ref_table IS NOT OLD.ref_table OR NEW.ref_id IS NOT OLD.ref_id
    OR NEW.created_at IS NOT OLD.created_at OR OLD.cleared_at IS NOT NULL OR NEW.cleared_at IS NULL
  BEGIN SELECT RAISE(ABORT, 'a premise mark is only cleared once, by the founder'); END;
CREATE TRIGGER premise_marks_no_delete BEFORE DELETE ON premise_marks
  BEGIN SELECT RAISE(ABORT, 'premise marks cannot be deleted'); END;
"""

# v20 (F3-E X12/X6): founder-confirmed specialist run batches, their sequential runs, and immutable run-without records.
MIGRATION_V20 = """
CREATE TABLE specialist_batches (
  id TEXT PRIMARY KEY CHECK (id GLOB 'sb_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  transport TEXT NOT NULL CHECK (transport IN ('integrated','bridge')),
  task_ids TEXT NOT NULL,
  preview_digest TEXT NOT NULL,
  calls_previewed INTEGER NOT NULL CHECK (calls_previewed BETWEEN 0 AND 6),
  calls_made INTEGER NOT NULL DEFAULT 0 CHECK (calls_made BETWEEN 0 AND 6),
  status TEXT NOT NULL CHECK (status IN ('running','awaiting_reply','finished','stopped')),
  created_at TEXT NOT NULL,
  finished_at TEXT
);
CREATE INDEX specialist_batches_project ON specialist_batches(brand_id, project_id, created_at);
CREATE TRIGGER specialist_batches_fixed BEFORE UPDATE ON specialist_batches
  WHEN NEW.id IS NOT OLD.id OR NEW.brand_id IS NOT OLD.brand_id OR NEW.project_id IS NOT OLD.project_id
    OR NEW.transport IS NOT OLD.transport OR NEW.task_ids IS NOT OLD.task_ids OR NEW.preview_digest IS NOT OLD.preview_digest
    OR NEW.calls_previewed IS NOT OLD.calls_previewed OR NEW.created_at IS NOT OLD.created_at OR NEW.calls_made < OLD.calls_made
  BEGIN SELECT RAISE(ABORT, 'a batch keeps what the founder confirmed'); END;
CREATE TABLE specialist_runs (
  id TEXT PRIMARY KEY CHECK (id GLOB 'sr_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  batch_id TEXT NOT NULL REFERENCES specialist_batches(id),
  position INTEGER NOT NULL CHECK (position BETWEEN 1 AND 6),
  task_id TEXT NOT NULL,
  responsibility TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('proposal','advice')),
  identity TEXT NOT NULL,
  satisfied TEXT NOT NULL DEFAULT '[]',
  state TEXT NOT NULL CHECK (state IN ('queued','awaiting_reply','done','output_refused','failed','refused','not_run')),
  request_id TEXT,
  package_sha256 TEXT,
  package TEXT,
  advice TEXT,
  raw_text TEXT,
  premise_marks TEXT NOT NULL DEFAULT '[]',
  calls INTEGER NOT NULL DEFAULT 0 CHECK (calls IN (0, 1)),
  runtime TEXT,
  declared_runtime TEXT,
  reason TEXT,
  created_at TEXT NOT NULL,
  finished_at TEXT,
  UNIQUE (batch_id, position)
);
CREATE INDEX specialist_runs_task ON specialist_runs(brand_id, project_id, task_id);
CREATE TABLE specialist_run_without (
  id TEXT PRIMARY KEY CHECK (id GLOB 'rw_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  task_id TEXT NOT NULL,
  upstream_task_id TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'founder',
  created_at TEXT NOT NULL,
  UNIQUE (brand_id, project_id, task_id, upstream_task_id)
);
CREATE TRIGGER specialist_run_without_immutable BEFORE UPDATE ON specialist_run_without
  BEGIN SELECT RAISE(ABORT, 'run-without records are immutable'); END;
CREATE TRIGGER specialist_run_without_no_delete BEFORE DELETE ON specialist_run_without
  BEGIN SELECT RAISE(ABORT, 'run-without records cannot be deleted'); END;
"""

# v21 (F3-E.1 R1/R2/R6): one ledger of integrated model calls (reserved before the call, settled after) and batch replay keys.
MIGRATION_V21 = """
CREATE TABLE ai_calls (
  id TEXT PRIMARY KEY CHECK (id GLOB 'ac_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  route TEXT NOT NULL CHECK (route IN ('conversation','proposal','retry','more_context','specialist_run')),
  ref_id TEXT,
  day TEXT NOT NULL,
  state TEXT NOT NULL CHECK (state IN ('reserved','sent','failed','released')),
  created_at TEXT NOT NULL,
  settled_at TEXT
);
CREATE INDEX ai_calls_day ON ai_calls(day, state);
CREATE TRIGGER ai_calls_settle_once BEFORE UPDATE ON ai_calls
  WHEN NEW.id IS NOT OLD.id OR NEW.brand_id IS NOT OLD.brand_id OR NEW.route IS NOT OLD.route OR NEW.day IS NOT OLD.day
    OR NEW.created_at IS NOT OLD.created_at OR OLD.state != 'reserved' OR NEW.state = 'reserved'
    OR (OLD.ref_id IS NOT NULL AND NEW.ref_id IS NOT OLD.ref_id)
  BEGIN SELECT RAISE(ABORT, 'a call is reserved once and settled once'); END;
CREATE TRIGGER ai_calls_no_delete BEFORE DELETE ON ai_calls
  BEGIN SELECT RAISE(ABORT, 'call records cannot be deleted'); END;
ALTER TABLE specialist_batches ADD COLUMN request_key TEXT;
ALTER TABLE specialist_batches ADD COLUMN request_digest TEXT;
CREATE UNIQUE INDEX specialist_batches_key ON specialist_batches(brand_id, project_id, request_key) WHERE request_key IS NOT NULL;
"""

# v22 (F4-A): technical footage inspections (measurements of one file identity; append-only, superseded by a newer row) and the
# founder's marks on timeline discrepancies (intended / withdrawn, each bound to the exact facts). Neither holds a timeline.
MIGRATION_V22 = """
CREATE TABLE footage_inspections (
  seq INTEGER PRIMARY KEY,
  id TEXT NOT NULL UNIQUE CHECK (id GLOB 'fi_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('upload', 'studio')),
  ref TEXT NOT NULL,
  file_name TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('inspected', 'unreadable')),
  reason TEXT,
  identity TEXT NOT NULL,
  properties TEXT,
  timing TEXT,
  inspector TEXT NOT NULL,
  resources TEXT NOT NULL,
  created_at TEXT NOT NULL,
  CHECK ((status = 'inspected') = (properties IS NOT NULL)),
  CHECK ((status = 'unreadable') = (reason IS NOT NULL)),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX footage_inspections_file ON footage_inspections(brand_id, source, ref, seq);
CREATE TRIGGER footage_inspections_immutable BEFORE UPDATE ON footage_inspections
  BEGIN SELECT RAISE(ABORT, 'footage inspections are immutable'); END;
CREATE TRIGGER footage_inspections_no_delete BEFORE DELETE ON footage_inspections
  BEGIN SELECT RAISE(ABORT, 'footage inspections cannot be deleted'); END;

CREATE TABLE timeline_marks (
  id INTEGER PRIMARY KEY,
  binding_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  timeline TEXT NOT NULL,
  fact_digest TEXT NOT NULL CHECK (length(fact_digest) = 64),
  kind TEXT NOT NULL CHECK (kind IN ('intended', 'withdrawn')),
  facts TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  revision TEXT NOT NULL,
  created_at TEXT NOT NULL,
  FOREIGN KEY (binding_id, brand_id, project_id) REFERENCES edit_bindings(id, brand_id, project_id)
);
CREATE INDEX timeline_marks_timeline ON timeline_marks(binding_id, timeline, id);
CREATE TRIGGER timeline_marks_immutable BEFORE UPDATE ON timeline_marks
  BEGIN SELECT RAISE(ABORT, 'timeline marks are immutable'); END;
CREATE TRIGGER timeline_marks_no_delete BEFORE DELETE ON timeline_marks
  BEGIN SELECT RAISE(ABORT, 'timeline marks cannot be deleted'); END;
"""

# v23 (F4-C.1, docs/F4C_ARCHITECTURE.md §12): one picture per content and workspace, its files, its append-only permission history (also for reference
# videos, by hash) and permanent deletions; board_images becomes the USES of a picture (ids, rows and files unchanged; the project may be empty);
# moodboards with immutable revisions and append-only decisions about one revision. No picture is read or converted here.
MIGRATION_V23 = """
CREATE TABLE pictures (
  id TEXT PRIMARY KEY CHECK (id GLOB 'pc_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
  orientation INTEGER,
  created_at TEXT NOT NULL,
  UNIQUE (brand_id, sha256),
  UNIQUE (id, brand_id, sha256)
);
INSERT INTO pictures (id, brand_id, sha256, orientation, created_at)
  SELECT 'pc_' || substr(i.id, 4), i.brand_id, i.sha256, NULL, i.created_at FROM board_images i
  WHERE i.rowid = (SELECT min(x.rowid) FROM board_images x WHERE x.brand_id = i.brand_id AND x.sha256 = i.sha256) ORDER BY i.rowid;

CREATE TABLE picture_files (
  id INTEGER PRIMARY KEY,
  picture_id TEXT NOT NULL REFERENCES pictures(id),
  kind TEXT NOT NULL CHECK (kind IN ('original', 'preview', 'export')),
  name TEXT NOT NULL UNIQUE,
  bytes INTEGER NOT NULL CHECK (bytes > 0),
  sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
  mime TEXT NOT NULL CHECK (mime IN ('image/png', 'image/jpeg')),
  width INTEGER NOT NULL,
  height INTEGER NOT NULL,
  colour TEXT,
  state TEXT NOT NULL DEFAULT 'present' CHECK (state IN ('present', 'deleted')),
  created_at TEXT NOT NULL,
  deleted_at TEXT,
  CHECK ((state = 'deleted') = (deleted_at IS NOT NULL))
);
CREATE INDEX picture_files_picture ON picture_files(picture_id, kind);
INSERT INTO picture_files (picture_id, kind, name, bytes, sha256, mime, width, height, created_at)
  SELECT p.id, 'original', i.id || CASE i.mime WHEN 'image/png' THEN '.png' ELSE '.jpg' END, i.bytes, i.sha256, i.mime, i.width, i.height, i.created_at
  FROM board_images i JOIN pictures p ON p.brand_id = i.brand_id AND p.sha256 = i.sha256 ORDER BY i.rowid;

CREATE TABLE board_images_v23 (
  id TEXT PRIMARY KEY CHECK (id GLOB 'im_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  project_id TEXT,
  picture_id TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  bytes INTEGER NOT NULL CHECK (bytes > 0),
  width INTEGER NOT NULL,
  height INTEGER NOT NULL,
  mime TEXT NOT NULL CHECK (mime IN ('image/png', 'image/jpeg')),
  original_filename TEXT NOT NULL,
  source TEXT NOT NULL DEFAULT 'founder' CHECK (source = 'founder'),
  reused_from TEXT,
  created_at TEXT NOT NULL,
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (picture_id, brand_id, sha256) REFERENCES pictures(id, brand_id, sha256)
);
INSERT INTO board_images_v23 (id, brand_id, project_id, picture_id, sha256, bytes, width, height, mime, original_filename, source, created_at)
  SELECT i.id, i.brand_id, i.project_id, p.id, i.sha256, i.bytes, i.width, i.height, i.mime, i.original_filename, i.source, i.created_at
  FROM board_images i JOIN pictures p ON p.brand_id = i.brand_id AND p.sha256 = i.sha256 ORDER BY i.rowid;
DROP TRIGGER board_images_immutable;
DROP TRIGGER board_images_no_delete;
DROP TABLE board_images;
ALTER TABLE board_images_v23 RENAME TO board_images;
CREATE INDEX board_images_picture ON board_images(picture_id);
CREATE INDEX board_images_scope ON board_images(brand_id, project_id);
CREATE TRIGGER board_images_immutable BEFORE UPDATE ON board_images
  BEGIN SELECT RAISE(ABORT, 'images are immutable'); END;
CREATE TRIGGER board_images_no_delete BEFORE DELETE ON board_images
  BEGIN SELECT RAISE(ABORT, 'images cannot be deleted'); END;
CREATE TRIGGER pictures_immutable BEFORE UPDATE ON pictures
  BEGIN SELECT RAISE(ABORT, 'pictures are immutable'); END;
CREATE TRIGGER pictures_no_delete BEFORE DELETE ON pictures
  BEGIN SELECT RAISE(ABORT, 'pictures cannot be deleted'); END;
CREATE TRIGGER picture_files_delete_once BEFORE UPDATE ON picture_files
  WHEN NOT (OLD.state = 'present' AND NEW.state = 'deleted' AND NEW.id IS OLD.id AND NEW.picture_id IS OLD.picture_id AND NEW.kind IS OLD.kind AND NEW.name IS OLD.name
            AND NEW.bytes IS OLD.bytes AND NEW.sha256 IS OLD.sha256 AND NEW.mime IS OLD.mime AND NEW.width IS OLD.width AND NEW.height IS OLD.height
            AND NEW.colour IS OLD.colour AND NEW.created_at IS OLD.created_at
            AND EXISTS (SELECT 1 FROM picture_deletions d WHERE d.picture_id = OLD.picture_id))
  BEGIN SELECT RAISE(ABORT, 'a file record only changes when its picture is deleted'); END;
CREATE TRIGGER picture_files_no_delete BEFORE DELETE ON picture_files
  BEGIN SELECT RAISE(ABORT, 'file records cannot be deleted'); END;

CREATE TABLE media_sources (
  id INTEGER PRIMARY KEY,
  brand_id TEXT NOT NULL REFERENCES brands(id),
  sha256 TEXT NOT NULL CHECK (length(sha256) = 64),
  seq INTEGER NOT NULL CHECK (seq >= 1),
  state TEXT NOT NULL CHECK (state IN ('active', 'withdrawn')),
  origin TEXT NOT NULL CHECK (origin IN ('own_work', 'client_supplied', 'third_party', 'stock', 'ai_generated', 'not_known')),
  creator TEXT NOT NULL,
  found_at TEXT NOT NULL,
  licence_note TEXT NOT NULL,
  certainty TEXT NOT NULL CHECK (certainty IN ('stated', 'not_certain', 'not_known')),
  share TEXT NOT NULL CHECK (share IN ('yes', 'no', 'not_known')),
  output TEXT NOT NULL CHECK (output IN ('yes', 'no', 'not_known')),
  ai_transfer TEXT NOT NULL CHECK (ai_transfer IN ('yes', 'no', 'not_known')),
  note TEXT NOT NULL,
  recorded_by TEXT NOT NULL DEFAULT 'founder' CHECK (recorded_by = 'founder'),
  created_at TEXT NOT NULL,
  UNIQUE (brand_id, sha256, seq)
);
CREATE TRIGGER media_sources_immutable BEFORE UPDATE ON media_sources
  BEGIN SELECT RAISE(ABORT, 'source entries are immutable'); END;
CREATE TRIGGER media_sources_no_delete BEFORE DELETE ON media_sources
  BEGIN SELECT RAISE(ABORT, 'source entries cannot be deleted'); END;

CREATE TABLE picture_deletions (
  picture_id TEXT PRIMARY KEY REFERENCES pictures(id),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  impact TEXT NOT NULL,
  requested_at TEXT NOT NULL,
  finished_at TEXT
);
CREATE TRIGGER picture_deletions_finish_once BEFORE UPDATE ON picture_deletions
  WHEN NOT (OLD.finished_at IS NULL AND NEW.finished_at IS NOT NULL AND NEW.picture_id IS OLD.picture_id AND NEW.brand_id IS OLD.brand_id
            AND NEW.impact IS OLD.impact AND NEW.requested_at IS OLD.requested_at
            AND NOT EXISTS (SELECT 1 FROM picture_files f WHERE f.picture_id = OLD.picture_id AND f.state = 'present'))
  BEGIN SELECT RAISE(ABORT, 'a deletion is only ever finished, once, after its files are gone'); END;
CREATE TRIGGER picture_deletions_no_delete BEFORE DELETE ON picture_deletions
  BEGIN SELECT RAISE(ABORT, 'deletion records cannot be deleted'); END;

CREATE TABLE moodboards (
  id TEXT PRIMARY KEY CHECK (id GLOB 'mb_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  project_id TEXT,
  current_revision INTEGER NOT NULL DEFAULT 1 CHECK (current_revision >= 1),
  derived_board TEXT,
  derived_revision INTEGER,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE (id, brand_id),
  CHECK ((derived_board IS NULL) = (derived_revision IS NULL)),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (derived_board, brand_id) REFERENCES moodboards(id, brand_id)
);
CREATE INDEX moodboards_scope ON moodboards(brand_id, project_id);
CREATE TRIGGER moodboards_fixed BEFORE UPDATE ON moodboards
  WHEN NOT (NEW.id IS OLD.id AND NEW.brand_id IS OLD.brand_id AND NEW.project_id IS OLD.project_id AND NEW.derived_board IS OLD.derived_board
            AND NEW.derived_revision IS OLD.derived_revision AND NEW.created_at IS OLD.created_at AND NEW.current_revision = OLD.current_revision + 1)
  BEGIN SELECT RAISE(ABORT, 'a board keeps its workspace, project and origin; its revision only goes up by one'); END;
CREATE TRIGGER moodboards_no_delete BEFORE DELETE ON moodboards
  BEGIN SELECT RAISE(ABORT, 'boards cannot be deleted'); END;

CREATE TABLE moodboard_revisions (
  id INTEGER PRIMARY KEY,
  board_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  revision INTEGER NOT NULL CHECK (revision >= 1),
  action TEXT NOT NULL CHECK (action IN ('created', 'duplicated', 'saved', 'restored')),
  format_version INTEGER NOT NULL,
  content TEXT NOT NULL,
  source_entries TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  UNIQUE (board_id, revision),
  FOREIGN KEY (board_id, brand_id) REFERENCES moodboards(id, brand_id)
);
CREATE TRIGGER moodboard_revisions_immutable BEFORE UPDATE ON moodboard_revisions
  BEGIN SELECT RAISE(ABORT, 'board revisions are immutable'); END;
CREATE TRIGGER moodboard_revisions_no_delete BEFORE DELETE ON moodboard_revisions
  BEGIN SELECT RAISE(ABORT, 'board revisions cannot be deleted'); END;

CREATE TABLE moodboard_decisions (
  id INTEGER PRIMARY KEY,
  board_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('approved', 'approval_withdrawn', 'set_aside', 'reopened')),
  note TEXT NOT NULL DEFAULT '',
  decided_by TEXT NOT NULL DEFAULT 'founder' CHECK (decided_by = 'founder'),
  created_at TEXT NOT NULL,
  FOREIGN KEY (board_id, brand_id) REFERENCES moodboards(id, brand_id),
  FOREIGN KEY (board_id, revision) REFERENCES moodboard_revisions(board_id, revision)
);
CREATE INDEX moodboard_decisions_board ON moodboard_decisions(board_id, id);
CREATE TRIGGER moodboard_decisions_immutable BEFORE UPDATE ON moodboard_decisions
  BEGIN SELECT RAISE(ABORT, 'board decisions are immutable'); END;
CREATE TRIGGER moodboard_decisions_no_delete BEFORE DELETE ON moodboard_decisions
  BEGIN SELECT RAISE(ABORT, 'board decisions cannot be deleted'); END;
"""

# F4-C.3 N8: two new tables; nothing that exists changes. A link is one row of its own and can only be withdrawn. A still records which frame of which
# file a picture is.
MIGRATION_V24 = """
CREATE TABLE moodboard_links (
  id TEXT PRIMARY KEY CHECK (id GLOB 'ml_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  project_id TEXT,
  board_id TEXT NOT NULL,
  board_revision INTEGER NOT NULL,
  target_kind TEXT NOT NULL CHECK (target_kind IN ('conversation', 'direction', 'treatment_field', 'card', 'shot')),
  target_id TEXT NOT NULL,
  target_item TEXT NOT NULL DEFAULT '',
  target_digest TEXT NOT NULL,
  target_label TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  linked_by TEXT NOT NULL DEFAULT 'founder' CHECK (linked_by = 'founder'),
  created_at TEXT NOT NULL,
  withdrawn_at TEXT,
  withdraw_reason TEXT,
  CHECK ((withdrawn_at IS NULL) = (withdraw_reason IS NULL)),
  CHECK (project_id IS NOT NULL OR target_kind = 'conversation'),
  CHECK ((target_item = '') = (target_kind IN ('conversation', 'direction'))),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (board_id, brand_id) REFERENCES moodboards(id, brand_id),
  FOREIGN KEY (board_id, board_revision) REFERENCES moodboard_revisions(board_id, revision)
);
CREATE UNIQUE INDEX moodboard_links_active ON moodboard_links(board_id, target_kind, target_id, target_item) WHERE withdrawn_at IS NULL;
CREATE INDEX moodboard_links_scope ON moodboard_links(brand_id, project_id);
CREATE TRIGGER moodboard_links_withdraw_once BEFORE UPDATE ON moodboard_links
  WHEN NOT (OLD.withdrawn_at IS NULL AND NEW.withdrawn_at IS NOT NULL AND NEW.id IS OLD.id AND NEW.brand_id IS OLD.brand_id AND NEW.project_id IS OLD.project_id
            AND NEW.board_id IS OLD.board_id AND NEW.board_revision IS OLD.board_revision AND NEW.target_kind IS OLD.target_kind AND NEW.target_id IS OLD.target_id
            AND NEW.target_item IS OLD.target_item AND NEW.target_digest IS OLD.target_digest AND NEW.target_label IS OLD.target_label AND NEW.note IS OLD.note
            AND NEW.linked_by IS OLD.linked_by AND NEW.created_at IS OLD.created_at)
  BEGIN SELECT RAISE(ABORT, 'a moodboard link is only ever withdrawn, once'); END;
CREATE TRIGGER moodboard_links_no_delete BEFORE DELETE ON moodboard_links
  BEGIN SELECT RAISE(ABORT, 'moodboard links cannot be deleted'); END;

CREATE TABLE picture_stills (
  id INTEGER PRIMARY KEY,
  picture_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  source TEXT NOT NULL CHECK (source IN ('upload', 'studio')),
  ref TEXT NOT NULL,
  file_name TEXT NOT NULL,
  clip_sha256 TEXT NOT NULL CHECK (length(clip_sha256) = 64),
  clip_identity TEXT NOT NULL,
  frame INTEGER NOT NULL CHECK (frame >= 0),
  time_s REAL,
  taken_by TEXT NOT NULL DEFAULT 'founder' CHECK (taken_by = 'founder'),
  created_at TEXT NOT NULL,
  UNIQUE (brand_id, clip_sha256, frame),
  FOREIGN KEY (picture_id) REFERENCES pictures(id),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE INDEX picture_stills_picture ON picture_stills(picture_id);
CREATE TRIGGER picture_stills_immutable BEFORE UPDATE ON picture_stills
  BEGIN SELECT RAISE(ABORT, 'where a still came from cannot be changed'); END;
CREATE TRIGGER picture_stills_no_delete BEFORE DELETE ON picture_stills
  BEGIN SELECT RAISE(ABORT, 'where a still came from cannot be deleted'); END;
"""

# v25 (F4-D.2): plan and direction history gain the action 'restored' (docs/F4D2_ACCEPTANCE.md). SQLite cannot alter a CHECK: both tables are
# rebuilt with the same columns, rows, row ids, index names and triggers (as v5 did for plans). Nothing else changes; `made_in` is D.3.
MIGRATION_V25 = """
ALTER TABLE plan_revisions RENAME TO plan_revisions_v24;
CREATE TABLE plan_revisions (
  id INTEGER PRIMARY KEY,
  plan_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'saved', 'repinned', 'approved', 'superseded', 'discarded',
                                         'proposal_accepted', 'restored')),
  status TEXT NOT NULL,
  deliverables TEXT NOT NULL,
  content TEXT NOT NULL,
  sources TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY (plan_id, brand_id, project_id) REFERENCES plans(id, brand_id, project_id)
);
INSERT INTO plan_revisions (id, plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, detail, created_at)
  SELECT id, plan_id, brand_id, project_id, revision, action, status, deliverables, content, sources, detail, created_at FROM plan_revisions_v24;
DROP TRIGGER plan_revisions_immutable;
DROP TRIGGER plan_revisions_no_delete;
DROP TABLE plan_revisions_v24;
CREATE INDEX plan_revisions_plan_v5 ON plan_revisions(plan_id);
CREATE TRIGGER plan_revisions_immutable BEFORE UPDATE ON plan_revisions
  BEGIN SELECT RAISE(ABORT, 'plan history is immutable'); END;
CREATE TRIGGER plan_revisions_no_delete BEFORE DELETE ON plan_revisions
  BEGIN SELECT RAISE(ABORT, 'plan history cannot be deleted'); END;

ALTER TABLE direction_revisions RENAME TO direction_revisions_v24;
CREATE TABLE direction_revisions (
  id INTEGER PRIMARY KEY,
  direction_id TEXT NOT NULL,
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  revision INTEGER NOT NULL,
  action TEXT NOT NULL CHECK (action IN ('created', 'saved', 'approved', 'superseded', 'discarded', 'promoted', 'restored')),
  status TEXT NOT NULL,
  choices TEXT NOT NULL,
  note TEXT NOT NULL,
  evidence_links TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  FOREIGN KEY (direction_id, brand_id, project_id) REFERENCES directions(id, brand_id, project_id)
);
INSERT INTO direction_revisions (id, direction_id, brand_id, project_id, revision, action, status, choices, note, evidence_links, detail, created_at)
  SELECT id, direction_id, brand_id, project_id, revision, action, status, choices, note, evidence_links, detail, created_at FROM direction_revisions_v24;
DROP TRIGGER direction_revisions_immutable;
DROP TRIGGER direction_revisions_no_delete;
DROP TABLE direction_revisions_v24;
CREATE INDEX direction_revisions_dir ON direction_revisions(direction_id);
CREATE TRIGGER direction_revisions_immutable BEFORE UPDATE ON direction_revisions
  BEGIN SELECT RAISE(ABORT, 'direction history is immutable'); END;
CREATE TRIGGER direction_revisions_no_delete BEFORE DELETE ON direction_revisions
  BEGIN SELECT RAISE(ABORT, 'direction history cannot be deleted'); END;
"""

# v26 (F4-D.3, docs/F4D3_ACCEPTANCE.md §2 "Schema v26"): additive only. Where a content revision was made (`made_in`: NULL = unknown or not recorded,
# 'page', or a conversation id checked by the server), conversation references pinned to a plan or direction revision (`record_refs`, R1), and
# receipts of restore operations (`restore_receipts`: applied or fenced, so an uncertain restore is reconciled by its own operation id).
MIGRATION_V26 = """
ALTER TABLE plan_revisions ADD COLUMN made_in TEXT CHECK (made_in IS NULL OR made_in = 'page' OR (made_in GLOB 'cv_[0-9a-f]*' AND length(made_in) = 19));
ALTER TABLE direction_revisions ADD COLUMN made_in TEXT CHECK (made_in IS NULL OR made_in = 'page' OR (made_in GLOB 'cv_[0-9a-f]*' AND length(made_in) = 19));
ALTER TABLE moodboard_revisions ADD COLUMN made_in TEXT CHECK (made_in IS NULL OR made_in = 'page' OR (made_in GLOB 'cv_[0-9a-f]*' AND length(made_in) = 19));

CREATE TABLE record_refs (
  id TEXT PRIMARY KEY CHECK (id GLOB 'rr_[0-9a-f]*' AND length(id) = 19),
  brand_id TEXT NOT NULL REFERENCES brands(id),
  project_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('plan', 'direction')),
  record_id TEXT NOT NULL CHECK (length(record_id) = 19),
  revision INTEGER NOT NULL CHECK (revision >= 1),
  scope TEXT NOT NULL DEFAULT '' CHECK (scope = '' OR scope GLOB 'section:*' OR scope GLOB 'item:*' OR scope GLOB 'field:*' OR scope GLOB 'group:*'),
  digest TEXT NOT NULL CHECK (length(digest) = 64),
  label TEXT NOT NULL,
  created_by TEXT NOT NULL DEFAULT 'founder' CHECK (created_by = 'founder'),
  renews TEXT REFERENCES record_refs(id),
  created_at TEXT NOT NULL,
  withdrawn_at TEXT,
  withdraw_reason TEXT,
  CHECK ((withdrawn_at IS NULL) = (withdraw_reason IS NULL)),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
CREATE UNIQUE INDEX record_refs_active ON record_refs(conversation_id, kind, record_id, scope) WHERE withdrawn_at IS NULL;
CREATE INDEX record_refs_record ON record_refs(brand_id, project_id, kind, record_id);
CREATE TRIGGER record_refs_scope BEFORE INSERT ON record_refs
  WHEN NOT EXISTS (SELECT 1 FROM conversations WHERE id = NEW.conversation_id AND brand_id = NEW.brand_id AND project_id = NEW.project_id)
    OR (NEW.kind = 'plan' AND NOT EXISTS (SELECT 1 FROM plan_revisions WHERE plan_id = NEW.record_id AND brand_id = NEW.brand_id
                                          AND project_id = NEW.project_id AND revision = NEW.revision))
    OR (NEW.kind = 'direction' AND NOT EXISTS (SELECT 1 FROM direction_revisions WHERE direction_id = NEW.record_id AND brand_id = NEW.brand_id
                                               AND project_id = NEW.project_id AND revision = NEW.revision))
    OR (NEW.renews IS NOT NULL AND NOT EXISTS (SELECT 1 FROM record_refs WHERE id = NEW.renews AND conversation_id = NEW.conversation_id
                                               AND brand_id = NEW.brand_id AND project_id = NEW.project_id AND kind = NEW.kind))
  BEGIN SELECT RAISE(ABORT, 'a record reference stays inside its conversation, workspace and project'); END;
CREATE TRIGGER record_refs_withdraw_once BEFORE UPDATE ON record_refs
  WHEN NOT (OLD.withdrawn_at IS NULL AND NEW.withdrawn_at IS NOT NULL AND NEW.id IS OLD.id AND NEW.brand_id IS OLD.brand_id AND NEW.project_id IS OLD.project_id
            AND NEW.conversation_id IS OLD.conversation_id AND NEW.kind IS OLD.kind AND NEW.record_id IS OLD.record_id AND NEW.revision IS OLD.revision
            AND NEW.scope IS OLD.scope AND NEW.digest IS OLD.digest AND NEW.label IS OLD.label AND NEW.created_by IS OLD.created_by
            AND NEW.renews IS OLD.renews AND NEW.created_at IS OLD.created_at)
  BEGIN SELECT RAISE(ABORT, 'a record reference is only ever withdrawn, once'); END;
CREATE TRIGGER record_refs_no_delete BEFORE DELETE ON record_refs
  BEGIN SELECT RAISE(ABORT, 'record references cannot be deleted'); END;

CREATE TABLE restore_receipts (
  operation TEXT PRIMARY KEY CHECK (operation GLOB 'ro_[0-9a-f]*' AND length(operation) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('plan', 'direction')),
  outcome TEXT NOT NULL CHECK (outcome IN ('applied', 'fenced')),
  address TEXT,
  created_at TEXT NOT NULL,
  CHECK ((outcome = 'applied') = (address IS NOT NULL)),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id)
);
CREATE TRIGGER restore_receipts_immutable BEFORE UPDATE ON restore_receipts
  BEGIN SELECT RAISE(ABORT, 'restore receipts are immutable'); END;
CREATE TRIGGER restore_receipts_no_delete BEFORE DELETE ON restore_receipts
  BEGIN SELECT RAISE(ABORT, 'restore receipts cannot be deleted'); END;
"""

# F4-D.3R (docs/F4D3R_ACCEPTANCE.md H-d): indexes only, so that reference history and "saved here" pages read a bounded number of rows.
MIGRATION_V27 = """
CREATE INDEX record_refs_history ON record_refs(conversation_id) WHERE withdrawn_at IS NOT NULL;
CREATE INDEX plan_revisions_made_in ON plan_revisions(made_in, created_at, id) WHERE made_in IS NOT NULL;
CREATE INDEX direction_revisions_made_in ON direction_revisions(made_in, created_at, id) WHERE made_in IS NOT NULL;
CREATE INDEX moodboard_revisions_made_in ON moodboard_revisions(made_in, created_at, id) WHERE made_in IS NOT NULL;
"""

JSON_FIELDS = ("values", "palette", "typography", "content_pillars")
WS_PALETTE = ("#3D5A80", "#B5523B", "#2E7D5B", "#7A4E9E", "#C08A1E", "#1F7A8C", "#A23B6B", "#4F5D2F")
MAX_WORKSPACES = 200  # practical limit (W1.5 W15); storage is limited separately by the quota


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# F4-D.4 (docs/F4D4_ACCEPTANCE.md §3, U1-U10): additive only. Receipts of inline save dispatches, so that an uncertain save is reconciled by its own
# operation id: applied (written in the save's transaction) or fenced by a check (a late arrival of that save is then refused).
MIGRATION_V28 = """
CREATE TABLE edit_receipts (
  operation TEXT PRIMARY KEY CHECK (operation GLOB 'eo_[0-9a-f]*' AND length(operation) = 19),
  brand_id TEXT NOT NULL,
  project_id TEXT NOT NULL,
  conversation_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('plan', 'direction')),
  record_id TEXT NOT NULL CHECK (length(record_id) = 19),
  base_revision INTEGER NOT NULL CHECK (base_revision >= 1),
  outcome TEXT NOT NULL CHECK (outcome IN ('applied', 'fenced')),
  revision INTEGER CHECK (revision IS NULL OR revision = base_revision + 1),
  created_at TEXT NOT NULL,
  CHECK ((outcome = 'applied') = (revision IS NOT NULL)),
  FOREIGN KEY (project_id, brand_id) REFERENCES projects(id, brand_id),
  FOREIGN KEY (conversation_id, brand_id) REFERENCES conversations(id, brand_id)
);
CREATE INDEX edit_receipts_record ON edit_receipts(brand_id, project_id, kind, record_id);
CREATE TRIGGER edit_receipts_immutable BEFORE UPDATE ON edit_receipts
  BEGIN SELECT RAISE(ABORT, 'edit receipts are immutable'); END;
CREATE TRIGGER edit_receipts_no_delete BEFORE DELETE ON edit_receipts
  BEGIN SELECT RAISE(ABORT, 'edit receipts cannot be deleted'); END;
"""


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(8)}"


class Store:
    def __init__(self, path):
        self.path = str(path)
        with self._conn() as c:
            c.execute("PRAGMA journal_mode=WAL")
            ver = c.execute("PRAGMA user_version").fetchone()[0]
            V13 = MIGRATION_V13 + MIGRATION_V14 + MIGRATION_V15 + MIGRATION_V16 + MIGRATION_V17 + MIGRATION_V18 + MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22
            V9 = MIGRATION_V9 + MIGRATION_V10 + MIGRATION_V11 + MIGRATION_V12 + V13
            V = MIGRATION_V4 + MIGRATION_V5 + MIGRATION_V6 + MIGRATION_V7 + MIGRATION_V8 + V9
            steps = {0: SCHEMA + MIGRATION_V2 + MIGRATION_V3 + V, 1: MIGRATION_V2 + MIGRATION_V3 + V,
                     2: MIGRATION_V3 + V, 3: V, 4: MIGRATION_V5 + MIGRATION_V6 + MIGRATION_V7 + MIGRATION_V8 + V9,
                     5: MIGRATION_V6 + MIGRATION_V7 + MIGRATION_V8 + V9,
                     6: MIGRATION_V7 + MIGRATION_V8 + V9, 7: MIGRATION_V8 + V9, 8: V9, 9: MIGRATION_V10 + MIGRATION_V11 + MIGRATION_V12 + V13,
                     10: MIGRATION_V11 + MIGRATION_V12 + V13, 11: MIGRATION_V12 + V13, 12: V13, 13: MIGRATION_V14 + MIGRATION_V15 + MIGRATION_V16 + MIGRATION_V17 + MIGRATION_V18 + MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22,
                     14: MIGRATION_V15 + MIGRATION_V16 + MIGRATION_V17 + MIGRATION_V18 + MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22, 15: MIGRATION_V16 + MIGRATION_V17 + MIGRATION_V18 + MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22,
                     16: MIGRATION_V17 + MIGRATION_V18 + MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22, 17: MIGRATION_V18 + MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22, 18: MIGRATION_V19 + MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22, 19: MIGRATION_V20 + MIGRATION_V21 + MIGRATION_V22, 20: MIGRATION_V21 + MIGRATION_V22, 21: MIGRATION_V22}
            steps = {**{k: x + MIGRATION_V23 for k, x in steps.items()}, 22: MIGRATION_V23}  # F4-C.1
            steps = {**{k: x + MIGRATION_V24 for k, x in steps.items()}, 23: MIGRATION_V24}  # F4-C.3
            steps = {**{k: x + MIGRATION_V25 for k, x in steps.items()}, 24: MIGRATION_V25}  # F4-D.2
            steps = {**{k: x + MIGRATION_V26 for k, x in steps.items()}, 25: MIGRATION_V26}  # F4-D.3
            steps = {**{k: x + MIGRATION_V27 for k, x in steps.items()}, 26: MIGRATION_V27}  # F4-D.3R
            steps = {**{k: x + MIGRATION_V28 for k, x in steps.items()}, 27: MIGRATION_V28}  # F4-D.4
            if ver in steps:  # migrate in one transaction
                c.executescript("BEGIN;" + steps[ver] + f"PRAGMA user_version={SCHEMA_VERSION}; COMMIT;")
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
                "SELECT b.id, b.name, b.description, b.palette, b.updated_at, b.version, b.ws_color, b.ws_icon,"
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
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                n = c.execute("SELECT count(*) FROM brands").fetchone()[0]
                if n >= MAX_WORKSPACES:
                    raise Conflict(f"workspace limit reached ({MAX_WORKSPACES})")
                if "ws_color" not in fields:
                    fields = {**fields, "ws_color": WS_PALETTE[n % len(WS_PALETTE)]}
                cols = list(fields)
                vals = [json.dumps(fields[k]) if k in JSON_FIELDS else fields[k] for k in cols]
                c.execute(f"INSERT INTO brands (id, {', '.join(_q(k) for k in cols)}, created_at, updated_at)"
                          f" VALUES (?, {', '.join('?' for _ in cols)}, ?, ?)", [bid, *vals, ts, ts])
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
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
    # ---------- workspace facts (F2-B R1) ----------
    MAX_ACTIVE_FACTS = 200

    def list_facts(self, brand_id, active_only=False, c=None):
        if c is None:
            self.get_brand(brand_id)
            with self._conn() as c2:
                return self.list_facts(brand_id, active_only, c2)
        q = "SELECT * FROM workspace_facts WHERE brand_id = ?" + (" AND status = 'active'" if active_only else "")
        return [dict(r) for r in c.execute(q + " ORDER BY created_at, id", (brand_id,)).fetchall()]

    def get_fact(self, brand_id, fact_id, c=None):
        if c is None:
            with self._conn() as c2:
                return self.get_fact(brand_id, fact_id, c2)
        row = c.execute("SELECT * FROM workspace_facts WHERE id = ? AND brand_id = ?", (fact_id, brand_id)).fetchone()
        if not row:
            raise NotFound("fact")
        return dict(row)

    def create_fact(self, brand_id, f):
        self.get_brand(brand_id)
        fid, ts = new_id("wf"), now()
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                if f["supersedes"]:
                    old = self.get_fact(brand_id, f["supersedes"], c)  # workspace-scoped: another workspace's id is 404
                    if old["status"] != "active":
                        raise Conflict("only an active fact can be corrected")
                n = c.execute("SELECT count(*) FROM workspace_facts WHERE brand_id = ? AND status = 'active'", (brand_id,)).fetchone()[0]
                if n - (1 if f["supersedes"] else 0) >= self.MAX_ACTIVE_FACTS:
                    raise Conflict(f"this workspace already has {self.MAX_ACTIVE_FACTS} active facts; retire one first")
                c.execute("INSERT INTO workspace_facts (id, brand_id, category, subject, statement, provenance, source_note,"
                          " supersedes, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                          (fid, brand_id, f["category"], f["subject"], f["statement"], f["provenance"], f["source_note"],
                           f["supersedes"], ts))
                if f["supersedes"]:
                    c.execute("UPDATE workspace_facts SET status = 'retired', retired_at = ?, superseded_by = ? WHERE id = ? AND brand_id = ?",
                              (ts, fid, f["supersedes"], brand_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_fact(brand_id, fid)

    def retire_fact(self, brand_id, fact_id):
        self.get_brand(brand_id)
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                old = self.get_fact(brand_id, fact_id, c)
                if old["status"] != "active":
                    raise Conflict("this fact is already retired")
                c.execute("UPDATE workspace_facts SET status = 'retired', retired_at = ? WHERE id = ? AND brand_id = ?",
                          (now(), fact_id, brand_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_fact(brand_id, fact_id)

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

    def update_project(self, brand_id, project_id, base_version, fields):
        """Optimistic concurrency (W1b C1): a stale base_version is rejected, never merged."""
        sets = ", ".join(f"{k} = ?" for k in fields)
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                row = c.execute("SELECT version FROM projects WHERE id = ? AND brand_id = ?",
                                (project_id, brand_id)).fetchone()
                if not row:
                    raise NotFound("project")
                if row["version"] != base_version:
                    raise Conflict(f"project changed since version {base_version}"
                                   f" (now {row['version']}); reload before editing")
                c.execute(f"UPDATE projects SET {sets}, version = version + 1, updated_at = ?"
                          " WHERE id = ? AND brand_id = ? AND version = ?",
                          [*fields.values(), now(), project_id, brand_id, base_version])
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_project(brand_id, project_id)

    # ---------- briefs (versioned, append-only) ----------
    def list_briefs(self, brand_id, project_id):
        self.get_project(brand_id, project_id)
        with self._conn() as c:
            rows = c.execute("SELECT * FROM briefs WHERE project_id = ? AND brand_id = ?"
                             " ORDER BY version DESC", (project_id, brand_id)).fetchall()
        return [dict(r) for r in rows]

    def add_brief(self, brand_id, project_id, f, base_version):
        """base_version = the latest version the form was based on (0 for none). A repeat or
        concurrent submission based on the same version is rejected (W1b C3)."""
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                if not c.execute("SELECT 1 FROM projects WHERE id = ? AND brand_id = ?",
                                 (project_id, brand_id)).fetchone():
                    raise NotFound("project")
                ver = c.execute("SELECT coalesce(max(version), 0) + 1 FROM briefs WHERE project_id = ?",
                                (project_id,)).fetchone()[0]
                if ver - 1 != base_version:
                    raise Conflict(f"brief is now at version {ver - 1}, not {base_version};"
                                   " it was saved already or changed elsewhere. Reload before saving")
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

    # ---------- workspace UI state (W1.5; global application state, not creative data) ----------
    def get_ui_state(self):
        with self._conn() as c:
            row = c.execute("SELECT active_workspace, previous_workspace FROM ui_state WHERE id = 1").fetchone()
            rows = c.execute("SELECT brand_id, last_route, active_project FROM workspace_ui").fetchall()
        return {"active": row["active_workspace"] if row else None,
                "previous": row["previous_workspace"] if row else None,
                "last_routes": {r["brand_id"]: r["last_route"] for r in rows},
                "active_projects": {r["brand_id"]: r["active_project"] for r in rows if r["active_project"]}}  # W4-B P10a

    def set_ui_state(self, active, route, project=None):
        """Make `active` the active workspace (the old one becomes previous) and remember its route.
        The route may name no other workspace (checked in validation and again here)."""
        self.get_brand(active)
        ts = now()
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                row = c.execute("SELECT active_workspace, previous_workspace FROM ui_state WHERE id = 1").fetchone()
                cur, prev = (row["active_workspace"], row["previous_workspace"]) if row else (None, None)
                if cur != active:
                    prev = cur if cur else prev
                c.execute("INSERT INTO ui_state (id, active_workspace, previous_workspace, updated_at) VALUES (1, ?, ?, ?)"
                          " ON CONFLICT(id) DO UPDATE SET active_workspace=excluded.active_workspace,"
                          " previous_workspace=excluded.previous_workspace, updated_at=excluded.updated_at",
                          (active, prev, ts))
                if project is not None and not c.execute("SELECT 1 FROM projects WHERE id=? AND brand_id=?", (project, active)).fetchone():
                    raise NotFound("project")  # W4-B P10a: never another workspace's project
                if route is not None:
                    c.execute("INSERT INTO workspace_ui (brand_id, last_route, updated_at) VALUES (?, ?, ?)"
                              " ON CONFLICT(brand_id) DO UPDATE SET last_route=excluded.last_route, updated_at=excluded.updated_at",
                              (active, route, ts))
                if project is not None:
                    c.execute("INSERT INTO workspace_ui (brand_id, last_route, active_project, updated_at) VALUES (?, ?, ?, ?)"
                              " ON CONFLICT(brand_id) DO UPDATE SET active_project=excluded.active_project, updated_at=excluded.updated_at",
                              (active, route or "#/partner", project, ts))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return self.get_ui_state()

    # ---------- global founder notes (application-wide; never workspace data, never in AI context) ----------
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

    # ---------- sessions and launch codes (W1b C4: stored hashed; survive restarts) ----------
    @staticmethod
    def _h(token):
        return hashlib.sha256(token.encode()).hexdigest()

    def add_launch_code(self, ttl):
        code = secrets.token_urlsafe(24)
        with self._conn() as c:
            c.execute("DELETE FROM launch_codes WHERE expires < ?", (time.time(),))
            c.execute("INSERT INTO launch_codes (code_hash, expires) VALUES (?, ?)", (self._h(code), time.time() + ttl))
        return code

    def clear_launch_codes(self):
        with self._conn() as c:
            c.execute("DELETE FROM launch_codes")

    def redeem_launch_code(self, code, session_ttl):
        """Single use: the code row is deleted in the same transaction that creates the session."""
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                cur = c.execute("DELETE FROM launch_codes WHERE code_hash = ? AND expires >= ?",
                                (self._h(code), time.time()))
                if cur.rowcount != 1:
                    c.execute("COMMIT")
                    return None
                token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
                c.execute("DELETE FROM sessions WHERE expires < ?", (time.time(),))
                c.execute("INSERT INTO sessions (token_hash, csrf, expires) VALUES (?, ?, ?)",
                          (self._h(token), csrf, time.time() + session_ttl))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise
        return token

    def get_session(self, token):
        # Lookup by SHA-256 of the token: the comparison is on a hash, so timing reveals nothing usable.
        with self._conn() as c:
            row = c.execute("SELECT csrf, expires FROM sessions WHERE token_hash = ?", (self._h(token),)).fetchone()
        if not row or row["expires"] < time.time():
            return None
        return {"csrf": row["csrf"], "expires": row["expires"]}

    # ---------- reference uploads and assets (brand + project scoped) ----------
    def start_upload(self, brand_id, project_id, filename, declared):
        self.get_project(brand_id, project_id)
        uid = new_id("up")
        with self._conn() as c:
            c.execute("INSERT INTO uploads (id, brand_id, project_id, original_filename, declared_bytes, state,"
                      " created_at) VALUES (?,?,?,?,?, 'receiving', ?)", (uid, brand_id, project_id, filename, declared, now()))
        return uid

    def fail_upload(self, upload_id, received, error):
        with self._conn() as c:
            c.execute("UPDATE uploads SET state='failed', received_bytes=?, error=?, finished_at=?"
                      " WHERE id=? AND state='receiving'", (received, error[:500], now(), upload_id))

    def complete_upload(self, upload_id, asset):
        """Asset row and upload completion commit together: no asset without a completed upload."""
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                up = c.execute("SELECT * FROM uploads WHERE id=? AND state='receiving'", (upload_id,)).fetchone()
                if not up:
                    raise Conflict("upload is no longer receiving")
                dup = c.execute("SELECT id FROM assets WHERE project_id=? AND sha256=?",
                                (up["project_id"], asset["sha256"])).fetchone()
                if dup:
                    raise Conflict(f"this file is already in the project as {dup['id']}")
                c.execute("INSERT INTO assets (id, brand_id, project_id, original_filename, storage_name, container,"
                          " bytes, sha256, media, authorisation, authorised_at, upload_id, created_at)"
                          " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (asset["id"], up["brand_id"], up["project_id"], up["original_filename"], asset["storage_name"],
                           asset["container"], asset["bytes"], asset["sha256"], json.dumps(asset["media"]),
                           asset["authorisation"], asset["authorised_at"], upload_id, now()))
                c.execute("UPDATE uploads SET state='completed', received_bytes=?, asset_id=?, finished_at=? WHERE id=?",
                          (asset["bytes"], asset["id"], now(), upload_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    def recover_interrupted(self):
        """At startup: uploads or jobs left running by a stopped process are failed, never completed."""
        ts = now()
        with self._conn() as c:
            n_up = c.execute("UPDATE uploads SET state='failed', error='interrupted: the application stopped during"
                             " the upload', finished_at=? WHERE state='receiving'", (ts,)).rowcount
            jobs = [r["id"] for r in c.execute("SELECT id FROM jobs WHERE state='processing'").fetchall()]
            c.execute("UPDATE jobs SET state='failed', error='interrupted: the application stopped during processing;"
                      " partial output was discarded. Start a new analysis.', finished_at=? WHERE state='processing'", (ts,))
            c.execute("UPDATE jobs SET state='cancelled', error='cancel requested before restart', finished_at=?"
                      " WHERE state='queued' AND cancel_requested=1", (ts,))
        return n_up, jobs

    def list_uploads(self, brand_id, project_id, limit=20):
        self.get_project(brand_id, project_id)
        with self._conn() as c:
            rows = c.execute("SELECT * FROM uploads WHERE brand_id=? AND project_id=? ORDER BY created_at DESC LIMIT ?",
                             (brand_id, project_id, limit)).fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _asset_row(r):
        d = dict(r)
        d["media"] = json.loads(d["media"])
        return d

    def list_assets(self, brand_id, project_id):
        self.get_project(brand_id, project_id)
        with self._conn() as c:
            rows = c.execute("SELECT * FROM assets WHERE brand_id=? AND project_id=? ORDER BY created_at DESC",
                             (brand_id, project_id)).fetchall()
            out = []
            for r in rows:
                d = self._asset_row(r)
                j = c.execute("SELECT id, state, stage, stages_done, error, created_at, finished_at FROM jobs"
                              " WHERE asset_id=? ORDER BY created_at DESC, rowid DESC LIMIT 1", (d["id"],)).fetchone()
                d["latest_job"] = self._job_row(j) if j else None
                out.append(d)
        return out

    def get_asset(self, brand_id, project_id, asset_id):
        with self._conn() as c:
            r = c.execute("SELECT * FROM assets WHERE id=? AND brand_id=? AND project_id=?",
                          (asset_id, brand_id, project_id)).fetchone()
        if not r:
            raise NotFound("asset")
        return self._asset_row(r)

    def workspace_bytes(self):
        """W1c R5: originals + measured analysis outputs (DB sums only; bounded)."""
        with self._conn() as c:
            return self.bytes_in(c)

    @staticmethod
    def bytes_in(c):
        orig = c.execute("SELECT coalesce(sum(bytes), 0) FROM assets").fetchone()[0]
        ana = c.execute("SELECT coalesce(sum(bytes), 0) FROM job_storage").fetchone()[0]
        img = c.execute("SELECT coalesce(sum(bytes), 0) FROM picture_files WHERE state='present'").fetchone()[0]  # F4-C.1: originals and copies
        return {"originals": orig, "analysis": ana, "board_images": img, "total": orig + ana + img}

    def jobs_missing_storage(self):
        with self._conn() as c:
            return [(r[0], r[1]) for r in c.execute(
                "SELECT j.id, j.asset_id FROM jobs j LEFT JOIN job_storage s ON s.job_id = j.id"
                " WHERE j.state = 'completed' AND s.job_id IS NULL").fetchall()]

    def record_job_storage(self, job_id, nbytes):
        with self._conn() as c:
            c.execute("INSERT OR REPLACE INTO job_storage (job_id, bytes, measured_at) VALUES (?, ?, ?)",
                      (job_id, int(nbytes), now()))

    def asset_ids(self):
        with self._conn() as c:
            return {r[0] for r in c.execute("SELECT id FROM assets").fetchall()}

    def completed_job_dirs(self):
        with self._conn() as c:
            return {(r[0], r[1]) for r in c.execute("SELECT asset_id, id FROM jobs WHERE state = 'completed'").fetchall()}

    def storage_breakdown(self):
        """Per brand -> project -> asset: original bytes, analysis bytes, job counts (DB only)."""
        with self._conn() as c:
            rows = c.execute(
                "SELECT b.id AS brand_id, b.name AS brand_name, p.id AS project_id, p.name AS project_name,"
                " a.id AS asset_id, a.original_filename, a.bytes AS original_bytes, a.created_at,"
                " (SELECT coalesce(sum(s.bytes), 0) FROM jobs j JOIN job_storage s ON s.job_id = j.id"
                "   WHERE j.asset_id = a.id) AS analysis_bytes,"
                " (SELECT count(*) FROM jobs j WHERE j.asset_id = a.id AND j.state = 'completed') AS completed_jobs,"
                " (SELECT count(*) FROM jobs j WHERE j.asset_id = a.id) AS jobs"
                " FROM assets a JOIN projects p ON p.id = a.project_id AND p.brand_id = a.brand_id"
                " JOIN brands b ON b.id = a.brand_id ORDER BY b.name COLLATE NOCASE, p.name COLLATE NOCASE, a.created_at").fetchall()
        brands = {}
        for r in rows:
            b = brands.setdefault(r["brand_id"], {"id": r["brand_id"], "name": r["brand_name"], "projects": {}})
            pr = b["projects"].setdefault(r["project_id"], {"id": r["project_id"], "name": r["project_name"], "assets": []})
            pr["assets"].append({k: r[k] for k in ("asset_id", "original_filename", "original_bytes", "analysis_bytes",
                                                   "completed_jobs", "jobs", "created_at")})
        out = []
        for b in brands.values():
            b["projects"] = list(b["projects"].values())
            for pr in b["projects"]:
                pr["original_bytes"] = sum(a["original_bytes"] for a in pr["assets"])
                pr["analysis_bytes"] = sum(a["analysis_bytes"] for a in pr["assets"])
            b["original_bytes"] = sum(pr["original_bytes"] for pr in b["projects"])
            b["analysis_bytes"] = sum(pr["analysis_bytes"] for pr in b["projects"])
            out.append(b)
        return out

    # ---------- analysis jobs ----------
    @staticmethod
    def _job_row(r):
        d = dict(r)
        for k in ("stages_done", "params", "summary", "resources"):
            if k in d and d[k] is not None:
                d[k] = json.loads(d[k])
        return d

    def create_job(self, brand_id, project_id, asset_id, params):
        self.get_asset(brand_id, project_id, asset_id)
        jid = new_id("jb")
        try:
            with self._conn() as c:
                c.execute("INSERT INTO jobs (id, brand_id, project_id, asset_id, state, params, created_at)"
                          " VALUES (?,?,?,?, 'queued', ?, ?)", (jid, brand_id, project_id, asset_id, json.dumps(params), now()))
        except sqlite3.IntegrityError as e:
            if "jobs.asset_id" in str(e) or "UNIQUE" in str(e):
                raise Conflict("an analysis of this asset is already queued or processing")
            raise
        return self.get_job(brand_id, project_id, jid)

    def get_job(self, brand_id, project_id, job_id, asset_id=None):
        q, a = "SELECT * FROM jobs WHERE id=? AND brand_id=? AND project_id=?", [job_id, brand_id, project_id]
        if asset_id:
            q, a = q + " AND asset_id=?", a + [asset_id]
        with self._conn() as c:
            r = c.execute(q, a).fetchone()
        if not r:
            raise NotFound("job")
        return self._job_row(r)

    def job_by_id(self, job_id):
        """Internal (worker) lookup only; never reachable from a request without scope checks."""
        with self._conn() as c:
            r = c.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return self._job_row(r) if r else None

    def jobs_for_asset(self, brand_id, project_id, asset_id):
        with self._conn() as c:
            rows = c.execute("SELECT * FROM jobs WHERE asset_id=? AND brand_id=? AND project_id=?"
                             " ORDER BY created_at DESC, rowid DESC", (asset_id, brand_id, project_id)).fetchall()
        return [self._job_row(r) for r in rows]

    def next_queued_job(self):
        with self._conn() as c:
            r = c.execute("SELECT * FROM jobs WHERE state='queued' ORDER BY created_at, rowid LIMIT 1").fetchone()
        return self._job_row(r) if r else None

    def start_job(self, job_id):
        with self._conn() as c:
            n = c.execute("UPDATE jobs SET state='processing', started_at=?, stage='starting'"
                          " WHERE id=? AND state='queued' AND cancel_requested=0", (now(), job_id)).rowcount
        return n == 1

    def job_stage_done(self, job_id, stage, next_stage):
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                r = c.execute("SELECT stages_done FROM jobs WHERE id=? AND state='processing'", (job_id,)).fetchone()
                if r:
                    done = json.loads(r["stages_done"]) + [stage]
                    c.execute("UPDATE jobs SET stages_done=?, stage=? WHERE id=?", (json.dumps(done), next_stage, job_id))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    def request_cancel(self, brand_id, project_id, job_id):
        """Queued: cancelled at once. Processing: flagged; the runner stops the worker and records it."""
        job = self.get_job(brand_id, project_id, job_id)
        with self._conn() as c:
            if job["state"] == "queued":
                c.execute("UPDATE jobs SET state='cancelled', cancel_requested=1, error='cancelled by the founder"
                          " before it started', finished_at=? WHERE id=? AND state='queued'", (now(), job_id))
            elif job["state"] == "processing":
                c.execute("UPDATE jobs SET cancel_requested=1 WHERE id=? AND state='processing'", (job_id,))
            else:
                raise Conflict(f"a {job['state']} job cannot be cancelled")
        return self.get_job(brand_id, project_id, job_id)

    def cancel_requested(self, job_id):
        with self._conn() as c:
            r = c.execute("SELECT cancel_requested FROM jobs WHERE id=?", (job_id,)).fetchone()
        return bool(r and r[0])

    def finish_job(self, job_id, state, error=None, resources=None):
        assert state in ("failed", "cancelled")
        with self._conn() as c:
            c.execute("UPDATE jobs SET state=?, error=?, resources=?, finished_at=? WHERE id=? AND state='processing'",
                      (state, (error or "")[:1000] or None, json.dumps(resources) if resources else None, now(), job_id))

    def complete_job(self, job, evidence, summary, resources, analysis_version, output_bytes=0):
        """Evidence rows and the completed state commit together, or not at all."""
        with self._conn() as c:
            c.execute("BEGIN IMMEDIATE")
            try:
                st = c.execute("SELECT state FROM jobs WHERE id=?", (job["id"],)).fetchone()["state"]
                if st != "processing":
                    raise Conflict(f"job is {st}, not processing")
                c.executemany(
                    "INSERT INTO evidence (ref, job_id, asset_id, brand_id, project_id, type, t_start, t_end, frames,"
                    " value, method, uncertainty) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    [(e["id"], job["id"], job["asset_id"], job["brand_id"], job["project_id"], e["type"], e["t_start"],
                      e["t_end"], json.dumps(e["frames"]) if e["frames"] is not None else None, json.dumps(e["value"]),
                      e["method"], e["uncertainty"]) for e in evidence])
                c.execute("UPDATE jobs SET state='completed', stage=NULL, summary=?, resources=?, analysis_version=?,"
                          " finished_at=? WHERE id=?", (json.dumps(summary), json.dumps(resources), analysis_version,
                                                         now(), job["id"]))
                c.execute("INSERT OR REPLACE INTO job_storage (job_id, bytes, measured_at) VALUES (?, ?, ?)",
                          (job["id"], int(output_bytes), now()))
                c.execute("COMMIT")
            except BaseException:
                if c.in_transaction:
                    c.execute("ROLLBACK")
                raise

    def list_evidence(self, brand_id, project_id, asset_id, job_id):
        with self._conn() as c:
            rows = c.execute("SELECT ref, type, t_start, t_end, frames, value, method, uncertainty FROM evidence"
                             " WHERE job_id=? AND asset_id=? AND brand_id=? AND project_id=? ORDER BY id",
                             (job_id, asset_id, brand_id, project_id)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["frames"] = json.loads(d["frames"]) if d["frames"] else None
            d["value"] = json.loads(d["value"])
            d["source"] = {"asset_id": asset_id, "job_id": job_id}
            out.append(d)
        return out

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

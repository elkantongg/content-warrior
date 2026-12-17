"""Local HTTP server (stdlib). Loopback only.

Request protections, all enforced here at execution time:
- binds 127.0.0.1 only; the Host header must be this loopback origin (blocks DNS rebinding);
- a per-launch, single-use launch code is exchanged for an HttpOnly, SameSite=Strict session
  cookie; every API call needs that session;
- state-changing requests also need a same-origin `Origin` header, a per-session CSRF token in
  `X-CW-CSRF`, `Content-Type: application/json` and a body of at most 64 KiB;
- identifiers and bodies are validated against explicit schemas before any database access;
- responses carry a strict Content-Security-Policy; the frontend writes data with textContent only.

W1b additions:
- launch codes and sessions are stored hashed in SQLite (survive restarts; `--new-link` issues a
  code to the running server);
- at most MAX_THREADS concurrent request threads; extra connections get 503 and are closed;
- reference upload is the only non-JSON mutation: same session, Origin and CSRF checks, plus an
  explicit authorisation header; the body is streamed to disk, never held in memory;
- media is served only through brand+project-scoped id routes; Range requests are bounded.
"""
import hmac
import json
import os
import re
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import analysis
from . import validation as v
from .media import UploadRejected
from . import consultation as cons
from .consultation import Consultation
from . import planning as plan
from .planning import Planning
from .planning_export import export_file
from . import moodboards as moods
from .moodboard_export import export_file as mood_export
from .moodlinks import Links
from .stills import Stills
from . import versions
from . import approval  # F4-D.4
from . import restore as rst
from . import recordrefs as rr  # F4-D.3R: editing grants
from . import pictures as pics
from .pictures import Gone
from . import proposals as props
from .office import Office
from .proposals import Bridge
from . import conversations as conv
from . import editing as ed
from .conversations import Conversations
from .runtime import Runtime
from .store import MAX_WORKSPACES, Conflict, NotFound

MAX_BODY = 64 * 1024
LARGE_BODY = 1 << 20  # W1e R4: plan saves and proposal import/accept carry realistic documents
SESSION_TTL = 12 * 3600
LAUNCH_TTL = 30 * 60
MAX_THREADS = 32
MAX_RANGE = 8 << 20  # bytes per media response
STREAM_CHUNK = 256 << 10
WEB_DIR = Path(__file__).parent / "web"
STATIC = {  # fixed whitelist; no request path ever reaches the filesystem
    "/": ("index.html", "text/html; charset=utf-8"),
    "/static/app.css": ("app.css", "text/css; charset=utf-8"),
    "/static/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/static/consult.js": ("consult.js", "text/javascript; charset=utf-8"),
    "/static/plan.js": ("plan.js", "text/javascript; charset=utf-8"),
    "/static/bridge.js": ("bridge.js", "text/javascript; charset=utf-8"),
    "/static/partner.js": ("partner.js", "text/javascript; charset=utf-8"),
    "/static/office.js": ("office.js", "text/javascript; charset=utf-8"),
    "/static/studio.js": ("studio.js", "text/javascript; charset=utf-8"),
    "/static/assist.js": ("assist.js", "text/javascript; charset=utf-8"),  # W3-C
    "/static/overview.js": ("overview.js", "text/javascript; charset=utf-8"),  # W4-A
    "/static/inline.js": ("inline.js", "text/javascript; charset=utf-8"),  # F4-D.3
    "/static/agency.js": ("agency.js", "text/javascript; charset=utf-8"),  # W4-C
    "/static/production.js": ("production.js", "text/javascript; charset=utf-8"),  # W4-B
    "/static/footage.js": ("footage.js", "text/javascript; charset=utf-8"),  # F4-A
    "/static/moodboard.js": ("moodboard.js", "text/javascript; charset=utf-8"),  # F4-C.2
    "/static/moodlink.js": ("moodlink.js", "text/javascript; charset=utf-8"),  # F4-C.3
    "/static/versions.js": ("versions.js", "text/javascript; charset=utf-8"),  # F4-D.1
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")

# What the navigation shows. Status must match reality: the A9 test calls every `api` path and
# expects 200 for available/partial items and 404 for unavailable ones.
CAPABILITIES = [
    {"key": "partner", "label": "Creative partner", "status": "partial", "api": "/api/brands",
     "detail": "Workspace and project conversations (stored per workspace; no brief, project or plan needed), with "
               "optional structured proposals checked for task scope, locks and earlier rejections. Replies need a runtime "
               "the founder has authorised; none is by default, so messages are stored and not sent. The MANUAL AI bridge "
               "remains as a fallback."},
    {"key": "brands", "label": "Brand knowledge", "status": "available", "api": "/api/brands",
     "detail": "Create, view and edit brand records, revision history and approved decisions."},
    {"key": "projects", "label": "Projects", "status": "available", "api": "/api/workspace-state",
     "detail": "This workspace's projects, with versioned briefs and project creative direction."},
    {"key": "references", "label": "References", "status": "available", "api": "/api/references/limits",
     "detail": "Upload reference videos you are authorised to analyse, per brand and project. Shots, pacing, "
               "colour and audio are measured deterministically (no AI interpretation). Accuracy is verified "
               "on synthetic test fixtures only."},
    {"key": "moodboards", "label": "Moodboards", "status": "available", "api": "/api/workspace-state",
     "detail": "F4-C.2: optional boards of pictures, reference frames, colours and words, for a project or the whole workspace. Arranged and "
               "described by you: nothing is suggested, recognised or generated. Not yet connected to conversations, directions or shots."},
    {"key": "consultation", "label": "Creative consultation", "status": "available",
     "api": "/api/consultation/options",
     "detail": "Explore and approve typography, colour, composition, editing rhythm, transitions and atmosphere per "
               "project, beside measured reference evidence. Founder choices and deterministic previews only: "
               "nothing is suggested or generated."},
    {"key": "deliverables", "label": "Production planning", "status": "available", "api": "/api/planning/options",
     "detail": "Choose a project's deliverables and write its treatment, script, storyboard, shot list and schedule as one "
               "versioned plan linked to the approved direction and reference evidence. Founder-written: nothing is "
               "generated. Video project and final export are planned outputs only; production is not built."},
    {"key": "office", "label": "Production office", "status": "available", "api": "/api/office/options",
     "detail": "W2-A: who holds each responsibility (you, a functional role or a collaborator), the project's state of play "
               "from stored records, production tasks with dependencies, inputs, handoffs and your review. Coordination "
               "records only: no AI runs on its own and nothing changes without you."},
    # W1.5: future offices of every workspace, honestly unavailable (their api paths return 404).
    {"key": "marketing", "label": "Marketing office", "status": "unavailable", "api": "/api/marketing",
     "detail": "Not built. Planned per workspace: campaign planning and publishing support. Nothing here is simulated."},
    {"key": "editing", "label": "Editing studio", "status": "partial", "api": "/api/editing/status",
     "detail": "W3-B: Resolve stays the authoritative timeline. Read the timeline Resolve holds, place and remove clips, and send "
               "explicit, disclosed item replacements, against the revision on screen; verified renders become deliverables. Trim, "
               "move and split belong in Resolve's own timeline (read back here). Needs the cw_bridge_w3b script running in Resolve."},
    {"key": "production", "label": "Production", "status": "partial", "api": "/api/production/options",
     "detail": "W4-B: which shots have footage (your declarations; content not inspected), supervised assembly into a new Resolve "
               "timeline, and your decisions on verified renders: intended deliverable, creative review, final acceptance and "
               "local download. Fixture-verified only; no AI."},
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
    ("GET", rf"/api/brands/{SEG}/facts", "facts_list"),
    ("POST", rf"/api/brands/{SEG}/facts", "fact_create"),
    ("POST", rf"/api/brands/{SEG}/facts/{SEG}/retire", "fact_retire"),
    ("GET", rf"/api/brands/{SEG}/projects", "projects_list"),
    ("POST", rf"/api/brands/{SEG}/projects", "project_create"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}", "project_get"),
    ("PUT", rf"/api/brands/{SEG}/projects/{SEG}", "project_update"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/briefs", "briefs_list"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/briefs", "brief_create"),
    ("GET", r"/api/workspace-state", "ui_state_get"),
    ("PUT", r"/api/workspace-state", "ui_state_put"),
    ("GET", r"/api/references/limits", "ref_limits"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets", "assets_list"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/assets", "asset_upload"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/uploads", "uploads_list"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}", "asset_get"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/video", "asset_video"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/jobs/{SEG}/evidence", "evidence_list"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/jobs/{SEG}/frames/{SEG}", "frame_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/analyse", "asset_analyse"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/jobs/{SEG}", "job_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/jobs/{SEG}/cancel", "job_cancel"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/jobs/{SEG}/wait", "job_wait"),
    ("GET", r"/api/founder-preferences", "prefs_get"),
    ("GET", r"/api/storage", "storage"),
    ("GET", r"/api/consultation/options", "consult_options"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/consultation", "consult_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/consultation/directions", "direction_create"),
    ("PUT", rf"/api/brands/{SEG}/projects/{SEG}/consultation/directions/{SEG}", "direction_save"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/consultation/directions/{SEG}/revisions", "direction_revisions"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/consultation/directions/{SEG}/approve", "direction_approve"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/consultation/directions/{SEG}/approval-preview", "direction_approval_preview"),  # F4-D.4 I1
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/consultation/directions/{SEG}/discard", "direction_discard"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/consultation/promote", "direction_promote"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/annotations", "annotations_list"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/annotations", "annotation_create"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/annotations/{SEG}/retract", "annotation_retract"),
    ("GET", r"/api/planning/options", "planning_options"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/planning", "planning_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans", "plan_create"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}", "plan_get"),
    ("PUT", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}", "plan_save"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/revisions", "plan_revisions"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/approve", "plan_approve"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/approval-preview", "plan_approval_preview"),  # F4-D.4 I1
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/repin", "plan_repin"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/discard", "plan_discard"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/export\.json", "plan_export_json"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/planning/plans/{SEG}/export\.html", "plan_export_html"),
    ("PUT", r"/api/founder-preferences", "prefs_put"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/proposals", "bridge_overview"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/proposals/requests", "bridge_request"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/proposals/requests/{SEG}/package\.txt", "bridge_package"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/proposals/requests/{SEG}/import", "bridge_import"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/proposals/{SEG}", "proposal_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/proposals/{SEG}/accept", "proposal_accept"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/proposals/{SEG}/reject", "proposal_reject"),
    ("GET", rf"/api/brands/{SEG}/conversations", "conversations_list"),
    ("POST", rf"/api/brands/{SEG}/conversations", "conversation_create"),
    ("GET", rf"/api/brands/{SEG}/conversations/{SEG}", "conversation_get"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/messages", "message_send"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/scope-preview", "scope_preview"),
    # F2-C K10: manual conversational bridge (package out, reply in; bound to turn, revision, conversation and workspace)
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/bridge", "conv_bridge_export"),
    ("GET", rf"/api/brands/{SEG}/conversations/{SEG}/bridge/{SEG}", "conv_bridge_turn"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/bridge/{SEG}/reply", "conv_bridge_import"),
    # F3-C: raw evidence, founder retry, premise holds (founder resolution only) and taint marks
    ("GET", rf"/api/brands/{SEG}/conversations/{SEG}/messages/{SEG}/raw", "conv_raw"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/messages/{SEG}/retry", "conv_retry"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/messages/{SEG}/more-context", "conv_more_context"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/messages/{SEG}/discard", "conv_discard"),
    ("POST", rf"/api/brands/{SEG}/premise-holds/{SEG}/resolve", "hold_resolve"),
    ("POST", rf"/api/brands/{SEG}/premise-marks/{SEG}/clear", "mark_clear"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/premise-marks", "marks_list"),
    # W2-A: Production office (delegations are workspace-scoped, optionally per project; tasks are project-scoped)
    ("GET", r"/api/office/options", "office_options"),
    ("GET", rf"/api/brands/{SEG}/delegations", "delegations_list"),
    ("POST", rf"/api/brands/{SEG}/delegations", "delegation_create"),
    ("GET", rf"/api/brands/{SEG}/delegations/{SEG}", "delegation_get"),
    ("PUT", rf"/api/brands/{SEG}/delegations/{SEG}", "delegation_revise"),
    ("POST", rf"/api/brands/{SEG}/delegations/{SEG}/reclaim", "delegation_reclaim"),
    ("POST", rf"/api/brands/{SEG}/delegations/{SEG}/end", "delegation_end"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/office", "office_get"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/office/state", "office_state"),
    # W4-A: read-only project overview composed from existing records (cw/overview.py)
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/overview", "project_overview"),
    # W4-C: integrated agency (cw/agency.py): read-only suggestion, explicit confirmation, read-only view
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/agency/suggest", "agency_suggest"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/agency/requests", "agency_confirm"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/agency/requests/{SEG}", "agency_request"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/agency", "agency_view"),
    # F3-E: founder-triggered specialist runs (cw/runs.py): read-only preview, explicit confirm, sequential runs
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/specialist-runs/preview", "runs_preview"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/specialist-runs/next", "runs_next"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/specialist-runs/import", "runs_import"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/specialist-runs", "runs_confirm"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/specialist-runs", "runs_view"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}/run-without", "otask_run_without"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks", "otask_create"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}", "otask_get"),
    ("PUT", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}", "otask_edit"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}/action", "otask_action"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}/input", "otask_input"),
    # W2-B: specialist coordination (pure readings of stored records; nothing calls a model)
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/office/coordination", "office_coordination"),
    # W3-B Editing Studio (cw/editing.py)
    ("GET", r"/api/editing/status", "ed_status"),
    ("POST", r"/api/editing/bridge/stop", "ed_stop"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing", "ed_overview"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/registry", "ed_registry"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/bind", "ed_bind"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/open", "ed_open"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/timelines", "ed_timelines"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/timeline", "ed_timeline"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/refresh", "ed_refresh"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/media", "ed_media"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/snapshots/{SEG}", "ed_snapshot"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/preflight", "ed_preflight"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/ops", "ed_execute"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/ops/{SEG}", "ed_op"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/ops/{SEG}/resend", "ed_resend"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/ops/{SEG}/cancel", "ed_cancel"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/reconcile", "ed_reconcile_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/reconcile", "ed_reconcile_post"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/playhead", "ed_playhead_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/playhead", "ed_playhead_set"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/still", "ed_still"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/stills/{SEG}", "ed_still_get"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/source-frame", "ed_source_frame"),
    # W3-C targeted editing assistance (cw/edit_assist.py)
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/assist", "xa_overview"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/assist/requests", "xa_request_create"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/assist/requests/{SEG}", "xa_request_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/assist/requests/{SEG}/import", "xa_import"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/assist/proposals/{SEG}", "xa_proposal_get"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/assist/proposals/{SEG}/(approve|reject|execute|refresh|acknowledge)", "xa_action"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/locks", "xa_locks"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/editing/locks", "xa_lock"),
    ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/edit-requests", "xa_conv_request"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/deliverables/{SEG}", "ed_deliverable"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/deliverables/{SEG}/video", "ed_deliverable_video"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/editing/deliverables/{SEG}/download", "ed_deliverable_download"),
    # W4-B end-to-end production (cw/production.py)
    ("GET", r"/api/production/options", "prod_options"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/production", "prod_state"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/production/assembly", "prod_preview"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/assembly", "prod_assemble"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/links", "prod_link"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/links/{SEG}/withdraw", "prod_withdraw"),
    # F4-A footage inspection, gap report and plan-to-timeline check (cw/footage.py, cw/timeline_check.py)
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/production/footage", "foot_state"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/footage/inspect", "foot_inspect"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/production/timeline-check", "tlc_stored"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/timeline-check", "tlc_read"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/timeline-check/marks", "tlc_mark"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/production/outputs/{SEG}", "prod_output"),
    ("POST", rf"/api/brands/{SEG}/projects/{SEG}/production/outputs/{SEG}/(assign|review|accept)", "prod_decide"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/production/outputs/{SEG}/download", "prod_download"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}/package", "otask_package"),
    ("GET", rf"/api/brands/{SEG}/projects/{SEG}/office/tasks/{SEG}/package\.txt", "otask_package_text"),
]
# F4-C.1: pictures and moodboards, each in a project ("p_…") and in the workspace itself ("w_…")
PICTURE_ROUTES = [("GET", "board-images", "pic_list"), ("GET", "board-images/library", "pic_library"), ("POST", "board-images/reuse", "pic_reuse"), ("GET", f"board-images/{SEG}", "pic_bytes"),
                  ("GET", f"board-images/{SEG}/record", "pic_record"), ("POST", f"board-images/{SEG}/source", "pic_source"),
                  ("POST", f"board-images/{SEG}/copies", "pic_copies"), ("GET", f"board-images/{SEG}/deletion", "pic_deletion"),
                  ("POST", f"board-images/{SEG}/deletion", "pic_delete"),
                  ("GET", "moodboards", "mb_list"), ("POST", "moodboards", "mb_create"), ("GET", "moodboards/compare", "mb_compare"),
                  ("GET", "moodboard-links", "ml_list"), ("POST", "moodboard-links", "ml_create"), ("POST", f"moodboard-links/{SEG}/withdraw", "ml_withdraw"),  # F4-C.3
                  ("GET", f"moodboards/{SEG}/links", "mb_links"),
                  ("GET", f"moodboards/{SEG}", "mb_get"), ("POST", f"moodboards/{SEG}/combine", "mb_combine"),  # F4-C.2
                  ("GET", rf"moodboards/{SEG}/export\.(html|json)", "mb_export"),
                  ("PUT", f"moodboards/{SEG}", "mb_save"), ("GET", f"moodboards/{SEG}/history", "mb_history"), ("POST", f"moodboards/{SEG}/restore", "mb_restore"),
                  ("POST", f"moodboards/{SEG}/duplicate", "mb_duplicate"), ("POST", f"moodboards/{SEG}/decisions", "mb_decide"),
                  ("GET", f"moodboards/{SEG}/approval-preview", "mb_approval_preview")]  # F4-D.4 I1
ROUTES += [(m, f"/api/brands/{SEG}/{mid}{p}", f"{k}_{n}") for m, p, n in PICTURE_ROUTES for k, mid in (("p", f"projects/{SEG}/"), ("w", ""))]
# F4-C.3: what a board informs; taking its content into a draft; one frame of source footage as a picture (projects only)
ROUTES += [("POST", rf"/api/brands/{SEG}/projects/{SEG}/moodboards/{SEG}/adopt", "mb_adopt"),
           ("POST", rf"/api/brands/{SEG}/projects/{SEG}/board-images/stills", "still_take"),
           ("GET", rf"/api/brands/{SEG}/projects/{SEG}/board-images/{SEG}/still", "still_state")]
ROUTES += [("GET", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/source", "asset_source_get"),
           ("POST", rf"/api/brands/{SEG}/projects/{SEG}/assets/{SEG}/source", "asset_source_add")]
# F4-D.1: read-only version browser (GET only; any other method is 405)
ROUTES += [("GET", rf"/api/brands/{SEG}/projects/{SEG}/versions/(plan|direction)(/at|/compare|/events)?", "ver_chain"),
           ("GET", rf"/api/brands/{SEG}/projects/{SEG}/versions/moodboards/{SEG}(/at|/compare|/events)?", "ver_board_p"),
           ("GET", rf"/api/brands/{SEG}/versions/moodboards/{SEG}(/at|/compare|/events)?", "ver_board_w"),
           ("GET", rf"/api/brands/{SEG}/versions/brand(/at|/compare|/events)?", "ver_brand")]
# F4-D.2: restore of plans and directions (founder only: session, Origin and CSRF like every mutation). Preview writes nothing. Not under /versions.
ROUTES += [("POST", rf"/api/brands/{SEG}/projects/{SEG}/restore/(plan|direction)(/preview)?", "restore")]
# F4-D.3: conversation references pinned to plan and direction revisions, their deterministic context, and restore operation receipts
ROUTES += [("GET", rf"/api/brands/{SEG}/conversations/{SEG}/record-refs", "rr_list"),
           ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/record-refs", "rr_create"),
           ("GET", rf"/api/brands/{SEG}/conversations/{SEG}/record-refs/{SEG}", "rr_get"),
           ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/record-refs/{SEG}/(renew|withdraw)", "rr_act"),
           ("GET", rf"/api/brands/{SEG}/conversations/{SEG}/pinned-context", "rr_context"),
           ("GET", rf"/api/brands/{SEG}/conversations/{SEG}/pinned-context/{SEG}", "rr_part"),  # F4-D.3R: exact pinned content within a budget
           ("GET", rf"/api/brands/{SEG}/conversations/{SEG}/edit-grant", "rr_grant"),  # F4-D.3R: grant of one editing operation (writes nothing)
           ("POST", rf"/api/brands/{SEG}/projects/{SEG}/restore/(plan|direction)/operations/{SEG}/check", "restore_check"),
           ("POST", rf"/api/brands/{SEG}/conversations/{SEG}/edit-receipts/{SEG}/check", "rr_edit_check")]  # F4-D.4 U2
ROUTES = [(m, re.compile(p + r"\Z"), h) for m, p, h in ROUTES]
LARGE_BODY_ROUTES = {"plan_save", "bridge_import", "proposal_accept", "p_mb_create", "w_mb_create", "p_mb_save", "w_mb_save"}


class HttpError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class AppState:
    def __init__(self, store, port, media=None):
        self.store = store
        self.port = port
        self.media = media  # dict: paths, limits, uploader, runner (None in W1a-only use)
        self.pictures = getattr(self, "pictures", None)  # F4-C.1: cw.pictures.Pictures, attached at startup
        self.editing = getattr(self, "editing", None)  # W3-B: cw.editing.Editing, attached at startup
        self.runtime = getattr(self, "runtime", None) or Runtime(None)  # W1f: replaced at startup with the data dir's config
        self.origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        self.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    def new_launch_code(self):
        return self.store.add_launch_code(LAUNCH_TTL)

    def redeem(self, code):
        return self.store.redeem_launch_code(code, SESSION_TTL)

    def session(self, token):
        if not token or len(token) > 256:
            return None
        return self.store.get_session(token)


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

    def _headers_common(self, csp=CSP):
        self.send_header("Content-Security-Policy", csp)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Cache-Control", "no-store")

    def _send(self, status, body=b"", ctype="application/json; charset=utf-8", extra=None, csp=CSP):
        self.send_response(status)
        self._headers_common(csp)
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
            if self.command == "POST" and UPLOAD_RX.match(path):
                self._check_mutation(sess, ctype="application/octet-stream")
                self.close_connection = True  # never reuse a connection that carried an upload body
                try:
                    return self._json(*self.h_asset_upload(*UPLOAD_RX.match(path).groups(), body=None, sess=sess))
                except BaseException:
                    self.close_connection = True  # the body may be partly unread
                    raise
            if self.command == "POST" and BOARD_RX.match(path):
                self._check_mutation(sess, ctype="application/octet-stream")
                self.close_connection = True
                return self._json(*self.h_board_image_upload(*BOARD_RX.match(path).groups(), sess=sess))
            if self.command == "POST" and WS_IMAGE_RX.match(path):  # F4-C.1: a picture of the workspace itself
                self._check_mutation(sess, ctype="application/octet-stream")
                self.close_connection = True
                return self._json(*self.h_board_image_upload(WS_IMAGE_RX.match(path).group(1), None, sess=sess))
            if self.command in ("POST", "PUT"):
                self._check_mutation(sess)
                large = any(rx.match(path) and m == self.command and n in LARGE_BODY_ROUTES for m, rx, n in ROUTES)
                body = self._read_json(LARGE_BODY if large else MAX_BODY)
            for method, rx, name in ROUTES:
                m = rx.match(path)
                if m:
                    if method != self.command:
                        continue
                    result = getattr(self, "h_" + name)(*m.groups(), body=body, sess=sess)
                    if result is None:  # handler already sent a streamed response
                        return
                    return self._json(*result)
            if any(rx.match(path) for _, rx, _ in ROUTES):
                raise HttpError(405, "method not allowed")
            raise HttpError(404, "not found")
        except HttpError as e:
            self.close_connection = True  # an unread body must not leak into the next request
            self._error(e.status, e.message)
        except v.ValidationError as e:
            self._error(400, str(e))
        except NotFound as e:
            self._error(404, f"{e} not found")
        except ed.Needs as e:  # W3-B: a 409 that carries what the founder must see (stale diff, ripple impact, disclosure)
            self._json(409, {"error": str(e), **e.data})
        except ed.Invalid as e:
            self._error(400, str(e))
        except props.ScopeConfirmationNeeded as e:  # W1f-D N2: the interpretation goes back for the user to confirm
            self._json(409, {"error": str(e), "scope_confirmation": e.preview})
        except moods.NeedsConfirmation as e:  # F4-C.1 S12: names what would change
            self._json(409, {"error": str(e), **e.data})
        except Gone as e:  # F4-C.1: withdrawn or permanently deleted
            self._error(410, str(e))
        except Conflict as e:
            self._error(409, str(e))
        except UploadRejected as e:
            self.close_connection = True
            self._error(e.status, e.message)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        except Exception:  # never leak internals
            traceback.print_exc()
            self._error(500, "internal error")

    def _error(self, status, message):
        """W1c R7: the client may already have gone (e.g. an interrupted upload). Failing to deliver
        an error response is not an application error and is not logged as one."""
        try:
            self._json(status, {"error": message})
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            self.close_connection = True

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = lambda self: self._dispatch()

    def _check_mutation(self, sess, ctype="application/json"):
        if self.headers.get("Origin") not in self.app.origins:
            raise HttpError(403, "cross-origin or missing Origin header")
        token = self.headers.get("X-CW-CSRF", "")
        if not hmac.compare_digest(token.encode(), sess["csrf"].encode()):
            raise HttpError(403, "missing or invalid CSRF token")
        got = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if got != ctype:
            raise HttpError(415, f"Content-Type must be {ctype}")

    def _read_json(self, limit=MAX_BODY):
        if self.headers.get("Transfer-Encoding"):
            raise HttpError(411, "chunked bodies are not accepted")
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise HttpError(411, "Content-Length required")
        if length < 0 or length > limit:
            self.close_connection = True
            raise HttpError(413, f"body exceeds {limit} bytes")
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
        return 200, {"csrf": sess["csrf"], "ai_runtime": self.app.runtime.status(), "manual_bridge": props.RUNTIME}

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

    # F2-B R1: persistent workspace facts with user-only provenance (validation refusals 422, local to these routes)
    def h_facts_list(self, bid, body, sess):
        return 200, {"facts": self.app.store.list_facts(v.check_id(bid, "br"))}

    def h_fact_create(self, bid, body, sess):
        b = v.check_id(bid, "br")
        try:
            f = v.fact_create(body)
        except v.ValidationError as e:
            raise HttpError(422, str(e))
        return 201, self.app.store.create_fact(b, f)

    def h_fact_retire(self, bid, fid, body, sess):
        return 200, self.app.store.retire_fact(v.check_id(bid, "br"), v.check_id(fid, "wf"))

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
        version, fields = v.project_update(body)
        return 200, self.app.store.update_project(v.check_id(bid, "br"), v.check_id(pid, "pr"), version, fields)

    def h_briefs_list(self, bid, pid, body, sess):
        return 200, {"briefs": self.app.store.list_briefs(v.check_id(bid, "br"), v.check_id(pid, "pr"))}

    def h_brief_create(self, bid, pid, body, sess):
        base, fields = v.brief_create(body)
        return 201, self.app.store.add_brief(v.check_id(bid, "br"), v.check_id(pid, "pr"), fields, base)

    # W1.5: GET /api/projects (every project of every workspace) was removed: listings are per workspace.
    def h_ui_state_get(self, body, sess):
        st = self.app.store.get_ui_state()
        st["max_workspaces"] = MAX_WORKSPACES
        return 200, st

    def h_ui_state_put(self, body, sess):
        return 200, self.app.store.set_ui_state(*v.ui_state(body))

    def h_prefs_get(self, body, sess):
        return 200, self.app.store.get_founder_prefs()

    def h_prefs_put(self, body, sess):
        return 200, self.app.store.set_founder_prefs(v.founder_prefs(body))

    # ---------- storage (W1c R5/R6) ----------
    def h_storage(self, body, sess):
        import shutil
        m = self.app.media
        lim = m["limits"]
        # W1.5: per-reference detail (project names, filenames) only for the requested workspace;
        # every other workspace is reduced to its name and byte totals.
        ws = parse_qs(urlsplit(self.path).query).get("workspace", [""])[0]
        brands = self.app.store.storage_breakdown()
        brands = [b if b["id"] == ws else {k: b[k] for k in ("id", "name", "original_bytes", "analysis_bytes")} | {"projects": []}
                  for b in brands]
        return 200, {"usage": self.app.store.workspace_bytes(), "quota_bytes": lim.max_workspace_bytes,
                     "disk_free_bytes": shutil.disk_usage(m["paths"].root).free, "disk_reserve_bytes": lim.min_free_after_bytes,
                     "max_job_output_bytes": lim.max_job_output_bytes, "brands": brands,
                     "scan": m.get("storage_scan"), "deletion": "not built for videos: nothing is deleted automatically or from this page. A single managed picture can be deleted "
                     "permanently by the founder after its impact is shown (no page for it yet)"}

    # ---------- creative consultation (W1c) ----------
    def _consult(self):
        return Consultation(self.app.store)

    def h_consult_options(self, body, sess):
        return 200, {"aspects": list(cons.ASPECTS), "layouts": list(cons.LAYOUTS), "cases": list(cons.CASES),
                     "patterns": list(cons.PATTERNS), "transitions": list(cons.TRANSITIONS),
                     "annotation_kinds": list(cons.ANNOTATION_KINDS), "promote_items": list(cons.PROMOTE_ITEMS),
                     "confirm_phrase": cons.CONFIRM_PHRASE}

    def h_consult_get(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        st, co = self.app.store, self._consult()
        brand, project = st.get_brand(b), st.get_project(b, p)
        briefs = st.list_briefs(b, p)
        refs = []
        for a in st.list_assets(b, p):
            done = next((j for j in st.jobs_for_asset(b, p, a["id"]) if j["state"] == "completed"), None)
            refs.append({"asset_id": a["id"], "original_filename": a["original_filename"], "media": a["media"],
                         "job_id": done["id"] if done else None, "latest_state": a["latest_job"]["state"] if a["latest_job"] else None})
        return 200, {"brand": brand, "project": project, "brief": briefs[0] if briefs else None,
                     "directions": co.list(b, p), "annotations": co.annotations(b, p), "references": refs}

    def h_direction_create(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 201, self._consult().create_draft(b, p, cons.draft_create(body))

    def h_direction_save(self, bid, pid, did, body, sess):
        b, p = self._scope(bid, pid)
        rev, ch, note, links = cons.draft_save(body)
        scope, made_in = cons.save_options(body)  # F4-D.3
        return 200, self._consult().save_draft(b, p, v.check_id(did, "cd"), rev, ch, note, links, scope, made_in, rr.grant_value(body), rr.operation_value(body))  # F4-D.3R, D.4

    def h_direction_revisions(self, bid, pid, did, body, sess):
        b, p = self._scope(bid, pid)
        return 200, {"revisions": self._consult().revisions(b, p, v.check_id(did, "cd"))}

    def h_direction_approve(self, bid, pid, did, body, sess):
        b, p = self._scope(bid, pid)
        did = self._consult().get(b, p, v.check_id(did, "cd"))["id"]  # the record's scope first: another scope's address is 404 whatever the body says
        return 200, self._consult().approve(b, p, did, *approval.approve_request(body))  # F4-D.4 I5a: the confirmed preview's fingerprint

    def h_direction_approval_preview(self, bid, pid, did, body, sess):  # F4-D.4 I1
        b, p = self._scope(bid, pid)
        did = self._consult().get(b, p, v.check_id(did, "cd"))["id"]  # scope first (404), then the query (400)
        return 200, self._consult().approval_preview(b, p, did, approval.revision_query(self._q("revision")))

    def h_direction_discard(self, bid, pid, did, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._consult().discard(b, p, v.check_id(did, "cd"), cons.revision_only(body))

    def h_direction_promote(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        did, item, brand_version = cons.promote_request(body)
        return 200, self._consult().promote(b, p, did, item, brand_version)

    def h_annotations_list(self, bid, pid, aid, body, sess):
        b, p = self._scope(bid, pid)
        a = v.check_id(aid, "as")
        self.app.store.get_asset(b, p, a)
        return 200, {"annotations": self._consult().annotations(b, p, a)}

    def h_annotation_create(self, bid, pid, aid, body, sess):
        b, p = self._scope(bid, pid)
        a = v.check_id(aid, "as")
        self.app.store.get_asset(b, p, a)
        return 201, self._consult().annotate(b, p, a, cons.annotation_create(body))

    def h_annotation_retract(self, bid, pid, aid, nid, body, sess):
        b, p = self._scope(bid, pid)
        if body:
            raise v.ValidationError("no fields are accepted")
        return 200, self._consult().retract(b, p, v.check_id(aid, "as"), v.check_id(nid, "an"))

    # ---------- production planning (W1d) ----------
    def _plan(self):
        return Planning(self.app.store)

    def h_planning_options(self, body, sess):
        return 200, {"deliverables": [{"key": k, "label": lbl, "kind": kind, "format": plan.FORMATS.get(k)}
                                      for k, lbl, kind in plan.DELIVERABLES],
                     "planned_output_text": plan.PLANNED_TEXT, "aspects": list(plan.ASPECTS),
                     "treatment_fields": list(plan.TREATMENT_FIELDS), "field_sources": plan.FIELD_SOURCES,
                     "framings": list(plan.FRAMINGS), "movements": list(plan.MOVEMENTS), "max_items": plan.MAX_ITEMS,
                     "max_body_bytes": LARGE_BODY, "max_image_bytes": pics.MAX_BYTES}

    def h_planning_get(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        st = self.app.store
        project = st.get_project(b, p)
        out = self._plan().overview(b, p)
        refs = []
        for a in st.list_assets(b, p):
            done = next((j for j in st.jobs_for_asset(b, p, a["id"]) if j["state"] == "completed"), None)
            refs.append({"asset_id": a["id"], "original_filename": a["original_filename"], "job_id": done["id"] if done else None})
        return 200, {**out, "project": project, "references": refs,
                     "annotations": Consultation(st).annotations(b, p)}

    def h_plan_create(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 201, self._plan().create_draft(b, p, plan.create_request(body))

    def h_plan_get(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._plan().get(b, p, v.check_id(lid, "pl"))

    def h_plan_save(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        rev, deliv, ct = plan.save_request(body)
        scope, made_in = plan.save_options(body)  # F4-D.3
        return 200, self._plan().save_draft(b, p, v.check_id(lid, "pl"), rev, deliv, ct, scope, made_in, rr.grant_value(body), rr.operation_value(body))  # F4-D.3R, D.4

    def h_plan_revisions(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, {"revisions": self._plan().revisions(b, p, v.check_id(lid, "pl"))}

    def h_plan_approve(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        lid = self._plan().get(b, p, v.check_id(lid, "pl"))["id"]  # scope first (404), then the body (400)
        return 200, self._plan().approve(b, p, lid, *approval.approve_request(body))  # F4-D.4 I5a

    def h_plan_approval_preview(self, bid, pid, lid, body, sess):  # F4-D.4 I1
        b, p = self._scope(bid, pid)
        lid = self._plan().get(b, p, v.check_id(lid, "pl"))["id"]  # scope first (404), then the query (400)
        return 200, self._plan().approval_preview(b, p, lid, approval.revision_query(self._q("revision")))

    def h_plan_repin(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._plan().repin(b, p, v.check_id(lid, "pl"), cons.revision_only(body))

    def h_plan_discard(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._plan().discard(b, p, v.check_id(lid, "pl"), cons.revision_only(body))

    def h_plan_export_json(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        n, data = export_file(self._plan(), self.app.pictures, self.app.media["paths"], b, p, v.check_id(lid, "pl"), "json")
        self._send(200, data, "application/json; charset=utf-8", {"Content-Disposition": f'attachment; filename="plan-{n}.json"'})
        return None

    def h_plan_export_html(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        _, data = export_file(self._plan(), self.app.pictures, self.app.media["paths"], b, p, v.check_id(lid, "pl"), "html")
        self._send(200, data, "text/html; charset=utf-8", csp=EXPORT_CSP)
        return None

    # ----- W1e: manual AI bridge (proposals)
    def h_bridge_overview(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, Bridge(self.app.store).overview(b, p)

    def h_bridge_request(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 201, Bridge(self.app.store).create_request(b, p, props.request_body(body))

    def h_bridge_package(self, bid, pid, rid, body, sess):
        b, p = self._scope(bid, pid)
        text = Bridge(self.app.store).package(b, p, v.check_id(rid, "rq"))
        self._send(200, text.encode(), "text/plain; charset=utf-8",
                   {"Content-Disposition": f'attachment; filename="cw-context-{rid}.txt"'})
        return None

    def h_bridge_import(self, bid, pid, rid, body, sess):
        b, p = self._scope(bid, pid)
        v._check_keys(body, ["text", "declared_runtime"], required=("text", "declared_runtime"))
        return 201, Bridge(self.app.store).import_reply(b, p, v.check_id(rid, "rq"), body["text"], body["declared_runtime"])

    def h_proposal_get(self, bid, pid, ppid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, Bridge(self.app.store).get(b, p, v.check_id(ppid, "pp"))

    def h_proposal_accept(self, bid, pid, ppid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, Bridge(self.app.store).accept(b, p, v.check_id(ppid, "pp"), body)

    def h_proposal_reject(self, bid, pid, ppid, body, sess):
        b, p = self._scope(bid, pid)
        v._check_keys(body, [], required=())
        return 200, Bridge(self.app.store).reject(b, p, v.check_id(ppid, "pp"))

    # ----- W1f: Creative Partner conversations (workspace scope checked before the body is used)
    def _ws(self, bid):
        b = v.check_id(bid, "br")
        self.app.store.get_brand(b)
        return b

    def _convs(self):
        return Conversations(self.app.store, self.app.runtime)

    def h_conversations_list(self, bid, body, sess):
        b = self._ws(bid)
        proj = parse_qs(urlsplit(self.path).query).get("project", [""])[0]
        if proj:
            self.app.store.get_project(b, v.check_id(proj, "pr"))
        return 200, {"conversations": self._convs().list(b, proj or None), "runtime": self.app.runtime.status(b)}

    def h_conversation_create(self, bid, body, sess):
        b = self._ws(bid)
        return 201, self._convs().create(b, conv.create_body(body))

    def h_conversation_get(self, bid, cid, body, sess):
        b = self._ws(bid)
        out = self._convs().get(b, v.check_id(cid, "cv"))
        from .agency import Agency  # W4-C C8: what each routed founder message became (read-only)
        out["work_requests"] = Agency(self.app.store).for_conversation(b, out["id"])
        out["ladder"] = self._convs().ladder(b, out["id"])  # F3-B R5: read-only state ladder summary
        if out.get("project_id") and getattr(self.app, "assist", None):  # W3-C (C14): the same editing records, read-only here
            bind = self.app.editing.binding(b, out["project_id"], must=False)
            out["editing"] = {"bound": bool(bind), "timeline": bind["timeline"] if bind else None,
                              **self.app.assist.overview(b, out["project_id"], conversation_id=out["id"])}
        return 200, out

    # ----- F3-C (docs/F3C_ACCEPTANCE.md P3, P6, P7): server-side; nothing here calls a model except an explicit retry
    def h_conv_raw(self, bid, cid, mid, body, sess):
        b = self._ws(bid)
        return 200, self._convs().raw(b, v.check_id(cid, "cv"), v.check_id(mid, "ms"))

    def h_conv_retry(self, bid, cid, mid, body, sess):
        b = self._ws(bid)
        v._check_keys(body or {}, [])
        try:
            return 201, self._convs().retry(b, v.check_id(cid, "cv"), v.check_id(mid, "ms"))
        except conv.CapReached as e:
            raise HttpError(429, str(e))

    def h_conv_more_context(self, bid, cid, mid, body, sess):  # F3-D S10: founder-triggered, one counted call
        b = self._ws(bid)
        try:
            return 201, self._convs().more_context(b, v.check_id(cid, "cv"), v.check_id(mid, "ms"), body or {})
        except conv.CapReached as e:
            raise HttpError(429, str(e))

    def h_conv_discard(self, bid, cid, mid, body, sess):
        from . import holds
        b = self._ws(bid)
        v._check_keys(body or {}, [])
        c, m = v.check_id(cid, "cv"), v.check_id(mid, "ms")
        holds.discard(self.app.store, b, c, m)
        return 200, self._convs().get(b, c)

    def h_hold_resolve(self, bid, hid, body, sess):
        from . import holds
        b = self._ws(bid)
        try:
            return 200, holds.resolve(self.app.store, b, hid, body)
        except v.ValidationError as e:
            raise HttpError(422, str(e))

    def h_mark_clear(self, bid, mid, body, sess):
        from . import holds
        b = self._ws(bid)
        v._check_keys(body or {}, [])
        return 200, holds.clear_mark(self.app.store, b, mid)

    def h_marks_list(self, bid, pid, body, sess):
        from . import holds
        b, p = self._scope(bid, pid)
        return 200, holds.project_marks(self.app.store, b, p)

    def h_message_send(self, bid, cid, body, sess):
        b = self._ws(bid)
        c = v.check_id(cid, "cv")
        with self.app.store._conn() as db:
            if not db.execute("SELECT 1 FROM conversations WHERE id=? AND brand_id=?", (c, b)).fetchone():
                raise NotFound("conversation")
        try:
            return 201, self._convs().send(b, c, conv.message_body(body))
        except conv.CapReached as e:
            raise HttpError(429, str(e))

    def h_scope_preview(self, bid, cid, body, sess):
        b = self._ws(bid)
        c = v.check_id(cid, "cv")
        with self.app.store._conn() as db:  # workspace scope before the body is read (W1.5 W7)
            if not db.execute("SELECT 1 FROM conversations WHERE id=? AND brand_id=?", (c, b)).fetchone():
                raise NotFound("conversation")
        return 200, self._convs().preview_scope(b, c, body)

    # ----- F2-C K10: conversational bridge (workspace and conversation checked before the body is used)
    def _conv_scope(self, bid, cid):
        b = self._ws(bid)
        c = v.check_id(cid, "cv")
        with self.app.store._conn() as db:
            if not db.execute("SELECT 1 FROM conversations WHERE id=? AND brand_id=?", (c, b)).fetchone():
                raise NotFound("conversation")
        return b, c

    def h_conv_bridge_export(self, bid, cid, body, sess):
        b, c = self._conv_scope(bid, cid)
        return 201, self._convs().bridge_export(b, c, body)

    def h_conv_bridge_turn(self, bid, cid, tid, body, sess):
        b, c = self._conv_scope(bid, cid)
        return 200, self._convs().bridge_turn(b, c, v.check_id(tid, "bt"))

    def h_conv_bridge_import(self, bid, cid, tid, body, sess):
        b, c = self._conv_scope(bid, cid)
        t = v.check_id(tid, "bt")
        self._convs().bridge_turn(b, c, t)  # 404 for another workspace's or conversation's turn before the body is read
        return 201, self._convs().bridge_import(b, c, t, body)

    # ----- W2-A: Production office (scope checked before the body is used; every query is scoped again)
    def _office(self):
        return Office(self.app.store)

    def _dlg(self, bid, did):
        b = self._ws(bid)
        d = v.check_id(did, "dl")
        with self.app.store._conn() as db:
            if not db.execute("SELECT 1 FROM delegations WHERE id=? AND brand_id=?", (d, b)).fetchone():
                raise NotFound("delegation")
        return b, d

    def h_office_options(self, body, sess):
        return 200, Office.options()

    def h_delegations_list(self, bid, body, sess):
        b = self._ws(bid)
        proj = parse_qs(urlsplit(self.path).query).get("project", [""])[0]
        if proj:
            proj = v.check_id(proj, "pr")
            self.app.store.get_project(b, proj)
        return 200, {"delegations": self._office().list_delegations(b, proj or None)}

    def h_delegation_create(self, bid, body, sess):
        b = self._ws(bid)
        return 201, self._office().create_delegation(b, body)

    def h_delegation_get(self, bid, did, body, sess):
        return 200, self._office().get_delegation(*self._dlg(bid, did))

    def h_delegation_revise(self, bid, did, body, sess):
        b, d = self._dlg(bid, did)
        return 200, self._office().revise_delegation(b, d, body)

    def h_delegation_reclaim(self, bid, did, body, sess):
        b, d = self._dlg(bid, did)
        v._check_keys(body, ["version", "note"], required=("version",))
        return 200, self._office().revise_delegation(b, d, body, action="reclaimed")

    def h_delegation_end(self, bid, did, body, sess):
        b, d = self._dlg(bid, did)
        return 200, self._office().end_delegation(b, d, body)

    def h_office_get(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        o = self._office()
        return 200, {"state": o.state_of_play(b, p), "tasks": o.list_tasks(b, p), "delegations": o.list_delegations(b, p),
                     "records": o.records(b, p), "options": Office.options(), "coordination": o.coordination(b, p),
                     "scope_choices": o.scope_choices(b, p)}

    def h_office_coordination(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._office().coordination(b, p)

    def h_otask_package(self, bid, pid, tid, body, sess):
        return 200, self._office().work_package(*self._otask(bid, pid, tid))

    def h_otask_package_text(self, bid, pid, tid, body, sess):
        from .office import package_text
        b, p, t = self._otask(bid, pid, tid)
        self._send(200, package_text(self._office().work_package(b, p, t)).encode(), "text/plain; charset=utf-8",
                   {"Content-Disposition": f'attachment; filename="cw-work-package-{t}.txt"'})
        return None

    def h_office_state(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._office().state_of_play(b, p)

    def h_project_overview(self, bid, pid, body, sess):  # W4-A U2/U6: GET only; composes, stores nothing
        from .overview import Overview
        b, p = self._scope(bid, pid)
        return 200, Overview(self.app.store).project(b, p)

    def h_agency_suggest(self, bid, pid, body, sess):  # W4-C C1-C3: stores nothing
        from .agency import Agency
        b, p = self._scope(bid, pid)
        try:
            return 200, Agency(self.app.store).suggest(b, p, body)
        except v.ValidationError as e:  # W4-C.1 F6: C2/C5 as written (422), local to these two routes
            raise HttpError(422, str(e))

    def h_agency_confirm(self, bid, pid, body, sess):  # W4-C C4/C5: the founder's explicit choice
        from .agency import Agency
        b, p = self._scope(bid, pid)
        try:
            out = Agency(self.app.store).confirm(b, p, body)
        except v.ValidationError as e:  # W4-C.1 F6
            raise HttpError(422, str(e))
        return (200 if out.get("replayed") else 201), out

    def h_agency_request(self, bid, pid, rid, body, sess):
        from .agency import Agency
        b, p = self._scope(bid, pid)
        return 200, Agency(self.app.store).request(b, p, v.check_id(rid, "wr"))

    def h_agency_view(self, bid, pid, body, sess):  # W4-C C6: GET only
        from .agency import Agency
        b, p = self._scope(bid, pid)
        return 200, Agency(self.app.store).view(b, p)

    def _runs(self):
        from .runs import Runs
        return Runs(self.app.store, self.app.runtime)

    def _runs_call(self, fn):
        try:
            return fn()
        except v.ValidationError as e:  # F3-E X12: an invalid batch (e.g. more than six runs) is 422, nothing created
            raise HttpError(422, str(e))

    def h_runs_preview(self, bid, pid, body, sess):  # F3-E X10: stores nothing
        b, p = self._scope(bid, pid)
        return 200, self._runs_call(lambda: self._runs().preview(b, p, body))

    def h_runs_confirm(self, bid, pid, body, sess):  # F3-E X1/X11/X12: the founder's explicit confirmation
        b, p = self._scope(bid, pid)
        out = self._runs_call(lambda: self._runs().confirm(b, p, body))
        return (200 if out.get("replayed") else 201), out  # F3-E.1 R6: a replay creates nothing

    def h_runs_next(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._runs_call(lambda: self._runs().next(b, p, body))

    def h_runs_import(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 201, self._runs_call(lambda: self._runs().import_reply(b, p, body))

    def h_runs_view(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._runs().view(b, p)

    def h_otask_run_without(self, bid, pid, tid, body, sess):  # F3-E X6(c): an explicit, recorded founder choice
        b, p, t = self._otask(bid, pid, tid)
        return 201, self._runs_call(lambda: self._runs().run_without(b, p, t, body))

    def _otask(self, bid, pid, tid):
        b, p = self._scope(bid, pid)
        t = v.check_id(tid, "ot")
        with self.app.store._conn() as db:
            if not db.execute("SELECT 1 FROM office_tasks WHERE id=? AND brand_id=? AND project_id=?", (t, b, p)).fetchone():
                raise NotFound("task")
        return b, p, t

    def h_otask_create(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        t = self._office().create_task(b, p, body)
        return (200 if t.get("replayed") else 201), t

    def h_otask_get(self, bid, pid, tid, body, sess):
        b, p, t = self._otask(bid, pid, tid)
        out = self._office().get_task(b, p, t)
        if self.app.editing:  # W3-B: editing ops and deliverables linked to this task (read-only join)
            out["editing"] = self.app.editing.for_task(b, p, t)
        return 200, out

    def h_otask_edit(self, bid, pid, tid, body, sess):
        return 200, self._office().edit_task(*self._otask(bid, pid, tid), body)

    def h_otask_action(self, bid, pid, tid, body, sess):
        return 200, self._office().act(*self._otask(bid, pid, tid), body)

    def h_otask_input(self, bid, pid, tid, body, sess):
        return 200, self._office().provide_input(*self._otask(bid, pid, tid), body)

    # ---------- F4-C.1: pictures and moodboards ----------
    def _place(self, bid, pid):
        """(workspace, project or None for the workspace itself), checked before anything else."""
        if pid is not None:
            return self._scope(bid, pid)
        b = v.check_id(bid, "br")
        self.app.store.get_brand(b)
        return b, None

    def h_board_image_upload(self, bid, pid, sess):
        b, p = self._place(bid, pid)  # 404 before reading any of the body
        if self.headers.get("X-CW-Authorisation") != "confirmed":
            raise HttpError(403, "confirm that you are authorised to use this image")
        if self.headers.get("Transfer-Encoding"):
            raise HttpError(411, "chunked bodies are not accepted")
        try:
            declared = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise HttpError(411, "Content-Length required")
        self.app.pictures.precheck(declared)
        filename = v.upload_filename(self.headers.get("X-CW-Filename"))
        data = self.rfile.read(declared)
        if len(data) != declared:
            raise HttpError(400, "the upload was incomplete")
        img, made = self.app.pictures.add(b, p, data, filename)
        return (201 if made else 200), img

    def do_pic_list(self, b, p, body):
        return 200, {"images": self.app.pictures.list(b, p)}

    def do_pic_reuse(self, b, p, body):
        img, made = self.app.pictures.reuse(b, p, body)
        return (201 if made else 200), img

    def do_pic_bytes(self, b, p, body, iid):
        kind = self._q("copy") or "original"
        if kind not in ("original", "preview", "export"):
            raise v.ValidationError("copy must be original, preview or export")
        mime, data = self.app.pictures.bytes(b, p, iid, kind)
        self._send(200, data, mime)  # no-store: a withdrawal takes effect on the next load
        return None

    def do_pic_record(self, b, p, body, iid):
        return 200, self.app.pictures.record(b, p, iid)

    def do_pic_source(self, b, p, body, iid):
        return 201, self.app.pictures.source(b, p, iid, body)

    def do_pic_copies(self, b, p, body, iid):
        img, made = self.app.pictures.prepare(b, p, iid)
        return (201 if made else 200), img

    def do_pic_deletion(self, b, p, body, iid):
        return 200, self.app.pictures.deletion(b, p, iid)

    def do_pic_delete(self, b, p, body, iid):
        return 200, self.app.pictures.delete(b, p, iid, body)

    def _boards(self):
        return moods.Moodboards(self.app.store)

    def do_mb_list(self, b, p, body):
        return 200, {"boards": self._boards().list(b, p)}

    def do_mb_create(self, b, p, body):
        return 201, self._boards().create(b, p, body)

    def do_mb_get(self, b, p, body, mid):
        return 200, self._boards().get(b, p, mid, self._q("revision"))

    def do_mb_save(self, b, p, body, mid):
        return 200, self._boards().save(b, p, mid, body)

    def do_mb_history(self, b, p, body, mid):
        return 200, self._boards().history(b, p, mid)

    def do_mb_restore(self, b, p, body, mid):
        return 200, self._boards().restore(b, p, mid, body)

    def do_mb_duplicate(self, b, p, body, mid):
        return 201, self._boards().duplicate(b, p, mid, body)

    def do_pic_library(self, b, p, body):
        return 200, {"images": self.app.pictures.library(b, p)}

    def do_mb_compare(self, b, p, body):
        return 200, self._boards().compare(b, p, self._q("boards"))

    def do_mb_combine(self, b, p, body, mid):
        return 201, self._boards().combine(b, p, mid, body)

    def do_mb_export(self, b, p, body, mid, kind):
        n, data = mood_export(self._boards(), self.app.pictures, self.app.media["paths"], b, p, mid, self._q("revision"), kind)
        if kind == "json":
            self._send(200, data, "application/json; charset=utf-8", {"Content-Disposition": f'attachment; filename="moodboard-revision-{n}.json"'})
        else:
            self._send(200, data, "text/html; charset=utf-8", csp=EXPORT_CSP)
        return None

    # F4-C.3
    def do_ml_list(self, b, p, body):
        return 200, {"links": Links(self.app.store).list(b, p, self._q("target") or None, self._q("plan") or None)}

    def do_ml_create(self, b, p, body):
        return 201, Links(self.app.store).create(b, p, body)

    def do_ml_withdraw(self, b, p, body, lid):
        return 200, Links(self.app.store).withdraw(b, p, lid, body)

    def do_mb_links(self, b, p, body, mid):
        return 200, {"links": Links(self.app.store).of_board(b, p, mid)}

    def h_mb_adopt(self, bid, pid, mid, body, sess):
        return 200, Links(self.app.store).adopt(*self._scope(bid, pid), mid, body)

    def h_still_take(self, bid, pid, body, sess):
        img, made = self._stills().take(*self._scope(bid, pid), body)
        return (201 if made else 200), img

    def h_still_state(self, bid, pid, iid, body, sess):
        return 200, self._stills().state(*self._scope(bid, pid), iid)

    def _stills(self):
        return Stills(self.app.store, self.app.pictures, self._foot())

    def do_mb_decide(self, b, p, body, mid):
        if isinstance(body, dict) and body.get("kind") == "approved":
            self._boards().get(b, p, mid)  # scope first (404), then the body (400)
            approval.fingerprint_value(body)  # F4-D.4 I5a: an approval over HTTP carries the confirmed preview's fingerprint
        return 201, self._boards().decide(b, p, mid, body)

    def do_mb_approval_preview(self, b, p, body, mid):  # F4-D.4 I1
        self._boards().get(b, p, mid)  # scope first (404), then the query (400)
        return 200, self._boards().approval_preview(b, p, mid, approval.revision_query(self._q("revision")))

    def _asset_sha(self, bid, pid, aid):
        b, p = self._scope(bid, pid)
        with self.app.store._conn() as db:
            r = db.execute("SELECT sha256 FROM assets WHERE id=? AND brand_id=? AND project_id=?", (v.check_id(aid, "as"), b, p)).fetchone()
        if not r:
            raise NotFound("reference")
        return b, r[0]

    def _not_withdrawn(self, b, sha):
        with self.app.store._conn() as db:
            why = pics.decide(db, b, sha)
        if why:
            raise Gone(why)

    def h_asset_source_get(self, bid, pid, aid, body, sess):
        b, sha = self._asset_sha(bid, pid, aid)
        with self.app.store._conn() as db:
            return 200, {"permission": pics.permission(db, b, sha), "history": pics.source_history(db, b, sha)}

    def h_asset_source_add(self, bid, pid, aid, body, sess):
        b, sha = self._asset_sha(bid, pid, aid)
        return 201, {"permission": pics.add_source(self.app.store, b, sha, body)}

    # ---------- references (W1b) ----------
    # ---------- W3-B Editing Studio ----------
    # ---- F4-D.1 versions (read only)
    def _versions(self, kind, b, p, rid, sub):
        V = versions.Versions(self.app.store)
        if not sub:
            return 200, V.history(kind, b, p, rid, self._q("limit"), self._q("before"))
        if sub == "/at":
            return 200, V.at(kind, b, p, rid, self._q("address"))
        if sub == "/events":  # F4-D.1R: every event of one revision, page by page
            return 200, V.events(kind, b, p, rid, self._q("address"), self._q("after"), self._q("limit"))
        return 200, V.compare(kind, b, p, rid, self._q("a"), self._q("b"))

    def h_ver_chain(self, bid, pid, kind, sub, body, sess):
        b, p = self._scope(bid, pid)
        return self._versions(kind, b, p, None, sub)

    def h_ver_board_p(self, bid, pid, mid, sub, body, sess):
        b, p = self._scope(bid, pid)
        return self._versions("board", b, p, v.check_id(mid, "mb"), sub)

    def h_ver_board_w(self, bid, mid, sub, body, sess):
        b, p = self._place(bid, None)
        return self._versions("board", b, None, v.check_id(mid, "mb"), sub)

    def h_ver_brand(self, bid, sub, body, sess):
        b, _ = self._place(bid, None)
        return self._versions("brand", b, None, None, sub)

    # ---- F4-D.3 record references (workspace first; the conversation and its project are checked in cw/recordrefs.py)
    def _rr(self):
        from .recordrefs import RecordRefs
        return RecordRefs(self.app.store)

    def h_rr_list(self, bid, cid, body, sess):
        q = parse_qs(urlsplit(self.path).query)
        if set(q) - {"part", "before", "limit"} or any(len(x) > 1 for x in q.values()):
            raise HttpError(400, "unknown or repeated query parameter")
        return 200, self._rr().list(self._ws(bid), v.check_id(cid, "cv"), self._q("part") or None, self._q("before") or None, self._q("limit") or None)

    def h_rr_part(self, bid, cid, rid, body, sess):
        d = self._q("diagnostic")
        if d not in ("", "1"):
            raise HttpError(400, "diagnostic must be 1")
        return 200, self._rr().pinned_part(self._ws(bid), v.check_id(cid, "cv"), v.check_id(rid, "rr"), self._q("portion") or None, d == "1")

    def h_rr_edit_check(self, bid, cid, op, body, sess):  # F4-D.4 U2
        return 200, self._rr().check_edit(self._ws(bid), v.check_id(cid, "cv"), op, body or {})

    def h_rr_grant(self, bid, cid, body, sess):
        return 200, self._rr().grant(self._ws(bid), v.check_id(cid, "cv"), self._q("kind"), self._q("record"), self._q("scope"))

    def h_rr_create(self, bid, cid, body, sess):
        return 201, self._rr().create(self._ws(bid), v.check_id(cid, "cv"), body or {})

    def h_rr_get(self, bid, cid, rid, body, sess):
        return 200, self._rr().get(self._ws(bid), v.check_id(cid, "cv"), v.check_id(rid, "rr"))

    def h_rr_act(self, bid, cid, rid, act, body, sess):
        b, c, r = self._ws(bid), v.check_id(cid, "cv"), v.check_id(rid, "rr")
        return 200, (self._rr().renew(b, c, r, body or {}) if act == "renew" else self._rr().withdraw(b, c, r, body or {}))

    def h_rr_context(self, bid, cid, body, sess):
        return 200, self._convs().pinned_records(self._ws(bid), v.check_id(cid, "cv"))

    def h_restore_check(self, bid, pid, kind, op, body, sess):
        b, p = self._scope(bid, pid)
        if body not in (None, {}):
            raise HttpError(400, "check takes no body")
        return 200, rst.Restore(self.app.store).check(kind, b, p, op)

    # ---- F4-D.2 restore
    def h_restore(self, bid, pid, kind, sub, body, sess):
        b, p = self._scope(bid, pid)
        R = rst.Restore(self.app.store)
        return 200, (R.preview(kind, b, p, body) if sub else R.commit(kind, b, p, body))

    def _ed(self):
        if not self.app.editing:
            raise HttpError(404, "not found")
        return self.app.editing

    def _q(self, name):
        return parse_qs(urlsplit(self.path).query).get(name, [""])[0]

    def h_ed_status(self, body, sess):
        e = self._ed()
        st = e.client.status()
        proj = self._q("project")
        if proj and self._q("brand"):
            b, p = self._scope(self._q("brand"), proj)
            st["instance_change"] = e.note_instance(b, p, st)
        return 200, st

    # ---------- W3-C targeted editing assistance ----------
    def _xa(self):
        if not getattr(self.app, "assist", None):
            raise HttpError(404, "not found")
        return self.app.assist

    def h_xa_overview(self, bid, pid, body, sess):
        return 200, self._xa().overview(*self._scope(bid, pid))

    def h_xa_request_create(self, bid, pid, body, sess):
        return 201, self._xa().create_request(*self._scope(bid, pid), body)

    def h_xa_request_get(self, bid, pid, rid, body, sess):
        b, p = self._scope(bid, pid)
        x = self._xa()
        rid = v.check_id(rid, "xr")
        return 200, dict(x.get_request(b, p, rid), package=x.package(b, p, rid))

    def h_xa_import(self, bid, pid, rid, body, sess):
        return 201, self._xa().import_reply(*self._scope(bid, pid), v.check_id(rid, "xr"), body)

    def h_xa_proposal_get(self, bid, pid, xid, body, sess):
        return 200, self._xa().get(*self._scope(bid, pid), v.check_id(xid, "xp"))

    def h_xa_action(self, bid, pid, xid, action, body, sess):
        b, p = self._scope(bid, pid)
        x, xid = self._xa(), v.check_id(xid, "xp")
        x.get(b, p, xid)  # the record in this project first (404), then the body
        if action == "approve":
            return 200, x.approve(b, p, xid, body or {})
        if body not in (None, {}):
            raise HttpError(400, "%s takes no body" % action)
        if action == "refresh":
            return 201, x.refresh(b, p, xid)
        return 200, getattr(x, action)(b, p, xid)

    def h_xa_locks(self, bid, pid, body, sess):
        return 200, {"locks": self._xa().lock_list(*self._scope(bid, pid))}

    def h_xa_lock(self, bid, pid, body, sess):
        return 200, {"locks": self._xa().lock(*self._scope(bid, pid), body)}

    def h_xa_conv_request(self, bid, cid, body, sess):
        """C14: a project conversation prepares an editing request (the same record as the studio). No runtime is called."""
        b = self._ws(bid)
        cid = v.check_id(cid, "cv")
        with self.app.store._conn() as db:
            r = db.execute("SELECT project_id FROM conversations WHERE id=? AND brand_id=?", (cid, b)).fetchone()
        if not r:
            raise NotFound("conversation")
        if not r["project_id"]:
            raise Conflict("this conversation has no project; editing assistance works in a project conversation")
        from . import holds
        with self.app.store._conn() as db:  # F3-C R5: refused while this conversation has a held reply (checked first)
            holds.refuse_if_held(db, b, cid, "an editing request from this conversation")
        x = self._xa()
        if not x.ed.binding(b, r["project_id"], must=False):
            raise Conflict("this project is not registered with a Resolve project; register it in the Editing studio first")
        out = x.create_request(b, r["project_id"], body, conversation_id=cid)
        with self.app.store._conn() as db:  # placeholder roots of the conversation travel with the request
            roots = [rid for rid, _ in holds.open_roots(db, b, cid)]
            if roots:
                holds.mark(db, b, r["project_id"], "edit_assist_requests", out["id"], roots)
        return 201, out

    def h_ed_stop(self, body, sess):
        return 200, self._ed().stop_bridge()

    def h_ed_overview(self, bid, pid, body, sess):
        return 200, self._ed().overview(*self._scope(bid, pid))

    def h_ed_registry(self, bid, pid, body, sess):
        self._scope(bid, pid)
        return 200, {"projects": self._ed().unbound_projects()}

    def h_ed_bind(self, bid, pid, body, sess):
        return 201, self._ed().register(*self._scope(bid, pid), body)

    def h_ed_open(self, bid, pid, body, sess):
        return 200, self._ed().open_project(*self._scope(bid, pid))

    def h_ed_timelines(self, bid, pid, body, sess):
        return 200, {"timelines": self._ed().timelines(*self._scope(bid, pid))}

    def h_ed_timeline(self, bid, pid, body, sess):
        return 200, self._ed().select_timeline(*self._scope(bid, pid), body)

    def h_ed_refresh(self, bid, pid, body, sess):
        return 200, self._ed().refresh(*self._scope(bid, pid))

    def h_ed_media(self, bid, pid, body, sess):
        return 200, self._ed().media(*self._scope(bid, pid))

    def h_ed_snapshot(self, bid, pid, rev, body, sess):
        b, p = self._scope(bid, pid)
        if not ed.REV_RX.match(rev):
            raise HttpError(404, "not found")
        return 200, self._ed().snapshot_at(b, p, rev)

    def h_ed_preflight(self, bid, pid, body, sess):
        return 200, self._ed().preflight(*self._scope(bid, pid), body)

    def h_ed_execute(self, bid, pid, body, sess):
        out = self._ed().execute(*self._scope(bid, pid), body)
        return (202 if out.get("status") == "pending" else 200), out

    def h_ed_op(self, bid, pid, oid, body, sess):
        return 200, self._ed().get_op(*self._scope(bid, pid), v.check_id(oid, "eo"))

    def h_ed_resend(self, bid, pid, oid, body, sess):
        return 200, self._ed().resend(*self._scope(bid, pid), v.check_id(oid, "eo"))

    def h_ed_cancel(self, bid, pid, oid, body, sess):
        return 200, self._ed().cancel_render(*self._scope(bid, pid), v.check_id(oid, "eo"))

    def h_ed_reconcile_get(self, bid, pid, body, sess):
        return 200, self._ed().reconcile_inspect(*self._scope(bid, pid))

    def h_ed_reconcile_post(self, bid, pid, body, sess):
        return 200, self._ed().reconcile_ack(*self._scope(bid, pid), body)

    def h_ed_playhead_get(self, bid, pid, body, sess):
        return 200, self._ed().playhead(*self._scope(bid, pid))

    def h_ed_playhead_set(self, bid, pid, body, sess):
        return 200, self._ed().playhead(*self._scope(bid, pid), body)

    def h_ed_still(self, bid, pid, body, sess):
        return 200, self._ed().still(*self._scope(bid, pid), body)

    def h_ed_still_get(self, bid, pid, name, body, sess):
        data = self._ed().still_bytes(*self._scope(bid, pid), name)
        self._send(200, data, "image/png")
        return None

    def h_ed_source_frame(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        try:
            frame = int(self._q("frame"))
        except ValueError:
            raise HttpError(400, "frame must be an integer")
        data = self._ed().source_frame(b, p, self._q("asset"), frame)
        self._send(200, data, "image/png", {"X-CW-Preview": "source media frame; not the edited timeline"})
        return None

    def h_ed_deliverable(self, bid, pid, did, body, sess):
        return 200, self._ed().deliverable(*self._scope(bid, pid), v.check_id(did, "ed"))

    def h_ed_deliverable_video(self, bid, pid, did, body, sess):
        e = self._ed()
        d = e.deliverable(*self._scope(bid, pid), v.check_id(did, "ed"))
        return self._stream(e.deliverable_path(d), "video/mp4")

    def h_ed_deliverable_download(self, bid, pid, did, body, sess):
        e = self._ed()
        b, p = self._scope(bid, pid)
        from . import holds
        with self.app.store._conn() as db:  # F3-C R8: no delivery while unconfirmed details remain
            holds.check_final(db, b, p, "downloading this deliverable")
        d = e.deliverable(b, p, v.check_id(did, "ed"))
        return self._send_file(e.deliverable_path(d), d["file_name"])

    def _send_file(self, path, name, extra=None):
        """W4-B P8/P12: a whole-file attachment streamed in bounded chunks (no whole-file read into memory)."""
        if not path.is_file() or path.is_symlink():
            raise HttpError(404, "not found")
        size = path.stat().st_size
        self.send_response(200)
        self._headers_common()
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(size))
        self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        for k, val in (extra or {}).items():
            self.send_header(k, val)
        self.end_headers()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(STREAM_CHUNK), b""):
                self.wfile.write(chunk)
        return None

    # ---------- W4-B end-to-end production ----------
    def _prod(self):
        from .production import Production
        return Production(self.app.store, self.app.editing)

    def h_prod_options(self, body, sess):
        from .production import COVERAGE, DELIVERABLES, FRAMING_LABEL, FRAMINGS, LINK_LABEL, STAGES_NOTE
        return 200, {"coverage": list(COVERAGE), "deliverables": [{"key": k, "label": lbl} for k, lbl in DELIVERABLES.items()],
                     "framings": list(FRAMINGS), "framing_label": FRAMING_LABEL, "footage_label": LINK_LABEL, "stages": STAGES_NOTE}

    def h_prod_state(self, bid, pid, body, sess):
        return 200, self._prod().state(*self._scope(bid, pid))

    # ---------- F4-A footage inspection, gap report, timeline check ----------
    def _foot(self):
        from .footage import Footage
        if getattr(self.app, "footage", None) is None:
            self.app.footage = Footage(self.app.store, self.app.media["paths"], self.app.editing)
        return self.app.footage

    def h_foot_state(self, bid, pid, body, sess):
        return 200, self._foot().state(*self._scope(bid, pid))

    def h_foot_inspect(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._foot().inspect(b, p, body)

    def _tlc(self):
        from .timeline_check import TimelineCheck
        return TimelineCheck(self.app.store, self.app.editing)

    def h_tlc_stored(self, bid, pid, body, sess):
        return 200, self._tlc().stored(*self._scope(bid, pid))

    def h_tlc_read(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._tlc().read(b, p, body)

    def h_tlc_mark(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._tlc().mark(b, p, body)

    def h_prod_preview(self, bid, pid, body, sess):
        return 200, self._prod().assembly_preview(*self._scope(bid, pid))

    def h_prod_assemble(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._prod().assemble(b, p, body)

    def h_prod_link(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 201, self._prod().link(b, p, body)

    def h_prod_withdraw(self, bid, pid, lid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._prod().withdraw(b, p, v.check_id(lid, "fl"), body)

    def h_prod_output(self, bid, pid, did, body, sess):
        b, p = self._scope(bid, pid)
        return 200, self._prod().render_state(b, p, v.check_id(did, "ed"))

    def h_prod_decide(self, bid, pid, did, action, body, sess):
        b, p = self._scope(bid, pid)
        pr = self._prod()
        return 200, getattr(pr, action)(b, p, v.check_id(did, "ed"), body)

    def h_prod_download(self, bid, pid, did, body, sess):
        """W4-B closeout S6/S7: the verified handle is streamed in STREAM_CHUNK pieces (never a whole-file read); the outcome
        (completed by the server, or interrupted) is recorded after the transfer, never before it."""
        b, p = self._scope(bid, pid)
        did = v.check_id(did, "ed")
        pr = self._prod()
        dl = pr.prepare_delivery(b, p, did)

        def headers():
            self.send_response(200)
            self._headers_common()
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Length", str(dl["size"]))
            self.send_header("Content-Disposition", f'attachment; filename="{dl["file_name"]}"')
            self.send_header("X-CW-Acceptance", dl["acceptance"])
            self.end_headers()
        assert STREAM_CHUNK <= (256 << 10)  # production.CHUNK streams in the same bounded pieces
        res = pr.stream_delivery(b, p, did, dl, self.wfile.write, self.wfile.flush, before=headers)
        if res["outcome"] != "completed":
            self.close_connection = True  # a withheld or broken transfer ends the connection: the client sees it incomplete
        return None

    def _scope(self, bid, pid):
        """W1.5: the workspace scope is checked first, before any body is read or validated: a project
        that is not in this workspace (brand) is 404 here. Every store query below is scoped again."""
        b, p = v.check_id(bid, "br"), v.check_id(pid, "pr")
        self.app.store.get_project(b, p)
        return b, p

    def h_ref_limits(self, body, sess):
        return 200, {"limits": self.app.media["limits"].public(), "stages": list(analysis.STAGES),
                     "authorisation_text": AUTH_TEXT}

    def h_assets_list(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        assets = self.app.store.list_assets(b, p)
        for a in assets:  # a real extracted frame (first shot's representative frame) as the card image
            done = next((j for j in self.app.store.jobs_for_asset(b, p, a["id"]) if j["state"] == "completed"), None)
            a["thumbnail"] = None
            if done and done["summary"]["extracted"]:
                k = min(done["summary"]["extracted"], key=int)
                a["thumbnail"] = {"job_id": done["id"], "name": done["summary"]["extracted"][k]["jpg"], "frame": int(k)}
        return 200, {"assets": assets}

    def h_uploads_list(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        return 200, {"uploads": self.app.store.list_uploads(b, p)}

    def h_asset_upload(self, bid, pid, body, sess):
        b, p = self._scope(bid, pid)
        self.app.store.get_project(b, p)  # 404 before reading any of the body
        if self.headers.get("X-CW-Authorisation") != "confirmed":
            raise HttpError(403, "confirm that you are authorised to analyse this material")
        if self.headers.get("Transfer-Encoding"):
            raise HttpError(411, "chunked bodies are not accepted")
        try:
            declared = int(self.headers.get("Content-Length", ""))
        except ValueError:
            raise HttpError(411, "Content-Length required")
        filename = v.upload_filename(self.headers.get("X-CW-Filename"))
        up = self.app.media["uploader"]
        asset, upload_id = up.receive(self.rfile, b, p, filename, declared)
        job = self.app.store.create_job(b, p, asset["id"], {})
        self.app.media["runner"].wake.set()
        return 201, {"asset": asset, "upload_id": upload_id, "job": job}

    def _asset_view(self, b, p, a):
        asset = self.app.store.get_asset(b, p, a)
        jobs = self.app.store.jobs_for_asset(b, p, a)
        done = next((j for j in jobs if j["state"] == "completed"), None)
        return asset, jobs, done

    def h_asset_get(self, bid, pid, aid, body, sess):
        b, p = self._scope(bid, pid)
        asset, jobs, done = self._asset_view(b, p, v.check_id(aid, "as"))
        for j in jobs:
            j.pop("summary", None)
        out = {"asset": asset, "jobs": jobs, "analysis": None}
        full = self.app.store.get_job(b, p, done["id"]) if done else None
        if done:
            out["analysis"] = {"job_id": done["id"], "summary": full["summary"],
                               "evidence": self.app.store.list_evidence(b, p, asset["id"], done["id"])}
        out["integrity"] = integrity(asset, full)
        return 200, out

    def h_evidence_list(self, bid, pid, aid, jid, body, sess):
        b, p = self._scope(bid, pid)
        a, j = v.check_id(aid, "as"), v.check_id(jid, "jb")
        self.app.store.get_job(b, p, j, asset_id=a)
        return 200, {"evidence": self.app.store.list_evidence(b, p, a, j)}

    def h_asset_analyse(self, bid, pid, aid, body, sess):
        b, p = self._scope(bid, pid)
        if body:
            raise v.ValidationError("no fields are accepted")
        self._not_withdrawn(*self._asset_sha(bid, pid, aid))  # F4-C.1
        job = self.app.store.create_job(b, p, v.check_id(aid, "as"), {})
        self.app.media["runner"].wake.set()
        return 201, job

    def h_job_get(self, bid, pid, jid, body, sess):
        b, p = self._scope(bid, pid)
        job = self.app.store.get_job(b, p, v.check_id(jid, "jb"))
        job.pop("summary", None)
        return 200, job

    def h_job_wait(self, bid, pid, jid, body, sess):
        """Long poll: returns when the job's state or completed stages differ from `since`
        (`<state>:<stages done>`) or after 20 s. The page re-renders only on a real change."""
        b, p = self._scope(bid, pid)
        j = v.check_id(jid, "jb")
        since = parse_qs(urlsplit(self.path).query).get("since", [""])[0][:40]
        import time as _t
        end = _t.time() + 20
        while True:
            job = self.app.store.get_job(b, p, j)
            key = f"{job['state']}:{len(job['stages_done'])}"
            if key != since or _t.time() > end:
                job.pop("summary", None)
                return 200, {"job": job, "changed": key != since}
            _t.sleep(0.25)

    def h_job_cancel(self, bid, pid, jid, body, sess):
        b, p = self._scope(bid, pid)
        if body:
            raise v.ValidationError("no fields are accepted")
        job = self.app.store.request_cancel(b, p, v.check_id(jid, "jb"))
        job.pop("summary", None)
        return 200, job

    def h_frame_get(self, bid, pid, aid, jid, name, body, sess):
        b, p = self._scope(bid, pid)
        a, j = v.check_id(aid, "as"), v.check_id(jid, "jb")
        if not v.FRAME_NAME_RE.match(name):
            raise HttpError(404, "not found")
        job = self.app.store.get_job(b, p, j, asset_id=a)
        if job["state"] != "completed":
            raise HttpError(404, "not found")
        path = self.app.media["paths"].job_dir(a, j) / "frames" / name
        if not path.is_file() or path.is_symlink():
            raise HttpError(404, "not found")
        data = path.read_bytes()
        self._not_withdrawn(*self._asset_sha(bid, pid, aid))  # F4-C.1 M5; no-store so that a withdrawal takes effect on the next load
        self._send(200, data, "image/png" if name.endswith(".png") else "image/jpeg")
        return None

    def h_asset_video(self, bid, pid, aid, body, sess):
        b, p = self._scope(bid, pid)
        asset = self.app.store.get_asset(b, p, v.check_id(aid, "as"))
        self._not_withdrawn(*self._asset_sha(bid, pid, aid))
        path = self.app.media["paths"].original(asset)
        return self._stream(path, "video/quicktime" if asset["container"] == "mov" else "video/mp4")

    def _stream(self, path, ctype):
        """Bounded Range streaming of a local file (W1b; shared with W3-B deliverables)."""
        if not path.is_file() or path.is_symlink():
            raise HttpError(404, "not found")
        size = path.stat().st_size
        rng = self.headers.get("Range")
        if rng is None:
            start, end, status = 0, min(size, MAX_RANGE) - 1, 200 if size <= MAX_RANGE else 206
        else:
            m = re.fullmatch(r"bytes=(\d{0,15})-(\d{0,15})", rng.strip())
            if not m or (m.group(1) == "" and m.group(2) == ""):
                return self._range_error(size)
            if m.group(1) == "":  # suffix range: last N bytes
                n = int(m.group(2))
                if n == 0:
                    return self._range_error(size)
                start, end = max(0, size - n), size - 1
            else:
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
                if start >= size or end < start:
                    return self._range_error(size)
                end = min(end, size - 1)
            end = min(end, start + MAX_RANGE - 1)
            status = 206
        length = end - start + 1
        self.send_response(status)
        self._headers_common()
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if self.command == "HEAD":
            return None
        with open(path, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(STREAM_CHUNK, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
        return None

    def _range_error(self, size):
        self.close_connection = True
        self._send(416, json.dumps({"error": "unsatisfiable or malformed Range"}).encode(),
                   extra={"Content-Range": f"bytes */{size}"})
        return None


def integrity(asset, completed_job):
    """W1c R3: ingest validation and complete decode verification are separate, disclosed states."""
    checks = asset["media"].get("ingest_checks") or ["box structure (truncation)", "ffprobe metadata via the MP4/MOV demuxer",
                                                      "media limits", "decode of the first second"]
    out = {"ingest": {"state": "validated", "checks": checks,
                      "scope": "Ingest validation reads the structure and metadata and decodes the checked seconds only. "
                               "It does not prove that every frame decodes."},
           "full_decode": {"state": "not_run", "detail": "No completed analysis yet. The analysis decodes every frame."}}
    if completed_job:
        sm = completed_job["summary"]
        problems = [w for w in sm["warnings"] if w.startswith("decoder exited") or w.startswith("decoded ")]
        out["full_decode"] = {"state": "problems" if problems else "verified", "job_id": completed_job["id"],
                              "frames_decoded": sm["frame_count"], "problems": problems,
                              "detail": ("The analysis decoded every frame; decoder warnings are listed." if problems else
                                         "The analysis decoded every frame without decoder errors, and the number of "
                                         "decoded frames equals the number of frame timestamps.")}
    return out


def _reject_constant(name):
    raise ValueError(f"{name} is not valid JSON")


UPLOAD_RX = re.compile(rf"/api/brands/{SEG}/projects/{SEG}/assets\Z")
BOARD_RX = re.compile(rf"/api/brands/{SEG}/projects/{SEG}/board-images\Z")
WS_IMAGE_RX = re.compile(rf"/api/brands/{SEG}/board-images\Z")
EXPORT_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"
from .media import AUTHORISATION_TEXT as AUTH_TEXT  # noqa: E402


def _two_places(name):
    """F4-C.1: one handler for a project route and for the same route of the workspace itself."""
    def project(self, bid, pid, *ids, body, sess):
        b, p = self._place(bid, pid)
        return getattr(self, "do_" + name)(b, p, body, *ids)

    def workspace(self, bid, *ids, body, sess):
        b, p = self._place(bid, None)
        return getattr(self, "do_" + name)(b, p, body, *ids)
    return project, workspace


for _n in {n for _, _, n in PICTURE_ROUTES}:
    for _k, _f in zip("pw", _two_places(_n)):
        setattr(Handler, f"h_{_k}_{_n}", _f)


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer with at most MAX_THREADS request threads (W1b C5). A connection that
    arrives when all are busy gets an immediate 503 and is closed, so threads cannot pile up."""
    daemon_threads = True

    def __init__(self, *a, max_threads=MAX_THREADS, **k):
        self.slots = threading.BoundedSemaphore(max_threads)
        super().__init__(*a, **k)

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            try:
                request.sendall(b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


def make_server(store, port, host="127.0.0.1", media=None, max_threads=MAX_THREADS):
    if host != "127.0.0.1":
        raise ValueError("Content Warrior binds to 127.0.0.1 only")
    app = AppState(store, port, media)  # store/media may be attached after binding (see __main__)
    handler = type("BoundHandler", (Handler,), {"app": app})
    httpd = BoundedThreadingHTTPServer((host, port), handler, max_threads=max_threads)
    if port == 0:  # tests: learn the real port
        app.__init__(store, httpd.server_address[1], media)
    return httpd, app

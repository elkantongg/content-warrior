# Content Warrior

A local workspace for a solo founder's creative agency. W1a covers brand knowledge, projects and
versioned briefs; W1b adds reference video upload and deterministic reference measurement; W1c adds
the interactive creative consultation (persistent, versioned creative directions with live previews); W1d adds
production planning (deliverables plus a versioned treatment, script, storyboard, shot list and schedule); W1e adds creative requests through a manual AI bridge (no model is connected to the app). Project rules are in `CLAUDE.md` and status is in `docs/PROGRESS.md`.

## Run
Requirements: macOS with the installed Python 3.13 and FFmpeg/ffprobe 8.1 (`/opt/homebrew/bin`).
Nothing else is installed. Tests and evidence capture also use the installed Google Chrome.

```bash
cd "/Users/elkantongg/Desktop/Personal Projects/content-warrior"
python3 -m cw
```

The terminal prints a **single-use launch link**, for example
`http://127.0.0.1:8765/launch?code=…`. Open it in a browser. It sets a session cookie and takes you
to `http://127.0.0.1:8765/`. Each start prints a new link. Add `--open` to open it automatically.

- **New link without restarting** (e.g. the link expired after 30 min, or a new browser):
  `python3 -m cw --new-link` (same `--data-dir` as the running app). Sessions last 12 h and survive
  restarts.
- **Stop:** press Ctrl-C in that terminal, or run `kill <pid>` with the process id it printed.
  A running analysis is stopped and shows as failed (interrupted) at the next start.
- **Options:** `--port 8765` (if the port is busy the app stops with a message and touches no
  other program; pick another port), `--data-dir PATH`, `--max-workspace-mb` (default 51200), `--bridge-root PATH` (W3-B editing studio: the Resolve bridge's state folder, default `~/Movies/CW-W3B`).
  The app only ever listens on 127.0.0.1.
- **One app per workspace:** the app takes an exclusive OS lock (`workspace.lock`) before it opens
  the database or recovers anything. A second start on the same workspace (any port) exits with
  code 3 and names the running PID; a busy port exits with code 2. Neither changes anything. The
  lock is released when the app exits, even if it is killed.
- **Upgrading:** the first W1c start migrates the database from schema v2 to v3 (adds creative
  directions, their history and shot annotations). Existing analysis outputs are measured once
  for the storage quota.
- **Upgrading to W1d:** the first W1d start migrates schema v3 to v4 (adds production plans, their
  history and storyboard images). Nothing existing is changed.
- **Upgrading to F4-C.1 (schema v23):** there is no way back without a backup. Follow `docs/V23_MIGRATION.md` first.
- **Data:** `~/Movies/CW-WORKSPACE/` holds `cw.sqlite3` (mode 600), `media/` (uploaded originals,
  read-only), `analysis/` (frames and analysis JSON) and `partial/` (in-progress work, cleared at
  start). Folders are mode 700. Back it up by copying the folder while the app is stopped.
- **Reference limits:** MP4/MOV, ≤ 2 GiB (`--max-upload-mb`), ≤ 600 s (`--max-duration-s`),
  ≤ 4096 px per side, ≤ 120 fps, ≤ 36 000 frames, 5 GiB must stay free, 50 GiB workspace quota
  (originals + analysis outputs). *Storage* (sidebar footer) shows usage per brand, project and
  asset and any files on disk without a record. Nothing is deleted automatically.
- **Ingest validation** checks structure, metadata, limits and a decode of the first and last
  second. It is not a full decode. The asset page shows the analysis job's full decode separately,
  and warns when the browser cannot play a codec.
- **References:** open *References* (or *Open references* on the creative partner page), pick the
  brand and project, tick the authorisation box, then drop or choose a file. Analysis runs
  automatically, one job at a time.
- **Creative consultation:** creative partner → brief → *Open references* → *Continue to visual
  consultation* (or *Creative consultation* in the sidebar). Start a draft from the brand records,
  then choose typography, colour, composition, rhythm, transitions and atmosphere against a live
  still preview and your measured references. Annotate reference shots. Save, approve (an approved
  direction is locked; changes need a new draft that supersedes it) and, as a separate confirmed
  action, promote chosen items into the brand record. Nothing here is AI-generated.
- **Production planning:** after a direction is approved, open *Production planning* (sidebar, the
  flow strip's step 5, or *Plan production* on the creative partner page) → *Start production plan*.
  Tick the deliverables the project needs, then write the treatment (fields matching a brief, brand
  or direction value are copied and labelled with source and version), script scenes, storyboard
  cards (reference frame, uploaded PNG/JPEG or labelled empty placeholder), shot list and schedule.
  Reorder by dragging the ⠿ handle or with Move up / Move down. *Save draft*, *Approve plan* (locked),
  *Create revision*, and pick earlier versions from the version list. If the brand, brief or
  approved direction changes, the plan is flagged "potentially outdated" and is never changed; a
  draft must be re-pinned before approval. *Export (HTML, printable)* opens an offline document
  (use the browser's Print to save a PDF); *Export JSON* downloads the saved plan. Editable video
  project and final export are planned outputs only: nothing is produced.

- **Creative partner conversations (W1f):** on the creative partner page, *New workspace conversation* (no
  project needed) or *New conversation about <project>*. Choose *Discuss / brainstorm* (no changes) or
  *Structured proposal* with a task (needs a draft plan; you review and accept each change). Tick *Locked* on
  a plan item or treatment field to stop any AI proposal from changing it. **No runtime is authorised by
  default:** messages are saved, not sent. To authorise one, create `~/Movies/CW-WORKSPACE/runtime.json`
  (never commit it), for example a local model:
  `{"provider": "ollama", "base_url": "http://127.0.0.1:11434/v1", "model": "<model name>", "authorised_by_founder": true, "data": "local"}`.
  An authorised model is still **not qualified**: it can discuss, but it cannot write proposals or do specialist work, and a
  model that failed review is sent nothing. A hosted model also needs `"cost"` and `"workspaces"`
  (`docs/RUNTIME_CONTRACT.md` §14).
  Hosted options and their terms: `docs/RUNTIME_CONTRACT.md` §9 (key in an environment variable named by
  `key_env`, never in the file). The first W1f start migrates schema v6 to v7 (adds conversations, messages
  and rejected-op memory; existing rows unchanged).
- **Workspaces (W1.5):** the dark rail on the left holds one tile per workspace. *+* creates one (name,
  colour, icon). A click switches, and *Rename, colour, icon* edits the active one. The arrow at the bottom
  returns to the previous workspace. Every page shows only the active workspace. If you have unsaved edits,
  the app asks before switching. The app reopens in the last workspace, on the last page. Global founder
  notes are under *Global settings*. The first W1.5 start migrates schema v5 to v6 and adds only the
  workspace colour, icon and UI state. Existing brands become workspaces.
- **Upgrading to W1e:** the first W1e start migrates schema v4 to v5. It adds AI requests and proposals,
  and plan history gains `proposal_accepted`. Nothing existing is changed.
- **Creative requests (manual AI bridge):** on the creative partner page, with a draft production plan
  open:
  1. Pick a task, write your request, and untick context you do not want to share.
  2. *Prepare context package*. It holds this brand and project only: no paths, filenames or other clients.
  3. *Copy package*, paste it into an AI chat you already use, and paste the chat's whole reply back.
  4. Name the tool or model you used. It is recorded as declared, not verified. Then *Import reply*.
  5. The app validates the reply. Review each change (now vs proposed) and each claim: measurement claims
     are number-checked against the cited evidence, creative suggestions are labelled as not facts.
  6. Untick what you do not want, edit text if needed, then *Accept selected changes*. This creates a new
     draft revision. Accepted items stay labelled as AI proposals, also after you edit them.

  If anything the package was built from changes before you accept (brand, brief, direction,
  annotations, plan), the proposal is marked outdated and cannot be accepted. *Recent requests* lets you
  return to a package after a reload. No Content Warrior charge; your chat service's own terms,
  retention and training settings apply. Use fictional or non-confidential data until you decide on
  client-data handling.

- **Production office (W2-A):** sidebar *Production office* (or *Open the production office* on the creative partner
  page). It shows the project's **state of play** read from stored records, what **waits for you** and what
  information is **missing**. Under *Responsibilities*, record who holds each responsibility: you, a functional role
  (a coordination label that runs nothing) or a named collaborator; *Reclaim* or *End record* at any time, with full
  history. Under *Production tasks*, add tasks with dependencies, required inputs and expected deliverables; *Start*,
  *Record handoff* (naming existing project records), then *Approve* or *Request changes*. Nothing moves without you.
  In *Creative request* you may pick a delegated responsibility: it only narrows what the proposal may change.
  The first W2-A start migrates schema v7 to v8 (four new tables; existing rows unchanged).
- **Specialist coordination (W2-B):** the office shows *Who holds each responsibility* (project record, whole-workspace
  record or you) and *Work by responsibility* (available, blocked and why, in progress, ready for review). On a
  responsibility, *Revise* changes holder, mode, operations and approval, and narrows it to chosen plan items and fields.
  On a task, *What this needs (work package)* shows the instructions, inputs, upstream deliverables and limits, with a
  text download for a collaborator; for plan work held by a role, *Prepare bridge request* attaches it to a manual-bridge
  request. If a deliverable or input changes after a handoff, the card says what changed and approval waits for a
  refreshed handoff.
- **Suggested dates (W2-A):** an AI schedule date that is not in your request or brief is kept as a *suggested date*,
  not scheduled. In the plan's schedule tab choose *Use this date* or *Dismiss*, then *Save draft*.

- **Footage check, gap report, timeline check (F4-A):** on *Production*, *Inspect file* reads one clip's technical facts (no plan or
  Resolve project needed; the file is only read). The gap report compares linked footage with the plan's shots. *Read Resolve and compare*
  (also in the Editing studio) lists differences between the plan and the chosen timeline; *This is intended* marks one. Nothing is
  corrected automatically. A render is refused or stopped when memory pressure, heat, swap or free disk is outside its limit, and while
  another media operation runs (F4-B.0). The first F4-A start migrates schema v21 to v22 (adds inspections and marks; nothing existing changes).

## Test
```bash
python3 -m unittest discover -s tests -v
```

About 3–4 minutes: W1a (15), analysis vs exp 005 ground truth (10), W1b server (15), W1b
click-through (5), W1c server (11), W1c click-through (5), W1d server (7), W1d click-through (1, the whole
planning workflow; headless Chrome), W1e server (11) + migration (1) and W1e click-through (1, the bridge workflow). The exp 005 fixtures must exist in
`experiments/005-reference-intelligence/media/` (regenerate with its `make_fixtures.py`).

```bash
python3 tests/capture_evidence.py
```

```bash
python3 tests/capture_w1b_evidence.py
```

```bash
python3 tests/capture_w1c_evidence.py
```

```bash
CW_CAPTURE=1 python3 -m unittest tests.test_w1d_browser
```

These re-capture the screenshots and resource measurements in `evidence/w1a/` … `evidence/w1d/`,
using fictional brands and synthetic media in a temporary folder.

## Layout
`cw/` holds the app: `store.py` (SQLite, isolation, triggers), `validation.py` (schemas),
`server.py` (HTTP, sessions, CSRF, media routes), `media.py` (streaming upload, validation, job
runner, storage accounting), `consultation.py` (creative directions, annotations, promotion), `planning.py` and
`planning_export.py` (production plans, source pinning, HTML/JSON export), `analysis.py` (deterministic measurement, promoted from exp 005), `web/` (HTML/CSS/JS, no
build step). `tests/cdp.py` is a stdlib Chrome DevTools driver for the click-through tests. `tests/` holds the
acceptance tests and the evidence capture. `experiments/` holds the earlier feasibility work;
only exp 005's analysis has been promoted into the app.

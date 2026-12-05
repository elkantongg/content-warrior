# Content Warrior

A local workspace for a solo founder's creative agency. W1a covers brand knowledge, projects and
versioned briefs; W1b adds reference video upload and deterministic reference measurement. Project rules are in `CLAUDE.md` and status is in `docs/PROGRESS.md`.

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
  other program; pick another port), `--data-dir PATH`. The app only ever listens on 127.0.0.1.
- **Data:** `~/Movies/CW-WORKSPACE/` holds `cw.sqlite3` (mode 600), `media/` (uploaded originals,
  read-only), `analysis/` (frames and analysis JSON) and `partial/` (in-progress work, cleared at
  start). Folders are mode 700. Back it up by copying the folder while the app is stopped.
- **Reference limits:** MP4/MOV, ≤ 2 GiB (`--max-upload-mb`), ≤ 600 s (`--max-duration-s`),
  ≤ 4096 px per side, ≤ 120 fps, ≤ 36 000 frames, 5 GiB must stay free, 50 GiB media quota.
- **References:** open *References* (or *Open references* on the creative partner page), pick the
  brand and project, tick the authorisation box, then drop or choose a file. Analysis runs
  automatically, one job at a time.

## Test
```bash
python3 -m unittest discover -s tests -v
```

About 1–2 minutes: W1a (15), analysis vs exp 005 ground truth (10), W1b server (15) and
headless-Chrome click-through (5). The exp 005 fixtures must exist in
`experiments/005-reference-intelligence/media/` (regenerate with its `make_fixtures.py`).

```bash
python3 tests/capture_evidence.py
```

```bash
python3 tests/capture_w1b_evidence.py
```

These re-capture the screenshots and resource measurements in `evidence/w1a/` and `evidence/w1b/`,
using fictional brands and synthetic media in a temporary folder.

## Layout
`cw/` holds the app: `store.py` (SQLite, isolation, triggers), `validation.py` (schemas),
`server.py` (HTTP, sessions, CSRF, media routes), `media.py` (streaming upload, validation, job
runner), `analysis.py` (deterministic measurement, promoted from exp 005), `web/` (HTML/CSS/JS, no
build step). `tests/cdp.py` is a stdlib Chrome DevTools driver for the click-through tests. `tests/` holds the
acceptance tests and the evidence capture. `experiments/` holds the earlier feasibility work;
only exp 005's analysis has been promoted into the app.

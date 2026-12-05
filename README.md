# Content Warrior

A local workspace for a solo founder's creative agency. W1a (current) covers brand knowledge,
projects and versioned briefs. Project rules are in `CLAUDE.md` and status is in `docs/PROGRESS.md`.

## Run
Requirements: macOS with the installed Python 3.13. There is nothing to install.

```bash
cd "/Users/elkantongg/Desktop/Personal Projects/content-warrior"
python3 -m cw
```

The terminal prints a **single-use launch link**, for example
`http://127.0.0.1:8765/launch?code=…`. Open it in a browser. It sets a session cookie and takes you
to `http://127.0.0.1:8765/`. Each start prints a new link. Add `--open` to open it automatically.

- **Stop:** press Ctrl-C in that terminal, or run `kill <pid>` with the process id it printed.
- **Options:** `--port 8765` (if the port is busy the app stops with a message and touches no
  other program; pick another port), `--data-dir PATH`. The app only ever listens on 127.0.0.1.
- **Data:** `~/Movies/CW-WORKSPACE/cw.sqlite3`. The folder is mode 700 and the database is mode
  600. Back it up by copying the folder while the app is stopped.

## Test
```bash
python3 -m unittest discover -s tests -v
```

```bash
python3 tests/capture_evidence.py
```

The second command re-captures the screenshots in `evidence/w1a/` and the idle measurement, using
fictional data in a temporary folder.

## Layout
`cw/` holds the app: `store.py` (SQLite, isolation, triggers), `validation.py` (schemas),
`server.py` (HTTP, sessions, CSRF), `web/` (HTML/CSS/JS, no build step). `tests/` holds the
acceptance tests and the evidence capture. `experiments/` holds the earlier feasibility work,
which is not part of the app.

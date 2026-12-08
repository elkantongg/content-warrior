# Exp 010 — W3-C live verification (targeted editing assistance on Resolve)

Hypothesis, criteria (LC1–LC9, fixed before the run) and results: `docs/W3C_ACCEPTANCE.md` ("Live verification plan",
"Live plan review", "Live verification"). Founder approval (session 33): fixture copy, live mutations in one new `CW-W3B-`
project, one GUI edit.

- `run_live.py phase1|phase2` — the driver (CW HTTP API + read-only bridge snapshots; installed bridge v2.3.1, sha-checked).
- `checks.py` — pass conditions; wrong-outcome tests in `tests/test_w3c_live_checks.py`.
- `dry_run.py <scratch>` — the same driver over the FAKE Resolve (not evidence).
- `out/run-*/` — results, calls, state (JSON kept; CW data dir and screenshots gitignored).

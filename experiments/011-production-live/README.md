# Exp 011 — W4-B staged live verification (amended AR1–AR7)

Plan and criteria: `docs/W4B_ACCEPTANCE.md` ("Amended real verification plan", "Staged live verification"). Each phase runs only
with its own founder approval. Phases (each run once, each with its own approval, session 37): `phase_a` (A, fixture copy), `phase_b1`/`phase_b2`
(B, live mutations and the founder's GUI edit), `phase_c1`/`phase_c2 <downloaded file>` (C, one render; founder review,
acceptance and download in the page). `dry_run.py <scratch>` runs A–C1 over the FAKE Resolve (not evidence).
Output: `out/run-*/state.json` (cwdata gitignored).

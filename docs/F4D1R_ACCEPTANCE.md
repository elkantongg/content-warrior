# F4-D.1R Review closeout of the version browser: acceptance

Baseline `03d9a5e`; D.1 criteria `cec0a73` (unchanged and still binding); route rename `/versions/moodboards/` accepted by the review.
Criteria R1–R17 below are **fixed before any correction**. Synthetic data only. No schema change, restore, conversation editing, full regression,
founder data, Resolve, render, inference, download or installation.

## Findings to reproduce
1. **Unbounded processing** (`cw/versions.py`): `_chain_rows()` reads every snapshot of a chain, `_chain()` deserialises all of them, `_board()` reads
   every revision's content and every decision, `_brand()` reconstructs and keeps every version, `history()` pages after processing everything, and
   `_resolve()` does all of that again for one address.
2. **Historical permissions:** `at()` returns content with `permissions_now`; `compare()` returns no permission state. Whether restricted metadata
   can actually leave through either path is to be shown with synthetic fixtures before anything is changed.
3. **Asynchronous requests in `cw/web/versions.js`:** no guards for paging, viewing or comparing; late answers and errors; answers after closing.

## Measurement method (structural, not only timing)
- **Snapshot deserialisations:** a test replaces the `json` name inside `cw/versions.py` with a counting wrapper; every `loads` of a stored snapshot
  column is counted. Works on the old and the new code alike.
- **Queries:** a test wraps `Store._conn` and records every SQL statement with `set_trace_callback`; statements that read snapshot columns
  (`content`, `deliverables`, `sources`, `choices`, `note`, `evidence_links`, `previous_values`) are listed with their parameters. `EXPLAIN QUERY
  PLAN` of each statement is stored as evidence.
- **Histories:** plans with 40 and 400 content revisions of about 40 KB each; the same for directions (40 and 200) and boards (40 and 400); a board
  revision with 300 decisions; a brand with 300 recorded steps.

## Criteria
| # | Criterion | Pass when |
|---|---|---|
| R1 | Page retrieval | One history page (default size) deserialises **0** snapshots for plans, directions, boards and brands, at 40 and at 400 revisions; no statement reads snapshot columns of revisions outside the page; the inconsistency check of a page revision compares stored text first and deserialises only rows whose stored text differs, at that revision only |
| R2 | Exact resolution | `at()` of a revision or an event address deserialises 1 snapshot (plus rows at that same revision whose stored text differs), the same number at 40 and 400 revisions; statements name the record and the revision or row id |
| R3 | Comparison | `compare()` deserialises 2 snapshots (plus differing rows at those two revisions), the same at 40 and 400 revisions |
| R4 | Event-heavy | A board revision with 300 decisions: its history entry holds at most 20 events plus the exact total; a new GET `…/events?address=<revision>&after=&limit=` (limit 1–200) returns all 301 events exactly once across pages, in order; nothing is silently left out |
| R5 | Brand | Listing parses no `previous_values`; `at(n)` parses exactly `current − n` steps; `compare(x, y)` parses `current − min(x, y)` steps once; no list of reconstructed versions is kept; more than 5,000 steps back is refused (409) with the exact number, nothing guessed; a missing or duplicated step still makes that version and older ones "history incomplete" |
| R6 | Pagination stability | Re-reading a page gives the same entries; revisions added between page reads neither repeat nor skip older entries (cursor by stored key) |
| R7 | Pointers and standing | Current and approved pointers and standing now/then equal the D.1 results on the D.1 fixtures (V2, D1 tests unchanged) |
| R8 | No restricted metadata | With uploaded, picked-colour, still and reference sources withdrawn or deleted (creator, found-at, licence note and note set to marker strings; marker file names for uploads, stills and reference assets), the payloads of history, events, `at()` and `compare()` for plans, directions and boards contain none of: original or still file names, picture or asset sha256, permission creator, found-at, licence note or note, evidence frame file names. Founder text (captions, annotations, notes, colour values) is kept |
| R9 | Placeholders cover every reference | `permissions_now` in `at()` **and** `compare()` names every picture and reference either snapshot refers to (uploads, picked-colour sources, storyboard and treatment references, direction evidence, colour and frame links, board frames and measured colours) with only id or key, available, reason and label |
| R10 | Nothing served or rewritten | Every versions response is JSON (no picture bytes); history tables and the whole database dump are unchanged by all D.1R calls |
| R11 | Paging guard | With the older-page request held, two clicks on "Older versions" produce one request and no duplicate entries |
| R12 | Latest view wins | View A (held), then View B; B answers first, then A: the view shows B |
| R13 | Latest comparison wins | Compare 1 (held), then Compare 2; 2 answers first, then 1: the result shows 2 |
| R14 | Stale errors | An older view or comparison that fails after a newer one succeeded shows no error; a newer failure is shown |
| R15 | After closing | Answers that arrive after the dialog closed change nothing in the page and raise no uncaught error |
| R16 | Recovery | After a failed view, comparison or page, the next request succeeds and its error is gone |
| R17 | Regression | Targeted, last runs pass: `test_f4d1`, `test_f4d1_browser`, `test_f4d1r`, `test_f4d1r_browser`, `test_w1_5` (isolation), `test_f4c1` (permissions), `test_f4c_final_browser` (late page). P1 and P2 of D.1 still met |

Failed runs and their denominators are kept. Each test file runs under `tests/run_targeted.py` with its readings.

## Results
_Not yet run._

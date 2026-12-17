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
_Session 76. Synthetic data only; runs under `evidence/f4d1r/runs/`, notes in `evidence/f4d1r/`._

### Reproduction against D.1 (`03d9a5e` code, criteria `29a65e6`), kept failed
| Run | Tests | Result |
|---|---|---|
| `repro` | `test_f4d1r` 8, `test_f4d1r_browser` 5 | 1/13 pass. R1: a 40-revision plan page parsed 40 snapshots (400 → all 400). R2/R3: `at` parsed 40 and 400, `compare` 80 and 800 (whole chain twice). R4: one entry carried all 301 events. R5: listing parsed 300 brand steps; no step limit. R8 errored on a test fixture (frame link used as measured-colour evidence); R10 failed (no `/events` route). Browser: R11 two page requests; R14 stale error shown; R12/R13 errored on a fixture (revision 3 not on the first page) |
| `repro2` | `test_f4d1r_browser` 5, `Payloads` 1 | 1/6 pass after the two fixtures were corrected (expectations unchanged). R12 shows the older view, R13 the older comparison, R11 and R14 as above. R15 passed already (the D.1 dialog removes itself, late answers changed nothing visible). R8: **no marker found** in any payload (see below); R9 failed: `compare()` had no `permissions_now` |

**Permission finding (item 2):** exposure of restricted metadata through `at()` or `compare()` **could not be reproduced**. Marker strings in creator,
found-at, licence note and note, marker file names on uploads, a still (inserted directly into `picture_stills`), a reference asset, plus all picture and
asset sha256 values: none appeared in history, `at`, `compare` (or, after correction, `events`) for plans, directions or boards (`r8_payload_scan.json`).
Snapshots hold founder content and ids only; `_picture` drops file names, permission and hashes. Two real gaps were found and closed: `compare()` carried no
`permissions_now`, and picked-colour source pictures were not decorated. Nothing was removed from founder content; no bytes are served; history is unchanged.

### Corrections
- `cw/versions.py` rewritten for bounded reading (no schema change, no new table, existing indexes only):
  - **Pages** select revision identities first (`GROUP BY record, revision`, keyset on the first row id, `LIMIT n+1`), then read each page entry's
    events (at most 20) and its exact count. Boards page by `revision < before`; standing reads the two last relevant decisions (`ORDER BY id DESC LIMIT 1`).
  - **Inconsistency** at a revision: `COUNT(DISTINCT` stored text`)` first; snapshots are parsed only when stored texts differ, at that revision only.
  - **Resolution** by `(record, revision)` or row id in scope; one snapshot per side.
  - **Events:** new `GET …/versions/<kind>[/<id>]/events?address=kind:id@n&after=&limit=` (limit 1–200, default 100; cursor `next_after`).
  - **Brand:** listing reads only step counts and changed fields; reconstruction replays steps backwards with one running state; more than
    `BRAND_STEPS_MAX` = 5,000 steps back → 409 with the exact number.
  - **Permissions:** `refs_of()` lists uploads, picked-colour sources, storyboard and treatment references, direction links, board frames and measured colours;
    `permissions_now` is in `at()` and `compare()`.
- `cw/server.py`: the four versions routes accept `/events`.
- `cw/web/versions.js`: separate sequence counters for view and comparison; one page request at a time with de-duplication by address; separate message areas
  per channel; errors shown only for the latest request and cleared on the next success; `StaleNavigation` ignored; nothing drawn after the dialog closes;
  "Show all N events" button when an entry carries fewer than its total. No redesign.

### Results (last runs)
| # | Result | Evidence |
|---|---|---|
| R1 | **Pass.** 0 snapshots for every page: plans and boards at 40 and 400 revisions, directions at 40 and 201, brand 301 versions; no statement reads snapshot columns | `r1_pages.json`, `r1_query_plans.json` |
| R2 | **Pass.** `at` = 1 snapshot at both sizes, for plans, directions and boards | `r2_r3_resolution.json` |
| R3 | **Pass.** `compare` = 2 at both sizes | same |
| R4 | **Pass.** Entry 20 events, total 301; `events` returns 301 once, in order; limits 0, 201 and "x" refused | `r4_events.json` |
| R5 | **Pass.** Listing 0 steps; `at(301/300/251/1)` = 0/1/50/300; `compare(291, 261)` = 40; step limit → 409 with "299 recorded steps"; incomplete-history cases (D.1 D7) still pass | `r5_brand.json` |
| R6 | **Pass.** Re-read page equal; pages disjoint; a revision saved between reads neither repeats nor skips (first attempt failed on test arithmetic, run `final2`, kept) | `runs/final2`, `runs/final3` |
| R7 | **Pass.** D.1 V2 and D1 tests unchanged and passing | `runs/final` |
| R8 | **Pass** (no exposure before or after) | `r8_payload_scan.json` |
| R9 | **Pass** after correction | `test_r8_r9_r10…` |
| R10 | **Pass.** JSON only over HTTP including `/events`; database dump unchanged | `Http`, `Large` teardown |
| R11–R16 | **Pass.** One page request, 53 unique entries; latest view and comparison win; stale error hidden, newer error shown, recovery for view, comparison and paging; held answers after close change nothing, no uncaught error | `r11_paging.json`, `r15_after_close.json` |
| R17 | **Pass.** `test_f4d1r` 9/9, `test_f4d1` 16/16, `test_f4d1r_browser` 5/5, `test_f4d1_browser` 1/1, `test_w1_5` 7/7, `test_f4c1` 26/26, `test_f4c_final_browser` 3/3 = **67/67**. P1 compare 11.3–11.6 ms (limit 300); P2 pages 25,053 / 24,992 / 10,126 bytes (limit 262,144) | `runs/final`, `runs/final3`, `evidence/f4d1/` |

**Denominators of all D.1R runs:** `repro` 1/13, `repro2` 1/6, `fix1` 30/30, `fix2` 6/6 (`Large`), `final` 66/66, `final2` 8/9, `final3` 9/9.
**Query plans:** every distinct history statement of R1–R3 searched an index (`plan_revisions_plan_v5`, `direction_revisions_dir`, the moodboard revisions
unique index, `moodboard_decisions_board`, `revisions_brand`); no history table was scanned without one.
**Readings** (every 2 s, all runs): memory pressure 1 (normal), thermal 0, free disk ≥ 203 GiB, swap 402 MiB steady, no problem flagged. One test file at a time; every
server and headless Chrome was ended by the runner, and no test process remained afterwards.

### Limits
- Directions were measured at 201 revisions, not 400 (the brief's "large" case is met by plans and boards at 400); the brand at 301 versions, not at 40 and 400.
  Zero deserialisations does not depend on size by construction, but those sizes were not run.
- SQLite stores `detail` and `created_at` after the snapshot columns, so reading them for a page walks the overflow pages of those rows (I/O, no parsing).
  Columns cannot be reordered without a migration; measured page times stay inside P1/P2.
- The page query groups all rows of the project's records before applying `LIMIT` (index search per record, temporary B-tree); cost grows with row count
  but parses nothing. There is no `(brand_id, project_id)` index on the revision tables; adding one is a schema change, not done.
- Brand reconstruction replays up to 5,000 steps; older versions need a nearer starting point (refused, not guessed).
- Resolution and timing were measured on synthetic data on this machine only. F4-B.1 **stays FAILED**.

**Next:** independent review of D.1R; then F4-D.2 (restore, v25 migration) with criteria fixed before code. D.2 not started.

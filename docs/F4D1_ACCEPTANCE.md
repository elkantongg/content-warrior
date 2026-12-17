# F4-D.1 Unified version browser: acceptance

Design: `docs/F4D_ARCHITECTURE.md`, as amended in §12 (session 75). Criteria below are **fixed before any code** of D.1 and are not changed
after results are seen. Synthetic and fictional data only. No founder data, migration, Resolve, render, inference, download, installation,
full regression or sealed Q2 access.

## Scope
Read-only version adapters for plans, directions, moodboards and brands (`cw/versions.py`); unambiguous content-revision and event addresses;
current and approved pointers; historical content inspection; deterministic comparison; bounded, paginated history; a minimal **Versions**
view on the plan, direction, moodboard and brand pages; current permission enforcement. **Not in D.1:** restore, schema change, conversation
editors, `record_refs`, `made_in`.

## Routes (all GET; no other method)
- Project: `/api/brands/{b}/projects/{p}/versions/{plan|direction}` and `/versions/board/{mb}` — history (`?limit=&before=`).
- Workspace: `/api/brands/{b}/versions/brand` and `/versions/board/{mb}` (workspace boards).
- Each with `/at?address=<content or event address>` and `/compare?a=<address>&b=<address>`.

## Criteria
| # | Criterion | Pass when |
|---|---|---|
| V1 | Completeness | On fixtures with known history, the content revisions listed equal the distinct (record, revision) pairs in `plan_revisions`, `direction_revisions`, `moodboard_revisions` and the brand versions 1..current; every history row and every board decision appears exactly once as an event; across all pages, nothing is missing or repeated |
| V2 | Pointers apart | Current work and approved are reported separately and correctly for: plan draft only; approved only; approved plus a newer draft; superseded; discarded; board exploring, approved, approved edited since, approval withdrawn, set aside; direction approved plus draft. Approved is never inferred from current |
| V3 | Plan compare exact | On a fixture with, per section (scenes, cards, shots, tasks), at least one item added, removed, moved and changed, plus a lock change, an origin change, a treatment text change, a schedule dependency change, a deliverable change and a pin change, the result lists exactly those and nothing else |
| V4 | Direction and brand compare exact | Direction: changed choice keys, note and evidence links exactly. Brand: changed recorded fields exactly; a missing step makes that version and older ones "history incomplete", and compare with them is refused; unversioned attributes and workspace identity are never reconstructed |
| V5 | Read-only | Every D.1 call (module and HTTP, including errors) leaves the database dump, picture files and upload folder identical; no route under `/versions` accepts POST, PUT, DELETE or PATCH (405) |
| V13 | Isolation | Every D.1 route with a record or address of another workspace or project, or a workspace in the URL that does not own it, returns 404; a compare whose two addresses belong to different records of the same kind's other scope is refused; the database is unchanged |
| V18 | No regression | Targeted existing files pass in their last runs: `test_w1a`, `test_w1c`, `test_w1d`, `test_w1e`, `test_w1_5`, `test_f4c2`, `test_f4c3`, `test_f4c_final`, `test_w1c_browser`, `test_w1d_browser`, `test_f4c2_browser` |
| P1 | Compare time | Plan compare of two revisions with 200 items in each of scenes, cards, shots and tasks and long treatment texts: each of 5 module calls ≤ 300 ms on this M4 (all 5 times recorded) |
| P2 | History size | A plan chain with 120 content revisions: default page 50, `limit=100` accepted, `limit=0` and `limit=101` refused (400); every page ≤ 256 KiB; the pages together cover all 120 exactly once |

### Supplementary D.1 cases
| # | Case | Pass when |
|---|---|---|
| D1 | Repeated revision numbers | A plan saved to revision 3 then approved, later superseded, and a direction approved then promoted: one content revision each at that number; all events listed with distinct addresses; an event address resolves to its own row and to the same content |
| D2 | Inconsistent snapshot | A synthetic history row at an existing revision with different content: the revision is marked inconsistent; its content is shown with the warning; compare with it is refused |
| D3 | Addresses | Malformed, wrong kind, unknown revision, unknown event, an event of another record of the same kind: 400 or 404, never a fallback to another revision |
| D4 | Current permissions | A historical plan card and board revision holding a picture since withdrawn, and one since deleted, and a treatment reference whose source was withdrawn: content shows placeholders with id, label and state; no picture bytes or file names of deleted pictures are in any versions response; compare reports them by id only |
| D5 | Determinism | The same compare twice is byte-identical; swapping a and b swaps added and removed and the "from"/"to" of changes |
| D6 | Bounds | The word comparison is skipped, and reported, when the word-count product exceeds 4,000,000, without running it (checked by counting calls); `before` cursor that is not a number is refused |
| D7 | Workspace boards | A workspace-level board's history, content and compare work at the workspace route and are 404 at a project route |
| D8 | Browser | In headless Chrome with synthetic data: the Versions view on the plan, direction, moodboard and brand pages lists versions with standing now and events, loads an older page, shows an old revision read-only with a placeholder for a withdrawn picture, compares two revisions and shows the differences; the database is unchanged afterwards |

Failed runs and their denominators are kept. Resource readings are recorded by `tests/run_targeted.py` (thresholds of `tests/run_regression.py`).

## Results (session 75, 2026-12-17)
Code: `cw/versions.py` (read model), routes in `cw/server.py`, `cw/web/versions.js` (Versions view on plan, direction, moodboard and brand pages).
Tests: `tests/test_f4d1.py` (16), `tests/test_f4d1_browser.py` (1). All runs under `tests/run_targeted.py`; folders `evidence/f4d1/runs/`.

**Route change after the criteria commit (names only, no criterion changed):** board routes are `/versions/moodboards/{mb}`, not `/versions/board/{mb}`
as written above. The existing W1.5 isolation sweep (`test_w1_5` W7) maps each path segment before an id to an id kind and knows `moodboards`;
`board` failed it (run `final`). Renaming keeps that frozen test unchanged and makes it cover the new routes too.

| # | State | Evidence |
|---|---|---|
| V1 | Pass | `v1_d1_counts.json`: 10 plan rows → 6 content revisions, every row once as an event; directions 4 rows → 2; board 4 events |
| V2 | Pass | `v2_pointers.json`: all listed plan, board and direction cases |
| V3 | Pass | `v3_plan_compare.json`: exact equality of the whole diff; origin change by a validated pure fixture (`test_v3_origin_change`; an AI origin cannot be produced by a save) |
| V4 | Pass | direction exact; brand: identity-only version compares as no recorded change; a missing step makes versions 4–1 unavailable (`v4_brand.json`) and compare refused |
| V5 | Pass | module: 11 calls incl. errors, dump unchanged (`v5_module.json`); HTTP: 20 × 405 for POST/PUT/DELETE/PATCH, dump unchanged (`v13_v5_http.json`) |
| V13 | Pass | 13 cross-scope requests → 404, database unchanged (`v13_v5_http.json`); W1.5 W7 sweep passes over the new routes (run `final2`) |
| V18 | Pass (last runs) | run `final`: 12/13 files passed, `test_w1_5` failed (route name, above); run `final2` after the rename: `test_w1_5` 7/7, `test_f4d1` 16/16, `test_f4d1_browser` 1/1. The other 10 files were not re-run after the rename (it changes only the versions route strings) |
| P1 | Pass | 200 items in each of four sections, long treatment texts: 12.2, 12.3, 11.9, 11.7, 11.8 ms (limit 300); response 64,508 bytes |
| P2 | Pass | 120 revisions: pages 24,103 / 24,042 / 9,746 bytes (limit 262,144); 120 seen once; limit 100 accepted, 0 and 101 refused |
| D1 | Pass | plan revision 3: events saved, approved, superseded; direction: saved, approved, promoted at one revision; each event address resolves to its row |
| D2 | Pass | inserted conflicting row: revision marked inconsistent, warning shown, compare refused |
| D3 | Pass | 14 malformed, wrong-kind, unknown and other-record addresses refused (`d3_addresses.json`) |
| D4 | Pass | withdrawn and deleted pictures and a withdrawn reference shown as placeholders; no file name or hash in any versions response (`d4_permissions.json`) |
| D5 | Pass | byte-identical repeat; swapped sides mirror added/removed and lock from/to |
| D6 | Pass | 2001×2000 words: comparison skipped, matcher not called; bad `limit`/`before` refused |
| D7 | Pass | workspace board at the workspace route; 404 at a project route |
| D8 | Pass | headless Chrome: four pages; 50 entries, then 53 after "Older versions"; withdrawn picture placeholder, no image; compare on each page; records unchanged (`d8_browser.json`) |

**Runs, all kept:** `dev1` 56/56, but by mistake it also re-ran the 40 tests of `test_f4c3.Links`, which `Base` inherited (corrected); `dev2` 16/16;
`dev3` browser 1/1; `final` 12/13 files passed (failure above); `final2` 3/3 files passed. Resource readings (every 2 s): pressure normal, thermal 0, no
problem reading in `final` (211 readings) or `final2` (23 readings); swap stayed at 402 MiB, as it was before the runs.

**Limits:** synthetic data only. The view is functional and plain: lists, `pre` text and selects. No restore (D.2), no conversation references
(D.3). Brand versions from before any recorded step cannot show when they were made (nothing is invented). Picture placeholders are text; no
thumbnails are served from versions routes, including for pictures that are still available.

**Usability observations for W4-D (not acted on):** differences are shown as raw path lines (e.g. `colours.only: [[],[]]` for no colour change);
the Versions and History buttons on directions and boards overlap in purpose; addresses are shown verbatim; nothing links a difference to the item
on the page.

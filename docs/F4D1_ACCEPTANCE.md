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

## Results
_Not yet run._

# W4-A Unified creative workspace — acceptance

**Baseline** `7b5acc6` (W3-C accepted for its verified engineering scope, founder session 34). The audit, scope and criteria
below were committed **before** any W4-A code. They are not to be changed after results are seen.

## Audit (session 34; code read against VIDEO_REQUIREMENTS D1–D8, CP1–CP10)
What exists and works: independent workspaces (W1.5), Creative Partner conversations + manual bridge (W1e/W1f), directions
(W1c), plans with treatment/script/storyboard/shots/schedule (W1d), references and analysis (W1b), Production Office state
of play, delegations and tasks (W2-A/B), Editing Studio on Resolve (W3-B) and targeted editing assistance (W3-C). Each is
verified in its own milestone. The fragmentation is between them:

| # | Finding (observed in code) | Effect on the founder |
|---|---|---|
| G1 | Sidebar links (`ROUTE_OF`, app.js) carry no project. Every project-scoped page (`contextFor`, `partnerPage`) falls back to the workspace's **first** project when the URL names none. | Choose project B in the Partner, click *Production office* or *Editing studio*: the page shows project A. Context is lost on every module switch. |
| G2 | No single resumable view of a project. The project record page shows brief + project direction text only. Progress is split across the Partner's 5-row panel, the Office's state table, the Studio and the assistance panel. | To resume, the founder must visit four pages and reconcile them mentally. |
| G3 | The Office state of play reports *editing* as "no record type in the app yet (production is not built)". Since W3-B/W3-C that is false: bindings, ops, verified renders and editing proposals exist. Editing decisions (proposals awaiting review, approved but not executed, unacknowledged `verification_failed`, ops needing reconciliation) are absent from *pending decisions* and from the Partner's state-of-play context. | Editing work that waits for the founder is invisible outside the Studio; the Partner's context is wrong about editing. |
| G4 | The Partner shows only a *count* of pending decisions. The Office's `refLink` has no target for editing items and none for tasks. | No direct path from "something waits for you" to where it is decided. |
| G5 | Relationships are stored but not shown together: plan → pinned brief/direction versions; office task → studio ops/renders (`edit_ops.task_id`); conversation → editing request → proposal → op. | Traceability exists only in the database. |
| G6 | The planned deliverables ("Final video export") say "not produced" while the Studio may hold verified renders. | An honest relationship is not shown. (W4-A does **not** auto-accept a render as the planned deliverable; that would be a founder decision.) |

## Scope (NOW) — smallest useful integration
A read-only composition over existing records, plus navigation that keeps the project. **No schema change, no new record
type, no new workflow, no wizard, no bridge or Resolve contact, no model call, $0.**
1. **Active project per workspace** (G1): the project a page shows becomes the workspace's active project; sidebar links to
   project-scoped modules carry it; persisted through the existing remembered route (no new table).
2. **Project overview** `#/overview` + `GET /api/brands/{b}/projects/{p}/overview` (G2, G5, G6): progress, pending decisions
   with deep links, blockers/missing information, editing state, conversations, relationships and available entry points.
3. **Editing in the state of play** (G3): derived from studio and assistance records; included in pending decisions and in
   the Partner's ≤ 2 KiB context.
4. **Linked decisions** (G4): Partner panel lists pending decisions with links; Office links editing and task items; Studio,
   Office and Partner link to the overview.

Out of scope: W4-B/C/D, W2-C, autonomous AI, runtime evaluation, still preview, bridge changes, live Resolve, accepting
renders as planned deliverables, a project-level editor of any record.

## Criteria (fixture/FAKE Resolve; prove CW logic only)
| ID | Criterion (pass condition) |
|----|----------------------------|
| U1 | **Shared project context.** After a page shows project P of workspace W, every sidebar link to a project-scoped module (partner, references, consultation, plan, office, editing, overview) names `brand=W&project=P`, and following it shows P. After a reload of the app, the remembered project is still P. Switching to workspace W2 never carries P (W2's own remembered project or its first). A URL naming a project of another workspace is not shown (falls back), as before. |
| U2 | **Overview content.** For a project with brief, approved direction, draft plan, an office task with a studio render, a bound timeline and an editing proposal awaiting review, the overview returns and renders: every state-of-play item; every pending decision, each with a link to the page where it is decided; missing information; the editing summary (timeline, revision, verified renders, reconciliation blockers); the project's conversations; and the relationships of U4. Values equal the source records (asserted against the existing endpoints). |
| U3 | **Editing in the state of play.** No binding → the `editing` item and `pending` are unchanged from W2-A (A6 fixture stays exact). With records: the `editing` item states/detail reflect the binding, timeline, executed ops, verified renders and reconciliation; `pending` gains one entry per editing proposal `proposed`, `approved` (not executed) and unacknowledged `verification_failed`; `missing` gains one entry per op needing reconciliation. The Partner's compact context includes them and stays ≤ 2048 bytes. |
| U4 | **Traceability.** The overview lists: plan → pinned brief version and direction id/number; each office task → its studio ops and renders; each editing request → its conversation (if any) → its proposals → executed op. Every id shown exists in its source table for this project; nothing from another project or workspace appears. |
| U5 | **Flexible entry.** An empty project's overview shows entry points to conversation, brief, references, consultation, plan, office and studio, none marked required and no ordering enforced; no item is reported as a blocker merely because an earlier "stage" is missing. |
| U6 | **Authority and isolation.** The overview is GET-only (POST/PUT/DELETE → 404/405) and renders no approve, reject, lock, execute or acknowledge control: decisions link to the existing controls. Reading the overview changes no record (database content hash equal before/after 3 reads). Another workspace's project, or a project id under the wrong brand → 404. |
| U7 | **Handoffs.** Partner state panel: each pending decision is a link and an *Open project overview* link exists. Office pending list: editing proposals link to the studio, tasks to the task. Studio and Office headers link to the overview for the same project. |
| U8 | **Resources.** One overview request per render; no timer or polling added (A10-style source guard); every overview query bounded (LIMIT or per-project key). |
| U9 | **Browser journey** (headless Chrome, FAKE Resolve): Partner on project B → sidebar Office shows B → sidebar Studio shows B → overview shows B's pending editing proposal → its link opens the Studio for B. Real clicks. |
| U10 | **Regression.** Full suite passes in one run; failed runs kept; every change to an existing test disclosed. |

## Results (session 34; FAKE Resolve; fixture-tested logic only)
Built: `cw/overview.py` (composition, bounded per-project queries), `GET /api/brands/{b}/projects/{p}/overview`,
`Office._editing_state` (state of play), `cw/web/overview.js`, project context in `app.js` (`pickProject`, `noteProject`,
`navHref`, `refHref`), links in `office.js` and `studio.js`. No schema change, no dependency, no model call, $0.

| ID | Result | Evidence |
|----|--------|----------|
| U1 | Pass | `test_w4a_browser` steps 2, 4, 5 (sidebar links, reload, workspace B never carries A's project) |
| U2 | Pass | `test_u2_u3_u4_overview_composes_records` (state equals `office/state`; editing equals the studio's records) |
| U3 | Pass | same test + `test_u3_unbound_project_unchanged`, `test_u3_reconciliation_is_a_blocker`; W2-A A6 unchanged and passing |
| U4 | Pass | same test (plan pins, task → render op, request → conversation → proposal → op; ids checked against their tables) |
| U5 | Pass | `test_u5_empty_project_entry_points` |
| U6 | Pass | `test_u6_read_only_and_isolated` (DB content hash equal over 3 reads; POST/PUT/DELETE refused; cross-workspace 404) |
| U7 | Pass | `test_w4a_browser` steps 1–3 (Partner and Office pending links to the studio; Studio and Office overview links) |
| U8 | Pass | `test_u6_u8_source_guards` (no timer; one `api(` call; every query bounded) |
| U9 | Pass | `test_w4a_browser` (real clicks; screenshots `evidence/w4a/screenshots/`) |
| U10 | Pass | full regression **316/316** in one run (`evidence/w4a/test_run_1.txt`) |

**Failed attempts kept** (`evidence/w4a/`): `test_w4a_run_1` (2 test-design errors: an approval was attempted while an
unacknowledged `verification_failed` blocked it, which is W3-C's correct gate; the reconciliation test left the bridge in its
reconciliation lock for the next test, now reconciled in cleanup); `test_w4a_run_2` (test opened the DB at the wrong path);
`test_w4a_browser_run_1` (harness race: the link was read before the asynchronous workspace switch had re-rendered).

**Disclosed changes to existing behaviour** (no existing test was changed):
- Project-scoped pages without a project in the URL now show the workspace's active project; before, the first project.
- The `editing` state-of-play detail for an unbound project now reads "no Resolve timeline registered in the Editing studio"
  (was the false "no record type in the app yet"); its states stay `[]`. `editing` left `NOT_TRACKED` (`tracked_in_app`).
- Office pending decisions for tasks now link to the task (`#/office?…&task=`), and editing items appear there.

**Limitations.** The active project survives a restart only through the remembered route: if the last page shown in a workspace
named no project (e.g. *Brand knowledge*), the first project is shown after restart. The planned "Final video export" label is
unchanged ("not produced"); the overview shows the verified renders beside it and says none is accepted unless the founder
decides so. Footage capture, sound, colour and graphics still have no records. Builder-verified only; Q1 remains unpassed.

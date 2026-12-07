# W2-B acceptance: specialist coordination and production handoffs (deterministic)

Fixed **before any W2-B code change** (session 26, 2026-12-07). Baseline: `c10dd13` (W2-A accepted for its tested
engineering scope). Results go below. The criteria are not changed after results are seen.

## Standing facts this milestone must not misrepresent
- Q1 (creative quality) is **not passed**. Accepted engineering ≠ accepted creative intelligence. No W2-B criterion accepts
  AI output as creative work.
- A role is a **coordination label**. It runs nothing. Specialist help happens only when the founder prepares a manual-bridge
  request (or hands a work package to a human collaborator) and imports/records the result. Nothing is sent anywhere by W2-B.
- $0, no paid API, no new live inference, no runtime comparison, no prompt cycle, no new dependency, no schema change unless
  unavoidable (planned: none; schema stays v8). No W2-C, W3 or W4.

## Scope (NOW)
A. Delegation interfaces in the Production office: revise (holder, mode, operations, approval, task, deliverables), a
   narrow-scope editor (items and fields of the project's plan, treatment fields), effective precedence per responsibility,
   readable revision history (what changed per version), reclaim and end.
B. A deterministic **specialist work package** per production task, built from stored records only.
C. Coordination by responsibility: available / blocked / in progress / review-ready / approved, upstream records and
   revisions relied upon, founder-requested changes, refreshed handoffs, explicit review.
D. Integrity: delegation reactivation, material input change after handoff, refreshed-handoff click-through, socket warnings.
E. All of it inside the existing Production office page. No unrelated redesign.

## Design fixed now (simplest option that meets the brief)
- **Authority continuity (D1).** A request prepared under a delegation stores, in its immutable snapshot, the id of the last
  `delegation_revisions` row that could affect this responsibility for this project (records of this project or the whole
  workspace, any status). At import and accept, a later such row means the authority was interrupted (an override was
  created, revised, reclaimed or ended — even if the original record is effective again) and the reply is invalid / accept
  is 409. Snapshots without the field (prepared before W2-B) fall back to the request's `created_at`, compared with the
  revision times. Already accepted proposals and approved tasks are historical records and are never re-evaluated.
- **Input identity at handoff (D2).** A handoff records, per required input, its identity now: brief version; approved
  direction id + revision; plan id + revision + a SHA-256 of each plan section; reference job id; upstream task version;
  information value. Approval compares with the current identities. **Material** = brief version, direction, reference
  measurement, upstream task or information value changed, or a plan section **relevant to the task's responsibility**
  changed (fixed map below). An irrelevant plan section change is shown, not blocking. A handoff without the record
  (made before W2-B) counts as unknown and needs a refreshed handoff. A refreshed handoff records current identities;
  both handoffs stay in the event history.
- **Relevance map** (plan sections a responsibility relies on; also what its work package includes):
  brief, creative_direction, references, final_approval → treatment; treatment → treatment; script → treatment, scenes;
  storyboard → scenes, cards; shot_list → scenes, cards, shots; schedule → shots, tasks; footage_capture → shots, tasks;
  b_roll_selection → scenes, shots; editing → scenes, cards, shots; sound → scenes; colour → treatment, shots;
  graphics → scenes, cards. Brand fields per responsibility are fixed the same way (e.g. colour → palette; graphics →
  palette, typography; script → tone of voice, audience).
- **Work package** (`GET …/office/tasks/{id}/package`): JSON with project and brand (relevant fields only), task and
  responsibility, current holder, founder instructions (delegation task text, task description, every change request note
  in order, provided information), applicable decisions (approved direction; approved/locked brand decisions), inputs with
  status and identity, upstream approved deliverables with the exact revisions relied upon, missing information, permitted
  operations and scope, expected deliverables, approval requirement, and a capability label. Plan items only from relevant
  sections, locked flags shown. Hard limit **12 KiB** (UTF-8 JSON); over it, lists are cut deterministically and every cut
  is named in `omitted`. Same DB → byte-identical package. No other project's or workspace's records.
- **Bridge integration.** A bridge request may name `office_task_id` (plan responsibilities only). It works under the
  task's **effective** delegation (all W2-A rules unchanged) and adds the work package as an `assignment` section of
  CONTEXT DATA (untrusted data). Its hash makes the request stale when the task or its inputs change. A request without
  `office_task_id` is byte-identical to before. For responsibilities without plan items, the package is a text download
  for a collaborator or manual use; results come back as a handoff naming records.
- **Coordination view** (`GET …/office/coordination`): per responsibility, the effective holder (project / workspace /
  default, with an overridden workspace record named) and its tasks in the groups available, blocked (with reasons), in
  progress, review-ready, changes requested, approved, cancelled; and per handed-off task what changed since the handoff.

## Criteria (pass = every check holds)
| # | Criterion | Pass check |
|---|-----------|------------|
| B1 | Delegation revision in the browser | A real click-through revises an active delegation's holder (role → another role and → a named collaborator), mode, operations and approval through the page, with no JSON typed. The stored record and a new history version match. A revision from a stale page (version changed elsewhere) shows the 409 message and changes nothing. Reclaim and End work from the page. |
| B2 | Narrow scope editor | In the browser the founder picks plan items and fields (and treatment fields) from the project's plan; the stored scope equals the selection. Server refuses (400/409, nothing stored): an item id not in this project's plan, a field not of that section, a currently locked item, add/remove with a scope, an item scope on a workspace-wide record. A request under the scoped delegation refuses an op outside it (W2-A A5 still holds). |
| B3 | Effective precedence shown | For each responsibility the page and API show the effective holder and level (project / workspace / default). An overridden workspace record is shown as overridden. API and page agree for: no record, workspace only, project overrides workspace (retained and narrower), project record ended (workspace effective again). |
| B4 | Revision history | History shows every version with action, time and the fields changed from the previous version (computed from immutable snapshots). History rows still cannot be updated or deleted. |
| B5 | Authority continuity (D1) | Request prepared under workspace record W; a project override is created and then ended (W effective again, unchanged version): import stores the reply invalid with the reason, and accept of a proposal imported before the override is 409. Without any interruption, W2-A behaviour is unchanged (import valid, accept 200). Accepted proposals are not re-evaluated. Contract documented below. |
| B6 | Specialist context relevance | For fixed fixtures, each package holds exactly the pre-written relevant sections: a script task holds scenes and treatment but no shots/tasks/cards; a colour task holds the palette and treatment, no scenes; an editing task holds upstream approved deliverables with revisions. Founder instructions include delegation task text, description and every change-request note. Missing information is listed. |
| B7 | Isolation and size | Packages and coordination contain no name or id of another workspace or project; cross-workspace/project ids on every new route give 404 (W1.5 W7 sweep extended). A package from an oversized fixture stays ≤ 12 KiB with every cut named in `omitted`; same DB → byte-identical. |
| B8 | Manual bridge integration | A request naming `office_task_id` uses the effective delegation, includes the `assignment` section, and is refused (nothing stored) for a founder-held or non-plan responsibility or a closed task. Editing the task or providing information afterwards makes it stale (import invalid). Requests without it are byte-identical to before (W1e/W2-A package tests unchanged). |
| B9 | No hidden inference | With the fixture runtime log, no W2-B route (package, coordination, delegation revise, bridge request preparation, handoff, review) causes a model request. Every page works with no runtime authorised. |
| B10 | Input integrity (D2) | After handoff, a material change (brief version, approved direction, relevant plan section, information value, reference measurement) makes approval 409 naming the changed input, nothing changes; an irrelevant plan section change does not block and is shown. A refreshed handoff then allows approval; both handoffs are in the history. A legacy handoff without input identities needs a refresh. |
| B11 | Refreshed handoff click-through (D3) | Real browser: hand off → change a deliverable and an input → the card shows "changed since handoff" and Approve is refused with the reason → record a refreshed handoff → Approve succeeds. |
| B12 | Founder review and rejection | Request changes needs a note, is recorded, appears in the next package and the card; restart → hand off again → approve. Nothing moves without a founder call; a role-held task cannot be completed directly; reload/restart changes no status. |
| B13 | Coordination view | Fixture project gives the pre-written groups per responsibility (available, blocked with reasons, in progress, review-ready, changes requested, approved), and downstream tasks list the upstream records and revisions they rely on. Page and API agree. |
| B14 | Persistence and concurrency | Delegations, tasks, handoff identities and packages read back identically after restart. Two concurrent revisions or actions at the same version: exactly one succeeds, the other is 409. |
| B15 | Flexible workflows | Works with no specialist (founder holds everything), with one specialist only, with several, with tasks created in any order, for a project with no brief/direction/plan, and for a narrow task alone. No new mandatory step anywhere. |
| B16 | Honest labelling | Page, package and package text label roles as coordination labels that run nothing, and fixtures as not AI. No hard-coded cards: everything shown comes from stored records. |
| B17 | Socket warnings (D4) | The recorded `ResourceWarning: unclosed socket` lines are traced to their source. Those caused by the app or test lifecycle are fixed; a full run shows none of them, or the remaining ones are documented with their cause. |
| B18 | End-to-end demonstration | One fictional project, driven through the page by real clicks: several responsibilities delegated (one revised, one narrowed), dependent tasks, a work package viewed, a bridge request prepared from a task and a **fixture** reply (labelled not AI) imported and accepted per change, handoff, change request, refreshed handoff, approval, downstream task unblocked. Screenshots in `evidence/w2b/screenshots/`. |
| B19 | Complete regression | All suites pass in one full run, saved to `evidence/w2b/test_run.txt`. Any changed earlier test is disclosed with its reason. |

## Results
Builder-run, 2026-12-07. Engineering acceptance only: Q1 remains unpassed; nothing here accepts AI output as creative work.
No schema change (v8). No dependency, spend, runtime change or model call.

**Full regression: 217/217 passed** in one run (`evidence/w2b/test_run.txt`, 269.6 s, **0 socket warnings**). The first full
run is kept: `evidence/w2b/test_run_1.txt` (216/217; one W1f-C browser timing race, analysed below). W2-B adds 9 server tests
(`tests/test_w2b.py`) and 1 end-to-end click-through (`tests/test_w2b_browser.py`).

| # | Result | Evidence |
|---|--------|----------|
| B1 | Pass | Browser: shot list revised role → role (add untick) → named collaborator, shared, deliverable review; stored record and history v2/v3 match; a stale page revision shows the 409 and changes nothing (`w2b_03`). Reclaim/End remain on the page (W2-A browser test). |
| B2 | Pass | Browser: scope editor, scene 1 locked and disabled, scene 2 · voiceover stored exactly (`w2b_02`). Server `test_b2_scope_validation`: locked item 409, unknown item / wrong field / add with scope / item scope on workspace record / project without plan 400, nothing stored; A5 still refuses an op outside the scope. |
| B3 | Pass | `test_b3_precedence_and_b4_history` (none, workspace, project retained, project narrower, project ended); browser: page `data-level` per responsibility equals the API; "Overrides the workspace record" shown (`w2b_04`). |
| B4 | Pass | History `changes` per version from immutable snapshots; page lists "changed: holder, operations"; revision rows still cannot be updated. |
| B5 | Pass | `test_b5_authority_continuity`: override created then ended → import invalid ("changed after this request was prepared") and accept 409 with the plan unchanged; a record of another project does not interrupt; accepted proposals stay accepted; pre-W2-B snapshots use the request time. |
| B6 | Pass | `test_b6_relevance_and_b16_labels`: script → treatment+scenes, tone/audience, no palette; colour → treatment+shots, palette, no tone, direction present, missing "Monitor calibration"; editing → upstream plan with the exact approved revision, and drift shown after a later edit; change-request notes included. |
| B7 | Pass | `test_b7_isolation_and_size`: 60 long scenes + 60 shots → ≤ 12 KiB, cuts named in `omitted`, byte-identical repeat, no other workspace/project name or id; cross-scope routes 404. W7 sweep 106 requests, 0 non-404 (`evidence/w2b/w7_route_sweep.json`). |
| B8 | Pass | `test_b8_bridge_and_b9_no_inference`: request with `office_task_id` uses the effective delegation and carries `assignment` + the ASSIGNMENT rule; refused (nothing stored) for a non-plan, founder-held, cancelled or unknown task; requests without it carry neither (W1e/W2-A package tests unchanged); starting the task keeps a request valid, changing provided information makes it stale (import 409). Browser: request prepared from the task, fixture reply imported and accepted per change (`w2b_06`). |
| B9 | Pass | Fixture runtime request log unchanged across every W2-B route, preparation, import and actions. |
| B10 | Pass | `test_b10_input_integrity`: irrelevant schedule edit shown "not relied on", approval allowed; plan scenes, brief version, information value and a new approved direction each refuse approval (409 naming the input) until a refreshed handoff; all 6 handoffs kept; a legacy handoff without input identities needs a refresh. |
| B11 | Pass | Browser: after handoff, plan edit + information change → card lists 1 deliverable and 2 material inputs, Approve disabled, API approve 409 naming "Narrator", work view flags "changed since handoff" (`w2b_07`); refreshed handoff through the page → Approve → approved; 3 handoffs in history. |
| B12 | Pass | Note required (400); change request recorded, shown in the next package and the card; restart → handoff → approve; role-held task cannot be completed (409); reload keeps every status (browser). |
| B13 | Pass | `test_b12_b13_b15…`: pre-written groups per responsibility (in progress, blocked with reasons, review-ready, changes requested, approved), downstream available after upstream approval with the exact plan revision relied on; browser groups agree (`w2b_08`). |
| B14 | Pass | `test_b14_restart_and_concurrency`: office, coordination, task, package and delegation identical after restart; concurrent revisions and concurrent actions at one version → [200, 409]. |
| B15 | Pass | Bare project with no brief/plan/specialist: task, package, complete; one specialist only and several specialists (browser); tasks in any order. No new required step. |
| B16 | Pass | Package `capability` ("No AI was involved … runs nothing"), text download header, holder `runs_nothing`, page labels "runs nothing", fixture declared "Test fixture (not AI)". Every list on the page is read from stored records. |
| B17 | Pass | Traced with tracemalloc: (1) the test stub provider (`tests/test_w1f_b.py` `Stub.stop`) called `shutdown()` without `server_close()`, leaving listening sockets — **test lifecycle**, fixed; (2) the runtime adapter did not close a `urllib` `HTTPError` (it holds the response socket) — **application**, fixed in `cw/runtime.py`. Full run: 0 socket warnings. Not sockets and not in B17's scope, still present and recorded: 42 "unclosed database" and 8 "unclosed file" warnings (earlier tests' sqlite handles; subprocess pipes in `cw/analysis.py` / experiment 005). |
| B18 | Pass | `test_w2b_browser` one fictional project, all by clicks: script (narrow), shot list (revised twice), editing (person), colour (workspace + override); three dependent tasks; package viewed; bridge request from the task; fixture reply accepted; handoff, change request, refreshed handoff, approval; downstream unblocked. Screenshots `evidence/w2b/screenshots/w2b_01`–`w2b_08`. |
| B19 | Pass | 217/217 in one run. |

**Authority contract (D1).** Current authority is the effective record now. A request is valid only while the authority
it was prepared under is **continuous**: same record, same version, still effective, and no delegation revision for that
responsibility in this project or the workspace since preparation. An interruption is never healed for older requests,
even if the original record becomes effective again; the founder prepares a new request. Historical approvals (accepted
proposals, approved tasks, the holder named in each handoff) are records of what was true then and are never re-evaluated.

**Disclosed changes to earlier tests** (behaviour changed on purpose, not a relaxed check):
- `test_w2a_closeout` R1 (c): accept after the override ended was 200; now 409 (D1, the residual limitation W2-B was asked to close).
- `test_w2a_closeout` R4: an information value changed after the handoff (Studio 2 → Studio 3) now needs a refreshed handoff before approval (D2).
- `test_w1f_b` `Stub.stop`: adds `server_close()` (B17).
- `test_w1f_c_browser` `open_project_conv`: waits for the new conversation. The old wait could be met by the previous test's
  conversation, so the next click hit a replaced element (the one error in `test_run_1.txt`; a pre-existing timing race,
  not a product defect).

**Limitations:** builder-verified only. Material change is identity-based (versions, revisions, per-section hashes), not a
judgement of meaning: any wording change in a relied-on plan section counts. The relevance map is fixed and judgement-free;
it may include or omit context a human would choose differently. Upstream drift (a plan moving after an upstream approval)
is shown, not blocking; the downstream task's own plan input is what blocks. The bridge integration covers plan
responsibilities only; other responsibilities get a text package for a person and report back through a handoff. The
integrated conversation path does not take `office_task_id`. W2-A screenshots and other suite-regenerated evidence were
restored from git.

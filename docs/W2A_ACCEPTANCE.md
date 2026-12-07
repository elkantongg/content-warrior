# W2-A acceptance: Production Office foundations (deterministic)

Fixed **before any W2-A code change** (session 24, 2026-12-07). Baseline: `312fc36` (the verified runtime-decision
successor of `f4e471f`). Founder brief: bounded roadmap amendment. Production infrastructure may progress independently of
runtime quality acceptance. **Autonomous AI execution stays unauthorised.** Results go below. The criteria are not changed
after results are seen.

## Standing facts this milestone must not misrepresent
- W1f's creative-quality gate (Q1) is **not passed**. Groq GPT-OSS 120B (low reasoning) stays the experimental integrated
  runtime (fictional data only). The manual bridge is the path for quality-critical help. Gemini unpaid is fictional-only
  and not adopted. Nothing in W2-A calls a model.
- **Accepted engineering capabilities ≠ accepted creative intelligence.** Authority checks, isolation, persistence and
  validators are verified engineering. No AI output is accepted as creative work by any W2-A criterion.

## Scope (NOW) and non-scope
NOW: (A) delegation records, (B) a deterministic state of play, (C) production task records with dependencies, inputs,
deliverable references, handoffs and founder review, (D) one Production office page wired into the existing navigation,
plus a state-of-play view for the Creative Partner, (E) the SR schedule-date grounding defect.
Not in W2-A: any model call made by the app on its own, simulated agents or specialist conversations, invented progress,
W3 editing, W4, new dependencies, paid APIs, new runtimes, runtime comparisons, changes to recorded evaluation evidence.

## Design fixed now (the simplest option that meets the brief)
- **Schema v8, additive only.** New tables: `delegations` (+ append-only `delegation_revisions`), `office_tasks` (+ append-only
  `office_task_events`). No existing table or row changes. Every row carries `brand_id`; project rows use the composite
  `(project_id, brand_id)` foreign key, as every scoped table does today.
- **Responsibilities** are a fixed catalogue: `brief`, `creative_direction`, `treatment`, `script`, `storyboard`,
  `shot_list`, `schedule`, `references`, `footage_capture`, `b_roll_selection`, `editing`, `sound`, `colour`, `graphics`,
  `final_approval`. Five map to plan sections (`treatment`→treatment, `script`→scenes, `storyboard`→cards,
  `shot_list`→shots, `schedule`→tasks). `final_approval` can only be retained by the founder (D8).
- **Roles** are the spec §9 functional responsibilities (content strategy, creative direction, research, copywriting and
  scripting, production planning, cinematography guidance, footage analysis, video editing, motion graphics, audio and sound
  design, colour treatment, quality review). A role is a coordination label. It runs nothing.
- **A delegation record** holds: responsibility, task text, mode (`retained` / `shared` / `delegated`), assignee
  (`founder`, a `role`, or a named human `collaborator`), permitted operations (subset of `add`/`update`/`remove`, plan
  responsibilities only), an optional narrow scope (same shape as the W1f-C confirmed scope), inputs, expected
  deliverables, approval requirement (`each_change`, or `deliverable` for human collaborators only), status (`active` /
  `ended`), version, and an immutable revision history. Only founder actions create or change it (`source = 'founder'`).
  One active record per responsibility per project (or per workspace when it has no project). No record = retained by the
  founder.
- **Authority reuse.** A proposal request (manual bridge or conversation) may name a delegation. The delegation can only
  **narrow** what the existing checks already allow: the request's task sections must be inside the delegation, its ops must
  use permitted operations, and a delegation scope must be confirmed as the request scope. Task scope, item locks, the
  confirmed narrow scope, rejected-op memory, stale checks and per-change founder acceptance all run unchanged. A
  delegation snapshot is stored in the immutable request. If the delegation was revised, reclaimed or ended since, accept is
  refused.
- **Production tasks** (`ot_…`, project-scoped) hold responsibility, title, description, dependencies (tasks of the same
  project, acyclic), required inputs (`brief`, `direction`, `plan`, `asset`, `task`, or founder-supplied `info`), expected
  deliverables, and on handoff the deliverable references (existing records of the same project only). The assignee is read
  from the current delegation, never copied. Every status change is a founder action recorded as an event:
  `open → in_progress → handed_off → approved | changes_requested`, `cancelled`. A founder-retained task may be
  `completed` directly. These are coordination records, distinct from the plan's schedule tasks (the shoot calendar), and do
  not copy them.
- **State of play** is a pure function over stored records (brief, directions, plans, plan items, proposals, rejected ops,
  references, delegations, tasks). Vocabulary: available, missing, proposed, approved, locked, delegated, rejected,
  superseded. It lists pending founder decisions and missing information. It never calls a model and never guesses.
- **Schedule dates (E).** A task date in an AI proposal that is in neither the founder's request nor the brief is stored
  as `suggested_date`, never as `date`. Only a founder action (Use this date, which saves the plan) moves it into `date`.
  A founder save cannot invent or change a `suggested_date`, only clear it. Past dates stay refused.

## Criteria (pass = every check holds)
| # | Criterion | Pass check |
|---|-----------|------------|
| A1 | Workspace and project isolation | Every new route checks `(brand_id, project_id)` before the body is read. Ids of delegations, tasks, inputs, dependencies or deliverable refs from another workspace or project get 404 and nothing changes. State of play and the partner's state section hold no other workspace's or project's names or ids. |
| A2 | Persistent delegation and provenance | Create, revise, reclaim and end are stored with an immutable revision history (version, action, snapshot, time). Revisions and events cannot be updated or deleted (triggers). `source` is always founder. Optimistic concurrency: a stale version gets 409. |
| A3 | Authority enforcement | A request that names a delegation is refused (no request row) when its task widens the delegation, when the delegation is ended or not a role delegation, or when the delegation has a scope and the request does not confirm it within that scope. At import, an op using a non-permitted operation or a section outside the delegation makes the reply invalid. `final_approval` cannot be delegated or shared. `each_change` is enforced for role assignees. |
| A4 | Lock and rejection protection | With a delegation, ops on locked items and replays of rejected ops are still refused, exactly as without one. Revising or reclaiming the delegation after import makes accept fail with 409. Nothing is applied without the founder's accept call. |
| A5 | Narrow and compound boundaries | A delegation narrowed to one scene's `duration_s` refuses an update to another field or scene. A compound reply (ops in two sections, or an add plus an update) is refused as a whole when any op breaks the delegation, and every violation is listed. |
| A6 | Deterministic state of play | Fixed fixture DB states give exactly the pre-written expected states: empty project (all missing), brief only, draft direction (proposed), approved direction (approved, locked), superseded direction counted, draft plan with locked and AI-origin items, approved plan (approved, locked), open and rejected proposals, a delegated responsibility, tasks blocked / awaiting review, a suggested date pending. Same DB → byte-identical output. |
| A7 | Task dependencies and handoffs | Dependencies must be tasks of the same project, without cycles. Start is refused while a dependency is not approved or a required input is missing. Handoff needs at least one deliverable reference to an existing record of this project. An approved upstream task makes the downstream input available. |
| A8 | Explicit founder approval | No task reaches `approved` without a founder review call (or `complete` on a founder-retained task). A non-founder task cannot be completed directly. No status changes on read, reload, restart or time passing. |
| A9 | Reload and restart persistence | Delegations, revisions, tasks and events read back identically after a server restart. A v7 database migrates to v8 with every existing row unchanged (row counts and content hashes of every pre-existing table equal). |
| A10 | Creative Partner compatibility | Project conversations carry a compact state-of-play section (≤ 2 KiB) in the discussion context. All W1f/W1f-B/C/D/E tests pass unchanged or with a disclosed reason. Proposal packages without a delegation are byte-identical to before. |
| A11 | No mandatory sequence | A task, a delegation and the state of play work for a project with nothing else (no brief, direction or plan), for a project that starts from a founder-supplied script, and for a narrow specialist task alone. No new step is required anywhere. |
| A12 | Schedule-date grounding | An AI task date not found in the request or brief is stored as `suggested_date` with `date` unchanged, labelled "suggested · not approved" in the plan and review. A grounded date is stored as `date`. Past dates are refused. A founder save cannot add or change a `suggested_date`. The W1f-D eval harness gets an added check for this rule; historical results and Q1 records are not edited. |
| A13 | No automatic external inference | With a fixture runtime counting requests, no W2-A route causes a model request. Office pages and the state of play work with no runtime authorised. |
| A14 | Honest interface | The Production office page shows only persisted records (no hard-coded cards). Roles are labelled as coordination records with no execution. Screenshots from a real run in `evidence/w2a/screenshots/`. |
| A15 | Complete regression | All suites (W1a … W1f-E plus W2-A server and browser tests) pass in one full run, saved to `evidence/w2a/test_run.txt`. Any changed earlier test is disclosed with its reason. |

## Results
Builder-run, 2026-12-07. Engineering acceptance only: this says nothing about creative quality (Q1 remains unpassed).

**Full regression: 198/198 passed** in one run (`evidence/w2a/test_run.txt`, 255.6 s). W2-A adds 15 server tests and
3 click-through tests (`tests/test_w2a.py`, `tests/test_w2a_browser.py`).

| # | Result | Evidence |
|---|--------|----------|
| A1 | Pass | `test_a1_isolation`; W1.5 W7 route sweep now also covers the 13 new scoped routes (101 requests, 0 non-404). |
| A2 | Pass | `test_a2_delegation_history` (revision history, triggers, 409 on stale version). |
| A3 | Pass | `test_a3_authority`, `test_a10_conversation_propose_with_delegation` (refused before any row is stored). |
| A4 | Pass | `test_a4_locks_and_rejections`. |
| A5 | Pass | `test_a5_narrow_and_compound` (every violation listed; compound refused whole). |
| A6 | Pass | `test_a6_fixture_states` (pre-written expectations; byte-identical repeat); `evidence/w2a/state_of_play_example.json`. |
| A7 | Pass | `test_a7_a8_tasks` (same-project deps, no cycles, start gated, handoff needs a real record). |
| A8 | Pass | `test_a7_a8_tasks`; browser `test_a_office_workflow`. |
| A9 | Pass | `test_a9_restart`; `test_a9_v7_to_v8_migration` against a 312fc36 database (`evidence/w2a/migration_v7_v8.json`). |
| A10 | Pass | `test_a10_state_in_partner_context` (≤ 2 KiB); packages without a delegation byte-identical; all W1f suites pass. |
| A11 | Pass | `test_a11_no_mandatory_sequence`. |
| A12 | Pass | `test_a12_schedule_dates`; browser `test_b_suggested_date_decision`; eval harness check A12 added. Historical runs and Q1 records not edited. |
| A13 | Pass | `test_a13_no_model_requests` (fixture runtime log unchanged by every W2-A route). |
| A14 | Pass | `test_a14_capability`; screenshots `evidence/w2a/screenshots/w2a_01`–`w2a_06`. |
| A15 | Pass | 198/198, one run. |

**Disclosed changes to earlier tests** (reason: new capability or schema, not a relaxed check):
- `test_w1a` a09: capability list includes Production office.
- `test_w1e`, `test_w1_5` migration: `user_version` 8 and the four new tables.
- `test_w1_5` W7: seeds one delegation and one office task in workspace A so the sweep covers the new routes.
- `tests/eval_w1f_d.py`: added check A12 (new rule; earlier results not re-scored).

**Defect found during the run and fixed:** the partner page's state panel swallowed the app's stale-navigation signal, so
a superseded render could repaint over a newer page (surfaced by `test_w1b_browser` B15). It now rethrows; W1b passes.

**Limitations:** builder-verified only, awaiting independent review. No delegation scope editor in the page (API only).
Roles are coordination labels and run nothing. Office tasks are not the plan's shoot schedule. Suite-regenerated
screenshots of earlier milestones were restored from git, not replaced.

## Independent review closeout — criteria (fixed before correction, session 25)
Baseline `4626e3b`. The founder conditionally accepted W2-A. An independent source review raised possible authority and
coordination integrity gaps. Each one is reproduced by a targeted test **before** it is corrected. A finding that cannot be
reproduced is documented, and its diagnostic test is kept. A1–A15 above are not weakened, and historical evidence is not rewritten.
No inference, spend, dependency or runtime change.

| # | Criterion | Pass means |
|---|-----------|------------|
| R1 | Effective delegation precedence | The effective holder of a responsibility for a project is that project's active record if it has one, otherwise the workspace's active record, otherwise the founder. A request may name only the **effective** delegation. A workspace delegation inherited by a project works. A workspace delegation overridden by a project record (retained, or a narrower delegation) is refused at request preparation, with nothing stored, on both the manual-bridge and the conversation paths. If the effective delegation changes after preparation (a project record is created, revised, reclaimed or ended), import stores the reply as invalid and accept fails with 409. Locks, rejected-op memory, confirmed scope and per-op founder accept are unchanged. |
| R2 | Handoff revision integrity | A handoff records the revision of every mutable deliverable (plan, creative direction). Approval is refused (409, nothing changes) when a handed-off deliverable has changed since the handoff, or when its handed-off revision is unknown. The founder may record a refreshed handoff on a handed-off task. That handoff names the current revision and is kept in the event history next to the earlier one. Approval then succeeds. Immutable kinds (brief version, asset, accepted proposal, approved task) are unaffected. |
| R3 | Dependency integrity | Cycle detection covers every edge that gates a task's availability: `depends_on` **and** required inputs of kind `task`. Direct, indirect and mixed-edge cycles are refused on create and on edit, and nothing changes. |
| R4 | Inputs after start | A required input that is missing (for example an information input cleared after start) blocks handoff, approval and direct completion, with the same message start gives. Providing it again unblocks them. No new stage or mandatory step. |
| R5 | Interface limitations recorded | The missing delegation-revision and narrow-scope editing interfaces are recorded as W2-B follow-ups. No substantial UI expansion. |
| R6 | Regression | Full suite passes in one run (`evidence/w2a/closeout_test_run.txt`). The earlier `evidence/w2a/test_run.txt` is kept unchanged. |

## Independent review closeout — results
Builder-run, 2026-12-07. Before the corrections, the targeted tests (`tests/test_w2a_closeout.py`) were run against the
unchanged code (`evidence/w2a/closeout_reproduction_before_fix.txt`: 9 tests, 6 failures, 1 error). **Every finding
reproduced.** After the corrections: **full regression 207/207** in one run (`evidence/w2a/closeout_test_run.txt`). The
earlier `test_run.txt` (198/198) is unchanged. No earlier test was edited.

| # | Finding (reproduced) | Correction | Result |
|---|----------------------|------------|--------|
| R1 | A workspace delegation could be named for a project whose own active record overrides it: retained (request accepted, 201) or narrower (an `add` was permitted that the project record forbids). A project record created after preparation did not invalidate import or accept. | `effective_record` (project record, else workspace record) is the single source for `holder`, request preparation (bridge and conversation), import and accept. `check_current` also requires the delegation to still be effective. Import stores the reply as **invalid** with the reason, and accept returns 409. The delegation list marks `effective`. The bridge offers only effective delegations, and the office page labels an overridden workspace record. | Pass: inherited, overridden by retained, overridden by narrower (bridge and conversation, nothing stored or sent), change after preparation, change after import. Locks, rejected ops, scope and per-op accept are unchanged (A3–A5 tests pass). |
| R2 | A plan edited after handoff could be approved on the old handoff record. Direction handoffs stored no revision at all. | A handoff records the revision of plans **and** directions. Approval compares each mutable deliverable with its handed-off revision and refuses (409) when it has changed or the revision is unknown. A **refreshed handoff** is allowed on a handed-off task. It names the current revision, and both handoffs stay in the event history. | Pass: plan and direction both refused, then approved after refresh; brief (immutable) unaffected. |
| R3 | A task input of kind `task` gates start but was not in the cycle check. A↔B through inputs was accepted, leaving two permanently blocked tasks. | The cycle check uses every gating edge (`depends_on` and task inputs). It reports a cycle only when the edited task can reach itself again, so a cycle elsewhere never blocks unrelated edits. | Pass: direct input-edge, mixed-edge and indirect explicit cycles are refused on edit, with nothing changed. A non-cyclic input edge is accepted. |
| R4 | An information input cleared after start did not block anything: a founder task was completed and a handoff approved with the input missing. | Handoff, approval and direct completion apply the same "missing inputs" rule as start. Providing the input again unblocks them. No new stage. | Pass. |
| R5 | — | Recorded as W2-B follow-ups (below). The only UI changes are a refreshed-handoff option and an "overridden" label. | Pass. |
| R6 | — | — | 207/207. |

**W2-B follow-ups (not built):** (1) a page interface to revise a delegation (today: API only, besides Reclaim and End);
(2) a narrow-scope editor for delegations (today: API only); (3) a click-through test of the refreshed-handoff path
(server-tested only).
**Remaining limitations:** builder-verified only. A deliverable's identity is its revision number, not a content hash.
An asset, brief version, accepted proposal or approved task is treated as immutable by its own rules.

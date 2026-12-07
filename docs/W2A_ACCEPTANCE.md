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
_Not yet run._

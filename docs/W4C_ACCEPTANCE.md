# W4-C Integrated creative agency — acceptance

**Baseline** `7671e2a` (W4-B accepted for its verified engineering scope, founder session 39: AR1–AR7 pass live, regression
340/340; every W4-B limitation and failed run stands). The audit, scope and criteria below were committed **before** any W4-C
code and are not changed after results are seen.

## Standing facts this milestone must not misrepresent
- Q1 (creative quality) is **not passed**. A responsibility is a coordination record; it runs nothing (D5, P3, P13).
- Routing suggestions come from **fixed word rules** on the founder's own words. They are not AI, not understanding, and are
  labelled so. No model call, no runtime, no external transfer, no live Resolve, $0. No W2-C, no W4-D.

## Audit (session 39; code read against D1–D8, CP1–CP10, P3, P13)
What exists: per-workspace Partner conversations (discuss / propose, W1f), 15 responsibilities with delegation, tasks,
dependencies, handoffs, work packages and a coordination view (W2-A/B), editing and assistance records (W3-B/C), a project
overview with pending decisions and relationships (W4-A), footage, assembly and output decisions (W4-B).

| # | Finding (observed in code) | Effect |
|---|---|---|
| A-G1 | No path from a conversation to specialist work. `office_tasks` are created only on the Office page, with the responsibility picked by hand; a task records no origin (`source` is fixed to `founder`, no conversation or message link). | The founder routes every request between departments by hand and retypes the instruction; the conversation that asked for the work is lost. |
| A-G2 | Nothing works out which responsibilities a request involves. The Partner's `propose` needs a task chosen from a list; `interaction.infer` reads the *kind of help*, not the responsibility. | "Invoke only what is relevant" (D5) depends on the founder knowing the department map. |
| A-G3 | Upstream dependencies exist only as task-to-task links typed by hand (`depends_on`). Nothing relates a request to the upstream records it relies on (brief, direction, plan sections, footage, editing). | A request for an edit does not say that no footage is linked yet. |
| A-G4 | The coordination view lists all 15 responsibilities, involved or not, and has no notion of a request spanning several of them. | Operational state is diluted; a multi-department request cannot be followed as one piece of work. |
| A-G5 | The state of play still describes sound, colour, graphics and b-roll (without production records) as "no record type in the app yet (production is not built)". Production is built (W4-B). | A false operational statement. |
| A-G6 | `ROLES` (12 coordination labels) and `RESPONSIBILITIES` (15) are separate lists; delegations name roles, tasks name responsibilities. | Not changed now (would be a model change); recorded. |

## Scope
**NOW** (smallest coherent agency layer over existing records; reuse, no duplicate system):
1. **Work request** = the founder's words + the responsibilities the founder chose. Schema **v15**: two new immutable tables,
   `work_requests` and `work_request_tasks` (links to existing `office_tasks`). No existing table changes.
2. **Deterministic routing suggestion** (`cw/agency.py`): fixed cue words → responsibilities; a fixed upstream map; upstream
   status read from existing records and tasks. Read-only; stores nothing.
3. **Confirm** creates one existing-type Office task per chosen responsibility (existing `create_task` rules), with the
   founder's words verbatim, dependencies wired by the map. Holders are the existing effective delegations, unchanged.
4. **Agency view** in the existing project overview (`#/overview`, GET `…/agency`): involved responsibilities only, holders,
   task groups, blockers, the existing pending founder decisions (incl. editing and production), and work requests with a
   derived status, each linked to its conversation and tasks.
5. **Conversation entry**: each founder message in a project conversation offers *Route to specialists*; the routed message
   shows what it became. Flexible entry: the same form on the overview, no conversation needed.
6. A-G5 honest label.

**NEXT/LATER (not built):** AI-assisted routing (needs an authorised runtime and Q1), merging ROLES/RESPONSIBILITIES (A-G6),
automatic task progression, W2-C, W4-D usability items (sidebar, launch links).
**BLOCKED:** anything needing inference or live Resolve.

## Fixed rules (implementation must match exactly)
**Cue words** (case-insensitive, word-bounded, matched on the request text only):
| Responsibility | Cues |
|---|---|
| brief | brief, objective(s) |
| creative_direction | creative direction, direction(s) |
| treatment | treatment, mood, look and feel, concept |
| script | script(s), voiceover, voice-over, voice over, copy, wording |
| storyboard | storyboard(s/ed), storyboard it |
| shot_list | shot list, shotlist, shots, framing, angles |
| schedule | schedule, shoot day(s), call sheet, calendar, deadline(s) |
| references | reference(s), inspiration |
| footage_capture | film, filming, filmed, capture, record, recording |
| b_roll_selection | b-roll, b roll, broll, cutaway(s) |
| editing | edit, edits, editing, cut, rough cut, final cut, trim, assemble, assembly |
| sound | sound, music, audio, mix, sfx |
| colour | colour grade/grading, color grade/grading, grade, grading, LUT, colour correction, color correction |
| graphics | graphics, lower third(s), titles, motion, animated, animation, captions |
| final_approval | never suggested and never routable (founder-only) |

**Upstream map** (direct upstream only): creative_direction ← brief · treatment ← brief, creative_direction · script ← treatment ·
storyboard ← script · shot_list ← script · schedule ← shot_list · footage_capture ← shot_list, schedule · b_roll_selection ←
footage_capture · editing ← footage_capture · sound, colour, graphics ← editing · brief, references ← none.

**Upstream status** for an upstream responsibility U: `satisfied` when U's state-of-play item has state approved or locked (or
available for brief, references and footage_capture); else `in_progress` when U has a task open, in progress, handed off or
changes requested (ids listed); else `not_started`. Upstreams already chosen in the same request are shown as `in_request`.

**Dependencies on confirm:** each new task depends on the new task of each direct upstream chosen in the same request, else on
every active (not approved, not cancelled) task of that upstream in the project (at most 20).

**Derived request status** (first that holds): all tasks cancelled → `cancelled`; any handed off → `waiting_for_you`; any changes
requested → `changes_requested`; any blocked → `blocked`; any in progress → `in_progress`; all non-cancelled approved → `done`;
else `open`.

## Criteria (fixture data; prove CW logic only)
| ID | Criterion (pass condition) |
|----|----------------------------|
| C1 | **Deterministic suggestion.** For each fixture below, `suggested` equals the expected set exactly (order = `RESPONSIBILITIES` order), each with its matched words; the same text twice gives byte-identical output; the response states the basis (fixed word rules, no AI). |
| C2 | **Only what is relevant.** Upstreams are listed separately from suggestions, never pre-chosen, each with its status per the rule above, asserted against fixture records (one satisfied, one in progress, one not started). No match → empty suggestion plus the full choosable list, and no guess. `final_approval` is never suggested, listed as choosable or accepted (422). |
| C3 | **No artifact without an explicit choice.** Suggestion and every read (agency view, overview, conversation) change no record (whole-DB content hash equal before/after). Sending a conversation message creates no work request or task. |
| C4 | **Confirm.** Partial (one responsibility) and broad (four, with upstreams) requests each create exactly one task per chosen responsibility, linked through `work_request_tasks`; task description = the founder's text verbatim; `depends_on` exactly per the rule; holders equal the effective delegation before the call; `delegations`, `delegation_revisions`, plans, directions, briefs, `rejected_ops`, `edit_locks` and `edit_rejected_ops` content hashes unchanged. The request records conversation and message when given. |
| C5 | **Validation and isolation.** 422: empty choice, unknown or repeated responsibility, `final_approval`, text empty or > 2000 characters, message not a founder message of the named conversation, conversation linked to another project. 404: conversation or project of another workspace, project under the wrong workspace. `work_requests` and `work_request_tasks` refuse UPDATE and DELETE. A rejected confirm creates nothing (atomic). |
| C6 | **Agency view.** Lists exactly the involved responsibilities (≥ 1 task in the project, or a recorded effective holder) and the count of the others; per responsibility its holder, task groups and blocker reasons equal to the coordination view; `pending` equal to the state of play's `pending` (so editing and production decisions appear); each work request with its tasks, derived status, upstream notes and conversation link. GET only (POST/PUT/DELETE → 404/405); nothing of another project or workspace. |
| C7 | **Genuine state.** Derived status follows each rule above, driven only by existing Office actions (handoff → `waiting_for_you`, request changes → `changes_requested`, approve all → `done`, cancel all → `cancelled`, unmet dependency → `blocked`); two reads with no action between are identical; nothing advances without a founder action. |
| C8 | **Traceability in the conversation and Office.** The conversation GET lists, per routed message, its work requests and task ids; an Office task GET names its work request and conversation. |
| C9 | **Honest label (A-G5).** No state-of-play detail says production is not built; responsibilities without a record type say they are tracked through Office tasks only. Existing W2-A A6 fixture assertions stay exact or the change is disclosed. |
| C10 | **Migration.** A v14 database (with W4-B records) migrates to v15 in one transaction; every v14 table's rows unchanged; v15 tables empty. |
| C11 | **Resources.** No timer or polling added in `cw/web` (source guard); every new query bounded (per-project key or LIMIT); the fixture runtime's request log is unchanged by every W4-C route. |
| C12 | **Browser journey** (headless Chrome, real clicks, fictional data): a project conversation's founder message → *Route to specialists* → suggestion shown with matched words and unchecked upstreams → confirm → the message shows the routed tasks → overview *Agency* shows the involved responsibilities and the request → task link opens the Office task. Also: the overview form with no conversation. |
| C13 | **Regression.** Full suite passes in one run with Resolve closed; failed runs kept; every change to an existing test disclosed. |

**C1 fixtures** (fixed now):
| # | Request text | Expected `suggested` |
|---|---|---|
| 1 | Can you tighten the voiceover in scene 2? | script |
| 2 | I need a storyboard for the opening | storyboard |
| 3 | Plan the shoot day and the shot list | shot_list, schedule |
| 4 | Pick b-roll from the footage and cut a rough edit | b_roll_selection, editing |
| 5 | Add music and balance the audio levels | sound |
| 6 | Grade the colour to feel warmer | colour |
| 7 | Lower thirds and animated titles please | graphics |
| 8 | What should the creative direction be? | creative_direction |
| 9 | Rewrite the brief for a younger audience | brief |
| 10 | Find reference videos with a similar pace | references |
| 11 | We're filming on Tuesday; write the script, storyboard it and edit the final cut | script, storyboard, footage_capture, editing |
| 12 | hello there | (none) |
| 13 | Is this approved for final release? | (none) |
| 14 | Develop the treatment and mood | treatment |
| 15 | Can you suggest a colour palette? | (none) |

## Results (session 39; fixture data and the TEST FIXTURE runtime; CW logic only)
**Built:** schema **v15** (`work_requests`, `work_request_tasks`, both immutable; no existing table changed); `cw/agency.py`
(fixed cues and upstream map exactly as above; suggest / confirm / view / per-conversation reading); `Office.insert_task`
(the existing create path, extracted so a request creates its tasks in one transaction); routes `POST …/agency/suggest`,
`POST …/agency/requests`, `GET …/agency/requests/{wr}`, `GET …/agency`; the overview response carries `agency`; conversation
GET carries `work_requests`; Office task GET/list carry `work_request`; `cw/web/agency.js` (route panel on founder messages of
project conversations, *Agency* section on the overview with a free-text entry); A-G5 label fixed. $0, no model call, no bridge
or Resolve contact, no dependency.

| ID | Result | Evidence |
|----|--------|----------|
| C1 | Pass: 15/15 fixtures exact; repeat output identical; basis says no AI | `tests/test_w4c.py` c1 |
| C2 | Pass: satisfied / in_progress / not_started / in_request; no-match gives 14 choosable, no guess; final approval refused | c2 |
| C3 | Pass: whole-DB hash equal across suggest, agency, overview, conversation reads; a message creates nothing | c3 |
| C4 | Pass: partial (1) and broad (4) exact; verbatim description; deps per rule (incl. an existing shot-list task); holders and protected tables unchanged | c4 |
| C5 | Pass, **with a disclosed wording deviation**: every validation refusal is HTTP **400** (the app's convention for all validation errors since W1a); the criteria text said 422. 404s as stated; immutability triggers; nothing created on refusal. Workspace-level conversations may route (flexible entry) | c5 |
| C6 | Pass: involved set exact (incl. a holder-only responsibility), coordination rows equal, pending/missing equal to state of play, GET-only, isolated | c6 |
| C7 | Pass: open → in progress → waiting for you → changes requested → done; blocked; cancelled; identical reads without action | c7 |
| C8 | Pass: conversation and task both name the request | c8 |
| C9 | Pass | c9 |
| C10 | Pass: v14 rows unchanged, v15 tables empty | `W4cMigration` |
| C11 | Pass: no timer in `agency.js`; every SELECT in `agency.py` bounded; fixture runtime log unchanged | c11 |
| C12 | Pass: real clicks; partial choice (2 of 4 suggested); upstreams unchecked and chosen-upstreams shown without a second checkbox (bug found while writing the test, fixed before the run); overview → Office task → its conversation link; overview free-text entry | `tests/test_w4c_browser.py`, `evidence/w4c/screenshots/` |
| C13 | See regression below | `evidence/w4c/` |

**Regression.** Run 1 (`evidence/w4c/test_run_1.txt`): 349/353, kept. Four failures, all contract changes of this milestone:
three schema-version/table-list assertions (v14 → v15) and the W1.5 W7 route sweep, whose `requests` segment mapped the new
`agency/requests/{wr}` route to a bridge-request id (400 for a wrong-kind id instead of 404). Disclosed test changes:
`test_w1_5.py` (v15; new tables; a real workspace-A work request and a `wr` kind for agency routes), `test_w1e.py` and
`test_w2a.py` (v15; new tables). No assertion was weakened.
Run 2 (`evidence/w4c/test_run_2.txt`), Resolve closed: **353/353** in one run. No test process left. Evidence of earlier
milestones regenerated by the run was restored, not committed.

**Disclosed design notes.** The overview page now holds one creation control (the free-text work request); W4-A's U6 list
(approve, reject, lock, execute, acknowledge) is unaffected and its source guard still passes (the POSTs live in
`agency.js`). Routing from a workspace-level conversation requires the overview form (the message button appears only in
project conversations). The route panel scrolls into view inside the 520 px message list.

**Limitations.** Cue words are literal: synonyms, misspellings and negation ("don't touch the music") are not understood;
a word can suggest a responsibility the founder did not mean (the founder unticks it). No duplicate detection beyond showing
existing active tasks. A-G6 (roles vs responsibilities) unchanged. Q1 unpassed.

## W4-C.1 Functional closeout (session 40) — criteria fixed before the fix
Baseline `8786e8f`. Independent review: deterministic coordination foundation provisionally accepted; final W4-C acceptance
pending six material defects. C1–C13 above are **not re-worded**; where a fix changes behaviour a C-criterion asserted, the
F-criterion below governs and the change is disclosed in the results. Routing stays fixed word rules plus the founder's own
choice: **no keyword is added** (semantic understanding is a separate AI milestone). Each defect is reproduced by
`tests/test_w4c1.py` on `8786e8f` before any fix (`evidence/w4c1/repro_before.txt`).

**Rules added (deterministic).**
- *Retry key*: confirm and Office task create accept an optional `request_key` (`[A-Za-z0-9_-]{8,64}`), unique per project.
  Same key and same body → the stored result, HTTP 200, `replayed: true`, nothing created. Same key, different body → 409.
- *Duplicate guard* (no key needed): a chosen responsibility that already has an **active** task (open, in progress, handed
  off, changes requested) from an earlier request with the same source (same founder message; or, with no message, the same
  conversation-or-none and the same text after whitespace collapse and lower-casing) → 409 naming the task; nothing created.
- *Scope*: each request task carries a scope derived from the immutable request: its own responsibility and matched words,
  the other parts routed with their task ids, and the suggested-but-not-routed parts. The work package carries the scope and
  the statement “This task covers only X …”. The founder's words stay verbatim (request text and task description).
- *Upstream wiring* for upstream U of a chosen responsibility K (first that holds): U in `skip_upstream` (founder's choice,
  must be an upstream of a chosen responsibility) → nothing; U chosen in the same request → depends on its new task;
  U **usable** (C2 `satisfied`, or its state-of-play record is `available`) → no dependency, recorded as using the existing
  input; U has active tasks → depends on them; else → a **missing-upstream blocker**: a `brief` input (U = brief), a
  `direction` input (U = creative direction), otherwise an `info` input “<U>: none recorded yet (needed for <K>)”. The founder
  resolves it by providing the information, by the record appearing, or by editing the input out; never auto-created tasks.
- *Disclosure*: every wiring decision per task, including linked and **omitted** task ids when more than 20 upstream tasks
  exist, is stored with the request (schema v16) and shown on the request, the Agency view and the Office task. Suggestion
  lists that are cut report how many were left out.
- *Status codes*: validation refusals of `agency/suggest` and `agency/requests` are **422** (C2/C5 as written). Every other
  route keeps 400.

| ID | Criterion (pass condition; fixture data) |
|----|----------------------------|
| F1 | **Retry and duplicates.** Confirm replay with the same key → 200, same id, `replayed`, row counts of `work_requests`, `work_request_tasks`, `office_tasks` unchanged; same key + other body → 409, nothing created; 8 concurrent identical keyed confirms → exactly one request. Without a key: the same message (and, separately, the same free text) re-routed for a responsibility with an active task → 409, nothing created; a different responsibility from the same message → 201 with only that task; after the task is cancelled, re-routing → 201. Office task create: keyed replay → 200 one task; other body → 409; unkeyed create unchanged (201 each). |
| F2 | **Scope.** For a request routing script, storyboard and editing from the C1 fixture 11 words with footage capture unticked: each task's `work_request.scope` names only its responsibility, its matched words, the other two parts with their task ids, and footage capture as not routed; the work package `task.scope.statement` starts “This task covers only”; task description and request text equal the words verbatim. |
| F3 | **No unnecessary dependency.** With an available script (fixture plan) and an active script task, a storyboard request → `depends_on` `[]` and wiring `uses_existing`; the same with `skip_upstream: ["script"]` when the script is missing → no dependency and no blocker, wiring `skipped`; upstream in the same request → new task id; `skip_upstream` naming a non-upstream → 422. |
| F4 | **Missing upstream is a real blocker.** Editing requested with no footage and no footage task → the task has an `info` input for footage capture, `blocked` true, `missing` names it, start → 409; providing the information → not blocked, start → 200. A creative-direction request with no brief → a `brief` input; once a brief is saved the task is not blocked. Nothing else is created. |
| F5 | **Truncation persisted.** 21 active shot-list tasks, then a schedule request: the task links 20, the stored wiring lists the 21st as omitted, and the request GET, the Agency view and the task GET show it after a server restart; a suggestion for that project reports the cut count. |
| F6 | **422 locally.** Every C2/C5 validation refusal of suggest/confirm → 422; an Office task create with no title, a project create with an empty name → still 400. |
| F7 | **Migration and regression.** A v15 database with W4-C rows migrates to v16 in one transaction with every v15 row unchanged and new columns at defaults; full suite with Resolve closed in one run; failed runs kept; every existing-test change disclosed. |

### W4-C.1 results (session 40; fixture data; CW logic only; $0, no model call, no Resolve)
**Reproduced first:** `tests/test_w4c1.py` on `8786e8f` failed 11/11 (`evidence/w4c1/repro_before.txt`; run 1
`repro_before_run1.txt` kept: the concurrency test reused the single-use launch link, fixed in the test only). Criteria and
tests committed before any fix (`66febf2`). Two test-only corrections after that commit, before the first passing run: the
footage label check is case-insensitive (the label is “Filming / footage capture: …”, which the criteria wording allows), and
the migration dump quotes column names (`values`). No criterion changed.

**Built:** schema **v16** (`work_requests` + `request_key`, `request_digest`, `skipped`, `wiring`; partial unique key index;
immutable `office_task_keys`); `cw/agency.py` (`_skip`, `_refuse_duplicate`, wiring per the F3 order, missing-upstream inputs,
`task_scope`, `wiring_notes`, `more_tasks`/`existing_active_more`); `Office.create_task` optional retry key; Office task GET
`work_request.scope/wiring/notes`; work package `task.scope`; 422 wrapper on the two agency POST routes only; UI: one retry
key per route panel and per Office task form, button disabled in flight, per-upstream effect and *Skip this stage*, request
notes on the overview, scope statement on the Office task. No keyword added.

| ID | Result | Evidence |
|----|--------|----------|
| F1 | Pass: replay 200 same id, counts unchanged; other body 409; 8 concurrent keyed → one request (7×200, 1×201); same message and same free text refused 409, nothing created; other responsibility 201; after cancel 201; Office task key replay/409; unkeyed unchanged | `test_w4c1.py` f1 ×5 |
| F2 | Pass: scope per task, other parts with ids, footage capture not routed, package statement, verbatim words; browser shows the statement on the Office task | f2, `test_w4c_browser.py` |
| F3 | Pass: available script + active script task → no dependency (`uses_existing`); skipped → no dependency, no input; in-request → new task; bad skip → 422 | f3 |
| F4 | Pass: info input blocks start (409) until provided; brief input clears when a brief is saved; nothing else created | f4 |
| F5 | Pass: 20 linked, 21st stored as omitted, shown on request, view and task after restart; suggestion reports `more_tasks` 1 | f5 |
| F6 | Pass: suggest/confirm 422; Office task and project validation still 400 | f6 |
| F7 | Pass: v15 rows unchanged, defaults `NULL`/`[]`/`{}`; full suite **364/364 in run 1** with Resolve closed (`evidence/w4c1/test_run_1.txt`); targeted 23/23 (`targeted_run_1.txt`) | `W4c1Migration` |

**Disclosed existing-test changes (contract changes of this closeout, none weakened):** `test_w4c.py` C2/C5 expect 422 (was 400,
the session 39 deviation); C4 broad case: footage capture no longer depends on the active shot-list task because the fixture
plan's shot list is available (F3), and the stored `uses_existing` decision is asserted instead; C10 and the schema
assertions in `test_w1_5.py`, `test_w1e.py`, `test_w2a.py` expect v16 and `office_task_keys`. `test_w4c_browser.py` gained the
scope assertion. Evidence of earlier milestones regenerated by the run was restored, not committed. PID 25058 untouched.

**Limitations (W4-C.1).** The duplicate guard compares the same message or the same normalised text only: a re-worded request
is not detected (the founder sees existing active tasks in the suggestion). “Usable” includes an available but unapproved
record (for example draft scenes); the founder can add a dependency in Office. A missing-upstream `info` input is resolved by
the founder's own statement; CW does not verify it. Requests stored before v16 show “wiring not recorded”. Routing remains
literal cue words with no synonyms or negation; A-G6 and Q1 unchanged.

## Acceptance (independent review, recorded session 41)
W4-C and W4-C.1 **accepted for their deterministic engineering scope** at `a0c5786`; regression 364/364. Not accepted or
claimed: routing as understanding (literal cue words), A-G6, Q1. Every limitation above stands.

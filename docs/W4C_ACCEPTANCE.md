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

## Results
_Pending._

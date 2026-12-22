# CW-PARALLEL-CURRENT-AUTHORITY-VIEW-01 — current authority view (source only)

Dispatch #101. Authority 042fd97 / priority 4284f76, instruction `c3db471`. Branch `claude/epic-carson-bezwyl` from exact main
`c3db471` (= `cebd51b` + coordination commit). Excludes #100, #98 and every other unmerged branch. Not accepted; not merged.

## Scope
Only `runtimeBox`, `eligibilityLine`, `recordsPanel` and new adjacent read-only helpers in `cw/web/partner.js`; this document; the new
fictional test source `tests/test_f3i_authority_browser.py`; PROGRESS; Claude handover. No backend, producer, contract, routing,
`conversationPanel`, `contractBlock`, `offersBlock`, `messageItem`, shared renderer, existing test or evidence change.

## Producer shapes read (exact main)
- `cw/eligibility.py view()`: `{state, text, qualification, qualification_text, availability, record, config_fingerprint, routes, note}`.
  `state`/`qualification` ∈ `STATE_TEXT` keys (six). `routes` has exactly the five keys of `ROUTES` (conversation, retry,
  more_context, proposal, specialist_run), each from `decide()`: `{allowed: bool, code: str, reason: str}`. Allowed reasons are
  `STATE_TEXT[state]`; refusals end "; nothing was sent". Proposal and specialist_run are decided independently (an
  independently qualified record's `scope` may list one and not the other).
- `availability`: `{state: "not_checked", detail: ""}`, `{state: "unavailable", detail}` (missing key), or `Runtime.last` =
  `{state: "answered"|"unavailable"|"failed", detail, at}`. There is no "available" state; "answered" is a last observation only.
- `runtime.py _status()`: `mode` ∈ not_configured/test_fixture/integrated, `label`, `detail`, `limits`
  `{timeout_s, max_output_tokens, retries, daily_request_cap, max_context_kib}`, `cost`, `data`, optional `problem`.
- `provenance.py records_now()`: `{plans: [{id, number, status ∈ draft|approved, revision, items, locked_items}], state_of_play:
  [str], note}`; only set for project conversations (`conversations.py get`), absent for workspace conversations (consumer returns
  null today; kept).

## Criteria (fixed before code)
- **V1** Valid I15 compatibility: `conv-runtime`, `runtime-eligibility` with `data-state`/`data-qualification` and the text
  "Status: …", "Discussion: off (…)", "Proposals and specialist runs: off" / "allowed" kept where proposal and specialist_run have the
  same allowed value and reason; `records-now`, first `[data-plan-status]`, "these records are right" kept.
- **V2** All five actual route keys shown separately in a native disclosure, in producer order, each with allowed / not allowed /
  unknown from a strict boolean only, exact returned reason and code as text. A route that is missing, nonobject, has a nonboolean
  `allowed` or nonstring reason/code is "unknown" (partial) and never inherits another route's or the state's decision.
- **V3** When proposal and specialist_run differ (allowed value or reason), the combined phrase is not used; each is disclosed
  individually in the summary line. Retry and more_context are never implied from discussion.
- **V4** Qualification and last-observed availability are separate lines. not_checked → "not checked"; answered → "last reply
  answered (an observation, not a qualification)"; unavailable/failed → stated with detail; unknown enum → raw "unknown". No claim of a
  successful call, automatic fallback or new permission. Test fixture / development_only are never labelled qualified or live.
- **V5** Unknown or missing `state`/`qualification` enum, missing `routes`/`availability`, or `E` not an object → explicit
  "eligibility unavailable or partial"; `data-evidence` = all / partial / unavailable. Never "allowed" from truthiness.
- **V6** Limits/cost/data shown as recorded; a missing or non-numeric limit shows "not recorded", never `undefined` or 0. No
  config record, fingerprint or qualification record dump (`record`, `config_fingerprint` not rendered).
- **V7** recordsPanel: snapshot-at-view note ("read when this page loaded; not refreshed"), no inference from AI text, original note.
  Each well-formed plan row: number, status, revision, and lock count only when 0 ≤ locked ≤ items integers.
- **V8** "No draft or approved plan." only for a genuine empty `plans` array. Missing/nonarray `plans` → "plan records unavailable";
  malformed row → visible "unreadable plan record" without fabricated status/count; unknown status shown raw, `data-plan-status`
  only for draft/approved; invalid lock counts → "lock count unreadable"; duplicate plan number or more than one draft →
  marked as contradictory/partial.
- **V9** state_of_play: strings shown as returned; missing/nonarray → unavailable; nonstring entries → visible "unreadable entry";
  genuine empty → "no tracked state of play".
- **V10** `R` null/undefined → no panel (workspace conversation, existing consumer behaviour); `R` present but nonobject →
  "records unavailable" panel.
- **V11** Text set via `text`/text nodes only (escaped); no new button, link, form, input, fetch, route call or mutation in these
  three blocks.
- **V12** Tests authored (0 executions): actual producer full page for test fixture (all allowed, development_only) and stub
  configured_unqualified/rejected via existing `GateBase`; isolated renderer cases for proposal-vs-specialist both directions,
  retry/more_context independence, six states, missing route/reason, unknown enums, nonboolean allowed, availability variants,
  limits, plan/state-of-play variants, escaping, no active controls/fetch.

All results below are predictions until a founder-approved run; source-only task: 0 test, syntax, browser or CI executions.

## Results (source only; 0 executions)
Criteria `04b62a6` before source `e7a5523`; test source `9c4a4de` (11 methods: 2 full-page fixture, 1 full-page stub, 8 isolated
renderer). No test, syntax check, browser, CI or runtime execution; every V1–V12 outcome is a **prediction**, not a measurement.

| Criterion | Prediction | Basis |
|---|---|---|
| V1 | pass | `runtime-eligibility` keeps `data-state`/`data-qualification`, "Status: …", "Discussion: off (…)", combined phrase when proposal and specialist_run match; `records-now` keeps first `data-plan-status` and the producer note. Existing `test_f3i_browser` I15 and `test_w1f_browser` assertions read only these. Compatibility not run. |
| V2–V3 | pass | `authRoute` requires boolean `allowed` and string `reason`/`code`; each route decided alone; combined phrase only via `authSame`. |
| V4 | pass | Separate qualification and availability lines; `answered` worded as an observation; development_only labelled "not qualified, not live". |
| V5–V6 | pass | Unknown enums → `unknown`/`partial`; nonobject `E`/`routes` → `unavailable`; limits/cost/data guarded; `record` and `config_fingerprint` never rendered. |
| V7–V10 | pass | Snapshot note; per-row validation; duplicate number / multiple drafts marked contradictory; genuine empties distinct from missing. |
| V11 | pass | Text only via `h()` text/text nodes; no new control, fetch or mutation. |
| V12 | authored | Full-page fixtures use actual producers; isolated cases are synthetic producer-shaped records. |

## Limits
- Not run anywhere; JS and Python syntax unverified. Isolated renderer checks do not prove the full page; full-page cases cover only test
  fixture, configured_unqualified and rejected states.
- `runtime-eligibility` is now inside a new `runtime-authority` wrapper with a closed `<details>`; `conv-runtime` innerText gains the
  summary line (existing assertions use `assertIn`, predicted unaffected).
- Display reflects the decision returned when the page loaded; `retry`/`more_context` appear in the summary line only when they differ
  from discussion. Plan duplicate detection is by plan number and draft count only; it does not validate `id` or project scope.
- Workspace conversations (no `records_now`) show no panel, as before; the view cannot distinguish an intentionally absent record from a
  producer that omitted it without changing `conversationPanel`/producer (out of scope).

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

## Amendment 1 — CW-PARALLEL-CURRENT-AUTHORITY-VIEW-02 (one bounded corrective iteration; fixed before source)
Dispatch #103, review 22:49 SGT. Branch `claude/epic-carson-2tg49e` from exact #102 head `1580828` merged with instruction `92b59e4`.
Same scope as above. V1–V12 stand; where an amended criterion below is stricter it replaces the earlier wording. Additive only.

Producer facts re-read for this amendment (exact main):
- `runtime.py _status()` always includes `eligibility` (from `eligibility.view`); its absence is not a legitimate state.
- `decide()`: allowed → `{allowed: true, code: <qualification state>, reason: STATE_TEXT[code]}`, so an allowed code is one of
  `configured_unqualified`, `development_only`, `independently_qualified` and equals `view().qualification`. Denied codes:
  `unconfigured`, `records_unreadable`, `public_screening_rejected`, `unavailable`, `cost_not_approved`, `cost_not_declared`,
  `transfer_not_approved`, `not_qualified`; reasons are nonempty. With no configuration every route is denied (`unconfigured`);
  with a rejected record every route is denied (the test fixture is always `development_only`). A summary `state` of `unavailable`
  can come from a last observation while route decisions stay allowed (legitimate; not a contradiction).
- `availability`: `{state: not_checked, detail: ""}` or `{state: unavailable, detail}` (no `at`), or `Runtime.last`
  `{state: answered|unavailable|failed, detail: str, at: "YYYY-MM-DDTHH:MM:SSZ"}`.
- `_limits()`: `timeout_s`, `max_output_tokens`, `daily_request_cap`, `max_context_kib` positive integers; `retries` integer ≥ 0 (0 today).
  `mode` ∈ `not_configured`, `test_fixture`, `integrated`.
- plans: `id` matches `pl_` + 16 lowercase hex (store CHECK, `new_id`), `number` integer ≥ 1 (CHECK), `revision` integer starting at
  1 and only incremented; `note` always a string; `state_of_play` a list of strings.

Amended criteria:
- **V5a** `eligibilityLine(null|undefined)` and `runtimeBox` with missing/null `eligibility` render an explicit visible
  "eligibility unavailable" line (`data-evidence=unavailable`), never nothing.
- **V5b** Whenever evidence is partial or unavailable, a visible warning (`data-testid=runtime-incomplete`) appears outside the
  collapsed details, naming the kind of problem (missing/malformed/unknown/contradictory). Not dataset-only.
- **V5c** `state`, `qualification`, availability `state`, `mode` checked against the producer enums; `text`, `qualification_text`,
  `note` must be strings; availability `detail` must be a string, `at` optional for not_checked/unavailable and a well-formed UTC
  timestamp string when present; otherwise partial. Unknown enums shown raw only when a string (escaped); a nonstring is never coerced
  (no `String()`/template of objects), shown as "not readable".
- **V6a** Limits: positive-integer domains for timeout/tokens/cap, integer ≥ 0 for retries (0 shown as "0 retries"); negative,
  fractional, nonnumeric or missing → "not recorded"/"not valid" and partial; never 0 or `undefined`.
- **V2a** A route is known only with boolean `allowed`, nonempty string `reason`, and a code in the matching family (allowed family /
  denied family above). Unknown code, empty reason, or allowed/code family mismatch → unknown/contradictory (recorded strings shown as
  recorded text, separate from authority). An allowed code different from a well-formed `qualification` → contradictory.
- **V2b** `state` `unconfigured` or `public_screening_rejected` with any route `allowed: true` → that route is shown as
  contradictory/uncertain, never allowed; evidence partial; the summary line is shown so the contradiction is visible.
  Legitimate combinations are preserved: allowed routes with a last-observed unavailable/failed availability, the test fixture's
  development_only allowance, and independently scoped proposal vs specialist_run.
- **V8a** Plan identity: `id` must match the producer shape; missing/malformed id or an id shared by more than one row → row marked
  "identity unverified" and partial, without `data-plan-status`/`data-locked`. `number` integer ≥ 1 and `revision` integer ≥ 1;
  otherwise unreadable/partial. Missing/nonstring `note` → partial with visible line. Valid producer rows unchanged.
- **V12a** Tests amended (0 executions): cases above; consistent producer-shaped route sets per state; existing full-page fixtures kept.

## Amendment 1 results (source only; 0 executions)
Amendment `fef4ade` before source `2abed7d`; test source `caa71b8` (14 methods: 3 new isolated renderer methods, existing methods
amended; full-page fixture/stub methods unchanged). No test, syntax, browser, CI or runtime execution; every outcome is a **prediction**.

| Criterion | Prediction | Basis |
|---|---|---|
| V5a | pass | `eligibilityLine(null/undefined/nonobject)` returns an unavailable block with a visible warning; `runtimeBox` passes `undefined` for a missing key. Old test that asserted `null` amended. |
| V5b | pass | `runtime-incomplete` (eligibility) and `runtime-box-incomplete` (runtime) sit outside `<details>` whenever evidence is partial/unavailable, listing each problem. |
| V5c | pass | Enum checks for state/qualification/availability/mode; typed text/note/detail; `at` regex, optional only for not_checked/unavailable; `authRaw` prints strings only, never coerces objects. |
| V6a | pass | Integer domains (≥1; retries ≥0); invalid → "not valid", missing → "not recorded"; both mark the runtime record incomplete. |
| V2a | pass | Allowed/denied code families from `decide()`; unrecognised code, empty reason, family mismatch, allowed code ≠ qualification → unknown/contradictory, recorded text shown apart from authority. |
| V2b | pass | Allowed route under `unconfigured`/`public_screening_rejected` → contradictory; summary shown. Observed-unavailable/failed with allowed routes stays `all`. |
| V8a | pass | `pl_`+16 hex id, unique; number ≥1; revision ≥1; identity problems drop `data-plan-status`/`data-locked`; missing note visible. |
| V12a | authored | Isolated renderer cases are synthetic producer-shaped records; full-page cases unchanged (actual producers). |

Amendment limits: still unrun; JS/Python syntax unverified. The code-family and qualification-match checks mirror `decide()` as read at
`c3db471`; a future producer change to codes would show as "unrecognised code" until updated. The view does not check that an allowed
reason equals the state text, that a denied reason ends with "; nothing was sent", or which routes a qualified record's `scope` lists
(that is policy, left to the backend). Duplicate plan identity is by exact `id` string; project/brand scope is not visible to this view.
Workspace-conversation absence of `records_now` still shows no panel (consumer unchanged).

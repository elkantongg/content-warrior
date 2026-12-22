# CW-PARALLEL-PRODUCTION-COVERAGE-TRACE-01 — shot coverage filter and footage declaration history (parallel, source only)

Status: **PROPOSED / UNTESTED** parallel branch work (founder parallel delegation `042fd97`, instruction main `4b3b42f`). This doc does
not amend accepted W4-B / F4-C results; Q12, F4-B.1 and `c751c2b` 1,071/1,072 remain FAILED. No merge, release or gate change.

Baseline: main `4b3b42f495dffeb0631d6f8c161252539834a8f3` (= `2553f9a` + instruction). Excludes overview `aa04b87`/`b37d9c6`, pinned
navigation `4d7c401`, versions `aff4bb0`, freshness `526e4e4` and evidence branches. No change to overview.js, inline.js, versions.js,
office.js, app.js, server, schema or API.

## Audit (before code)
- `GET /production` (`Production.state`, `cw/production.py`): `reference_plan {id, number, status, revision}` or `null`; `reference_note`;
  `coverage_totals {covered, missing, stale, unavailable, out_of_range, shots}` over all reference-plan shots; `shots[]` in script-scene
  then shot-list order with `shot_id, scene_id, scene, subject, framing, duration_s, coverage, reason, link|null, schedule_tasks`.
  `orphaned_links[]` = active (not withdrawn) `footage_links` rows whose shot is absent from the reference plan, from a query capped at
  1,000 active links, not disclosed in `truncated` (full rows: `id, plan_id, shot_id, asset_id, src_in, src_out, created_at, …, label`).
  `withdrawn_links[]` = `id, shot_id, asset_id, src_in, src_out, created_at, withdrawn_at, withdraw_reason`, newest withdrawal first, at
  most 100; `truncated.withdrawn_links` = full count when cut. `_ref_plan` = latest approved plan, else latest draft (a newer draft does
  not displace an approved reference).
- `cw/web/production.js`: shows plan number/status, one combined "unusable" count, flat shot table (`[data-shot]`, `data-coverage`,
  `link-asset/in/out/save-*`, Withdraw); never renders `orphaned_links` or `withdrawn_links`.
- Guards kept: `test_w4b.test_source_guards` (no timers/streams; exactly one `api("GET"` in `productionPage` before `const show = async`),
  `test_w4b_browser` selectors, F4-C.3 moodboard `shot-boards-*` read-only links.

## Criteria (fixed before code)
- **PT1 reference identity.** `prod-ref-plan` states plan number, id, revision and status literally. Approved: says it is the latest
  approved plan and that a newer draft, if any, is not used. Draft: says no approved plan exists so the latest draft is used. No plan:
  distinct `prod-ref-none` text with the reference note. `reference_note` stays visible.
- **PT2 server totals.** `prod-totals` keeps its existing text; a new `prod-totals-detail` lists all five server totals separately
  (unavailable and out_of_range never combined) and is never recomputed from a filtered subset.
- **PT3 coverage filter.** `prod-cov-filter` (labelled select): All, Needs attention (= coverage ≠ covered), and each of the five
  authoritative states by its existing label, in COVERAGE order. Rows whose coverage is not one of the five are shown under All and
  Needs attention only (no fabricated classification).
- **PT4 search.** `prod-shot-search` (labelled input), trimmed, case-insensitive substring over returned `shot_id`, `subject`, `scene`
  strings only; a hint says only returned shots are searched.
- **PT5 reset.** `prod-shot-reset` clears filter and search and shows every row.
- **PT6 count and empty.** `prod-shot-count` (`aria-live=polite`) reads "Showing N of M returned shots"; M = `shots.length`. When a filter
  hides every row, `prod-shot-nomatch` appears; the existing no-shot-list empty text stays distinct and gets no filter controls.
- **PT7 non-destructive.** Filtering sets `hidden` on the existing `tr[data-shot]` elements: no rebuild, reorder, new rows, form submit,
  selection change or loss of unsaved asset/in/out values; all link/withdraw/moodboard controls and selectors unchanged.
- **PT8 scope.** Filter state is local to the render (created inside it, no globals or storage); a new project, workspace or re-render
  starts unfiltered.
- **PT9 declaration history.** Read-only `prod-history` section after the shot list with two lists:
  `prod-orphaned` — "active links whose shot is not in the current reference plan (not in coverage or assembly)": shot id, link id,
  asset id, frames in–out, declared date, declaring plan id; count "N returned" with a note that the server reads at most 1,000 active
  links and no completeness is claimed. `prod-withdrawn` — "withdrawn links (history only)": shot, link, asset, frames, declared date,
  withdrawn date, reason when present; count "Showing N of T" where T = `truncated.withdrawn_links` if present, else N.
  Empty lists say "No … returned" (never that history is complete). No filenames, paths, media, bytes, new data, links or
  restore/renew/withdraw/repair controls. Text only (`textContent`).
- **PT10 truncation notice.** `prod-truncated` keeps its existing behaviour and stays visible regardless of filters.
- **PT11 no new network or timers.** Filters and history make zero requests; still exactly one production GET per render; no
  timers/polling/caching; assembly preview/assemble, renders/review/accept/download, `footageSection`, `timelineCheckSection` and
  moodboard behaviour unchanged.
- **PT12 accessible, safe.** Native labelled controls; history rows are text-only; malformed/absent values render as "—", never as
  markup or an invented target.

## Tests (authored, not run)
`tests/test_parallel_production_trace_browser.py` (new). Existing tests and the inventory pin 1,012 are unchanged. Results below.

## Results (source only, UNTESTED)
- SHAs: criteria `7752778481da1253316e3b8b35b2ba4d9d11fd50` before code `47ee27690b153adee2af9063d5794d67abe22ec9`; tests
  `c41daba3e6a3caf3616639c40d79324355df57a2` (also a comment-only wording change in production.js); report = branch
  `claude/epic-carson-wksxi4` head.
- Changed: `cw/web/production.js` only. Reference line replaced by `prodRefLine`; `prodTotalsDetail` added under the unchanged
  `prod-totals`; shot table built once, then `prodShotFilter` toggles `hidden` on its rows; `prodHistory` section rendered after the shot
  section. No other page section, helper, server, schema or API touched.
- New `tests/test_parallel_production_trace_browser.py`: 5 test methods (+5 discovery delta; pin 1,012 unchanged): 3 real endpoint
  (coverage filter/search/reset with draft values and row identity; withdrawn + orphaned history after a synthetic withdrawal and a new
  approved plan removing a shot; no plan / draft-only / approved-with-newer-draft), 1 browser-only `synthetic_state` (unknown coverage,
  137-row withdrawn truncation, malformed rows, markup literals), 1 static source guard. **0 executed** — no syntax check, discovery,
  browser or test run (no independently verified admission in this cloud routine).
- Evidence-write isolation: the module writes nothing under `evidence/` and uses its own Studio temp data dir.
- Limits: unexecuted; assertions on exact sentences and on `fmtDate` output for malformed dates are unverified; orphaned-link
  completeness beyond the server's 1,000 active-link read is undisclosed by the API (the page says so, it cannot count it); search
  covers only returned shot id, subject and scene title; filter state resets on every re-render (including after a link save).

## CW-PARALLEL-PRODUCTION-COVERAGE-TRACE-02 — one source-only correction (criteria fixed before code)
Instruction main `096b63da21f9821b211790838f0f2f682aa15518` (prior main `4b3b42f`); continues unmerged `37c940ac4aabb7da2eea84e4a2ab75a374b7e5ef`
on `claude/epic-carson-0s9dz4`. PT1–PT12 stand. Scope: shot/history presentation in `cw/web/production.js`, this doc, the existing
parallel test module, progress and Claude handover. No server, API, shared helper (`fmtDate`, `h`, `refHref`, `stateChips`) or
mutation change. Server grammar used (audit): `SHOT_RX ^sh_[0-9a-z]{4,16}$`, `ASSET_RX ^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$`
(`cw/production.py`), link `fl_` + 16 hex and plan `pl_` + 16 hex (`new_id`, `cw/store.py`), dates `now()` ISO-8601 UTC.
- **PC1 identifiers.** Plan id, shot id, link id, asset id and declaring plan id are shown (and used in `data-plan`/`data-link`) only when
  a string matching that grammar; otherwise "—" and no attribute. Numbers, paths, markup-shaped or empty values are never shown as ids.
- **PC2 integers.** Plan number/revision, frame in/out, the five coverage totals and `shots` are shown only as nonnegative safe integers;
  otherwise "—". No string or fractional value is shown as a count or frame.
- **PC3 dates.** `created_at`/`withdrawn_at` go to `fmtDate` only when a string of the form `YYYY-MM-DDTHH:MM…` that `Date.parse`
  accepts; otherwise "—" (never "Invalid Date").
- **PC4 literal text.** Reason, reference note, plan status and subject/scene are shown only when strings (literal `textContent`); a
  number/object reason is not shown; status outside `^[a-z_]{1,32}$` is "—".
- **PC5 withdrawn total.** Absent `truncated.withdrawn_links`: "Showing N of N". A nonnegative integer ≥ N: "Showing N of T", plus
  "The rest are not shown." when T > N. Negative, fractional, non-number or < N: "Showing N returned withdrawn links; the total is
  unavailable." — no total is printed. `prod-truncated` unchanged (PT10). Orphaned stays "N returned … not claimed to be complete".
- **PC6 unknown coverage.** Coverage is known only if a string in the five-state list (no object/prototype lookup). Unknown (ordinary,
  `constructor`, `toString`, `__proto__`, number, object, null) shows the fixed label "Unrecognised coverage state", class `tag` only
  (no `cov-` class from the value), `data-coverage="unrecognised"`; visible under All and Needs attention only. Known rows keep their
  existing label, `tag cov-<state>` class and `data-coverage`.
- **PC7 search.** The haystack holds only `shot_id`, `subject`, `scene` values that are strings; numbers are not coerced.
- **PC8 behaviour kept.** Real row order, all forms/actions/selectors, hide-only filtering, zero requests on filter/reset, one GET per
  render, no timers/storage; filter state resets on project and workspace change with no rows from the previous scope.
- **PC9 tests (authored, not run).** Synthetic malformed expectations corrected (invalid ids/frames/dates → "—"; hostile strings only
  via valid reason/subject); malformed vs valid withdrawn totals; unknown ordinary/inherited/typed states; real J3 stale fixture for
  `stale`; labelled synthetic `unavailable` row with consistent totals; all five state filters + attention/order/totals; zero
  requests on filters; real project switch and workspace switch reset; asset/in/out values and row identity across hide/show.

### Results — TRACE-02 (source only, UNTESTED)
- SHAs: criteria PC1–PC9 `670746e9f8e26d1a1c087082188140947bc977f3` before source `7a5384e3f17444091022650df91c50a3da138770`; tests
  `d52ff5a932ba80898b911d06b6d0fe33326575d9`; report = branch `claude/epic-carson-0s9dz4` head.
- Source (`cw/web/production.js` only): generic `prodTxt`/number-coercing `prodStr` replaced by `prodId` (server grammar), `prodInt`
  (nonnegative safe integers), `prodWhen` (ISO-shaped, parseable dates before `fmtDate`), string-only `prodStr`, `prodCov` (five-state
  list). Plan line, totals detail, orphaned/withdrawn rows and `data-plan`/`data-link` use them. Withdrawn total: absent → N of N;
  valid ≥ N → N of T; otherwise "total is unavailable". Shot rows: unknown coverage → fixed label, class `tag`, `data-coverage=
  "unrecognised"`; filter classifies from `prodCov`, not the DOM attribute. Known rows unchanged.
- Tests: module now 9 methods (+4 vs TRACE-01; +9 discovery delta vs main; pin 1,012 unchanged): synthetic malformed expectations
  corrected (PC1–PC4), `test_pc5_withdrawn_total`, `test_pc6_unknown_coverage` (ordinary, `constructor`, `toString`, `__proto__`,
  `hasOwnProperty`, number, object, null, empty), `test_pc7_search_strings_only`, `test_pc9_states_values_scope` (real J3 stale, labelled
  synthetic `unavailable` with consistent totals, all five filters + attention, asset/in/out/row identity, zero requests, real project
  and workspace switch reset); static guard extended. **0 executed** — no syntax check, discovery, browser or test run.
- Evidence-write isolation unchanged: no writes under `evidence/`; Studio temp data dir only.
- Limits: unexecuted; `Date.parse` acceptance of ISO-shaped strings is browser-defined; id grammar mirrors current server rules (a new
  id format would show "—" until mapped); not a general response validator (shot table fields other than coverage/search keep their
  existing rendering); `unavailable` is exercised only through the labelled synthetic response.

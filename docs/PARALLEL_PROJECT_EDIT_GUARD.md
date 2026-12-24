# Project editing: no silent loss of typed changes (issue #156)

Requirements served: `docs/VIDEO_REQUIREMENTS.md` D2 (never override user edits; revise is an explicit action), D3 (one record).
Source: commit `4eb78d1bdaaab18854fb0695b7d6404ffe4126fa` (branch `claude/epic-carson-g0te31`): `projectEditPage`, its test file and
this document's name. That draft was never executed; its statements are not evidence.

## Criteria (fixed before the corrections)
Kept from the draft: dirty means any of name, summary, direction, status differs from the loaded values (PG2); one POST/PUT per
explicit save, never repeated by the page (PG5); a definitive rejection is only an audited pre-commit status with a string `error`
(PG13); success needs a matching id and `brand_id` (PG14); a stale reply changes nothing on a newer page (PG9, PG15).

Corrections (each needs a browser test that fails on the draft):
- **E1** Leaving (link, Cancel, Back, workspace switch) asks whenever typed text would be discarded, also while a save is pending or
  uncertain. The prompt then says the save was sent or may have been recorded, never "nothing has been saved". (Replaces PG8/PG12
  silence.) After leaving and coming back, the form shows recorded values only if discard was confirmed.
- **E2** Reload or tab close asks in the same situations.
- **E3** A redraw of the same page (for example after renaming the workspace) keeps the form, its text and its save outcome.
- **E4** A change made elsewhere (409) shows the recorded values beside the typed ones. Only an explicit action continues from the
  recorded version: fields the user did not change take the recorded value, changed fields keep the user's text, nothing is sent.
  (Replaces PG13 "no rebase" for this explicit action only.)
- **E5** A save whose answer is lost is called uncertain and is not repeated by itself. An explicit read shows what is recorded. An
  edit can then continue as in E4; a create only lists projects with that name and stays frozen.
- **E6** A save that succeeds while a prompt is open is reported in place and does not redirect under the prompt.

## What the draft's second version dropped from PR #51 (`8b2802251f3496638c57d93fc7aa0a6bc5983e40`)
- An editable form after an uncertain reply, with a manual second save from it (the second version froze the form).
- Every 4xx treated as a definitive rejection (narrowed to audited statuses; 409 only on PUT).
- Success accepted without a matching `brand_id`; a second ownership check after drawing (moved before drawing).
- A settlement ignored whenever the address differed (now reported in place).
- Tests: no case was removed without a successor. `r2`'s "project count rose by one" became "exactly one new id", and `c4`'s
  "typed name still shown" became the frozen-form and sent-copy checks.

## What was run (Linux cloud container, Chromium as `google-chrome`, `office/ci` resource substitutes, synthetic data)
1. Draft as written (`4eb78d1`, its 17 tests): 14 passed, 3 errors. All three were defects of the never-run test script
   (`const` redeclared across page evaluations; an evaluation waiting on the prompt it had just opened).
2. Final test file (24 tests) against the draft page: 11 failures and 8 errors (subtests counted), covering E1-E5. `n1` (leave
   and return) passes on the draft, which already asked while idle. `n6` (E6) was checked by removing only the dialog condition: it fails.
3. Changed page: 24 of 24 pass.
4. All `tests/*_browser.py`, `tests.test_f3c_studio` and `tests.test_w1a`: 177 run, 174 passed, 0 skipped, 3 failures, all listed in
   `office/ci/known_linux.json` (two in `test_w1c_browser`, `test_w1_5_browser` `test_b_switching_updates_whole_context`).
- An earlier full run failed `test_w1b_browser.test_z_reload_and_restart`: a permanently registered `beforeunload` listener delayed
  reload. It is now registered only while the project form is open (5 of 5 repeat runs passed).
- `test_w1_5_browser` has a start-up race: in some runs the first test reads "Loading…" and six later tests then error. Seen on
  unchanged `origin/main` too (2 of 3 runs). Not changed here.

Not run: the other non-browser modules (no Python changed), macOS, real Google Chrome, a human click-through, screen readers, and a
real browser reload prompt (`n2` dispatches a synthetic `beforeunload`).

## Limits
- A change made elsewhere is noticed only when saving (no polling).
- A create whose answer is lost cannot be continued; saving again means leaving (which asks) and may create a duplicate.
- A save that never answers stays "Saving…"; there is no time limit.
- No stored draft: a crash, forced quit or confirmed discard loses the text.
- A kept form (E3) can show the old workspace name in its heading until the next navigation.
- Only the project form is covered. The brand form and other pages are unchanged.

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

# Release preparation for #163 to #166 (task #204)

Checked on 2026-12-27 against `main` `1759420`. This task builds nothing; of the four, only the first extra criterion of #164 is on `main` (#194). "Text merge" means `git merge-file` of the source head's product file onto
`main` from the merge base GitHub reports: it says nothing about whether the code works. No source draft test was run here.

## State
- #163, #164, #165, #166 are open with labels `cw:task` and `cw:held` (GitHub issues).
- Source pull requests #68, #116, #80, #64 are open drafts, not merged (GitHub pulls).
- `cw-tests` runs 115, 114, 112, 111: success; 113: cancelled (GitHub Actions, `.github/workflows/cw-tests.yml`, as read on 2026-12-27 before this task's pull request).
- PULSE's comment does not exist on GitHub: a cloud guard refused the command that posted it (claim history, branch `claude/cw-lock`, commit `a1bceff`, 2026-12-27 11:29:51 UTC, note: "NOVA answers order of the four tasks; PULSE comment was refused by guard").

## Decisions and rules that apply
- The four stay on hold until the founder accepts the office (`docs/office/ACCEPTANCE.md`, "Final operational completion"; `docs/backlog/PRODUCT.md`, "Deferred", 2026-12-24;
  `docs/office/CHARTER.md`, "Ongoing policy").
- Before one returns, its issue gets a `Files:` line (`docs/backlog/PRODUCT.md`, "Deferred"). None of the four issue texts has one.
- Release: `control.py decide <issue> --result queued`, or on github.com `cw:queued` in place of `cw:held` (`docs/office/CHARTER.md`, "Team first").
- A change merges by itself only within the low-risk limits: at most 6 files, 400 changed lines, 2,000 lines of new tests and records, no existing test or
  acceptance record changed, and no product line naming a writing request, the network, `location` and the like (`docs/office/CHARTER.md`, Merging;
  `merge.risky` in `office/office.json`).
- Decision authority and one shared record: D2, D3 (`docs/VIDEO_REQUIREMENTS.md`).

## Order (`docs/backlog/PRODUCT.md`, rows 3 to 6; NOVA on #204)
| Order | Issue | Needs first (`PRODUCT.md`) | Met on `main`? | Requirement in `PRODUCT.md` / in the issue |
|---|---|---|---|---|
| 1 | #163 | nothing | yes | P3, D5 / D1, D3, D5 |
| 2 | #164 | row 1 (#161) | yes, pull request #168 | P2 / D2, D3 |
| 3 | #165 | row 2 (#162) | yes, pull request #171 | CP3, CP5 / D2, D3, CP3, CP6 |
| 4 | #166 | row 3 (#163) | no | P3, P13 / D3, D5, CP10 |

## #163 Agency routing
Files: cw/web/agency.js
- Source: pull request #68, `b21e0d6`; `routePanel`, `messageRouting`, `agencySection`, `route*` helpers. Its diff of this file is 241 lines.
- Text merge: 0 conflicts; `cw/web/agency.js` on `main` is unchanged since the merge base `062578e`. Callers: `messageRouting` in `cw/web/partner.js`,
  `agencySection` in `cw/web/overview.js`.
- New files from the source: `tests/test_agency_routing_continuity_browser.py`, `docs/AGENCY_ROUTING_CONTINUITY_ACCEPTANCE.md`.
- Usability point (LUNA; D3, D5): changed words void the old suggestion. On `main`, `routePanel` confirms the words captured when the suggestion was asked
  for, also if the text field of `agencySection` was changed since.
- Gate: the draft's diff has 2 lines matching `merge.risky` (writing request). Founder likely (GHOST).

## #164 Brand profile
Files: cw/web/app.js
- Already done by task #193 (an issue, not a pull request): its pull request #194, merged as `a2b71c0`, did the first extra criterion of #164. On create
  and edit, a half-filled palette, typography or pillar row stops the save, is named, gets the cursor and keeps the typed text (`halfFilled` and `rowRules` in
  `brandEditPage`; `tests/test_brand_rows_browser.py`; `docs/BRAND_ROWS_ACCEPTANCE.md`). Pull request #195 only recorded the trial in documents.
- Still open (#193 left them out by its own text): leaving the page, failed or lost saves, conflicts (#164 goal, extra criteria 2 and 3).
- Source: pull request #116, `e5fc98b`; `brandEditPage`, `bpf*` helpers. Its diff of this file is 249 lines.
- Text merge: 2 conflicts, both where #194 added `halfFilled` and the row check. The draft's own row check calls no `focus()`, while the test of #194 requires
  the cursor in the missing field: keep the check of `main` and port the rest by hand.
- `main` also changed `app.js` since the draft in pull requests #149, #159, #168, #185, #187. The issue asks to use the leave guard of #159 where it fits
  (`state.page`, `holdPage`, `confirmDiscard`); the draft uses `state.guards` and `state.leave`. Whether one guard serves both is unknown.
- Low findings of ECHO on #193 to take along (`docs/office/ACCEPTANCE.md`): no test of a row with the optional and only one of two required fields; at 390 px
  the message is clipped with the already too wide palette row.
- New files from the source: `tests/test_brand_profile_browser.py`, `docs/BRAND_PROFILE_ACCEPTANCE.md`.
- Usability point (LUNA; D2, D3): leaving with typed changes asks first. On `main`, `route` asks before a workspace change (`state.formDirty`), but the
  brand form sets no guard for leaving to another page of the same workspace.
- Gate: the draft's diff has lines matching `merge.risky` (`location`, writing requests). Founder likely (GHOST).

## #165 Creative Partner offers
Files: cw/web/partner.js
- Source: pull request #80, `c6cbe88`; `offersBlock`, `oc*` helpers. Its diff of this file is 325 lines.
- Text merge: 0 conflicts, and `node --check` accepts the result. `main` changed this file since the merge base in pull requests #157, #171, #181,
  among them `bridgeBox` and `conversationPanel`; the draft edits no line inside these two. Behaviour together is unknown.
- New files from the source: `tests/test_offer_continuity_browser.py`, `docs/OFFER_CONTINUITY_ACCEPTANCE.md`.
- Usability point (LUNA; D2, CP6): a failure keeps the ticked context, and a lost answer reads as uncertain. On `main`, `offersBlock` shows the error and
  enables the button again; it has no uncertain state.
- Gate: the draft's diff has lines matching `merge.risky` (`location`, writing requests). Founder likely (GHOST).

## #166 Specialist runs
Files: cw/web/agency.js
- Source: pull request #64, `4babb3b`; `runsBlock`, `run*` helpers. Its diff of this file is 243 lines.
- Text merge: 0 conflicts onto `main`, and 0 with the draft of #163 also applied (ORION: it fits #163). After #163 is corrected, merge again.
- New files from the source: `tests/test_runs_continuity_browser.py`, `docs/SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md`.
- Usability point (LUNA; D3, CP10): a refresh keeps the pasted reply and the model name. On `main`, `load` in `runsBlock` redraws the results, so both
  fields are made anew and empty.
- Gate: the draft's diff has lines matching `merge.risky` (writing requests, `import`). Founder likely (GHOST).

## Unknown until built
- Whether the source drafts' tests pass: their pull request texts report 0 executed.
- The final diff of each task, so its size against the 400 lines and whether the gate calls it low risk (GHOST; `risk` in `office/control.py`).
- Time needed, and use of the plan's allowance. GHOST reports no billing for `cw-tests`; the runners are free while the repository is public
  (`.github/workflows/cw-tests.yml`).

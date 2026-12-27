# Release preparation for #163 to #166 (task #209)

Checked on 2026-12-27 against `main` `2651705`. Nothing is built here. Layout and part of the facts are reused from `docs/backlog/RELEASE_163_166.md` of commit
`fef8feb` (task #204, pull request #207, not merged), checked again. Reports used: PULSE, NOVA, ORION, LUNA, GHOST (comments on #209).
`holds on main` = the behaviour is there; it does not mean the extra criterion's browser test exists. No source draft test was run.

## State
- #163, #164, #165, #166 are open with `cw:task` and `cw:held` (GitHub issues). None of their texts has a `Files:` line.
- Source pull requests #68, #116, #80, #64 are open drafts, not merged; each states 0 tests executed (their pull request texts).
- Last five `cw-tests` runs before this task's pull request: success (GitHub Actions, `.github/workflows/cw-tests.yml`; runs 52103996722, 52103201084,
  52102541944, 52101090122, 52098905003; PULSE on #209). `control.py status` showed #210 and #211 queued, #203 waiting (PULSE on #209, at its time of posting).

## Decisions and rules
- The four stay on hold until the founder accepts the office (`docs/office/ACCEPTANCE.md`, "Final operational completion"; `docs/backlog/PRODUCT.md`,
  "Deferred"; `docs/office/CHARTER.md`, "Team first" and "Ongoing policy"; `docs/office/FOUNDER.md`, "Team first").
- Before one returns, its issue gets a `Files:` line (`docs/backlog/PRODUCT.md`, "Deferred"). Release: `control.py decide <issue> --result queued`, or
  `cw:queued` in place of `cw:held` on github.com (`docs/office/CHARTER.md`, "Team first").
- Merging by itself needs the low-risk limits: at most 6 files, 400 changed lines, 2,000 lines of new tests and records, no existing test or acceptance record
  changed, no product line matching `merge.risky` (`docs/office/CHARTER.md`, Merging; `office/office.json`).
- D2 decision authority and D3 one record (`docs/VIDEO_REQUIREMENTS.md`). Functionality before aesthetics (`CLAUDE.md`). No external inference until the
  founder authorises it (`CLAUDE.md`; CP10; `docs/RUNTIME_CONTRACT.md` §10); #166 itself says fixture runtime only, labelled not AI.
- NOVA (#209) notes that `docs/VIDEO_REQUIREMENTS.md`, row P3, puts multi-agent infrastructure out of scope until P1 works, and asks to recheck #163 and
  #166. Both issues change continuity on existing pages (their Goal); whether P3 limits them is the founder's to decide, if asked.

## Order (`docs/backlog/PRODUCT.md`, rows 3 to 6; NOVA on #209)
| Order | Issue | Needs first | Met on `main`? |
|---|---|---|---|
| 1 | #163 | nothing | yes |
| 2 | #164 | #161 (row 1) | yes, pull request #168 |
| 3 | #165 | #162 (row 2) | yes, pull request #171 |
| 4 | #166 | #163 (row 3) | no |

## All four
- Each source adds one browser test module and one acceptance record that are not on `main`; they are named below without their folder (`tests`, `docs`).
- Merge: each source head conflicts with `main` in `docs/AGENT_HANDOVER.md` (`git merge-tree`), a file the issues say not to take.
- Gate: each draft's product diff has added or removed lines matching `merge.risky` (#68: 2, #116: 7, #80: 10, #64: 13). Founder likely (GHOST). Page diffs
  are 241 to 325 lines, under 400 (`git diff --numstat` from the merge base). GHOST reports nothing billable for `cw-tests` (public repository, standard runners).

## #163 Agency routing
Files: cw/web/agency.js
- Source: pull request #68, `b21e0d6`: `routePanel`, `messageRouting`, `agencySection`. No commit on `main` changed the file since its merge base.
  Callers: `messageRouting` from `cw/web/partner.js`, `agencySection` from `cw/web/overview.js`. New from the source:
  `test_agency_routing_continuity_browser.py`, `AGENCY_ROUTING_CONTINUITY_ACCEPTANCE.md`.
- Usability (LUNA; D2): edited words must discard the old suggestion.
- Criterion 1 (lost answer of a confirmation): `open`. `routePanel` shows the raw error, not "uncertain". The no-second-request part holds on the server:
  `request_key` per panel, `_refuse_duplicate` in `cw/agency.py`, `test_f1_retry_key` in `tests/test_w4c1.py` (run here, passed).
- Criterion 2 (changed words): `open`. From `agencySection`, `routePanel` sends the words captured at Suggest; editing `#wr-text` keeps the panel.
- Criterion 3 (refusal): `open`. `routePanel` shows the server's message; e.g. the duplicate refusal in `_refuse_duplicate` does not say that nothing was
  created. The words stay: the field is redrawn only on success (`done`); no test of that was found.

## #164 Brand profile
Files: cw/web/app.js
- Done by #193 (pull request #194, `a2b71c0`): on create and edit, a palette, typography or pillar row with its optional field and nothing required stops the
  save, is named, gets the cursor and keeps the text (`halfFilled`, `rowRules` in `brandEditPage`; `tests/test_brand_rows_browser.py`;
  `docs/BRAND_ROWS_ACCEPTANCE.md`). #203 (pull request #206) added `tests/test_brand_rows_required_browser.py`: with one of two required fields the page
  sends, the server refuses, nothing is stored. That closes the first low finding of ECHO on #193; the clipped message at 390 px remains
  (`docs/office/ACCEPTANCE.md`). #193 did nothing on leaving, lost saves or conflicts.
- Source: pull request #116, `e5fc98b`: `brandEditPage`, `bpf*` helpers. `main` changed `app.js` since (#149, #159, #168, #185, #187, #194).
  New from the source: `test_brand_profile_browser.py`, `BRAND_PROFILE_ACCEPTANCE.md`.
- Two text conflicts in `app.js`: at `halfFilled`, and in `brandEditPage`'s row check and submit handler (`git merge-tree`).
- The draft's local row check refuses every incomplete row and sends nothing. That contradicts `tests/test_brand_rows_required_browser.py` and
  `test_other_partial_rows_are_still_judged_by_the_server` (`tests/test_brand_rows_browser.py`); it also moves no cursor, which #193's tests require.
  Keep the check of `main` and port the rest by hand.
- Leave guard: the draft sets `state.guards`, `state.leave` and its own `beforeunload`, not `holdPage`; the guard of #159 on `main` uses `state.leave`,
  `state.guards` and `holdPage`. Whether the draft's handling can use `holdPage` is unknown.
- Usability (LUNA; D2): leaving with typed brand changes must ask first.
- Criterion 1 (half-filled row of each kind): `holds on main` (`halfFilled` and the server's refusal; both brand row modules run here, passed).
- Criterion 2 (edit, leave, return): `open`. `brandEditPage` sets no `state.leave` and no `holdPage`; `route` asks only before a change to another workspace.
- Criterion 3 (lost save answer): `open`. The submit handler shows the raw error, not "uncertain". `api` does not repeat a request by itself.

## #165 Creative Partner offers
Files: cw/web/partner.js
- Source: pull request #80, `c6cbe88`: `offersBlock`, `oc*` helpers. `main` changed the file since (#157, #171, #181). The product file merges without a text
  conflict. The draft changes the `scopeChoice` call in `offersBlock`, not `scopeChoice` or `conversationPanel` themselves (both shared, ORION).
  Behaviour together is unknown. New from the source: `test_offer_continuity_browser.py`, `OFFER_CONTINUITY_ACCEPTANCE.md`.
- Usability (LUNA; CP10): a failed scoped send must show failure or uncertainty. On `main` the `go` call behind "Confirm scope and send" is not caught.
- Criterion 1 (failed offer keeps the choices): `open`. A failed runtime call is stored as a new assistant reply (`send`, `_finish` in
  `cw/conversations.py`), the page redraws, and `offersBlock` shows the context choices only on the latest reply. The proposal offer button stays. By reading.
- Criterion 2 (lost answer): `open`. `offersBlock` has no uncertain state; `api` does not repeat by itself.
- Criterion 3 (double click sends one request): `open`. The offer and more-context buttons are disabled at the click, but "Confirm scope and send"
  (`scopeChoice`) is not, and `cw/conversations.py` has no `request_key`. Probe with `offersBlock` and `scopeChoice` from `main`, stand-in answers, headless
  Chrome: two clicks on the offer button gave 1 request, two on "Confirm scope and send" gave 2. No test of this found.
- Criterion 4 (never widens the shown scope): `holds on main`. `offersBlock` sends `pv.scope`, or widens only after the tick in `scopeChoice`; more-context
  refs are limited by `_requested_refs` (`test_d6_more_context`, `tests/test_f3d.py`) and a scope by `test_c3_scope_refuses_everything_else`
  (`tests/test_w1f_c.py`), both run here, passed. No browser test of the offer path for this was found.

## #166 Specialist runs
Files: cw/web/agency.js
- Source: pull request #64, `4babb3b`: `runsBlock`, `run*` helpers. No commit on `main` changed the file since its merge base. Drafts #68 and #64 merge
  in `agency.js` without a text conflict (`git merge-tree`); after #163 is corrected, merge again. New from the source:
  `test_runs_continuity_browser.py`, `SPECIALIST_RUN_CONTINUITY_ACCEPTANCE.md`.
- Usability (LUNA; D2): a refresh must keep the unsent pasted reply and the model name.
- Criterion 1 (reply survives a refresh): `open`. `load` in `runsBlock` redraws the results, so `runView` makes both fields anew and empty.
- Criterion 2 (late older preview): `open`. `show` in `runsBlock` has no order check.
- Criterion 3 (double click imports once): `holds on main`, by the server: `import_reply` in `cw/runs.py` accepts only a run awaiting a reply, inside one
  transaction (`_tx`); case D5 of `test_g5_replays` (`tests/test_f3e1.py`, run here, passed) gets 201 then 409. The Import button is not disabled.
- Criterion 4 (lost confirmation answer): `open`. The Confirm button stays disabled and `api` does not repeat, but the raw error is shown, not "uncertain".

## Unknown until built
- Whether the source drafts' tests pass, and how the merged drafts behave.
- Each final diff, so its size and whether the gate calls it low risk (`risk` in `office/control.py`).
- Time needed, and use of the plan's allowance.

# PULSE overnight facts, 27 to 30 Dec 2026, all times Singapore (UTC+8), read-only
Sources: gh api REST (elkantongg/content-warrior), claim-lock commit records (branch claude/cw-lock, 410 commits since 26 Dec 16:00 UTC), control.py report (run in /home/user/content-warrior).

## 1. Tasks and PRs (state from issue/pull API)
- #199 open, labels cw:task, cw:direct. #217 open draft, head c8b187d8 (c8b187d808d9), merge ref 3814b052, not merged, gate pending.
- #227 open, labels cw:task, cw:queued (next in queue per report). #228 open PR, head 0928072a (0928072a23d3), merge ref d84f91a9, created 30 Dec 02:11.
- #203 closed 27 Dec 20:35, cw:review. #215 closed 28 Dec 01:47, cw:done.
- #218 closed 29 Dec 17:21, cw:review; PR 220 merged 29 Dec 17:21 by elkantongg, merge b4662085, head 2f2176a7.
- #221 closed 29 Dec 22:39, cw:review; PR 225 merged 29 Dec 22:39 by elkantongg, merge 6dcc5af7, head 6cb2fda3.
- #222 closed 30 Dec 00:00, cw:review; PR 226 merged 30 Dec 00:00 by elkantongg, merge 0f5d55a3, head 1d410bb1.
- PR 224 (grant, #221/#222) merged 29 Dec 18:25 by elkantongg, merge 7ee6fd13, head 793d9749.
- PR 219 (grant, #218) merged 27 Dec 01:41 (17:41 UTC) by elkantongg, merge 2ea5ce1e.
- #223 closed 30 Dec 01:12, cw:done (PR none; drill result). Finished, not accepted (report).
- Report: Office pull requests 1 (#217). Deferred by founder: #163 to #166.

## 2. Claims (claim log, one row per claim, SGT)
- 27 Dec 19:20 | 19:28 | 19:46 | 20:34 | 20:55 | 21:04
- 28 Dec 00:54 | 01:02 | 01:42 | 12:19 | 22:03
- 29 Dec 00:11 | 09:44 | 18:26 (#221) | 21:23 | 22:40 (#222)
- 30 Dec 00:01 (#223) | 01:03
- Newest record (f9dba98c4) holds 36 claim timestamps; this list is the window.
- Attempts per assignment record: #221 2 runs, #222 1 run, #223 2 runs. #218 and #203 runs not recorded in assignment fields.

## 3. Idle and pause stretches over 30 min (pause text in CW-RESUME, and its start = the last office notice before it)
- Pause text measures time since last office activity before the resume; start is the last office notice.
- 27 Dec 19:21 resume: 26 h 39 min (queue empty 26 h 38 min); start: not identified in the notice.
- 27 Dec 20:34 resume: 41 min (queue empty). 27 Dec 00:54 (28 Dec): 3 h 43 min. 28 Dec 01:42: 31 min.
- 28 Dec 12:20 resume: 9 h 31 min; start 28 Dec 02:49 (CW-NOTICE #218, 18:49 UTC 27 Dec).
- 28 Dec 22:04 resume: 8 h 18 min; start 28 Dec 13:46 (CW-RESULT blocked #218, 05:45 UTC).
- 29 Dec 00:12 resume: 1 h 17 min; start 28 Dec 22:54 (CW-IDLE #218).
- 29 Dec 09:45 resume: 6 h 57 min; start 29 Dec 02:47 (CW-IDLE #218, 18:47 UTC 28 Dec).
- 29 Dec 18:26 resume: 8 h 16 min (queued but not started 1 h 4 min, late check); start 29 Dec 10:10 (CW-NOTICE #218 at 02:10 UTC).
- 29 Dec 21:24 resume: 1 h 2 min; start 29 Dec 20:21 (CW-NOTICE #221).
- 30 Dec 01:03 recovery: no sign of life 61 min, start 30 Dec 00:02 (claim 16:01 UTC).
- Cause recorded in all resume notices: no task in the queue, except the 18:26 late check.

## 4. Overlap (claim records and verdict comments)
- Claim history shows one active assignment at a time; no two different assignments overlapped.
- Within #221 (claim 29 Dec 21:23): developer commits 21:25 to 21:58; QA entries 21:28 to 22:04; GHOST FAIL 21:34 (81e2248) and 22:04 (6cb2fda). Lock commits 36471a744, 295287f69, e6d19117f, 5ce549330; issue comments 8184623780, 8187252885, 8188071938.
- Within #222 (claim 22:40): developer and QA/GHOST entries; verdicts in lock record.
- Direct work on #199, #227, #228 from 02:20 SGT 30 Dec (OFFICE-WORK records):
  - #228 QA PASS 0928072: https://github.com/elkantongg/content-warrior/pull/228#issuecomment-8195424077 (02:20). Result: PASS.
  - #228 GHOST: https://github.com/elkantongg/content-warrior/pull/228#issuecomment-8195423755 (02:20). Verdict not yet recorded.
  - #227 developer: https://github.com/elkantongg/content-warrior/issues/227#issuecomment-8195423530 (02:20). Status working; no result yet.
  - #199 product-strategist: https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8195422214 (02:21). Handed to ACE, no verdict.
  - #199 ui-ux-designer: https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8195422737 (02:20). Read-only review, no verdict.
  - #199 systems-architect: https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8195423103 (02:20). Read-only review, no verdict.
  - #199 project-lead: https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8195422817 (02:20). Seven reviews given out, no verdict.
  - #199 qa-engineer: https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8195437462 (02:20). Acceptance matrix, state reviewing, no verdict yet.
  - #199 operations (PULSE): https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8195423788 (02:21). Facts file, done.

## 5. Limits (control.py report, measured 30 Dec about 02:30 SGT)
- 5 h: 4 of 6 runs. 24 h: 6 of 16. 168 h: 36 of 66.
- Next slot free-up times: not measured.

## 6. Workflow runs since 27 Dec
- failure: none found. cancelled: cw-timer 29 Dec 22:40 SGT (14:40 UTC, 52543704442), 30 Dec 00:01 (52558807953), 01:03 (52570389204).
- cw-watch scheduled runs: 9 since 27 Dec (first 27 Dec 10:46, last 29 Dec 18:43 SGT). Gaps: 253 to 670 min (4 h 13 min to 11 h 10 min); last eight: 435, 412, 268, 253, 432, 670, 416, 470 min.
- Stale or stuck: none reported (report: Blocked 0, Waiting for founder 0).

## 7. Notices to founder (github-actions and office; counts in comments since 26 Dec 23:00 UTC)
- CW-NOTICE 11, CW-DONE 2, CW-IDLE 10, CW-RESUME 12, CW-RESULT 17 (comment counts, not de-duplicated).
- Recovery: https://github.com/elkantongg/content-warrior/issues/223#issuecomment-8193244355 (01:03 SGT 30 Dec)
- Resume after recovery: https://github.com/elkantongg/content-warrior/issues/223#issuecomment-8193261413
- Refused: https://github.com/elkantongg/content-warrior/pull/207#issuecomment-8119529808 (27 Dec 19:45 SGT; cloud guard refused a CW-REPORT PULSE comment on #204)
- Blocked: https://github.com/elkantongg/content-warrior/issues/221#issuecomment-8185301115 (29 Dec 20:21 SGT)
- Done: https://github.com/elkantongg/content-warrior/issues/216#issuecomment-8125888445 (28 Dec 01:11 SGT)
- Idle: https://github.com/elkantongg/content-warrior/issues/193#issuecomment-8112391185 (27 Dec 12:59 SGT)
- Resume: https://github.com/elkantongg/content-warrior/issues/203#issuecomment-8119086524 (27 Dec 19:21 SGT)

ACE's note: state of 02:30, before #228 was merged. The longest gap of GitHub's own schedule differs from ORION's count (470 or 670 against 470 minutes, other time window); use `orion.md`. Not every row was checked by a second reader.

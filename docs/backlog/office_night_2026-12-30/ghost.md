# GHOST audit for #199 (cost, privacy)
Read 2026-12-29 about 18:20-18:30 UTC. origin/main 0f5d55a. Criteria: https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md
B = https://github.com/elkantongg/content-warrior

| ID | Requirement (short) | Opened | Verdict | Remains, who |
|---|---|---|---|---|
| A11 | No paid service/key/runner; usage credits off; page: no library/3D, <150 KB, idle drawing off, <=60 calls/h | B/tree/main/.github/workflows ; https://elkantongg.github.io/content-warrior/ ; drill1.jsonl, night1.jsonl | unverified | Credits setting: founder (last recorded off 2026-12-26, ACCEPTANCE line 201). All else passed below |
| F4 | Merge policy written; CW_AUTOMERGE on only after the founder merged it; all PRs read first; each gate condition has a failing test; nothing loosened | B/blob/main/docs/office/CHARTER.md (l.107) ; B/pull/196#issuecomment-8103321025 ; gate logs 27 Dec 04:57 (off), 18:49 (on) | unverified | Switch order and written policy hold. I did not re-run the removal tests: ECHO/GHOST if fresh proof wanted |
| F9 | Three tasks need no founder computer; no paid service/runner/credits; plan use before and after recorded | B/pull/217 (head c8b187d8), ACCEPTANCE "Three assignments in a row", lines 112-114 | pass (was fail) | #217 is not merged, so the record is not on main: founder |
| G12 | Talk only in founder's Claude account; public repo/page get only approved assignment text | public records last 24 h ; B/commit/bdf0817b2 | fail (was unverified) | Draft texts were public before approval. ACE: publish task texts only after approval. Founder: decide whether to accept this once. Account storage and tests clause still unchecked |
| G13 | No paid service/key/runner/credits; page <=60 calls/h | workflows ; jobs of 24 h ; drill1.jsonl, night1.jsonl | pass (repo and page) | Credits: founder, as A11 |
| G14 | Talking, meeting, handover, work run with that computer off | B/blob/main/docs/office/CHARTER.md (l.51) ; comment 8127500176 | unverified | Design passes: GitHub and cloud only. No observation with the computer off (that comment shows no dependency, not power off). Founder: computer off, one talk and one meeting |

## Workflows and runners
- 6 workflows: only ubuntu-latest and ubuntu-24.04; no repository secrets, only github.token; actions pinned by commit; repository public; jobs refuse private.
- 24 h: 221 runs; 135 jobs with a runner label, all those two (9 without a runner group).
- cw-timer waits in an environment (free on public repositories). CW_AUTOMERGE and CW_OFFICE: on.
- Billing, cache use and account settings: not readable here.

## Page
- Published index.html, page.js, model.js, scene.js, board.css equal origin/main byte for byte. ledger.json differs by design (built).
- 138,843 bytes with ledger.json (limit 150,000). Risk: the size test (office/test_office.py:3054) leaves ledger.json out, and the ledger grows; about 11 KB headroom. Fix: count or cap it (NEO).
- Three local scripts, strict CSP, no library. Hidden-page and idle stop: seen in scene.js code, not measured live.
- drill1 (117 min): 106 page calls to api.github.com, most in any 60 min 55. night1 (only 47 s at reading time): 5. Both under 58.
- 81 + 3 limit refusals (shared address) were answered by the observer's own logged-in GET; those are observer calls, not page calls. $0.

## Public records, last 24 h
- Read: 75 issue/PR comments, 11 issues/PRs, 0 review comments, all commit messages and patches (ledger.json excluded). Pattern search for keys, emails, home paths, phone numbers: no key, no home path, no phone number.
- Not scanned: Actions logs (two gate logs read for one variable), attachments, images, older records.

## Share of runs (claim history, claude/cw-lock, at 18:22 UTC)
| Window | Used | Limit |
|---|---|---|
| 5 h | 4 | 6 |
| 24 h | 6 | 16 |
| 168 h | 36 | 66 |
Since 22:00 SGT: 3 claims; since 00:00 SGT: 2. Claims count office runs only; direct work and the plan's real allowance are not in them.


## Corrections (after the first report)
- F9, first verdict: fail, "no plan use before/after record found". I searched main and issue comments, not #217. Line 114 records: before the first release, week 17%; after attempt 2, 5 hours 35% and week 22%, other work included; usage credits off both times. Line 112: nothing dispatched, prompted, approved or merged by hand. Now pass. Note: no 5-hour figure for "before". Founder plan figures are as recorded, not re-read by me.
- G12, first verdict: unverified. bdf0817 (committed 2026-12-29 17:45 UTC, 01:45 Singapore) carried the draft texts to a public branch. Approval in chat came at 01:50-02:00 Singapore (reported by the coordinator, which puts the gap at about 20 minutes; the commit time gives 5 to 15; the chat is not readable here). Approval is real but later than publication, and G12 requires approval of what the repository receives. Now fail. No secret or client data was in it.

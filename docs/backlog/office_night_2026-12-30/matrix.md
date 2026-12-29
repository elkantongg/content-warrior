# Acceptance matrix for #199 (ECHO, 2026-12-29 18:30 UTC, origin/main 0f5d55a, #217 head c8b187d)

Wording judged as it stands in `docs/office/ACCEPTANCE.md`; #217 changes no criterion. Links were read through GitHub's interface or the published address. Stand-in rows rest on the `cw-tests` run of 1d410bb and earlier verdicts; no long suite repeated.

pass: 21; fail: 8; unverified: 14
fail: A4, F6, F11, G1, G2, G8, G12, G17
unverified: A2, A11, F1, F2, F8, F10, G4, G5, G6, G9, G10, G14, G16, G18

| ID | Requirement | Evidence | Kind | Verdict | What remains, who |
|---|---|---|---|---|---|
| A1 | Each of eight did real work with record and result | [#175 comment](https://github.com/elkantongg/content-warrior/issues/175#issuecomment-8033670529) | repository record | pass | - |
| A2 | Founder opened living office; eight clickable, no errors | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | founder | unverified | Founder: own look in Chrome and say so |
| A3 | Scene, card, records agree: tests and one live task | [#199 comment](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221) | live, stand-in | pass | Short work between readings is not shown |
| A4 | Click opens filled-in chat form; one round ACE, PULSE | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md), [page.js](https://github.com/elkantongg/content-warrior/blob/main/office/board/page.js) | founder, repository record | fail | As worded: no filled-in form; replaced by permanent conversations (G19). Founder accepts or changes |
| A5 | Queue to hand-off without any founder message | [#175 comment](https://github.com/elkantongg/content-warrior/issues/175#issuecomment-8033673524) | repository record | pass | - |
| A6 | Gate conditions tested; one auto merge, one stays open | [#181](https://github.com/elkantongg/content-warrior/pull/181), [#182](https://github.com/elkantongg/content-warrior/pull/182) | repository record | pass | - |
| A7 | Interrupted run retried once after 60 minutes, then blocked | [#183 comment](https://github.com/elkantongg/content-warrior/issues/183#issuecomment-8040513114) | live | pass | - |
| A8 | One decision, blocked and works-again notice arrived | [#183 comment](https://github.com/elkantongg/content-warrior/issues/183#issuecomment-8038903531), [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | founder | pass | Rests on founder confirmations as recorded |
| A9 | Fresh run answers three founder-decision questions with files | [#175 comment](https://github.com/elkantongg/content-warrior/issues/175#issuecomment-8033182667) | repository record | pass | - |
| A10 | Silent rule in every agent; long records refused | [cw-tests, 267 OK](https://github.com/elkantongg/content-warrior/actions/runs/52551229907) | stand-in, repository record | pass | - |
| A11 | No paid service; credits off; page limits, 60 calls | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | founder, live | unverified | Founder: confirm usage credits off. NEO: size test omits ledger.json (GHOST note, not re-measured by ECHO) |
| A12 | One low-risk task reaches main without founder action | [#193 comment](https://github.com/elkantongg/content-warrior/issues/193#issuecomment-8088901310) | repository record | pass | - |
| A13 | Task runs and next starts with founder computer off | [#195 comment](https://github.com/elkantongg/content-warrior/pull/195#issuecomment-8099768447) | repository record | pass | Power log not re-read by ECHO |
| F1 | Each A criterion has fitting evidence or stated not met | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | repository record | unverified | ACE: #217 evidence must state A2, A4, A11 as they stand |
| F2 | Page open before queue to end; two colleagues; 7 minutes | [#199 comment](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221) | live | unverified | ACE: task 9 after 8 is published; ECHO observes |
| F3 | At most 60 calls an hour: storage, tabs, reloads | [#196 comment](https://github.com/elkantongg/content-warrior/pull/196#issuecomment-8103321025) | stand-in | pass | Over six storage-less tabs pass 60 (outside the wording) |
| F4 | Merge policy written first; all PRs read; gates tested | [#196 comment](https://github.com/elkantongg/content-warrior/pull/196#issuecomment-8103321025), [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | repository record, stand-in | pass | - |
| F5 | Three queued tasks reach main by themselves, founder told | [#209 comment](https://github.com/elkantongg/content-warrior/issues/209#issuecomment-8120818095), [#210 comment](https://github.com/elkantongg/content-warrior/issues/210#issuecomment-8120989652), [#211 comment](https://github.com/elkantongg/content-warrior/issues/211#issuecomment-8121121208) | repository record | pass | Record of the row is only in #217: founder |
| F6 | Long pause explained; notices name cause; standstill told once | [#221 comment](https://github.com/elkantongg/content-warrior/issues/221#issuecomment-8182406990) | repository record | fail | Notice named 'a late check' for #221; it had been refused (17:22 SGT) until the grant merged (18:25). causes() knows no refusal. NEO |
| F7 | All eight recorded in one task; three cite rules | [#209 comment](https://github.com/elkantongg/content-warrior/issues/209#issuecomment-8120515012) | repository record | pass | NOVA's text was posted by ACE |
| F8 | Founder confirmed arrival of all five notice kinds | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md), [#211 comment](https://github.com/elkantongg/content-warrior/issues/211#issuecomment-8121128311) | founder | unverified | Founder: confirm completion and standstill notices |
| F9 | No laptop step, no paid use; plan use recorded | [#217 diff](https://github.com/elkantongg/content-warrior/pull/217/files) | repository record | pass | Same basis as GHOST: #217 head c8b187d, ACCEPTANCE lines 112 and 114. On main only after #217. No 5-hour figure from before |
| F10 | Listed public addresses readable without login, newest state | [RECORDS](https://github.com/elkantongg/content-warrior/blob/main/docs/office/RECORDS.md) | live | unverified | Both Actions pages answered 403 from this session; founder or an outside reader opens them |
| F11 | Real states only; all eight compared in three tasks | [#227 comment](https://github.com/elkantongg/content-warrior/issues/227#issuecomment-8195423530), [claim history](https://github.com/elkantongg/content-warrior/commits/claude/cw-lock) | live | fail | NEO held the claim of #227 and the page said waiting for ACE. Part 5 also unproved. NEO, then ECHO |
| G1 | Room, panel, briefing agree, outside work included; unknowns | [#227 comment](https://github.com/elkantongg/content-warrior/issues/227#issuecomment-8195423530), [#228 comment](https://github.com/elkantongg/content-warrior/pull/228#issuecomment-8195432224) | live | fail | Surfaces agree (56 of 56) but with wrong states: NEO holder shown waiting; verdicts on #228 not counted. NEO |
| G2 | Briefing gives objective, parts and true reason when idle | [#199 comment](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221), [#227 comment](https://github.com/elkantongg/content-warrior/issues/227#issuecomment-8194601165) | live | fail | Task #227 (NEO), then ECHO observes |
| G3 | Replay shows records only, marked not live, one press back | [#199 comment](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8193952221), [cw-tests, 267 OK](https://github.com/elkantongg/content-warrior/actions/runs/52551229907) | live, stand-in | pass | - |
| G4 | Each of eight answers, remembers; one real round each | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | founder | unverified | Founder: one round with each of the eight |
| G5 | Meetings and mentions use separate real runs; resumable | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | founder | unverified | Founder: one meeting |
| G6 | Meeting outcome; only approved items become tasks | [ACCEPTANCE](https://github.com/elkantongg/content-warrior/blob/main/docs/office/ACCEPTANCE.md) | founder | unverified | Founder: approve one assignment from a meeting |
| G7 | History answers what, why, who, when from records | [#200 comment](https://github.com/elkantongg/content-warrior/pull/200#issuecomment-8114604718), [ledger](https://elkantongg.github.io/content-warrior/ledger.json) | repository record, stand-in | pass | - |
| G8 | Founder decisions stand out at top, only when needed | [#227 comment](https://github.com/elkantongg/content-warrior/issues/227#issuecomment-8194601165) | live | fail | At 18:26 UTC GitHub had asked the founder (grant #228) and the page said 'Nothing needs you'. NEO: now in #227 point 1 |
| G9 | Failed, old, refused or broken replies say so; input kept | [cw-tests, 267 OK](https://github.com/elkantongg/content-warrior/actions/runs/52551229907), [#201 comment](https://github.com/elkantongg/content-warrior/pull/201#issuecomment-8115080021) | stand-in | unverified | Page readings covered; reply and input part has no proof in Claude conversations. Founder, ECHO |
| G10 | No message sent twice; outcome creates tasks once | [#201 comment](https://github.com/elkantongg/content-warrior/pull/201#issuecomment-8115080021) | stand-in | unverified | Stand-in proof was for the retired page; control.py refuses equal titles. ECHO |
| G11 | Five widths: no sideways scroll, all reachable, no errors | [page sources on main](https://github.com/elkantongg/content-warrior/tree/main/office/board) | stand-in | pass | ECHO own Chromium run, 5 widths, 15 states each; no real screen reader, one record snapshot |
| G12 | Public gets only assignment text founder saw and approved | [commit bdf0817](https://github.com/elkantongg/content-warrior/commit/bdf0817b23112e99ca47b2172f3f05cb3b0c329e) | repository record | fail | Draft task texts, marked proposed, were pushed to a public branch. ACE: publish after approval. Founder decides on this case |
| G13 | No paid service or credits; at most 60 calls | [#228 comment](https://github.com/elkantongg/content-warrior/pull/228#issuecomment-8195432224) | repository record, live | pass | Credits setting: see A11 |
| G14 | Talk, meet, hand over, work with founder's computer off | [#199 comment](https://github.com/elkantongg/content-warrior/issues/199#issuecomment-8127500176) | repository record | unverified | Founder: computer off, one talk and one meeting |
| G15 | Three assignments in a row (F5) | [#211 comment](https://github.com/elkantongg/content-warrior/issues/211#issuecomment-8121121208) | repository record | pass | See F5 |
| G16 | ECHO and GHOST pass each package and C whole | [#201 comment](https://github.com/elkantongg/content-warrior/pull/201#issuecomment-8115080021) | repository record | unverified | C as a whole not yet passed. ECHO, GHOST |
| G17 | Set page order; panel shows name, purpose, status, time only | [index.html](https://github.com/elkantongg/content-warrior/blob/main/office/board/index.html), [page.js](https://github.com/elkantongg/content-warrior/blob/main/office/board/page.js) | repository record | fail | Work History now last, panel adds next action and task (changed by #221). Founder accepts the change in words |
| G18 | Page follows two reference pictures; differences listed | [DESIGN](https://github.com/elkantongg/content-warrior/blob/main/docs/office/DESIGN.md) | founder | unverified | Founder judges. ACE: DESIGN.md still describes the old panel |
| G19 | Permanent conversations; boardroom trial passes points a to f | [#202 comment](https://github.com/elkantongg/content-warrior/pull/202#issuecomment-8118752976) | repository record | pass | Rests on ECHO's earlier check; session log not re-read |

## Verdicts changed or added after the first version (18:30 UTC)

| ID | First | Now | Reason |
|---|---|---|---|
| F6 | pass | fail | First verdict rested on tests and the empty-queue notice; the #221 notice names a wrong cause |
| G11 | unverified | pass | Five widths checked by ECHO on origin/main |
| G1 | unverified | fail | Live work outside the queue now observed; wrong states found |
| F11 | unverified | fail | Same observation |
| F9 | pass | pass | Basis confirmed to be the same lines as GHOST's |

## Observation for G1 and F11 (night1.jsonl, 18:20 to 18:39 UTC, stand-in none, helper readings)

| Record (UTC) | Who, task, state | Seen | Lag s |
|---|---|---|---|
| 18:20:23 | ACE #199 working | 18:26:12 | 349 |
| 18:20:24 | NEO #227 working | 18:26:12 | 348 |
| 18:20:55 | ECHO #199 reviewing | 18:26:12 | 317 |
| 18:29:32 | ECHO #199 new note | 18:32:12 | 160 |
| 18:30:29 | NEO #227 testing | 18:32:12 | 103 |
| 18:33:04, 18:33:22 | NEO holds claim of #227, building, planning | 18:35:12 as waiting for ACE (still at 18:39) | wrong state |
| 18:20 to 18:24 | ORION, LUNA, NOVA, PULSE on #199, GHOST on #228, working | not shown: ended before the next full reading | - |

Three were shown at work at once (ACE, NEO, ECHO). Panel evidence link addresses were not logged.
Disagreements: (1) NEO's finished direct record of 18:33:34 is newer than its claim record, so `status()` in model.js shows the holder as planned and waiting, and ACE waiting for NEO. (2) GHOST and ECHO passes on #228 (18:20) are not deliveries on the page: its branch is not `office/` or `claude/cw-task-`; GHOST showed as available with no assignment.

ACE's note: disagreement (2) has another cause. NEO reproduced it: GHOST's own finished record, written after the verdict, hid it; the branch name plays no part. The verdicts of the rows are unchanged.

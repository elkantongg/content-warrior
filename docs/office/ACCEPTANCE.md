# Operational acceptance of the office

Founder's directive of 2026-12-24: build the team first. Criteria fixed on 2026-12-24 before the work they judge was built or run; they are not changed after results are seen.
States: open, failed, technically verified (by ECHO or by GitHub's own record), accepted (founder only). Untested means open. Failed attempts stay in the table.

## Criteria
| # | Founder's criterion | Passes when | Checked by |
|---|---|---|---|
| A1 | All eight fulfil their responsibilities | Each of the eight has done one real piece of work in its field in a cloud run, with its own record and a result on GitHub: ACE brief and hand-off, NEO commit, ECHO verdict, ORION design ruling, LUNA design review, NOVA priority ruling, GHOST security and cost audit, PULSE operations check | claim history and issue |
| A2 | Living office in the founder's Chrome | The published page shows the isometric office with eight people and desks, a meeting table and a lounge; each person opens by click and by keyboard; no page error; the founder has opened it | ECHO, founder |
| A3 | Activity reflects real execution | For every state the scene, the card and the record agree, in tests with a stand-in GitHub and once live from start to end of a real task; an old or unreadable record never moves anybody | ECHO, live run |
| A4 | Speaking to each employee in ordinary words | Clicking each of the eight opens a chat form with that employee's name filled in; the permanent address per employee is kept; the founder confirms one round with ACE and one with PULSE | ECHO, founder |
| A5 | Delegation and handover by itself | One task goes from the queue through ACE, NEO and ECHO to its hand-off with no message from the founder | claim history |
| A6 | Safe automatic merge | Tests cover every condition in the charter, each refused when missing; ECHO passes the rule; then one real low-risk change merges by itself and one consequential change stays open | ECHO, GitHub |
| A7 | Interrupted work recovers | A real interrupted run is taken up again after 60 minutes without duplicates, once; then blocked | live run, tests |
| A8 | Notices reach the founder | One of each kind arrived: decision, blocked, works again | founder |
| A9 | Knowledge persists | A fresh cloud run answers three questions about founder decisions from the repository alone, correctly and with the file named | PULSE and NOVA in A1's run |
| A10 | Silent protocol | Every agent file carries the rule; records over the limit are refused; the notes of the acceptance run contain no conversation | tests, ECHO |
| A11 | Cost and resources | GHOST finds no paid service, key or paid runner; usage credits are off in the founder's settings; the page: no library, no 3D engine, under 150 KB in all, no drawing while hidden or while nobody moves, at most 60 GitHub calls an hour | GHOST, ECHO |
| A12 | Real assignments without the founder | After A6 is on, one low-risk task finishes from queue to `main` with no action by the founder | GitHub |
| A13 | Independent of the founder's computer (added by the founder, 2026-12-25) | A task goes from the queue to its hand-off and the next one starts while that computer sleeps or is off; no step waits for a session, script or timer on it | power log of the computer against the claim history, tests |

## Order of work
| # | Work | Who | Needs |
|---|---|---|---|
| 1 | Hold new product tasks; tasks 161 and 169 reach their hand-off | ACE | – |
| 2 | Merge rule, silent rule, these criteria | ACE, checked by ECHO | – |
| 3 | Living office page and `DESIGN.md` | ACE builds from LUNA's rules, checked by ECHO | – |
| 4 | Acceptance run in the cloud with all eight | ACE | 2, 3 merged |
| 5 | One real low-risk task to `main` by itself | ACE, NEO, ECHO | 2 merged, `CW_AUTOMERGE` on |
| 6 | Hand the evidence to the founder | ACE | 1–5 |

## What Claude supports for the eight contacts (checked 2026-12-24)
Chatting inside the page would need Anthropic's paid API or a server, which the founder excludes. The supported way at no extra cost is a chat in the founder's own Claude account: `claude.ai/code` accepts a filled-in first message and repository in its address,
and an existing chat keeps its own address. So each employee has one button: it opens the kept chat, or a new one addressed to that employee. The message is sent by the founder, never by the page.

## Final operational completion (founder, 2026-12-27)
The founder does not accept the office yet: one successful trial shows that autonomous delivery is possible, not that it is dependable. A1 to A13 stay as they are; these come on top. Fixed before any of the work they judge. #163 to #166 stay on hold until the founder accepts.
| # | Founder's objective | Passes when | Checked by |
|---|---|---|---|
| F1 | Every open criterion closed | Each of A1 to A13 has evidence that fits its own wording, or stands here as not met with the reason | ECHO |
| F2 | Live task on the page | One published page, open from before a task is queued until after its end, shows the claim, at least two colleagues at work and the finished task; each state no later than 7 minutes after GitHub's record of it. The founder's own look (A2) is separate | page log against GitHub, ECHO |
| F3 | GitHub limit | In a browser, with a stand-in for GitHub and one hour of page time: at most 60 calls an hour in all, with storage kept and refused, one tab and three tabs, and with a reload every minute | ECHO |
| F4 | Ongoing merge policy | Written in the charter; `CW_AUTOMERGE` is `on` only after the founder merged that text. Before that, all open pull requests are read with the switch taken as `on`: none may merge. Every condition of the gate still has a test that fails without it. No rule, limit or founder's approval is loosened | ECHO, GHOST |
| F5 | Continuous work | Three bounded tasks queued at once. For each: started by the office itself, claimed, `cw-tests` green, ECHO's pass, merged by `github-actions`, closed, founder told. Between them no dispatch, prompt, approval, label or merge by hand; the second and third start by themselves within 10 minutes of the merge before. A failed task is kept in the count and the row starts again at one | GitHub's records, ECHO |
| F6 | The 12 h 10 min pause explained | Cause shown from the records, and told apart from: a start nobody answered, the share of runs used, too many open reviews, a real block. The notice after a pause names the cause. A standstill nobody can avoid is told to the founder once, with its cause | tests, one live notice, ECHO |
| F7 | All eight at work | In one of the three tasks each of the eight has a record in the claim history and a result on GitHub in its own field; at least three state a founder decision or rule from the repository with its file; notes are records, not conversation | claim history, ECHO |
| F8 | Notices arrive | GitHub writes a mention for a completion, a block, a recovery, a decision and a standstill; the founder has confirmed the arrival of each kind once | GitHub, founder |
| F9 | Laptop and cost | The three tasks leave no step to the founder's computer; no paid service, key, paid runner or usage credits; plan use before and after is recorded | GHOST |
| F10 | ChatGPT can read the records | One file lists public addresses of the authoritative records; each is read without a login and without running scripts, and contains the newest state. That ChatGPT itself opened them is claimed only if the founder saw it. No link from ChatGPT to Claude is claimed | ECHO, founder |
| F11 | The page shows real activity (founder, 2026-12-27) | (1) Work outside the queue leaves a record on GitHub: who, on which task or pull request, state, note, time. The page shows it with assignment and age. (2) Idle, working, testing, reviewing, waiting, blocked, completed, quota-limited, unknown and stalled are told apart, each only by a record or by its age; an open office change on which nobody is recorded shows as unknown, never as idle. (3) A decision is listed for the founder only when ECHO passed the present commit and nobody is still recorded at work on it, or when GitHub's account asked the founder. (4) Still at most 60 GitHub calls an hour, no new service, no words of strangers. (5) In each of the three tasks of F5 ECHO compares all eight people on the page with the records at least once and posts the result | tests, ECHO, GHOST |

## The approved office (founder, 2026-12-27, second directive)
The founder approved the final interface and functions and asks for three work packages: A interface and visibility, B communication and meeting room, C acceptance of the whole. A1 to A13 and F1 to F11 stay; evidence that still fits is reused. Fixed before any of the work they judge. Design: `docs/office/DESIGN.md` (A), `docs/office/TALK.md` (B).
| # | Founder's criterion | Passes when | Package | Checked by |
|---|---|---|---|---|
| G1 | Displayed activity reflects genuine work | F11 still holds on the new page; the room, the panel and the briefing name the same people, tasks and states in every tested reading, work outside the queue included; missing or old records show as unknown | A, C | tests, ECHO live |
| G2 | The briefing follows changing objectives | It names the present objective, what it is for, each participant's own recorded part, who rests or waits, the last verified accomplishment and the time of the reading. When the objective changes or ends, the next reading shows the next one and the old one stands in Work history. With nothing under way it gives the true reason: dependency, allowance, founder's decision, recovery, or no eligible task. No AI is used for it | A, C | tests, ECHO live |
| G3 | Replay shows real events | Only recorded entries, marked as not live, one press back to live | A | tests, ECHO |
| G4 | The founder can talk with each employee | Each of the eight, chosen from one list, answers by a real run of Claude, knows its own role and earlier talk with the founder after closing and opening again, and says so when it does not know; one real round each is on record as done, without its words | B, C | tests with a stand-in, founder |
| G5 | Meetings and mentions are genuine | Each reply is a separate real run of Claude for one employee. A mention reaches the named ones, several mentions all of them; without one ACE decides who speaks; a request for everyone's opinion brings eight contributions. Typing @ alone opens the list of names; there is no other recipient control. History stays and a meeting can be resumed | B, C | tests with a stand-in, founder |
| G6 | Outcomes become authorised assignments | End meeting gives decisions, open questions, assignments with owner, next steps and matters for approval. Only what the founder approves goes on, in one step for all, and appears in the queue as tasks with the right state; a matter for approval never becomes a task by itself; a discussion approves nothing | B, C | tests, one live outcome |
| G7 | Work history is accurate and organised | Every entry answers what, what for, who and when, from records; what no record says is written as not recorded. Days, weeks and months in Singapore time, older ones folded; proof one step away | A | tests, ECHO against GitHub |
| G8 | Decisions stand out and appear only when needed | At the top; only decisions, blocks and risks that are the founder's; nothing that the office repairs itself | A | tests, ECHO |
| G9 | Stale information and failed communication are honest | A failed reading, an old record, a refused, limited or broken reply each say so; no reply is invented; what the founder typed is never lost | A, B | tests |
| G10 | No duplicates | A second press, a reload or a second tab never sends a message twice; an outcome handed over twice creates its tasks once | B | tests |
| G11 | Desktop and mobile | At 1440, 1024, 768, 390 and 360 px: no sideways scrolling of the page, nothing covered, everything reachable by keyboard and named for screen readers, no page error | A, B | ECHO in Chromium |
| G12 | Nothing private in public | Talk and meetings are stored only in the founder's own Claude account; the public repository and page receive only the text of assignments that the founder has seen and approved for it | B | tests, GHOST |
| G13 | No additional cost | No paid service, key, runner or credits; the page still makes at most 60 GitHub calls an hour | A, B, C | GHOST |
| G14 | Independent of the founder's computer | Talking, meeting, handing over and working run with that computer off | B, C | design, GHOST |
| G15 | Three assignments in a row | F5 | C | GitHub's records, ECHO |
| G16 | Independent check | ECHO and GHOST pass the final commit of each package, and C as a whole | A, B, C | their verdicts |
| G17 | The approved layout | Order: attention, room with replay, Happening now, talk and meeting, Work history, roadmap folded, guide. The panel shows name, purpose, status and last working time only, opens at the right in 20 to 25% of the room's width, and closes. Gone: heading and badges at the top, counters, "Tap any agent", profile boxes | A | tests, ECHO |
| G18 | The founder's pictures (added 2026-12-27, after G1 to G17 and before the check) | The page and the meeting room follow the two reference pictures in order, parts, wording and dark look; the room stays as it was, with its tables, chairs and layout. Every difference is listed in `DESIGN.md` or `TALK.md` with its reason | A, B | ECHO, founder |

## Evidence
| # | State | Evidence |
|---|---|---|
| A1 | met in the run | #175, 2026-12-24 12:35–12:58 UTC: a record in the claim history and a result for each of the eight; ECHO found two sampled points per report true |
| A5 | met in the run | #175 went from the queue through all eight to its hand-off with no message from the founder; change #176, merged by the founder. #180: queue to `main` with no message or merge by the founder |
| A6 | met in the trial | ECHO passed the rule (#174, which contains #173 after two failed checks; #177). Live: #181 merged itself, #182 stayed open; see below |
| A9 | met in the run | NOVA in #175, from the repository alone: deferred work, FAILED gates and who approves, each with its file; correct |
| A12 | met in the fifth trial | #193, 2026-12-26: queue to `main` in 21 minutes with no action by the founder; see below. Earlier state, kept: Shown: #180 to its hand-off, and the merge by GitHub's account. Open: one task from the queue to `main` with the switch on all the time and no gate run started by hand (ECHO). #180: queued 14:10, taken up 14:14, handed over 15:00, merged by GitHub's own account at 15:03:32 as `74ab755`, task closed at 15:03:50. The founder allowed the switch for this trial only; it is off again. Second trial, #184: everything ran without a hand from the queue to the verdict, but its change needed the founder, so it did not merge by itself; see below. Still open |
| A13 | met in the fifth trial | #193 ran from claim to merge and notice with the computer switched off; see below. The start of a next task was shown for sleep only (#154, #155), which the criterion accepts. Earlier state, kept: #154 to its hand-off and the start of #155 on 2026-12-23 while the computer slept; see below. Open: a run planned beforehand, the computer switched off, and an automatic merge meanwhile |
| A10 | met | The rule stands in all 8 agent files (`test_silent_work_is_in_every_agent`); records over the limit are refused (`test_records_are_short`); the 22 notes of #175 and the 17 of #193 in the claim history name work, none is conversation |
| A2, A3, A11 | partly | Page live and equal to `main`; it showed #175 with ACE waiting and NEO testing, as in the records. Open: the founder's own look, one live end of a task, usage credits setting |
| A7 | met in the drill | #183, 2026-12-24 UTC, real limit of 60 minutes. Claimed 15:04:50, stopped on purpose at 15:05:00. Started again by the recovery at 16:05:57, claimed 16:06:14, stopped again at 16:06:22. Blocked at 17:07:14 and not started a third time. The claim history shows two claims, one after the other, never two holders. Limit of this proof: both runs stopped before any work, so it shows the restart and the block, not half-finished code being carried on |
| A8 | met, over two tasks | Decision: the e-mail for #161 on 2026-12-24, confirmed by the founder (`PILOT.md`, V5). Recovery and blocked: On #183: started again (comment 16:06:01 UTC), works again (16:06:49), blocked (17:07:17). The founder confirmed on 2026-12-25 that all three emails arrived, at 00:06, 00:07 and 01:07 Singapore time. The third kind, a decision (#184, comment at 17:30:37 UTC): arrival not yet confirmed separately |
| A4 | met, with limits | The criterion asks the founder for one round with ACE and one with PULSE; both were reported. The rest of this row was not reported, is not asked for by the criterion and stays unproved. Founder's own report of 2026-12-25, not observed by anyone else: ACE and PULSE each answered in their role; both conversation addresses are saved in the office page; the saved address of PULSE opens the existing conversation again. Not reported: opening ACE's saved address again; the six other contacts (NEO, ECHO, ORION, LUNA, NOVA, GHOST); the saved addresses in another browser |

**Change #196 (F1, F4, F6, F8 to F11), 2026-12-27.** ECHO passed `a0eddd2` at 21:08:50 UTC on 26 December, with low remarks; GHOST passed it too. Merged by the founder at 04:59:27 UTC as `1acd21a`. First live notice of an empty queue: `CW-IDLE` on #193 at 04:59:51 UTC, 24 seconds later. The switch `CW_AUTOMERGE` stays off until the trial of package C.

**Package A (#197), 2026-12-27.** Built from the approved layout, then changed to the founder's pictures. History from the real records: 36 entries on the first run. GHOST failed `0f672ac` (the history was not rebuilt after automatic merges) and passed `8cebeb0`. ECHO failed `8cebeb0` (page too wide on phones with a decision open; people shown under an objective they did not work on; seven smaller findings); all nine repaired, each with a test. ECHO failed `2502c78`: all nine hold, but the briefing called ACE resting while the room showed ACE waiting or blocked; now every reading that any test makes compares room, panel and briefing for all eight. Further verdicts: on its pull request.

**Package B (#198), 2026-12-27.** The private page exists in the founder's Claude account; its store answers to the owner alone (rule read back from the live page). Rules, failures, double sending and the hand-over are tested with stand-in answers; removed safeguards were noticed by the tests. GHOST failed `4167a6d` (an outcome could come from an app, not from the founder's hand) and passed the repair `aa04583`.
Still open, only in the founder's own account: allowing the page to use Claude, one genuine round with each of the eight, one meeting, one live outcome, and whether the long address from the office page arrives whole.

**The pause of 12 h 10 min (F6), 2026-12-27.** Cause: an empty queue, by order of the founder, not a fault. The office was free from 20:11:32 on 25 December (#191 blocked; founder told 20:11:46). The next task was released by the founder at 08:20:57 and started at 08:21:18, 21 seconds later. #193 stood on hold before that, as did #163 to #166.
Read by the new code from the claim's history and GitHub's label events for all 11 pauses of 30 minutes or more since 22 December; two further starts followed a drill:
| Pause before | Length | Made of |
|---|---|---|
| #142 (22 Dec), #145, #161, #175, #178, #186, #188 (first start), #191, #193 | 5 h 33, 1 h 32, 7 h 57, 1 h 46, 0 h 44, 1 h 31, 6 h 46, 8 h 10, 12 h 10 | Nothing in the queue for all but at most a minute |
| #154 (23 Dec) | 15 h 57 | 13 h 45 nothing queued; 2 h 11 queued but not started, before `cw-timer` existed (too many open reviews or a late check) |
| #188 (second start) | 7 h 10 | 6 h 38 nothing queued; 31 min until the second call was answered. Why the first got no answer cannot be seen here |
- No pause was made of the office's share of runs. Whether the plan's allowance ever refused a start cannot be read; only the 31 minutes could be that.
- Avoidable and now changed: the notice said "pause" without a cause, which looked like a fault; an empty queue was told to nobody; a merge could wait up to 30 minutes for the next check after the hand-off (now looked at at once); a start without an answer was told after 140 minutes (now after 60).
- Not avoidable: while the queue is empty by the founder's order, nothing runs. After acceptance ACE refills it from `PRODUCT.md`.
- GitHub's own schedule is unreliable: set to every 30 minutes, it ran 9 times in 47 hours. Work under way does not depend on it (`cw-timer`).

**Everybody idle while PR #196 was built and checked (F11), found by the founder on 2026-12-27.** The page read only the claim of the queue. Office changes, checks started by hand and subagents never touch it, so "idle" meant "nobody in the queue works" and said more than it knew. It also listed every open office change as a decision, while ECHO was still checking.
- Repair: `control.py work` leaves and renews a record on the issue or pull request; the page reads it with the comments it reads anyway (still 5 calls). An open office change on which nobody is recorded shows as unknown.
- Read with the new page code against GitHub at 19:21 UTC on 26 December: before a record "Unknown: #196 is open and not ready, and nobody is recorded at work on it"; after ACE's first record "ACE working on #196"; no decision listed.
- Limit: a record is the worker's own statement with GitHub's time. Who does not record is not seen by name. The checks of #196 by GHOST and ECHO before this change left none.
- GHOST on `5960338`: PASS for the repairs; asked for the full wording of the limit on new tests. Done in the charter.

- ECHO on `a9fdcee`: FAIL, twelve findings, on the pull request. Decisive: records written in a cloud session were not seen (GitHub access adds a footer there); ACE shown at work when only others were; up to 295 calls an hour in one tab and 870 in three when the browser's storage is nearly full; a tab without storage and channel never read again; notices without tests that notice their removal.
- Repairs: only the first line of a record counts; ACE answers for the queue alone; every tab keeps its last reading in its history entry and one tab reads at a time where the browser offers a lock; without storage and channel each tab reads every 30 minutes (three tabs: 30 calls an hour, more than six tabs would pass 60); each notice has a test, and 15 of 16 safeguards removed on trial were caught, the sixteenth now too by the test with three tabs; a pause names open reviews only when GitHub recorded them; a call for a task put on hold expires after 20 minutes; an edited pass counts neither for the gate nor for the page.
- Measured with a made-up GitHub, three tabs reloaded every minute, eight sizes of storage: 50 calls in the worst hour. The lock itself needs a real browser: ECHO.

**Merge policy before it is switched on (F4), 2026-12-27.** The gate of this change read all 67 open pull requests with the switch taken as `on`, writing nothing: 67 consequential, none would merge. The variable stays `off` until the founder has merged this text.
- GHOST on `5752734`: FAIL, code reading only. Medium: `on` skipped the ends of a permission (an edited or shortened fail, a notice to the founder); `CW_OFFICE` off did not stop merges; new tests are Python that merges after ECHO's reading alone. Low: a hand-off run could displace the status of an office change; a page opened by a hostile site could be handed a false state where storage is refused. All repaired except the tests: named as a known limit, and ECHO's instructions now demand reading them as code.
- `cw-tests` on `5752734`: failed, 140 run, 1 error. A test of the recovery reached the new notices, which were not replaced by stand-ins; with a login on the Mac it read real GitHub and passed there. It wrote nothing. Corrected.

**Trial of the automatic merge (the founder in chat, 2026-12-24: this one trial only, then off again).** Conditions fixed beforehand: `CW_AUTOMERGE` goes on only after ECHO's pass for the exact commit of #181, all required checks
green together with the present `main`, and the gate's own word that it is low risk; no other pull request can merge; #181 merges by itself; the switch goes off; a consequential pull request that lacks only the founder's word stays open while the switch is on.
- Before the trial: all 68 open pull requests read by the gate without writing. All 68, #181 included, were consequential at that point; #181 only because its task #180 was not handed over yet. None could merge itself. GitHub's own auto-merge is off for the repository.
- #181, first commit `1e4075c`: failed. Its new test could not be loaded the way the cloud loads it (missing module path), so none of its four cases ran there. The gate refused, ECHO failed it and the team repaired the loading fault in `8f617a9`.
- Conditions met at 15:02 UTC, switch still off: ECHO's pass for `8f617a9` (15:00:16); 1,236 tests run, 0 unexpected, together with `6579474`, which was `main` at that moment; the cloud gate's own status "low risk. ready". #181 stayed open.
- Switch on at 15:02:45. ACE's session started the gate runs by hand, also the one with the switch off. The gate looked at #182 (run 51608988785, second attempt, `CW_AUTOMERGE: on`), which had green tests and ECHO's pass and lacked only the founder: consequential, not merged. Then at #181 (run 51610587061): merged at 15:03:32.
- Switch off at 15:03:39. Nothing else merged; the other 68 pull requests are open.
- Weak: before the hand-off the gate says "consequential" because the task is not handed over, and ACE reported that to the founder as the verdict on #180. The gate's reason, its status on the pull request and ACE's instructions now say that it decides after the hand-off.

**Second trial, #184 (the founder in chat, 2026-12-24: one more trial).** Outcome: no automatic merge. A12 is not met by it, and change #185 is not used again to meet it.
- Before: all 68 other open pull requests consequential, none could merge; nothing else queued. Switch on 17:11:32 UTC, task queued 17:11:36, claimed 17:12:04, tests 17:16–17:29 (1,242 run, 0 unexpected), ECHO's pass for `ff69396` 17:30:02, handed over 17:30:17, founder told 17:30:37. Nobody started anything by hand. Switch off 18:04:00. Nothing merged.
- Why it went to the founder: ECHO's pass and the risk rule are separate questions. The only reason given was `cw/web/app.js touches "  //`. The rule `["'`]\s*//` is there to catch an address that starts with `//` inside quotes. In #185 it met the closing quote of `"Saved versions could not be read."` followed by an ordinary comment
  (`// #184: only what was just read`). A false alarm on the safe side: no address is in the change. The gate did what its rule says. The rule is unchanged; narrowing it is the founder's decision, and #185 stays the founder's to merge.

**Independence from the founder's computer (A13, founder, 2026-12-25).** Criterion: a task goes from the queue to its hand-off, and the next one starts, while that computer sleeps or is off; no step waits for anything on it.
- Shown for sleep. The computer's own power log has it asleep on 2026-12-23 from 10:29:21 to 16:57:52 UTC, 386 of 389 minutes. In that time #154 was started by the office (10:46:25), claimed, worked on and handed over (15:47:53), and #155 was started and claimed (15:48:16). All 15 records of the claim history in that window fall in stretches
  of sleep, none in the 3 waking minutes. The work was done by the cloud routine and GitHub's machines, for no extra cost. Read from the logs afterwards, not staged.
- Not shown: the computer switched off (nothing on it took part above, so no difference is expected), and an automatic merge while it sleeps.
- Dependences found: (1) the end of a merge trial hung on a script on the founder's computer. Removed: `CW_AUTOMERGE` can now name one task and a time and ends by itself (`automerge` in `office/control.py`; not yet used live). (2) The founder's decision on a waiting task was offered only in a session on that computer. The same decision works by label on
  github.com; ACE now says so. (3) The office's own changes were made in a session there; from now on they are queued as `office` tasks. (4) Remains: the monitored regression, which is official on the Mac, runs only with the founder's approval and is no part of the office's daily work.

**Third trial, #186/#187: not met.** No merge by the gate; the founder merged by hand at 02:04:51 UTC on 2026-12-25 (10:04 Singapore). Approved by the founder in chat on 2026-12-25, Singapore time. All times below are UTC.
- Before: full regression of `main` `4dbd5c2`, 1,242 run, 0 unexpected (run 51646803154, finished 19:00:21); 67 other pull requests read, none eligible. Variable `#186 until 2026-12-25T00:01Z` set 2026-12-24 19:01:38.
- Run: queued 19:01:37, claimed 19:02:06, `cw-tests` from 19:08:19, ECHO's pass 19:20:42 for `5460e27`, handed over 19:20:54, founder told 19:21:16. Nobody started a stage by hand. No merge: the known false alarm (`""  // #186`). ACE's session had told the founder beforehand that it would not matter; that was wrong.
- Checked against GitHub on 2026-12-25: the regression run and its count, queued, claimed, the test run, the pass, the hand-off (result comment 19:20:52, claim released and label 19:20:54), the notice and the merge agree. Not checkable from a cloud run, so the office's own statement: the variable's value and time, the 67 pull requests, that nothing was started by hand.
- A13 in this trial: the founder's computer slept from 19:06:16 on, apart from short maintenance wakes (its power log; the office's statement). Tests, QA, risk check and notice ran meanwhile; queueing and claim came before. An automatic merge while it sleeps is still open.
- The time limit was never seen by a cloud run after 00:01: the switch was set to `off` at 02:03:13 (office's statement), and GitHub lists no workflow run created between 00:01 and 02:04. Expiry is shown by tests only.

**Comment-aware risk rule and the end of a permission (#188).** Criteria: items A, B and Tests 12–16 of issue #188, fixed there before any code. Changes since the third trial: `office/jsread.py` and the rules in the charter's section Merging. `merge.risky`, limits, workflows and guard unchanged.
| # | Passes when | Result |
|---|---|---|
| 12 | Both real cases are low risk and merge in the stand-in with ECHO's pass, green tests and a one-task permission, not without | met in tests; the full real files of `ff69396` and `5460e27`, read from GitHub, are low risk too (local check) |
| 13 | Comments naming risky words are low; every listed false negative stays consequential | met in tests |
| 14 | Every line of the earlier risky-line test stays consequential, also beside a comment; present `cw/web/*.js` read or reported | met in tests; 16 scripts, 16 read to the end, 0 not sure |
| 15 | Removing each safeguard once makes a test fail | met: 64 removals, 64 caught (local script, not kept in the repository); the line-end safeguard added after GHOST removed once: 23 cases fail |
| 16 | One stand-in gate run for each way of ending and the single notice, run by `cw-tests` | met: `cw-tests` run 51766378285 on `291424f` (merged with `main` `0bf277a`), step `python3 -m unittest office/test_office.py`: 134 run, OK; after GHOST's repair run 51768166940 on `06c8354`: 136 run, OK; after ECHO's finding run 51778103948 on `8f31672`, with the task closed by the merge: 137 run, OK |
- Found while building: a match could begin in front of a comment and hide the code behind it (`/* c */ import x`, also missed by the raw rule), so a line is also searched with its comments blanked. The reader alone gives no proof that a change is safe; GHOST's review and ECHO's own cases are separate.
- GHOST on `93f464f`: FAIL. F1 (high): inside a function `var x`, a line end, then `/[/*]/…; fetch(u) // */]` was read as division and judged low risk, although the call runs; likewise `let x`, `break L` and an address. Repaired: a `/` that could divide after a line end is not sure; 16 of 16 present scripts are still read to the end. F2 (low): a fail deleted, or edited out of its form, after the hand-off can bring a permission back until a notice stands; named in the charter's limits. Both reviews of the new commit are still to come.
- ECHO on `1c6c08a`: FAIL (requirement 7). A pull request that says `Closes #N` closes its task at the merge, and only open tasks were settled, so no notice would follow. Founder merges showed the closing (#184, #178 and six more); that a gate merge closes the same way was not seen. Repaired: tasks closed in the last 7 days and still marked `cw:review` are settled where the gate merged; after a founder merge nothing changes. Also the gate's status now says "not merged" where an ended permission stops it. Run 51777597850 on `11c95a9` failed: 137 run, 1 error, an existing recovery test reached `gh` through the new query; closed tasks are now looked for only where `CW_AUTOMERGE` holds a text, and the test is unchanged. ECHO's look at the new commit is still to come.
- Not seen live: the live end of a permission and the notice after a merge wait for the fourth trial.
- This task's first start (claimed 2026-12-25 02:07:33, blocked 02:13:54): the cloud guard refused every edit under `office/` and `docs/office/` in cloud runs, the only paths this task may change. The founder merged #189 (`0bf277a`, 08:36:10), which opens single files for one task.
- This table was written after the local test runs and before the `cw-tests` run; its criteria are the issue's, which came first.
- The guard in this run: it worked, with no refusal up to this record, the first push included. It checks the edit tools and each push; part of the changes to `control.py` and `test_office.py` was written by script from the shell, which only the push check covers. All are files the grant names.

**Fourth trial, #191 (the founder in chat, 2026-12-26 Singapore time): not met.** Nothing was committed, tested by `cw-tests`, checked by ECHO or merged. All times UTC, 2026-12-25.
- Before: variable `#191 until 2026-12-26T00:49Z` set 19:49:15; the gate's rule read it as true for 191 and false for 163–166. The founder's computer was switched off at 19:53 and started again at 05:14 the next day (its own log).
- Run: queued by the founder from another device 19:57:47, started by the office 19:58:10, claimed 19:58:26, blocked 20:11:30, founder told 20:11:46. Nobody started a stage by hand. This is the first record of dispatch, claim, work and notice with the computer switched off, not only asleep.
- Why: GitHub's copy in the cloud session was on no branch. NEO worked in a second folder (`git worktree`, `/home/user/cw-191`) and left the session's folder like that. The guard looks at the session's folder only, could not name its branch and refused the push (`CalledProcessError`). It did what it is built to do; nobody worked around it. #188 had pushed through the same guard because NEO happened to work in the session's folder; no instruction said so.
- Reproduced with the guard of `main` in a throwaway repository: second folder refused with the same words; the same change in the session's folder on the task's branch allowed.
- Repair: NEO's instructions name the one folder and the exact commands, also for a second start after ECHO; ACE's brief says it too. A test runs those very commands from the instruction file and asks the guard. The guard is unchanged.
- Limit found: with the session's folder on a branch, a push from a second folder is let through although that folder was not looked at. The merge gate still sends office files to the founder. Closing it means changing the guard, which is the founder's decision.
- Permission: ran out by itself at 00:49; no workflow used it. Set to `off` 05:32:39.

**Fifth trial, #193 (the founder in chat, 2026-12-26 Singapore time): met.** Conditions: those of the fourth trial, fixed in the issue before the start. All times UTC, 2026-12-26.
| Condition | Record |
|---|---|
| One new low-risk product task, a permission for it alone | #193; `#193 until 2026-12-26T12:46Z` set 07:46:41. Everything else on hold |
| Computer off from before the claim until the notice | Switched off 07:49, started again 17:30 (its own log). Off, not only asleep |
| No start by hand | The founder queued it from another device at 08:20:57, the one action allowed. GitHub lists no other action by hand |
| Claim, commit, `cw-tests` | Claimed 08:21:35 (label 08:21:38); commit `f1a90aa`, #194 opened 08:26:19; run 51921634276 with `main` `68559f4` finished 08:40:42: 1,260 run, 7 failed, all 7 on the list of known Linux failures, 0 unexpected, 0 skipped |
| ECHO's pass for the exact commit | 08:41:26 for `f1a90aa`; new tests 12/12, without the repair 2/12 |
| The gate's own "low risk", merge by GitHub | Run 51923235208: low risk, no reasons, nothing open. Merged 08:41:45 by `github-actions` as `a2b71c0` |
| Task closed, one notice | `CW-MERGED` 08:41:58, closed 08:42:00. That is the only notice of the merge; 08:22:11 brought the ordinary "works again" |
| Permission ended | `ended(193)`, asked afterwards, says "its change was merged". Two later queue checks (08:41:47, 08:51:51) started nothing. Set to `off` when the founder was back, about 17:50 |
- From the queue to `main`: 21 minutes. This settles A12, and with it the open parts of A13: the computer switched off, a run planned beforehand, an automatic merge meanwhile.
- The gate said "consequential" at 08:26:53 and 08:41:10, before the hand-off, as designed: the task was not handed over yet.
- One run proves the path once; it is no measure of how often it succeeds. Of five trials two merged by the gate: the first (with gate runs started by hand) and this one.
- ECHO's findings, not blocking, go to #164: no test has a row with the optional field and only one of two required fields (the code is right); at 390 px the message is clipped with the already too wide palette row.

**Still open.** Every other row of A1 to A13 has its proof above.
- A2: the founder's own look at the page.
- A3: one live end of a task seen on the page while it happens; #193 ran with nobody looking. The page read afterwards agreed with the records.
- A11: usage credits seen as off by the founder (the app reported them disabled on 2026-12-26). GHOST found no key and no paid service in #175; ECHO found every workflow on GitHub's free standard machines and the repository public (#195).
  Not met in one rare case: where the browser refuses storage and two tabs are open, the page makes 100 GitHub calls an hour instead of at most 60 (GHOST in #175, measured again by ECHO in #195). With storage, or with one tab, it makes 50. It costs nothing; GitHub then refuses readings for a while. Repair it or accept it as a limit: the founder's decision.
- The founder's acceptance of the office as a whole.
**Fourth trial, conditions fixed on 2026-12-25 (to settle A12 and A13 together):** one new low-risk product task; a permission for that task alone; the founder's computer asleep or off from before the claim until the notice; no start by hand; and in the cloud: claim, commit, `cw-tests`, ECHO's pass, merge by the gate, task closed, one notice to the founder, permission ended.

**Failed or weak in the live run.** The page's first reading of GitHub failed once (cause not found; the next succeeded). #168 was reported as tested with the present `main` while GitHub had handed the test run a merge with
an older one (`8ac034c`), and one test machine hung for an hour during an installation. Since then the test run merges the present `main` itself. GHOST: strangers could start or displace office runs; closed in the same change.

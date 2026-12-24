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

## Evidence
| # | State | Evidence |
|---|---|---|
| A1 | met in the run | #175, 2026-12-24 12:35–12:58 UTC: a record in the claim history and a result for each of the eight; ECHO found two sampled points per report true |
| A5 | met in the run | #175 went from the queue through all eight to its hand-off with no message from the founder; change #176, merged by the founder. #180: queue to `main` with no message or merge by the founder |
| A6 | met in the trial | ECHO passed the rule (#174, which contains #173 after two failed checks; #177). Live: #181 merged itself, #182 stayed open; see below |
| A9 | met in the run | NOVA in #175, from the repository alone: deferred work, FAILED gates and who approves, each with its file; correct |
| A12 | partly | Shown: #180 to its hand-off, and the merge by GitHub's account. Open: one task from the queue to `main` with the switch on all the time and no gate run started by hand (ECHO). #180: queued 14:10, taken up 14:14, handed over 15:00, merged by GitHub's own account at 15:03:32 as `74ab755`, task closed at 15:03:50. The founder allowed the switch for this trial only; it is off again. Second trial, #184: everything ran without a hand from the queue to the verdict, but its change needed the founder, so it did not merge by itself; see below. Still open |
| A13 | shown afterwards for sleep | #154 to its hand-off and the start of #155 on 2026-12-23 while the computer slept; see below. Open: a run planned beforehand, the computer switched off, and an automatic merge meanwhile |
| A2, A3, A10, A11 | partly | Page live and equal to `main`; it showed #175 with ACE waiting and NEO testing, as in the records. Open: the founder's own look, one live end of a task, usage credits setting |
| A7 | met in the drill | #183, 2026-12-24 UTC, real limit of 60 minutes. Claimed 15:04:50, stopped on purpose at 15:05:00. Started again by the recovery at 16:05:57, claimed 16:06:14, stopped again at 16:06:22. Blocked at 17:07:14 and not started a third time. The claim history shows two claims, one after the other, never two holders. Limit of this proof: both runs stopped before any work, so it shows the restart and the block, not half-finished code being carried on |
| A8 | recovery and blocked met | On #183: started again (comment 16:06:01 UTC), works again (16:06:49), blocked (17:07:17). The founder confirmed on 2026-12-25 that all three emails arrived, at 00:06, 00:07 and 01:07 Singapore time. The third kind, a decision (#184, comment at 17:30:37 UTC): arrival not yet confirmed separately |
| A4 | founder's part met | Founder's own report of 2026-12-25, not observed by anyone else: ACE and PULSE each answered in their role; both conversation addresses are saved in the office page; the saved address of PULSE opens the existing conversation again. Not reported: opening ACE's saved address again; the six other contacts (NEO, ECHO, ORION, LUNA, NOVA, GHOST); the saved addresses in another browser |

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

**Failed or weak in the live run.** The page's first reading of GitHub failed once (cause not found; the next succeeded). #168 was reported as tested with the present `main` while GitHub had handed the test run a merge with
an older one (`8ac034c`), and one test machine hung for an hour during an installation. Since then the test run merges the present `main` itself. GHOST: strangers could start or displace office runs; closed in the same change.

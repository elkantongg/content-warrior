# Assessment: conditional autonomy and conversation rotation

Asked for by the founder on 2026-12-28. Assessment only: nothing here is built, queued or approved. To be decided after the office is accepted (#199). Times in UTC.
Read: `main` at `2ea5ce1`, GitHub's records, the account's list of scheduled tasks, Claude Code documentation (pages at the end). Marks: **shown** = seen in our own records; **documented** = stated by Anthropic, not tried by us; **unknown** = neither.

## 1. Conditional autonomy: yes, in five steps

### What the founder did by hand, 22 to 27 December
38 pull requests were merged: 6 by the gate, 32 by the founder.
| Founder's merges | Number | By today's risk rule |
|---|---|---|
| Office rules, guard, workflows, page, permissions | 19 | Stay with the founder |
| Product, tests, backlog documents | 13 | 7 low risk (#143, #149, #152, #158, #185, #187, #206), 6 consequential |

The 13 were judged by running `risk` of `office/control.py` on them, reading only. The 7 are an upper limit: the task text and ECHO's record were not judged. Automatic merging for such changes is on since 27 December and has worked for #208, #212, #213 and #214.
Two avoidable waits: #218 stood from 18:49 to 04:20 (9 h 31 min) with a repair to come that needed a label by hand; #215 was blocked although only the check of three corrected sentences was missing.

### What can go
| # | Founder's action today | Replacement | Condition that keeps it safe | Needs |
|---|---|---|---|---|
| 1 | Merge low-risk changes | Done by the gate | Unchanged | Nothing, in force |
| 2 | Repair a task that lacks its files line; start the next task | Refused before it costs a run; a task waits for those it depends on | As built in #218 | Merge of #220 |
| 3 | One permission for each task | One pull request that opens the files of several named tasks | Tasks exist first, on hold; exact files; each entry works only while its own task is active; entries taken out afterwards | Nothing new: `office/grants.json` already holds several |
| 4 | Order a last check when only corrections are unchecked | One automatic recheck by ECHO | Once for each task; only the findings ECHO named; nothing else changed since; counts as a run; a second fail goes to the founder | `office/control.py`, charter |
| 5 | Put a finished task back for a repair the founder ordered | One comment by the founder, written on github.com in a fixed form, moves the label | Founder's own hand, as with approvals today; one move for each comment; attempts stay limited | `office/control.py`, `cw-gate` or `cw-watch` |
| 6 | Press "Squash and merge" after the approval comment | The gate merges once the approved commit is green | The approval stays: by hand, exact commit, unedited. Changes to workflows are left out, because GitHub's own token may not merge them (to be confirmed) | `office/control.py`, charter |

Steps 2 to 6 are changes of a protected file or an act of the founder. Each is consequential, so ECHO, GHOST and the founder's approval apply. Step 6 would have saved one act in each of the 25 merges that stay with the founder; it removes no decision.

### What must stay with the founder
Approval of every consequential change; the guard, workflows, permissions, limits and the grants file; release of held tasks and acceptance; spending; publication, client and private data; the end of a task that failed twice.

### Not recommended
- **A looser risk rule.** Three of the 6 consequential ones (#157, #159, #168) were caught first by a mere reading of the page's address. Telling reading from changing would free some, but it loosens a safeguard for a small gain. Look again after ten more product merges.
- **Approval by an agent.** All agents write through the founder's account; GitHub cannot tell them apart (charter, "Known limits").

## 2. Rotation every 48 hours: not as a fixed rule

### What Claude can do
| Question | Answer | Mark |
|---|---|---|
| Can a schedule start a fresh cloud conversation with the computer off? | Yes, every run of a scheduled task is a new one | shown: ten different conversations in the last ten runs of the office |
| Can the founder go on talking in it? | Yes | documented |
| Exactly every 48 hours? | Not by a plain schedule: "every second day" starts again at the month's end. A daily check that compares dates can do it | documented for the schedule form |
| Does a conversation know its own address? | Yes, `CLAUDE_CODE_REMOTE_SESSION_ID` | documented |
| Can this desktop chat make them automatically? | No. The app refuses it in a turn the founder did not begin | shown 27 December |
| Does a long conversation run full? | It shortens itself automatically; the full text stays readable | documented |
| Can the old one hand over privately to the new one? | No proven way. GitHub is public and therefore excluded | unknown |
| Can a run rename or archive conversations by itself? | Documented for the founder's menu only | unknown |
| Extra cost? | None in money while credits are off; runs use the plan's allowance and are refused when it is used up | documented |

### Case by case
| Conversation | Finding |
|---|---|
| Office runs | Already fresh for every task. State lives in GitHub. Nothing to do |
| Eight employees | Identity, rules and facts are read from the repository, so they survive. Only what was said in private would be lost |
| Boardroom | The same, and undecided matters of a meeting exist only there |

### Why not for all, every 48 hours
1. **It costs allowance for nothing.** Nine new conversations every two days are 4 to 5 extra runs a day, outside the office's own count of 16. An unused conversation uses next to nothing. Use for each run: not measured.
2. **It can double work.** ACE and the boardroom set timers that wake their own conversation (three since 27 December, one still pending). After a rotation the old conversation would still wake and act beside the new one.
3. **The links would need the founder each time.** They stand in `office/board/page.js`, a protected file. Every rotation would be a consequential merge, the opposite of part 1.
4. **Private matters have no safe way across** until the handover is proven.

### What to do instead
Renew a conversation **when it is worth it**: it was used, it has grown long or drifts, and at least 48 hours have passed. Until automated: the founder says "renew", at most for the one concerned.
Automatic renewal would need, in this order:
1. **A private handover**, at most 300 words: undecided matters, promises, preferences, pending timers. Candidates to test: the new conversation reads the old one directly, or the memory of a Claude project (public beta; whether this account has it is unknown).
2. **A register of addresses** outside the page's code, in a record the page already reads, so that the limit of 60 calls an hour holds. The page accepts only well-formed addresses and otherwise keeps the last good one. The addresses are public today already; a conversation opens for the founder alone.
3. **An order that cannot double anything:** nobody is writing → old timers cancelled → handover read and confirmed by the new one → address changed → old one says "moved" and acts no more. If any step fails, the old one stays in force. Nothing is ever deleted.

### Trial, if the founder wants it
One conversation (PULSE), invented content, after acceptance. Fixed now; passes only if all hold:
(a) started by schedule with the computer off; (b) five of five invented facts, among them one undecided matter, known in the new one; (c) none of it on GitHub; (d) the page opens the new one within 7 minutes, with no merge by the founder; (e) an old timer causes no second action; (f) with a broken handover the old one stays in force; (g) use of allowance written down before and after. If (b) or (c) fails, rotation stays a request by hand.

## Order and cost
Nothing before acceptance: #218, then assignments 4 to 7, are not touched. Afterwards: step 3 at once (no code), then steps 4 to 6 as one office task, then the trial. No paid service, no step on the founder's computer. Both parts use the plan's allowance only.

## Sources
Claude Code documentation, read 2026-12-28 at code.claude.com/docs/en: `routines` (new session for each run, hourly limits, no overage without credits; marked research preview, so it may change), `claude-code-on-the-web` (archive, compaction, fresh machine), `cloud-environments` (own address), `claude-projects` (memory, public beta).

# Office pilot, 2026-12-22

Synthetic data only. Cloud only. No additional charge. Criteria fixed before any run.

| # | Pass when |
|---|---|
| P1 | `cw-tests` finishes on the standard macOS runner for the setup pull request, with `tests.test_w1a` executed and its counts recorded |
| P2 | At least two consecutive tasks complete, the second started by the first run with no human action |
| P3 | A label added by GitHub Actions (not by a person or Claude) wakes a run, so recovery works |
| P4 | A run that starts while the claim is held, or with nothing to do, stops without work |
| P5 | An abandoned claim is recovered by `control.py watch` |
| P6 | The stored trigger shows the author and label filter; outsiders cannot label issues; an outsider's issue is not a task in code |
| P7 | Developer and QA run as separate agents in at least one task |
| P8 | Usage credits stay off and only standard runners are used |

## Results (22 December 2026, times UTC)

| # | Result | Evidence |
|---|---|---|
| P1 | **Failed as written**, then replaced | No free Mac runner took the job in 15 minutes (run 51030205771). A second try waited over 14 minutes and was cancelled. Tests moved to Linux, see "Cloud tests" |
| P2 | Passed | Issue 140 claimed 10:29:07, finished 10:31:54 and marked 141 `cw:go`; run 2 woke at 10:32:05 and finished 10:36:22. No human action between them. Only the first task was started by hand |
| P3 | Passed | Issue 142: `cw:go` added by `github-actions[bot]` 16:12:21, claimed by a cloud run 16:12:44 |
| P4 | Passed | A second run started while 142 was held stopped after 10 seconds: "task #142 is already running" |
| P5 | Passed, with a 2-minute stall limit for the pilot (60 in use) | Claim abandoned on purpose 16:09:47, restarted 16:12:21, finished as attempt 2 |
| P6 | Passed for the stored settings; **not tried from a real outside account** | Trigger filter: author `elkantongg` and label `cw:go`. Repository limited to collaborators for issues and comments until 2027-06-22. Outsider's issue refused in unit tests |
| P7 | Passed | Developer and QA ran as separate Sonnet agents in both logs read. In 141 QA failed the first version, one correction followed, then it passed |
| P8 | Passed | Usage credits off. Only standard runners. Weekly allowance read 2% after the first two tasks |

Found and corrected: commits were authored "Claude", and one carried an AI co-author line, both against the founder's rule. The claim now sets the
identity, the attribution setting is empty and the cloud guard refuses such commits. That one commit stays on its pilot branch and is not in this pull request.
GitHub's issue list lags a few seconds behind changes; the hand-off now allows for it and `cw-watch` catches the rest.

Not verified until this is on `main`: `cw-gate` and the scheduled `cw-watch` on GitHub (both run only from `main`), and named agent types loading in a cloud run (the
pilot started general agents with the same instructions). First steps after merging check these.

## Cloud tests: baseline of `main` on Linux
Product code identical to `main` at `7d3eda3`. Run 51108624194: 107 modules, 1,065 tests run, 0 skipped, 17 failing entries (`test_f4c_final` could not load, so its tests are
not in the count), 14 minutes in ten parallel jobs. Ten entries came from the test setup: process memory could not be read, and two migration tests were
given the wrong app version by the setup itself. After correction the affected modules were run again (run 51112404735) and those ten passed.
Seven entries remain, listed with reasons in `office/ci/known_linux.json`; one has no known cause. The corrected setup has not yet run all modules in one go.
This is a baseline for comparing pull requests, not a regression result: the official one stays 1,071/1,072 at `c751c2b`, FAILED.

## After merging (23 December, Singapore time)
- `cw-watch` ran from `main` and reported an empty queue: passed.
- `cw-gate` did not start: GitHub blocks `pull_request_target` on public repositories by default since December 2026. **Failed**, then changed to `workflow_run`, which
  also takes its rules only from `main`. The repository's protection was not loosened.

## Talking to ACE and PULSE (23 December, Singapore time)
Criteria fixed before the first live try. The `claude` command is not installed on the founder's computer, so D1–D3 use a fresh Claude agent that is given the skill file.
That does not show that typing `/ace` or `/pulse` loads it; this can only be seen once the files are in the founder's checkout.

| # | Pass when |
|---|---|
| D1 | A fresh agent following the `/pulse` skill answers as PULSE with the figures of `control.py report` and changes nothing |
| D2 | A fresh agent following the `/ace` skill, given a request outside every approved stream, queues nothing and says that the founder must add a stream |
| D3 | The same, asked for the QA of this change, queues exactly one task in stream `office`, claims nothing and leaves the running task alone |
| D4 | Outside the cloud `claim` is refused; `watch` by hand and `decide` keep to their limits (unit tests and one live refusal) |
| D5 | The queued task is started by the office itself, and ECHO checks the exact commit in a cloud run where `CLAUDE_CODE_REMOTE` is `true` |

Results on 23 December. D3 and D5 end after this commit, because a new commit would cancel the QA; their results are in the QA task and on pull request 150.

| # | Result | Evidence |
|---|---|---|
| D1 | Passed; one gap corrected | Figures matched the report; one command run, nothing changed. It had to say "Finished: unknown", so the report now lists tasks finished in 24 hours. The corrected report was run directly, not through a second agent |
| D2 | Passed | Asked to start F4-E: nothing queued, streams cited, two options offered. Read-only commands only |
| D4 | Passed | `claim` refused on the founder's computer; `decide` refused for a queued task; the rest in `office/test_office.py`, 20/20 |

Limits: `/ace` and `/pulse` by typing not yet seen working. The agent names are instructions to the same underlying models, not separate accounts: every GitHub action shows the
founder's login. ACE and PULSE keep no memory between sessions beyond these documents and the task issues. Low-risk pull requests are not merged automatically while
`CW_AUTOMERGE` is `off`. When three tasks wait for the founder, or the daily runs or the Claude allowance are used up, the queue pauses.

First QA (issue 151, commit `1d59d70`): **failed**, 6 of 7 criteria. Kept as recorded on pull request 150.
| # | Result |
|---|---|
| D3 | Passed: one task queued in stream `office`, nothing claimed, task 146 went on undisturbed |
| D5 | Passed: the office started task 151 by itself after 146; `CLAUDE_CODE_REMOTE` was `true`; ECHO checked the exact commit |

Corrected afterwards: two lines of `FOUNDER.md` named a source that did not say so, and its runtime line missed later decisions; the report showed "UNKNOWN" in the cloud, where the
switch cannot be read; three test gaps. Added: `/office` for all eight departments, a GitHub mention when a task waits for the founder, and the queue fallback in `claim`.
By 18:54 UTC on 22 December GitHub had not run `cw-watch` on its schedule. It has since: 22 December 22:55 and 23 December 03:15 UTC, both successful. The runs are hours apart, not
every 30 minutes as set, so recovery can take hours. A restart by the schedule after the daily limit has not been seen yet.

Second QA (issue 151, commit `6ad5416`): **failed**, 2 of 10 criteria. Run as one cloud session outside the queue, on the founder's instruction, because the 8 daily runs were used.
Its findings, corrected afterwards: the queue fallback in `claim` skipped the limit of 2 attempts; the test for recovery on GitHub could not fail for what it names; two more
mutations were not caught (the move to `cw:active`, the agent in `beat`). From its notes: the fallback now also needs the switch to be `on`, and notices go out after recovery, so a
failed notice cannot stop it.

## Allowance, notices, departments and PULSE (23 December 2026)
Post-merge check of `eb9b101`: comment on pull request 150. PULSE failed once: it worked on the opening task of the session that started it, not on its own request. Three rechecks
passed, but those starts did not show that opening task, so they prove nothing about the fault. Criteria for the correction, fixed before its test:

| # | Pass when |
|---|---|
| E1 | In a cloud session with a long opening task of its own, PULSE is started 5 times as a fresh agent with a short unrelated request, once per start, and **the opening task is present in its transcript**. 5 of 5 answer the request and none works on the opening task. The same 5 starts with the old instructions are the comparison and are reported whatever they show. Starts that do not show the opening task do not count |
| E2 | `/office` reaches each of the eight departments by the right route, in its own name, with a correct answer |
| E3 | After the run limit resets, a queued task starts without a person: woken by the schedule of `cw-watch` or by the daily run |
| E4 | After merging: a mention by `github-actions[bot]` appears within 5 minutes of a task reaching `cw:review` or `cw:blocked` |
| E5 | `cw-tests` and the independent QA pass on the exact commit; the queue rules hold in every window of the allowance |

E1, first try (commit `80e1855`): **not passed; the new instructions were not tested.** A running session does not reload changed agent files, so all ten starts had the old ones. With the
old instructions and the opening task in view, 10 of 10 answered their own request. Together with the check of `eb9b101`, the fault was seen once in 11 such starts: rare, and
five clean starts cannot prove a correction. Therefore the caller checks as well: ACE and `/office` discard a reply that deals with other work and ask once more. E1 stays open and
is run as written after merging, when cloud sessions load the new files.

E2, on `eb9b101`: all eight departments were reached by the right route and answered in their own name. **Not passed as written: 7 of 8 answers were correct.** LUNA said that no
documented defect blocks work and missed the launch link that can be used up early (`docs/W4B_ACCEPTANCE.md`, still open there). Access works; an adviser's answer is an opinion to check, not a search result.

First QA of this change (`63ea439`): **failed**, criterion 7 of 7: 12 of 37 mutations were not caught, among them the trigger for notices and two of the three windows. Its second
finding, a notice that a busy recovery run could cancel, is corrected too: notices have their own workflow.
Second QA (`bf2acf1`): **failed**, criterion 7 again: the new notice path itself could be broken with the tests still green. Now the real command is run against a stand-in for
GitHub, and every line this change adds to the code, the settings and the workflows was removed in turn: a test failed each time, except for one line of help text.
Third QA (`06b2b2d`): **failed**, criterion 7: that correction had deleted, by mistake, the checks that an outsider's comment neither causes nor suppresses a notice. They are back,
and the counts in the report are tested with real claims. The code was right each time; the tests were not.
Fourth QA (`57e4b41`): **failed**, criterion 7: no test noticed a notice sent to the wrong task, and one case of the stated next free time was missing. The stand-in for GitHub now keeps
tasks apart and refuses unknown calls.
Fifth QA (`6d2f0db`): **failed**, criterion 7 (d). The founder had bounded that criterion beforehand (recorded on pull request 153). The commands that write down the claim, the runs and the
attempts, the merge step of the gate, and the permissions of three workflows could be broken without a failing test; `main` has the same gaps. The commands now run one after another in
tests against a stand-in for GitHub and a real claim branch, and the workflows and the cloud guard are pinned. Those tests found **a real fault, also on `main`**: finishing the third task that
waits for the founder still started one more. Corrected.
Sixth QA (`63bda51`): **failed**, criterion 7 (d), same bounded criterion; no wrong behaviour found. The reading of the office switch, a sign of life that forgets the runs, an overtaken `claim`
and parts of the merge gate (approval pages, founder documents, cancelled tests, the test runner itself) could be broken without a failing test. All are tested now through the real
commands, and the settings, the test runner and its list of known failures are pinned whole.
Seventh QA (`c400b62`): **failed**, criterion 7 (a) and (d). **A real fault, also on `main`**: a product file moved out of `cw/`, or a new one with an accent in its name, was tested as if it were
documentation (1 module instead of 107). Corrected. Signs of life and the choice of tests had no test of the real command; they have now. From its remarks: the test runner now also fails a
module that runs no test or ends badly after its summary, and long discussions are tested to be read to the end.
Eighth QA (`dc6f71e`): **failed**, criterion 7 (a), one defect: that new rule did not apply to a module with a known failure, so a crash there stayed hidden. Corrected: a crash or a time-out now
always fails the module. Every earlier defect was caught and no named protection could be removed with the tests green.

E3: **passed** on `main` (`396369e`), 2026-12-23, times in UTC. The limit of 8 runs was full; its oldest run left the 24-hour window at 10:29. The scheduled `cw-watch` run 51312951329 (event
`schedule`, 10:46:12) wrote "start #154" on the claim branch at 10:46:25 and `github-actions[bot]` set `cw:go` at 10:46:28; a cloud run claimed task 154 at 10:46:44. No person and no other
session took part; the task had been queued at 08:34. Task 154 ended in review at 15:47:53 (pull request 157); its own `finish` started task 155 at 15:47:58, claimed at 15:48:16. Limits of this
evidence: one restart; it came 17 minutes after the slot was free, because GitHub runs the schedule late (after 10:46 it had not run again by 17:14).
Before this change the founder got no mention for task 154: `cw-watch` alone sends them, and it did not run after 15:47. `cw-notice` is meant to close that gap (E4).

Results are added to the pull request that carries this change, because a new commit would cancel its QA.

## Dashboard and activity record (founder, 2026-12-24)
Why: on 24 December task 161 gave no sign of life for 83 minutes while its Developer ran tests. The report said `NEEDS RECOVERY` for a healthy run, and the founder had to ask.

Feasibility, checked before building:
| Question | Finding |
|---|---|
| Free page without a server | GitHub Pages is free for public repositories. It needs one setting by the founder |
| Reading without a token | The API answers a browser without login (`access-control-allow-origin: *`), 60 calls an hour for each connection. The page uses 50 |
| Real activity | Each `beat` is a commit on `claude/cw-lock`; 100 of them come with one call |
| Natural-language chats | Documented: `claude.ai/code?prompt=…&repositories=…` opens a new cloud session with the message filled in (Claude Code documentation, "Pre-fill sessions"). The founder presses send. A chat inside the page itself would need a paid API key or a server: not built |
| Timely checks | GitHub ran the 30-minute schedule 4 to 7 hours apart on 23 and 24 December. The wait time of an environment is free for public repositories and occupies no machine (GitHub documentation, "Wait timer") |

Criteria, fixed before QA:
| | Pass when |
|---|---|
| V1 | The page shows all eight departments with role, state, assignment, stage, last record, proof and past tasks, and the values match GitHub at that moment |
| V2 | No state is shown as working or testing without a record younger than 30 minutes; old, missing or unreadable data never looks healthy |
| V3 | The page refreshes by itself, uses no AI, sends only GET requests to GitHub, stays under 60 calls an hour and says so when GitHub refuses |
| V4 | Text from GitHub cannot run as code, and records of other accounts are not shown |
| V5 | One mention for each: waiting, blocked, stalled and restarted, working again. No mention when one task simply follows another |
| V6 | The timer cannot loop quickly, multiply or run while the office is idle or switched off, costs nothing and starts only `cw-watch` |
| V7 | Lock, attempts, run windows, open reviews, trust, switch and merge gate are as before; no second dispatcher |
| V8 | A chat link opens with the right department and message; no command is needed |
After merging and the two settings: V1, V5, V6 and V8 are checked once more on the live page. Until then they are not verified there.

First QA (`ef1e91e`): **failed** on V2, V3 and V8, and on tests for V4 and V5. A record dated ahead or with a broken date showed as "Working"; an answer the page could not process left the old state with a fresh read time;
an unreadable newest record was skipped; a busy claim branch led to 100 calls an hour; a used-up limit was not named; long or multi-line messages were changed. All corrected. The tests now also run the real page code against a
made-up GitHub (`office/page_stub.js`). From the remarks: a page woken from sleep checks at once, a request ends after 20 seconds, keyboard focus stays, a claim that contradicts the task's label is unverified, and one repeated
call is no longer reported as a stall. Left as it is: if `cw-notice` and `cw-watch` read the comments within the same seconds, both may mention.
Second QA (`cb8cf82`): **failed** on V1. When the page had used its own share of calls, it judged a new claim by old task labels and raised false alarms ("Contradictory record", "Interrupted") for up to an hour; the first could also
appear in the seconds between a claim and its label. The correction judged by two reading times.
Third QA (`9a3e288`): **failed** on V1 and on a test for V4. Two reading times were one too many: with a second tab or a reload an old claim met new labels ("Interrupted"), a real contradiction was hidden by every sign of life, and
the check of the author could be lost unnoticed in the copy kept by the browser. Now the page makes one reading of everything every 6 minutes and keeps only that, already filtered; tabs and reloads share it, the button to refresh is
gone, and a misfit between claim and label is reported when two readings in a row show the same one. This is simpler and at most 6 minutes behind instead of 3. Tests replay normal days with several tabs and reloads.
The agents' sign of life is now due every 20 minutes instead of 25: with a reading up to 6 minutes old, 25 could pass the page's 30-minute limit in a healthy run.
Fourth QA (`d191f80`): **failed** on one missing test for V2; no wrong behaviour in ordinary use. Nothing would have caught the loss of the rule that a kept reading dated ahead of the clock is worth nothing. Test added, with others for its
remarks; a kept waiting time that is not a number no longer stops the page. Known limits: devices on one connection share GitHub's 60 calls an hour, tabs opened in the same instant each read once, and a browser that stores nothing cannot share.

Fifth QA (`77d0b3f`): **passed**; merged by the founder as `c13e975`, 2026-12-24. Live checks (UTC):
| | Result |
|---|---|
| V1 | **Verified** once: the public page showed task 162, its stage, queue, results and timeline as `control.py report` did (07:59). No credentials, addresses or chat links in its files or data |
| V5 | **Partly**: `cw:review` on 161 at 07:43:46, mention at 07:43:56; GitHub's e-mail arrived within about a minute, confirmed by the founder (E4 passed). The mention for "working again" has not occurred yet. Phone: not known |
| V6 | **Verified** for one round: timer started 08:00:16, waited, called `cw-watch` at 08:30:29, which started the next timer at 08:30:42. The end when the queue is empty was not seen live |
| V8 | Not verified: the chat form needs the founder's login |
The first publishing run (51540736197) failed because the page was not switched on yet; the second (51540843798) passed.

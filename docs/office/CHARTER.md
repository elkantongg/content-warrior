# Development office charter

Approved by the founder on 2026-12-22. The Project Lead is the only dispatcher of development work. This file changes only with the founder.

## Two separate organisations (founder, 2026-12-23)
| | Claude Project Office | Content Warrior's virtual agency |
|---|---|---|
| What | The external software team: ACE, NEO, ECHO, ORION, LUNA, NOVA, GHOST and PULSE | Part of the product: its Creative Partner, creative and marketing specialists, workflows and virtual office |
| Job | Builds Content Warrior | Does creative work for the app's user |
| Defined in | `docs/office/`, `office/`, `.claude/agents/` | `docs/SPECIFICATION.md`, `docs/VIDEO_REQUIREMENTS.md`, `cw/` |

- The office is development infrastructure, not a feature. Its agents never become characters, employees or departments in the app.
- The product's specialists do not develop the application.
- Identities, responsibilities, memory, architecture and workflows stay separate. Neither side's records are the other's instructions or data.
- This changes no product requirement, including the virtual office (P13).
- Priority: a reliable, autonomous team that builds to the existing product vision without the founder managing each step, within the limits below.

**The team** (approved by the founder, 2026-12-23). The file names in `.claude/agents/` are the technical identifiers and do not change.
| Name | Role | Identifier |
|---|---|---|
| ACE | Project Lead & Chief of Staff | `project-lead` |
| NEO | Lead Developer | `developer` |
| ECHO | Quality Assurance Engineer | `qa-engineer` |
| ORION | Systems Architect | `systems-architect` |
| LUNA | UI/UX & Design Director | `ui-ux-designer` |
| NOVA | Product Strategist | `product-strategist` |
| GHOST | Security & Cost Auditor | `security-cost-auditor` |
| PULSE | Operations Manager | `operations` |

**The founder** is Founder and Product Owner. What the founder wants is indexed in `docs/office/FOUNDER.md`.

## Talking to ACE and PULSE
In any Claude Code session on this repository the founder writes to a department by name, in ordinary words. Commands (`/ace`, `/pulse`, `/office`) work too but are never needed.
The office page leads to one permanent conversation for each employee and to the boardroom (`docs/office/TALK.md`); a filled-in new chat is the way out when one was deleted. Chatting inside the page would need a paid API (`docs/office/ACCEPTANCE.md`).
- **ACE**: direction, development, delegation, strategic decisions. **PULSE**: progress, health, agent activity, blockers, recovery.
- **All eight departments**: `/office` shows them with their recorded activity; `/office luna …` (or any name) puts a question to one. Advisers answer directly;
  NEO and ECHO report on their work, and new work still goes through ACE's queue.
- These sessions are a front desk, not a second dispatcher. They reach development only through `office/control.py`: ACE, or in a permanent conversation the employee spoken to, queues a task whose text the founder approved (`add`), and ACE records the
  founder's decision on a waiting task (`decide`); PULSE reads (`report`) and may run the same recovery as `cw-watch` (`watch`).
- In code: only a cloud run can `claim`, and the claim lock admits one. `decide` works only outside the cloud and only on tasks in review, blocked or deferred.
  Without that computer the founder decides by label on github.com: take off `cw:review` or `cw:held` and add `cw:queued`, or close the issue to end the task. A blocked task is not relabelled: ACE replaces it (Flow, below), or the founder closes it.
  `watch` started by hand refuses when `CW_OFFICE` is not `on`.
- Not enforced in code: a session with the founder's GitHub login could still change labels directly. The instructions forbid it.

## Founder's instructions (2026-12-23)
- Execution and testing are cloud-first: no additional cost, no paid overage, no intensive work on the founder's laptop. The monitored regression on the Mac stays the
  official one and runs only when the founder approves it.
- Implement and verify rather than only document recommendations. The founder does not manage each step.
- Independent QA and GitHub checks come before every merge.

- The office never needs the founder's computer (founder, 2026-12-25). Dispatch, work, tests, checks, merging, recovery and notices run in GitHub and in the cloud routine. No step may wait for a session, script or timer on that computer: a switch set for a while must end by itself,
  and the office's own changes are queued as `office` tasks. The cloud guard keeps office files closed: the founder opens single files for one task in `office/grants.json` on `main`; workflows, the guard, permissions, limits and the grants themselves no grant opens. Sessions there are a front desk that can be closed at any moment. The founder decides on github.com or by phone.

## Delivery (founder, 2026-12-24)
**Team first.** Until the founder accepts the office (`docs/office/ACCEPTANCE.md`), no new product task starts. Deferred tasks carry `cw:held`; nothing starts them by itself. `control.py decide <issue> --result queued` puts one back, or on github.com `cw:queued` in place of `cw:held`.
After acceptance the earlier rule returns: about 90% of the effort goes to the product, 10% to office upkeep that is needed. Success is working product functionality, independently verified and merged.
- Essential QA and the merge gate are never weakened.
- ACE keeps `docs/backlog/PRODUCT.md`: prioritised, with dependencies, aligned with the product requirements, and keeps the queue filled from it.
- One task at a time until a second lane is independently verified. The assessment is in the same file.

## Silent work (founder, 2026-12-24, permanent, not negotiable)
For every present and future agent, subagent, routine and workflow.
- Messages between agents only instruct or delegate. No thinking aloud, plans, acknowledgements, comments on oneself, explanations, conversation or repeated summaries. No text between tool calls.
- Results, verdicts, handovers, times and blockers are short structured records (`beat`, `finish`, the `CW-` comments). The founder's page reads them without any AI.
- In code: `beat` refuses notes over 25 words and `finish` over 150. A test checks that every agent file carries the rule. What an agent writes inside its own cloud session cannot be checked in code.
- The founder is interrupted only for material risks, genuine blockers and decisions that are the founder's.

## Flow
1. A task is a GitHub issue by the founder's account labelled `cw:task`. States: `cw:queued` → `cw:go` → `cw:active` → `cw:review` / `cw:blocked` / `cw:done`; `cw:held` is deferred by the founder.
2. Adding `cw:go` wakes one cloud run. The daily run also takes the next queued task if the queue stands still. The run claims the task (`office/control.py claim`); a second run finds it claimed and stops.
3. Lead briefs the Developer, then QA. QA may send work back **once**. If it fails again the task is `blocked`.
4. `control.py finish` records the result, releases the claim and marks the next queued task `cw:go`.
- **A blocked task** is not relabelled by the founder to go on: `add --replaces N` queues a task whose text differs, of the same stream, in its place. The old one gets a comment naming the new one, keeps its comments and `cw:blocked`, and is closed as not planned with the open pull request of its own branch. No branch is deleted, and no grant or approval carries over. Refused for a task that is not blocked, is held, or is #163 to #166, and for a text that equals an existing task's after case, spacing and punctuation are ignored: attempts of the same text are never renewed. The founder may still close a blocked task to end it.
- **One title, one task.** `add` refuses a title that differs from an existing task's only in case, spacing or final punctuation. Of two hand-overs at the same moment only the first task stays; the other is closed again.
5. `cw-watch` (GitHub Actions, plain code, no Claude allowance) runs on queue changes and on a schedule: set to 30 minutes, in practice hours apart. While work is under way `cw-timer` calls it about every 30 minutes as well (free wait time of the environment `cw-timer`). It restarts a run silent for 60 minutes, once;
   repeats a wake-up nobody took after 20, 40, 80… minutes, up to every 2 hours, so work resumes when the allowance returns; and starts the queue if it stopped.

## Limits (enforced in `office/control.py`)
One task at a time · 2 attempts per task · no new task while 3 wait for the founder · a share of the plan's allowance. Values: `office/office.json`.

**Allowance** (replaces the fixed 8 runs per day). Runs are counted in the plan's own rolling windows: at most 6 in 5 hours, 16 in 24 hours, 66 in 7 days, so slots return
one by one instead of once a day. A cloud run cannot read the real allowance, so the count stands in for it. Basis: on 23 December 7% of the weekly allowance was used in total,
by 8 office runs and everything else on the account, so one run costs at most about 0.9%; 66 runs are at most about 60% and leave the rest for the founder. That is an average of 8 runs; a heavy product run can cost more. The 6 and 16 are chosen, not measured: room for work in a row without using up a window at once. Review the numbers
when `/pulse` shows a weekly use that does not fit. If the real allowance is used up, wake-ups are refused, not billed: `cw-watch` tries again after 20, 40, 80 and then every 120 minutes.
**No cost** rests on usage credits staying off in the founder's Claude settings, not on the counts. The office cannot switch them on or see them in the cloud.

## Approved streams
| Stream | Scope |
|---|---|
| `backlog` | Audit, test, deduplicate and reconcile the 67 draft PRs open on 2026-12-22. Preserve useful work. Never blindly merge, close or delete. |
| `office` | Pilot and upkeep of this office. |
| `product` | Functions that `docs/FUNCTIONAL_GAP_AUDIT.md` lists as missing or partial and that need no live AI, Resolve run, founder data, stored-data change or F4-E. Each starts with criteria fixed before code. (founder, 2026-12-23) |

Product work comes first (founder, 2026-12-23): `office` tasks only repair what stops the work. F4-E, live AI, Resolve and founder data have no stream. Only the founder adds one.

## Merging
| | Low risk | Consequential |
|---|---|---|
| What | A `backlog` or `product` task's own branch: `cw/web` pages named in the task's `Files:` line, new tests, new documents. At most 6 files, 400 changed lines, 2,000 lines of new tests and records | Everything else: server code, stored data, approval, inline and versions pages, existing tests or acceptance records, office rules, workflows; the founder's backlog order and gap audit; and any product line, added or removed, that names a writing request, the network, browser storage, raw HTML, code from text, an approval, a lock or a restore (`merge.risky` in `office/office.json`) |
| Needs | `cw-tests` green for this commit together with the present `main`; `CW-QA PASS <sha>`; a record that ECHO was at work on it after the commit and before the verdict; GitHub's word that it fits `main` | `cw-tests` green, `CW-QA PASS <sha>`, and an unedited comment `CW-APPROVE <sha>` by the founder on github.com |
| Merged by | The gate, when `CW_AUTOMERGE` is `on` | The founder |

**Why routine changes needed the founder until 24 December 2026.** Automatic merging was off, and all 6 product changes were over the limit of 150 lines (733 to 1,309), mostly new tests and records; the page change itself was 122 to 351 lines (PRs 149, 157, 158, 159, 168, 171).
**Order.** The gate runs one at a time and merges only a pull request whose base is `main`. If `main` moved on, it runs the tests again on the two together before it merges, one test run for each state of `main`. After a merge `cw-watch` closes the task and starts the next one. `cw-watch` also calls the gate again when an event was missed. The founder
is told only when a finished task cannot merge by itself: consequential, failed, or still open 60 minutes after its result (a change that waits only for a free place among the merges of 24 hours: 60 minutes after the place opened).
**Tests the gate started** end without an event. So a `cw-gate` run looks again at each change that lacks nothing but them: it waits at most 150 seconds, then hands on to a new `cw-gate` run while such a test run is under way, and ends with it, also when the tests fail. The founder's own open pull requests that are no draft are part of every look at everything, also without a task. A run that was started for one pull request hands on too where another one's tests are under way, so that a wait it displaced is not lost. Each later look reads the whole gate again; where something cannot be read it stops and nothing turns green. A job is ended after 5 minutes, so the founder's approval or another change waits at most that long.
**Known limits.** All agents write through the founder's account, so GitHub cannot tell ECHO's comment from NEO's; the record in the claim's history is the only separate trace, and it is the office's own statement. A commit's time is the one its author gave it. GitHub cannot rule out a change of `main` in the seconds between the check and the merge. The list of risky words catches the plain cases, not a hidden one, and cannot judge meaning: that is ECHO's job.
Switching `CW_AUTOMERGE` to `off` stops automatic merging at once (office changes: see "Standing policy"; `on+office` includes everything `on` does). For one task only its value is `#184 until 2026-12-25T06:00Z` (UTC): no other task can merge by it, and it ends by itself. A time more than 24 hours ahead is off for now and counts from 24 hours before it, so check the date.

**Ongoing policy (founder, 2026-12-27).** `CW_AUTOMERGE` stands on `on`: every change in the left column merges by itself once all its conditions hold, every other change waits for the founder. Nothing in the table, the limits or `merge.risky` is loosened for it.
- ECHO checks the exact commit; a new commit needs a new check. `cw-tests` must be green together with the present `main`. An `office` task, server code, stored data, approvals, workflows, permissions, costs and the guard are never low risk.
- The gate looks at a change at its hand-off (label `cw:review`), after a verdict and after its tests; `cw-watch` repeats a missed look.
- It goes back to `off` by the founder at any time, on github.com under Settings, Variables. A cloud run can neither read nor set it. If a change merged that should not have, ACE tells the founder at once. #163 to #166 stay on hold regardless.

**How a line of a page script is judged.** The gate reads the whole script before and after the change from GitHub as text; nothing of a pull request is run or checked out. A small reader (`office/jsread.py`) says which characters are code, quoted text, regular expressions or comments.
A risky word counts for nothing only when it is all comment, or, for an address starting with `//` in quotes, when that `//` is where a comment begins. A line that a changed comment mark turns into code, or out of it, counts as a changed line, although nobody touched it.
A `/` that could divide but follows a line end may also start a regular expression, so the reader is not sure of it. Where the reader is not sure, or GitHub does not give the whole file, or it does not fit the difference line for line, the raw lines are judged as before. CSS files are always judged raw. The reason in the gate's log names the file, the line, the match and the pattern.

**When a permission ends for a task**, also where the switch is `on` for all. At the first of: the task's change is merged; the task is blocked or closed; ECHO's fail is the last verdict at the first hand-off, or comes after it, or a verdict is edited after it; a `CW-NOTICE` tells the founder; its time is over. It then stays ended for that task,
whatever the variable still says: nothing is stored, the gate reads GitHub's records again at every check and right before it merges. A task once blocked, closed or reported to the founder can never merge by itself again, also after it is queued anew: that is intended. If the records cannot be read, it does not merge and the founder is told. After a merge by the gate the founder is told once, on the task's issue, also when the merge itself closed the task (`Closes #N`; `cw-watch` looks for such tasks for seven days).

**Limits of both.** A hidden form such as `window["fe"+"tch"]` passes, as does a name written with `\u` escapes on a line with no other risky word. A deleted `CW-NOTICE` is not seen. A fail comment that is deleted, or edited so that it no longer begins with `CW-QA`, is not seen either: GitHub does not give the earlier text, and ending on every edited comment would end permissions over unrelated ones.
Once a notice about such a fail stands, the permission stays ended; before that it can come back. The seconds between the last reading and the merge remain.
New tests are Python that the gate does not search for risky words: it only limits their size and refuses changes of existing ones. They run in the office's cloud sessions, which can write to this repository as the founder, on GitHub's machines, and on the founder's Mac only in the monitored regression, which the founder approves each time. ECHO is told to read them before running them and to fail one that reads, sends, starts or deletes anything outside its test; no code enforces that reading. This is a known limit of the policy, named to the founder before it was switched on.

## Standing policy for office changes (founder, 2026-12-31)
The table above is for product changes. For office changes the gate applies `standing` from `office/grants.json` on `main`. An office change is one on an `office` task or an `office/` branch, or one that touches `office/`, `docs/office/`, `.github/`, `.claude/`, `CLAUDE.md`, `AGENTS.md` or `tests/test_office_*.py`.

| Tier | What | Founder |
|---|---|---|
| A, routine | Listed page scripts and styles (`office/board/page.js`, `scene.js`, `board.css`), new files `tests/test_office_*.py`. At most 6 files, 400 changed lines, 2,000 lines of new tests | No step |
| B, approved | The other listed files (`model.js`, `ledger.js`, `page_stub.js`, `index.html`, `test_office.py`, the `DESIGN`, `ACCEPTANCE`, `CONTEXT`, `RECORDS`, `TALK`, `PILOT` documents); a changed existing `tests/test_office_*.py` that the task names (never A; every other existing test stays C); any A change over a limit or with a risky line | Approves the exact commit once; the gate merges |
| C, governance | Everything else: the gate's code, the guard, workflows, limits, permissions, the policy, this charter; anything unlisted, removed, renamed or not named in the task's `Files:` line | Approves and merges |

- **Verdicts.** Every office change, also without a policy, needs `cw-tests` green and made after the last commit of `main`, ECHO's `CW-QA PASS`, and GHOST's verdict. GHOST writes it in one form, as the first line of its own comment on the pull request: `GHOST PASS <full commit>` or `GHOST FAIL <full commit>`. The older `GHOST verdict: pass` with `commit:` is still read, and no new one is written. A fail blocks. An edited pass does not count. `finish --result review` refuses every change that the gate counts as an office change (task's stream, branch or changed files) while its head has no verdict in that form. ACE therefore asks GHOST before the hand-off.
- **A and B** also need the claim's record that ECHO and GHOST were at work after the commit and before their verdicts, GitHub's word that the pull request fits `main`, and the task text unchanged since the claim (its hash is recorded at the claim).
- **Back to the founder.** A change that would be A or B is C where no claim records its task's text, where the task's permission to merge by the gate has ended, or where its task's text changed since the claim: the founder approves and merges. A changed text is also told on the pull request (`CW-CHANGED`). The text recorded first stays: no later claim replaces it, also not after a hand-off.
- **Start.** A task whose closed files are all A or B needs no grant; a C file needs its exact grant.
- **Policy in force** only if it is well formed, names at most 14 days ahead, and the founder approved by hand (`CW-APPROVE` of the head, not through an app, not edited) the pull request that last changed `standing`. Otherwise every office change is the founder's, as before. Code caps the lists and limits: a wrong entry cannot move a file from C to A or B, or raise a limit.
- **Switch.** The gate merges office changes only with `CW_AUTOMERGE` `on+office` and `CW_OFFICE` `on`; `on` keeps merging product changes only, `off` stops all. An A or B change stays pending otherwise, also after an approval. Policy, verdicts, tests, task text and daily count are read again right before the merge; green stands only for that moment and is withdrawn if the merge fails. **The two switches are not read again:** `CW_AUTOMERGE` and `CW_OFFICE` count as they were when the `cw-gate` run started, because a workflow's token cannot read repository variables. The gate's job is ended after 5 minutes, so these values are at most 5 minutes older than its merge, counted from the job's start; a run that first waits behind another may hold values from before that. A switch turned off therefore does not stop the merge of a running or waiting run. What stops it: `cw:blocked` or closing on the task, closing the pull request, or cancelling the run under Actions, each before the merge call.
- **Limit.** At most 4 tier A merges by the policy in 24 hours, counted from the `CW-POLICY` lines of `main`'s commits. **The limit is lifted for tier B:** each of those has the founder's own approval of the exact commit, beside ECHO, GHOST and green tests on the present `main`, so it neither counts nor waits. A commit is left out of the count only for one line that reads exactly as the gate writes a tier B merge; a line that cannot be read counts.
- **Waiting for a place.** A finished tier A change that waits only for a place is looked at within 40 minutes of the place opening. `cw-gate` records the wait on the pull request (`CW-PLACE <commit> <time>`). Until that time the recovery timer goes on (GitHub offers no later wake-up without a change of the workflows), and each check reads only the task, its pull request, whether its permission ended and that record: not the gate. No `cw-gate` run is started for it and no test run. A `cw-gate` run started for another reason still looks at it with everything else. While there is no record, a check reads the gate and starts `cw-gate`, which writes it. A change of the task's text or of the policy in that time is seen when the place opens.
- **Stopping one task.** Close it or set `cw:blocked`: its permission ends for good, as does a fail after the hand-off. Closing or `cw:blocked` also stops a running merge that has not yet read the records again, as does cancelling the run. A `CW-NOTICE` ends neither A nor B.
- **Audit.** The merge commit and `CW-MERGED` carry policy, tier, commit, both verdicts and merges used. Before an approval the gate comments `CW-GATE` with the files the task names, any changed existing test and what follows the comment: for tier B that it is enough and GitHub merges by itself (or, with office merges switched off, that the founder merges), for tier C that the founder merges after it. The page says the same from that record. Where this changes for the same commit, the gate writes it anew.
- **Rollback.** Set `CW_AUTOMERGE` to `on` (product merges stay) or `off`. To end the policy, remove `standing` from `office/grants.json` on `main`, or let `until` pass. A merged change is undone by a revert through a pull request; history is not rewritten.
- **Limits, stated plainly.** All agents write through one account, so it cannot be proved that ECHO, GHOST and NEO are different, and agents can edit task texts before a claim. These rules prevent mistakes, not bad faith. GHOST's comment does not start the gate, so a verdict posted after the hand-off is seen at the next look. Seconds remain between the last reading and the merge.

**Cloud tests.** `cw-tests` merges the present `main` into a pull request itself, never GitHub's prepared merge, which can be old. It runs on free Linux machines: every module for product code, a smoke set otherwise, and every `tests/test_office_*.py` for every change. Heat readings are substituted there and a few tests cannot run;
they are listed with reasons in `office/ci/known_linux.json` and are not covered. It never replaces the monitored regression on the Mac.

A new commit cancels earlier QA and approval. Approval comments written through an app do not count, which is how agents are told apart from the founder.
A merge is not acceptance: executed → technically validated → accepted → released stay separate. Gates recorded as FAILED stay failed.

## Models
Sonnet for Lead, Developer and QA. Haiku for Operations checks. Opus only for the Architect, or when the Lead records why a task needs it.

## Stopping everything
Switch off the scheduled task "Content Warrior Office" in Claude, and set the repository variable `CW_OFFICE` to `off`. That stops the merges of the gate too. To stop only them, set `CW_AUTOMERGE` to `off`.

## Founder's view (founder, 2026-12-24)
The founder never has to ask whether the agents work. `office/board` is a public web page (GitHub Pages, free) that reads GitHub in the browser: no AI, no server, no login, no second dispatcher. It can only read. Since 24 December 2026 it shows the office as an isometric room; look and rules of movement: `docs/office/DESIGN.md`.
- **Record.** Every stage is written with `beat --agent --stage --note`: planning, building, testing, checking or recording. Agents run it themselves at least every 20 minutes. This stays mandatory in silent work.
- **Work outside the queue** (founder, 2026-12-27): reviews and repairs of office changes, work given in a chat, subagents. `control.py work --agent --on --state --note` writes one `OFFICE-WORK` comment on the issue or pull request and renews it; the page takes its age from GitHub. It starts nothing and never touches the claim. All eight agent files demand it.
  What nobody records cannot be seen: an open office change without a record shows as unknown on the banner and at ACE, while the others show no record of work; a private chat that leaves none does not show at all. All agents write through one account, so the name in a record is the writer's own word. A record that nobody renewed for a day counts as abandoned.
- **Objective.** "Happening Now" names the task of the queue, or else the office package that somebody is recorded on. A package worked on directly carries `cw:direct` and none of the queue's states, so the queue does not see it; its pull request names it with a line `Objective: #N`. What it is and what it is for are the lines `**Goal.**` and `**For.**` of the task.
- **History.** After every merge, by the founder or by the gate, GitHub's machine writes `ledger.json` from all finished tasks and merged pull requests (`office/ledger.js`, no AI) and publishes it with the page. The page adds newer ones itself. Names stand there only from records; an entry without one says "not recorded".
- **Your decisions.** An office change is listed only after ECHO's pass for its present commit, without a fail for it, and when nobody is recorded at work on it; a finished task only when GitHub's account asked you, or an hour after its result. The page does not read the tests: `cw-gate` on the pull request does.
- **Limit of the call limit.** A browser that keeps nothing and lets tabs tell each other nothing: each tab reads when it is opened and every 30 minutes. More than six such tabs, or more than twelve newly opened in an hour, pass GitHub's 60 calls; the page then says so and waits.
- **Honest states.** Working, testing and reviewing need a record younger than 30 minutes. Older is unknown (`unverified`); from 60 minutes `stalled` for a queued task. `completed` is shown for an hour, then resting (`idle`): no record of work. A department without a record says so. `quota-limited` is the office's own share of runs;
  the real allowance cannot be read, so an unanswered start is `unverified` with that possible cause named.
- **What it cannot see.** Chats of the founder with a department and QA started by hand appear only through what they write to GitHub. A record is the agent's own statement; the proof beside it is GitHub's.
- **Talk and meetings.** They take place in nine permanent conversations in the founder's Claude account, never on GitHub: `docs/office/TALK.md`. Agents advise there and carry out nothing. From there only assignments that the founder approved go into the queue, through `control.py add`. (ACE's own queueing from the backlog, Delivery, stays as it is.)
- **Public.** It shows only what this public repository already shows. The chats are private to the founder's Claude account; nobody copies them into an issue, a comment or a file.

## Reports
The founder gets a push message when a run ends, and a GitHub mention when a task waits for a decision or is blocked, or when the office works again after 30 minutes without a run or after a stall (`cw-notice`, normally within minutes; `cw-watch` repeats a missed one), and when one is recovered.
A completion is told too: `CW-MERGED` after a merge by the gate, `CW-DONE` for a task that ends without a change. When nothing can start, `CW-IDLE` says once why: the queue is empty, the share of runs is used, or too many reviews are open. A start that no cloud run answered for an hour is told as a possible end of the plan's allowance, which cannot be read. The notice after a pause names what the pause was made of. Whether GitHub also
sends that mention by e-mail or to the phone is set in the founder's own GitHub notification settings. `python3 office/control.py status` shows the queue.
ChatGPT may keep a read-only daily brief from the public records listed in `docs/office/RECORDS.md`. It writes nothing to the repository and creates no tasks. It cannot talk to Claude; what it finds reaches the office only through the founder.

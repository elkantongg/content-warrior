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
The dashboard opens such a chat in the browser with the message filled in, and can keep one chat per department.
- **ACE**: direction, development, delegation, strategic decisions. **PULSE**: progress, health, agent activity, blockers, recovery.
- **All eight departments**: `/office` shows them with their recorded activity; `/office luna …` (or any name) puts a question to one. Advisers answer directly;
  NEO and ECHO report on their work, and new work still goes through ACE's queue.
- These sessions are a front desk, not a second dispatcher. They reach development only through `office/control.py`: ACE queues tasks (`add`) and records the
  founder's decision on a waiting task (`decide`); PULSE reads (`report`) and may run the same recovery as `cw-watch` (`watch`).
- In code: only a cloud run can `claim`, and the claim lock admits one. `decide` works only outside the cloud and only on tasks in review or blocked.
  `watch` started by hand refuses when `CW_OFFICE` is not `on`.
- Not enforced in code: a session with the founder's GitHub login could still change labels directly. The instructions forbid it.

## Founder's instructions (2026-12-23)
- Execution and testing are cloud-first: no additional cost, no paid overage, no intensive work on the founder's laptop. The monitored regression on the Mac stays the
  official one and runs only when the founder approves it.
- Implement and verify rather than only document recommendations. The founder does not manage each step.
- Independent QA and GitHub checks come before every merge.

## Delivery (founder, 2026-12-24)
The office exists to build Content Warrior, not to rebuild itself. Success is working product functionality, independently verified and merged; not the number of runs or office improvements.
- About 90% of the effort goes to the product, 10% to office upkeep that is needed. No office enhancements, repeated audits or redundant test runs. Essential QA and the merge gate are never weakened.
- ACE keeps `docs/backlog/PRODUCT.md`: prioritised, with dependencies, aligned with the product requirements, and keeps the queue filled from it.
- One task at a time until a second lane is independently verified. The assessment is in the same file.
- Agents message one another only to instruct, delegate or hand over a result, as short structured data. Stages and times are recorded with `beat`.

## Flow
1. A task is a GitHub issue by the founder's account labelled `cw:task`. States: `cw:queued` → `cw:go` → `cw:active` → `cw:review` / `cw:blocked` / `cw:done`.
2. Adding `cw:go` wakes one cloud run. The daily run also takes the next queued task if the queue stands still. The run claims the task (`office/control.py claim`); a second run finds it claimed and stops.
3. Lead briefs the Developer, then QA. QA may send work back **once**. If it fails again the task is `blocked`.
4. `control.py finish` records the result, releases the claim and marks the next queued task `cw:go`.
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
| What | New docs and tests; `cw/web` changes; at most 6 files and 150 lines | Everything else: server code, stored data, approval, inline and versions pages, existing tests or acceptance records, office rules, workflows |
| Needs | `cw-tests` green, `CW-QA PASS <sha>` | The same, plus an unedited comment `CW-APPROVE <sha>` by the founder on github.com |
| Merged by | The gate, when `CW_AUTOMERGE` is `on` | The founder |

**Cloud tests.** `cw-tests` runs on free Linux machines: every module for product code, a smoke set otherwise. Heat readings are substituted there and a few tests cannot run;
they are listed with reasons in `office/ci/known_linux.json` and are not covered. It never replaces the monitored regression on the Mac.

A new commit cancels earlier QA and approval. Approval comments written through an app do not count, which is how agents are told apart from the founder.
A merge is not acceptance: executed → technically validated → accepted → released stay separate. Gates recorded as FAILED stay failed.

## Models
Sonnet for Lead, Developer and QA. Haiku for Operations checks. Opus only for the Architect, or when the Lead records why a task needs it.

## Stopping everything
Switch off the scheduled task "Content Warrior Office" in Claude, and set the repository variable `CW_OFFICE` to `off`.

## Founder's view (founder, 2026-12-24)
The founder never has to ask whether the agents work. `office/board` is a public web page (GitHub Pages, free) that reads GitHub in the browser: no AI, no server, no login, no second dispatcher. It can only read.
- **Record.** Every stage is written with `beat --agent --stage --note`: planning, building, testing, checking or recording. Agents run it themselves at least every 20 minutes. This stays mandatory in silent work.
- **Honest states.** Working and testing need a record younger than 30 minutes. Older is `unverified`; from 60 minutes `stalled`. A department without a record says so. `quota-limited` is the office's own share of runs;
  the real allowance cannot be read, so an unanswered start is `unverified` with that possible cause named.
- **What it cannot see.** Chats of the founder with a department and QA started by hand appear only through what they write to GitHub. A record is the agent's own statement; the proof beside it is GitHub's.
- **Public.** It shows only what this public repository already shows. The chats are private to the founder's Claude account.

## Reports
The founder gets a push message when a run ends, and a GitHub mention when a task waits for a decision or is blocked, or when the office works again after 30 minutes without a run or after a stall (`cw-notice`, normally within minutes; `cw-watch` repeats a missed one), and when one is recovered. Whether GitHub also
sends that mention by e-mail or to the phone is set in the founder's own GitHub notification settings. `python3 office/control.py status` shows the queue.
ChatGPT may keep a read-only daily brief from the issues labelled `cw:task`. It writes nothing to the repository and creates no tasks.

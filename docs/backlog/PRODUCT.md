# Product backlog (kept by ACE)

What the office builds next for Content Warrior, in order. Made on 2026-12-24 against `main` `c13e975`. States are not copied here: a row is open until an issue labelled `cw:task` names it, and done when its pull request is merged.
Sources: `ORDER.md` (heads, functions, overlaps), `docs/FUNCTIONAL_GAP_AUDIT.md`, `docs/VIDEO_REQUIREMENTS.md`.

**Deferred (founder, 2026-12-24).** Rows 3 to 6 are queued as #163 to #166 and carry `cw:held` until the founder accepts the office (`docs/office/ACCEPTANCE.md`). Before one returns, its issue gets a `Files:` line (charter, Merging).

**Upkeep.** At the end of a task, when fewer than 3 are queued, ACE queues the next open rows whose dependencies are merged (`control.py add`), up to 3. A finding that changes this order is edited here in the task's own pull request; no separate audits.

**Order rule.** 1. What blocks delivery. 2. Loss, staleness or wrong target of the founder's work. 3. Missing functions of the vision. 4. Inspection. 5. Convenience.

| # | Item | Source | Requirement | File | Needs first |
|---|---|---|---|---|---|
| 0 | Reliable browser test, unblocks every product pull request | #169 | – | `tests/test_w1_5_browser.py` | – |
| 1 | Brief revisions | #161, PR 168 | P7, D2 | `app` | 0 |
| 2 | Conversation composer | #162 | CP1, CP2, CP9 | `partner` | – |
| 3 | Agency routing | #163 | P3, D5 | `agency` | – |
| 4 | Brand profile; dropped rows done in #193 | #164 | P2 | `app` | 1 |
| 5 | Creative Partner offers | #165 | CP3, CP5 | `partner` | 2 |
| 6 | Specialist runs | #166 | P3, P13 | `agency` | 3 |
| 7 | Office task cards | PR 72 | P13 | `office` | – |
| 8 | Global notes and founder preferences | PR 128 | CP9 | `app` | 4 |
| 9 | Workspace identity | PR 124 | P2 | `app` | 8 |
| 10 | Project entry | PR 120 | CP1, D1 | `app` | 9 |
| 11 | Premise resolution | PR 92 | CP5, D2 | `partner` | 5 |
| 12 | Unreadable replies (rename `ur*` first) | PR 88 | CP8 | `partner` | 11 |
| 13 | Partner page: context stays the one shown | PR 136 | CP2, CP9 | `app` | 10 |
| 14 | Two editors of one kind in a conversation; inline editing in workspace conversations: criteria and design first | gap audit, F4-D | D3, CP8 | `partner`, `inline` | 12 |
| 15 | Uploads, then reference library | PR 49, then 132 | P5 | `app` | 13 |
| 16 | Inspection views, one at a time | PRs 36, 108, 96, 100, 104, 40, 28, 16, 20, 24, 32 | P5, P11, P13 | several | 15 |
| 17 | Moodboard portfolio (correct first, `PR_138.md`) | PR 138 | P7 | `moodboard` | – |

"Needs first" names rows that change the same file. The heads were compared as text only; none is known to work before its task has run it.

## Waits for the founder
These close more of the vision than any row above, and no stream allows them today.
| Item | Requirement | What is missing |
|---|---|---|
| Creative reasoning that passes Q1 | P1, P3–P8, P10, D1, D3, D5, D7, CP4, CP5 | An authorised runtime and data terms (`docs/RUNTIME_CONTRACT.md` §13–§14). The largest gap |
| Editing real footage | P5, P8, video 1–2 | Founder footage and references, a Resolve run, F4-E |
| Brand restore, receipts for board saves | P11 | Permission to change stored data (schema) in code |
| Delivery to the phone | P12, D8 | A decision on how files leave the Mac |

## Parallel work: assessment, 2026-12-24
One task at a time stays. Nothing about the claim, attempts or limits changed.
| Question | Finding |
|---|---|
| Which tasks could run beside each other | Rows on different files: one each of `app`, `partner`, `agency`, `office`. Never two rows on one file |
| What takes the time today | Not waiting, but repeated tests. #161 took 270 minutes; its QA alone ran all 113 modules one after another in the session for over an hour, after the Developer. `cw-tests` runs all of them on ten machines at once in about 12 minutes |
| What limits delivery next | Three open reviews stop the queue, and every merge is the founder's. A second lane would fill that sooner |
| Cost | Two lanes use the plan's allowance about twice as fast. No extra money, but less for the founder |
| What a second lane needs | A claim, recovery, attempts and merge check for each lane, and independent proof of them: office work, not product work |

Decision: remove the repeated runs first (below). Look again after five product tasks, with their recorded times; build a second lane only if waiting for a free run is then the longest part.

**Tests in a task.** In the session: the task's own tests and the modules of the files it changes. All modules: once per commit in `cw-tests`, started by opening the pull request before QA. QA reads that result and does not repeat it.
QA stays as strict: every criterion has evidence, unexpected failures fail, a missing result is `not verified`.

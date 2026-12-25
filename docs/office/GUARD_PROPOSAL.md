# Proposal: office maintenance in the cloud (2026-12-25, waits for the founder)

**Problem.** #188 (merge rule) stopped at 02:13:52 UTC: the cloud guard refused NEO's first write, `office/jsread.py`. That is what it is for. The charter's rule of the same day, that office changes run as cloud tasks, did not fit it; ACE's session had written that rule and #188 without checking the guard.

**Is there an authorised way today? No.** Every cloud session has the same guard. A session on the founder's computer has none, and the founder has ruled that computer out.

**A gap found on the way.** The guard reads the paths of the editing tools only. In #178 NEO changed `office/board`, `office/page_stub.js` and `office/test_office.py` with a shell script (run log, 2026-12-24 13:45:53 UTC); no edit had been refused before, so nothing shows intent. #176 also holds office files; its log was not read.
Both changes had ECHO's pass and the founder's approval before `main`. This way is not used for #188.

**The change** (`docs/office/cloud_guard.proposed.py`, to become `.claude/hooks/cloud_guard.py`)
| | Today | Proposed |
|---|---|---|
| Office files, editing tools | closed | closed, except files the founder lists for one task in `office/grants.json` on `main`, only on branch `claude/cw-task-<number>` |
| `.github/`, `.claude/` with the guard, `office/office.json`, `ruleset.json`, `grants.json`, `office/ci/`, `docs/archive/`, `FOUNDER.md`, `CLAUDE.md`, `AGENTS.md` | closed | closed; no grant opens them |
| Closed files changed by a shell command | not noticed | the push is refused |
| Links and `..` in a path | read as written | followed to the real file |
| An error inside the guard | the call goes through | refused |
| Force pushes, merging, repository controls, `CW-APPROVE` | refused | refused, unchanged |

The first grant: #188 may change `office/control.py`, `office/jsread.py`, `office/test_office.py`, `docs/office/ACCEPTANCE.md`, `docs/office/CHARTER.md`. It is taken out after #188.

**Unchanged.** `main` is protected; `office/` is never low risk and the `office` stream never merges by itself, so each such change needs green tests, ECHO's pass for the exact commit and the founder's own comment. The gate runs the rules on `main`, never those of a pull request.

**Limits.** The guard stops mistakes, not a determined agent: one shell command can still change, commit and push in one go, or push from elsewhere. What holds then is GitHub: nothing reaches `main` without the founder. All agents use the founder's account, so GitHub cannot tell them apart except by the approval rule.

**Order.** 1. ECHO and GHOST review the proposed text; `cw-tests` is red on purpose until step 2, because the installed guard is not yet the reviewed one. 2. The founder puts the text in place on github.com; no agent does it. 3. ACE removes the copy; ECHO checks the exact commit. 4. The founder approves and merges; #188 is queued again.

**Checks of the proposed text before the review.** `CW_GUARD=docs/office/cloud_guard.proposed.py python3 -m unittest office.test_office.Guard`: 6 of 6. Against today's guard 3 of the 6 fail.

# Proposal: office maintenance in the cloud (2026-12-25, waits for the founder)

**Problem.** #188 (merge rule) stopped at 02:13:52 UTC: the cloud guard refused NEO's first write, `office/jsread.py`. That is what it is for. The charter's rule of the same day, that office changes run as cloud tasks, did not fit it; ACE's session had written that rule and #188 without checking the guard.

**Is there an authorised way today? No.** Every cloud session has the same guard. A session on the founder's computer has none, and the founder has ruled that computer out.

**A gap found on the way.** The guard reads the paths of the editing tools only. In #178 NEO changed `office/board`, `office/page_stub.js` and `office/test_office.py` with a shell script (run log, 2026-12-24 13:45:53 UTC); no edit had been refused before, so nothing shows intent. #176 also holds office files; its log was not read.
Both changes had ECHO's pass and the founder's approval before `main`. This way is not used for #188.

**The change** (`docs/office/cloud_guard.proposed.py`, to become `.claude/hooks/cloud_guard.py`)
| | Today | Proposed |
|---|---|---|
| Office files, editing tools | closed | closed, except files the founder lists for one task in `office/grants.json` on `main`; only on branch `claude/cw-task-<number>`, only for an `office` task, only while it is active. Both are asked of GitHub, not of the local copy |
| `.github/`, `.claude/` with the guard, `office/office.json`, `ruleset.json`, `grants.json`, `office/ci/`, `docs/archive/`, `FOUNDER.md`, `CLAUDE.md`, `AGENTS.md` | closed | closed; no grant opens them |
| Closed files changed by a shell command | not noticed | `git push` is refused while one is changed |
| What may be pushed | every branch but `main` | the checked-out branch under its own name: `git push -u origin HEAD` |
| Links, `..`, a repository inside the repository | read as written | followed to the real file |
| An error or more than 7 seconds inside the guard | the call goes through | refused |
| Force pushes, merging, repository controls, `CW-APPROVE` | refused | refused, unchanged |

**The first grant**, #188: `office/control.py`, `office/jsread.py`, `office/test_office.py`, `docs/office/ACCEPTANCE.md`, `docs/office/CHARTER.md`. For the founder to know: `control.py` holds the merge gate's code, `test_office.py` the recorded values of the guarded files and the guard's own tests, `CHARTER.md` the office's rules. #188 needs all three; the founder sees every changed line before `main`.
The grant counts only while #188 is active. A run could mark the task active again, since all agents use the founder's account; so the founder takes the line out after #188. Only the founder can add or remove a grant, on github.com.

**Unchanged.** `main` is protected; `office/` is never low risk and the `office` stream never merges by itself, so each such change needs green tests, ECHO's pass for the exact commit and the founder's own comment. The gate runs the rules on `main`, never those of a pull request.

**Limits.** The guard stops mistakes, not a determined agent. Known ways past it: change, commit and push in one shell command or in a script; another folder's copy; a push written so that it is not recognised; writing through GitHub's interface; changing the guard's own file with a shell command, or a guard that cannot start; a run that takes the branch of another active task, or changes branch and pushes in one command; taking out an older commit with the older guard; rewriting local history (grafts) or the settings of `git` and `gh`. What holds then is GitHub: nothing reaches `main` without the founder.
All agents use the founder's account, so GitHub cannot tell them apart except by the approval rule. The guard refuses too much rather than too little: also a command that only mentions a `git push` in another form. If GitHub does not answer, or `main` has moved and was not fetched, every push waits, product work included.

**Order.** 1. ECHO and GHOST review the proposed text; `cw-tests` is red on purpose until step 2, because the installed guard is not yet the reviewed one. 2. On github.com, on the branch of this pull request, the founder puts the text in place and deletes the copy; no agent does it. 3. `cw-tests` runs in full; ECHO checks the exact commit. 4. The founder approves and merges; #188 is queued again. 5. #188 is the first real run under the new guard, which was tried only as a program so far. If it refuses without cause, the founder puts the old text back (GitHub's Revert button).

**First review, `1857ab3`: not passed.** GHOST: fail; ECHO: change before it is installed. Found: the name of `main` could be moved locally to forge a grant; a repository inside the repository opened the guard's own file; only the checked-out folder was looked at, not the branch that is pushed; too slow a check let the call through; a text instead of a list counted; and the tests did not notice a grant committed on the branch. All repaired, each with a test.

**Second review, `1c82590`.** GHOST: pass, nothing above low open. The low remarks (output redirections, a push while on `main`, line ends in a task's text, clearer advice) are settled in the text above. ECHO: no high or medium finding in the guard text; its remarks on this document's order and on limits are settled too. The earlier pushes of #180, #184 and #186 would have passed.

**Third review, `4234724`.** GHOST: pass. ECHO: not yet: the new way to leave out output redirections could hide a whole push after a line ending in `>`. ACE's session had added it while settling a low remark. Repaired, with tests for ECHO's and GHOST's cases.

# Where the office's progress can be read, by anyone

For ChatGPT or any other reader. Everything here is public, needs no login and no script, and is written by GitHub or by the office's code, not told in a chat. Reading only: nothing here starts work, and nothing connects ChatGPT to Claude.

| Question | Address | What counts |
|---|---|---|
| Which tasks exist and in which state | https://github.com/elkantongg/content-warrior/issues?q=label%3Acw%3Atask | Labels: `cw:queued`, `cw:go`, `cw:active`, `cw:review`, `cw:blocked`, `cw:done`, `cw:held` (on hold by the founder), `cw:direct` (worked on outside the queue) |
| What happened in one task | https://github.com/elkantongg/content-warrior/issues/193 (put the number in place of 193) | Comments that begin with `CW-`. By `github-actions`: `CW-MERGED`, `CW-DONE`, `CW-NOTICE`, `CW-RESUME`, `CW-IDLE`. By the founder's account, which the agents write through: `CW-RESULT`, `CW-REPORT`. `OFFICE-WORK`: work outside the queue, one renewed comment per person with state and note |
| What was changed and checked | https://github.com/elkantongg/content-warrior/pull/194 | `CW-QA PASS` or `FAIL` with the commit; who merged. Without scripts GitHub shows only how many checks passed; their names are under "Test runs" and "Merge gate" |
| Who works now | https://github.com/elkantongg/content-warrior/commits/claude/cw-lock.atom | Newest entry first: state, agent, stage, note, time (UTC). `held` means at work; older than 60 minutes means stalled |
| All merges | https://github.com/elkantongg/content-warrior/commits/main.atom | One entry for each merge |
| Test runs | https://github.com/elkantongg/content-warrior/actions/workflows/cw-tests.yml | Result of each run |
| Merge gate | https://github.com/elkantongg/content-warrior/actions/workflows/cw-gate.yml | Each run of the gate |
| Is the office accepted, and on what evidence | https://raw.githubusercontent.com/elkantongg/content-warrior/main/docs/office/ACCEPTANCE.md | Criteria, evidence, failed attempts, open points |
| What comes next | https://raw.githubusercontent.com/elkantongg/content-warrior/main/docs/backlog/PRODUCT.md | Order of the product's work |
| Rules | https://raw.githubusercontent.com/elkantongg/content-warrior/main/docs/office/CHARTER.md | Merging, limits, silent work |

**How to judge.** A comment from the founder's account can be an agent's own statement; a check, a merge or a comment by `github-actions` is GitHub's record. Finished is not accepted. GitHub may show a page that is some minutes old, and may refuse a reader who asks too often.
What was finished, what for and by whom, in one file: https://elkantongg.github.io/content-warrior/ledger.json (written after each change of `main`).
The dashboard (https://elkantongg.github.io/content-warrior/) shows the same records but needs scripts to run.

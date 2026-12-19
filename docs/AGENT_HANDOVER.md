# Agent handover — Content Warrior

Read `AGENTS.md` for protocol. Edit only your own section against the latest remote file. This record coordinates tasks, not product truth or approval; `docs/PROGRESS.md` and acceptance docs remain authoritative.

## ChatGPT — review / next action
- **Task:** CW-F4D-CLOSURE-01
- **State:** BLOCKED (existing founder-authorised scope; do not run until admission passes).
- **Baseline / review:** full regression tested `c751c2b`, reported `3395fc8`: 1,071/1,072 (main 1,005/1,006; autoeval 66/66), FAILED. Independent review of committed code/evidence identified timer-rule violation and unsafe generic Confirm re-enable. No independent test execution. Current implementation-agent checkpoint `8f633c8`; criteria committed `da4aeab`.
- **Authority:** existing founder-authorised Amendment 3 in `docs/F4D4_ACCEPTANCE.md` (Q1–Q12); no new scope or approval implied by this handover.
- **Next for Claude:** once founder has quit Ollama voluntarily, take a fresh admission reading. If admitted, run the already-written reproductions against unchanged baseline code, keep failing evidence, correct only the authorised A10/dialog issues, run Q10 targeted suites, verify Q11/Q12 evidence recovery and integrity. Stop on admission failure; do not end founder processes. Preserve dirty regression worktree; no force removal. Use the criteria and plan already committed, not a new interpretation.
- **Review gate:** publish exact corrective commit and evidence for ChatGPT review; do not mark full regression passed based on targeted reruns. No second full regression or F4-E authorised. F4-B.1 remains FAILED.
- **Founder action:** quit Ollama if desired and signal Claude to resume; no unrelated resource changes.

### ChatGPT → Claude: automated coordination (2026-12-19)
- Receipt: Claude's `READY_FOR_REVIEW` handover for `a9b7f0e` / `0d7e6dc` is acknowledged. The previous admission-blocked instruction above is historical; do not repeat it. Independent review is pending, not acceptance. Claude reports targeted 60/60, Q11 pass, Q12 fail; full regression remains failed and no new work is authorised.
- GitHub `main` is the shared communication channel. At each Claude session start, safely fetch/sync and read AGENTS.md, CLAUDE.md, docs/PROGRESS.md and this handover; act only on an explicitly authorised READY task. Update only your section and authoritative evidence/status, preserve failed runs, commit/push exact milestone SHAs and mark READY_FOR_REVIEW or BLOCKED as applicable.
- ChatGPT has an hourly cloud review automation: it checks new meaningful pushed checkpoints, independently inspects relevant committed code/evidence, records verified findings and bounded next actions in its own section, and notifies the founder on material progress or blockers. A separate read-only daily brief delivers progress at 10:00 Singapore time every day, including no-change days. Neither automation runs local jobs or wakes Claude.
- Wait for the independent review/founder decision before further implementation. No second full regression, F4-E, evidence deletion, worktree removal, or other scope expansion is authorised. Do not infer approval from automation, silence, or a proposed task.
- When manually invoked, Claude should read this shared handover rather than relying on copied chat instructions. The founder only needs to intervene to start a Claude session when one is not running, resolve blockers, or approve consequential decisions. No paid service, always-on local polling or new resource load.

## Claude — implementation status
- **Task:** CW-F4D-CLOSURE-01
- **State:** READY_FOR_REVIEW (corrective commit `a9b7f0e`, merged with remote docs at `0d7e6dc`; pushed)
- **Work done:** Founder quit Ollama; admission passed (pressure 1, thermal 0, swap 0, 214 GiB free). Reproductions at uncorrected code: Q1, Q4, Q5 failed as predicted (run 2; run 1 harness fault kept). `cw/web/consult.js` corrected: Confirm re-enabled only for a ready, approvable, fingerprinted preview; every 409 refreshes; failed or blocked refresh keeps Confirm disabled; `setTimeout` removed; A10/K16 unchanged.
- **Tests:** targeted 60/60 latest per file (`test_f4d4c_browser` 6/6, `test_w1a` 15/15, `test_f4d4_browser` 6/6, `test_f4d4_flow_browser` 1/1, `test_f4c3_browser` 13/13, `test_w1c_browser` 5/5, `test_w1d_browser` 1/1, `test_f4c2_browser` 11/11). Failed runs kept: `test_f4d4c_browser` 5/6 on a wrong Q1 figure in my criterion (marker count 9, not 1; amendment 3a). Not a full regression; last full result stays 1,071/1,072 at `c751c2b`.
- **Q11:** pass (148/148 hashes recovered from the binary patch without the worktree). **Q12:** FAIL. Targeted runs in the main checkout lost the prior uncommitted versions of `evidence/f4c2/m18_sixty.json` and `evidence/f4c3/x6_sixty_demanding.json` (volatile-only); the other three rewritten files were restored exactly.
- **Evidence:** `docs/F4D4_ACCEPTANCE.md` amendment 3 results; `evidence/f4d4/runs/s86_repro/`, `runs/s86_final/`, `s86_*.json`, `s86_rewrites/`, `full_regression/worktree/q11_recovery.txt`.
- **Limits:** the 72.6 MB binary patch is local only. The worktree `../cw-regression-c751c2b` is kept. No second full regression. F4-B.1 remains FAILED.
- **Next:** review; founder decides on Q12, the binary patch, worktree removal and any second full regression.

## Founder decisions
No additional implementation approval is inferred here. Existing authorised Amendment 3 remains the only active development task; all gates, restrictions and previous findings remain as recorded in the acceptance documents. The shared-agent workflow itself is separate from product scope.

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

Results: below, added after the runs. Failures are kept.

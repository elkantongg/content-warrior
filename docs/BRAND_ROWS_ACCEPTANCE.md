# Half-filled brand rows are never dropped without a word (#193)

Saving on the brand form (create and edit) left out, without a message: a colour with only a role, a typeface row with only
notes, a pillar with only a description. Synthetic data only. Test: `tests/test_brand_rows_browser.py` (real page, real server).

## Criteria (written before any result)
| # | Pass condition |
|---|---|
| R1 | Each of the three cases is shown by a browser test that fails on current `main`. A case that cannot be shown is recorded as not reproduced and not changed |
| R2 | Saving with such a row sends nothing. The page says in plain words which row is incomplete and what it lacks, the cursor is in the missing field, everything typed stays |
| R3 | After the row is completed or removed, the same form saves, with every row in its order |
| R4 | A row added and left wholly empty is left out without a message. Rows complete by today's rules save as today. Server rules are the only other check |
| R5 | Creating and editing a brand behave the same |
| R6 | All existing tests pass unchanged |
| R7 | The check comes before the save; the lines that send the brand and open the next page are unchanged |

## Results (Linux cloud session, Google Chrome headless)
- R1: all three cases reproduced on create and edit. Unchanged `cw/web/app.js`: 12 run, 10 failed (a save was sent); the 2
  passing tests are the unchanged behaviour of R4. With the fix: 12 run, 12 passed.
- R2-R5, R7: met by those 12 tests and the diff (additions only).
- R6: `tests.test_w1a` 15 run, 15 passed here; the rest is left to `cw-tests` on the pull request.
- How it was run: Chrome is not at the macOS path the tests expect, so a local wrapper pointed `harness.CHROME` at it
  (`--no-sandbox`). First run of the new test had two faults of its own, corrected before these figures: it counted the
  page's workspace-state request as a save, and reused a form left open by an earlier test.

## Known limits
- One incomplete row is named at a time, the first in form order.
- A row with nothing typed whose `#` was deleted is still sent and refused by the server, as before.

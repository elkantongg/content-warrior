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

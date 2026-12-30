# repair.patch: notes for the run
Base 8f71d0e. Files: office/board/model.js, office/board/page.js, office/ledger.js, office/page_stub.js, office/test_office.py. Apply: `git apply repair.patch`.
## What it does
1. model.js reads `GHOST verdict: pass|fail` followed directly by `commit: <sha>`. Nothing looser.
2. ledger.js puts office/grants.json into ledger.json. A ledger made after the refusal that opens exactly the task's closed files ends the permission item; the other reason is named, else "Task #n is next".
   Every tab reads ledger.json after each reading, its own or another tab's, and keeps the newest.
3. A silent (over 60 min, under 24 h), open record outside the queue: owner unknown, "ended without proof". The banner says Unknown only while the owner does; a claim or queued task keeps the banner.
4. ledger.json holds the newest entries up to 14,000 bytes; ledger-older.json the rest, read on request; unreadable is said on the page.
## How to check
- `python3 -m unittest office/test_office.py` (305 tests).
- Named tests (class Dashboard):
  1: test_ghosts_verdict_with_a_commit_line_is_read
  2: test_a_permission_that_is_on_main_is_not_asked_for_again, test_every_open_tab_follows_the_new_ledger, test_the_ledger_carries_the_grants
  3: test_a_record_that_lapsed_reads_the_same_everywhere
  4: test_the_page_and_its_ledger_leave_room, test_the_first_load_stays_small_however_long_the_history_is, test_older_entries_are_read_when_asked_for, test_older_entries_that_cannot_be_read_are_named
- After the merge: cw-board runs; open ledger.json (has "grants", "more", at most 14,000 bytes) and ledger-older.json; on the page press "Show N older entries".
## Assertions changed (list in the pull request)
- test_the_page_and_its_ledger_leave_room: was page + max(21,529, ledger) <= 144,000; now page + largest ledger.json that ledger.js writes (run as cw-board runs it) <= 144,000.
- file-list assertion: also accepts ledger-older.json.
- traced(): the new GHOST form counts as a delivery. show(): takes grants and a reading time. page_stub.js: serves ledger-older.json.
## Records in the tests
Real ids, times and first lines. Reconstructed: #199's record as "reviewing" at 11:38 UTC (GitHub keeps only the last text) with later renewals left out; task bodies hold only their Depends and Files lines.

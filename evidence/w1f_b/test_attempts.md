# W1f-B test attempts (session 15)
1. `tests/test_w1f_b.py` alone: 8/8 on the first run.
2. Full suite attempt 1: 115/116 (`test_run_attempt1_failed.txt`). `test_w1f` expected the old disclosed-limits
   dict. The new `max_context_kib` limit is a deliberate disclosure. Marked "W1f-B contract change" in the test.
3. Full suite attempt 2: 116/116 (`test_run.txt`).
4. Eval harness fixture dry run: 14/23 checks. This is expected, because the canned fixture text contains JSON
   and no valid proposal ops. It checks plumbing only and is NOT AI.
5. Live G5 attempt 1: 403/1010 (User-Agent blocked by Groq's edge). Adapter fixed; stub test added; 8/8.
6. Full suite after the UA fix: 116/116 (`test_run.txt`, replacing attempt 3's file; attempt 1's failed run is kept).
7. Live eval run 1: aborted by a harness KeyError after 5 requests (kept).
8. Live eval run 2: 26/27 (G8 failed; SB-L mis-measured by the harness, kept and labelled).
9. Live eval run 3 with the corrected harness: 28/29 (model proposed locked edits; app refused them).

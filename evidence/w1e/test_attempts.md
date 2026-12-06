# W1e test attempts (failed runs kept)

1. **`test_w1e` run 1: 3 failures, 5 errors.**
   - App defect: `rq_` and `pp_` ids were missing from `validation.ID_RE`, so every request and proposal route
     returned 400. Fixed.
   - Test defect: the scope test asserted `R1/E` was absent from a whole package, but the response-format example
     contains `R1/E0012`. It now checks the context block only.
   - Test defect: the 413 test sent a real 1 MiB body. The server correctly refused before reading it, so the
     client hit a broken pipe. It now declares the length instead (as the W1a test does).
2. **`test_w1e` run 2: 1 failure, 1 error.** These were the two remaining test defects from run 1. Run 3 passed 11/11.
3. **Migration test: 3 attempts.** All three were harness problems: loading the `af17192` store module as a package
   and supplying the required project fields. The migration itself passed on the first real execution.
4. **Full suite run 1 (81 tests): 4 failures.** All four were W1a/W1d assertions on the old "AI unavailable"
   wording and `ai_runtime: null`. These are intended contract changes. The tests were updated with comments,
   listed in `docs/W1E_ACCEPTANCE.md`.
5. **`test_w1e_browser` run 1: error.** The Video script tab was absent because the test's draft had no
   selected deliverables (tabs follow deliverables). This was a setup defect, and a debug run confirmed no page
   errors. The setup now selects deliverables.
6. **A4 round trip, run 1** (`pp_264cf150c7260fb6`, workspace deleted): valid, 16/16 ops accepted. Two UI defects
   were found:
   - The declared-tool input truncated the label at 120 characters. The limit is now 200.
   - Proposed fields were listed alphabetically. They now follow the plan's field order.

   Run 2 used the same reply text with the new request id substituted. It is the recorded result
   (`evidence/w1e/a4/result.json`).

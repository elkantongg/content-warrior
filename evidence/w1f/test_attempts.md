# W1f failed test attempts (kept with denominators)

1. Targeted run of W1a/W1d/W1e/W1.5 after the first implementation: 10 failures, 2 errors (41 tests).
   - **Real defect:** the v6→v7 migration failed with `FOREIGN KEY constraint failed` on a database with
     proposals: rows copied into the rebuilt `ai_requests` before `DROP TABLE` did not clear the deferred FK
     violations the drop counted. Fixed by copying aside, dropping, recreating, then re-inserting.
   - Expected contract changes: runtime status shape, schema version, task scope, capability text.
2. Second targeted run: W1e tests passed alone but failed in sequence — the new rejected-op memory refused ops a
   previous test had rejected (intended behaviour; test helpers made distinct).
3. W1.5 route sweep: conversation routes returned 400 instead of 404. **Real defect:** `cv_`/`ms_` ids were
   missing from the shared id pattern, so every conversation read failed validation. Fixed.
4. W1f server suite, first run: setup failed because a plan required an approved direction (finding R5, gate
   removed). Then 4 failures from the test harness restarting the server without the fixture variable.
5. W1f browser suite: races between the old and new page (waits now name the workspace / empty thread), a CSS
   uppercase label, and the Stay path restoring the address asynchronously (test waits for it).
6. First full run: 105/108 — W1e browser test used the default task (scope now enforced); plan tabs hidden
   without deliverables; a same-workspace navigation in the browser test. Fixed; final run 108/108.
7. A screenshot showed a literal "null" on the partner page (render passed a null node). **Real UI defect**,
   fixed in `render()`.

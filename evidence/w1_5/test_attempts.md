# W1.5 failed attempts (kept; denominators preserved)

Session 12. Each entry is a run that failed, why, and what changed. Criteria were not changed.

1. **W1a suite after the first implementation: 13/15.**
   - A9 failed: the capability list gained "Marketing office" and "Editing studio" (both unavailable).
     This is a contract change; the assertion was updated with a W1.5 note.
   - A10 failed: `setTimeout` (a debounce for saving the last route) and the word "typing" in a comment
     in `app.js` broke the project rule against timers.
   - **Real defect against the project rule.** The debounce was removed: the route is now saved on each
     completed navigation, de-duplicated. The comment was reworded.
2. **W1b–W1e server suites: 53/55.**
   - W1c R5/R6 read per-reference storage detail without naming a workspace. Detail is now returned only
     for `?workspace=`. Contract change; the test passes the workspace.
   - W1e `test_v4_to_v5` expected user_version 5; v4 now migrates through v5 to v6. Contract change.
3. **W1b–W1e browser suites: 11/12.** W1c storage view counted asset rows for every brand; rows are now
   shown for the active workspace only. Contract change. The W1b tests that set the removed brand
   `<select>` now switch with real clicks on the rail (C2 stale test included).
4. **`tests/test_w1_5.py` import: 0 run.** `T2` lives in `test_w1c`, not `test_w1b`. Harness defect.
5. **W7 route sweep, first run: 15 of 90 requests were not 404.**
   - 10 were a test-filter defect: brand-only routes with no id of workspace A (B's own lists) were
     included. The filter now keeps only requests that carry an id of A.
   - **5 were real ordering findings (rejected, but not with 404):**
     - `direction_promote` and `proposal_accept` returned 400: the body was validated before the
       project's workspace was checked.
     - With B's own project, `plan_create` from A's plan id returned 409: B's state was checked before
       the source plan was looked up.
   - **Fixed:** `Handler._scope` now checks that the project belongs to the workspace before any body is
     read. `Planning.create_draft` looks up the source plan, scoped, first.
   - Re-run: 76/76 → 404, row counts unchanged.
6. **`tests/test_w1_5_browser.py`, first run: 5/7.**
   - The test's `switch()` helper waited for the workspace chip, which only exists on project pages, so
     it timed out on the brand page. Test defect.
   - Separately, a screenshot showed the monogram option in the icon picker was invisible: the global
     button text colour was light on a light tile. **Real UI defect, fixed in CSS.**

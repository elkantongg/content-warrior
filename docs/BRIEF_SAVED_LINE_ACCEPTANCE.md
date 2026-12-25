# Brief: the saved-versions line never falls behind the page (#186, acceptance)

Criteria written before any test run. Synthetic (fictional) data only. Test: `tests/test_brief_saved_line_browser.py`.
Source: the open minor finding on pull request 185.

Two cases, each first shown by a browser test on the real page that fails on current `main`:

- Case A, save still unanswered: the page reads a version while the save is pending; the answer then arrives or is lost.
- Case B, address carries `?saved=N`: another tab saves; the kept form is redrawn or checked.

A case that cannot be shown is recorded as not reproduced and not changed.

- SL1 Both sentences about saved versions (the line beside the buttons and the `?saved=N` sentence) agree with the newest
  version the page has read.
- SL2 Typed words stay; nothing is sent again by itself.
- SL3 If a read fails, neither sentence claims an empty record or a current version.
- SL4 All existing brief tests pass unchanged.

## Result (2026-12-24, cloud container, headless Chromium)

- Both cases reproduced. Against `origin/main`'s `cw/web/app.js` all 6 new tests fail; with the repair 6/6 pass.
- `tests.test_brief_saved_words_browser` 6/6 and `tests.test_brief_revision_browser` 43/43 pass, unchanged.
- Run with `harness.CHROME` pointed at the container's Chrome from outside the repository; a plain run here skips
  browser tests. Not checked on macOS.
- Limits: a save made elsewhere shows only after the page reads again. After a lost answer or a 409, if no read has shown
  a version newer than the save started from, the line says "Saved versions have not been read since this save attempt.",
  also when a read made while the save was pending showed nothing newer (wording unchanged from #184).

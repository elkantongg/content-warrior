# Brief: words about saved versions (#184, acceptance)

Criteria written before any test run. Synthetic (fictional) data only. Test: `tests/test_brief_saved_words_browser.py`.

The line beside the brief form's buttons states only what was last read from the server.

- SW1 A first save is stored and its answer lost; the page reads the record (redraw, or "Check saved versions"):
  no "No brief saved yet." while a version exists. The test fails without the repair.
- SW2 Typed words stay; nothing is sent again by itself.
- SW3 With truly no saved version, "No brief saved yet." still appears.
- SW4 If the read fails or is unreadable, the line claims neither an empty record nor a current version.
- SW5 Existing brief tests pass unchanged.
- SW6 After a lost answer or a 409, before any new read, the line does not repeat the earlier "No brief saved yet.".

## Result (2026-12-24, cloud container, headless Chromium)

- New tests: 6/6 pass. Against `origin/main`'s `cw/web/app.js`: 5 fail, SW3 passes (it already held).
- `tests.test_brief_revision_browser`: 43/43 pass, unchanged.
- Limit: the line reflects the last read, not later saves made elsewhere.

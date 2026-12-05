# W1c test attempts, failures included

Criteria in `docs/W1C_ACCEPTANCE.md` were fixed before implementation and were not changed. Each
failure below was fixed in the app or in the test. When a fix was in the test, the reason is given.

## Baseline (before any W1c change)
- Full suite **44/45** (`baseline_before_w1c.txt`). W1b `test_z_no_server_errors_logged` failed:
  a traceback came from writing an error response to a socket that had already reset. **Real app
  defect**, fixed under R7 (`_error()` swallows BrokenPipe / ConnectionReset / timeout).

## Server tests (`tests/test_w1c.py`)
- **Ingest last-second decode, first draft.** It also rejected on any "rror" in ffmpeg's stderr.
  That would have rejected the valid VFR fixture, whose muxer prints harmless warnings. Changed
  before the test run: the check now uses only the exit status with `-xerror`. Verified that the
  tail-corrupt file passes the first-second decode and fails the last-second decode (exit 183).
- **R5/R6 quota test.** The first margins were guessed and did not separate "upload allowed" from
  "job refused". Re-derived from the measured fixture sizes (T2 18,066,790 B; T3 3,301,534 B) as a
  1044 MiB quota. This was a test-setup error; the pass condition was unchanged.
- Final: 11/11.

## Manual browser checks (built-in browser, temp workspace, own server PID, stopped by PID)
Three **real app defects**, found and fixed before the automated click-through:
1. The live preview was blank on first load (`stage.paint()` was never called in `mount`).
2. Rhythm: the "no target set" hint stayed visible after a target was set.
3. Rhythm: target-lane segments were drawn in the text colour, which was invisible on the dark
   lane. They now alternate accent and background.

## Browser click-through (`tests/test_w1c_browser.py`)
Attempt log, in order:
1. **2 errors.** `#promote` was never found (a consequence of failure 2). The headline-family
   change measured **0.0000** pixels changed.
2. Same 0.0000. The test had hard-coded "Futura" as the new family. It now picks a detected
   installed font from the page's own option list.
3. Still 0.0000, but the computed style had changed. **Test-harness defect:** `cdp.shot()` clipped
   with viewport coordinates, while CDP expects page coordinates, so after scrolling it captured an
   unchanging region. Fixed by adding the scroll offset.
4. Supporting text changed **0.68 %** of the preview, under the fixed 1 % bar. The replacement
   test text was about as long as the original, so few pixels moved. The test input is now a
   clearly longer text (three lines). The 1 % criterion is unchanged.
5. Failed waiting for an atmosphere-tab element after the reload. That wait was the test's own
   wrong assumption (a reload returns to the default tab), so it was removed.
6. The partner page's evidence links lacked the annotated shot. **Test defect:** the K13 step's
   direct API save (which makes the page's revision stale) omitted `evidence_links`, which cleared
   them. It now sends them unchanged.
7. `.stage-head` was null after a reload. The wait had matched the old document before the reload
   took effect. Added a reload helper that waits for the new document.
8. **5/5 passed.**

Note: select and range controls are set by script with a dispatched `change`/`input` event, as in
W1b C2. Text fields and buttons use real mouse clicks and keyboard insertion.

## Full-suite runs
See `test_run.txt` (three consecutive runs for R7).

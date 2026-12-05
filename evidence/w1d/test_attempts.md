# W1d test attempts (failed attempts kept)

Baseline before any W1d change: `python3 -m unittest discover -s tests` → **61/61**
(`baseline_before_w1d.txt`). Caveat: the run started at the baseline commit, but the first F1/F2
edits to `cw/consultation.py` were made while it was running. The fully clean baseline is W1c's
committed 61/61.

## Server tests (`tests/test_w1d.py`)
1. **Attempt 1: 4 of 7 passed** (the lifecycle, cross-scope, precondition and F1 tests).
   - `test_d`: `BrokenPipeError`. The test sent a real 5 MiB + 1 body, and the server correctly
     refused it on its Content-Length before reading. Test-side fix: declare the oversize length
     and send a few bytes.
   - `test_f2`: a request timed out after ~530 requests. **Harness defect:** `tests/harness.py`
     never drained the server's stderr during a run. The 64 KB pipe filled with request-log lines
     and the server blocked on its own log write. The bisection (`atmosphere = {}`) was a red
     herring; the validator returns in 60 µs. Fix: the harness now drains stdout and stderr in
     background threads. This also protects earlier suites, which stayed below the limit by
     chance.
   - `test_z`: failed as a consequence of the `test_f2` hang (the server had to be killed).
2. **Attempt 2: 7/7.** F2 fuzz: 1472 mutations; 1407 rejected (400/404/409) with the DB unchanged
   after each; 65 were valid and saved; 0 server errors.
   - Before W1d, the F2 mutation `transitions.preferred = [{}]` reached `set()` on an unhashable
     value. That raised `TypeError`, which became a 500.
   - **Criteria wording issue, not changed:** D/F2 said "the DB is unchanged". That holds for
     every rejected mutation. A mutation that replaces a free-text value with `"x"` (or similar) is
     a valid edit and is saved. The test records these separately instead of treating them as
     failures.

## Click-through (`tests/test_w1d_browser.py`)
1. **Attempt 1: fail.** The keyboard Move down step had no effect: the CDP `keyDown` carried no
   `text`, so Chrome never activated the button. Test-side fix: send `text: "\r"`. The pointer
   drag before it had passed.
2. **Attempt 2: fail.** After a page reload the test waited for the script list, but the open tab
   is in-page memory and resets to the first tab on reload. Test-side fix: click the Script tab
   after the reload. All earlier assertions passed (D2, D3, D5, D6).
3. **Attempt 3: pass.** **Attempt 4: pass** (with `CW_CAPTURE=1`: screenshots and
   `resources.json`).

## Manual check in the app's browser pane (not evidence, recorded for honesty)
A real pointer drag of storyboard card 1 onto card 2 reordered them (1024 px viewport). The save
message vanished because `mount()` rebuilt the message element. Fixed by setting the message after
the remount.

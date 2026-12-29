# #227 trial (NEO, preparation; base origin/main 0f5d55a). Run: `node repro.js [office folder]`; `patch -p1` of repair.patch in the repository root.

## Passes
- repro.js: 33 cases, all fail on main's code, all pass with repair.patch; guard (failed call discards nothing) holds on both; about 1 s; most calls in 60 min seen there 52, cap 58 unchanged.
- Existing classes Dashboard, Proof on unpatched main: OK (2 min 5 s).

## Not yet passing: existing tests with the patch (Dashboard, Proof, Status, Reading)
Rerun: 79 run, 3 fail; then a one-line fix (beside() had dropped `lost`) made `test_the_briefing_follows_the_objective` pass (run alone) and repro 33/33. The other two still fail; the classes were not rerun after the fix, nor the fixture variant of item 1.
1. `test_a_normal_day_raises_no_false_alarm`: its stand-in task has no body, so point 1 says "Queue waits". Needs the fixture `body:'Depends on: none'` in `Dashboard.page`; no assertion changes. Not yet verified with it.
2. `Proof.test_no_other_stored_value_stops_the_page`, paths `attempt log` (and `log.0` in that run): it wants Live after 8 min; point 4 counts unreadable noted calls as used up (no call for 60 min). Contradiction. The patch counts them only when `log` is not a list (junk entries are ignored, as `test_the_stop_at_58_calls` requires). Lead decides: change that test for `attempt log`, or the point.
3. Passes: a package named by an unwatched pull request may still be the objective; the pull request itself never is. Lead confirms this reading of point 2.

## Cause
- model.js `office()`: "About to start" looks at no dependency, refusal or hold. `beside()` returns early unless Idle/Blocked and `lost` replaces the text; `brief()` takes only the first direct record and makes `lost` the objective.
- model.js silence text names "long tests" with no record.
- page.js: stored values are trusted past `sound()`; a throw in `show()` stops the script; a rejected old reading waits for the old attempt's 6 min.
- board.css/page.js: a lone "Unknown" li lands in the 7px grid column.

## Repair
- slim keeps `dep` (null: unreadable), `old`, `bare`, `touched` (updated_at not explained by a read comment), `cut` (50 pulls listed). `unfinished()` follows `waits_for`. New title "Queue waits".
- Grant refusal is an attention item with the files from the notice (CW-REFUSED body kept to 1500 characters).
- `beside()` runs whenever nobody holds the claim; banner shows while the queue has a second fact.
- page.js: one gate (`store.get`, channel) checks each key's form and rejects `toString`/`valueOf` keys; `show()` wraps `draw()` and discards on a throw; `discard()` keeps noted calls and hold, forces one early reading per opening.
- Point 5: class `rest` on the two "Unknown" li (page.js; board.css unchanged).

## Tests in office/test_office.py
- Points 1-3: `Dashboard`, with `self.show` (model). Point 4: `Proof`, with `self.page` (port `altered`, `old`, two-tab cases). Empty `Proof.KNOWN`; add short[].url, data.lock.1/2, office.seen to its walk. One named test per sentence; the repro names map one to one.
- Expected added time: under 10 s (repro runs in about 1 s; page cases start node once each). Job `plan` 200 s now, limit 240.

## Risks and open points
- "Last change" is read as: not explained by comments. A grant opened on main leaves the refusal standing until the task starts.
- A refusal older than the 100 newest comments is not seen.
- Dependency line: `declares` of control.py is only approximated (HTML tags and entities not removed).
- An older stored reading has no `dep`: "not known" until the next full reading.
- "Office work" now covers "Switched off", "Quota-limited", "Waiting for you" titles while fresh outside work runs; the room seats by title.
- A wholly unparsable stored attempt is not counted as used up (existing test "not JSON" wants 5 calls).
- Not checked: browser layout, GHOST-style full value walk beyond Proof's.

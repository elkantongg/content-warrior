# Pull request 7: fresh work-package view (read-only audit, issue #142)

Head audited: `79c3e38d7bf6f24290e7e18d9f25640464d3c093` (`claude/epic-carson-mubcze` → `main`; open, matches the live PR).
By reading only: nothing was run or tested. Base is `042fd97`, 74 commits behind `main`.

## What the user gains
Reopening "What this needs" or pressing Refresh reads the package again, shows loading/fresh/failed, lists what moved since
the previous read, and marks upstream work changed since approval. Today the first read is kept until the page redraws.
The gain is narrow: actions that call `reload()` already redraw the card, which also discards the "previous read". The
comparison therefore mostly serves changes made elsewhere (another tab or page view) while this card stays on screen.

## Requirement served
`docs/VIDEO_REQUIREMENTS.md`, "Adaptive creative delegation and user control": D3 (one record, no disconnected copies).

## Defects and risks (`cw/web/office.js`, line numbers at the head above)
1. **Reopen or Refresh wipes bridge work (serious, new).** Lines 456, 462, 467 and 490: each read rebuilds `bridgeFromTask`.
   Shows as: type a request, prepare a package, paste the AI reply, close and reopen (or Refresh): all of it is gone, as is any
   proposal under review. The base kept it (`dataset.loaded`). Text typed during a slow refresh is lost too.
2. **False "change unknown" warnings.** Lines 404–407 and 420: an absent record is stored as `null`, and `null` on either side
   means unknown. Shows as: with no approved direction or no plan, every second read warns "change unknown (identity not
   recorded)" and "No change" never appears. A newly approved direction reads as "unknown", not as changed.
3. **Revision printed twice.** Line 479: plan and direction labels from the server already contain the revision
   (`_check_refs` in `cw/office.py`). Shows as: "Plan 1 (draft, revision 7) rev 7".
4. **"No change" can be false.** Lines 403–411 and 416: change requests, instructions, brand decisions, authority and selected
   context are not compared. Shows as: request changes or approve a brand decision elsewhere, Refresh: "No change in sources
   or inputs", although the package below differs.
5. **Index keys.** Lines 408 and 410: removing or inserting one input or upstream task shifts later rows. Shows as: untouched
   items listed as both "new" and "no longer in the package".
6. **Availability dropped.** Line 409: with a `null` identity, a change from missing to available reads as "unknown".

## Authored tests: `tests/test_package_freshness.py`
Nine by count in the file: 5 static (lines 37–66) and 4 Node helper tests (80–102). Never executed (the PR says so).
- They can fail: all would on the base (`packageIdentity` is absent), and the helper tests assert real outputs.
- Static tests only look for strings. Moving or inverting a guard can keep them green; no test drives open, Refresh, overlap,
  failure or navigation. Lines 57–60 would fail on a banned call, but prove nothing about behaviour.
- The helper tests skip without `node`, so a pass may cover only the 5 static ones.
- None covers defects 1–6: the fixture always has a direction and a plan (lines 24–33), masking defect 2.

## Other product files
`docs/PARALLEL_PACKAGE_FRESHNESS.md` (new): criteria PF1–PF11, honestly marked UNTESTED. It does not mention defect 1.
The 9 new tests raise the `tests` inventory, so `tests/run_regression.py` (pinned at 1012) needs a reviewed pin update.
No server, schema or CSS change; `data-stale` is set but unstyled, so only the status line marks an earlier read.

## Recommendation: correct
Keep the idea; do not merge as is. Before testing: keep the bridge subtree (and its typed text) across reads (1); treat
"no record" as a real value (2, 6); drop the extra "rev N" (3); compare the other fields or narrow the "No change" wording
(4); key rows by identity (5). Then add a browser test for reopen with a typed reply, and helper cases with no direction.

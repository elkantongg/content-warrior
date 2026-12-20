# CW-PARALLEL-PINNED-PART-NAVIGATION-01 — navigable pinned references (parallel, source only)

Status: **PROPOSED / UNTESTED** parallel branch work (founder parallel delegation `042fd97`, instruction `678678f`). This doc does not
amend accepted F4-D.3 / F4-D.3R results; Q12, F4-B.1 and `c751c2b` 1,071/1,072 remain FAILED. No merge, release or gate change.

Baseline: main `678678f46709e5985c34dce32f0064584073f5d4` (= `2012858` + instruction). Excludes versions reports `aff4bb0` / `318daa8`,
freshness `526e4e4`, PR #7 and other evidence branches. No `ownerChanged` hook; `cw/web/app.js` untouched.

## Audit (before code)
- Server `RecordRefs.pinned_part` (`cw/recordrefs.py`) is the only source. Every answer carries `id, kind, address, scope, label, digest,
  digest_verified, trusted, states, newer_exists, sent_to_ai:false`. Outcomes: `unverified` (+`explanation`; untrusted without diagnostic, or
  the pinned part missing — then no `portion`/`permissions_now`), `content` (trusted, +`portion, json_size, budget, permissions_now, content`),
  `diagnostic` (untrusted with `diagnostic=1`, +`diagnostic_label, diagnostic_content`), `too_large` (+`narrower_total, narrower` ≤ 250,
  `explanation`). A portion is always interpreted against the **original pin's** scope (`_portion(kind, scope, pinned, portion)`), ≤ 80
  characters; a nested `too_large` lists narrower parts of that portion, all of which the whole-pin grammar accepts. Bad grammar → 400,
  missing item → 404. The 64 KiB budget and 250 list cap are server-side.
- Main `showPart` in `cw/web/inline.js`: replaces `pre` with raw JSON and buttons; no root/back/breadcrumb; no typed address; no listed vs
  total; any unknown outcome rendered as `too_large`; no per-pin request sequence or ownership guard (late answers draw into a hidden or
  replaced entry); a diagnostic descendant only labels the diagnostic outcome, not `too_large`; no response identity check.

## Criteria (fixed before code)
- **PN1 viewer.** Per-pin viewer (`[data-rr-viewer]`) inside its thread entry. Path = breadcrumb from root; Root, Back and each crumb are
  explicit actions; Retry re-asks the current intent. `[data-rr-content]` pre still shows the head line (`address · part · digest …`).
- **PN2 listed vs total.** `too_large` shows the explanation, "N listed of T narrower parts" and, when T > N, that the rest are not listed
  and can be asked for by exact address. A filter (`[data-rr-filter]`) hides non-matching listed buttons only (no request, no invented
  entries) and shows "k of N listed match". Empty narrower list: an honest "no narrower part" message.
- **PN3 exact address.** `[data-rr-address]` + `[data-rr-go]`: trimmed, non-empty, ≤ 80 characters, else refused locally with no request.
  Sent unchanged as `portion` on the same pin endpoint; the server stays the sole scope/trust authority; a 400/404 is shown as failed.
  Typed addresses are placed directly under root (they are relative to the original pin), never under an unrelated crumb.
- **PN4 one GET per intentional action.** Show, portion, Back, crumb, Root, Retry, Go and Inspect anyway each send exactly one GET; filter
  sends none; no automatic fetch, polling, timers or background work; Hide sends none.
- **PN5 states.** `data-rr-view-state` = `loading | ready | failed | closed`, with a text status (`[data-rr-status]`). While loading the old
  part is cleared (never shown as current). Failure keeps the previous committed path; the breadcrumb advances only on a valid answer.
- **PN6 ownership.** Each request captures a per-pin sequence, the viewer's creation `state.nav` / `state.wsEpoch`, and requires at
  dispatch and at both settlements: latest sequence, viewer open, connected, same nav and epoch. Hide, thread replacement (entry rebuilt),
  route/workspace change and overlapping requests (either settlement order) never draw a stale part or error. Pins are independent.
- **PN7 identity.** An answer must match `id, kind, address, scope` of its pin, `sent_to_ai === false`, boolean `trusted`/
  `digest_verified`, a known outcome with its required fields (above), `portion` equal to the requested one (`null` at root) whenever
  present, `permissions_now` = `{pictures:{}, references:{}}` of objects with boolean `available` (string reason when unavailable);
  `content` requires `trusted && digest_verified`; `diagnostic` requires a diagnostic request and `trusted === false`; `too_large` requires
  an array of ≤ 80-character strings, integer total ≥ listed, `json_size > budget`. Anything else → failed "answer does not match", nothing
  rendered as success.
- **PN8 diagnostic.** `unverified` offers "Inspect anyway (not verified, not context)" (`[data-rr-diagnostic]`) as an explicit choice; never
  auto-entered. While the current path entry is diagnostic, a banner (`[data-rr-diag-banner]`) is visible for every outcome (including
  `too_large`, failure, loading) and descendants inherit it; Root and reopening reset to normal.
- **PN9 safety.** Text only (textContent / text nodes); unavailable pictures/references as "(not shown)" placeholders labelled
  "availability as of this answer"; no media, links, filenames beyond existing text, new data, API, editor/renew/withdraw change, AI call
  or write. Server, schema, contracts, 64 KiB budget, 250 cap, pin immutability unchanged. Existing selectors `data-rr-show, data-rr-content,
  data-rr-portion, data-rr-diagnostic, data-rr-renew, data-rr-withdraw` preserved.

## Verification plan
New module `tests/test_parallel_pinned_nav_browser.py` (existing headless-Chrome harness, `HOLD3` holds, synthetic data only, writes no
evidence files). Original tests and inventory pin 1,012 untouched. Execution requires separately admitted resources; default 0 runs.
Evidence-write isolation: the module writes nothing under `evidence/`; run it only in a disposable checkout/worktree, never the
evidence-bearing main checkout (D8/Q12 lesson).

## Results (source only, UNTESTED)
- Criteria `59f0f8367f2c0132b071c86f30302944948bd25f` committed before code `90035e78f372779114e5fd9672d9fb0a276354a6`. Changed: `cw/web/inline.js` (pinned inspection only: `refEntry` uses `pinViewer`; `showPart`
  removed; editors, renew, withdraw, pinning chooser unchanged), new `tests/test_parallel_pinned_nav_browser.py` (15 test methods: PN1 1,
  PN2 1, PN3 2, PN5 1, PN6 6, PN7 1, PN8 1, PN9 1, compatibility 1). Discovery delta +15 if collected; inventory pin 1,012 and original tests
  untouched. **0 executed** (no syntax, discovery, browser or test run: no admitted resources). No acceptance inferred.
- Known limits / to check at first admitted run: the route-change step uses `#/brands?brand=…` as "another route" (any real route change
  suffices; adjust if that hash is not routable); workspace step assumes fixture workspace `a.B` in the rail (as F4-D.3R Q4); `S.Performance.big
  (None, 300)` sizes are asserted as preconditions (`section:scenes` too_large, 250 listed < total), not assumed; REWRITE answers are
  test-only mutations of real answers. Filter matches substrings of listed addresses only. Cancelled navigation is not exercised. The
  existing F4-D.3 S22 test relies on `[data-rr-content]` being hidden until an answer; preserved (pre hidden while loading/failed).
- Evidence isolation: module writes no evidence; run in a disposable worktree only.

# CW-PARALLEL-PINNED-PART-NAVIGATION-02 — one corrective package (source only)

Instruction: main `ca6526892c9334a562adf34ad8298100b0205a9f` (dispatch issue #12). Continues `ac74a29d9bca3874086b80c952a7028a2f25534d` on permitted
branch `claude/epic-carson-hw7dz3` (descendant, no merge/rebase/force). Fixes the four review findings together; PN1–PN9 stay except where
tightened below. Server contract re-read at `cw/recordrefs.py` `pinned_part` (788–821): `head` always carries `id, kind, address, scope, label,
digest, digest_verified, trusted, states, newer_exists, sent_to_ai:false`; `unverified` adds only `explanation` (no `portion`/`json_size`/`budget`/
`permissions_now`); every other outcome adds `portion` (requested portion or null), `json_size`, `budget` = `CONTEXT_BUDGET` 65,536 and
`permissions_now`; `too_large` iff `json_size > budget`, `narrower = nar[:250]`, `narrower_total = len(nar)`; `diagnostic` only when untrusted
and `diagnostic=1`; `content` only when trusted. Server sets `trusted = digest_verified = ok`; the client does not rely on that equality.

## Criteria (fixed before code)
- **PN10 envelope (replaces the PN7 checker).** Identity: `id, kind, address, scope` and `digest` equal to the pin's listed values;
  `sent_to_ai === false`; boolean `trusted`/`digest_verified`; `trusted ⇒ digest_verified` (never trusted inferred from digest_verified);
  known outcome. `unverified`: `trusted === false`, string `explanation`, none of `content, diagnostic_content, diagnostic_label, narrower,
  narrower_total`; `portion`/`json_size`/`budget`/`permissions_now` may be absent, but any present one is checked as below. Other outcomes:
  `portion` present and equal to the request (null at root), `budget === 65536`, `json_size` a non-negative integer, valid
  `permissions_now`. `content`: `trusted`, `json_size ≤ budget`, `content` key, no diagnostic/narrower keys. `diagnostic`: a diagnostic
  request, `trusted === false`, `json_size ≤ budget`, string label, `diagnostic_content` key, no `content`/narrower keys. `too_large`:
  `json_size > budget`; a normal request requires `trusted`; `narrower` an array of distinct non-empty strings ≤ 80 characters with
  `narrower.length === min(narrower_total, 250)` and integer `narrower_total`; string `explanation`; no `content`/`diagnostic_content`.
  Any failure → failed "answer does not match", no raw display, no breadcrumb advance. No client hashing, no new API.
- **PN11 diagnostic intent.** The viewer holds one mode (`normal | diagnostic`) separate from pending and committed crumbs. Only
  "Inspect anyway" enters diagnostic; only Root ("Root (normal view)") or close/reopen returns to normal. Typed, listed, crumb, Back and
  Retry requests use the current mode and never change it. The banner is visible whenever the mode is diagnostic (loading, ready, failed,
  any outcome). A Root control (`[data-rr-root]`) is visible whenever the mode is diagnostic or the path is deeper than root, including a
  pending or failed diagnostic request at root; it asks for the normal root.
- **PN12 staged render.** The answer is validated and rendered into detached nodes first; only then are the path, crumbs and view swapped in.
  A validation or render exception is a visible failure with unchanged crumbs and no drawn data; the request handler catches every
  exception (no unhandled rejection). Ownership/sequence checks stay at dispatch and both settlements and also before the swap.
- **PN13 fixtures.** A valid synthetic plan (≤ 200 entries per array, `planning.MAX_ITEMS`): 200 scenes with 1,000-character voiceovers
  (≤ 2,000 allowed), 200 cards, shots and tasks; prerequisites asserted (whole plan and `section:scenes` too_large, > 250 narrower parts,
  item within budget). Independent pins use distinct valid scopes (never a duplicate active pin of the same record and scope).
- **PN14 tests.** Focused cases for: trust/digest flags, wrong digest, budget, cap/length mismatch, contradictory keys, oversized content,
  diagnostic root Root exit, failed diagnostic keeps intent (typed Go stays diagnostic; Root leaves), render exception without crumb advance
  or unhandled rejection; original PN cases updated to the fixture. Original tests and inventory pin 1,012 untouched; 0 executions unless
  admitted.

## Results -02 (source only, UNTESTED)
- Criteria PN10–PN14 `3230d63ffe9edf790a7671625354922869ba1130` committed before code `031518d10a79948ff26216b532034f20a6f80712` (`cw/web/inline.js` pinned viewer
  only) and tests `c996451f764442bf5b3e373faf9fcd77e5fe0ac7`. Findings 1–4 addressed: `rrCheck` follows the actual contract (digest identity,
  trusted ⇒ digest_verified, budget 65,536, sizes, outcome/trust/key consistency, list length = min(total, 250), distinct entries, unverified
  without portion allowed); viewer-level diagnostic mode with a persistent Root (normal view) exit; staged render with every exception caught;
  fixture 200 per array (1,000-character voiceovers) with asserted prerequisites; independent pins use whole plan + `section:cards`.
- Tests: 18 methods (15 prior, PN8 and independent-pins updated; +3: PN10 envelope with 11 contract mutations, PN11 failed diagnostic
  intent, PN12 render failure). Discovery delta +18 if collected. **0 executed** (no syntax, discovery, browser or test run). Inventory pin
  1,012 and original tests untouched.
- Limits: mutations are test-only rewrites of real answers; the render-failure case hooks `JSON.stringify` for a marked value (test only);
  permission entries are checked for `available`/reason only; label/states/newer_exists not validated; filter matches listed addresses only;
  cancelled navigation not exercised; route step uses `#/brands?brand=…`. Run only in a disposable checkout (module writes no evidence).

# CW-PARALLEL-GLOBAL-NOTES-CONTINUITY-01 — global founder notes continuity

Owner: Claude. Baseline: main `020bfac` (= `fbafc44` + coordination instruction only). Authority: `docs/AGENT_HANDOVER.md` entry of the same ID (founder standing 042fd97/4284f76, 22 Dec scope clarification). Source-only package: 0 executions of any kind. Not accepted until independently reviewed and run.

## Scope
`settingsPage`, `founderPrefs` and new `gn*`-prefixed helpers in `cw/web/app.js`; this document; `tests/test_gnc01_browser.py`; PROGRESS and the Claude handover section. No change to routes, `api()`, dialog, guard, workspace state, storage, other pages, backend, schema, AI or context contracts, or earlier evidence.

## Producer facts (read at baseline, not executed)
- `GET /api/founder-preferences` → `store.get_founder_prefs`: never-written row = three `""` + `updated_at: null`; otherwise the row with `updated_at` from `store.now()` (`YYYY-MM-DDTHH:MM:SS.mmm+00:00`).
- `PUT` → `validation.founder_prefs` (unknown keys refused; missing/`null` → `""`; `str.strip()`; lone surrogates and control characters other than tab/LF/CR refused; limits 4000/6000/4000 code points) **before** `store.set_founder_prefs` (upsert, then a separate read). The reply is the full row read after the write: no compare-and-swap, no version; it can contain a later concurrent write.
- Notes are stored in `founder_preferences` only; W1.5 tests (`tests/test_w1_5.py` lines 92, 408) already check they are absent from workspace data and AI packages.

## Criteria (fixed before the source change)
- **G1 Read validation.** The form is populated only from a row of exactly the producer shape: four keys, three strings already in server-canonical form within limits, `updated_at` either a real UTC calendar timestamp in the producer format or `null` with all three fields empty. Malformed, failed or non-JSON reads show an explicit unavailable panel (`gn-unavailable`) with no editable blank; storage and scope sections still render. 401 and stale navigation keep the router's existing handling.
- **G2 Preserved surface.** `[data-testid=global-notes]`, `#pref-working_style`, `#pref-taste_notes`, `#pref-review_preferences`, the submit button text and the global/AI-exclusion copy are kept. Intentional empty values are valid and can be saved.
- **G3 Field feedback.** Per-field bounded feedback mirrors the server conservatively (Python `str.strip()` whitespace set, code-point length, control characters, lone surrogates). The raw text is never altered by validation. Trimming the server will do is disclosed before saving and in the receipt.
- **G4 Dirty guard.** Raw dirty = any textarea value differs from the verified base. It composes with the existing `state.leave` and `state.guards` (in-workspace leave and workspace switch); no other guard or draft is cleared.
- **G5 Ownership.** Before and after every await, nav, shownHash, location.hash and wsEpoch must match the values captured when the page was drawn, and the exact form must be mounted in `#main`; otherwise no status, redraw, adoption or route change.
- **G6 One attempt.** While a save or check is in flight all textareas are read-only and every button disabled; a programmatic second submit is ignored. The attempted payload and the base snapshot are frozen.
- **G7 Pre-save read.** A deliberate save with a real (normalised) change makes exactly one GET first. If it fails, is malformed, or differs from the opened base (any field or `updated_at`), no PUT is sent and a read-only comparison (opened / stored now / attempted / unsent draft) is shown; nothing is adopted, merged or overwritten. No normalised change → no request at all, with copy that does not claim the stored notes are unchanged.
- **G8 Honest concurrency.** The page says the read-then-write cannot exclude another writer (no CAS); no fake version.
- **G9 Receipt.** One PUT. Only a producer-shaped reply with non-null `updated_at` later than the base and fields equal to the normalised attempt is a valid receipt; it becomes the new base. 400 is a definite refusal (validation precedes the write) with the draft kept. Any other failure, non-JSON, malformed, older or different reply is **unknown**: never described as not stored, not resent, Save blocked.
- **G10 Reconciliation.** "Check stored notes" makes one read-only GET. Equality with the attempt is labelled as equality, not attribution, and only then adopted. Otherwise the comparison is shown and the block stays. "Discard draft and load stored notes" discards only after the shared confirmation and re-reads by the existing route.
- **G11 Bounds.** No retry, retransmission, polling, merge, new persistent record, new route or network beyond: the initial GET, and per explicit action one pre-save GET + one PUT, or one check GET. Nothing is sent to a workspace or AI context.
- **G12 Tests (source only).** Fictional fixtures only, independent per method; intercepts armed before the action and kept through settlement; response-stage real-commit/lost-reply proof by an independent API read, separate from simulated shape faults; exact request counts. 0 executed.

## Results
Source and tests authored; nothing executed (0 runtime/test/CI/syntax/parse/browser). See the Claude handover section for SHAs and limits.

## Known limits
- The race between the pre-save GET and the PUT remains (no backend CAS by scope).
- No `beforeunload` prompt (would add a window listener outside the authorised helper scope); closing the tab with a dirty draft is not guarded.
- A conflict leaves the user with comparison and explicit discard only; there is no in-page rebase by design.
- Equality after an unknown outcome is not attribution; a different stored value is not proof that the attempt failed.

## Amendment GNC02 — CW-PARALLEL-GLOBAL-NOTES-CONTINUITY-02 (preregistered before the source change)
Owner: Claude. Source: #126 `e5abbd2` merged onto coordination main `9b1c5c7`. Same scope and limits as above; 0 executions. Responds to the 01:13 SGT review. Criteria G1–G12 stand except where amended here.
- **H1 Owner states.** *Live* = nav, shownHash and wsEpoch equal the values captured when the page was drawn and the exact form is mounted in `#main`. *Owned* = live and `location.hash` equals the captured hash. *Suspended* = live but not owned (the shared leave confirmation is pending). *Stale* = not live. `settingsPage` checks the hash too before its first render and guard registration (amends G5).
- **H2 Suspension.** After every await: stale → nothing is drawn, adopted or sent; suspended → no PUT is sent after a pre-save read, and any settled outcome (receipt, refusal, unknown, conflict, no-PUT) is recorded in local form state (`G.unknown`, `G.held`) without touching the DOM. The held outcome is presented only when the form is owned again and the user deliberately interacts with it (pointer down or focus inside the notes section). No timer, polling or refetch. After Stay the form never stays busy: the first interaction resumes it.
- **H3 Guards.** `state.leave` is composed with any previous value, not replaced; `state.guards` is appended to, never cleared. Both are read-only and return nothing once the form is stale. The guard covers a raw draft, an attempt in flight, an unknown outcome (also when the raw text was restored) and a held outcome. The leave description names an in-flight or unknown save so the shared prompt's "nothing has been saved" is qualified. Same-hash re-route, tab close and workspace-switch prompt wording are shared code and stay disclosed limits.
- **H4 Discard.** "Discard draft and load stored notes" is one guarded action: all controls are locked before the shared confirmation; on settlement it rechecks ownership, the draft and the attempt object; on Stay/cancel it unlocks with nothing changed; on confirm it calls the existing route (one GET) without writing the raw text into the authoritative base. Never on a stale form.
- **H5 Conflict block.** A failed, malformed or differing pre-save read sends no PUT and says "No PUT was sent". It sets a terminal conflict: Save stays disabled; the read-only comparison shows Opened / Stored now (or unavailable) / Attempted / Draft frozen at Save. The base is unchanged. Exits: explicit discard (H4), or "Check stored notes" (one read-only GET) that finds a producer-shaped row identical to the opened base including `updated_at`, which only lifts the block; nothing is adopted.
- **H6 Unknown check.** One GET per click. Rejected as contradictory: malformed, `updated_at` null, not later than the opened base, or earlier than the latest timestamp already seen in this form. A row equal to the attempt and plausibly later is adopted with the equality-not-attribution label. Anything else keeps the unknown state, shows the comparison and never retries.
- **H7 Producer-shaped refusal.** Only a 400 whose body is exactly `{"error": <string>}` is a definite refusal (every 400 on this route is raised before the write). Any other status or body is unknown.
- **H8 Newlines.** Textareas report LF only. Dirty, no-op and adoption comparisons use the stored value with CR/CRLF mapped to LF; a stored CR is disclosed, and saving writes LF.
- **H9 Tests (source only, supersede GNC01 test assertions where stated in the file).** CDP Fetch routing that continues unrelated requests while waiting for the targeted method; B real no-op vs deliberate clear; D two distinct synthetic workspaces; frozen pre-refusal row; pending GET/PUT then leave Stay vs Discard; pending reload confirm locking; conflict and failed pre-save; unknown with restored raw and older snapshot; invalid receipt; exact request counts. 0 executed.

### GNC02 results (source only)
Criteria `17c29a8` before source `6a03e1b`, tests `bf02221`. 0 executions of any kind (no run, syntax check, parse, browser or CI); nothing is verified.
Remaining limits: no CAS (race between pre-save GET and PUT); same-hash re-route, tab close and the workspace-switch prompt wording are shared code
and not changed (a same-hash re-route discards a draft without a prompt); a held outcome waits for a pointer or focus inside the notes section after
Stay; a committed PUT whose reply arrives after Discard is not shown anywhere (the stored row is visible on the next open); the package test's
producer preconditions (`test_t`) are unverified; timestamp order relies on the producer's fixed UTC format and is never treated as a version or attribution.

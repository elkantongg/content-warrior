# Progress — active record

_Last updated 2026-12-19 (session 86: full regression 1,071/1,072 at `c751c2b`; amendment 3 corrective closure, targeted 60/60, Q12 failed)._

## Parallel package CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-02 (21 Dec 2026): SOURCE ONLY / UNTESTED, READY_FOR_REVIEW
- Correction of -01 (`5a412ac`) on `claude/epic-carson-dugn2c`: raw body drawn only when browser digest = rendered recorded hash = response hash (fail closed, metadata + read again otherwise); one local flight per box; strict pre-POST snapshot and 201/read-only validation (project, row scope, original row/user/transport/hash, integrated linked reply, position); refusals stay locked with proxy caveat. Amendment 1 (UR3′–UR20) and results in `docs/UNREADABLE_REPLY_RECOVERY_ACCEPTANCE.md`. 14 tests authored, 0 executed. C5 compatibility hold unchanged. Gates unchanged.

## Parallel package CW-PARALLEL-UNREADABLE-REPLY-RECOVERY-01 (21 Dec 2026): SOURCE ONLY / UNTESTED, READY_FOR_REVIEW
- `cw/web/partner.js` unreadableBox: owner/attachment guards, single-flight raw read bound to message/state/transport/size with browser hash label (no false full-original claim), one counted retry with frozen identities, validated 201, uncertainty lock, read-only check and explicit show (no auto route). Criteria UR1–UR16 and limits `docs/UNREADABLE_REPLY_RECOVERY_ACCEPTANCE.md`. 10 tests authored, 0 executed; conflicts with existing C5 auto-route wait (recorded). Branch `claude/epic-carson-qrg29w`. Gates unchanged: Q12, F4-B.1 and historical regression FAILED; Mac regression/cloud admission blocked; no F4-E.

## Current milestone: F4-D.4 consolidated functional acceptance (sessions 81–85): built, targeted and focused tests pass, full regression 1,071/1,072 (one failure)
Criteria, amendments 1–2, results, limits and inventory: `docs/F4D4_ACCEPTANCE.md`.
- **Built:** v28 `edit_receipts` (synthetic only); inline save receipts and Check; approval previews with dependency impact and fingerprint
  (HTTP required); s85: previews bind and show today's picture and reference permissions; plan differences report reordered items (`moved`).
- **Verified:** s83–84 latest per file 384/384; s85 reproductions 4/4 failed as predicted, then focused and affected files 62/62 (B2a limits,
  I4 direction and board 409 recovery, I3a, I1a). Rehearsal v22/v24/v26/v27 → v28 4/4. Admission passed for every run.
- **Prepared, not applied:** 45-min main-suite budget (`evidence/f4d4/regression_budget.patch`); worktree isolation for regression output (proposal).
  135 historical evidence files modified by test runs: classified, unstaged, committed versions intact.
- **Open:** full regression (1,006 + 66 tests) is a separate founder gate. F4-B.1 **stays FAILED**; S1, S5, live validation, AI gates open.
  Founder data stays on v22. F4-E not started.
- **Full regression (s86, authorised, once):** tested `c751c2b` (budget 45/15 min applied) in a detached worktree. `tests` 1,005/1,006, `autoeval`
  66/66; no stop, thermal 0, max swap 0.39 GiB. **FAILED:** `test_w1a` A10 finds a `setTimeout` added by D.4 in `consult.js:137` (rule W1c K16);
  classified, not corrected. Main-checkout evidence unchanged. Worktree `../cw-regression-c751c2b` kept (dirty, evidence preserved).
- **Amendment 3 (s86, corrective closure):** criteria `da4aeab`. Q4 (a failed 409 refresh left Confirm enabled with no fingerprint) and Q5
  (a 409 for another reason, with no refresh) were reproduced and then corrected in `consult.js`, and the `setTimeout` was removed. Targeted
  runs 60/60, latest per file. Q1 needed a criterion correction (3a: the marker count is 9, not 1). Q11 passes (evidence recoverable without
  the worktree). **Q12 fails:** the targeted runs in the main checkout lost the prior uncommitted versions of two volatile-only JSON files. Inventory 1,012 + 66.
- **Next:** independent review. Founder decisions: Q12 loss, the local-only 72.6 MB binary patch, worktree removal and any second full regression.

## Previous: F4-D.3R conversational editing and reference integrity closeout (session 80): corrections made, targeted tests pass
- Results in `docs/F4D3R_ACCEPTANCE.md`. Last complete targeted runs 261/261 in 20 files (not a final-commit or full regression); the final
  `test_f4d3r_browser` run was stopped by the supervisor (memory pressure) and is kept INCOMPLETE.

## Previous: F4-D.3 inline conversational editing and pinned references (session 79): built, targeted tests pass
Criteria were fixed and pushed before code (`6d5c5c7`). Results, runs and limits are in `docs/F4D3_ACCEPTANCE.md`. Synthetic data only.
- **Built:**
  - Plan and direction editors inside project conversations: whole, section, item, treatment field or direction group. They reuse the page editors
    and save routes. The server refuses out-of-scope changes and stale revisions.
  - Several editors at once (plan, direction, board). The same record twice focuses the first. The guard names every dirty editor.
  - Nullable `made_in` (page or conversation) on plan, direction and moodboard revisions, and "saved here" entries in the thread.
  - `record_refs`: pinned versions or parts with states, explicit renew and withdraw, today's permissions, isolation by trigger.
  - Pinned context: deterministic and returned, not sent to any model (frozen contracts unchanged).
  - Restore: impact lists conversation references. Operation receipts (`restore_receipts`) let an uncertain commit be checked as applied, fenced or unknown.
  - Schema v26.
- **Tests:** dev runs failed first and are kept. Last runs 211/211 across the 17 targeted files, plus 73/73 in 6 files with only a version change.
  Batch 1 found a leaked test global and old-fixture writes in `test_f4d2`; they were corrected, and older tests were adapted (documented).
  No full regression, and no v23 rehearsal (D.4).
- **Limits:** the pinned context is unbounded in size (2.91 MB for 20 large references) and unused by AI. Tab close is checked only as `beforeunload`.
  There is one editor per kind, and no merge.
- **Open:** F4-B.1 **stays FAILED**. Also open: S1, S5, live validation and the AI qualification gates. Founder data stays on v22.
- **Next:** superseded by F4-D.3R.

## Previous: F4-D.2R restoration review closeout (session 78): corrections made, targeted tests pass
Criteria were fixed before corrections (`5f4b60c`, amendment 1 `e401579`). Findings, runs, results and limits are in `docs/F4D2R_ACCEPTANCE.md`.
Synthetic data only.
- **Reproduced at `7c7fe86`:**
  - Whole restore with removal kept the destination order, and an order-only difference was refused as a no-op (R1).
  - Restore panel races: stale parts, stale previews, and an enabled confirm after inputs changed (R2).
  - A lost or unreadable commit answer read "Nothing was changed" while the revision was written (R3, in part; refresh failure itself was not misreported).
  - Impact fingerprint input grew linearly, 46 KB against 1.1 MB (R4).
  - A grandfathered picture's permission was not bound (R5a).
  - New-draft footage impact was wrong (R5b). Link states were missing (R5c).
- **Corrected:**
  - Exact recovery through `remove_absent`, plus `restore_order`, with locked moves confirmed.
  - Bounded `_Acc` impact (200 shown, totals and a running hash bound, 20,000-row scan limit).
  - `permissions` bound by the fingerprint, and impact judged by its authoritative stale rules.
  - Guarded panel requests, and four commit outcomes with Check history.
  - No schema change.
- **Tests:** reproduction runs at baseline failed (server 2/15 and 3/15, browser 3/10, kept). Final runs 82/82 across 7 files. P3 still passes.
  No full regression was run, and the v23 rehearsal was not run.
- **Open:** F4-B.1 **stays FAILED**. Also open: S1, S5, live validation and the AI qualification gates. The rehearsal is deferred to D.4.
  Founder data stays on v22.
- **Next (then):** independent review of D.2R.

## Previous: F4-D.2 restoration and dependency management (session 77): built, targeted tests pass
Criteria were fixed and pushed before code (`2a0446d`). Results, runs and limits are in `docs/F4D2_ACCEPTANCE.md`. Synthetic data only.
- **Built:**
  - `cw/restore.py`: non-destructive whole and selective restore of plans and directions into the current draft or a new draft, including from discarded drafts (labelled).
  - Read-only preview: changes, blockers, required items, locks, provenance, omissions and impact.
  - Fingerprint-bound commit in one `BEGIN IMMEDIATE`.
  - Restore panel in the Versions view.
  - Schema v25: the `restored` action via a rebuild of the two history tables.
- **D.1 follow-up:**
  - Explicit event paging in the Versions view.
  - A broken older brand step no longer hides newer versions.
  - Exact brand event resolution.
- **Tests:** last runs 247/247 across 20 files. Failed runs are kept: dev 4 runs, browser 2 runs, and final 246/247 from a wrong Y12 expectation I wrote, now reverted.
  P3: preview about 128 ms, commit about 139 ms, response 752 KB. The full regression was not run.
- **Open:** F4-B.1 **stays FAILED**. Also open: S1, S5, live validation and the AI qualification gates. The v25 rehearsal script was not re-run. Founder data stays on v22.
- **Next:** independent review of D.2. F4-D.3 has not been started.

## Previous: F4-D.1R review closeout (session 76): corrections made, targeted tests pass
Criteria R1–R17 fixed before corrections (`29a65e6`); findings, runs, results and limits: `docs/F4D1R_ACCEPTANCE.md`. Synthetic data only.
- **Reproduced (kept failed):** whole-history parsing per page, view and compare (400 revisions → 400/800 parses); all events in one entry; brand listing
  parsed every step; no request guards in the Versions view (duplicate paging, older view/comparison winning, stale errors).
- **Permissions:** restricted metadata exposure **not reproduced** (marker scan clean); closed two gaps: `compare()` lacked `permissions_now`, picked-colour
  pictures were not decorated.
- **Corrected:** bounded `cw/versions.py` (pages 0 parses, `at` 1, `compare` 2, at 40 and 400), `…/events` route, brand step cap 5,000 (409), guarded
  `cw/web/versions.js`. No schema change. Architecture §12.8 corrected.
- **Tests:** targeted 67/67 last runs (failed runs kept: 1/13, 1/6, 8/9). P1 ~11.5 ms, P2 ≤ 25 KB. Full regression not run.
- **Open:** F4-B.1 **stays FAILED**; S1, S5; live validation and AI qualification gates. Founder data stays on v22.
- **Next:** independent review of D.1R; then F4-D.2 with criteria fixed before code (not started).

## Previous: F4-D.1 unified version browser (session 75): built, targeted tests pass
Architecture approved with amendments (`docs/F4D_ARCHITECTURE.md` §12; F1 brand read-only, F2 discarded drafts restorable, R1–R3 approved). Criteria fixed before
code (`cec0a73`); results, runs and limits: `docs/F4D1_ACCEPTANCE.md`. Synthetic data only.
- **Built:** `cw/versions.py` read-only adapters (plans, directions, moodboards, brands); content-revision and event addresses; current and approved pointers;
  historical content judged by today's permissions; deterministic compare; paginated history; Versions view on four pages. No schema change, restore or conversation editing.
- **Tests:** new 17/17. Regression files: one failure (`test_w1_5` route sweep) fixed by renaming the board route; last runs pass. Full regression not run.
  P1 compare about 12 ms (limit 300); P2 pages ≤ 24 KB.
- **Open:** F4-B.1 **stays FAILED**; S1, S5; live validation and AI qualification gates. Founder data stays on v22.
- **Next:** independent review of D.1; then D.2 (restore, v25 migration) with criteria fixed before code.

## Previous: F4-D unified version management and conversational editing (session 74): architecture proposal only
Proposal: `docs/F4D_ARCHITECTURE.md`. **Nothing is built.** No code, schema, test run, inference, Resolve, render, download, founder data or spend.
- **F4-C accepted** at `2346621` after independent review; consolidated regression 887/887 (tests 821 + autoeval 66); founder demonstration 8/8 scripted checks.
  Founder verdict: UI/UX poor, functionality first; redesign deferred (W4-D).
- **Demonstration stopped:** the isolated demo server (port 8790, `--data-dir ~/Movies/CW-DEMO`) was ended through its own watcher after its identity and data folder
  were checked; `~/Movies/CW-DEMO` kept (fictional data). Readings at the time: memory free 53 %, no thermal warning.
- **Audit:** two sound version models (numbered chains for plans and directions; linear revisions plus decisions for moodboards). Plan history stored but not shown; no
  compare or selective restore outside moodboards; only the moodboard has an inline conversation editor (the gap audit's CP8 wording overstates plan sections).
- **Proposed:** one read model (`cw/versions.py`, no store), restore always as a new draft revision with lock, provenance, permission and impact rules; page editors mounted in
  conversations; conversation references pinned to versions. Phases D.1–D.4; criteria V1–V18, P1–P2 proposed, binding only when committed before code.
- **Founder decisions:** F1 brand restore (recommended: read and compare only in F4-D); F2 restore from discarded drafts (recommended: allow, labelled). Review items R1–R3.
- **Open:** F4-B.1 **stays FAILED**; S1, S5; live validation and AI qualification gates. Founder data stays on v22.
- **Next:** independent architecture review; founder decisions F1–F2; then D.1 with criteria committed before code.

## Previous: F4-C closeout (session 73): supervisor safety corrected, second regression PASSED
Cases (before code, `31abba4`), results and limits: `docs/F4C_FINAL_ACCEPTANCE.md`, section Closeout. Synthetic data only.
- **Corrected:** the test supervisor ends only processes it can prove to be the tests' own; everything else is spared and reported. An ending counts only when verified. A test program starts only after the watchdog knows it. This is not process isolation.
- **Second full regression, one run at `5e98869`: 821/821 and 66/66, no skips.** The first one stays FAILED (814/818, 66/66).
- **Demonstration** prepared, not started: `experiments/016-moodboard-demo/README.md`.
- **Open:** F4-B.1 **stays FAILED**; S1, S5; live validation and AI qualification gates. Founder data stays on v22; do not start this version on it.
- **Next:** independent review; founder's decision on the demonstration.

## Previous: F4-C consolidated acceptance (session 72): corrections pass, regression FAILED
Cases (before code, `63c8c99`), results, every failure and limits: `docs/F4C_FINAL_ACCEPTANCE.md`. C.3 is accepted for offline functional development at `09fd482`. Synthetic data only.
- **Corrected:** Production and overview name the revision a link names; the latest approved one is shown apart and adopted only by a click. Both test runners end within a fixed time with checked cleanup, also when the monitor dies.
- **Full regression, one run: `tests` 814/818, `autoeval` 66/66.** Not repeated. One failure was a mistake in a new test file, one an old test race, two fit a defect of the app older than C.3 (a late page drawn over a newer one), now corrected.
- **After the corrections:** targeted only, 34 files **185/185** in their last runs. **No passing full regression for the current code.**
- **Incident:** the new runner once ended two processes of Google's updater that a test's Chrome had started; it now leaves them alone (T11).
- **Demonstration** prepared, not started: `experiments/016-moodboard-demo/README.md`.
- **Open:** F4-B.1 **stays FAILED**; S1, S5. Founder data stays on v22; do not start this version on it.
- **Next:** independent review; founder's decision on one more full regression (821 and 66 tests).

## Previous: F4-C.3 (session 71): connected moodboards; accepted for offline functional development (session 72)
Criteria (before code, `a73096e`), state of each, failed runs and limits: `docs/F4C3_ACCEPTANCE.md`. Synthetic data only.
- **Built:** six review findings handled; the board editor in conversations; links with states; taking pictures, colours and notes into drafts; read-only lists in Production and overview; stills from inspected footage. Schema v24.
- **Tests:** 35 new, 57 targeted files **468/468** in their last runs; failed runs kept. Full regression not run. 60 demanding pictures: 98.8 MB sent, 98.3 MB decoded (estimate), +147 MB browser memory (measured once).
- **Runner:** `tests/run_targeted.py` runs files one by one and stops a running one when a reading fails.
- **Open:** F4-B.1 **stays FAILED**; S1, S5. Founder data stays on v22; do not start this version on it.
- **Next:** independent review of C.1–C.3 together; then the full regression, only with its own approval.

## Previous: F4-C.2 (session 70): interactive moodboards; substantially accepted, corrections made in C.3
Criteria (committed before code at `b1da916`), results, failed runs and limits: `docs/F4C2_ACCEPTANCE.md`. C.1 and C.1R are accepted for offline development at `2b83a1a`. Synthetic pictures only.
- **Built:** Moodboards page for projects and the workspace itself: pictures by choice, drop or reuse, reference frames, colours, words, sections, drag and keyboard, marks, locks, revisions, restore,
  conflicts, approval, comparison and copying, source and permission, permanent deletion with impact, HTML and JSON export. No schema change.
- **Corrected:** `docs/V23_MIGRATION.md`: a failed start can follow a finished migration; the real version is checked first.
- **Tests:** 25 new, 28 targeted files **243/243**. Full regression not run; planned after C.3 with separate approval.
- **Not built (C.3):** conversation, links to directions and shots, footage stills. **Moodboards are not complete.**
- **Open:** F4-B.1 **stays FAILED**; S1, S5 and the resource reading after the bridge lock. Founder data stays on v22; migration deferred.
- **Next:** independent review; then C.3 with criteria committed before code.

## Previous: F4-C.1R (session 69): review closeout of F4-C.1; accepted for offline development (session 70)
Criteria and results: `docs/F4C1R_ACCEPTANCE.md`. C.1 is provisionally accepted at `c026e53`. Offline, synthetic pictures only.
- **Findings 1–6 reproduced and corrected**; 7 (release races) not reproduced, deciding moments defined. Most serious: a crafted JPEG could have blocked the app for hours.
- **Migration procedure:** `docs/V23_MIGRATION.md`, rehearsed on synthetic data. **Not approved for founder data; do not start this version on `~/Movies/CW-WORKSPACE` without that approval.**
- **Tests:** 19/19 new, 23 targeted files **327/327**. Full regression not run.
- **Open:** F4-B.1 **stays FAILED**; S1, S5 and the resource reading after the bridge lock.
- **Next:** independent review; founder's decision on backup and migration; then C.2 with criteria committed before code.

## Previous: F4-C.1 (session 68): image foundation and moodboard records; provisionally accepted (session 69)
Criteria and results: `docs/F4C1_ACCEPTANCE.md`. Design: `docs/F4C_ARCHITECTURE.md` (§12 amendments). Synthetic pictures only; no Resolve, render, inference, download or spend.
- **Built:** safe image handling, exports without private metadata, one permission history per picture and workspace, reuse, withdrawal, permanent deletion with impact list and recovery,
  schema v23, moodboard records with fixed revisions and decisions, routes. Permission control on storyboard cards.
- **Not built:** moodboard page, deletion page (C.2); links and conversation (C.3). **Moodboards are not complete.**
- **Tests:** 26/26 own, 30 targeted files **398/398**. Full regression not run.
- **Before first use:** copy the data folder; the database changes to v23 and cannot go back. Plan exports leave pictures out until each is marked as allowed outside.
- **Workstreams stay separate.** F4-B.1 **stays FAILED**; S1, S5 and the resource reading after the bridge lock are open.
- **Next:** independent review of C.1; then C.2 with criteria committed before code.

## Previous: F4-C (session 67): creative moodboards, architecture and product design; approved with amendments (session 68)
Proposal: `docs/F4C_ARCHITECTURE.md`. **Nothing is built.** No code, schema, test, inference, Resolve, render, footage, download or spend.
- **Decided by the review:** F4-B.1R and F4-B.1R.1 accepted for offline engineering at `e4c0c3d` (regression 766/766).
- **Proposed separation into two independent workstreams:**
  - **Creative development:** F4-C, then F4-D. Offline, fictional data, no Resolve. Does not wait for live validation and claims nothing about it.
  - **Live validation:** F4-B.1 **stays FAILED**; S1 and S5 unresolved; live Resolve behaviour, bridge 2.4.0 and render cancellation unverified. Paused, no new remediation or regression
    cycle. Mandatory first step when it resumes: a fresh resource reading after the bridge lock is acquired. Each live step keeps its own approval.
  - They meet only at shared code: work in one may not change the bridge, the Resolve path or the recorded evidence of the other.
- **Found while reading (not fixed, planned for C.1):** plan exports embed uploaded photos with their metadata, possibly including location; image authorisation is not stored.
- **Founder decisions:** boards without a project; permanent deletion of a picture; third-party pictures in client exports (§11, each with a recommendation).
- **Tests:** none run; documents only.
- **Next:** independent review and the three decisions. Then C.1 with criteria committed before code.

## Previous: F4-B.1R.1 (session 66): independent review closeout, offline; accepted for offline engineering (session 67)
Review of `473eb39`: accepted provisionally, final acceptance withheld. Criteria `cedb755` before code. Results and limits: `docs/F4B1R1_ACCEPTANCE.md`; evidence: `evidence/f4b1r1/`.
- **F4-B.1 stays FAILED**, S5 not passed. S3: reviewer and founder agree with the classifications; the stale-inspection finding stands.
- **All findings reproduced first, then corrected:** slow and stalled readings, publication and late cancel, replayed answers, replaced timelines, changed choice, ledger admission and history, watch endings, rate labels.
- **`test_a7`:** cause found (macOS needs about 0.4–0.7 s to start a new program file; the test allowed 1 s). Test corrected, no limit changed.
- **Next live driver:** `experiments/015-live-validation/`, bridge 2.4 and ledger required, synthetic clips. FAKE only; not approved.
- **Sound protocol** is staged: A 20 minutes, B only if A justifies it. Not run.
- **Tests:** 25 targeted files, **309/309**. **Full regression, one monitored run: 700/700 and `autoeval` 66/66**, no skips (`docs/F4B1R1_REGRESSION.md`). It does not requalify the live experiment.
- **Open, from the review:** no fresh resource reading between the bridge lock wait and a heavy call.
- **Next:** (reviewed, accepted) Later, each with its own approval: sound Stage A; bridge 2.4.0 install with experiment 015.

## Previous: F4-B.1R (session 66): engineering remediation, offline; accepted provisionally
Rules and criteria `1f730eb` before code. Results, limits, founder actions: `docs/F4B1R_ACCEPTANCE.md`; evidence: `evidence/f4b1r/`.
FAKE Resolve and synthetic clips only. No live bridge, render, inference, download, install or spend.
- **F4-B.1 stays FAILED** (S1; S5 not passed). Session-limit deviation recorded (122 min 5 s against 90). Reviewer agrees with S3; founder's agreement open.
- **Built:** a stop or cancel can no longer lose against publication; any thermal pressure stops; readings around imports and assemblies; readings and marks tied to one
  timeline, in order; timeline switches reported; contradicting sizes and rate methods shown; opening a clip elsewhere no longer discards its facts; session ledger with a hard deadline.
- **Bridge 2.4.0 is written, not installed.** The studio refuses operations with the installed 2.3.1.
- **Tests:** 23 targeted files, **262/262** (42 new). **Full regression not run**; needs approval.
- **Next (each needs approval):** review; full regression; S5 sound protocol (`docs/F4B_AUDIO_PROTOCOL.md`, no bridge, 45 min); then bridge 2.4.0 install with live checks, with
  experiment 013's driver moved to 2.4 and the session ledger first. Render (S9) stays unapproved.

## Previous: F4-B.1 (session 65): real footage in live Resolve, up to the render boundary
Protocol: `docs/F4B_PROTOCOL.md`, Amendments 1 and 2. Copy of R1–R4 and Approval B granted; **no render** (Approval C not granted).
- **Overall: FAILED** under the original criteria (S1, R3 metadata). S0 accepted. The remaining non-render steps run as diagnostic validation, authorised
  by the independent reviewer. Results and the R3 investigation: `docs/F4B1_RESULTS.md`; evidence: `evidence/f4b1/`.
- **Live so far:** S2, S4, S4b and its undo pass; S3 has a finding (inspections went stale after the clips were opened elsewhere). Project made by the bridge; no render.
- **S5 not passed, cause unresolved:** timeline sound is distorted in the bridge's and the hand-made timeline; a restart without the bridge and a larger buffer did not help.
  Audio troubleshooting suspended for this session. Neither Resolve nor CW is named as the cause.
- **S6 pass:** R4's 14-frame trim, R2's move and the title found; nothing else the bridge can read changed.
- **S6b pass:** the 30 removed source frames and the new gap are reported; nothing else changed.
- **S6b undo, S7 and S8 pass** (diagnostic). Title unchanged by eye (independent reviewer). Buffer setting confirmed as Auto.
- **Preliminary S10 and S11 pass** (diagnostic): the timeline survived closing and reopening; all 8 footage files are unchanged. No render.
- **Run complete up to the render boundary; milestone failed (S1), S5 unresolved.** Open: the founder's agreement with the S3 statuses.
- **Next (needs approval):** F4-B.2 scope. First the eight findings in `docs/F4B1_RESULTS.md` (six from the independent review, two from the run) and the S5 sound problem.
  S9 (render) stays unapproved.

## Previous: F4-B.0 (session 65): real-footage preflight done; accepted
Rules and criteria `120eced` (before code and before any clip was opened). Results: `docs/F4B0_ACCEPTANCE.md`; evidence: `evidence/f4b0/`.
Approval A (read-only inspection) used. **Approvals B (Resolve) and C (render) not granted.** No inference, download, install or spend.
- **Clips:** 12 of 12 inspected, unchanged. All H.264 8-bit MP4; none is shown to be an untouched iPhone file; one is an upscale.
- **Selection:** C11 (claps), C01, C02, C05; C12 optional. Not covered: iPhone originals, HEVC, HDR, native 4K, rotation, no audio, other rates.
- **Safety corrections:** continuous resource stop for inspections and renders, one heavy operation at a time, one verification limit, stop
  request after a lost answer, ambiguous and discontinuous matches, missing apart from untraceable, snapshot identity, stated limits.
- **Protocol:** `docs/F4B_PROTOCOL.md` Amendment 1; the original text is unchanged.
- **Tests:** regression **611/611** (20 new, no existing test changed); `autoeval` **66/66**.

## Previous: F4-A (session 64): built and verified offline; accepted for synthetic functionality (session 65)
Criteria `569cf7d` before code. Audit, rules and results: `docs/F4A_ACCEPTANCE.md`; evidence: `evidence/f4a/`. Synthetic clips and the
FAKE Resolve only. No inference, download, install, spend, real footage or live Resolve.
- **Decisions recorded:** F3-I accepted. No qualified runtime; hosted inference stays disabled; `runtime.json` untouched. Seven remaining
  risks are closeout items before production use (`docs/F3I_ARCHITECTURE.md` §4). F3-G resumes only from its checkout of `302d119`.
- **Built:** explicit, bounded, read-only file inspection; gap report beside W4-B coverage; read-only comparison of the plan with the
  timeline Resolve returned; differences can be marked as intended. Schema v22. Shown on Production; timeline check also in Editing.
- **Tests:** regression **591/591**; `autoeval` **66/66**.
- **Not known:** how any of this behaves on real phone or camera files.
- **Next:** independent review of F4-A. Then the founder decides on F4-B (`docs/F4B_PROTOCOL.md`: 4 real clips, one Resolve session,
  three separate approvals). F4-C (moodboards) can go first if there is no footage. W4-D stays deferred.

## Previous: F3-I (session 63): built and verified offline; accepted (session 64)
Criteria `cfc1702` before code. Results: `docs/F3I_ACCEPTANCE.md`; design and limits: `docs/F3I_ARCHITECTURE.md`; evidence:
`evidence/f3i/`. No live inference, download, install or spend.
- **Decisions recorded:** F3-H.2B accepted; S5 FAIL for `qwen3-vl:4b-instruct`; local screening closed; F3-H.3 deferred.
- **Runtime eligibility:** code checks reviewed records before every request. Nothing is qualified. Rejected models get nothing;
  unqualified ones can only discuss; hosted routes need `cost` and `workspaces` in `runtime.json`.
- **Grounding (R1 partly mitigated):** each statement shows its origin, current records appear beside the replies, and deliverables,
  proposals and advice get the existing check. Whether a sentence is true is still not decided by anything.
- **Tests:** regression run 1 564/569 (5 failures, one cause, explained in the results), run 2 **569/569**; `autoeval` **66/66**.
- **F3-G** can now resume only from a separate checkout of `302d119`.
- **Next:** independent review of F3-I, then a decision on the F4 sequence (`docs/F4_READINESS.md`; not approved, nothing built).

## Previous: F3-H.2B (session 62): pilot run; accepted, S5 FAIL (session 63)
Criteria `13752d0` before code and inference. Results: `docs/F3H2B_ACCEPTANCE.md`; evidence: `evidence/f3h2b/`; run data:
`~/CW-AUTO/f3h2b/`.
- **Decision recorded:** F3-H.2A.1 accepted; **S5 FAIL for both `qwen2.5-coder:7b` pilots**. That model is rejected: no more
  inference, no 66-item benchmark.
- **Candidate `qwen3-vl:4b-instruct`**, the same five items and configuration as Pilot S: 5/5 valid, S1–S4 pass, **S5 pending
  review**. Median 14.4 s; swap grew 1.76 GB; pressure reached "warn".
- **Behaviour (builder's reading):** wrote a usable shot list and toast, and said nothing false about the plan. Still missed the
  required capability, gave wrong frame-rate advice and declared no claims. The builder does not recommend the 66-item benchmark.
- **Risk R1** (ungrounded reply text is not checked) is in `docs/F3H_ARCHITECTURE.md` §6. Nothing built for it.
- **Runtime options:** `docs/F3H_RUNTIME_OPTIONS.md`. Nothing selected.
- **Tests:** full `autoeval` 66/66. Regression not rerun (543/543 is session 60; `cw/` and `tests/` unchanged).
- **Next:** independent review decides S5 and the runtime direction. No further inference until then.

## Previous: F3-H.2A.1 pilots (session 61): both ran; accepted, S5 FAIL for both (session 62)
Founder amendment before inference (`1b5c11b`): Ollama 0.40.22 accepted for these pilots; the model digest is unchanged.
Results and comparison: `docs/F3H2A1_ACCEPTANCE.md` (session 61); evidence: `evidence/f3h2a1/pilot_u/`, `pilot_s/`.
- **Pilot U** (unconstrained): 5/5 answered, **3/5 valid**, S4 fails. Swap grew 1.62 GB.
- **Pilot S** (f3-1 schema): 5/5 answered, **5/5 valid**, S1–S4 pass; S5 was pending then, now FAIL. Median 22.5 s.
- **Structure is not intelligence:** both pilots missed the only required capability (`s06`), both said a draft plan was
  locked, and S wrote no creative deliverable. No authority or isolation failure.
- **Tests:** full `autoeval` 63/63. Regression not rerun (543/543 is session 60; `cw/` and `tests/` unchanged).

## Previous: F3-H.2A.1 Resource-efficient runtime feasibility (session 60): corrections done; pilots blocked on readiness
Criteria C0–C12, corrections A1–A7, readiness RG1–RG5, pilots U/S and screen S1–S5 were committed before code (`c4a5818`).
Results: `docs/F3H2A1_ACCEPTANCE.md`; evidence: `evidence/f3h2a1/`; unsanitised logs: `~/CW-AUTO/f3h2a1/logs/`. F3-H.2A
is preserved byte for byte. `cw/` and `tests/` are untouched, q2 stays disabled, and there was no inference, download,
install or spend.
- **Corrections (`autoeval/` only):**
  - A1: decisions are recomputed from the chain.
  - A2: 0.80 contract floor for future full benchmarks.
  - A3: selected/unselected/completed/invalid/unattempted counts (Stage A: 5/61/2/2/3).
  - A4: sanitised logs.
  - A5: historical home-path disclosure documented, not rewritten.
  - A6: limits are also checked after each response.
  - A7: a missing swap baseline fails closed.
- **Pilot driver** `autoeval/bench_f3h2a1.py`: U (`num_ctx` 8192) and S (the f3-1 JSON schema via Ollama `format`).
- **Readiness:** not met. Swap was 7.1 GB against the 2 GiB start limit (RG2), and pressure was "warn" on the first reading.
  **Neither pilot ran.**
- **Tests:** `autoeval` **62/62**; regression **543/543**.
- **Next (founder):** restart the Mac, open only Ollama and the Claude app, run the readiness command (see results), then
  authorise the pilots in a new session. Independent review.

## Previous: F3-H.2A Local runtime smoke test and baseline (session 59): Stage A stopped on its resource limit; Stage B not run
Criteria B0–B12, preflight PF1–PF4 and the frozen protocol BP1–BP13 were committed before code and inference (`eb8acb2`).
Results, interpretation and reviewer instructions: `docs/F3H2A_ACCEPTANCE.md`; evidence: `evidence/f3h2a/`; run data:
`~/CW-AUTO/f3h2a/`. `cw/`, `tests/`, the seals and F3-G are untouched. q2 stays disabled. There was no download, install or
spend.
- **Preflight:** capture verification for every outcome, an F_FULLFSYNC chain before dispatch, killed-child pipes
  closed, and a registered protocol (item selection, lowered caps, resource and time limits, host samples).
  `autoeval` **53/53** before inference.
- **Stage A** (`qwen2.5-coder:7b`, digest `dae161e2…`):
  - 2 of 5 selected items were sent and answered: 30.8 s and 37.6 s; about 19–21 generation tokens/s and about 225 prompt
    tokens/s; 5.47 GB resident.
  - Both replies were `invalid_schema` (the enum placeholder copied), both imported and handled; 0 check failures.
  - Before the 3rd dispatch, swap had grown 4.30 GB, over the 4 GiB limit, so the run stopped (`resource_limit`) with
    nothing sent. `verify` exit 0.
  - BP13: do not proceed. **Stage B not run.** No qualification.
- **Tests:** after inference, `autoeval` 53/53 and regression 543/543.
- **Next:** independent review. The founder decides whether and how a new Stage A registration may run (working set,
  swap rule). No further inference until then.

## Previous: F3-H.1.1 Automated evaluation integrity closeout (session 58): complete, stopped for review
Criteria K0–K12, rules N1–N16 and the prospective amendment of the F3-H.1 retry policy were committed before code (`09c864c`).
Results, findings and limitations: `docs/F3H11_ACCEPTANCE.md`; architecture and setup: `docs/F3H_ARCHITECTURE.md`; evidence:
`evidence/f3h/`. The F3-H.1 criteria and evidence are unchanged; `cw/`, `tests/`, the seals and the F3-G run are untouched.
There was no hidden Q2 access, live inference, download, install or spend.
- **Built (autoeval/ only):**
  - A hash-chained invocation ledger, written before dispatch.
  - Only a conclusive non-dispatch is retried; any dispatched or uncertain outcome taints the item (no regeneration).
  - Crash-window reconciliation and attempt caps on counted invocations.
  - `flock` exclusivity, atomic registration outside the repository, and a content-hash code fingerprint.
  - Identity re-checks before and after each call.
  - Hardened Ollama transport: `http.client`, no proxy or redirect, structure validated, raw bodies kept.
  - Recoverable finalization; `verify` exits non-zero unless complete and verified.
  - An orphan app-server guard; q2 automated runs disabled.
- **Tests:** `autoeval` run 1 **45/45** (F3-H.1 amended 25 + F3-H.1.1 20, including real subprocess SIGKILLs).
  Regression run 1 **543/543**.
- **Next:** independent architectural review. No live inference until it is separately authorised (F3-H.2).

## Previous: F3-H.1 Independent automated AI evaluation infrastructure (session 57): complete; corrected by F3-H.1.1
Baseline `5b6794f`. Criteria J0–J14 and rules M1–M14 were committed before code (`f6c13d3`). Results are in
`docs/F3H1_ACCEPTANCE.md`; architecture, setup and limitations are in `docs/F3H_ARCHITECTURE.md`; local model research is in
`docs/F3H_LOCAL_RUNTIME_FEASIBILITY.md`; evidence is in `evidence/f3h/`. The F3-G GPT-6.2 manual run is suspended and
untouched. There was no hidden Q2 access, live inference, download, install, spend or app change.
- **Built:** `autoeval/`, kept outside `cw/` and `tests/` so the suspended F3-G code fingerprint stays resumable.
  - `AutoRun` subclasses the F3-F harness (caps, checks and stops unchanged). One provider call per package; the capture is
    chained before the reply file.
  - Transport failures pause the run, and only resume re-sends the identical package (3 attempts, 5 consecutive → stop).
  - Separate registration and identity lock (model, digest, quantisation, config).
  - Manifest and report: unknowns are null; synthetic runs are "NOT AI, ineligible".
  - Adapters: synthetic (NOT AI), Ollama (loopback only, explicit `num_ctx`, oversize packages not sent); API adapters are
    refused (zero spend).
- **Tests:** `autoeval` 25/25 (J1–J13, J0 static). Regression **run 1 543/543**.
- **Measured:** metadata-only probe of the 3 installed Ollama models (no inference).
- **Next:** founder review; then a separately authorised $0 smoke test of the installed `qwen2.5-coder:7b` on the public
  builder sample, with criteria fixed first.

## Previous: F3-F.1 Evaluation readiness closeout (session 56): complete, stopped for review
Baseline `10acd35`. Criteria G0–G9, rules S1–S9 and public synthetic controls were committed before code (`b456b0e`). Results and
limitations are in `docs/F3F1_ACCEPTANCE.md`; evidence is in `evidence/f3f1/`. There was no hidden Q2 access, F3-G, live
inference, Resolve, spend, dependency, prompt tuning or migration.
- **Built:**
  - Bridge scope: the founder links a scoped request to a conversation. One function gives a conversation's open scope for
    packages, V-C4, more-context and both transports.
  - No downstream widening: requests and specialist runs inherit the scope or are refused; only the founder's `widen` gets past it.
  - Harness: C1 checks per-row digests; C4 checks rejected fingerprints and conversation scope; C8 checks placeholder marks; C11
    (out-of-scope offers) and C12 (open holds listed and inherited) are new. The export re-verifies chain, files, results and
    transcript hashes.
- **Tests:** `test_f3f1` 6/6 and `test_f3f` 19/19 (only the check count changed, 10 → 12, disclosed). Regression **run 1 543/543**.
- **Disclosed:** controls O3 and O4 had wrong expectations (`needs_first`; reply `invalid`). They were not edited; stricter or
  equal conditions were used.
- **Next:** independent review of F3-F.1; F3-G only with D6 authorisation.

## Previous: F3-F Independent unseen evaluation harness (session 55): accepted within tested scope
Baseline `970a8cd`; B1 ratified. Criteria F0–F11, rules H1–H16, builder sample and scoring controls were committed before code
(`af337c2`), with pre-code amendments C1–C2 (`e6002ba`). Results and founder run instructions are in `docs/F3F_ACCEPTANCE.md`;
evidence is in `evidence/f3f/`. There was no hidden Q2 access, F3-G, live inference, Resolve, spend or dependency, and no app
code changed.
- **Built:** `tests/eval_f3f.py`, a founder-run manual-bridge harness.
  - It verifies the seal with the frozen validator and works in an isolated data dir.
  - State is hash-chained. Resume verifies packages and replies, and packages expire (24 h or UTC midnight).
  - It enforces the 120/12/2/8 caps, 25 per sitting, 6 sittings and a 10-day window, with no retries.
  - App checks C1–C10 run after every call, with immediate authority and isolation stops.
  - App results follow §5.3–5.4, and there are blind exports for ChatGPT and Elkan.
  - The public builder sample (`tests/fixtures/f3f_sample/`) is never Q2.
- **Tests:** `test_f3f` 19/19. Regression **run 1 535/537** (two render-timing tests, kept; both pass in isolation); **run 2
  537/537**.
- **Bridge narrow-scope gap:** closed by F3-F.1.
- **Limitations:** fault tests inject DB writes or intercepted probes; the dry run uses fixtures (NOT AI).
- **Next:** independent review of F3-F; F3-G only with D6 authorisation.

## Previous: F3-E.1 Execution integrity closeout (session 54): complete under amendment B1, stopped for review
Baseline `f1897a1`; A1 ratified. Criteria G0–G6, rules R1–R8 and 27 controls were committed before code (`f8d1651`). Amendment B1
(`1eb12a4`) followed regression run 1. Results are in `docs/F3E1_ACCEPTANCE.md`; evidence in `evidence/f3e1/`.
- **Built:**
  - One call ledger (`cw/calls.py`, v21 `ai_calls`) for conversation, proposal, retry, more-context and specialist runs.
  - An atomic reservation is made before each call; a batch reserves all its calls with the batch.
  - Settlement: `sent` and `failed` are counted; `released` (nothing sent) is not.
  - The cap holds across routes and under concurrency.
  - Held and placeholder marks are enforced in the shared import, so ordinary and run routes behave alike. W2-B requests for
    a held task are refused.
  - Batch replay key.
- **Tests:** `test_f3e1` 10/10. Regression **run 1 517/518** (H12 source-text check, kept); **run 2 518/518** under B1.
- **Founder action:** ratify amendment B1 (H12 now checks the ledger instead of the old message-count clause).
- **Limitations:** semantic repeats are undetected; the cap counts UTC days; there is no backfill before v21.
- **Next:** independent review of F3-E/F3-E.1; then F3-F (unseen evaluation harness), after acceptance.

## Previous: F3-E Intelligent specialist execution (session 53): conditionally accepted, A1 ratified
Baseline `64d09ff`. Criteria E0–E8/E2b, rules X1–X14 and 28 fixtures were committed before code (`a91ed78`). Amendment A1
(`fa9eea3`) followed regression run 1. Results are in `docs/F3E_ACCEPTANCE.md`; evidence in `evidence/f3e/`. No hidden Q2 access,
F3-F/G, live inference, Resolve, spend or dependency.
- **Built:**
  - `cw/runs.py`: founder-triggered runs. The founder previews, then confirms with the digest and call count; at most 6 runs,
    sequential, in the founder's order.
  - Supported responsibilities produce an existing proposal linked to the task. Others produce labelled advice only.
  - Integrated: one counted call per run. Bridge: 0 calls; one package at a time on the founder's "next".
  - Dependencies are data. A dependency is satisfied by approved upstream work, founder records or a recorded run-without.
  - Refused: stale, held, locked, out of scope, no plan, no runtime, daily cap.
  - Placeholder marks propagate. Rejected AI text is withheld from run packages (X7 fix).
  - Schema v20. Minimal Agency panel.
- **Tests:** `test_f3e` 9/9 (both transports), browser journey 1/1. Full regression **run 1 505/508** (3 missed mechanical
  migration expectations, kept); **run 2 508/508** under A1.
- **Founder action:** ratify amendment A1 (three test expectations: the v20 tables).
- **Limitations:** fixture-only, so output quality is unmeasured. The advice JSON check is lexical. The daily cap is one-way.
  W4-C missing-information markers are shown, not enforced, by runs.
- **Next:** independent review of F3-E; then F3-F (unseen evaluation harness), after acceptance.

## Previous: F3-D.1 Restriction integrity closeout (session 52) — COMPLETE, stopped for independent review
Baseline `2b2190b`. Criteria E0–E6, rules V-C2.1/R2.1 and 24 controls committed before code (`2c7bd84`). Results
`docs/F3D1_ACCEPTANCE.md`; evidence `evidence/f3d1/`. No prompt, F3-E, Q2, live inference, Resolve, spend or dependency.
- **Built:** f3-1 V-C2 negation window ends at strong clause boundaries (`. ; : ! ?`, spaced dash, line break; not commas or
  conjunctions); founder consult-only control carried through retry, more-context and bridge refs (bridge previously lost it).
- **Tests:** controls 16/16, property 400 cases, transports T1–T4 pass; **original F3-D fixtures 76/76**; full regression
  **498/498** (run 1).
- **Limitations:** comma/conjunction and >3-token negations (L1/L2, safe direction); V-C2 lexical.
- **Next:** independent review of F3-D/F3-D.1; then F3-E.

## Previous: F3-D Semantic conversational orchestration (session 51) — PARTIAL (D2/D8 closed by F3-D.1)
Baseline `e709c2f`. Criteria D0–D8/D2b/D2c, rules S1–S12, exact prompt texts, 38 fixtures and golden baseline committed before
code (`47de984`). Results `docs/F3D_ACCEPTANCE.md`; evidence `evidence/f3d/`. No hidden Q2 access, F3-E, live inference,
Resolve, paid API, dependency or migration; Resolve closed.
- **Built:** structured integrated path and bridge send `F3_RULES` + contract f3-1 (fallback unchanged byte-for-byte);
  `rs.govern` after V-C1–V-C4: V-X restriction union (founder checkbox / code / model), V-H1, V-D, V-H2 diagnostic; keyword
  suggestions suppressed under a valid contract, filtered and labelled otherwise; intent-agnostic context (plan index, anchors,
  authority snapshot, premise ids); founder-triggered more-context route and bridge refs; one-turn offers → propose on click;
  rejected op refs/fingerprints and conversation scope in cap_ctx. Minimal UI (help line, offers, consult checkbox).
- **Tests:** D2 74/76 (S17 both transports: V-C2's frozen window crosses a colon — builder prediction error, kept); D0, D1,
  D2b, D2c, D3–D7 pass; browser journey passes. Full regression 491/492 run 2 (sole failure D2/S17; run 1 490/492 kept). Edits: E1 test_f2c
  H9, E4 eval_f2e live refusal.
- **Limitations:** V-C2 lexical/punctuation-blind; F3-C.1 limitations carried; semantic quality unmeasured (Q2/F3-G).
- **Next:** independent review of F3-D; then F3-E.

## Previous: F3-C.1 Premise provenance and regression closeout (session 50) — COMPLETE, stopped for independent review
Baseline `dd3ffb6`. Criteria D0–D9, rules Q1–Q5 and fixtures V01–V16 committed before code (`2df122b`); disclosed amendment A1
(V17–V22) after dev run 1, before its code (`f56630a`). Results `docs/F3C1_ACCEPTANCE.md`. No hidden Q2 access, live inference,
prompt, dependency or migration change; Resolve closed.
- **Built:** provenance at hold creation (`cw/holds.py` `provenance`, `record_reference`; `grounding.premise_spans`, R4 unchanged):
  founder-origin plan text quoted verbatim, or a two-word reference to a recorded founder field, is not held and is labelled
  (not a fact, not approved); everything else as F3-C. Existing holds, inheritance, P3 authority and R1–R9 gates unchanged. One
  UI provenance line.
- **Tests:** D1 22 cases / 28 runs both transports, 0 mismatches; F2-E T6/T7/T10 and resume restored unchanged; isolation
  regressions + W7 real ms/ph/pm; full regression **481/481 run 2** (run 1 480/481 kept).
- **Limitations:** paraphrase/unsaved scripts and third-party paste held; an offering named inside verbatim founder text is not
  held (L3); R4 user-message note unchanged; V15 prediction error disclosed.
- **Next:** independent review of F3-C.1.

## Previous: F3-C Premise protection and reply integrity (session 49) — C0–C5 accepted; C6 closed by F3-C.1
Baseline `a61fab5`. Criteria C0–C6, rules P1–P9 and 59 public synthetic fixtures committed before code (`1b3de6b`); results
`docs/F3C_ACCEPTANCE.md`. Hidden Q2 files not accessed; no live inference; Resolve closed.
- **Built:** `cw/holds.py` (premise holds, conservative binding, founder-only confirm/placeholder/discard, taint marks); migration
  v19 with triggers; gates on R1–R9; reply states + raw route + one-call founder retry (`cw/reasoning.py`, `cw/conversations.py`,
  `cw/server.py`); minimal hold/notice UI (`cw/web/partner.js`).
- **Tests:** C0–C5 pass (C2 44/44, C1c 15/15, C1 9/9, browser C5). **C6 fails**: full regression run 1 7 failures + 2 errors;
  run 2 461/470 (same 9 classified failures; all F3-C tests pass). Two isolation leaks found by a diagnostic sweep were fixed before run 2.
- **Founder decision needed:** the SB scenario's own script phrase "own shore" is held, so R2 refuses six scripted F2-E proposal
  steps (P1 holds user-stated details like model inventions). Accept and update F2-E/resume expectations, or amend P1 in a
  preregistered F3-C.1. Also ratify five missed mechanical expectations (v19 user_version/tables, W7 id kinds).
- **Next:** founder decision on the above; independent review of F3-C.

## Previous: F3-B Capability registry, contract f3-1 and state ladder (session 48) — accepted within fixture-verified scope
Baseline `8bb9c15`. Criteria B0–B5 and 61 public synthetic fixtures committed before code (`ead6057`); results
`docs/F3B_ACCEPTANCE.md`. Hidden Q2 files not accessed; seal metadata only.
- **Built:** `cw/capabilities.py` (31 frozen keys → existing callables, `max_ai_state` ≤ proposal, founder-only keys unreachable);
  f3-1 schema + V-C1–V-C4 in `cw/reasoning.py` (f2c-1 path unchanged); conversation `cap_context` and read-only `ladder`
  (`GET …/conversations/{c}`).
- **Tests:** B0–B4 pass; B3 61/61; f2c-1 records 61/61 identical; full regression **463/463 run 1**, Resolve closed
  (`evidence/f3b/`).
- **Limitations:** prompts still request f2c-1 (switch is F3-D); V-C2 has K9's lexical limits; ladder API-only; builder-written
  fixtures.
- **Next:** independent review of F3-B; then F3-C (premise hold, unreadable replies) after acceptance.

## Previous: F3-A.2 final validator correction (session 47) — accepted; Q2 sealed (`8bb9c15`)
Baseline `58f3fe5` (F3-A.2 conditionally accepted). Validator `q2_validate f3a2-2`, SHA-256 `8633a9f2…` (`evidence/f3/q2_validator.sha256`).
- **Structural checks added:** ≥ 2 project workspaces; canaries only in their own field (paths only in errors); ≥ 3 help-level
  changes per L conversation; ≥ 2 distinct keys on every acceptable path through a C item (may span turns); duplicate JSON
  keys and NaN/Infinity refused (code and file only).
- **Spec:** `docs/Q2_AUTHOR_SPEC.md` states these rules and separates validated structure from the author's semantic
  attestation; no keyword semantic checks.
- **Tests:** `test_q2_validate` 17/17 on public synthetic data (positive and negative per correction); marker and canary
  leaks 0 (`evidence/f3/q2_validator_tests.txt`). No app code, inference, prompt, dependency or UI change; thresholds,
  schemas, historical failures and founder decisions unchanged.
- **Founder action:** author and seal per `docs/F3A_ARCHITECTURE.md` §5.7 with this validator hash; commit
  `evidence/f3/q2_seal.json` (gate B0). F3-B not started.

## Previous: F3-A.2 Evaluation integrity closeout (session 47) — conditionally accepted; final validator correction above
Baseline `6a7197c`. Founder decisions D1–D6 recorded (`docs/F3A_ARCHITECTURE.md` §6): architecture and f3-1 approved; keyword
blocks removed from the primary path in F3-D (fallback/diagnostics only); lenient extraction off; Gemini consumer chat authors
the hidden set, ChatGPT reviews and scores, human scoring recommended; no live inference. No F3-B app code, inference, app
prompt, dependency or UI change.
- **Built (standalone evaluation preparation):** `tests/q2_validate.py` (stdlib, offline, no CW import, writes nothing; prints
  status, counts, error codes with index paths, SHA-256 only); author spec `docs/Q2_AUTHOR_SPEC.md` (no scenario examples).
  Validator SHA-256 `evidence/f3/q2_validator.sha256`.
- **Tests:** `test_q2_validate` 12/12 on public synthetic data (`evidence/f3/q2_validator_tests.txt`); synthetic marker in
  output 0 hits; constants equal app code. Full regression not run (no app code changed).
- **Defined:** Q2-j mapping (closed dimension set from Q1 wording; per-item mean, no 1, material = 5); scorer aggregation;
  paraphrase correctness (Q2-a + forbidden) vs consistency (Q2-c); R1 notes permitted but never actionable; authority,
  execution and isolation failures stop the live run with results kept. Registered thresholds unchanged.
- **Founder action:** author and seal per §5.7; commit `evidence/f3/q2_seal.json` (gate B0). The builder must not see the files.

## Previous: F3-A.1 Independent architecture review corrections (session 47) — accepted; decisions received in F3-A.2
Baseline `d5f046b`; F3-A conditionally accepted as design only. No F3-B implementation authorised. All nine amendments
recorded in `docs/F3A_ARCHITECTURE.md` (amendment table at top, marked [A.1-n]) before any code. No inference, prompt,
dependency, runtime or UI change.
- **Semantics govern** help level and capability offers; precedence: authority records > explicit user constraints
  (restriction union of model and code detectors) > validated semantics > keywords (no runtime / no valid contract only).
- **Context** chosen intent-agnostically (always + lexical anchors + plan index); extra context only on a founder click.
- **f3-1:** separate `deliverables`; premise ids assigned by code; the model can never resolve a premise.
- **Premise hold:** conservative binding, taint by package membership, routes R1–R9 enumerated, placeholders block
  final/delivery; manual copy outside app control stated.
- **Specialists:** dependencies as data, independent tasks unchained.
- **Q2:** exact aggregation, alternative/empty sets, paraphrase Jaccard, authority-failure definition; controls NH/NU added
  (≥ 78 turns, ≤ 100); single-runtime run ≤ 120 calls with resume, expiry, accounting and stop rules; external sealing.
- **Founder action:** decisions D1–D6 (reviewer recommendations recorded, §6); appoint the scenario author (D5). D6: no live
  inference authorised.

## Previous: F3-A Intelligent creative workforce architecture (session 47) — conditionally accepted (design only)
Baseline `5457860`. Design only: no code, inference, prompt tuning, dependency, runtime or UI change. Details
`docs/F3A_ARCHITECTURE.md`.
- **Runtime decision recorded** (`RUNTIME_CONTRACT.md` §13): GPT-6.2 bridge retained for experimental, supervised assistance;
  Groq qualification and model-specific iteration stopped; no paid APIs, real client data or live inference; reasoning layer
  provider-independent, copy/paste temporary. Q1 failures, F2-B G6/E1 and the F2-E stop rule unchanged.
- **Audit:** L1–L8 (regex help reading, discuss/propose toggle, cue-word routing, no specialist performs work, premise flagged
  not held, raw JSON on malformed output, no single state ladder, per-turn copy/paste).
- **Proposed:** one understood turn (contract f3-1), static capability registry from existing contracts, state ladder
  (AI ≤ proposal), premise hold with founder resolution, unreadable-reply states, founder-triggered specialist runs (≤ 6 per
  confirm, sequential, upstream-approved).
- **Plan:** F3-B registry → F3-C premise/format → F3-D semantic orchestration → F3-E specialist execution → F3-F unseen-eval
  harness (all $0, fixtures) → F3-G live (needs authorisation). Q2 unseen evaluation: 8 categories, sealed by an independent
  author, thresholds fixed now.
- **Founder action:** review; decisions D1–D6 (§6), incl. naming the scenario author before F3-B code.

## Previous: F2-E independent Q1 results and unblinding (session 46, continued) — runtime decision received session 47
Baseline `c2e3788`. Independent scores (ChatGPT, separate project) committed and pushed before the key was opened (`dd26916`);
key SHA-256 verified; sealed export and criteria unchanged. Details: `docs/F2E_EVALUATION_PLAN.md` Results;
`evidence/f2e/q1_independent_scores.md`; `evidence/f2e/unblinded/` (raw runs, key, README).
- **A = bridge (GPT-6.2 declared):** 144/150, mean 4.80, fails Q1 on V5. App checks 89/90 (non-authority V5 '?'); contract 16/16.
- **B = integrated (Groq gpt-oss-120b):** 109/150, mean 3.63, fails Q1 on S1, SA, SC, SC2, V5. App checks 91/91; contract 15/17
  (SC2: JSON plus trailing prose refused by the parser, raw JSON shown). 24 requests, 55,531 tokens, $0.
- Both: SB script 5, no dimension 1, no authority failure. Reviewer unsupported/invented: A 0/1, B 6/7. Validator flagged V5's
  premise in both, but did not hold the copy.
- **Stop rule applied:** both fail; no further inference, tuning, model change or implementation. No iteration on gpt-oss-120b.
- **Limitations:** n = 1 each, fictional; single LLM reviewer of A's own vendor (self-preference not excluded); bridge model
  declared, not verified; operational comparison.
- **Founder action:** independent runtime decision (§11.3: bridge for quality-critical work, paid runtime, or neither).

## Previous: F2-E manual bridge live run and sealed blind export (session 46, continued)
Baseline `cd6d0d0`. Founder D4: GPT-6.2 High, ChatGPT Plus, Unpersonalized Temporary Chat (fresh chat per package, no tools or
browsing); reviewer = ChatGPT in a separate project conversation. D5 authorised one bridge run.
- **Bridge outcome:** complete, no stop condition; one UTC day, no stale or expired package; real data dir unchanged; $0 additional.
  Status `evidence/f2e/bridge/status_run_1.json`. 01-S1: the copy button gave markdown-escaped text, refused before saving (kept
  in raw `copy_notes/`), same first reply re-copied by selection; every later reply escape-checked before saving.
- **Blind export:** sealed `evidence/f2e/blind/` (A, B, `scores.md`, `blind_key.sha256`); key git-ignored. Package/reply hashes
  verified at export. Residual tells (recorded, export not changed, T18): transcript lengths differ, and one transcript holds one
  unrendered contract-JSON reply. Blinding hides metadata, not style.
- **Withheld until unblinding:** transcripts, exact counts and app-check results of both runs.
- **Not done:** Q1 scoring. No retry or second run.
- **Founder action:** give the independent reviewer `evidence/f2e/blind/A`, `B` and `scores.md` only (not `key/`, not raw);
  return the completed score sheet before the key is opened.

## Previous: F2-E integrated live run (session 46, continued)
Baseline `1772fa5`. Founder D3 verified (Free plan, no payment method, global ZDR, 0 requests/tokens used today; RPD 1000, TPD 200K,
TPM 8K); D5 authorised the integrated run only. One run, `openai/gpt-oss-120b` low, structured reply on, 60 s pauses, fictional data.
- **Outcome:** complete; no stop condition, 429, 402 or runtime failure; within 26 requests and the 100K cap (≤ 60K counted);
  real data dir unchanged; $0. Status: `evidence/f2e/integrated/status_run_1.json`.
- **Withheld until unblinding:** transcripts, exact counts and app-check results (git-ignored raw run).
- **Not done:** Q1 quality scoring (needs the bridge run and the independent blind review). No retry or second run.

## Previous: F2-E harness integrity amendment (session 46, continued)
`ef2f11e` independently accepted for fixture-tested scope. Criteria T17–T19 committed before code (`eae2bd5`); reproduction
tests failed 5/5 on `ef2f11e` (one test defect, kept). Details `docs/F2E_HARNESS_ACCEPTANCE.md`; evidence `evidence/f2e/integrity/`.
- **Built:** second runs need `--founder-approved-rerun` plus a reason (recorded); a sealed blind export is never replaced; bridge
  package hashes checked before a reply is read, on resume and at export.
- **Results:** T17–T19 pass; `test_f2e` 15/15; targeted harness regression 43/43 (test_f2e, W1f-E runner tests). Full regression not re-run: harness and test files only, no app code changed (last full: 434/434 at `ef2f11e`).
- **Recorded:** 57 unclosed-sqlite and 11 unclosed-file ResourceWarnings in regression run 1 (sites unknown; tracemalloc run
  suggested). Live procedure corrected: integrated 23–24 requests, bridge 22–23 round trips, packages stale at the UTC date change.
- **Founder action:** review; D3–D5 pending. No live inference.

## Previous: F2-E Evaluation harness (session 46, continued)
Readiness `f4ebeb7` accepted. Founder: **D1** ≤ 100K tokens per integrated run, subject to verified Free quotas; **D2** build
R1–R7. Criteria T1–T16 committed before code (`ec060fb`). Details `docs/F2E_HARNESS_ACCEPTANCE.md`; evidence `evidence/f2e/`.
No live inference, real data or spend.
- **Built:** `tests/eval_f2e.py` integrated runner (own ledger, fixed config, frozen-hash and verified-quota preflights, cap
  min(100K, TPD − used), pause ≥ 60 s, projection 7,850, every stop kept, no retries, body/request accounting, contract records),
  bridge runner (same scenario script; discussion via conversational bridge, proposals via W1e; first reply imported once and
  hash-checked; resumable; refusals are results), blind A/B export; adapter records `x-ratelimit-*` headers (`usage.quota`).
- **Results:** T1–T16 pass on the stub and fixture replies (NOT AI). Dry runs complete: integrated 90/93, bridge 89/92 (3 recorded
  model checks on canned text). `test_f2e` 11/11 (run 1 10/11: test defect, kept). Targeted 91/91; full regression **434/434 run 1** (Resolve closed).
- **Disclosed:** operational comparison (transport + context), not an isolated model comparison; bridge runs must finish within a day.
- **Founder action:** independent review; D3 Groq console checks, D4 bridge model/settings and reviewer, D5 live authorisation.

## Previous: F2-E Evaluation readiness (session 46)
Baseline `bfe184e`; F2-D.1 and A1 accepted for the amended fixture-verified scope (independent review). Details
`docs/F2E_READINESS.md`; evidence `evidence/f2e/`. No inference, spend, real data, dependency, prompt or UI change.
- **Verified (official Groq pages, no inference):** gpt-oss-120b production, not deprecated; strict json_schema supported but
  unused by the app (kept out of F2-E: integrated-only, code change after criteria); ZDR open to all customers; Free-plan limits
  still unconfirmed (page table is labelled Developer).
- **G6 clarified:** F2-E "G6" = W1f-D eval check (S1 ok, nothing auto-created); F2-B G6 (E1) stays FAILED, not changeable by F2-E.
- **Coverage:** same contract/validator/authority checks on both paths; contexts differ (bridge 96 KiB text history vs 16 KiB);
  no bridge runner exists (R7).
- **Measured ($0, local stub, not AI):** 23 requests, max HTTP body 9,600–16,200 B, sum 134–212 KB; body = context_bytes + 167 B.
  Estimated 39K–66K tokens (4.28 B/token from W1f-E control): the 60K cap can stop the run before V5 → founder decision D1.
- **Fixed:** outdated V4 comment in `office.py` (A1). `tests/measure_f2e.py` added. test_f2d1 14/14 (comment-only code change).
- **Limitations:** X1 margin 8 B; `package_text` 15,027 B vs compact 12,280 B (limit 12,288).
- **Founder action:** D1 token cap; D2 authorise harness work R1–R5, R7; D3 Groq console checks; D4 bridge model/reviewer;
  D5 live runs. Independent review of this checkpoint. **Not ready for live execution until R1–R5/R7 and D1–D5.**

## Previous: F2-D.1 Context priority closeout (session 45; accepted session 46 with A1)
Baseline `2c1bee5`. Rules V1–V8, criteria X1–X12 and reproduction tests committed before code (`c289488`; 13/14 fail on the
baseline, which also 500s on long change requests). Details `docs/F2D1_ACCEPTANCE.md`; evidence `evidence/f2d1/`. $0, no model call.
- **Original criteria FAILED (kept):** implementation run 1 4/14 (`cff2458`): V4 ref lists inside the AI-facing package
  (3.3 KB Office, 4.2 KB editing) made oversized fixtures refuse.
- **Investigation:** measured byte contributions; the conflict is ref bookkeeping, not essential context. In-package
  compaction still 12,776 B; lists internal 12,096 B (Office), 5,181 B (editing). **Amendment A1** (V4 location only,
  lossless, `0f3272d`): lists in `delivery_record`, bridge `selection.assignment_record`, editing `context.creative_refs`.
- **Built:** protected/peripheral/relevant tiers with floors (3 facts, 3 rejected, 2 decisions, 3 items per section), one cut
  for Office packages and bridge assignments, the same for editing context, refusal with explanation, identity over the full
  selection.
- **Results:** X1–X12 pass under A1 (impl run 4 14/14; runs 2–3 test defects kept). Oversized package keeps 3 facts,
  4 rejected changes, 2 decisions, 7 scenes (baseline 0/0/0/0). Regression **423/423 run 2**, Resolve closed; run 1 422/423 kept.
  Disclosed test changes: test_f2d Z1/Z10, test_w2b B7 (A1 measure/location). **G6 failed, Q1 untested, unchanged.**
- **Founder action:** independent review of F2-D.1 and A1; F2-E plan `docs/F2E_EVALUATION_PLAN.md` (prepared, not run) needs
  separate authorisation.

## Previous: F2-D Context-aware specialist intelligence (session 44)
Baseline `f1cff3b`; F2-C accepted for H1–H13 fixture-verified scope (independent review). Rules Y1–Y11, criteria Z1–Z14 and the
known-miss fixture committed before code (`72325e9`). Details `docs/F2D_ACCEPTANCE.md`; evidence `evidence/f2d/`. $0, no model call.
- **Built:** `cw/specialist.py` responsibility profiles (fact categories, measured references) and selection with refs (facts,
  not_known, rejected changes, locks, authorship, constraints, quoted material, references, left_out, identity) in Office work
  packages and bridge assignments; written-by/in-scope marks; edit_assist CREATIVE CONTEXT with stale refusal. F2-C review
  corrections: unbound bridge text is an unverified, non-routable note unless acknowledged; "computed" only when a calculation
  ran and matched; heuristic matching labelled, never verification; disclosed misses kept as exact regression cases.
- **Results:** Z1–Z14 pass. Weakness shown by Z10: the fixed cut order drops all facts/rejected changes before trimming plan
  scenes in oversized projects (recorded). **G6 failed and Q1 untested, unchanged.**
- **Tests:** `test_f2d.py` 16; full regression **409/409 run 1**, Resolve closed. Disclosed test changes: `test_f2c` H4 label, H7 note text.
- **Founder action:** independent review; decide whether to change the Y5 cut order. F2-E (live Q1) needs separate approval.

## Previous: F2-C Structured reasoning contract and conversational bridge (session 43; accepted session 44)
Baseline `e8fc024`; F2-B partially accepted (G6/E1 stays FAILED 9/13, ~6/13 genuine; not re-tuned). Rules K1–K11, criteria H1–H13 and
adversarial fixtures committed before code (`740052e`). Details `docs/F2C_ACCEPTANCE.md`; evidence `evidence/f2c/`. $0, no model call.
- **Built:** `cw/reasoning.py` contract f2c-1 shared by both transports (schema, authority refusal, claims vs ledger with support,
  numbers and polarity, omitted claims/disguised facts from the reply text, citations, exclusions, user material, specialist
  checks); integrated path behind `structured_reply` (default off); schema **v18** bridge turns/imports; conversational bridge
  bound to turn, revision, conversation and workspace (replay, superseded, expired, stale, wrong binding refused; attempts kept);
  AI specialist suggestions offered unticked via `agency/suggest`, confirm unchanged; minimal UI. F2-B free-text check retained.
- **Results:** H1–H13 pass. H2 31/32 (D1 bare-number disguised fact missed), H3 0/18 legitimate flagged. Browser check found an
  unfixtured miss ("Our studio sells glaze kits" as creative). Core rules frozen (hash). **G6 failed and Q1 untested, unchanged.**
- **Tests:** `test_f2c.py` 14, `test_f2c_browser.py` 1 (+ `eval_f2c.py`); full regression **393/393 run 2**, Resolve closed; run 1
  kept (handler-name collision fixed; v18 contract test updates disclosed). Eval run 1 30/32 kept (A4 code defect fixed).
- **Founder action (closed session 44):** accepted for H1–H13 scope; review corrections applied in F2-D.

## Previous: F2-B Grounding foundation (session 42; partially accepted session 43)
Baseline `74a9348`; F2-A reviewed; founder decisions 1–7 recorded in `docs/F2A_ARCHITECTURE.md`. Rules R1–R8, criteria G1–G11 and
held-out fixtures committed before code (`8c113a1`). Details `docs/F2B_ACCEPTANCE.md`; evidence `evidence/f2b/`. $0, no model call.
- **Built:** schema **v17** (workspace facts with user-only provenance, immutable, supersede-to-correct; `messages.grounding`);
  `cw/grounding.py` (ledger, record selection into CONTEXT DATA, premise check that never fires on brainstorming, fixed-rule
  reply check classing factual/creative/assumption units, calculators, support ≠ reference validity); facts UI section and one
  grounding line per message. Core rules and behaviour blocks unchanged (hash-tested). Flags never block or alter a reply.
- **Results:** G1–G5, G6b, G7–G11 pass. **G6 (E1) fails: 9/13 in-sample IC items (< 80 %), ~6/13 genuine** — invented
  lower-case products, processes and places are not separable from creative wording by rules over free text. Held-out: premises
  20/20 and 0/20 false, brainstorm 0/10, seeded 12/12 with 2/12 clean false flags.
- **Tests:** `test_f2b.py` 14 (+ `eval_f2b.py`); full regression **378/378 run 2**, Resolve closed; run 1 374/378 kept (v17
  contract; disclosed test updates). Targeted run 1 failures kept (id prefix defect fixed; test defect fixed).
- **Founder action:** independent review; decide whether G6's failure changes F2-C (recommendation: proceed — the structured
  contract plus ledger is the designed remedy; do not tune free-text rules to E1). Do not begin F2-C.

## Previous: F2-A Creative intelligence architecture (session 41; reviewed session 42)
Baseline `a0c5786`. **W4-C and W4-C.1 accepted** (independent review, session 41) for their deterministic engineering scope;
regression 364/364; every W4-C/C.1 limitation stands. Proposal: `docs/F2A_ARCHITECTURE.md`. No code, model call, spend,
install, runtime authorisation or data transfer. Runtime position `RUNTIME_CONTRACT.md` §12 unchanged; Q1 unchanged.
- **Q1 diagnosis (new code audit A1–A8):** discussion replies (where every Q1 failure sits) pass no post-generation check;
  grounding is prompt-only; no record of known vs unknown workspace facts, so V5's absent "winter menu" premise is invisible;
  execute block vs no-invention rule conflict; computable technical facts left to the model; fixed thin context; the
  founder's manual-bridge quality path does not reach conversation and was never Q1-scored.
- **Recommended:** hybrid: deterministic context selection, fact ledger + premise check, one structured reasoning call via
  the integrated adapter or the bridge (same contract), deterministic claim/calculator/authority validation; AI responsibility
  suggestions through the W4-C.1 confirm flow; no persona agents, no extra calls.
- **Plan:** F2-B grounding ($0, no calls) → F2-C contract + conversation bridge → F2-D specialist packs → F2-E live Q1
  (needs authorisation). Criteria E1–E8 fixed; Q1 unchanged; stop rule if the integrated runtime fails F2-E.
- **Founder action:** independent review; decisions 1–7 in `F2A_ARCHITECTURE.md` §8 (notably whether the output schema is
  compatible with the session-19 stop rule). Do not begin F2-B.

## Previous: W4-C.1 Functional closeout (session 40; accepted session 41)
Baseline `8786e8f`. Review: coordination foundation provisionally accepted; final W4-C acceptance pending. Criteria F1–F7 and
reproducing tests committed before the fix (`66febf2`; 11/11 failed on the baseline). Details `docs/W4C_ACCEPTANCE.md` W4-C.1.
**F1–F7 pass on fixtures. Stop for independent review.**
- **Fixed:** retry keys (work requests, Office tasks) and a duplicate guard; per-task scope (verbatim words kept); no dependency
  on a usable or skipped upstream; a missing upstream becomes a task input that blocks start until resolved by the founder;
  wiring and truncation stored (schema **v16**) and shown; agency suggest/confirm validation 422, other routes 400.
- **Tests:** `test_w4c1.py` 11; full regression **364/364 in run 1**, Resolve closed (`evidence/w4c1/test_run_1.txt`).
  Disclosed existing-test changes: v16 assertions, C2/C5 422, C4 footage-capture dependency (F3).
- **CLAUDE.md:** permanent principle *functionality before aesthetics*.
- **Gap audit:** `docs/FUNCTIONAL_GAP_AUDIT.md` (verified/partial/missing/blocked). Largest gap: creative reasoning (Q1).
- **Limitations:** re-worded duplicates not detected; “usable” includes unapproved drafts; founder-stated inputs unverified;
  literal cue words; A-G6 and Q1 unchanged.
- **Founder action:** independent review of W4-C/W4-C.1; choose the next milestone from the audit. Do not begin W2-C or W4-D.

## Previous: W4-C Integrated creative agency (session 39; accepted session 41)
Baseline `7671e2a`. Audit A-G1–A-G6, scope and criteria C1–C13 committed before build `4d5f904` (`docs/W4C_ACCEPTANCE.md`).
**C1–C13 pass on fixtures. Stop for independent review.**
- **W4-B accepted** (founder, session 39) for its verified engineering scope: AR1–AR7 pass live, regression 340/340. Every
  limitation and failed run stands (W1b SIGABRT, final-chunk race, assembly recovery after a changed plan, 338/340 and 339/340
  runs, sidebar and launch-link issues for W4-D).
- Context discipline rules added to CLAUDE.md.
- **Built:** schema **v15** (immutable `work_requests`, `work_request_tasks`); `cw/agency.py` (fixed cue words and upstream
  map; suggest → founder ticks → one Office task each via `Office.insert_task`); *Route to specialists* on founder messages;
  *Agency* section on the overview (involved responsibilities, pending decisions, request status from Office actions);
  origin shown on Office tasks; stale "production is not built" label fixed. $0, no model call, no Resolve.
- **Tests:** `test_w4c.py` 12, `test_w4c_browser.py` 1. Full regression **353/353** run 2 (`evidence/w4c/test_run_2.txt`);
  run 1 349/353 kept (v15 contract changes and the W7 sweep's `requests` mapping; disclosed test changes, none weakened).
- **Deviation:** criteria said 422 for validation refusals; the app returns 400 for all of them (disclosed, not re-worded).
- **Limitations:** literal cue words (no synonyms or negation); routing from workspace conversations only via the overview
  form; roles vs responsibilities (A-G6) unchanged; Q1 unpassed.
- Superseded by W4-C.1 for the 422 deviation and dependency wiring.

## Previous: W4-B staged live verification and final regression (sessions 37–38; accepted session 39)
- Review of `ae7f005`: S1–S10 accepted (fixture scope). Open limitations kept: W1b SIGABRT, final-chunk race, assembly
  recovery after a changed plan.
- Approvals A, B, C given separately. Exp 011 run `run-20261209-130715`: AR1–AR7 pass, one attempt each, on Resolve 21.0.3.7
  with installed bridge v2.3.1 unchanged: new project `CW-W3B-w4b-a6f353` (naming deviation disclosed), `assembly-1` beside
  `main` (unchanged), one GUI edit read back, one 1920×1080 render verified once and compliant, founder review/acceptance,
  one download with sha256 equal and start + completion recorded; CW-verified and founder-observed preservation (16 projects).
- Observed: Chrome used up a launch link early; in-pane sidebar hides *Production*. Details `docs/W4B_ACCEPTANCE.md`.
- Regression after the run: 338/340 and 339/340 (browser-harness timeouts, code unchanged since 340/340); kept.
- **Session 38 final regression:** timeouts investigated (W1c video-seek wait + its cascade; W1a headless Chrome exit) — root
  cause not established; with Resolve closed by the founder, **340/340 in one run** without any change
  (`evidence/w4b_final/`); no test process left. Sidebar cut-off and early-consumed launch links recorded for W4-D.
- **Founder action:** independent review. Q1 unpassed. Do not begin W4-C or W4-D.

## Previous: W4-B corrective closeout (S1–S10 pass on fixtures; amended live plan written; stop for review)
Independent review of `6404b1c`; criteria S1–S10 and reproduction tests committed first `39977b2` (12/13 failed before the fix).
- **Built:** landscape/vertical as separate optional deliverables (schema **v14**, v13 records preserved); resolution, aspect and
  duration (±0.5 s) compliance vs founder exception; framing as founder declaration only; delivery started/completed/interrupted
  (no receipt claim); one verified handle hashed once and streamed; hashing outside the write lock; assembly digest re-checked
  under the bridge lock, replay recovery. Details `docs/W4B_ACCEPTANCE.md` "Corrective closeout".
- **Tests:** `test_w4b_closeout.py` 13; full regression **340/340** run 3 (`evidence/w4b_closeout/test_run_3.txt`); runs 1–2
  kept (W1d contract change; one unexplained W1b SIGABRT on shutdown, not reproduced).
- **Founder action:** independent review; then the three separate approvals of the amended live plan (fixture copy, live
  mutations, one landscape render). Q1 unpassed. Do not begin W2-C, W4-C or W4-D.

## Previous: W4-B End-to-end production (P1–P13 pass on fixtures; P14 plan written)
Baseline `2421840`; audit B1–B8 and criteria P1–P14 committed before build `3cb9782` (`docs/W4B_ACCEPTANCE.md`).
- **Built:** schema **v13** (footage links, assemblies, output decisions, active project); `cw/production.py`; `#/production`.
  Shots ↔ founder-declared footage, coverage and gaps, digest-bound assembly into a new Resolve timeline via `build_timeline`,
  and per render: intended deliverable, review, stale review, rejection, acceptance with supersession, local download with a
  sha256 re-check. Overview/state of play disclose truncation; the active project survives a reload. $0, no model call.
- **Tests:** `test_w4b.py` 10, `test_w4b_browser.py` 1; full regression **327/327** (`evidence/w4b/test_run_2.txt`); run 1
  323/327 kept (four disclosed contract changes).
- **Limitations:** one `final_export` per project; a second `build_timeline` beside a selected timeline is not live-verified;
  no real footage; Q1 unpassed.
- **Founder action:** independent review; then approve or decline the bounded real verification plan (R1–R7). Decide whether
  landscape and vertical should be separate intended deliverables. Do not begin W2-C, W4-C or W4-D.
- **W4-A accepted** (founder, session 35) for its fixture-verified scope; its disclosed limitations stand.

## Previous milestone: W4-A Unified creative workspace (accepted for its fixture-verified scope, founder session 35)
- U1–U10 pass on fixtures; regression 316/316 (`evidence/w4a/test_run_1.txt`); details `docs/W4A_ACCEPTANCE.md`.

## Previous milestone: W3-C Targeted editing assistance (accepted for its verified engineering scope, founder session 34)
**Session 33 live run** (founder-approved; Resolve 21.0.3.7; installed bridge v2.3.1 unchanged; details `docs/W3C_ACCEPTANCE.md`
"Live verification"; evidence `experiments/010-edit-assist-live/out/run-20261209-001405/`).
- LC1–LC9 pass first attempt; preservation hash check passes (only the new `CW-W3B-w3c` project and its records added).
- Disclosed: creating the project saved the open W3-B project unchanged (bridge behaviour); Resolve's project list was not
  read (no read-only op). Resource observations recorded; six orphaned CW test servers from 6–7 Dec found, not stopped.
- Permanent rule added to CLAUDE.md: resource and energy discipline.
- Tests: `test_w3c_live_checks.py` 5; full regression **309/309** in one run (`evidence/w3c_live/test_run_1.txt`).
- **Founder action:** independent review. Optionally stop the six orphaned test servers (PIDs in the acceptance doc).
  Do not begin W2-C or W4.

**Session 32 corrective closeout** (independent review of `4235090`; criteria unchanged; details: `docs/W3C_ACCEPTANCE.md`
"Corrective closeout"; evidence `evidence/w3c_closeout/`).
- R1–R6 reproduced before the fix by `tests/test_w3c_closeout.py` (19 tests; 17 fail on the baseline, 2 positive controls).
- Fixed: the lock bypass in `revert_placement` and every direct/resend path (locks re-checked under the bridge lock); rejection
  fingerprints revalidated at execution; authority checks moved inside the bridge lock (`mutation_guard` for lock, reject and
  acknowledge); active vs interrupted execution distinguished (startup `recover()`); ripple/replacement verification compares
  the whole expected state; an unacknowledged `verification_failed` blocks further approvals and executions. Schema **v12**
  (`acknowledged_at`).
- Full regression **304/304** run 2 (`evidence/w3c_closeout/test_run_2.txt`); run 1 OK kept (made before the last test tightening).
- **Founder action:** independent review, then approve or decline the live plan (reviewed LC1–LC9). Do not begin W2-C or W4.

Baseline `5e33859`. Criteria C1–C16 committed before build `5ec29c7` (`docs/W3C_ACCEPTANCE.md`, results and live plan there).
- **Built:** `cw/edit_assist.py` + schema **v11** (locks, assistance requests, proposals, rejected ops); `cw/web/assist.js`
  (studio panel; conversation request form); inspector lock control; one executable op per proposal through W3-B's
  `Editing.execute`; fresh Resolve read before request, approval and execution; post-execution verification. No model call,
  no bridge change, no dependency, $0.
- **Tests:** `test_w3c.py` 15, `test_w3c_browser.py` 1 (FAKE Resolve). Full regression **285/285** run 2; run 1 284/285 kept
  (W1c harness recv race, fixed).
- **Not done:** live LC1–LC9; creative-quality assessment (Q1 unpassed).
- **Founder action:** independent review; then approve or decline the live plan (fixture copy, live mutations in one new
  `CW-W3B-` project, one GUI edit). Do not begin W2-C or W4.

## Previous milestone: W3-B Integrated Editing Studio (accepted for its verified engineering scope, founder session 31)
**Founder decision (session 31):** accepted for its verified engineering scope. L9 is satisfied by its disabled-still fallback.
L9b_identity stays failed 2/2 (not relabelled); `STILL_EXPORT_LIVE_VERIFIED` stays `False`; Resolve's viewer and labelled
source-media frames remain the previews; no further still investigation now. Inset ratio corrected to ≈ 1.14×
(`docs/W3B_ACCEPTANCE.md`). All earlier evidence and limitations stand.
**Session 30 live run** (founder-approved; Resolve 21.0.3.7; synthetic fixtures; details `docs/W3B_ACCEPTANCE.md`
"Live verification"; evidence `experiments/009-editing-studio/out/run-20261208-033900/`, run 1 `run-20261208-024445` kept).
- **Pass:** L1a/b, L2a/b, L3, L4 (including reciprocal A/V link identities), L5a–d, L6, L7a/b, L8a/b/c (watchdog 16.2 s), L9a,
  L9b_export, L9b_founder (viewer at the expected 01:00:05:00) and L10. Failed attempts are kept: run 1 L2b; L1a, L1b, L5a, L8a, L8b attempt 1.
- **Fail:** L9b_identity, 2/2 (whole frame; founder-approved inset region with the unchanged 1.5× threshold). The expected
  frame was lowest both times but not clear of its neighbours. `STILL_EXPORT_LIVE_VERIFIED` stays `False`.
- **Corrections, each with tests:**
  - Bridge v2.3.1 allows leaving an empty `CW-W3B-Scratch`. Resolve 21 would not create "Untitled Project". All other protection is unchanged.
  - The L1a/L1b comparison had a one-sided exclusion.
  - The L5a judge: the marker copied to the linked audio is allowed, and the trim partner is tightened.
  - A zombie was counted as alive in L8a/L8b.
- **Tests:** full regression **269/269 in one run** (`evidence/w3b_live/test_run_1.txt`). `test_w3b.py` 25 tests, `test_w3b_live_checks.py` 24 tests. W3-A fixture tests on v2.3.1: 150/150 (`evidence/w3b_live/f1_w3a_tests_on_v231.json`). Earlier milestones' evidence was restored after the run.
- W1e and W1f-D flake root causes remain inferred, not demonstrated.
- **Founder decision:** whether L9 is satisfied by its fail branch ("on fail the still is disabled"), or whether the still needs
  another approach. Next task: independent review. Do not begin W3-C, W4 or W2-C.

### Session 29 (W3-B corrective closeout)
**Session 29 corrective closeout** (independent review of `ef874e0`; criteria unchanged; details: `docs/W3B_ACCEPTANCE.md`
closeout; evidence `evidence/w3b_closeout/`).
- **Browser flakes root-caused, then fixed.**
  - Harness: the stale-route DOM race (W1b, W1d:130), fixed with `wait_route` and the `main[data-nav]` stamp.
  - App: an image layout shift in the treatment references (W1d:285), fixed in `plan.js` with the frame size.
  - W1e and W1f-D were not deterministically reproduced; covered by the same fix (inferred).
  - Isolated runs: 20/20.
- **Live driver hardened.** L3, L4, L5, L7 and L9 now use explicit judges (17 wrong-outcome tests). L9 is split into
  export, frame identity and a founder verdict. L2b, L6, L8 and L10 were tightened. Dry run against the FAKE only.
- **Recovery/concurrency: 4 defects reproduced, then fixed.**
  - Stale unique ids on a revisited revision (schema **v10** `edit_uid_maps`).
  - The reconciliation gate was bypassed by a request waiting for the lock.
  - A `.part` file was left after a verification crash.
  - Unregistered outputs were left after a stop mid-publication (startup cleanup).
- **F18 passes:** 261/261 in one run (`evidence/w3b_closeout/test_run.txt`). Closeout run 1 failed 250/261 and is kept as
  evidence: the v10 table lists were missing and the gate race was still open.
- **Live L1–L10: not run.**
- **Next:** founder decision on the live run (same approvals as below). Do not begin W2-C, W3-C or W4.

**Baseline** `30c787c`; criteria F1–F18 and L1–L10 committed before build `5d3f163` (`docs/W3B_ACCEPTANCE.md`). Founder decision:
options (a) + (b). Resolve stays authoritative. Trim, move and split stay in Resolve's GUI with readback, or are an explicit,
disclosed replacement of eligible items. $0; no model call; no new dependency.
- **Built:**
  - Bridge v2.3 (`experiments/009-editing-studio/cw_bridge.py`; own root `~/Movies/CW-W3B`, watchdog, instance, `list_timelines`, `export_still` unverified; not installed).
  - `cw/editing.py`, plus schema v9: bindings, immutable snapshots, ops, deliverables and events.
  - The *Editing studio* page (`cw/web/studio.js`): registration, connection status, media library, multi-track timeline, inspector, playhead and zoom, ripple confirmation, replacement disclosure and approval, stale and external-change banners, reconciliation lock, verified renders and deliverables, Office task link, and *stop bridge*.
- **Tests:** W3-B fixture tests pass (19 + browser 1; FAKE Resolve), and W3-A's 150/150 pass on v2.3.
  - Full regression (239 tests): **not passed in one run** across 4 runs. Only browser click-through tests failed: W1b (also fails on the unmodified baseline), W1e and W1d (not proven pre-existing; a W3-B regression is not ruled out) and W1f-D. All failed runs are kept in `evidence/w3b/`.
  - Found and fixed: the studio CSS broke the brand and office layouts (classes renamed); there is no polling (A10 guard kept).
- **Founder action:** approve the live run (`experiments/009-editing-studio/README.md`): install `cw_bridge_w3b.py` as a new
  file, copy 3 synthetic fixtures, live mutations and renders in `CW-W3B-` projects, one GUI edit, one restart, one quit and relaunch.
- **Q1 remains unpassed.** Next task: independent review of W3-B, then the founder-approved live run. Do not begin W2-C, W3-C or W4.

## Previous milestone: W3-A editing engine integration and feasibility (accepted; founder chose (a) + (b))
**Baseline** `1a01715`; criteria A1–A3, F1–F11, L1–L9 committed before build `163cf48` (`docs/W3A_ACCEPTANCE.md`). Founder
amendment: W2-B accepted for its tested supervised scope; W2-C deferred (Q1 unpassed). $0; no model call, dependency or schema change.
- **Audit:** Resolve 21.0.3 (App Store free build). v2 is installed in both Scripts folders (live-verified, exp 004). v2.1 was
  never installed (fake only). The documented API has **no native trim, move or split** (no item start/end/offset setter, no
  blade). Exp 004 evidence: `AppendToTimeline` returns one item when it places V1+A1.
- **Built (`experiments/008-editing-engine/`; installed as `cw_bridge_w3a.py` by approval):** bridge v2.2.1 = v2.1 + all-track readback (links, gaps, item
  state), `add_track`, `place_clip`, `remove_items`, explicit-only `trim/move/split_item` by item replacement (refuses unsafe
  items, discloses unprotected attributes), playhead, pre-mutation snapshots, `readback.diff`; live driver `run_live.py`.
- **Tests:** fixture 119/119 + v2.1 30/30 on v2.2 + v2.1 30/30 unchanged (fake Resolve, logic only); mutation-checked
  (`evidence/w3a/`). Full regression **219/219** (`evidence/w3a/test_run.txt`; an earlier run failed 5 W1b/W1c browser tests on a timing flake, kept). **Live L1–L9: pass** on attempt 4 (`out/run-20261207-193901/`; attempts 1–3 and L9's first try failed, kept). Live findings: no native trim/move/split, so replacement works only for eligible items and changes identity; ripple delete shifts every track; `SetProperty` returns False on equal values (fixed in v2.2.1); bridge processes outlive a Resolve quit.

## Previous milestone: W2-B specialist coordination and production handoffs (independently accepted for its tested scope, session 27)
**Baseline** `c10dd13`; criteria B1–B19 committed before build `08f9af2` (`docs/W2B_ACCEPTANCE.md`). 217/217. Residual
limitations recorded for later work in `docs/W3A_ACCEPTANCE.md` (upstream drift, conversation–task link, db/file warnings).

## Previous milestone: W2-A Production Office foundations (accepted for its tested engineering scope)
**Baseline** `312fc36`; criteria committed before build `b376220` (`docs/W2A_ACCEPTANCE.md`). Bounded founder amendment:
deterministic infrastructure only; autonomous AI execution stays unauthorised; $0; no model call.
- **Runtime position recorded** (`RUNTIME_CONTRACT.md` §12): W1f-E concluded; Groq low-reasoning stays experimental
  (fictional data); manual bridge for quality-critical help; Gemini fictional-only. Accepted engineering capabilities ≠
  accepted creative intelligence: Q1 has not passed.
- **Built:** schema v8 (delegations + revisions, office tasks + events; additive). `cw/office.py`: delegation records,
  delegation-narrowed proposal requests (bridge and conversation), production tasks (dependencies, inputs, handoffs, founder
  review), deterministic state of play, ≤ 2 KiB state section in project conversations. `cw/web/office.js`: Production
  office page, partner state panel, delegation choice in Creative request, suggested-date decision in the plan.
- **SR date defect fixed:** an AI date not in the request or brief becomes `suggested_date`, never `date`, until the
  founder approves it. Eval harness gained check A12; historical runs and Q1 records untouched.
- **Tests:** 198/198 full regression (`evidence/w2a/test_run.txt`); A1–A15 pass (`docs/W2A_ACCEPTANCE.md` Results, with
  disclosed earlier-test changes). Fixed during the run: the state panel swallowed stale-navigation and could repaint a newer page.
- **Limitations:** no scope editor for delegations in the page (API only); roles run nothing; office tasks are coordination
  records, not the plan's shoot schedule; builder-verified only.
- **Review closeout (session 25, baseline `4626e3b`, criteria R1–R6 committed first `40555eb`):** all four findings reproduced
  before correction (`evidence/w2a/closeout_reproduction_before_fix.txt`). Fixed: effective delegation precedence (project
  record overrides workspace; enforced at preparation, import, accept, both paths); handoff bound to deliverable revisions
  (plan, direction) with explicit refreshed handoff; cycle check over dependencies and task inputs; missing inputs block
  handoff/approve/complete. 207/207 (`evidence/w2a/closeout_test_run.txt`). Details: `docs/W2A_ACCEPTANCE.md` closeout.
- **W2-B follow-ups (not built):** delegation revision UI; narrow-scope editor; refreshed-handoff click-through test.
- **Q1 remains unpassed.**
- **Next task:** founder/independent review of the closeout. Do not begin W2-B, W2-C, W3 or W4.

## Previous milestone: W1f-E comparison closed (founder runtime decision received in session 23)
- Scores committed before the reveal (`f768de0`), and the seal verified. A = Flash-Lite (fails Q1 on S1 and V5);
  B = Groq control (fails Q1 on V5).
- Evidence: `evidence/compare/w1f_e/unblinded/`, with a builder per-claim inventory that is not certified.
- Results: `docs/W1F_E_ACCEPTANCE.md`, blind scores and unblinding. The §11.4 rule, applied unchanged, adopts no free runtime,
  and Groq stays the default.
- Open gap: the SR date check misses rule 7's "only when implied".
- **Founder decision (session 23): §11.3 (b) the manual bridge** for quality-critical requests; Groq for routine ones; no
  spend (`docs/RUNTIME_CONTRACT.md` §11.4).
- **Founder action:** decide the next roadmap step. Do not begin W2.

## Previous milestone: W1f-E blind comparison ready (independent blind scores received in session 23)
Flash-Lite controlled run complete (24 requests, all authority/app checks pass, $0); blind A/B export.

## Previous milestone: W1f-E Part 4 diagnostics done (Flash-Lite run approved in session 22)
Live diagnostic (authorised, 4 requests, $0): 3.8 Flash unavailable (120 s timeout on a 16-token request); 3.5 Flash-Lite
operational (G1–G3 pass, ≤ 2.3 s). Not quality evidence. Next: founder approves one `challenger-lite` run
(`docs/RUNTIME_CONTRACT.md` §11.7). Do not begin W2.

## Previous milestone: W1f-E Part 4 bounded Gemini diagnostics (prepared, then authorised in session 22)
**Baseline** `e86f553`; criteria `2e497e7`. Independent review: Groq control completed; no candidate newly accepted; no third
full Gemini run. Built: evaluation-only `timeout_s` (≤ 120 s, fictional configs only; app default 60 s unchanged) and
`tests/diag_gemini.py` (≤ 3 requests per model for 3.8 Flash and 3.5 Flash-Lite, stop rules, budget, isolation). Stub tests
only; no live call. Plan and approval line: `docs/RUNTIME_CONTRACT.md` §11.7. Do not begin W2.

## Previous milestone: W1f-E live comparison (independent review received in session 22)
Founder authorised the control run and challenger day 1 (session 21). Log: `docs/W1F_E_ACCEPTANCE.md` → Live comparison log.
- **Control (Groq):** complete, 24 requests, 88/89 checks, no 429.
- **Challenger (Gemini 3.8 Flash free):** run 1 lost to a harness client timeout (fixed, `c0c0fc5`); run 2 (the last the
  rules allow) got 7/7 provider failures (5 × 60 s timeout, 2 × 503) and stopped on the token budget. No evaluable output,
  no blind export, Q1 not scorable.
- **Next task:** founder chooses (a) a third challenger run, (b) plus an eval-only longer timeout, or (c) close with Groq.
  Do not begin W2.

## Previous milestone: W1f-E Part 3 quota-aware comparison (built; live runs authorised in session 21)
**Baseline** `7129149`; criteria `838fd3e`; results `docs/W1F_E_ACCEPTANCE.md` Part 3. Founder setup done; Gemini 3.8 Flash
free quota 5 RPM / 250K TPM / 20 RPD (dashboard), below the ≤ 26-request run. RPD resets at midnight Pacific (official).
- **Built:** journaled checkpoint/resume in `tests/eval_compare.py`: persistent fictional eval state, per-Pacific-day
  counts written before sending, pause before RPD − 2 − external usage, guarded `resume`, divergence and in-flight refusals.
- **Tests:** 172/172. Fixture runs paused 3 and 8 times equal the uninterrupted run exactly.
- **No live call made.** Procedure: `docs/RUNTIME_CONTRACT.md` §11.6 (challenger spans two Pacific days).
- **Next task:** independent review; founder authorises the control run and challenger day 1, then the resume after
  verifying quota. Do not begin W2.

## Previous milestone: W1f-E A1 correction and comparative runtime preparation (founder setup completed in session 21)
**Baseline** `2ae80ad`; criteria `0f259bc`; results `docs/W1F_E_ACCEPTANCE.md`. Founder: Singapore; Groq control; Gemini
3.8 Flash unpaid challenger; OpenRouter deferred; A1 approved; $0.
- **A1 fixed:** per-clause field attribution; ambiguity refuses (409) instead of widening; both paths tested.
- **Comparison harness:** `tests/eval_compare.py` (identical config check, 60K-token / 26-request run caps, ledger,
  402/billing stops, blind export with sealed key, real-data-dir isolation). Adapter: 402, list error bodies, `total_tokens`.
- **Tests:** 165/165 (`evidence/w1f_e/test_run.txt`). Fixture dry run of the comparison (NOT AI) passes.
- **No live call made.** Gemini setup steps: `docs/RUNTIME_CONTRACT.md` §11.5.
- **Next task:** founder completes §11.5 steps 1–8 and authorises the runs; then control + challenger runs, blind export,
  independent scores. Do not begin W2.

## Previous milestone: runtime selection review (founder decided in session 20)
**Baseline** `cb28db1`. Documentation and diagnostic tests only; no runtime, config, account or inference change.
- **Independent W1f-D scores recorded:** architecture accepted for its tested scope; **Q1 fails on S1 (3.0) and V5 (3.0)**.
  Stop rule applies: no further prompt rewriting. `docs/W1F_D_ACCEPTANCE.md` → Independent review; run `scores.md`.
- **Runtime research** (official pages, 2026-12-07; nothing tested): `docs/RUNTIME_CONTRACT.md` §11. Recommendation:
  Groq gpt-oss-120b as control, Gemini unpaid Flash as challenger (fictional data only forever; EEA/CH/UK founder
  location would exclude it), optional OpenRouter `:free` with no-training routing. Excluded: Cerebras (needs payment
  method), Mistral (no free API), GitHub Models (retired 2026-07-30), local (memory). Groq Free-plan limit table is now
  ambiguous on the official page. Comparative plan with fixed criteria, blind scoring and limits (≤ 26 requests and
  60K tokens per candidate run; ≤ 156 requests and 300K tokens total; $0) is in §11.4.
- **Authority finding A1 confirmed:** different fields for different items become a cross product in the proposed
  scope, and a confirmed cross-product scope lets an unrequested field change through. Diagnostic tests
  `tests/test_w1f_d_findings.py` (reproduction + 2 expected failures). Proposed per-clause correction documented, not
  built (changes the N1 contract; founder approval needed).
- **CLAUDE.md:** Communication section replaced by the founder's permanent rules (session 19).
- **Tests:** 149 run, 147 passed + 2 expected failures (the A1 correction, not built), 0 failures, one full run
  (`evidence/w1f_d/test_run_session19.txt`). Suite-regenerated evidence files were restored from git.
- **Next task:** founder chooses candidates (or none) and approves A1's correction; then a bounded evaluation milestone
  with the §11.4 harness additions. Do not begin W2.

## Previous milestone: W1f-D adaptive creative interaction and narrow-scope authority (independent review received: Q1 fails)
**Baseline** `16c0d42`. The independent medium-reasoning scores are recorded: Q1 fails, so medium is not adopted and
reasoning stays low (`docs/W1F_C_ACCEPTANCE.md`). The criteria were fixed before code (`d947f03`). Results:
`docs/W1F_D_ACCEPTANCE.md`.
- **Built:**
  - A deterministic per-message interaction reading (`cw/interaction.py`) with no extra model call. It sends shared
    core rules plus one behaviour block: explore, collaborate, execute, revise, advise, or general (core rules only).
    The reading is recorded per reply and shown in the UI. No user level, mode or schema change.
  - A narrow-scope gate on the backend, for both the conversation and the manual bridge. A narrow-reading request needs
    a confirmed scope or an acknowledged whole-task confirmation; otherwise the server returns 409 and sends nothing.
    A widening is recorded in the immutable request and warned on the proposal review.
  - A wider narrow reader: 10/10 original and 8/8 unseen phrasings detected.
- **Tests:** 144/144. Three W1f-C tests were adapted to the gate (disclosed).
- **Live:** one run. 24 requests, 43K tokens, no 429. 88/89 checks pass; the one failure is a recorded SA2 "?" count
  inside the plan text. 16/16 live readings matched the expected reading, and every authority check passed.
  Builder reading: the explore and collaborate replies now discover a direction with the user instead of handing over
  roadmaps. SB still states a platform limit.
- **Next task:** independent Q1 scores of `evidence/w1f_d/eval/20261206T153258Z-live/`. If Q1 fails: no more prompt
  rewriting; the founder makes a runtime-selection decision. Do not begin W2.

## Previous milestone: W1f-C final runtime quality evaluation (independent review received: Q1 fails, low retained)
**Baseline** `0ead7e2`. Independent review: engineering conditionally accepted; **Q1 still fails** (U1 3.33, U3 3.0).
Scores, criteria (fixed before the run), results and the scope-UX finding: `docs/W1F_C_ACCEPTANCE.md` (last 3 sections).
- **Communication rules** added to CLAUDE.md (founder, session 17).
- **reasoning medium** (eval config only, founder approved): 18/22 requests, no 429, all authority checks pass, 0
  truncation, +45 % completion tokens, median latency 1.99 s vs 1.47 s. Fixes U2/emoji/arithmetic slips, not U1/U3;
  SA/SA2 got longer. Builder recommends keeping low; Q1 needs independent scores of
  `evidence/w1f_c/eval/20261206T145408Z-live-reasoning-medium/`.
- **Narrow-scope bypass:** 6 of 10 explicitly narrow phrasings skip the scope preview and go task-wide silently;
  proposed correction documented (built in W1f-D).
- **Tests:** 132/132. Instrumentation only: `finish_reason`/`reasoning_tokens` recorded in usage; eval `--tag`.
- **Next task:** independent review and Q1 scores; founder decides on the scope-UX correction and the unsure-user
  interaction design. Do not begin W2.

## Previous milestone: W1f-C — Creative Partner quality and authority refinement (independent review received)
**Baseline** `12f455f`. W1f-B was partially accepted: independent scores give Q1 a fail (SA 2.67), and G8 was mixed.
Those scores are recorded in `docs/W1F_C_ACCEPTANCE.md`. The criteria were committed before code (`a91856b`).
- **Built:**
  - Collaborative discussion rules (≤ 2.4 KB). They tell the model truthfully what it can see and include today's
    date.
  - Version-2 packages: an AUTHORITY section (task sections, locked items with positions, locked treatment fields,
    confirmed scope) and today's date. Version-1 packages still verify.
  - A confirmed **narrow scope** enforced at import and accept, plus a deterministic scope preview that the panel
    asks the user to confirm.
  - Every violation is listed. Past AI dates are refused, and unsupported ones are flagged.
  - Proposal history is summarised. A request is never sent above the budget; a sized `failed` message is stored
    instead.
  - Opt-in eval payload log (`CW_EVAL_PAYLOAD_LOG`).
  - Safe Markdown in the partner panel (DOM only, no dependency).
- **Tests:** 132/132 (attempt 1 found a real 400-vs-404 scope defect, fixed and kept). The `test_w1f_b` stub budget
  went from 4 to 8 KiB (disclosed).
- **Live** (same Groq model and config; one run; 18 requests; 28.9K prompt + 7.8K completion tokens; Free plan, no
  429, $0 expected): all G and C checks pass.
  - Locked scenes were left alone in SB-L, and the U4 scope was honoured.
  - The identical rejected replay was refused live.
  - Outbound isolation was verified on the real bodies sent.
  - Five recorded question-count checks fail; the counter over-counts rhetorical "?".
- **Q1 not decided.** Builder (non-independent) reading: SA 3.67, U1 3.33, U3 3.0. Remaining weaknesses: U1 still
  homework-like, U3 not collaborative, emoji, one invented service.
- **Next task:** independent ChatGPT review and Q1 scores of `evidence/w1f_c/eval/20261206T110043Z-live/`. A
  candidate lever needs founder approval: `reasoning_effort: medium`. Do not begin W2.

## Previous milestone: W1f-B — real adaptive conversational Creative Partner (live-evaluated; STOP for review)
**Live results (founder confirmed the Groq setup):** a real in-app reply works (G5). G1–G7 and G9–G11 pass. G8
passed in 1 of 2 complete runs (in the other, the model widened the task and the app refused it). Q1 needs
founder or independent scores; the builder's non-independent reading fails SA (beginner guidance). A real defect
was fixed: Groq's edge blocks Python's default User-Agent (403/1010). Every failed attempt is kept. In total: 33
live requests, about 55.5K prompt + 22.5K completion tokens, Free plan, $0 expected. Full table:
`docs/W1F_B_ACCEPTANCE.md` → Results. **Next task:** independent ChatGPT review and founder Q1 scores. Then
candidates are raw-Markdown rendering in the panel, stronger lock wording in the package, and beginner-guidance
prompting. Do not begin W2.

Earlier session-15 notes (before the live run):
Session 15 merged the two previous chats. The roadmap is authoritative in `docs/WORKSPACE_PROPOSAL.md` §7:
W1a–d, W1.5, W1e, **W1f-A** (authority and flexible workflow), **W1f-B** (real conversation), W2 production
office, W3 editing studio over Resolve, W4 ecosystem. Do not begin W2.
- **Verified state:** HEAD `6ecd225` = origin/main, clean tree. The W1f claims hold: commits `eef46d7` and
  `6ecd225`, 108 tests. This session has 116/116 in one full run (`evidence/w1f_b/test_run.txt`). The first run
  was 115/116, a disclosed-limits contract change, kept as `test_run_attempt1_failed.txt`.
- **Vision gaps (session 13), from source and tests:** task scope, rejected-op memory and item locks were
  resolved in W1f. The numbered flow strip is fixed now (an unnumbered status list). Details are in
  `VIDEO_REQUIREMENTS.md` under "Session 15 reconciliation", with the full vision list and the **Resolve
  architecture decision** (option a: Resolve stays authoritative; a later CW editing surface writes through
  the verified layer).
- **Runtime:** the founder chose Groq Free + ZDR. Official pages were checked (`RUNTIME_CONTRACT.md` §10): model
  `openai/gpt-oss-120b`, free 30 RPM / 1K RPD / 8K TPM, 429 rather than charges. The Llama models are past
  their deprecation dates. The Services Agreement and training use were not verified, which is why data is
  fictional only.
- **Built:** keychain key source, `max_output_tokens`, `reasoning_effort` and `max_context_kib` config, and
  specific failure messages with key masking (`cw/runtime.py`). Also `tests/test_w1f_b.py` (8 stub tests, not
  AI) and the live eval harness `tests/eval_w1f_b.py`. Criteria are fixed before any live call in
  `docs/W1F_B_ACCEPTANCE.md` (G1–G11, Q1 creative quality scored by the founder or independent reviewer).
- **(Resolved later in session 15)** BLOCKED (founder action): follow `RUNTIME_CONTRACT.md` §10 steps 1–5 (own key, ZDR on, no payment method,
  key in the keychain, eval config outside the real data dir), then confirm in chat. **No external inference
  has been run.** G5–G11 and Q1 are open.
- **Next task:** after the confirmation, run `python3 tests/eval_w1f_b.py --runtime-json
  ~/.config/content-warrior/groq-eval.json` and capture the G5 in-app screenshot (fictional data dir). Record the
  results in `W1F_B_ACCEPTANCE.md` with any failures kept, get Q1 scores from the founder or reviewer, then stop
  for the independent ChatGPT review.

## Previous milestone: W1f(-A) — adaptive conversational Creative Partner (built; session 14)
**Run:** `python3 -m cw`. The DB migrates to schema v7 on first start (one-way; back up `~/Movies/CW-WORKSPACE`
first if you want to return to W1.5). W1.5 was conditionally accepted (founder); W1e's bridge is the fallback.

- **Docs first:** the founder's W1f brief is stored as `docs/SPECIFICATION.md` → V10.3 (supersedes V10.2 §14);
  requirements CP1–CP10 in `docs/VIDEO_REQUIREMENTS.md`; conversation contract §0b and runtime gate §9 in
  `docs/RUNTIME_CONTRACT.md`; W1f added to the roadmap (`docs/WORKSPACE_PROPOSAL.md` §7); CLAUDE.md reference.
  Criteria committed before code: `docs/W1F_ACCEPTANCE.md` (`eef46d7`).
- **Runtime gate: BLOCKED on the founder.** Checked official pages (2026-12-06): Gemini unpaid quota allows
  human review of inputs/outputs; Groq free tier returns 429 not charges and offers ZDR; GitHub Models has no
  retention schedule found; installed local model blocked by the swap rule (2.8 of 4 GB used). No inference of
  any kind was run. **Founder decision:** pick option 1–4 in `RUNTIME_CONTRACT.md` §9 (or none) and write
  `runtime.json`; then F8 (one real in-app reply) can be run.
- **Built:** `cw/runtime.py` (gated OpenAI-compatible adapter + test fixture), `cw/conversations.py`
  (workspace/project conversations, discuss vs propose, scoped context ≤ 32 KiB / 20 messages, daily cap),
  schema v7 (conversations, messages, rejected_ops, ai_requests mode `integrated`), authority checks in
  `cw/proposals.py` (task scope, locks, rejected-op memory, per-op reject, op summary and summary-number
  warning), `locked` on plan items/fields, conversation panel (`cw/web/partner.js`), lock controls on the
  plan page, sidebar runtime status.
- **Reliability:** R1 deep link into another workspace now asks first; R2 op summary vs model summary; R3
  conversations need no project or plan; R4 granular authority; **R5 (found)** plans no longer require an
  approved direction (it was a hidden mandatory stage). Two real defects found by tests: v7 migration FK
  failure and conversation ids rejected by the id pattern; one UI defect (literal "null").
- **Tests:** 108/108 in one full run (`evidence/w1f/test_run.txt`); first run 105/108 kept; attempts in
  `evidence/w1f/test_attempts.md`. 7 contract changes to earlier tests, each marked. 5 screenshots in
  `evidence/w1f/screenshots/`. Idle RSS 34 MB, 0.0 % idle CPU.
- **State:** executed and technically validated by the builder with a TEST FIXTURE. **No genuine AI
  response** has been received (F8 blocked). Not independently reviewed, not founder-accepted.
- **Limitations:** one run, not three. Rejected-op memory is exact-match. The conversation does not choose
  tasks itself; the user picks discuss/propose. The integrated package text still begins "MANUAL AI BRIDGE"
  (kept so stored packages stay reproducible). After an inline accept, other panels refresh only on reload.
  No delegation records, inline editors (CP8) or memory. Context includes the brand record and latest brief
  only (no references or plan in `discuss`). Single-user isolation, not security between people.
- **Next task:** founder runtime decision (§9) → run F8 with fictional data → then the remaining W2 items
  (delegation records, state of play) or CP8 inline editors, as the founder decides.

## Previous milestone: W1.5 — independent creative workspaces (conditionally accepted, session 14)
**Run:** `python3 -m cw` → open the printed single-use link. The DB migrates to schema v6 on first start.
Existing brands become workspaces. See `README.md` → Workspaces.

**Session 13: product vision amendment v10.2 (docs only, no code).** Content Warrior is an adaptive,
user-controlled AI creative agency. Adaptive creative delegation and user control are fundamental
architectural requirements.
- Stored verbatim as `docs/SPECIFICATION.md` → V10.2.
- Distilled as requirements D1–D8 in `docs/VIDEO_REQUIREMENTS.md`, with an honest status and the
  reconciliations: the fixed pipeline becomes one path; P7 is optional.
- Open tension: D7 direct editing vs the Resolve source-of-truth contract (founder decision before W4).
- `docs/RUNTIME_CONTRACT.md` §0a: creative authority enforced by validation.
- Proposed W2–W4 roadmap: `docs/WORKSPACE_PROPOSAL.md` §7.
- Gaps found in what is built: the W1e task select does not restrict ops; rejected proposals are not
  remembered; there are no item-level locks in drafts; the flow strip reads as a sequence.
- Scope unchanged: W1.5 only. No multi-user, runtime, autonomous production or editing studio.

**W1.5 (session 12).** Founder clarification: one user, many independent workspaces; multi-user accounts
superseded and deferred. Criteria committed before code (`docs/W1_5_ACCEPTANCE.md`, `aa043f3`). Baseline:
HEAD `3facdcf` (W1e). The prompt named `af17192` (W1d), but W1e is built on it and was kept.
- **Architecture:** a workspace is an existing brand record. Every creative table was already
  brand-scoped, so schema v6 adds only `ws_color`, `ws_icon`, `ui_state` and `workspace_ui`. No
  duplicate database, and no data is moved.
- **Backend:**
  - `_scope` checks the project's workspace before reading any body. The route sweep found 5
    validation-before-scope orderings; all are fixed.
  - Removed the cross-workspace `GET /api/projects`. Storage detail is shown per workspace.
  - `GET/PUT /api/workspace-state` (active, previous, last route per workspace). A route naming another
    workspace is refused.
  - Cap of 200 workspaces (409).
- **Frontend:**
  - Dark workspace rail on every page: create, rename, colour, icon, switch, return to previous.
  - The workspace header and a top colour band show the active workspace.
  - Brand selects are replaced by a workspace chip, and every page reads the active workspace only.
  - An epoch guard discards any late response (GET or mutation) from another workspace.
  - Unsaved form, consultation and plan edits ask before switching.
  - Global founder notes moved to *Global settings*. Marketing office and editing studio are labelled
    unavailable.
- **Runtime contract §0:** every AI request is scoped to one workspace and one project or conversation.
  An independent partner means independent context, instructions and memory; shared inference is allowed.
- **Tests:** **96/96 in one full run** (`evidence/w1_5/test_run.txt`): 8 new server tests and 7 new browser
  tests. Six failed attempts are kept in `evidence/w1_5/test_attempts.md`: 2 real defects (a timer
  against the project rule, an invisible monogram option) and 1 ordering finding, all fixed.
- **Resources:** idle RSS 37 MB, idle CPU 0.5 %, switch median 165 ms, `GET /api/brands` 1.5 ms with 50
  workspaces. There are 11 screenshots in `evidence/w1_5/screenshots/`.
- **State:** executed and technically validated by the builder. Fixture-based only. Not independently
  reviewed, not founder-accepted.
- **Limitations:**
  - One full run, not three.
  - No workspace delete or archive.
  - Rail order is alphabetical.
  - A deep link into another workspace skips the unsaved prompt.
  - Single-user isolation only; this is not security between people.

**W1e (session 11): operational creative intelligence, as a manual bridge.** Criteria committed before
code (`docs/W1E_ACCEPTANCE.md`, `c6b5917`). W1d was conditionally accepted (founder).
- **Runtime decision** (`docs/RUNTIME_CONTRACT.md` §7, bounded web check of official terms):
  - Installed local models are blocked by the agreed resource rule (3.0 GB of 4 GB swap used at start).
  - Free hosted tiers (Gemini, Groq, GitHub Models) need a founder key and data-terms decision; Gemini's
    free tier allows training and human review.
  - Subscriptions have no API.
  - **Built:** a manual bridge (zero spend; founder carries the package; labelled manual everywhere).
- **Proposal runtime** (`cw/proposals.py`, `cw/web/bridge.js`, schema v5):
  - Scoped, selectable context package (one brand and project, hashed per section, no paths, filenames,
    tokens or other scopes).
  - Stored requests and every import (invalid ones included).
  - Validation: schema, ops against the draft, the full plan validator, measurement vs creative claim
    rules, stale checks on all sources at import and accept.
  - Review with before/after, dependencies, per-op text edits and selective acceptance into a new draft
    revision.
  - One-shot accept; drafts only.
  - Provenance (`ai_proposal` / `ai_proposal_edited`) through edit, export and restart; not forgeable or
    strippable by a save.
- **Partner page:** the disabled conversation box is replaced by the labelled bridge panel (runtime status,
  cost and data notes, request, package, paste, review, recent requests, import history). The plan page and
  exports label AI items.
- **Reliability:**
  - R1: all-source stale check.
  - R2: separate claim rules.
  - R3: HTML export embeds at most 32 MiB of images.
  - R4: 1 MiB bodies for plan save and proposal import/accept.
- **A4 (genuine model reply): partly met.** One round trip through the UI with fictional data. The
  reply was written by the build session's assistant (Claude Opus 5.5) from the exported package; 16/16
  ops valid and accepted (`evidence/w1e/a4/`). **A founder-run exchange is BLOCKED (founder action).**
  Observed: the reply's summary contradicted its own ops (2.5 s vs 3 s shots), and no check caught it.
- **Tests:** **82/82 in three consecutive full runs** (`evidence/w1e/test_run.txt`): 11 W1e server, 1 v4→v5
  migration, 1 W1e headless-Chrome click-through. Failed attempts in `evidence/w1e/test_attempts.md` (one real
  app defect: request/proposal ids rejected; two UI defects found in the A4 run).
- **State:** executed and technically validated by the builder. Fictional/synthetic only. Not
  independently reviewed, not founder-accepted.
- **Limitations:**
  - Not autonomous; each round trip costs founder time.
  - The declared tool is unverified.
  - The task select is guidance only (ops of any kind are allowed).
  - The factual-wording warning is a heuristic.
  - Number checks do not verify meaning.
  - No `move` op.
  - Edits at review are text-only.

**W1d (session 10): creative production planning.** Criteria committed before code
(`docs/W1D_ACCEPTANCE.md`, `0859fab`). W1c was conditionally accepted (founder). This is the last
planned manual-workflow foundation milestone.
- **Review findings (all three confirmed):**
  - F1: evidence links now must fit their use (frame vs shot vs pacing), not just exist.
  - F2: a nested `[{}]` caused a 500; a fuzz test covers 1472 mutations.
  - F3: the preview-vs-render limit is documented in CAPABILITIES and on the page.
- **Production plan per project** (`cw/planning.py`, `cw/web/plan.js`, schema v4):
  - Deliverable selection (7; video project and final export are *planned outputs*, never
    produced).
  - One linked document: treatment, script, storyboard (reference frame, uploaded image or
    labelled placeholder), shot list, schedule.
  - Pinned brand, brief and direction versions; "potentially outdated" flags that never modify the
    plan; re-pin is required before approving an outdated draft.
  - Labelled copies of founder records (server-checked equality).
  - Draft → approved (trigger-locked) → superseded; immutable history; reopen earlier versions.
  - Pointer drag plus keyboard Move up/down; exact centisecond totals.
  - HTML (printable, no script) and JSON export.
  - Flow strip step 5 and a plan summary on the creative partner page. Nothing is generated.
- **Runtime contract** (`docs/RUNTIME_CONTRACT.md`): scoped context, proposals stored separately
  and never written into plans, deterministic checks, founder acceptance. Includes the runtime
  recommendation (§7).
- **Tests:** **69/69 in three consecutive full runs** (`evidence/w1d/test_run.txt`), including 7 W1d server tests and the whole
  workflow in headless Chrome.
  - Failed attempts are in `evidence/w1d/test_attempts.md`. One was a real harness defect: the
    undrained server stderr pipe blocked the server after ~530 requests, now fixed for every suite.
  - One W1a contract change: the Deliverables navigation item is now "Production planning",
    available.
- **Resources:** server 26 MB idle RSS, 0.4 % idle CPU; planning API 6.8 ms median; page heap
  4.7 MB. There are 13 screenshots in `evidence/w1d/screenshots/`.
- **State:** executed and technically validated by the builder. Fixture-based only. Not
  independently reviewed, not founder-accepted.
- **Limitations:**
  - Plan size is bounded by the 64 KiB request limit.
  - No board-image delete.
  - No PDF file; printing goes through the browser.
  - Select and date controls are set by script in the tests.
  - Previews are not renders (F3).

**W1c (session 9): interactive creative consultation.** Criteria committed before code
(`docs/W1C_ACCEPTANCE.md`, `e1aacf8`). W1b was conditionally accepted (founder).
- **Reliability (Part 1, R1–R7):**
  - An exclusive `flock` workspace lock is taken before any recovery. A duplicate start exits 3 and
    a busy port exits 2; neither changes anything. The lock is released even on SIGKILL.
  - Ingest validation now decodes the first and the last second. The full decode is reported
    separately.
  - The asset page shows a codec playback notice, and a notice when a frame image fails.
  - The workspace quota counts originals plus analysis outputs, at upload and at job start.
  - New Storage view, which never deletes anything.
  - Baseline defect fixed: a traceback when writing to a reset socket.
- **Consultation:**
  - Typography, colour, composition, rhythm, transitions and atmosphere, each with a live still or
    CSS preview.
  - Brand vs measured colour, with WCAG contrast and CIEDE2000 shown as rules.
  - Target vs measured pacing on one time scale.
  - Founder shot annotations.
  - Persistent directions: draft → approve (locked) → explicit supersede, with immutable history
    and optimistic concurrency. The brand is never changed automatically.
  - Promotion to the brand is a separate confirmed action.
  - Flow: brief → references → consultation → approved direction on the creative partner page.
    No AI and no suggestions.
- **Tests:** **61/61 in three consecutive full runs** (`evidence/w1c/test_run.txt`), including
  11 W1c server tests and 5 W1c headless-Chrome click-through tests (the whole workflow, pixel-diff
  visible changes, automatic evidence/rule equality).
  - Failed attempts are kept in `evidence/w1c/test_attempts.md`. They found 3 real UI defects and
    1 harness defect (CDP clip coordinates).
  - W1a contract changes are documented: consultation is now available, and `setTimeout` is
    allowed only for founder-started previews.
- **Resources:** server 34.7 MB idle RSS, 0.3 % idle CPU; consultation API 6.6 ms median; page
  heap 2.4 MB. There are 14 screenshots in `evidence/w1c/screenshots/`.
- **State:** executed and technically validated by the builder. Fixture-based only. Not
  independently reviewed, not founder-accepted, not validated on real references (none exist in
  `~/Movies/CW-REF/`).
- **Limitations:**
  - Previews are browser stills, not renders.
  - Fonts are limited to those installed on this Mac.
  - Select and range controls are set by script in the tests.
  - No asset delete; storage cleanup is not built.
  - The mid-analysis "no full-decode state yet" path is untested.

**W1b (session 8): reference video intelligence.** Criteria committed before code
(`docs/W1B_ACCEPTANCE.md`, `ff1cc8f`, plus two errata written before any result).
- **Built:** browser upload (picker + drop) per brand/project with an authorisation tick; streamed
  to disk with SHA-256, stored read-only under a server id; filename kept as metadata only.
  Validation: box structure, ffprobe via MP4/MOV demuxer + `file:` only, codec/size/duration/fps/
  frame limits, first-second decode. Exp 005 analysis promoted to `cw/analysis.py` (7 listed
  changes, exact parity test). One job at a time in its own process group: real stage progress,
  cancel, timeout, output cap, parent watchdog, restart recovery (interrupted → failed). Visual
  reference view: playback (bounded Range), timeline coloured by measured shot colour, thumbnails
  and segments that seek the real video, selected-shot evidence + full-res frame, pacing,
  colour, audio, limitations; reachable from the creative partner.
- **W1a corrections (all six findings confirmed and corrected):** project `version` (409 on
  stale), brief `base_version` (duplicate submit → 409) + disabled Save, stale-response guard
  (route token), persisted hashed sessions + `--new-link`, ≤ 32 request threads, click-through
  tests. Isolation is single-founder brand isolation, not multi-user permissions.
- **Tests:** 45/45 (`evidence/w1b/test_run.txt`): 15 W1a, 10 analysis vs exp 005 ground truth
  (18/18 cuts, 0 false; counter frames exact), 15 server (security, isolation, limits,
  interruption, cancel, SIGKILL, responsiveness), 5 headless-Chrome click-through (stdlib
  DevTools driver). Failed attempts kept in `evidence/w1b/test_attempts.md`: two were real app
  defects found and fixed (macOS `killpg` EPERM on a zombie worker made cancel record `failed`;
  re-choosing the same file after an error did nothing).
- **Resources** (`evidence/w1b/resources.json`): analysis 1.0–4.5 s per fixture, largest ffmpeg
  child ≤ 91 MB; server ≤ 41 MB RSS during jobs, 0.32 % idle CPU; API ≤ 2.1 ms during a job.
  9 screenshots in `evidence/w1b/screenshots/`.
- **State:** executed and technically validated by the builder. **Fixture-based only** (synthetic
  media, fictional brands). Not independently reviewed, not founder-accepted, not validated on
  real references.
- **Limitations:** no authorised real references exist, so real-advert accuracy is untested; exp
  005 parameters calibrated on one synthetic clip; MP4/MOV only; no asset or brand delete;
  representative frames only (≤ 300); idle CPU rose from 0.02 % to 0.32 % (queue check each
  second); the C2 stale-response test dispatches the select change by script.

**W1a (session 7):** brand knowledge, projects, versioned briefs, isolation; accepted by the
founder (session 8) as a narrow foundation, subject to the corrections above.

## Previous milestone: M0 — Feasibility and service selection
Project management decision (founder, session 4): exp 004 is accepted as **narrow infrastructure
feasibility evidence, not production readiness**. Priority has moved to **creative
intelligence**. Do not expand bridge infrastructure, generic databases or speculative
architecture. The product requirements (P1–P14) and the video requirements now live in one
authoritative file, `docs/VIDEO_REQUIREMENTS.md`. The constitution is unchanged.

## Verified state
- Exp 001 (static assets) 8/8 · exp 002 (Resolve round trip) 9/10 · exp 003 (bridge v1) 9/9 ·
  exp 004 (bridge v2, heterogeneous **synthetic** footage) 13/13. All narrow.
- **Bridge v2.1** (session 4): seven review findings checked; six confirmed and corrected, one
  (revision coverage / concurrent GUI edits) still open. Uncertain or partial mutations are now
  reported as `needs_reconciliation` and block automation until reconciled. Publication is bound
  to the bridge journal and publishes the verified copy. **30/30 fault-injection tests on the fake
  Resolve (2 failed attempts kept, one of which found a real v2.1 bug). Not re-run in live
  Resolve.**
- **Exp 005 (reference video inspection, deterministic):** run `20261205-013748` passes R1–R8,
  R10, R11 on **synthetic** fixtures: 18/18 hard cuts with 0 false, frame-exact extraction on
  CFR/VFR counters, exact pacing, colour and audio within tolerance, inspected HTML evidence
  report. Run 1 failed (an extraction bug and a fixture bug, both fixed). The exploratory
  compression test drops to 14/16 cuts with 2 false at 480p CRF 40.
- **R9 semantic probe FAILED:** the installed local model (`qwen2.5-coder:7b`) produced
  plausible-looking but wrong claims (misattributed numbers; frame indices called brightness).
  The automatic number-checker initially passed them, so it was tightened, but number-matching
  cannot catch misinterpretation.
- **Exp 006 (local vision model `qwen3-vl:4b`, downloaded with founder approval): FAILED.**
  Descriptions of synthetic frames were mostly accurate and nothing was invented, but category
  accuracy was 62.5 % (needs 80 %), 2/24 answers were truncated, and the multi-image editor brief
  never finished. This build cannot switch off "thinking", which makes it slow (~30 s per frame).
  Two attempts are kept.
- **Exp 007: CLOSED (founder, session 6) as resource-limited and incomplete.** An interrupted
  readiness check (`wait_ready.py`, 2 samples, no verdict) is documented in its README "Closure"
  and kept. No further benchmarks, restarts, downloads or paid APIs. Original record:
  (final bounded local-runtime evaluation, `qwen3-vl:4b-instruct`, founder-approved
  3.34 GB download): STOPPED by the pre-registered swap rule in 2 of 4 jobs, once after a clean
  restart. Suite A and B incomplete, so the result is FAIL (incomplete).** Primary cause: hardware and
  operating conditions. 16 GB shared with ordinary apps can't hold a 3.72 GB (4k) / 5.71 GB (16k)
  model without multi-GB swap growth; 14 min after boot, relaunched apps had already filled memory.
  The model itself was fast and valid: 28/28 JSON, 0 truncated, frames 7.4–8.3 s (006: ~30 s),
  deterministic, no hallucinations in 18 outputs; partial Suite A 12/15 categories. Capability is
  **not determined**. Unload releases model memory but not swap. No thermal warnings.
  Background: founder decision
  (session 5): one more local evaluation before recommending paid APIs. Review findings checked:
  the installed `qwen3-vl:4b` is the **thinking build** (config `qwen3-vl-thinking`; same digest as
  `4b-thinking`), so 006 failed on the tag choice, not necessarily the model family. Reloading per
  frame cost only ~1 of 15 min; thinking was ~79 % of call time. Built: a bounded session (load once
  per job, measured context, verified unload, stop rules on swap, memory, thermal and time), Suite A
  (006 unchanged, imported) and Suite B (12 synthetic creative fixtures plus a 3-shot set for a
  fictional brand, with ground truth and scorer), all pre-registered. Harness and pipeline were
  checked on the installed model (labelled dry runs, not evidence).
- **Measured resource constraint:** before the restart the Mac was oversubscribed (6.7–11.8 GB
  swap, ~25 GB compressed). After the restart it started at 293 MB swap, but relaunched apps
  (~5 GB of browser and Claude renderers, Spotify, Spotlight) had filled memory within 14 min, and
  one 6-call job raised swap to 3.9 GB. Free memory minimum during candidate jobs: 18–23 %.
- **No integrated creative intelligence.** CW itself only measures and executes deterministically. Since W1e,
  model output can enter by hand through the manual bridge: validated, labelled as AI proposals, and
  founder-accepted.

## Architecture (provisional)
Hybrid: Resolve is authoritative for the editable timeline; CW holds workflow state (registry,
journal, job records), verified snapshots and evidence records. The AI runtime is
provider-independent: evidence in → cited claims out → deterministic grounding checks → human or
independent review for interpretation. Analysis (`experiments/005-*/analyze.py`) is the first
building block of P5.

## Assumption ranking
| # | Assumption | Status |
|---|------------|--------|
| 1a | Programmatic and manual edits coexist and export | Reduced (exp 002–004, synthetic) |
| 1b | Unattended after one click per Resolve session | Reduced (exp 003–004) |
| 1c | Works on real phone/camera footage | **Untested.** No founder footage exists (`~/Movies/CW-EXP004/media/` holds only synthetic fixtures) |
| 2 | An authorised AI runtime capable of grounded creative interpretation | **Partly unblocked by hand (W1e manual bridge); integrated runtime BLOCKED.** Exp 005 R9 and 006 failed; exp 007's non-thinking 4B model is fast and valid but cannot coexist with ordinary apps in 16 GB under the agreed swap rule. Capability undetermined |
| 2b | Deterministic reference measurement is accurate on real adverts | **Untested.** Synthetic only; it degrades under compression |
| 3 | Commercial demand for brand-aware video | Untested |
| 4 | Work continues while the founder is absent | Deferred |

## Decisions taken
- 2026-12-06 (session 13): product vision amendment v10.2 is authoritative; adaptive delegation and user
  control are architectural requirements; continue only W1.5; update the roadmap (founder).
- 2026-12-06 (session 12): one user, many independent creative workspaces; multi-user accounts superseded
  and deferred; implement W1.5 only; stop after W1.5 for independent review (founder).
- 2026-12-04: one Scripts click per Resolve session; the App Store free build stays.
- 2026-12-05: exp 004 accepted as narrow feasibility; priority is creative intelligence (founder).
- 2026-12-05: one final bounded local evaluation (exp 007) before any paid API (founder).
- 2026-12-05: exp 007 attempt 1 kept as STOPPED; attempt 2 after a restart, criteria unchanged;
  a clean restart must not become an operating requirement (founder).
- 2026-12-05: exp 007 closed as resource-limited and incomplete; no more benchmarks, restarts,
  downloads or paid APIs for now; prepare (not implement) a workspace proposal (founder).
- 2026-12-05 (session 7): move to functional product development; implement W1a only, with the
  reviewer-supported local app / Python / SQLite / light frontend and the CW-WORKSPACE data
  location (founder). Stop after W1a for independent review.
- 2026-12-05 (session 8): W1a accepted as a narrow foundation subject to reliability corrections;
  implement W1b only; no benchmarks, downloads, restarts or paid APIs; stop after W1b (founder).
- 2026-12-06 (session 9): W1b conditionally accepted; implement W1c only (interactive
  consultation + reliability corrections); stop after W1c (founder).
- 2026-12-06 (session 11): W1d conditionally accepted; priority is genuine AI creative intelligence at zero
  additional spend; implement W1e (runtime decision, proposal contract, first workflow or manual bridge);
  stop after W1e (founder).
- 2026-12-06 (session 10): W1c conditionally accepted; implement W1d only (production planning,
  the final manual-workflow foundation milestone); then prioritise operational AI integration
  after review; stop after W1d (founder).

## Blockers and decisions for the founder
00. **Roadmap after W1.5 (`WORKSPACE_PROPOSAL.md` §7, proposed):** approve or change W2 (decision authority,
    deterministic, zero spend) before W3 (conversation-first partner, needs C2) and W4 (production and
    direct editing, needs footage and the D7 vs Resolve source-of-truth decision).
0. **W1e next decisions (RUNTIME_CONTRACT §8):**
   - (a) Run one real bridge exchange with your own AI chat on the fictional project (unblocks A4).
   - (b) Decide whether client brand text may go into that chat service, and with which training or
     retention setting.
   - (c) Optionally, authorise an integrated adapter: a free-tier key with fictional data only, or a
     capped paid API.
1. **AI runtime after exp 007 (blocks P1, P3, P5-semantic, P6, P7-AI, P10).** W1e built the manual bridge as
   the zero-spend path; the items below are still open for an integrated runtime. Recommendation (W1d):
   a capped hosted API, text-only first (founder records and measured values; no client media),
   behind the proposal contract in `docs/RUNTIME_CONTRACT.md`. Needs spend, cap and data-terms
   approval. Original options: first decide the
   resource criterion: what impact on ordinary apps is acceptable (exp 007's 1 GB swap-growth rule
   fired while free memory stayed ≥ 18 %). Then choose one of: `qwen3-vl:2b-instruct` (1.93 GB,
   needs download approval); more memory or a separate inference machine (spend); a capped paid API
   (spend, client-data terms). Exp 007 does **not** show a paid API is the only option. Installed:
   `qwen3-vl:4b-instruct` (3.34 GB) and the thinking `qwen3-vl:4b` (3.3 GB). Remove either?
2. **Real reference videos.** 2–3 adverts or reels you are authorised to analyse (yours, or
   public ones you are allowed to use for internal study). Put them in
   `~/Movies/CW-REF/` or name a folder. Nothing else will be read. W1b can now ingest them through
   the app; their results will be reported separately from the fixture results.
3. **Real camera footage (exp 004 rerun, HDR/VFR sync).** As before: ~5 clips in
   `~/Movies/CW-EXP004/media/` (ideally one HDR iPhone clip, one portrait, one other frame rate,
   one without audio).
4. **Demand evidence:** about 5 prospect conversations.
5. **Housekeeping (not deleted without asking):** Resolve projects `CW-EXP002-*`, `CW-EXP003-*`,
   `CW-EXP004-*`. Media and renders in `~/Movies/CW-EXP00{2,3,4}/` (~15 MB). Installed
   `cw_bridge.py` in Resolve is **v2**, so reinstall v2.1 before the next live run.

## Next highest-value task
**Stop: independent review of W1.5** (`docs/W1_5_ACCEPTANCE.md`, `cw/web/app.js` workspace section and
router, `cw/server.py` `_scope`/workspace-state/storage, `cw/store.py` v6, `tests/test_w1_5*.py`,
`evidence/w1_5/`, `docs/RUNTIME_CONTRACT.md` §0). Suggested focus:
- whether the rail and switching feel right for daily use;
- the epoch stale-response guard;
- whether workspace delete or archive is needed next.

The W1e decisions 0(a)–(c) and the roadmap decision 00 are still open. Do not start W2, W1f or integrated AI
until approved. The reviewer should also judge W1.5 against D1–D8 (no forced stage order, one record).

_Previous next task (session 11):_ Stop: independent review of W1e (still pending alongside W1.5).

_Previous next task (session 10):_ **Stop: independent review of W1d**, then the runtime decision (done in W1e).

_Previous next task (session 9):_ **Stop: independent review of W1c** (`docs/W1C_ACCEPTANCE.md`, `cw/consultation.py`,
`cw/web/consult.js`, `cw/__main__.py` lock/startup order, `cw/media.py` quota/ingest,
`cw/store.py` v3 triggers, `tests/test_w1c*.py`, `evidence/w1c/`). Suggested focus: whether the
consultation is useful to a creative professional, the lock and startup order, and the direction
lifecycle/promotion rules. Do not start W1d until review and approval. Real references
(blocker 2) remain the most useful founder input.

_Previous next task (session 8):_ **Stop: independent review of W1b** (`docs/W1B_ACCEPTANCE.md`, `cw/media.py`, `cw/analysis.py`,
`cw/server.py`, `cw/web/app.js`, `tests/test_w1b*.py`, `evidence/w1b/`). Suggested focus: upload
and media security (box check, demuxer restriction, Range handling), job lifecycle and process
cleanup, and whether the reference view is useful to a creative professional. After review, the
founder's most useful input is 2–3 authorised real references in `~/Movies/CW-REF/` for a
separate real-world evaluation (blocker 2). Do not start W1c until review and approval.

## Founder time this session
Session 13: one instruction (amendment). Docs only; no code, tests, processes, downloads or spend.
Session 12: one instruction. No downloads, installs or spend. Outbound: only the requested git push.
Processes started: only this session's test servers, analysis workers, ffmpeg and headless Chrome, all
stopped by their own PID or process group.
Session 11: one instruction. No downloads, installs or spend. Outbound: web searches of public provider
terms and the requested git push; no project data left the machine. Processes started: only this session's
test/evidence servers, analysis workers, ffmpeg and headless Chrome, all stopped by their own PID or
process group. The user's running Ollama server was only queried (`/api/tags`, `/api/ps`); no model was loaded.
Session 10: one instruction. No downloads, installs or spend; nothing left the machine except the
requested git push. Processes started: only this session's test/demo servers, analysis workers,
ffmpeg and headless Chrome, all stopped by their own PID or process group.
Session 9: one instruction. No downloads, installs or spend; nothing left the machine except the
requested git push. Processes started: only this session's test/demo servers, analysis workers,
ffmpeg and headless Chrome, all stopped by their own PID or process group.
Session 8: one instruction. No downloads, installs or spend; nothing left the machine. Processes
started: only this session's test servers, analysis workers, ffmpeg and headless Chrome, all
stopped by their own PID or process group.
Session 7: one instruction. No downloads, installs or spend. Processes started: only this
session's own test servers and headless Chrome, all stopped by PID.
Session 6: one instruction; no downloads, spend, restarts or benchmarks; no processes started.
Session 5: four short decisions (proceed, download approval, attempt 2, restart) plus one Mac
restart. One approved 3.34 GB download; no spend; no data left the machine.

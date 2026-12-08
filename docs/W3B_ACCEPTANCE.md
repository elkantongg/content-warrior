# W3-B acceptance: Editing Studio on the verified Resolve bridge (deterministic)

Criteria fixed **before any W3-B code change** (session 28, 2026-12-07). Baseline `30c787c` (W3-A independently accepted for its
tested engineering scope). Founder decision: options **(a) + (b)** of `docs/W3A_ACCEPTANCE.md`. Results are added below the
criteria; the criteria are not changed after results are seen.

## Standing facts this milestone must not misrepresent
- Resolve stays the authoritative timeline and renderer. CW stores bindings, immutable snapshots (evidence of what was shown),
  execution history and verified deliverables. **No competing timeline database**: no CW record is ever replayed to rebuild a
  timeline, and nothing in CW edits a timeline except bridge operations against Resolve's current revision.
- Trim, move and split of existing items stay in **Resolve's GUI with readback** (option a). CW offers them only as an
  **explicit, founder-approved item replacement** of eligible items, with disclosure (option b). Never silent.
- This is **not** the integrated direct-manipulation vision (D7): CW does not drag-trim/move/split, does not render a live
  composite, and cannot observe grades, effects, retime, audio levels/fades/keyframes or transitions.
- Deterministic execution of explicit founder actions only. No AI editing, no external inference, $0, no new dependency.
  Q1 remains unpassed. No W2-C, W3-C or W4.
- Fixture tests run against a **FAKE** Resolve and prove CW's and the bridge's logic only. Live evidence proves Resolve's
  behaviour. Each is reported separately.
- Founder approval before: installing or changing any file in Resolve's Scripts folders, live mutations, copying media into the
  bridge root, renders, and ending any process. CW never terminates a process.

## Design fixed now
- **Bridge v2.3** = v2.2.1 (live-verified in W3-A) + its own state root `~/Movies/CW-W3B` and project prefix `CW-W3B-`
  (W3-A's projects, registry and journal are never visible to it, so W3-A evidence is preserved) + a parent-process watchdog
  (stop and remove `bridge.json` when the Resolve process that started it is gone) + an `instance` id + read-only
  `list_timelines` + `export_still` (Resolve's documented `ExportCurrentFrameAsStill`, unverified until live). New file
  `experiments/009-editing-studio/cw_bridge.py`, to be installed only by approval as a new Scripts file `cw_bridge_w3b.py`.
  v2.2.1 is not changed.
- **CW app** (`cw/editing.py`, schema v9, additive): `edit_bindings` (one CW project ⇄ one bridge project, permanent; a bridge
  project can be bound once, ever), `edit_snapshots` (immutable, one per revision), `edit_ops` (request id, expected revision,
  confirmations, result; status changes only from `pending`, and from `needs_reconciliation` to `reconciled`),
  `edit_deliverables` (immutable, verified renders only), `edit_events` (immutable log). Bridge calls are serialised by one lock.
- **Revision rule.** A mutation carries the revision on screen. CW refuses it (409, with the diff) if CW already holds a newer
  snapshot; the bridge refuses it if Resolve changed since. Either way nothing is sent/changed and the founder sees what changed.
- **Ripple** removal needs a confirmation bound (digest) to the computed cross-track impact: every item on every track at or
  after the removed range shifts left (live W3-A finding). The observed shift is reported against the prediction.
- **Replacement** (trim/move/split) needs an approval bound to a disclosure digest (item, link group, parameters, revision,
  copied properties, unprotected attributes, identity change). Ineligible items are refused in CW and never forwarded.
- **Preview.** Resolve's own viewer, driven by the CW playhead (live-verified primitive). CW shows a *source media frame*
  (ffmpeg from the bridge media file, labelled as not the edited timeline) and, only if live-verified, a Resolve-exported
  still labelled as such. No CW-made timeline composite.
- **Undo.** The API has no undo. Each op shows its pre-op revision and diff. The one verified reversal is *revert placement*
  (remove the items a placement added) and it is reported as passed only if the resulting revision equals the pre-op revision.

## Criteria
### F — Automated fixture tests (fake Resolve; CW and bridge logic only)
| ID | Criterion |
|----|-----------|
| F1 | W3-A fixture tests pass against v2.3 (`test_editing.py` 120/120, v2.1 30/30), the only test change being the bridge file path parameter. v2.3 tests: `instance` in probe; `list_timelines` read-only; `export_still` writes one file under staging and leaves the revision unchanged; watchdog stops a bridge whose parent process exits and removes `bridge.json` (real subprocesses). |
| F2 | Workspace isolation: every editing route of workspace A's project addressed through workspace B → 404; a bridge project bound to one CW project cannot be bound by another (409); bindings, snapshots, ops and deliverables of A never appear in B; DB triggers refuse changing a binding's workspace, project or bridge project. |
| F3 | Explicit registration: any editing op on an unbound project → 409 with nothing sent to the bridge; binding needs an explicit founder request naming the bridge project and timeline; a new Resolve project is created only by an explicit request. |
| F4 | Connection status distinguishes, each tested: `not_running` (no `bridge.json`), `stale` (pid not alive), `unresponsive` (pid alive, no valid answer: orphan), `incompatible` (bridge version ≠ 2.3.x), `connected` (product, version, bridge version, instance, open project). |
| F5 | Snapshots: each distinct revision is stored once and is immutable (UPDATE/DELETE abort); the studio timeline is drawn from the stored snapshot only (track/item counts and positions equal the snapshot). |
| F6 | Validation: unknown op, unknown/missing field, wrong type, out-of-range value or an asset of another bridge project → 400/403 before any bridge contact (bridge request count unchanged). |
| F7 | Stale and duplicate: expected revision ≠ CW's latest → 409 with diff and no bridge mutation; change behind CW's back → bridge 409 → CW stores the fresh snapshot and returns the diff; identical retry of a request id → `replayed`, no second mutation, revision unchanged; same id, different args → 409; a duplicate while the first is pending → 409. |
| F8 | Ripple: without confirmation → 409 carrying the computed cross-track impact, nothing sent; a confirmation for another impact digest → 409; confirmed → executed, and the result lists observed vs predicted shift per item. Removing part of a link group is refused (the whole group must be named). Non-ripple removal needs no ripple confirmation. |
| F9 | Replacement: trim/move/split without approval → 409 with the disclosure, nothing sent; ineligible item (Fusion comp, takes, flags, item markers, > 1 version, locked track, inconsistent or unreadable link group, unregistered asset, clip rate ≠ timeline rate) → refused with reasons even when an approval digest is supplied; approved eligible → executed; result shows old→new ids, copied properties equal on read-back, linked A/V relinked, and lists unprotected attributes as *not preserved/unverifiable* (never as preserved). |
| F10 | Reconciliation: a fault after the first mutation → op `needs_reconciliation`; every further mutation → 409 until the founder inspects and acknowledges the current digest (a stale digest → 409); the acknowledgement is an event and the op keeps its failure record; a lost connection after sending → outcome unknown → blocked the same way; *check outcome* resends the identical request and records the bridge's answer. |
| F11 | External edits: a change made outside the bridge (fake GUI edit) is detected on refresh, stored as an `external` revision with a diff naming item uid and fields; the revision history lists every stored revision with its source (initial / CW op / external). |
| F12 | Renders: completed render + file passing verification (dimensions, fps, frames ± 1, h264, audio presence, clean decode) → copied read-only into the workspace with sha256 → inspect, stream and download only within its workspace. Failed, cancelled (cancel file), revision-changed-during-render and verification-failed renders → op `failed`/`cancelled`, no deliverable row and no deliverable file. Deliverables are immutable. |
| F13 | Production Office: an op may name a task of the same project that is not approved or cancelled (another project's task → 404, approved/cancelled → 409); the task view lists its editing ops and deliverables. No change to the task tables. |
| F14 | Lifecycle: *stop bridge* sends the bridge's own `stop` op and confirms `bridge.json` is removed; CW code sends no signal other than the existence probe (0) and the unresponsive test process survives every CW call; fuscript processes are listed read-only; a new bridge instance is detected and recorded as an event. |
| F15 | Preview: the source-frame image equals an independent ffmpeg extraction of the same frame (bytes) and carries the label that it is not the edited timeline; playhead set/get goes through the bridge; a Resolve still is shown only from `export_still` with its label. |
| F16 | Undo/recovery: each op shows pre-op revision and diff; *revert placement* is offered only for a placement whose result revision is current, and is reported as passed only if the resulting revision equals the pre-op revision; other ops state that no API undo exists. |
| F17 | Browser (headless Chrome, fake Resolve shown as FAKE in the status bar): registration, timeline drawn (track/item counts = snapshot), selection + inspector, zoom/scroll, playhead, placement from the media library, ripple dialog, replacement refuse + approve, external-change banner + stale block, reconciliation lock, render → deliverable inspection. Screenshots in `evidence/w3b/screenshots/`. |
| F18 | Full regression (`python3 -m unittest discover -s tests`) passes in one run, count recorded; any earlier test changed is disclosed. |

### L — Live Resolve verification (only after founder approval; synthetic fixtures only)
| ID | Criterion |
|----|-----------|
| L1 | v2.3 installed as a **new** file `cw_bridge_w3b.py`; `cw_bridge_w3a.py` and both v2 files byte-identical; W3-A state (`~/Movies/CW-W3A/state/*.json`) hashes unchanged at the end. |
| L2 | CW status shows connected to Resolve 21.0.3 / bridge 2.3; a new `CW-W3B-` project is registered to one fictional workspace; a second workspace cannot see or bind it. |
| L3 | Real readback: the studio's tracks and items equal the bridge snapshot; fixture frame counts agree with ffprobe (± 1). |
| L4 | Through CW: placement, non-ripple removal, ripple removal with confirmed cross-track impact (observed vs predicted recorded), approved replacement trim/move/split of eligible items with relinking; revert placement verified by revision. |
| L5 | Founder GUI edit (trim + item marker): CW detects it with a diff by uid and field; a request with the pre-edit revision → 409; a targeted CW op afterwards leaves every human-edited item unchanged field for field; replacement of the marked item is refused. |
| L6 | Identical retry → replayed, timeline unchanged. |
| L7 | Render through CW → verified deliverable in the workspace; a render cancelled from CW → no deliverable. |
| L8 | Lifecycle: CW *stop bridge* → `bridge.json` removed and no bridge process left; quitting Resolve with the bridge running → the watchdog stops it (recorded pass/fail with time); after relaunch the new instance is recorded and the binding's revision equals the pre-quit revision. |
| L9 | Preview: CW playhead moves Resolve's viewer (read back); `export_still` produces an image at the playhead frame (pass/fail recorded; on fail the still is disabled in the studio and documented). |
| L10 | Screenshots of the studio connected to live Resolve; every fixture's sha256/size/mtime unchanged. |

**Overall.** **Completed** only if F1–F18 and L1–L10 pass. If L has not run, status is **Partial** and L is reported as not run.
Failed runs are kept with their denominators.

## Results (session 28; criteria above unchanged)
**Status: Partial.** The fixture criteria were run against the FAKE Resolve, and F17 ran in headless Chrome. The live L1–L10
criteria have **not run**: they need founder approval. F18 did not pass in one run (see below).

### Fixture results (FAKE Resolve: CW and bridge logic only)
| ID | Result | Evidence |
|----|--------|----------|
| F1 | Pass | W3-A tests against v2.3: 120/120 + v2.1 30/30 (`evidence/w3b/f1_w3a_tests_on_v23.json`). The only test change is the `CW_BRIDGE_FILE` path parameter. The v2.3 additions and the watchdog were tested with real subprocesses (`tests/test_w3b.py` f01a–c). |
| F2–F16 | Pass | `tests/test_w3b.py` (19 tests, one per criterion plus the F1 and F14 splits). F4 covers all five states; the unresponsive test process survives every CW call. F14 checks statically that CW's only `os.kill` is the existence probe. |
| F17 | Pass | `tests/test_w3b_browser.py`: one click-through, 10/10 consecutive passes after the fixes below. Screenshots `evidence/w3b/screenshots/01–09`. The page records are compared with the API (`evidence/w3b/browser_records.json`). |
| F18 | **Fail in session 28; passes in the session 29 closeout (261/261, see below)** | Four full runs of 239 tests. Run 1: 238/239 (W1f-D browser). Runs 2 and 3: 234/239 (W1b browser ×4, W1e browser ×1). Run 4: 237/239 (W1e browser; W1d browser line 285, saved treatment references empty). Kept as `test_run_{1..4}_FAILED.txt`. Every non-browser test passed in every run, and every failure was a CDP click on a partner-page control below the fold that did not navigate. The **unmodified baseline `5d3f163`** fails W1b the same way (`evidence/w3b/w1b_flake_baseline_vs_w3b.txt`; 2 of 4 isolated baseline runs failed). It was **not** proven pre-existing for W1e (baseline 0/3 failures, W3-B tree 1/3) or for the W1d line-285 failure (baseline: 4/4 isolated passes and a pass in its full run; W3-B tree: 3/3 isolated passes after the CSS fix, then 1 failure in run 4). **The W1d and W1e failures are open items for review: a W3-B regression is not ruled out.** |

### Found and fixed during the build (before acceptance was claimed)
- **The studio CSS changed existing pages.** The generic `.row` and `.form-grid` rules altered the brand editor and the office forms, and made the W1d browser test fail. The studio classes are now `st-*` / `et-*`. W1d then passed 3/3.
- **Timers.** The W1a A10 guard forbids `setInterval`/`setTimeout`. Rather than weaken an earlier milestone's guard, the studio has **no polling**. Resolve is read when the page opens, on *Read Resolve now* and before every change; render progress uses *Check render progress*.
- **Status codes.** A record lookup (snapshot or still) on a project with no registration answered 409. It now answers 404, like every other scoped record.
- **Browser test races.** Selection redraws the page, and dialogs open after a fetch. The test now waits for the redraw and the dialog. The fault in the reconciliation step is cleared only after the op has landed.

### Earlier tests changed (contract changes, disclosed)
- `tests/test_w1a.py` A9: editing is `partial` with api `/api/editing/status`.
- `tests/test_w1_5.py`, `tests/test_w1e.py`, `tests/test_w2a.py`: schema 9, and the six v9 tables are listed as new and empty after migration.
- `tests/test_w1_5.py` W7 route sweep: the editing routes are included. The sweep runs without a bridge, so its editing ids are well formed but exist nowhere. Cross-workspace refusal with **real** editing records is F2.
- `experiments/008-editing-engine/test_editing.py`: the bridge path parameter only.

### Live verification (not run)
`experiments/009-editing-studio/run_live.py` (phases prepare → install → phase1 … phase4) drives L1–L10 through CW's API. It was dry-run against the FAKE in scratch folders, which found and fixed two driver bugs (not evidence; `experiments/009-editing-studio/README.md`).

**Founder approval is needed for:**
1. installing `cw_bridge_w3b.py` as a new file in both Scripts/Utility folders;
2. copying three synthetic fixtures into `~/Movies/CW-W3B/media/`;
3. live mutations in new `CW-W3B-` projects, including renders;
4. one GUI edit, one bridge restart, and one Resolve quit and relaunch.

`STILL_EXPORT_LIVE_VERIFIED` stays `False` until L9b passes live.

### Limitations (true now)
- This is not the integrated direct-manipulation vision (D7). There is no drag trim, move or split, and no CW timeline composite. Grades, effects, retime, audio levels, fades, keyframes and transitions are invisible.
- External edits are detected when Resolve is read, not continuously. A request against a changed timeline is still blocked and shown.
- Preview is Resolve's own viewer (playhead driven from CW) plus a labelled source-media frame. The Resolve still is unverified.
- Recovery: revert placement is the only verified reversal. Other ops show the pre-op revision and diff, and state that there is no API undo.
- The fixture's fake infers clip rate and audio from file names. Fixture results say nothing about Resolve.

## Corrective closeout (session 29; independent review of `ef874e0`; criteria F1–F18, L1–L10 unchanged)
Scope: regression root causes, live-driver hardening, recovery and concurrency review. No live Resolve mutation, no bridge
install, no deletion of Resolve projects or evidence, $0. Failed runs from session 28 stay in `evidence/w3b/`.

### 1. Browser regression: root causes (compared with baseline `30c787c`; reproduced before correction)
Tool: `evidence/w3b_closeout/click_tracer.py`. It runs one browser test under CDP, with options for request delay
(Fetch interception), CPU throttling, network latency and a logged `render()`. It records each click's target point,
the element hit and the page's render sequence.
- **Harness defect: stale-route DOM (W1b; W1d line 130).** `go()` set `location.hash` and waited for a selector that the
  *previous* route's page also satisfied. The click then landed just before the new route's `render()`, which replaces
  `<main>` and scrolls to the top, so the click hit nothing and the hash never changed. Delaying the route's API responses
  reproduced it deterministically on the W3-B tree, and the same code is in the baseline (consistent with the session-28
  baseline failures of W1b). Fix: `render()` stamps `main[data-nav]` with the navigation counter (`cw/web/app.js`; one
  attribute, no behaviour change), and `tests/cdp.py` `wait_route(hash)` waits until the hash, `state.shownHash` and that
  stamp all belong to the current route. The tests' `go()` / `open_project_conv` call it (W1b, W1c, W1d, W1e, W1f-C,
  W1f-D, W3-B). No assertion was removed or weakened, and no sleep was added.
- **App defect: layout shift in the saved treatment references (W1d line 285, "references empty").** The reference frame
  `<img>` had no reserved size. When it loaded between the harness's hit-test and its click, the *link* toggle below it
  moved from y≈602 to y≈692. The click hit the panel `DIV`, the reference was never linked, and the saved treatment had
  no references. A forced image delay reproduced it deterministically. Fix: `cw/web/plan.js` gives the frame its
  intrinsic `width`/`height` from the asset's `display_width/height`, and `.pl-frame img` uses `height: auto`. After the
  fix the toggle stays at 602 and the click hits the `INPUT`. A user clicking while frames load hit the same shift.
- **W1e and W1f-D: not deterministically reproduced.** Uniform API delay and holds after navigation passed on both trees.
  Both tests navigate through the same `go()` / `open_project_conv` path, now covered by `wait_route`. Whether that was
  their cause is **inferred, not demonstrated**.
- CSS leakage: none remains (the session-28 `.row` / `.form-grid` leak was already fixed). State persistence between tests
  was not implicated.
- Targeted stability after the fixes: W1b, W1d, W1e and W1f-D each 5 consecutive isolated runs, **20/20**
  (`evidence/w3b_closeout/stability_isolated.txt`).

### 2. Live driver hardening (`experiments/009-editing-studio/run_live.py`, `live_checks.py`)
Each pass condition is now a pure judge in `live_checks.py`. `tests/test_w3b_live_checks.py` (17 tests) shows that the
wrong outcomes named in the review cannot pass.
- **L3:** the displayed studio (DOM `.et-lane` / `.et-item`: tracks, items, positions) must equal the bridge's own
  read-only snapshot. CW's stored revision must equal Resolve's. Registry frames must equal ffprobe.
- **L4:** each check must succeed explicitly. Revert restores the pre-placement revision. Ripple: the observed shift
  equals the confirmed prediction, item for item. Replacement: new ids map the disclosed old ids, linked A/V partners
  are preserved, and spans equal the expected spans.
- **L5:** both founder GUI edits must be detected with identity and fields. The trim must be on the recorded `trim_uid`
  (end changed, start unchanged). The clip marker must be on the recorded `marker_uid`. An arbitrary diff fails. The
  founder instructions were corrected, because the "first V1 clip" and the "clip at 120" were the same item after the
  split: trim the clip at 130, mark the clip at 120.
- **L7:** cancellation requires an accepted cancel request, `status == cancelled`, `stop_reason == "cancel_file"` (the
  bridge saw the cancel), no deliverable record and no new file. A render that failed for another reason fails L7b. L7a
  now checks the stored file `<deliverable id>.mp4` against its sha256 (the driver had looked for the output name).
- **L9 split:**
  - L9a: the playhead.
  - L9b_export: a PNG at the timeline's 1920×1080.
  - L9b_identity: frame identity. The still's error against the expected source frame must be lowest, and each
    neighbour (±3) more than 1.5× larger.
  - L9b_founder: a recorded founder comparison with the viewer (`run_live.py still-verdict yes|no '<tc>'`; `by: founder`).
  - `STILL_EXPORT_LIVE_VERIFIED` stays `False`.
- **Adjacent conditions:**
  - L2b: B's registry must actually be read, and B must stay unbound.
  - L5c: non-vacuous; both founder-edited items must survive unchanged.
  - L6: Resolve's own revision must be unchanged by the replay, not only CW's copy.
  - L8a/L8b: a known integer pid is required.
  - L8c: requires the `bridge_instance` event naming the pre-quit instance.
  - L10: requires the specific screenshot files.
- **Dry run (FAKE only, not evidence about Resolve):** `experiments/009-editing-studio/dry_run.py` loads the driver by path.
  It simulates the founder's GUI trim and marker, and runs phases 1–2 against the fake bridge
  (`evidence/w3b_closeout/dry_run_FAKE_results.json`).
  - Pass: L1a, L2a, L2b, L4, L5a–d, L6, L7a, L7b, L9a.
  - Expected fake-only failures: L3 (the fake reports 200 frames per clip), L8a (the in-process fake's pid is the dry-run
    process) and L9b (a 4×2 placeholder still).
  - It found the L7a driver bug and the uid defect below.

### 3. Recovery and concurrency review (each defect reproduced by a failing test first)
| Defect | Reproduction (failed before the fix) | Fix |
|---|---|---|
| **Revisited revision kept stale unique ids.** The revision excludes ids, so place → revert → the same place returns an earlier revision, while Resolve issues a new id. CW drew, preflighted and predicted with the old id, and the ripple check reported a mismatch. | `test_f16_revisited_revision_keeps_current_unique_ids`: CW `item-12` vs Resolve `item-13` | Schema **v10**: append-only, immutable `edit_uid_maps`. `observe` records the ids when a stored revision is seen with different ids; `snap_of` uses the latest. Snapshots stay immutable. |
| **Reconciliation gate bypassed by a concurrent request.** The gate was checked before the bridge lock was taken. A request waiting while another ended `needs_reconciliation` was still sent; only the bridge's own gate refused it. | `test_f10_gate_holds_for_a_request_waiting_on_the_bridge`: 200 (sent, bridge-refused) instead of 409 | `_gate_locked` re-checks the gate and a duplicate `request_id` while holding the lock (ops and renders). Closeout run 1 then showed a remaining window: `_run` released the lock before `_outcome` recorded the uncertain status. `_mark_uncertain` now records it under the lock (an outcome is still recorded once; the DB trigger enforces that). The test then passed 3/3 isolated. |
| **Verification crash left a `.part` copy** in the workspace deliverable folder. | `test_verification_crash_leaves_no_file` | `_deliver` removes `.part` and any not-yet-registered final file unless the DB commit succeeded. |
| **Stop mid-publication left unregistered files.** A `.part` from a stop mid-copy, or an `ed_*.mp4` from a stop before the commit. | `test_startup_removes_incomplete_and_unregistered_outputs` | At startup, `clean_unpublished` removes them. Both are copies of the bridge staging output, which is kept. The count is printed. |
- **Checked, no defect:**
  - Duplicate concurrent `request_id` never executed twice (the UNIQUE insert); it now answers 409 instead of an error.
  - Stale expected revision: the bridge enforces it.
  - Render publication: a failed or cancelled render, or a revision change during it, never publishes (existing F12 tests).
  - Pending ops at shutdown are marked `needs_reconciliation` and block. A new test, `W3bShutdown`, stops CW during a
    pending render with a `.part` present. After restart: op reconciled-required, `interrupted` event, gate 409, empty
    folder, no deliverable.
- Earlier tests changed (contract): `test_w1_5`, `test_w1e`, `test_w2a` expect schema 10.

### Closeout results
- W3-A fixture tests on v2.2.1: 120/120 (`evidence/w3b_closeout/w3a_fixture_tests.json`); also 120/120 on v2.3.
- `tests/test_w3b.py`: 24 (19 from session 28 plus 5 closeout tests). `tests/test_w3b_live_checks.py`: 17.
- **F18:** closeout run 1 **failed**, 250/261 (`evidence/w3b_closeout/test_run_1_FAILED.txt`, kept). Every browser test passed. Two causes:
  - The migration tests' new-table lists lacked v10's `edit_uid_maps` (contract change, now listed).
  - The concurrent-gate race described above. The gate test failed, and the fake bridge's own reconciliation lock then cascaded into 8 later W3-B studio tests.

  Run 2: **261/261 in one run** (`evidence/w3b_closeout/test_run.txt`). **F18 passes.**
- Live L1–L10: **not run**. Founder approval for the live run remains a separate decision.

## Founder decision (session 31, after independent review of `5e33859`)
- **W3-B is accepted for its verified engineering scope.**
- **L9 is satisfied through its originally defined disabled-feature fallback** ("on fail the still is disabled").
- **L9b_identity stays failed in both attempts.** Neither result is relabelled. `STILL_EXPORT_LIVE_VERIFIED` stays `False`.
- Resolve's own viewer and the labelled source-media frames remain the available previews. No further still-preview
  investigation now; still-preview re-enablement is out of scope.
- The inset comparison ratio is corrected to ≈ 1.14× (row L9b_identity). All earlier evidence and residual limitations stand.

## Live verification (session 30; founder-approved; criteria F1–F18, L1–L10 unchanged)
Resolve 21.0.3.7 (App Store free build), bridge **v2.3.1**, synthetic exp 004 fixtures F1/F3/F6 only, fictional workspaces,
`CW-W3B-` projects only. Evidence: `experiments/009-editing-studio/out/run-20261208-033900/` (`results.json` keeps every
attempt; `calls.jsonl`, `state.json`, `l9b_identity_inset_method.json`, phase 3 consoles). Run 1 `run-20261208-024445` is kept
(failed, see below). Stills, screenshots, renders and CW data dirs are gitignored.

**Status: Partial (stop for independent review).** All L criteria pass except L9b frame identity, which failed in both of its attempts.
`STILL_EXPORT_LIVE_VERIFIED` stays `False`, and the still stays disabled in the studio. Whether L9 counts as satisfied
is a founder decision. The criterion's text is "pass/fail recorded; on fail the still is disabled".

### Results (attempts / passes; failed attempts kept)
| ID | Result | Attempts | Notes |
|----|--------|----------|-------|
| L1a | Pass | 2 (1 fail) | Attempt 1 failed on a driver comparison bug. The fix and re-evaluation are described below. Both Scripts files have sha256 `658938ec…` (= `cw_bridge.py` v2.3.1). The v2.3.0 file was replaced only after its sha matched `703e9ab`. |
| L1b | Pass | 2 (1 fail) | Attempt 1 failed on the same comparison bug. Re-evaluated: the 10 other script files are unchanged, the W3-A state hashes are unchanged, and the installed file is still v2.3.1. |
| L2a/L2b | Pass | 1 / 1 in run 2 | Run 1 L2b failed: the open project was a W3-A project, and the bridge correctly refused to switch away (my instructions were wrong). |
| L3 | Pass | 1 | The studio's items equal the bridge snapshot. Frames F1 100/100, F3 120/120, F6 50/50 (Resolve/ffprobe). |
| L4 | Pass | 1 | Placement, gap removal and ripple removal all passed; ripple observed = predicted for every item. Trim, move and split replacement were approved and executed, and the **reciprocal A/V link identities** checked (each new V item ⇄ exactly one new A item with the same span). Revert placement restored the pre-op revision. |
| L5a | Pass | 2 (1 fail) | Attempt 1 failed because Resolve copied the founder's clip marker onto the linked A1 item. The judge's correction is described below; attempt 2 is a re-judgement of the same recorded refresh, with no new Resolve read. |
| L5b–d | Pass | 1 each | Pre-edit revision → 409 with a diff by uid and field. A later CW op left the human-edited items unchanged. Replacement of the marked item was refused. |
| L6 | Pass | 1 | Replayed; Resolve's own revision was unchanged. |
| L7a/L7b | Pass | 1 / 1 | A verified deliverable (sha256 recorded). A render cancelled from CW produced no deliverable and no file. |
| L8a | Pass | 2 (1 fail) | Attempt 1: `bridge.json` was removed and the status was `not_running`, but pid 70342 still answered the existence probe. `ps` showed `Z <defunct>`: a zombie of Resolve (pid 69261) that had not been reaped. Attempt 2 re-judged it with the process state read by `ps`. |
| L8b | Pass | 2 (1 fail) | Attempt 1 is invalid: Resolve had not been quit before the 180 s wait ran out, so the watchdog was not exercised. It is annotated and kept. Attempt 2: the watchdog stopped bridge pid 72842 and removed `bridge.json` **16.2 s** after the quit. |
| L8c | Pass | 1 | New instance recorded. CW reopened `CW-W3B-live` through the bridge; the revision equals the pre-quit revision. |
| L9a | Pass | 1 | The playhead was set to 01:00:01:05 and read back identically; the revision was unchanged. |
| L9b_export | Pass | 1 | 1920×1080 PNG. |
| L9b_identity | **Fail** | 2 (2 fail) | 1 (whole frame, threshold fixed before the run): errors for source frames 7–13 were 3.380/3.345/3.292/**3.262**/3.278/3.311/3.354. The expected frame 10 is lowest, but it is not >1.5× clear of its neighbours. 2 (founder-approved inset-region method, defined before the rerun with an unchanged 1.5× threshold; `l9b_identity_inset_method.json`, sha `6b2383a4…`): 19.404/17.918/15.718/**13.412**/15.329/16.842/18.827. Again lowest at 10, again not clear: the nearest neighbour (frame 11, 15.329) is ≈ **1.14×** the expected frame's error (15.329/13.412 = 1.143). _Corrected in session 31: this row first said "ratio 1.17", which is frame 9's ratio (15.718/13.412), not the nearest neighbour's._ |
| L9b_founder | Pass | 1 | The viewer showed 01:00:05:00 (= the recorded expected timecode). The founder judged the still to be the same frame, inset included. |
| L10 | Pass | 1 | Screenshots are present; every fixture's sha256, size and mtime are unchanged. |

### Live findings and corrections (each with a regression test; failed attempts kept)
- **Bridge v2.3.1: scratch start project.** Resolve 21 would not create "Untitled Project": it reported the name as existing, but the Project Manager did not list it. The guard therefore had no allowed project to leave. At the founder's request, `may_leave_current` also allows leaving a project named exactly `CW-W3B-Scratch`, and only when it is provably empty: no timeline, clip, bin or render job, and not registered with the bridge. All other protection is unchanged. `test_f01d_scratch_start_project_guard` covers W3-A names, ordinary projects, case and space variants, and a scratch project with a timeline, clip, bin or job. Each is refused, with nothing saved, created or switched.
- **Driver: L1a/L1b comparison.** `scripts_before` was captured while the v2.3.0 `cw_bridge_w3b.py` was installed, and only the `after` side excluded it. Both sides now exclude it, and the installed file is checked by hash (`check_l1a`, `check_l1b`; test `L1Comparison`).
- **Judge: L5a marker copy (Resolve behaviour, observed).** A clip marker added in the GUI to a linked video item also appears on its linked audio item. The judge now allows that partner only when its **only** changed field is `markers` and they equal the marked item's markers. It was also **tightened**: the trim's audio partner may change only its end-side fields, by the same cut (before this, any change was allowed). Tests: `test_marker_copied_to_linked_audio`, which covers a different marker, the marker plus another change, a marker on a non-partner, a marker on the audio item only, and a partner cut by a different amount.
- **Driver: zombie counted as alive (L8a; also used by L8b).** `os.kill(pid, 0)` succeeds on a zombie. Liveness now uses `ps -o stat=`, and `Z` counts as not running (`live_checks.proc_running`, `test_zombie_is_not_running`). Resolve leaves the stopped bridge unreaped until Resolve exits. CW never signals it.
- **Watchdog, observed during setup:** when Resolve quit, bridge pid 68512 exited and removed `bridge.json`, before any criterion ran (not counted).
- No unexpected mutation and no safety failure. W3-A projects, scripts, state and evidence were not touched (L1b). No process was ended by CW or by me.

### Regression after the live corrections
- `tests/test_w3b.py`: 25 tests (adds `test_f01d_scratch_start_project_guard`). `tests/test_w3b_live_checks.py`: 24 tests (adds
  link identities, timecode, inset, marker copy, zombie and L1 comparison).
- W3-A fixture tests on v2.3.1: 150/150 (`evidence/w3b_live/f1_w3a_tests_on_v231.json`; FAKE Resolve).
- Full regression: **269/269 in one run**, the first run after the corrections (`evidence/w3b_live/test_run_1.txt`). F18 still holds.
- Not verified live after the corrections: the v2.3.1 scratch exception was exercised live (the bridge left `CW-W3B-Scratch`
  for phase 1 and phase 4), and its refusals are fixture-tested only.

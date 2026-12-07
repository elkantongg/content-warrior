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
| F18 | **Fail (not passed in one run)** | Four full runs of 239 tests. Run 1: 238/239 (W1f-D browser). Runs 2 and 3: 234/239 (W1b browser ×4, W1e browser ×1). Run 4: 237/239 (W1e browser; W1d browser line 285, saved treatment references empty). Kept as `test_run_{1..4}_FAILED.txt`. Every non-browser test passed in every run, and every failure was a CDP click on a partner-page control below the fold that did not navigate. The **unmodified baseline `5d3f163`** fails W1b the same way (`evidence/w3b/w1b_flake_baseline_vs_w3b.txt`; 2 of 4 isolated baseline runs failed). It was **not** proven pre-existing for W1e (baseline 0/3 failures, W3-B tree 1/3) or for the W1d line-285 failure (baseline: 4/4 isolated passes and a pass in its full run; W3-B tree: 3/3 isolated passes after the CSS fix, then 1 failure in run 4). **The W1d and W1e failures are open items for review: a W3-B regression is not ruled out.** |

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

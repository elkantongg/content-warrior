# W3-A acceptance: editing engine integration and feasibility (deterministic)

The criteria below were fixed **before any W3-A code change** (session 27, 2026-12-07). Baseline: `1a01715`, with W2-B accepted
for its tested supervised engineering scope and W2-C deferred because Q1 is unpassed. Results are added below them. The criteria
are not changed after results are seen.

## Standing facts this milestone must not misrepresent
- Resolve stays the authoritative editable timeline and renderer. Content Warrior (CW) holds workflow records, verified
  snapshots and execution history only. There is **no competing timeline database** and no native NLE.
- All editing in W3-A is **deterministic execution of explicit operations**. It is not AI creative editing. Q1 is unpassed.
- $0. No paid API, no external inference, no new dependency, no client data. No W2-C, W3-B, W3-C or W4.
- **Automated fixture tests run against a fake in-memory Resolve.** They prove the bridge's own logic (schemas,
  preconditions, postconditions, journal, reconciliation) and **nothing about Resolve's behaviour**. **Live Resolve evidence
  proves Resolve's behaviour** and does not replace the fixture tests. Each is reported separately, and neither substitutes
  for the other.
- Founder approval is needed before: installing any bridge file in Resolve, starting live Resolve mutations, generating
  significant media, or using real founder footage. Unrelated personal folders are not searched.

## Scope (NOW)
A. Audit the existing bridge and the installed Resolve build (read-only).
B. Inventory the direct-manipulation primitives: documented, fixture-tested, live-tested, limited or unsupported.
C. Bridge **v2.2** (new file and new state root, so the installed v2 file and the exp 004 state stay untouched): authoritative
   readback, targeted editing operations, and the existing safety mechanisms applied to every new operation.
D. A bounded live verification plan and its runner, ready to run once the founder approves.
E. Integration design (bridge ↔ CW app ↔ Production Office), based on the evidence.

## Design fixed now (simplest option that meets the brief)
- **Item identity.** An operation names a timeline item by its Resolve `GetUniqueId()` together with the timeline's expected
  revision. The revision check (unchanged from v2.1) guarantees that the item's position and source range are the ones the
  caller saw. Unique ids are recorded but excluded from the revision (as in v2.1).
- **Native vs replacement.** The installed API reference (`README.txt`, "Last Updated: 15 Jul 2026", Resolve 21.0.3) has
  **no TimelineItem setter for start, end, offsets or position, and no blade/split call**. Native mutations are:
  `AppendToTimeline` with `trackIndex`/`recordFrame`/`mediaType` (placement), `DeleteClips(items, ripple)` (removal),
  `SetClipsLinked`, `SetClipEnabled`, item `SetProperty` (transform/crop/composite), markers, track enable/lock/name, playhead
  `Set/GetCurrentTimecode`. **Trim, move and split can only be done by item replacement**: remove the item and place a new
  one with a new source range or position. Replacement changes the item's identity and drops any item-level state that cannot
  be read and copied. Therefore:
  - The bridge never performs a replacement unless the request says so explicitly (`"method": "replace_item"` is a required
    schema field of `trim_item`, `move_item` and `split_item`). There is no silent substitution.
  - Before replacing, the bridge refuses (409) items that carry detectable item-level state it cannot carry over: Fusion
    comps, takes, item markers, flags, or more than one colour version. Transform/crop/composite properties, clip colour and
    the enabled state are copied and re-read.
  - Grades, effects, retime, audio levels/fades/keyframes and transitions are **not observable** through this API. A
    replacement can lose them without detection. Every replacement result lists these as `unprotected_attributes`.
  - A linked A/V item is replaced together with its whole link group, and the group is relinked and re-read. A group whose
    members do not share asset, source range and position is refused.
- **No overwrite.** `place_clip` (and the placement step of any replacement) refuses a target range that overlaps an
  existing item on the target track, and refuses locked tracks. Overwrite editing is not offered in W3-A.
- **Gaps** are computed deterministically from the snapshot. A gap is closed only by a ripple removal of the item that
  created it. A standalone "close gap" would mean moving every later item (many replacements) and is **not offered**.
- **Readback of human edits** is a pure function `diff(before, after)` keyed by unique id. It reports added, removed and
  changed items with changed fields, and changes to track state and timeline settings.
- **Playhead/preview:** `playhead` get/set through timecode on the Edit page only. It is not part of the revision. A still
  export (`ExportCurrentFrameAsStill`) is listed as documented only and is not built.

## Criteria
### A — Audit (read-only, in this session)
| ID | Criterion |
|----|-----------|
| A1 | The installed Resolve version (bundle), the installed bridge version (sha256 matched to a commit) and the repo bridge versions are recorded, with which are live-verified (exp 003/004) and which are fake-harness only (v2.1). |
| A2 | Every primitive in brief §B has an inventory row with: documented API, native or replacement, fixture-tested, live-tested, limitations, implication for the editing surface. |
| A3 | The sha256 of every file in the installed Resolve `Scripts/Utility` folder is identical at the start and at the end of the session, and this session starts no Resolve process without founder approval. |

### F — Automated fixture tests (fake Resolve; bridge logic only)
| ID | Criterion |
|----|-----------|
| F1 | v2.1 `test_corrections.py` still passes 30/30 unchanged against v2.1. |
| F2 | Readback: the v2.2 snapshot lists every video/audio/subtitle track (name, enabled, locked) and per item its track, unique id, media identity (media pool uid, registered asset, file), source range, timeline range, link group (by position, so it is in the revision), and per-track gaps. |
| F3 | `place_clip` places exactly the requested item(s) at the requested record frame and track: video only, audio only, or linked A/V. Every pre-existing item on every track is unchanged field for field. An overlap with an existing item, a locked target track or an out-of-range track is refused before any mutation (409/400), with the revision unchanged. |
| F4 | `remove_items` without ripple removes exactly the named items, leaves a gap, and every other item is unchanged. With ripple, the named items are gone, every remaining item keeps its asset and source range and order, items before the removed range are unchanged, and the observed shift of later items is reported (not assumed). |
| F5 | `trim_item`, `move_item` and `split_item` without `"method": "replace_item"` → 400. With it: an item carrying detectable non-copyable state → 409, nothing changed. Otherwise the result reports old→new unique ids and `unprotected_attributes`; every other item is unchanged; copied properties read back equal; trim gives the new source range; move gives the new position and same source range; split gives two contiguous items whose source ranges abut and whose total equals the original. |
| F6 | Linked A/V: an operation on one member acts on the whole link group (or refuses an inconsistent group); after replacement the group is relinked and `GetLinkedItems` reads back the expected members. |
| F7 | Every new mutating operation: stale revision → 409 with no change; identical retry → `replayed: true` with no change; same request id with different args → 409. |
| F8 | A fault injected after the first mutation of each new operation → `needs_reconciliation`, and all further automated mutations are blocked until `reconcile` acknowledges a fresh digest. A postcondition failure is reported the same way, never as success. |
| F9 | `diff(before, after)` reports a simulated external trim, move, delete, add, track lock and setting change by unique id and field, and reports no change for identical snapshots. |
| F10 | `playhead` set/get round-trips on the current timeline; an invalid frame → 400; the playhead does not change the revision. |
| F11 | The full existing regression suite (`python3 -m unittest discover -s tests`) passes, with the count recorded. |

### L — Live Resolve verification (runs only after founder approval; synthetic exp 004 fixtures copied, never modified)
| ID | Criterion |
|----|-----------|
| L1 | v2.2 is installed as a **new** file (`cw_bridge_w3a.py`); the v2 file is byte-identical afterwards. One Scripts click; probe reports Resolve 21.0.3. |
| L2 | An isolated, uniquely named project `CW-W3A-<timestamp>` is created. Unregistered ids → 403; an operation on a registered but not-open project → 409, open project unchanged. No existing project is opened or modified. |
| L3 | Readback agrees with ffprobe for each fixture (frame rate, frame count within ±1, audio present or absent, orientation) and lists linked A/V items for clips with audio. |
| L4 | Each primitive (placement V/A/linked, overlap refusal, removal with and without ripple, trim, move, split, link group, playhead) is executed live; per primitive the Resolve return value, postcondition result and observed behaviour are recorded, and the inventory's "live" column is updated from that record only. |
| L5 | Human GUI edit by the founder (instructions supplied): the readback diff names each edited item and field; a request with the pre-edit revision → 409; a targeted operation with the current revision leaves every human-edited item unchanged field for field. |
| L6 | An identical retry of a live mutation replays with no change to the timeline. |
| L7 | 1920×1080 and 1080×1920 renders of the edited timeline pass `verify_export.py` and the fixture content checks from the final snapshot. The 9:16 output is reported as **fit/letterbox**, not reframing. Publication only through `publish.py`. |
| L8 | Every original fixture's sha256, size and mtime are unchanged at the end. |
| L9 | After quitting and relaunching Resolve (one click), the project reopens by registry identity and the timeline revisions equal the recorded pre-quit revisions (an actual editable output, not only a render). |

**Overall.** W3-A is **Completed** only if A1–A3, F1–F11 and L1–L9 all pass. If L has not run (founder approval or
involvement pending), the status is **Partial** and the live criteria are reported as not run, never as passed. Failed runs
and attempts are kept with their denominators.

---
## A. Audit (session 27, read-only)
**Installed (verified this session):**
- DaVinci Resolve **21.0.3** (bundle 21.0.30007). It is the Mac App Store sandboxed **free** build (container
  `com.blackmagic-design.DaVinciResolveLite`). Exp 004's live probe reported `21.0.3.7`. The scripting reference shipped
  inside the bundle (`Contents/Resources/Developer/Scripting/README.txt`) is dated 15 Jul 2026. It is the basis of the
  inventory's "documented" column.
- Installed bridge: `cw_bridge.py` in **both** container Scripts/Utility folders (`Application Support/Fusion/Scripts/Utility`
  and `Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility`), each sha256 `f6194474…7cb7e18` = **v2** as committed in `394e986`
  (live-verified, exp 004 13/13). **v2.1** (`78cbc60`, repo only) has **never been installed or run live**. Its 30/30 tests use
  the fake. The same folder holds four third-party `resolve_bridge*` scripts from an earlier project. They are unverified,
  were not read or run, and were not changed.
- Scripting limits (exp 002–004, unchanged): external scripting returns `None`, so **one Scripts-menu click per Resolve
  session** is needed (and another after any bridge code change). File I/O is limited to `~/Movies` (sandbox). There is one
  thread and no concurrent API calls, and HTTP requests wait while a render runs. `GetIsTrackEnabled` is wrong on non-current
  timelines (worked around). `AppendToTimeline`'s `endFrame` is exclusive.
- **New finding from kept exp 004 evidence** (`calls.jsonl`, T9): `AppendToTimeline` of a clip with audio placed **both** V1 and
  A1 items but **returned one item**. v2.1's `build_timeline` postcondition `len(added) == len(infos)` would therefore be fragile
  for multi-track results. v2.2 uses the all-track snapshot as the postcondition and treats the return value as non-empty only.

**Classification**
| Capability | State |
|---|---|
| Project create/open by registry identity, import, build timeline (V1+A1), snapshot (V1/A1/S1, items, properties, markers), append at end of V1, derive 9:16 (fit), render + cancel, publish after independent verification, restart persistence | **Implemented and live-verified** (v2, exp 004, synthetic media) |
| `needs_reconciliation` gate, enforced postconditions, pre-validated import, save-failure errors, journal-bound publication | **Implemented, not live-verified** (v2.1, fake only) |
| v2.2 readback (all tracks, link groups, gaps, item state), `add_track`, `place_clip`, `remove_items`, `trim/move/split_item` (replacement), playhead | **Implemented, fixture-tested only** (this milestone, fake) |
| Native item trim/move/split, overwrite/insert edits, gap closing without ripple delete, transitions, audio levels, retime, grade read-back | **Not supported by the documented API** (see inventory) |
| Live runs of v2.1/v2.2, a human GUI edit by the founder, real footage | **Need founder action** |

**Integrate or correct, not rebuild:** v2.2 is v2.1 plus additions. Every v2.1 mechanism (registry, revision, journal,
reconciliation, staging-only render, `publish.py`, `verify_export.py`, `fixture_checks.py`) is reused unchanged, and the
v2.1 suite passes 30/30 against v2.2. Corrected: the `build_timeline` return-count postcondition (above). Not corrected
(pre-existing, documented): the check-to-mutate race window and the same-user trust boundary.

## B. Direct-manipulation inventory (documented = Resolve 21.0.3 README; fixture = fake, logic only; live = exp 002–004 or the W3-A run)
| Primitive | Documented API | Native? | Fixture-tested (v2.2) | Live-tested | Limitations / implication for the editing surface |
|---|---|---|---|---|---|
| Timeline and track inspection | `GetTrackCount`, `GetItemListInTrack`, `GetTrackName`, `GetIsTrackEnabled/Locked`, `GetSetting` | yes | F2 | V1/V2/A1/A2 read, live W3-A (run 193901) | Enabled state is wrong on non-current timelines (the bridge switches the timeline and restores it). Reading is cheap (median 35 ms in exp 004). |
| Media identity and source metadata | `MediaPoolItem.GetUniqueId`, `GetClipProperty` | yes | F2 | exp 004 (props recorded) | VFR is read as CFR (F4: 24 fps). `has_audio` (from `Type`/`Audio Ch`) agreed with ffprobe for all six fixtures (L3). |
| Clip identity and source ranges | `TimelineItem.GetUniqueId`, `GetSourceStart/EndFrame`, `GetLeft/RightOffset` | yes | F2 | ids stable across restart (exp 004 T11) | `GetSourceEndFrame` is inconsistent at mixed rates (105→104). Exact source mapping is only trusted when clip rate = timeline rate. |
| Clip placement | `AppendToTimeline([{…, trackIndex, recordFrame, mediaType}])` | yes | F3 | video-only, audio-only and linked A/V at arbitrary frame/track; overlap refused (L4) | The return value is not a count. No overwrite: the bridge refuses overlaps and locked tracks. Mixed-rate duration is converted by Resolve. |
| Trimming | **none** (no start/end/offset setter) | **no** | F5 (replacement) | replacement trim pass, L4 (attempt 1: false failure on a setter, fixed in v2.2.1); founder GUI trim read back, L5 | Only by **explicit item replacement**: new identity, and grades, effects, retime, audio levels and transitions lost and **undetectable**. Same-rate clips only. A trim UI can preview a drag but must route the commit to Resolve's GUI or to an explicit, disclosed replacement. |
| Moving and reordering | **none** | **no** | F5 | replacement move pass, L4 | Same as trimming. Moving to another track is not offered. Reordering = several moves (several replacements). |
| Splitting | **none** (no blade) | **no** | F5 | replacement split pass, L4 | Same as trimming: two new items with abutting source ranges. |
| Removing | `DeleteClips(items, ripple)` | yes | F4 | without and with ripple pass, L4 | The bridge requires the whole link group. **Live: ripple delete shifts later items on every track** (V1, V2, A1, A2 all moved left by the removed length, 25 frames), unlike the fake's same-track assumption. A ripple remove is therefore a timeline-wide edit and must be presented as one. | |
| Gap handling | derived from item ranges | n/a | F2/F4 | gaps per track read after removal, L4 | Gaps are computed. Closing a gap exists natively only as a ripple delete. A standalone "close gap" would mean many replacements, so it is not offered. |
| Audio/video relationships | `GetLinkedItems`, `SetClipsLinked`, `GetTrackTypeAndIndex`, `mediaType` | yes | F3/F6 | links read for every clip with audio, none for silent F3 (L3); relinked after replacement (L4) | Link groups are recorded by partner position (`A1@376`). Inconsistent groups (different asset/range/position) are refused for replacement. |
| Preview and playhead | `Timeline.Get/SetCurrentTimecode` (Cut/Edit/Color/Fairlight/Deliver pages), `ExportCurrentFrameAsStill`, `GetCurrentClipThumbnailImage` (Color page) | yes | F10 | set/get round-trip, revision unchanged (L4) | Integer frame rates only (drop-frame unverified). Not part of the revision. Still export and thumbnails are documented only and not built. Live preview stays in Resolve's viewer. |
| Reading back human edits | snapshot + `readback.diff` | n/a | F9 | founder GUI trim and clip colour named by uid and field on V1 and A1 (L5) | Sees only what the snapshot covers. A GUI edit to grades, effects, transitions, audio levels or retime is **invisible** to readback and to conflict detection. |
| Track creation | `AddTrack(type, subType)` | yes | F3 | V2, A2 added (L4) | Audio tracks are added as stereo. Track deletion is not offered. |

**Implication (raised as a decision, not a silent reduction):** Resolve 21.0.3's API supports targeted **placement, removal,
linking, inspection and readback**. It does **not** support targeted **trim, move or split** of an existing item. Doing those
by replacement is safe only for items without unobservable state. So a CW surface that offers drag-trim/move/split on any
clip **cannot do so with D7-level preservation** through this API. See "Architecture decision needed" below.

## C. Safe execution foundation (bridge v2.2)
Reused unchanged: registry identity (bridge-issued ids, prefix `CW-W3A-`, separate state root `~/Movies/CW-W3A`), the open-project
rule, expected revision, request-id journal, staging-only output, `publish.py`, original media untouched (copies are read-only).
Added per new op: pre-mutation snapshot persisted to `state/pre/<request_id>.json` **before** the first mutation, then listed
by `reconcile` for manual, non-destructive recovery (nothing is auto-replayed); enforced postconditions over **all tracks**
(untouched items identical field for field, new items exactly as requested); `needs_reconciliation` on any failure after the
first mutation.

**What revisions cannot observe or protect (disclosed):** grades/node graphs, effects/OFX, transitions, audio levels, fades
and keyframes, retime/speed curves, Fusion comp internals, titles' internal settings, and anything else the API does not
expose. Revision coverage = timeline settings, tracks (name/enabled/locked), items (position, source range, offsets, enabled,
colour, media identity, transform/crop/composite properties, markers, link group, Fusion comp count, takes, flags, version
count). **This is not complete revision protection.** The check-to-mutate race window is unchanged: postconditions detect
races on covered properties but cannot prevent them.

## Results — automated fixture tests (fake Resolve; bridge logic only)
| ID | Result | Evidence |
|----|--------|----------|
| F1 | Pass | v2.1 30/30 unchanged (`evidence/w3a/f1_v21_tests.json`); also 30/30 against v2.2 |
| F2–F10 | Pass | `experiments/008-editing-engine/test_editing.py`: **119/119 checks** (`evidence/w3a/f_tests.json`) |
| F11 | Pass | **219/219** in one full run (`evidence/w3a/test_run.txt`, 277 s; 217 earlier + 2 in `tests/test_w3a_bridge.py`). An earlier full run **failed 214/219** (`test_run_1_FAILED.txt`, 531 s): 5 W1b/W1c browser tests, 4 cascading from one 30 s CDP wait timeout. W3-A changed no app or W1b/W1c code. Those two modules then passed 10/10 alone and the full rerun passed. This is recorded as a load-dependent browser-timing flake, not fixed. Warnings in the passing run: 41 "unclosed database", 8 "unclosed file", 0 socket (W2-B recorded 42/8/0; the difference is not investigated). |

**A1–A3:** A1 and A2: pass (sections A and B below). A3: pass. Scripts/Utility hashes are identical at mid-session
(`evidence/w3a/scripts_hashes_mid.txt`; the first folder also matches the session-start read) and at the end
(`scripts_hashes_end.txt`). No Resolve process was started. *Later, by founder approval:* `cw_bridge_w3a.py` (v2.2.1, sha256 `5c2e5e66…`) was added to both folders; every other file there, both v2 `cw_bridge.py` included, kept its hash (phase 3 listing in the live run). `~/Movies` gained nothing (the dry run used a scratch root).

Test strength was checked by mutation (`evidence/w3a/mutation_checks.json`). Each of 11 checks in the bridge was disabled one
at a time. Ten make 1–12 fixture checks fail. The placement item-count check is redundant with the per-track check (its fault
case is still caught). Four postconditions were initially **not** exercised by any test: untouched-item, replacement new-item,
copied-property and ripple-before. Fault cases were added (collateral change to an untouched item, wrong source range, a
property set that reports success without applying, ripple that moves earlier items, a linked placement that drops its audio)
before these results were recorded. A runner dry run against the fake (`evidence/w3a/dryrun_fake_resolve_results.json`, **not
evidence**) found one runner defect (phase 2 would send its "stale" request with no GUI edit present). It is fixed: phase 2 now
stops when no edit is detected.

## Results — live Resolve (L1–L9)
Founder approved the four live-run items (session 27). v2.2 was installed as `cw_bridge_w3a.py` in both Scripts folders; the v2
files are unchanged.

**Attempt 1 (`experiments/008-editing-engine/out/run-20261207-190028/`, kept): stopped at L4.**
- L1 pass: Resolve `21.0.3.7`, bridge 2.2. L2 pass: unregistered id → 403; op on A while B open → 409, B stays open; reopen A.
- L3 pass (`l3_readback.json`). Resolve agrees with ffprobe on frame count (exact for all six), audio presence and orientation
  (portrait F3 1080×1920; rotated F5 reported 1080×1920). F4 (VFR) is read as 24 fps CFR, which matches ffprobe's average rate,
  not its 30 fps base. Link groups are read live: every clip with audio is linked to its A1 item, and silent F3 has none.
- **L4 fail.** Live behaviour: `add_track` (V2, A2), video-only, audio-only and linked A/V placement at arbitrary frames and
  tracks all passed every postcondition. Linked placement on track 2 put video on V2 and audio on A2, linked. Overlap was refused
  (409, no change). Playhead set/get round-tripped (`01:00:01:15`) with the revision unchanged. **Trim (replacement)**: Resolve
  deleted the linked pair and placed the new pair at 55–95 with source 5, relinked. But `SetProperty("AnchorPointX", 0.0)`
  **returned False although the new item already read 0.0**. v2.2 treated the False return as failure → `needs_reconciliation`,
  and the bridge refused split, move and both removals (409), as designed. A read-only diff (`l4_trim_failure_diag.json`) showed
  the timeline exactly as the trim intended, with every property equal. The flag was cleared through `reconcile` (inspect →
  acknowledge digest). The reconcile report listed 2 media-pool items not in the registry. These are taken to be the two
  timelines (`main`, `lab`); this is not verified.
- **Second live finding:** the script was started twice (two `listening` log lines, two `fuscript` processes 22782/22786). The
  second overwrote `bridge.json`, leaving the first running with an unknown token (unreachable, not stopped by the agent).
- **Corrections (v2.2.1, fixture-tested; installing them needs founder approval):** (1) a setter's return value is not the
  verdict: equal values are not set, and the read-back postcondition decides; False returns are recorded in `setter_returned_false`;
  (2) the bridge refuses to start while `bridge.json` names a live process. Test changes, disclosed: F8 "split property carry-over
  fails" assumed a False return means failure. It now uses a differing value the setter refuses, which the read-back must catch.
  A new case covers False on an equal value. Fixture result after the change: 120/120 + v2.1 30/30 on v2.2.1.
- L5–L9 not run in attempt 1.

**Attempt 2 (`out/run-20261207-192744/`, kept): no state change.** After the Resolve restart for v2.2.1 the v2.2 `fuscript`
processes (22782/22786) were still running. The new bridge refused to start (single-instance guard: pid "cannot be checked" in
the sandbox), and the orphan answered 500. The agent's attempt to send `stop` was denied by its permission layer; the founder
ended the orphans. The runner now aborts when the probe fails.

**Attempt 3 (`out/run-20261207-193301/`, kept): stopped at import.** Asset ids were global (`F1`…), so they collided with attempt
1's registry entries. Fixed: ids carry the run stamp (`F1-<stamp>`), checked by two dry runs on one root. Projects
`CW-W3A-A/B-20261207-193301` exist and are empty.

**Attempt 4 (`out/run-20261207-193901/`): L1–L9 pass** (bridge v2.2.1).
| ID | Result | Evidence (run folder) |
|----|--------|----------|
| L1 | Pass | Resolve 21.0.3.7, bridge 2.2.1; v2 hashes unchanged in both folders |
| L2 | Pass | 403 unregistered, 409 not-open; project B stays open (`results.json`) |
| L3 | Pass | `l3_readback.json`: frame counts exact, audio presence, orientation; F4 VFR read as 24 fps (average) |
| L4 | Pass | `l4_primitives.json`: add_track ×2, place V/A/both, overlap 409, trim/split/move by replacement (no `setter_returned_false`, identity changed and disclosed), remove without ripple (gap left) and with ripple (cross-track shift, above), playhead |
| L5 | Pass | `l5_gui_diff.json`: founder trim of F2 (end 150→140, source_end 89→77 on V1 and A1) and F4 clip colour (V1 and A1); stale request 409; targeted `place_clip` at the end added exactly V1+A1 F6, every other item unchanged |
| L6 | Pass | identical retry → `replayed`, revision unchanged |
| L7 | Pass | `render_*.json`, `content_*.json`: 1920×1080 (387 frames, 25 fps, audio) and 1080×1920 pass `verify_export.py` and the content checks (30 and 36 samples, 0 failed); published to `~/Movies/CW-W3A/deliverables`. **Both are fit (letterbox/pillarbox), not reframe**: portrait F3 is pillarboxed in 16:9, landscape clips letterboxed in 9:16 |
| L8 | Pass | fixture sha256/size/mtime unchanged |
| L9 | Pass (2nd try) | 1st try failed: the pre-restart bridge (pid 23496) survived the quit, the new one refused to start, the orphan answered 500 (`calls.jsonl`, `bridge.log` copied into the run folder); phase 3's `stop` ended it. After one more Scripts click: project reopened by registry id, both revisions equal the pre-quit ones |

**Runner defect during attempt 4 (disclosed):** phase 2's result recorder crashed on tuple keys **after** the stale and targeted
L5 requests had been sent, leaving `results.json` truncated mid-L5. The truncated L5 entry was removed (backup kept outside
the repo), and phase 2 was made resumable: on resume it reads the kept snapshots and the logged L5 responses from `calls.jsonl`
and does **not** resend them. L5 was scored from those original responses; L6–L8 ran normally.

**Live findings beyond the criteria:** (1) `SetProperty` returns False when the value is already equal; (2) a ripple delete
moves items on all tracks; (3) bridge `fuscript` processes outlive Resolve: every restart needs the old bridge stopped (`stop`
before quitting, or by the founder) before the new click; (4) `AppendToTimeline` returns one item for a linked V+A placement.
Housekeeping left for the founder: test projects `CW-W3A-A/B-*` for runs 190028, 193301, 193901; `cw_bridge_w3a.py` in both
Scripts folders; renders in `~/Movies/CW-W3A`.

## Live run instructions (founder)
Approve, or not, these four items: **(1)** copy `experiments/008-editing-engine/cw_bridge.py` into both Resolve Scripts/Utility
folders (where v2 is installed) as a new file `cw_bridge_w3a.py` (the v2 files stay as they are); **(2)** live mutations in **new** projects `CW-W3A-A-…` and
`CW-W3A-B-…` only; **(3)** copy the six synthetic exp 004 fixtures (1.3 MB) to `~/Movies/CW-W3A/media` (read-only); **(4)** two
renders of about 17 s. No founder footage.

Then:
1. `python3 experiments/008-editing-engine/run_live.py prepare`
2. Open Resolve with no project of your own open (the project manager or Untitled is fine). Click **Workspace ▸ Scripts ▸
   cw_bridge_w3a** once.
3. `python3 experiments/008-editing-engine/run_live.py phase1`. It stops for you.
4. **Your GUI edit** in project `CW-W3A-A-…`, timeline **`main`** (Edit page): (a) drag the **right edge of the 2nd clip** (F2,
   green) about 10 frames to the left; (b) right-click the **4th clip** (F4, orange) ▸ Clip Color ▸ **Orange**. Nothing else.
   Leave the project open.
5. `python3 experiments/008-editing-engine/run_live.py phase2`
6. Quit Resolve (check no `fuscript` survives; end it if it does), relaunch it, click **cw_bridge_w3a** once, then `python3 experiments/008-editing-engine/run_live.py phase3`.
Evidence goes to `experiments/008-editing-engine/out/run-*/`. Afterwards the agent fills in L1–L9 and the inventory's live
column from those files only.

## E. Integration design (smallest reliable architecture; proposed, not built)
```
CW app (cw/server.py, SQLite)                         Resolve (authoritative timeline + renderer)
 ├─ editing records: request, revision seen,  ──HTTP──▶ cw_bridge v2.2 (loopback, token, one click per session)
 │   op, result, pre-snapshot pointer, status          ├─ registry (bridge project id ⇄ Resolve project uid)
 ├─ verified snapshots (immutable, by revision)  ◀──── ├─ journal (request id → result) + state/pre/
 └─ Production Office task / delegation link           └─ staging → publish.py → deliverables
```
- **Read authoritative state:** the surface renders the latest bridge `snapshot` (tracks, items, gaps, link groups). CW stores
  each snapshot it showed, keyed by revision, as evidence. It is never replayed to rebuild a timeline.
- **Submit targeted operations:** one bridge op per user gesture, with `expected_revision` = the revision on screen and a new
  `request_id`. Native ops (place, remove, link, add track, playhead) are offered directly. Trim/move/split are offered only as
  an explicit **"replace item"** action with the `unprotected_attributes` disclosure, and are disabled for items whose detectable
  state blocks replacement. Otherwise the surface hands the gesture to Resolve's GUI.
- **Display conflicts:** a 409 shows `readback.diff(shown, current)`: who changed what, by item and field, plus the uncovered
  areas, and offers "reload and reapply". A `needs_reconciliation` result locks the surface for that project until the
  founder inspects the `reconcile` report (with pre-snapshot pointers) and acknowledges it.
- **Refresh after external manual changes:** poll `snapshot` (cheap) while the surface is open and the bridge is idle. When the
  revision changes, show the diff. No push channel exists in the API.
- **Workspace isolation:** each bridge project id is recorded against exactly one CW workspace and project. CW refuses a bridge
  call whose project belongs to another workspace (the same `_scope` rule as today). Media comes only from that workspace's
  storage.
- **Production Office and creative authority:** an editing request may name a production task (as W2-B bridge requests do). A
  locked or approved deliverable revision makes later edits a new revision that needs founder review. An editing op from a
  delegation is limited to the delegated operations (D1, code-enforced). Silence is never approval.
- **Conversation-first:** the Creative Partner may *propose* a list of these ops. Each runs only on explicit founder acceptance
  and through the same request/revision path. W3-A builds none of this.

## Architecture decision needed (founder)
D7 asks for direct manipulation with targeted revision that preserves unrelated edits. Measured against the documented API:
- **Feasible now through Resolve:** inspection, readback and diff of human edits, placement, removal (with and without ripple),
  linking, tracks, playhead, renders.
- **Not feasible as targeted, fully preserving operations:** trim, move and split of existing items (no API). Options:
  **(a)** the CW surface keeps trim/move/split in Resolve's own GUI and reads the result back (D7 is met by Resolve's UI, and CW
  does readback and conflicts); **(b)** CW offers explicit, disclosed item replacement for eligible items only, as built and
  fixture-tested here; **(c)** whole-timeline interchange (FCPXML/OTIO export → edit → `ImportTimelineFromFile`), which
  creates a **new** timeline and loses Resolve-only state. That is destructive reconstruction, so not recommended as an
  editing path; **(d)** reconsider the engine for W3-B+. Recommendation: **(a) + (b)**. Live L4 showed replacement working for
  eligible items (identity changes; unobservable state is not carried), so (b) is viable only as an explicit, disclosed action.

## W2-B residual limitations (recorded for later work, not addressed in W3-A)
- Upstream drift: material change after handoff is identity-based (versions, revisions, hashes), not semantic, and an upstream
  revision after the work package is built is detected only at handoff/approval.
- Conversation–task integration is incomplete: the conversation path has no production-task link; only bridge requests can name
  a task.
- Resource warnings: 42 "unclosed database" and 8 "unclosed file" warnings remain in the full run (earlier tests' sqlite
  handles; subprocess pipes in `cw/analysis.py` and experiment 005).
- Fixed relevance map in work packages; bridge for plan responsibilities only.

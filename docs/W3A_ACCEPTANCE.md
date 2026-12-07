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

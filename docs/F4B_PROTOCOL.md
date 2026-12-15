# F4-B Real-footage validation protocol (prepared in F4-A, session 64; NOT approved, NOT run)

Purpose: find out whether footage → inspection → assembly → manual edit → render survives real camera files. It tests the workflow,
not creative quality, and no AI. Everything built so far has only met synthetic clips. This file holds no real-footage result.
Criteria below are fixed before the run. A change after the first clip is inspected needs a new, dated version of this file.

## 1. Approvals needed from the founder, each on its own
1. **Files:** the named clips may be used for this test and kept in the workspace media folder.
2. **Resolve changes:** one new, isolated Resolve project, its imports, timelines and one manual edit.
3. **Render:** at most two renders (one landscape; one vertical only if planned).

## 2. Clips
**Minimum useful set: 4 clips, 10–60 s each, at most 2 GiB each and 6 GiB together.** Clips the founder filmed and owns. No client
material, and no identifiable person who has not agreed.

| # | Must have | Why |
|---|---|---|
| R1 | Landscape phone clip with speech or a clap | Phone variable rate, rotation metadata, sync can be judged by ear |
| R2 | Portrait phone clip | Display orientation, vertical output |
| R3 | Clip from another device or rate (camera, or phone at 24, 50 or 60 fps) | Mixed rates on one timeline |
| R4 | Clip with no audio track, or HEVC | Missing audio or a second codec |

Useful extras, one clip can cover several: 4K, HDR or Dolby Vision, 29.97 fps, HEVC 10-bit, longer than 3 minutes, slow motion. Report any
property no clip had as **not tested**.

## 3. How the files arrive
- The founder **copies** (does not move) the clips into `~/Movies/CW-W3B/media/<workspace id>/`. The Editing studio shows the folder.
  File names: letters, digits, `-`, `_`, `.`; ending `.mp4` or `.mov`.
- The originals stay in the founder's own storage. Before the copy, the founder keeps a second copy elsewhere.
- Nothing else is searched or opened. Nothing leaves this computer. No clip, frame, thumbnail, screenshot of footage, location tag or
  file name is committed; evidence uses `R1`…`R4`, technical properties and hashes.
- After the review the founder decides whether to keep the copies. Content Warrior does not delete them.

## 4. Limits
- One heavy operation at a time: no analysis or inspection during a render. Other heavy apps closed.
- Start only when memory pressure is normal, at least 20 GiB of disk is free, and swap use is under 2 GiB.
- Inspection limits are those of F4-A N5. Render limit: 10 minutes each. Session limit: 90 minutes.
- Local rendering uses power and makes heat. No claim is made about either.

## 5. Resolve
- Resolve 21 (free, App Store), opened by the founder; the installed bridge `cw_bridge_w3b.py` v2.3.1, unchanged; one Scripts-menu click.
- One new project created by the bridge. No existing project is opened or bound.
- The bridge cannot list other Resolve projects, so it cannot prove they are unchanged. It only ever addresses the bound one.

## 6. Steps and pass criteria (one attempt each; every failure kept)
| Step | Do | Pass |
|---|---|---|
| S0 | Record sha256, size and mode of every copied clip | Recorded before anything opens them |
| S1 | Inspect each clip | Every clip gives a result or a stated reason. Size, duration, rate, rotation and audio agree with macOS QuickTime *Show Movie Inspector* (duration ± 0.1 s, the rest equal) |
| S2 | Import into the new project | Each clip has one media pool item. Resolve's frame count and the file's differ by ≤ 1, or the gap report shows the conflict |
| S3 | Plan 4 shots with durations and one output; link 3, leave 1 without footage | The gap report shows exactly the missing shot. Each other status is one the founder agrees is technically right |
| S4 | Assemble | New timeline, segments in plan order. The timeline check reports no difference except the missing shot |
| S5 | Watch each clip in Resolve's viewer | Upright, correct shape, sound where the file has sound. Founder judges R1's sync at the start and at the end |
| S6 | Founder trims one clip, moves one and adds a title, in Resolve | *Read Resolve and compare* reports each of the three, and nothing that did not change |
| S7 | One targeted change from the studio on an untouched clip | The three manual edits are identical before and after (position, range, title) |
| S8 | Mark one difference as intended; edit it again | The mark holds until the second edit, then lapses |
| S9 | Render once (1920×1080) | All W3-B checks pass. Founder plays the file from start to end: picture, order, sound and sync are as in Resolve |
| S10 | Close and reopen the Resolve project | The timeline is still editable, and its revision equals the last one read |
| S11 | Repeat S0's hashes | All identical |

**Pass:** S0–S11 pass. **Partial:** S0, S1, S7, S10 and S11 pass and another step fails with its cause recorded.
**Fail:** any of S0, S1, S7, S10 or S11 fails.

## 7. Stop at once, keep the evidence, change nothing further
- A clip's hash, size or mode changed.
- The bridge reports an uncertain outcome, or a manual edit is lost or altered.
- Resolve shows another project as current, or crashes.
- Memory pressure is critical, or swap grows by more than 4 GiB, or less than 10 GiB of disk is free.
- A clip shows something the founder did not mean to share.
- A time limit is reached.

A failed step is not repeated in the same session, and criteria are not changed to fit a result.

## 8. Not covered
Creative quality, AI editing, colour accuracy, long projects, more than 4 to 6 clips, phone delivery, client material. Sync is judged by
the founder on R1 only; Content Warrior does not measure it. One pass on one set of clips does not show that all cameras work.

If no footage is available, F4-C (moodboards) does not depend on this and can go first.

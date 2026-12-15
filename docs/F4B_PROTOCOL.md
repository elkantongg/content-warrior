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

---

# Amendment 1 (2026-12-15, session 65, F4-B.0; before any Resolve work; NOT approved, NOT run)

The text above is the original and is unchanged. Where the two differ, this amendment applies. It follows the read-only preflight
(`docs/F4B0_ACCEPTANCE.md`, `evidence/f4b0/preflight.json`) and the independent review. No criterion is removed or made easier; the
properties that the real clips lack are moved to *not tested*. Approval 1 (§1) covers inspection only so far; the copy in M2 still needs a yes.

## M1. Clips
| Protocol | Preflight id | Measured | Role |
|---|---|---|---|
| R1 | C11 | Landscape 640×352, 30 fps constant, 14.3 s, H.264, mono AAC | Claps: sound and picture together |
| R2 | C01 | Portrait 1072×1920, 30 fps constant, 13.1 s, H.264, stereo | Portrait in a landscape timeline |
| R3 | C02 | Portrait 1072×1904, about 60 fps (2 of 439 intervals are longer), 7.3 s, H.264, stereo, no colour tags | Mixed rate; slight timing irregularity |
| R4 | C05 | Landscape 1280×720, 30 fps constant, 19.0 s, H.264, stereo | Third size; the trim and move target |
| X1 (optional) | C12 | Landscape 3840×2160, 30 fps, 14.3 s, **derived: upscaled from R1** | Handling of a large frame only |

- The preflight rule chose R1 and R3. R2 and R4 are the builder's addition: the session needs several separate clips to link, trim, move and
  leave untouched. They add sizes, no new P8 property.
- R3 is shorter than the 10 s of §2. It is kept because it is the only clip with another rate.
- **No clip can be shown to be an untouched iPhone file.** None has camera tags; all are H.264 MP4 at modest bit rates; two carry a
  re-encoder's tag. A pass therefore says nothing about iPhone originals.
- **Not tested, because no clip has it:** untouched iPhone MOV, HEVC, HDR or Dolby Vision, 10-bit, native 4K, rotation metadata, no audio
  track, strongly variable rate, 24/25/29.97 fps, slow motion. X1 is never evidence for any of these.
- **Optional, recommended:** one untouched iPhone clip (O1), 10–30 s, sent by AirDrop with *All Photos Data* on, or by cable. It goes through S0–S2 first.
  It is needed before anything is said about iPhone originals, not for the rest of this protocol.

## M2. Files and privacy (replaces the evidence sentence of §3)
- The copies are named `R1.mp4` to `R4.mp4` (and `X1.mp4`, `O1.mov`). The originals are not touched.
- Full hashes, exact sizes, names and dates stay in `~/CW-F4B/` on this computer. The repository gets ids, technical properties, pass or
  fail, and one hash of the local record. A test scans the committed evidence.
- No screenshot of Resolve, the studio or a clip is committed, because each can show footage or names. Bridge logs and database copies
  stay local.
- The founder confirms before the copy that everyone recognisable in the clips has agreed. The builder has not seen the pictures.

## M3. Resources (adds to §4 and §7; stricter)
- Before every step S1–S10: `preflight.py ready`. A problem stops the step from starting.
- During a Content Warrior inspection or render the readings are taken continuously by code (F4-B.0 K1, K2). Elevated pressure, not only
  critical, stops it. A stopped render gives no deliverable.
- **Not watched by code:** importing, playing, scrubbing or anything started in Resolve itself. There the founder stops on heat, fan noise,
  stutter or a system warning, and the builder takes a reading after each step.
- One heavy operation at a time is enforced inside Content Warrior only. The founder renders nothing by hand and keeps other heavy apps closed.
  X1 is imported last, alone.
- A fresh restart of the Mac before the session is recommended.

## M4. Steps, made exact
Timeline 1920×1080 at 30 fps. Plan: **five** shots with durations and no total length: one linked to each of R1–R4 and one with no footage.

| Step | Change |
|---|---|
| S1 | As written. QuickTime's rate is compared with the average rate. For R3 the state must be *variable* |
| S3 | Expected before the run: shot 5 `no_footage`; the other four `format_review` (R1 and R4 smaller than the output, R2 and R3 portrait, R3 also variable). Any other status is a finding and is explained |
| S4 | The timeline check must give **no difference**. Shot 5 is listed as *could not be checked* (untraceable), **not** as missing, because no footage was ever linked. The result reads "not everything could be checked" |
| S4b | New: the founder deletes one linked clip in Resolve and reads again: it is reported as **missing**. The founder undoes it with Resolve's Undo and reads again: the report equals S4's |
| S5 | Sync is judged on R1 at **every clap**. Slow drift over longer takes is not tested |
| S6 | Trim R4, move R2, add one title. The trim and the move are reported for the right shots. The title is reported as an item with a position only |
| S6b | New: the founder splits R4 and removes a middle piece: *leaves out source frames* is reported. Undone as in S4b |
| S7 | The change is made on R3. Position, range and enabled state are compared by code. **The title's words and look, sound levels, effects and transitions cannot be read by the bridge: the founder compares them by eye**, and the result says which part was checked how |
| S8 | As written. The mark is sent with the revision on screen |
| S9 | `Stop after` = 600 s. Verification has its own total limit of 600 s |
| S10 | Timeline id **and** revision equal the last ones read |

**Identity.** At S4, S6, S7, S9 and S10 the record holds the binding, timeline name, Resolve's timeline id, revision and *reading verified*. The
rendered revision must equal the last one read. *Reading verified: no*, or another timeline id, fails the step.

**Ambiguity.** Each shot uses its own file, so no shot may be *ambiguous*. If one is, S4 fails.

S4b and S6b count as part of S4 and S6 for pass, partial and fail in §6.

## M5. If a render does not end normally
| What happened | What the code does | What is done |
|---|---|---|
| Time limit, resource stop or Cancel | The bridge stops the job. Recorded as failed or cancelled, with the reason. No deliverable | S9 is failed. No second try in this session |
| No answer from the bridge | A stop request is left for that render. Editing is blocked until it is reconciled | Look at Resolve's Deliver page. If it still renders, the founder presses Stop. Then *Inspect* and *Acknowledge* in the studio |
| Content Warrior stops during a render | At the next start a stop request is left and the operation is marked uncertain. Until then only the bridge's time limit holds | As above |
| Resolve stops responding or crashes | The answer is lost, as above | The founder decides whether to force-quit. The builder stops no process of Resolve. Evidence is kept and the session ends |
| Verification too slow or wrong | Recorded as failed. The staging file is kept, never offered | S9 is failed |

## M6. What a pass would and would not show
A pass shows that these four compressed clips survive this workflow once. It does not show support for iPhone originals, HEVC, HDR, native
4K or longer projects, and no edit that the bridge cannot read is verified by code.

## M7. Approvals still needed, word for word
1. **Copy:** "Copy R1–R4 (C11, C01, C02, C05) into a new test workspace." Optionally "and X1", "and O1".
2. **B:** "Create one new, isolated Resolve project and run S2–S8 and S10."
3. **C:** "Render once, S9."

---

# Amendment 2 (2026-12-15, session 65, F4-B.1; before any copy or Resolve work)

Amendment 1 and the original text above are unchanged. Independent review accepted F4-B.0 (`d4cf521`).

- **Approvals (founder):** everyone recognisable in R1–R4 has agreed. Copy R1–R4 into a new test workspace: **yes**. Approval B, one new isolated
  Resolve project, S2–S8 and a preliminary S10: **yes**. X1 and O1 were not approved and are not used. **Approval C (render, S9): no.**
- **Restart exception (replaces the last point of M3):** no restart is needed while every start limit passes. Chrome and its session stay open and are
  never closed by the builder. If a limit fails, the builder names it and proposes the least disruptive remedy; the founder decides.
- **Readings:** right after Resolve opens and before every later step. Elevated or critical pressure, thermal level above 0, swap above 2 GiB, less than
  20 GiB free or an unreadable value stops the run before the next step. Nothing is retried to get past a limit.
- **Preliminary S10:** the project is closed and reopened after S8, without a render. It passes when timeline id and revision equal the last ones read
  and the timeline is still editable. The full S10 belongs to the session with S9.
- **Result words:** with S9 not run, this session ends as *passed up to the render boundary*, *partial* or *failed*, never as a pass of F4-B.
- **Order:** S0 and S1, readings, founder opens Resolve and the bridge, S2–S4b, S5 and S6–S6b with the founder, S7, S8, preliminary S10, S11.
- The outstanding findings of the independent review are kept for resolution before F4-B.2 (render). Their text is not in this repository; the founder
  supplies it before F4-B.2 is planned.

# Amendment 3 (2026-12-15, session 65; before any copy or Resolve work)

Found while the driver was written: the studio refuses to trim, move or split a clip whose rate differs from the timeline (W3-B rule: the exact frame
mapping is unverified). R3 (about 60 fps) therefore cannot carry the S7 change that Amendment 1 gave it. Nothing had been run.
- **S7** is made on **R1**, which the founder does not edit: its end is trimmed by 15 frames. First the same change is asked for on R3 and must be
  **refused with nothing changed**. The rest of S7 is as written.
- **S8** marks R1's *shorter* difference with the revision on screen. The second edit is another 15-frame trim of R1 from the studio.
- **Ranges fixed now** (source frames): shot 1 R1 0–420 (14 s), shot 2 R2 30–120 (3 s), shot 3 R3 0–180 (3 s), shot 4 R4 60–240 (6 s), shot 5 no footage (2 s).
- **Founder's S6 edits:** trim the end of R4, drag R2 to free space after the last clip on V1, add one title on V2. Sizes are the founder's choice, at
  least 10 frames.
- **S1** is first checked with macOS `avmediainfo` (the same Apple framework as QuickTime). That is extra; the QuickTime comparison stays the criterion.

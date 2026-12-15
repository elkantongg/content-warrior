# F4-B.0 Real-footage preflight: rules, criteria and results

Baseline `a1e919e`. Everything above **Results** is written and committed **before code and before any clip is opened**. Before this was
written the builder had seen only the folder listing (names, sizes, dates) and the current resource readings.

## 1. Decisions recorded (independent architectural review, session 65)
- **F4-A is accepted for synthetic functionality**, including the corrected test expectation and the schema changes in existing tests.
  Real footage and live Resolve remain unvalidated.
- **Approval A is granted:** read-only technical inspection of twelve named files in one named folder. No copy, move or change.
- **Approval B (Resolve project) and Approval C (render) are not granted.** This milestone stops before both.
- No inference, download, install, spend, transfer, client data, Resolve launch or render. No footage or frame is committed.

## 2. Inspection rules (P)
- **P1 Scope.** Only the twelve named files are opened, for reading. Anything else in the folder is counted, not named or opened.
- **P2 Method.** F4-A's inspector functions: hash, container headers, video packet timestamps (N2, N5, N7, N9, N10). No picture or sound is
  decoded, so nothing is known about what a clip shows.
- **P3 Start and stop.** Start needs all of: memory pressure normal, thermal level 0, swap use ≤ 2 GiB, free disk ≥ 20 GiB, no other
  media process of this project. While a file is read, the readings are taken at least every 0.5 s. Pressure above normal, thermal level above
  0, swap growth above 1 GiB, free disk below 10 GiB or an unreadable value stops the run. Unread files stay *not inspected*.
- **P4 One file at a time**, once each. Size, dates, mode and file number are compared before and after.
- **P5 Origin class.** `derived`: the founder says so. `original_candidate`: the container carries the camera's own make, model or
  software tags and no re-encoder tag. `re_encoded`: an encoder tag of a known re-encoding tool. Otherwise `undetermined`. Tags are an
  indication, not proof. A derived clip is never evidence for native 4K, HEVC or HDR.
- **P6 Privacy.** Names, paths, dates, places, device tags, hashes and exact byte counts stay in a local folder outside the repository.
  Committed evidence has the ids `C01`–`C12`, rounded sizes, technical properties, *whether* a location tag exists, and one SHA-256 of the
  local record, so that the local record can later be shown unchanged.
- **P7 Suitability for F4-B.** *Suitable*: readable, video and duration known, at least 3 s long, rotation a multiple of 90°, size within
  the bridge's and the app's limits. Anything else is stated with its reason. Short clips are stated, not hidden.
- **P8 Selection.** Non-derived, suitable clips only. The set has the clip with claps, then the smallest number of clips (at most 4) that
  covers the most of: landscape, portrait, two different frame rates, sound, no sound, variable rate, two resolutions, second codec, HDR.
  Equal sets: the smaller total size. The derived clip is listed separately. A property no clip has is *not covered*.

## 3. Corrections to F4-A/W3-B code (K), narrow
- **K1 Continuous stop.** While an inspection reads, memory pressure is re-read at least every 0.5 s. A level above the starting one, or an
  unreadable one, refuses the inspection; nothing is stored.
- **K2 Render guard.** A render starts only with normal pressure, thermal level 0 and ≥ 20 GiB free. From then until verification ends,
  readings are taken every 2 s. It stops on: pressure above normal, thermal level ≥ 2, swap growth > 4 GiB, free disk < 10 GiB, or a
  reading that cannot be taken. Stopping uses the bridge's existing cancel file. A stopped render has its reason stored and never
  becomes a deliverable, even if the file was finished. No sampling happens outside a render.
- **K3 One heavy operation.** A render is refused, with nothing sent, while an inspection, upload check, analysis or source-frame decode
  runs. During a render an inspection, an upload check and a source frame are refused, and an analysis waits.
- **K4 Deadlines and recovery.** Verification of a render has one total limit of 600 s. If the bridge's answer is lost, or Content Warrior
  restarts during a render, a cancel request is left for that render, and the operation needs reconciliation as before.
- **K5 Matching.** A timeline clip is *ambiguous* when two shots fit equally, or when it fits no shot exactly (1 frame) and overlaps more
  than one. An ambiguous shot is *unknown*, never *matches*, and differences that rest on it say so.
- **K6 Discontinuous ranges.** The pieces of one shot are compared as pieces. New differences: source frames missing between pieces
  (> 1 frame), source frames used twice (> 1 frame), and pieces in another order or with another shot between them.
- **K7 Missing or untraceable.** A shot is *missing* only if its footage is known and no clip on the timeline could be it. With no linked
  footage, or when the timeline holds media that Content Warrior cannot identify, it is *untraceable* and listed as unknown.
- **K8 Snapshot identity.** A report names the binding, timeline, Resolve's timeline id and revision it was computed from. A live read
  reports on exactly the snapshot it got. The stored snapshot's hash is recomputed. A mismatch, or a timeline with the assembly's
  name but another id, is listed as unknown. A mark sent with another revision than the current one is refused.
- **K9 Stated limits.** The report lists what is never compared: title text, audio level and audio edits, transitions, effects, speed,
  grades, transforms. Nothing is said to be unchanged because it was not reported.

## 4. Acceptance criteria
| ID | Criterion |
|----|-----------|
| B0 | These rules are committed before code and before any file is opened. Older modified evidence files are not staged. |
| B1 | All twelve files have every property of the founder's list, or a stated reason. Size, dates, mode and file number are unchanged. |
| B2 | Start and stop readings are recorded for every file; P3 held, or the run stopped. |
| B3 | Selection follows P8, with the covered and the uncovered properties listed. |
| B4 | A test fails if committed evidence of this milestone has a clip name, a home path, a full hash of a clip, a date of a clip or a place. |
| B5 | K1–K4 each shown by tests with simulated readings on synthetic media and the FAKE Resolve, including a late stop after the file was finished. |
| B6 | K5–K9 each shown by tests on simulated snapshots; every F4-A timeline case still gives its earlier result unless K5–K7 changes it, and each such change is listed. |
| B7 | The F4-B protocol is amended at its end with a date; its original text is byte-identical. No criterion is removed or made easier. |
| B8 | Full regression and `autoeval` run one after the other. Every failure and every changed existing test is listed. |
| B9 | No Resolve launch, project, render of footage, copy of a clip, inference, download or install. |

## Results (session 65, 2026-12-15)
Criteria commit `120eced`. Builder's results, waiting for independent review. Evidence: `evidence/f4b0/`. Full local record:
`~/CW-F4B/preflight/`.

### Clips
| Id | Length | Shown size | Rate (nominal / average) | Rate state | Video | Audio | Colour tags | Origin | MB · Mbit/s |
|---|---|---|---|---|---|---|---|---|---|
| C01 | 13.1 s | 1072×1920 portrait | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 10.8 · 6.62 |
| C02 | 7.3 s | 1072×1904 portrait | 60 / 59.936 | variable (2 of 439 intervals) | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | none | re encoded | 6.3 · 6.9 |
| C03 | 6.0 s | 720×1280 portrait | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 2.4 · 3.25 |
| C04 | 101.1 s | 720×1280 portrait | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 37.9 · 3.0 |
| C05 | 19.0 s | 1280×720 landscape | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 7.3 · 3.07 |
| C06 | 22.4 s | 1280×720 landscape | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 8.8 · 3.15 |
| C07 | 6.8 s | 1280×720 landscape | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 2.7 · 3.21 |
| C08 | 4.5 s | 1280×720 landscape | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 1.9 · 3.44 |
| C09 | 4.2 s | 352×624 portrait | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 1 ch | none | re encoded | 0.4 · 0.84 |
| C10 | 5.8 s | 1280×720 landscape | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 2 ch | BT.709 | undetermined | 2.3 · 3.1 |
| C11 | 14.3 s | 640×352 landscape | 30 / 30 | constant | H.264 High, 8-bit | AAC 44.1 kHz, 1 ch | BT.709 | undetermined | 1.3 · 0.74 |
| C12 | 14.3 s | 3840×2160 landscape | 30 / 30 | constant | H.264 Constrained Baseline, 8-bit | AAC 44.1 kHz, 1 ch | BT.709 | derived | 47.1 · 26.28 |

- All twelve: one video and one audio stream, MP4, 4:2:0, stored upright with **no rotation metadata** (shown as stored), no location tag, no
  device tag. Sound and picture start together in the headers; the sound ends 0 to 63 ms before the picture.
- **No clip is shown to be an untouched camera file.** `undetermined` clips have none of the tags an iPhone original normally carries, and their
  44.1 kHz sound and low bit rates fit an exported or shared copy. `re encoded` clips carry the tag of a re-encoding tool. This is an indication.
- C12 is derived (founder) and upscaled from C11. It is not evidence for native 4K, HEVC or HDR.
- HDR cannot be judged for C02 and C09 (no colour tags). The others are tagged BT.709, standard range.
- Suitability (P7): all twelve. Longest side, length and shape are within limits. What they show was not looked at.

### Selection
- **The rule (P8) gives two clips: C11 and C02.** Covered: landscape, portrait, two rates, two sizes, sound, variable rate.
- **The builder recommends four: C11, C01, C02, C05.** C01 and C05 add no P8 property. They are there because the protocol needs separate clips to
  trim, move and leave untouched. C12 is an optional, separate test of a large frame.
- **Not covered by any clip:** untouched iPhone file, HEVC, HDR, 10-bit, native 4K, rotation metadata, no audio track, 24/25/29.97 fps, strongly
  variable rate. C02's irregularity is two intervals of 18.3 ms among 16.7 ms.
- One untouched iPhone clip is recommended, not required (`docs/F4B_PROTOCOL.md` M1).

### Resources
Before and after every file: pressure normal, thermal level 0, swap 1.53 GiB, 207 GiB free. Each file took 0.08 to 0.17 s, less than the
0.5 s interval, so **no reading fell inside a file**; the stop during a read is shown by tests only. One file at a time.

| ID | Result |
|----|--------|
| B0 | Pass |
| B1 | Pass. 12 of 12; size, dates, mode and file number unchanged |
| B2 | Pass, with the limit above |
| B3 | Pass. The two added clips are outside the rule and labelled so |
| B4 | Pass. On the founder's computer the test also checks the real names from the local list |
| B5 | Pass |
| B6 | Pass. Changed F4-A outcomes: see below |
| B7 | Pass. Amendment 1 is appended; no original line changed |
| B8 | Pass. Regression **611/611** in one run (586 s; 591 earlier tests + 20 new). `autoeval` **66/66** (315 s), run afterwards. No existing test was changed |
| B9 | Pass |

**What changed in code:** `cw/resources.py` (new), `media.py` (gate), `editing.py` (guard, one verification limit, stop request on a lost answer or
restart), `footage.py` (pressure re-read), `timeline_check.py` (K5–K9), `footage.js` (one line of text, revision sent with a mark). No schema change.

**F4-A outcomes that changed on purpose**
- Two shots with the same frames: *unknown* with a reason, no longer *matches* with a note.
- A shot split with a hole, a repeat, swapped halves or another shot in between is now reported.
- A shot not found while Resolve holds media that Content Warrior cannot identify: *unknown*, no longer *missing*.
- A render is refused while another media operation runs. Before, it waited or ran beside it.

**Found while building**
- Readings were first stored as a studio event. The database allows only fixed event kinds, so the write failed after the render. They are now
  kept in the operation's result. The failing run is `dev1.txt`.
- Three expectations in the new tests were wrong (which refusal comes first during a render, a piece that jumps back counts as a repeat, an
  outcome can be recorded only once). Rules and code were not changed for them.
- `test_a7_bounds_fail_closed` (F4-A) failed once: its stand-in program had not started within the test's 1 s limit. It passed alone 4 of 4 times
  and in both later runs of its file. Test unchanged.

**Limits**
- Elevated pressure stops a render. With Resolve open on 16 GB this may happen often; then the render is refused or stopped, not risked.
- The guard covers renders started from Content Warrior and file inspections. It does not cover Resolve's own work, imports, uploads or analyses.
  After a Content Warrior crash, only the bridge's time limit holds until the restart.
- Stopping needs the bridge to see the cancel file. This was shown with the FAKE Resolve only.
- Readings are what macOS reports. They do not show that the computer stays cool.
- *Media that cannot be identified* relies on what Resolve returns for titles and foreign clips. Not yet seen live.

**Stopped here.** Copying the clips, approvals B and C, and the live session wait for independent review and the founder.

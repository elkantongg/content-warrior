# F4-B.1 Real footage in live Resolve, up to the render boundary: results

Protocol and criteria: `docs/F4B_PROTOCOL.md` with Amendments 1–3. Driver: `experiments/013-real-footage-live/`. Evidence: `evidence/f4b1/`.
Names, paths, hashes, the test database and bridge answers stay in `~/CW-F4B/live/`.

**Overall: FAILED under the original criteria, because S1 failed (§6: "Fail: any of S0, S1, S7, S10 or S11 fails").** The independent reviewer authorised
the remaining non-render steps as **diagnostic validation**. Their results do not change this classification.

| Step | Result |
|---|---|
| S0 | **Pass**, accepted by the independent review |
| S1 | **Fail.** R1, R2, R4 agree with QuickTime. R3: height 1905 against 1904, rate 59.56 against 59.936 fps |
| S2 | **Pass** (diagnostic). New project, four media pool items, Resolve 21.0.3.7 frame counts equal the files' (430, 393, 440, 570) |
| S3 | Shot 5 alone is `no_footage`, as required. **Finding:** the other four were `not_inspected`, not the expected `format_review`; see below. The founder's agreement is open |
| S3, second inspection | The four are `format_review` for the expected reasons. Recorded apart; it does not replace S3 |
| S4 | **Pass** (diagnostic). No difference; only shot 5 could not be checked; plan order kept; reading verified |
| S4b | **Pass** (diagnostic). The founder deleted R2: shot 2 reported as missing, the 3 s gap reported, nothing else; shot 5 stays *could not be checked* |
| S4b undo | **Pass** (diagnostic). Report and revision equal S4's |
| S5 | **Not passed.** In the assembled timeline all four clips sound choppy, R1 and R3 worst. All four are upright and correctly shaped; R1's claps appear in sync. See below |
| S6 | **Pass** (diagnostic). The trim, the move and the title are each reported, and no unchanged clip. See below |
| S6b | **Pass** (diagnostic). *Leaves out 30 source frames* reported for shot 4, with the new gap. R4 is now frames 600–660 and 690–766, picture and sound; exactly 1.00 s removed. All else the bridge reads is identical to S6 |
| S6b undo | **Pass** (diagnostic). Report and revision equal S6's |
| S7 | **Pass** (diagnostic). R3 (60 fps) was refused with nothing changed. R1 was then trimmed from the studio by 15 frames. All seven other items and the project settings read are identical; the title was unchanged by eye |
| S8 | **Pass** (diagnostic). A mark sent with an older revision was refused. The mark *intended* on R1's shorter length held, and lapsed after a second 15-frame trim. All else the bridge reads is identical |
| Preliminary S10 | **Pass** (diagnostic). Resolve's log shows the project left and loaded again. Timeline id and revision equal S8's; the four videos' items and the title keep their places and ids. The studio then added one empty video track (V3), so the timeline is still editable |
| S11 | **Pass** (diagnostic). All 8 files (four originals, four copies) have the hashes recorded at S0 |
| S9 | Not approved, not run |

S1 sources: size, rate, codecs, channels and colour are from QuickTime's Inspector, read by the founder and the reviewer. Precise lengths were not visible there; they
come from `avmediainfo` only (all within 0.1 s). Sound: see S5.

**End of the run.** Every step up to the render boundary has been run. No render request was sent to the bridge in this run. The result stays **failed** (S1), with S5 not
passed and its cause unresolved. Preliminary S10 covers closing and reopening the project only: no restart of Resolve before the comparison, and no exported file. The full S10 belongs with S9.
Regression was not rerun: no file in `cw/` or `tests/` changed in this run.
**Open:** whether the founder agrees that each S3 status is technically right.

## R3: why the tools disagree (header reading only, nothing decoded; `r_headers.json`)
**Height: established.** The file contradicts itself.
- The container says 1072×1905 in two places: track header and video sample description.
- The H.264 stream says 1072×1904: 1920 coded rows with 16 cropped. With this picture format rows can only be cropped in pairs, so the stream cannot express
  1905 at all.
- There is no pixel-shape, clean-aperture or rotation entry that would explain a difference between coded and shown size.
- QuickTime and `avmediainfo` show the container's value. ffprobe, and so Content Warrior, shows the stream's value.
- Content Warrior labels its value *container header*. **That label is wrong here**: it is the stream's value, and the contradiction is not reported.
- In R1, R2 and R4 both values are equal.

**Length: established.** Movie 7.339 s; video media 7.34117 s. An edit list starts the picture 0.036 s into the media, which is the reordering delay. This is 2 ms and
within tolerance.

**Rate: partly established.** 440 frames; 435 last 1500 ticks of 1/90000 s (60 fps) and 5 last 1635 or 1650.

| Method | fps |
|---|---|
| Most common, or shortest, frame length | 60.000 |
| First to last display time | 59.973 |
| Frames ÷ movie length | 59.954 |
| Frames ÷ sum of frame lengths (ffprobe, Content Warrior) | 59.936 |
| QuickTime, `avmediainfo` | 59.56 / 59.563 |

The irregular frame lengths are why the methods differ at all: the three constant-rate clips give 30 by every method. **How Apple gets 59.563 is not established**; none of the
methods above gives it. R3's rate is therefore not one number, and no tool is shown to be wrong.

**Who wrote the contradiction is not established.** The file carries a re-encoder's tag, which is an indication only. Nothing was re-encoded, replaced or corrected.

## S3: why four clips read as not inspected
After S1, each copy's change time moved to the minutes in which the founder had the clips open in QuickTime, and each carries macOS's
*last used* attribute. Content hash, size, date and file number are the same. So opening a clip in another app is the likely cause: Content Warrior
then treats its inspection as no longer confirmed (F4-A N8). That is safe and as designed, but in normal use every viewed clip must be inspected again.

## S5: choppy sound in R1 and R3 (cause not established)
Read-only checks. The sound was decoded in memory only; nothing was written, converted or played.

| Possible cause | Evidence | Reading |
|---|---|---|
| Content Warrior's assembly | One sound item per clip on A1, no overlap, linked, ranges as planned, no retime. Copies equal the originals | No fault found |
| Damaged source files | No decode error, no missing packet, no silent run over 1 ms, no 10 ms dropout, no isolated step, in any clip | No broken sound data found |
| Source quality | R1 is mono at only 32 kbit/s and peaks at +0.2 dBFS, so it can clip. R3 is 64 kbit/s stereo, like R2 and R4 | Possible for R1. Does not explain R3 by itself. Distortion already in the recording would not show in these checks |
| Rate conversion | All four clips are 44.1 kHz; the Mac's output is 48 kHz | Possible. The bridge cannot read Resolve's audio settings |
| Resolve playback | Resources normal afterwards; no reading exists from during playback | Possible. R3 also plays 60 fps on a 30 fps timeline |

The table above is the first reading, kept as written. The listening test that followed changes it:

| Where played | Sound (founder) |
|---|---|
| QuickTime: R1, R3 | Normal |
| Resolve, Media Pool source playback | Normal |
| Resolve, timeline `f4b-assembly` | All four choppy, R1 and R3 worst |

So the source files and their quality are not the cause in these tests. The fault appears in timeline playback. **Content Warrior's assembly is not cleared**: it made
the only timeline tested.

### Second reading: the isolated project's own file (a local copy, read only) and Resolve's log

| Area | Found | Reading |
|---|---|---|
| Timeline and bus | Stereo output, gain 0, one audio track, no stored mixer data | Nothing unusual visible. Bus and track formats are in Resolve's private format and are not decoded |
| Sample rate | Resolve reads all four sources as 44100 Hz, correctly. The timeline's own rate was not found in the file | 44.1 to 48 kHz conversion in the timeline stays possible. Source playback reaches the same 48 kHz speakers and is clean |
| Channels | R1 mono, the others stereo, as in the files. Each clip has one linked sound item | No wrong mapping visible. Mono cannot explain R2–R4 |
| Time map | R1, R2, R4: one value each. R3: several (7.31667 and 7.3 s) | A possible extra conversion of R3's 60 fps on a 30 fps timeline. Resolve wrote it; meaning unproven. Cannot explain R1 |
| Bridge | It makes an empty timeline, then appends picture and sound in one call, whole clip ranges. It sets frame rate and size, and no audio setting. No bridge request ran between the S4b and undo readings (22:13:46–22:24:55) | No bridge request was recorded in that interval; playback time itself was not logged. Its script stays running, checking twice a second; that is not excluded |
| Performance | No audio or dropped-frame message in Resolve's log. Low Power Mode is off; the Mac is on battery. Readings were normal before and after | Nothing was measured **during** playback. Not excluded |

**Cause: still not established.** Reading cannot separate Resolve's timeline playback from Content Warrior's assembly.

**Test, approved, not run yet** (the reader is `run_live.py compare`)**:** in the same isolated project the founder makes one timeline by hand from R1 and R3, with no setting changed, plays it, then
replays `f4b-assembly`. Readings fixed before the test:
- Manual choppy as well: Content Warrior's assembly is not needed to cause it. Look at Resolve's timeline playback, its audio setup, or the running bridge script.
- Manual clean, `f4b-assembly` still choppy: the difference is in how the timeline was made. Content Warrior becomes the main suspect.
- Both clean: the fault is intermittent. S5 stays not passed.

Known differences, stated before the test: the manual timeline holds whole clips (R1 14.33 s, R3 7.33 s), `f4b-assembly` holds 14 s and the first 3 s; it has two clips, not
four, so R3 starts at another point. Size, rate, tracks and ranges of both are read and compared before the result is interpreted. Fairlight bus formats cannot be read.

### Result of the hand-made comparison
**`manual-compare` is choppy too, R1 and R3 both** (founder). By the reading fixed before the test, Content Warrior's assembly is not needed to cause the fault.
It is **not fully cleared**: the project and its frame rate and size came from the bridge, the bridge script was running, and no project made wholly by hand was tested. Not confirmed: playback
fps, whether the distortion repeats at the same places, and how `f4b-assembly` sounded on the replay.

| | `f4b-assembly` | `manual-compare` |
|---|---|---|
| Size, rate, project settings read | 1920×1080, 30 fps | The same |
| Tracks | V1 and A1, enabled, clips linked | The same |
| R1 | 0–14 s, source frames 0–420 | 0–14.33 s, whole clip |
| R3 | 17–20 s, first 3 s | 14.33–21.67 s, whole clip |
| Others | R2, R4 | None |
| Bus format, effects, clip gain | Not readable through the bridge | Not readable through the bridge |

What the two share and clean source playback does not: Resolve's timeline sound engine (Fairlight).

| Candidate | Evidence | Standing |
|---|---|---|
| Fairlight's timeline processing, including its 44.1 to 48 kHz conversion and block size | Resolve decodes all clips at 44.1 kHz and plays to 48 kHz speakers, so it converts inside itself. Its stored block size is 0 (shown as *Auto*, by our reading). The fault follows the timeline in both cases | **Most likely. Not proven**; which part is unknown |
| Sound output overload | macOS's log since 22:03 has no overload, skipped-cycle or underrun message from Resolve or the sound service | No support. A gap inside Resolve would not show there |
| Processor load | Idle load only; normal readings before and after. No measurement during playback | Not excluded |
| Bridge checking twice a second | Own process, 1.4 s of processor time in 58 minutes; asleep in a system wait when sampled; calls Resolve only on a request | Very unlikely. Not excluded by a playback test |
| iPhone microphone appearing and disappearing | macOS re-chose its sound devices and paused Resolve's output for an instant at least once (22:28:32) | Could cause a click now and then, not constant choppiness |

A web search found user reports of similar crackling, with sample rate and block size among the suggestions, but no confirmed fix for this case. Two Blackmagic
forum threads could not be opened.

Side effect noted: the bridge's *read* of a timeline makes it current for a moment, and Resolve then saved the project. `f4b-assembly` has the same revision as before.

**Proposed fix attempt, waiting for approval** (one round, about 5 seconds of playback each):
1. Restart Resolve, open the project **without** starting the bridge, play R1. No setting changes. Clean: it was Resolve's running state or the bridge script; not told apart.
2. Only if still choppy: set Resolve's *Audio processing block size* from Auto to 1024, replay. An application setting, reversible by choosing Auto again. Clean: block size is
   the remedy. Still choppy: restore Auto; sample-rate conversion becomes the first suspect.

### Fix attempts: both unsuccessful (founder, by ear)
| Attempt | Result |
|---|---|
| Resolve restarted, bridge not running | Still distorted |
| *Playback processing buffer size* from Auto to 1024 | Still distorted |
| Original MP4 files, for comparison | Clean |

- **The running bridge script did not cause it in these attempts:** it stopped by itself when Resolve quit (23:06:58) and was not running at 23:15:17; its log shows no start
  in between. The project and its settings still came from the bridge, so Content Warrior is **not fully cleared**.
- **Return to Auto is not verified by reading.** Resolve saved its preferences at 23:14:10 and 23:14:46. None of the preference files searched holds a value written after
  the change: the stored `AUDIO_BLOCK_SIZE` is 0, but its file dates from 23:06:56, before it. The founder must confirm it on screen.
- **Root cause: unresolved.** Not attributed to Resolve. Audio troubleshooting is suspended for this session; S5 stays not passed.
- S6–S8, preliminary S10 and S11 continue as diagnostic validation. They read positions, ranges and names, not sound.

## S6: exact comparison with the S4 reading
Every field the bridge reads was compared, apart from ids.

| Item | Change |
|---|---|
| R4, picture and sound | End moved from frame 780 to 766: **14 frames (0.467 s)** shorter, from 6.00 to 5.53 s. Start unchanged |
| R2, picture and sound | Moved from 420–510 to 861–951. Length and source frames unchanged |
| Text title | Added on V2, frames 122–272 (5 s), over R1 |
| R1, R3, picture and sound | Identical |
| Size, rate, project settings read, V1 and A1 state | Identical |

- Gaps: 420–510 (R2's old place) and 766–861 (95 frames between R4 and R2). Both follow from the edits.
- All eight original items kept their Resolve ids.
- **Cannot be read, so not confirmed:** the title's words and look, sound levels and fades, effects, grades and transitions.
- The buffer setting's return to Auto was not confirmed at this point; it was confirmed on screen before S8.

## S7: the studio change
- R1, picture and sound: end 420 to 405, **15 frames (0.500 s)**. The studio replaces the item, so R1's two items have new Resolve ids; every other item kept its own.
- R2's position, R4's trim and the title's place, range and transform are unchanged.
- **Title before S7, from the founder:** "Basic Title", Open Sans Semibold, white, size 96, visually centred, tracking 0, line spacing 0. The code cannot read these. The
  independent reviewer compared screenshots from before and after: all eight visible properties are unchanged. The screenshots are not stored here.
- Sound, effects and transitions were not compared by eye; nobody reported a change.
- The driver's S7 and S8 ran as one phase; S8 is now its own phase (`mark`), so that the look comes first. Its checks are unchanged (dry run on the fake Resolve).

## Findings to resolve before F4-B.2 (independent review)
1. A resource stop can race with output hashing and publication at the end of a render.
2. The render guard allows thermal level 1 while rendering. The founder's rule is to stop on **any** elevated thermal pressure. (The F4-B.1 driver already
   refuses each step above level 0.)
3. Importing, playing and scrubbing in Resolve are not continuously monitored.
4. Limits in concurrent snapshot selection and in the identity of marks remain.
5. Cancelling a live render is unverified.
6. R3's metadata: report a container/stream contradiction, correct the source label, and name the method of each rate. No tolerance is widened to make S1 pass.

Found in this run, for the same list:
7. Opening a clip in another app makes its inspection stale although the content is unchanged (S3).
8. The bridge's timeline read changes Resolve's current timeline for a moment and is followed by a project save (seen in S5).

## Addendum, 2026-12-16 (F4-B.1R). Nothing above was changed
- **Protocol deviation: session limit.** The limit was 90 minutes. The session ran from 21:55:26 to 23:57:31, **122 min 5 s, 32 min 5 s over**. The driver stored the start but never compared
  it, and nothing counted founder time. No extension was recorded. The results of steps after the limit stand as observed, as diagnostic results of a session that broke its limit.
- **S3:** after the second inspection the independent reviewer agrees with the technical classifications. **The founder's agreement has not been given and stays open.** The first
  finding, *not inspected*, stays as recorded.
- **Classification unchanged: FAILED.** S1 failed, S5 is not passed. Later diagnostic passes do not qualify F4-B.1.
- The eight findings and the session limit were worked on offline: `docs/F4B1R_ACCEPTANCE.md`. None is verified live. The next S5 test is designed, not run: `docs/F4B_AUDIO_PROTOCOL.md`.
- **Wording of the rate table (later the same day):** *Frames ÷ sum of frame lengths* gives 59.936 for R3 by our own calculation, and ffprobe reports the same number. That ffprobe calculates it this way was not checked. *Most common, or
  shortest* is correct for R3, where 435 of 440 lengths are equal; Content Warrior measured the median, which is now labelled so.
- **S3, founder's confirmation (2026-12-16), after reinspection:** R1 and R4 are below the intended 1920×1080 output; R2 and R3 are portrait footage in a landscape output; R3 has a variable frame rate and conflicting metadata; shot 5 has
  no footage. These are informational technical warnings, not automatic rejection criteria. This closes the question left open above. The original finding, inspections that went stale, stands.

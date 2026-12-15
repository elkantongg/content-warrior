# S5 timeline sound: diagnostic protocol

**Status: written, not approved, not run** (F4-B.1R, 2026-12-16). Background and earlier tests: `docs/F4B1_RESULTS.md`, S5. A result here finds a cause; it does not turn S5
or F4-B.1 into a pass.

## Question
Timeline sound is distorted; the same clips are clean in QuickTime and in Resolve's source viewer. A hand-made timeline was distorted too, but inside a project that the bridge had
made. **Is anything made by Content Warrior needed for the fault?** Only if not: is our footage needed, and does the sound format matter?

No cause is assumed. Sample rate conversion is one candidate among several and is tested like the others.

## Conditions
- A new session with its own approval: at most **45 minutes**, founder time included, run with `experiments/014-live-session-control/session.py`. No time is added.
- **The bridge is not started at any point.** No Content Warrior request to Resolve, no render, no export, no AI, no install.
- The existing copies of R1 and R3 are used; their hashes are checked before and after. No footage is converted, enhanced or repaired.
- Pressure normal and thermal 0 before each step. `session.py watch` runs during all playback. It reads the whole computer every 5 s, not Resolve. Stop on any elevated value.
- Same Mac, output device, volume and power source throughout. iPhone away from the Mac or its Continuity features off, because its microphone disturbed the sound devices last time.
- No setting is changed except those this protocol names. Each is written down first and put back at the end, confirmed on screen.

## How sound is judged
Passages: R1 from 0 to 10 s, R3 from 0 to 7 s. Each is played **three times** from its start. The founder says *clean*, *distorted* or *unsure* after each, before any discussion.
- Three equal answers are a result. Anything else is **no result** for that passage and is reported so.
- Also noted: whether the distortion comes at the same places, and the playback rate Resolve shows.
- **A step counts as clean only if R1 and R3 are both clean, and as distorted only if both are.** If they differ, the step is mixed: report it and stop.

## Steps
| Step | Action | Purpose |
|---|---|---|
| A0 | Open the ledger, check hashes, take readings. Founder reads out: output device and its rate (Audio MIDI Setup), power source, playback buffer setting | Fixed conditions |
| A1 | Open the F4-B.1 project, play `manual-compare` | **Positive control.** The fault must still be there |
| A2 | Founder writes down that project's settings: timeline size and rate, playback rate, timeline sample rate if shown, all Fairlight settings, track type of A1 | The list to match |
| A3 | Founder makes project `cw-audio-control` **wholly by hand** in Resolve's Project Manager. Before any import, set every value from A2. Write down any default that differed | No object from Content Warrior |
| A4 | Import R1 and R3 by hand and play each in the source viewer | **Negative control.** Must be clean |
| A5 | Put R1 and then R3 whole on V1/A1 of a new timeline, as in `manual-compare`. Play | **The main test** |
| A6 | Open the F4-B.1 project again and play `manual-compare` | The fault must still be there, so that A5 is not a lucky moment |
| A7 | Only if A5 is distorted: in the control project switch off V1, play, switch it on again | Is picture decoding needed? |
| A8 | Only if A5 is distorted: four short test tones, below | Is our footage needed, and does rate or codec matter? |
| A9 | Put settings back, check hashes, close the ledger | |

**A8 tones.** Made beforehand by a script, not from footage: the same 10 s, 440 Hz tone at −12 dBFS, stereo, as 44.1 kHz PCM, 48 kHz PCM, 44.1 kHz AAC and 48 kHz AAC, sound only. Names are
shuffled and the key is opened only after the answers. Each is checked in QuickTime first; one that is not clean there is left out. Each gets its own timeline in the control project.

## Readings, fixed before the test
| Result | Reading | Next |
|---|---|---|
| A1 or A6 clean | The fault comes and goes or has gone. **Nothing can be concluded from A5** | Stop. S5 stays not passed |
| A4 distorted | Not only a timeline fault; the earlier observation does not hold today | Stop |
| A5 clean, A1 and A6 distorted | Something in the bridge-made project is needed. **Content Warrior is the main suspect** | Compare the two lists of settings and correct how the bridge makes projects |
| A5 distorted | Nothing made by Content Warrior is needed to cause the fault | A7, A8 |
| A7 clean | Playing the picture at the same time is needed: look at load and playback rate | Report |
| A7 distorted | Picture from V1 is not needed | Continue |
| A8, all four distorted | Neither our footage, nor AAC, nor 44.1 kHz is needed: Resolve's timeline sound on this Mac | Founder may report it to Blackmagic |
| A8, only both 44.1 kHz distorted | Sample rate matters | Then, and only then, a rate test is designed |
| A8, only both AAC distorted | The codec matters | As above, for the codec |
| A8, only 44.1 kHz AAC distorted | The combination matters | Report |
| A8, all four clean | A plain tone does not show it: the footage's sound content or file structure matters, or the tone is too simple | Report; no cause named |
| Any other pattern | No conclusion | Report as found |

## Limits
- One listener who knows which project is open in A1–A7; only A8 is blind. One Mac, one Resolve version, one output device.
- Fairlight's bus format cannot be read by Content Warrior and may not be fully visible to the founder, so *matching* means every setting seen on screen.
- Opening and playing the F4-B.1 project can make Resolve save it. Its last recorded state is in `evidence/f4b1/`; it is not compared here.
- A workaround, such as converting sound, is not part of this test and needs its own decision.

## Needed from the founder
Approval of this protocol, 45 minutes at the Mac, and the choice of output (the speakers used last time, unless stated otherwise).

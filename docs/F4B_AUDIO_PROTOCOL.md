# S5 timeline sound: staged diagnostic protocol

**Status: written, not approved, not run** (2026-12-16; staged after the independent review, F4-B.1R.1; the first version is in `473eb39`). Background: `docs/F4B1_RESULTS.md`, S5.
**S5 stays not passed and F4-B.1 stays failed, whatever is found here.** A result finds a cause; it requalifies nothing. No cause is assumed, sample rate conversion included.

# Stage A: is anything made by Content Warrior needed for the fault?
One founder sitting, **at most 20 minutes**, three or four short playbacks. Its own approval.

**What is compared**
| | Old: `manual-compare` | New: made wholly by hand |
|---|---|---|
| Project | Made by the bridge, 2026-12-15 | Made by the founder in Resolve's Project Manager |
| Footage | The copy of R1 | The same file |
| Settings | Read off the screen | Set to the same values **before** the import |

**Conditions**
- **The bridge is not started.** Content Warrior sends Resolve nothing. No render, export, conversion or install.
- Same output device, volume and power source for all playbacks. iPhone Continuity off or the phone away: its microphone disturbed the sound devices last time.
- `session.py` holds the 20 minutes; `session.py watch` runs during playback. It reads the computer, not Resolve. Pressure normal and thermal 0, or it stops.
- One passage: **R1, 0 to 10 s.** It is one of the two worst clips and has the timeline's frame rate, so a rate difference in the picture cannot be the reason. R3 is left for Stage B.

**Steps**
| Step | Founder | Builder |
|---|---|---|
| A1 | - | Opens the ledger, checks the hash of the copy of R1, takes readings |
| A2 | Opens the old project. Sends one screenshot each of *Project Settings: Master Settings* and *Fairlight*, and says which output device is used | Lists the values to match |
| A3 | Plays the passage once in `manual-compare`: **clean, distorted or unsure** | Notes the answer before anything is discussed |
| A4 | Makes the new project by hand, sets the listed values, imports the copy of R1, puts it on a new timeline | Compares a screenshot of the same two pages with the list |
| A5 | Plays the passage once in the new timeline: clean, distorted or unsure | As A3 |
| A6 | **Only if A5 is not distorted:** plays A3's passage once more | As A3 |
| A7 | Closes the project | Checks the hash, closes the ledger |

A passage is played a second time only when the answer is *unsure*. Still unsure: no result.

**Readings, fixed before the test**
| A3 | A5 | A6 | Reading | Next |
|---|---|---|---|---|
| Distorted | **Distorted** | - | Nothing made by Content Warrior is needed to cause the fault | **Stage B is justified.** Ask for its approval |
| Distorted | **Clean** | Distorted | Something in the bridge-made project is needed. Content Warrior is the main suspect | No Stage B. Compare the two settings lists and how the bridge makes a project, offline |
| Distorted | Clean | Clean | The fault comes and goes | No conclusion. Stop |
| Clean | any | any | The fault is not there today | Stop after A3; A4 and A5 are not done |
| Unsure or any other | | | No result | Stop |

*Comparable* means every value visible on the two settings pages. The bus format may not be fully visible; a difference that was not seen is not excluded.

# Stage B: what does the fault need?
**Only after Stage A read *distorted* in both projects, and only with a new approval.** At most 30 minutes, a new ledger, same conditions, in the hand-made project of Stage A. The steps are in order; **the first
one that answers ends the stage.** One playback each.

| Step | Change | Distorted | Clean |
|---|---|---|---|
| B1 | The passage again, picture track off | The picture is not needed. Go on | Playing the picture at the same time is needed: load, playback rate. **Stop** |
| B2 | A made-up test tone, 48 kHz PCM, alone on a new timeline | Neither the footage, nor AAC, nor 44.1 kHz is needed: Resolve's timeline sound on this Mac. **Stop**; the founder may report it to Blackmagic | Go on |
| B3 | The same tone, 44.1 kHz PCM | The sample rate is enough. **Stop** | Go on |
| B4 | The same tone, 48 kHz AAC | The codec is enough. **Stop** | Go on |
| B5 | The same tone, 44.1 kHz AAC, like the footage | The combination is needed. **Stop** | A tone does not show the fault: something in the footage matters, or the tone is too simple. No cause named |

- Tone: 440 Hz, 10 s, −12 dBFS, stereo, sound only, made by a script beforehand, not from footage. Each file is first heard once in QuickTime; one that is not clean there is not used.
- B2 to B5 are judged blind: the files carry neutral names and the founder is not told which is which.
- R3 is heard only if B1 to B5 leave a question that needs it, as a step with its own reading fixed first.

# For both stages
- One listener, one Mac, one Resolve version, one output device. In Stage A the listener knows which project is open.
- Opening the old project may make Resolve save it. Its recorded state stays in `evidence/f4b1/`.
- Any setting changed is written down first and put back, confirmed on screen.
- A workaround, such as converting sound, is not part of this and needs its own decision. A failed or unclear step is not repeated.
- **Founder, at most:** Stage A two screenshots before, two after, three or four playbacks. Stage B up to five playbacks.

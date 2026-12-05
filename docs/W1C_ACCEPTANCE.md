# W1c acceptance criteria — interactive creative consultation

**Status: criteria fixed before implementation** (2026-12-06, session 9, baseline `f1a4fea`).
They will not be changed after results are seen. Results go in §Results, and failed attempts are
kept in `evidence/w1c/test_attempts.md`.

**Baseline before any W1c change.** `python3 -m unittest discover -s tests` gave **44/45**
(`evidence/w1c/baseline_before_w1c.txt`). `test_z_no_server_errors_logged` failed: the server
logged a traceback when it tried to write the error response for an interrupted upload to a socket
that had already reset. W1b's final run was 45/45, so this is timing-dependent. It is a real defect
and is fixed under R7.

**Test material.** No authorised real references exist (`~/Movies/CW-REF/` is absent; no other
folder is searched). All W1c results use the labelled **synthetic** exp 005 fixtures, small
generated test files and **fictional** brands. Real-world validation stays blocked (PROGRESS
blocker 2).

**Scope.** Targeted reliability corrections (Part 1); the consultation workspace per brand and
project; persistent, versioned creative directions; founder annotations on reference shots;
explicit promotion into brand knowledge; integration into the creative partner. **Non-goals:**
AI or "suggested" content, inferring mood/style/objects/typography/composition from numbers,
timeline editor, rendering engine, video transformation, Resolve, multi-agent, hosting, spend,
installs, downloads.

## Definitions
- *Provenance labels*: **founder** (entered or chosen by the founder), **measurement** (an exp 005
  evidence record, cited by `asset/job/ref`), **rule** (deterministic formula over founder and/or
  measured values, with the formula named, e.g. WCAG contrast, CIEDE2000 ΔE, ratio of medians).
  Fixed options built into the app (layout grid, transition kinds, font candidates) are labelled
  **built-in option**, never "suggested".
- *Visibly changes the preview*: a clipped Chrome screenshot of the preview element before and
  after the change differs in at least 1 % of its pixels, **and** the relevant computed style or
  attribute changes to the chosen value.
- *Rejected*: 4xx JSON error and a DB dump identical before and after.
- *Click-through*: headless Google Chrome over the DevTools protocol (existing `tests/cdp.py`),
  real DOM clicks/inputs, real server process.

## Part 1 — reliability corrections (each finding checked; result recorded either way)
| # | Finding | Pass | Fail |
|---|---------|------|------|
| R1 | Recovery and partial cleanup run before the port check | A start whose port is busy exits non-zero **before** any recovery: a `processing` job and a partial file in its workspace are left exactly as they were (DB dump and file list equal) | Any recovery or deletion on a failed start |
| R2 | A second instance on the same workspace can interfere | An exclusive OS lock (`flock`) on the workspace is taken before the database is opened. A second start on the same workspace (same **or different** port) exits non-zero with a message naming the holder's PID, and changes nothing: the first server's active job completes normally, its partial job folder still exists while the job runs, its sessions stay valid, an outstanding launch code still redeems, and `server.json` is unchanged. Two starts launched simultaneously on a fresh workspace: exactly one serves. The lock is released when the holder dies, including by SIGKILL, so a later start succeeds | Any change to the first instance's jobs, partials, sessions, codes or files |
| R3 | Upload validation decodes only the first second | Validation is renamed and disclosed as **ingest validation** (structure, metadata, limits, decode of the first **and the last** second). A file whose tail is corrupt but whose first second decodes is rejected. **Complete decode verification** is a separate, disclosed state that comes from the analysis job's full decode (frames decoded vs. timestamps listed, decoder exit status). The UI shows the two states separately, and the full state appears only after an analysis completes | The two are conflated, or a file is called fully verified without a full decode |
| R4 | Accepted codecs may not play in the browser | The asset page detects playback failure (`video.error`, or `canPlayType` = "" for the file's codec) and shows an honest notice: the codec, that the browser cannot play it, and that the measurements and frames are unaffected. Click-through with an MPEG-4 Part 2 file in Chrome shows the notice. A frame image that fails to load shows "frame could not be loaded" | Silent black player or an implied playable state |
| R5 | Analysis outputs are not in the quota | Workspace usage = originals + analysis outputs (measured on disk per job at completion, kept in the DB; existing jobs measured once at startup). Upload precheck and job start both refuse when usage + the incoming bytes (upload) or the per-job output cap (job) would exceed the workspace quota; the job is recorded `failed` with the reason | Analysis bytes not counted |
| R6 | No storage management interface | A Storage view shows: total vs. quota, free disk vs. the 5 GiB reserve, per brand → project → asset originals and analysis bytes, and items on disk with no DB record (count, bytes). Nothing is deleted automatically, and the page says that deletion is not built. Accounting is bounded: one directory walk at startup, then DB sums | Silent deletion, unbounded per-request walks |
| R7 | (baseline defect) error response written to a reset socket logs a traceback | Writing any error response to a closed socket is caught and logs nothing; `test_z` passes in 3 consecutive full runs | A traceback in the server log |

## Part 2 — W1c demonstrations (the 16 required)
| # | Demonstration | Pass | Fail |
|---|---------------|------|------|
| K1 | W1a and W1b keep working | All existing W1a, W1b and analysis tests pass (contract changes listed in the results) | Any regression |
| K2 | Duplicate launch cannot damage state | R1 and R2 pass | — |
| K3 | Typography changes the preview | Click-through: change the headline family, weight, size, tracking and leading, and edit the headline and supporting text. Each change visibly changes the preview (definition above). Font availability is detected in the browser by a measured-width test; an unavailable family is shown as "not installed: falls back to <generic>", never silently substituted | No visible change or undisclosed fallback |
| K4 | Colour changes the preview | Click-through: choose background, text and accent from (a) the brand palette, (b) measured reference swatches, (c) a founder-defined alternative palette created in the page. Each choice visibly changes the preview. The WCAG contrast ratio is shown, labelled **rule** | No visible change |
| K5 | Composition and pacing change visibly | Composition: aspect ratio, layout/alignment and framing scale each visibly change the preview, which uses a real reference frame when one exists and is labelled "still preview, not a video transformation". Pacing: changing the target median shot length visibly changes the illustrative sequence, and the reference sequence (measured) is drawn alongside it with the same time scale. Transitions: each built-in transition kind plays a CSS preview between two frames | Static or unlabelled previews |
| K6 | Measurements accurate, links valid | Every measured value in the consultation page (shot times, durations, mean colours, pacing median/mean) equals the API evidence value under the documented rounding, checked automatically on every element that carries `data-ev`. Every evidence link resolves to an existing evidence record of the same brand+project. ΔE (CIEDE2000) and ratio values equal a Python re-computation | Any mismatch or broken link |
| K7 | Timestamped annotations | A founder annotation on a selected shot (timestamp, shot evidence ref, keep/avoid/note, text) is saved, listed in timestamp order, labelled **founder**, and clicking it seeks the reference video within 0.05 s. Survives reload | Not stored or wrong time |
| K8 | Persistence | A draft direction (all six areas plus evidence links) is identical (API JSON) after a browser reload and after a server restart, and the page renders the same choices | Any difference |
| K9 | Approved cannot be silently overwritten | Saving over an approved direction → 409; the DB trigger refuses a direct UPDATE of an approved row's content; approving a second direction while one is approved is refused unless that draft explicitly supersedes it; superseding keeps both records in history | Approved content changes |
| K10 | Stale and cross-brand requests rejected | A save or approve with a stale revision → 409; brand A's direction, annotation or asset under brand B (or another project) → 404; evidence links to another brand's or project's evidence → 400 or 404; DB unchanged in every case | Any accepted request |
| K11 | No automatic brand mutation | Creating, saving, approving and superseding directions leaves the brand record, its version and its revisions unchanged | Any brand change |
| K12 | Promotion needs explicit approval | Promotion is a separate endpoint and a separate confirmation dialog. It needs an **approved** direction, the current brand version (stale → 409) and an explicit confirmation field. On success the brand changes exactly in the promoted field, a brand revision keeps the previous value, and an approved brand decision records the source project and direction version | Promotion without confirmation, or other fields changed |
| K13 | Honest failure disclosure | R3 and R4 pass; a failed save or approval shows the server's reason and keeps the founder's unsaved edits on the page | Silent failure or lost edits |
| K14 | Click-through of the whole workflow | One scripted Chrome run: creative partner → brief saved → open references → open consultation → pick reference and shot → annotate → typography, colour, composition, rhythm, transitions, atmosphere choices → save draft → reload → approve → partner page shows the approved direction with evidence links | API shortcuts for UI steps |
| K15 | Screenshots | Real screenshots of the running app with fictional brands and synthetic media: each consultation area, reference evidence with annotations, the approved direction, history, the promotion dialog, the storage view, and a codec playback notice | Mock-ups |
| K16 | Bounded resources | Measured: server RSS idle and during an analysis, idle CPU, consultation page API latency, JS heap after the full click-through. Targets (reported, not gates): server < 100 MB RSS, idle CPU < 1 %, page JS heap < 50 MB. No polling timers added (static check: no `setInterval` in the frontend; the only `setTimeout` uses are the founder-started illustrative sequence and transition previews, which stop by themselves) | Not measured or unbounded timers |

## Results
Run 2026-12-06 (session 9). Built and checked by the builder; **not independently reviewed, not
founder-accepted.** Synthetic fixtures and fictional brands only. Real-world validation stays
blocked (PROGRESS blocker 2).

**Full suite: 61/61 in three consecutive runs** (`evidence/w1c/test_run.txt`): W1a 15, analysis
10, W1b server 15, W1b click-through 5, W1c server 11, W1c click-through 5. Every failed attempt is
kept in `evidence/w1c/test_attempts.md`. Three real UI defects and one test-harness defect were
found and fixed on the way. The rest were test-side mistakes; each is stated there.

| # | Result | Evidence |
|---|--------|----------|
| R1 | **Pass.** Busy port → exit 2. The DB dump and the file list, including a `processing` job and a partial, are identical | `test_r1_busy_port_start_changes_nothing` |
| R2 | **Pass.** A second start (same or different port) → exit 3, naming the PID. The first instance's job completes, its partial exists while running, and its session, launch code and `server.json` are unchanged. Of simultaneous starts, exactly one serves. A start succeeds after the holder is SIGKILLed | `test_r2_*` (2 tests) |
| R3 | **Pass.** A tail-corrupt file whose first second decodes is rejected at ingest. The asset view reports `ingest` (checks listed, "not a full decode") and `full_decode` (frames decoded = frame count) separately. Limitation: the "full state appears only after an analysis completes" path is implemented (`integrity()` takes the completed job) but no test captures an asset mid-analysis | `test_r3_*` (2), browser `test_c` |
| R4 | **Pass.** In Chrome, an MPEG-4 Part 2 file shows "This browser cannot play this file", the codec and that the measurements and frames are unaffected. A failed frame image shows the replacement notice | browser `test_c`, screenshot 14 |
| R5 | **Pass.** Usage counts originals plus analysis outputs. Both the upload precheck and the job start refuse at the quota, and the job is recorded `failed` with the reason. Existing jobs are measured at startup | `test_r5_r6_*` |
| R6 | **Pass.** The Storage view shows total vs quota, free disk vs reserve, brand → project → asset bytes and orphans, plus the no-deletion notice. One walk at startup | `test_r5_r6_*`, browser `test_d`, screenshot 13 |
| R7 | **Pass.** `_error()` swallows writes to reset sockets. `test_z` passes in 3 consecutive full runs | `test_run.txt` |
| K1 | **Pass** with **two documented contract changes** in `tests/test_w1a.py`: A9/A12 now expect `consultation: available` (api `/api/consultation/options`); A10 allows `setTimeout` only on lines marked `// founder-started preview` (`setInterval`, rAF and CSS animations stay forbidden). The A10 `innerHTML`/`eval` checks are extended to `consult.js` | full suite |
| K2 | **Pass** (R1 and R2) | — |
| K3 | **Pass.** Headline family, weight, size, tracking and leading, headline text, supporting text and body family each changed ≥ 1 % of preview pixels, with the computed style equal to the chosen value. A missing family shows "is not installed on this Mac; the preview shows the browser's default serif instead". Selects and ranges are set by script plus a dispatched event (as in W1b C2) | browser `test_a` |
| K4 | **Pass.** Background, text and accent from the brand palette, from a measured reference swatch and from a founder palette created in the page each visibly changed the preview. Contrast is shown as **rule** and matches Python | browser `test_a` |
| K5 | **Pass.** A reference frame, layout, framing scale and aspect each visibly change the preview, which is labelled "not a video transformation". The target median visibly changes the target lane (shorter → more shots), drawn beside the measured lane on one scale. The illustrative sequence plays real frames. All six transitions play and end in their final state | browser `test_a` |
| K6 | **Pass.** On the evidence, colour, rhythm, transitions and partner pages: every `[data-ev]` value equals the API evidence under the documented rounding; contrast, CIEDE2000 (±0.05) and ratio (±0.005) equal Python; every evidence link names existing evidence of the same brand+project | browser `test_a` `check_measurements` |
| K7 | **Pass.** Annotated in the UI (founder, keep, shot ref, t inside the shot); the shot click seeks within 0.05 s; listed in time order; survives reload; bounds are enforced server-side | browser `test_a`, `test_k07_*` |
| K8 | **Pass.** The API JSON is identical after a browser reload (all six areas plus links) and after a server restart; the page renders the same headline and background | browser `test_a`, `test_k08_*` |
| K9 | **Pass.** A save over an approved direction → 409; the DB trigger refuses a direct UPDATE; a second approval without supersede is refused; superseding keeps both in history | `test_k08_k09_k11_*` |
| K10 | **Pass.** Stale revision → 409; cross-brand/project direction, annotation or asset → 404; foreign evidence links → 400/404; the DB dump is unchanged each time | `test_k10_*` |
| K11 | **Pass.** The brand record, version and revisions are unchanged through create/save/approve/supersede | `test_k08_k09_k11_*` |
| K12 | **Pass.** Promotion needs an approved direction, the current brand version and the confirm phrase. In the UI nothing changes without the tick; with it, only the palette changes, the version goes +1, a revision is kept and a brand decision is recorded | `test_k12_*`, browser `test_b`, screenshot 11 |
| K13 | **Pass.** R3/R4 pass; a stale save shows "Not saved: …", keeps the unsaved edit in the field and keeps the unsaved marker | browser `test_a` |
| K14 | **Pass.** One Chrome run covers partner → brief saved (v2) → references → consultation → shot and annotation → all six areas → save → reload → approve → partner page with the direction summary and the annotated shot among its evidence links. The only API calls are assertions, plus the deliberate concurrent save that makes K13 stale | browser `test_a` |
| K15 | **Pass.** 14 real screenshots in `evidence/w1c/screenshots/` (`tests/capture_w1c_evidence.py`) | — |
| K16 | **Measured** (`evidence/w1c/resources.json`): server 34.7 MB RSS idle and 33.4 MB max during an analysis (ffmpeg children excluded); idle CPU 0.3 % over 10 s; consultation API 6.6 ms median / 15.8 ms max (n = 20); page JS heap 2.4 MB after the tour. All within targets. Static check: no `setInterval`; `setTimeout` only on the founder-started sequence | A10, resources.json |

**Open:** no independent review; no real references (blocker 2); typography, colour and
composition previews are stills in the browser, not renders; font detection reflects only this
Mac's installed fonts.

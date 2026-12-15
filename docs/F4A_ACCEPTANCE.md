# F4-A Footage intelligence infrastructure: audit, criteria and results

Baseline `2bc863f`. Everything above **Results** is written and committed **before code**. No AI inference, download, install, paid
or external service, real footage, client data, hidden evaluation material or live Resolve session. Fixtures are ffmpeg test
patterns; the Resolve side of every test is the **FAKE** Resolve (`experiments/009-editing-studio/fake_live.py`).

## 1. Decisions recorded (independent architectural review, session 64)
- F3-I's core implementation is **accepted**, including the first run's five failures and the fictional-data stub correction. Both
  runs are kept.
- No qualified AI runtime exists. Integrated hosted inference stays disabled; `runtime.json` is not touched.
- The remaining F3-I risks are mandatory closeout items before relevant production use: `docs/F3I_ARCHITECTURE.md`.
- F3-G stays suspended. It resumes only from its preserved checkout (`302d119`), never by rolling back the development branch.
- F4-A is technical inspection, gap reporting and plan-to-timeline verification. It is **not** semantic video understanding, an AI
  first cut or autonomous editing.

## 2. Audit: what already exists
| Area | Existing code | Reused as | Gap for F4-A |
|---|---|---|---|
| Upload and storage | `media.Uploader`, `inspect_upload`, `assets` (immutable row, sha256, original mode 400) | Source of truth for uploads | Rotation, rate and colour are stored flat: no basis per value, no variable-rate state, no re-check that the file is unchanged |
| Structure check | `media.check_box_structure` | Called as is | None |
| ffprobe/ffmpeg | `media`, `analysis` (worker, own process group, timeout), `editing.verify_render`, `editing.source_frame` | Same input restrictions (`-protocol_whitelist file -f mov`) | No memory bound and no pressure check; nothing serialises separate media operations |
| Reference analysis | `analysis.py` (full decode, exact frame times) | Unchanged; not used for footage | Too heavy for a routine footage check |
| Studio footage | `<bridge root>/media/<workspace>/`, `import_assets`, Resolve's import metadata in `edit_ops.result` | Source of truth for linked footage | **The file itself is never inspected.** CW knows only what Resolve reported |
| Footage links | `footage_links` (founder declarations, stale by shot digest) | Unchanged | No technical check behind a link |
| Coverage | `Production._coverage` (`covered`, `missing`, `stale`, `unavailable`, `out_of_range`) | Extended beside, values unchanged | Says nothing about range length, orientation, format, or a missing or changed file |
| Assembly | `Production._preview`, `assemble`, `production_assemblies` (shot → segment) | The expected side of the comparison | Never compared with the timeline afterwards |
| Resolve readback | bridge `snapshot`, `Editing.refresh`, `edit_snapshots`, `edit_revision_log` (`cw_op` / `external`) | The actual side of the comparison | No comparison with the plan exists |
| Render checks | `verify_render`, production `spec_check` | Unchanged; its 0.5 s total-length tolerance is reused | Checks the file, not the timeline's content against the plan |
| Experiments | 004 `inspect_media.py` (timestamp intervals, rotation), 005 (frame times on synthetic VFR) | Method for timestamp intervals | Not in the app |

**New in F4-A:** one module `cw/footage.py` (inspection, gap report), one module `cw/timeline_check.py` (pure comparison), two
append-only tables, four routes, one web file. **Not new:** ingestion, storage, links, assembly, timeline, rendering.

## 3. Rules (fixed before code)
- **N1 Sources.** Inspection covers existing records only: an uploaded asset of the project, or a file in this workspace's studio
  media folder (imported or not). No path is ever accepted. No upload or import path is added.
- **N2 Read-only.** Files are opened for reading only. Nothing is transcoded, rendered, decoded, moved or rewritten. An inspection reads
  the container headers, the video packet timestamps and the bytes (for the hash). The picture is **not decoded** and the report says so.
- **N3 Explicit.** An inspection runs only when the founder asks, for one file. Opening a page, linking, importing or asking for a report
  never starts one.
- **N4 One at a time.** An inspection is refused (409, nothing started) while another inspection, an upload check, a reference analysis,
  a source-frame decode or a render is running. An upload check, an analysis or a source-frame decode waits for a running inspection,
  which is bounded.
- **N5 Bounds.** File ≤ 8 GiB; hash ≤ 120 s; each ffprobe ≤ 30 s wall time, ≤ 512 MiB resident memory, ≤ 4 MiB output, one thread;
  timestamps of at most 20 000 packets. A breach kills that process group only and stores no measurement.
- **N6 Memory pressure** (`kern.memorystatus_vm_pressure_level`): normal → full inspection. Elevated → headers and hash only, timestamps
  reported as not measured. Critical or unreadable → refused. The hash is streamed, in 1 MiB pieces.
- **N7 Fail closed.** Missing ffprobe, an unreadable resource reading, or a file that changes during the inspection refuses it. Corrupt
  and unsupported files give a stored result with a reason and no properties.
- **N8 Identity.** Device, inode, size, mtime, ctime and sha256. A stored result is reused only while the first five are unchanged and the
  inspector version is the same; otherwise the result is *stale* and never used as current. An upload whose sha256 differs from its
  record is *changed*. Inspection records are append-only.
- **N9 Basis.** Every property carries one basis: `measured` (read from the file or its container), `calculated`, `inferred`
  (an indicator, not a fact) or `unavailable`. A missing value is never filled in.
- **N10 Frame-rate state.** One of: `constant_measured` (every packet interval equal within timestamp rounding), `constant_in_sample`
  (the same, but only part of the file was read), `variable_measured`, `variable_indicated` (nominal and average rates differ by more than
  0.1 %, timestamps not measured), `inconclusive` (fewer than 3 intervals, or unusable timestamps), `unknown`. Equal within rounding means
  max − min ≤ 2 % of the median interval, or ≤ 1 tick when the median is at least 10 ticks. No state says anything about sync.
- **N11 Never claimed.** Focus, quality, subject, direction, best moment, emotional strength, usable content, sync. A link stays the
  founder's declaration.
- **N12 Gap status.** Each shot of the reference plan has exactly one primary status, the first that applies, and lists every finding:
  `no_footage` → `source_missing` → `source_changed` → `link_conflict` (stale or unavailable link, or Resolve's frame count differs from the
  file's by more than 1) → `not_inspected` (none, or stale) → `unreadable` → `range_outside_source` → `range_too_short` (shorter than the
  planned duration by more than one source frame) → `format_review` → `unknown` → `compatible`.
- **N13 No invented targets.** The only targets are the shot's own duration and the planned video outputs' declared aspect and
  resolution. A shot with no duration, or a plan with no declared aspect, is `unknown` and names what is missing, however good the clip is.
  `compatible` needs every check to have passed, and means technical compatibility only.
- **N14 Format review** lists: orientation different from a planned output; display size below a planned resolution; variable or indicated
  variable rate; HDR transfer; non-square pixels; rotation that is not a multiple of 90°; a file rate different from Resolve's.
  No audio and an unmeasured rate are notes. They do not change the status.
- **N15 Timeline check input.** The actual side is the snapshot Resolve returned through the existing bridge. `POST` reads Resolve now
  (the existing `refresh`); `GET` uses the last stored snapshot and says it was not re-read. The check sends no other operation.
- **N16 Matching** is by source asset and overlapping source range, and is labelled as inferred. The expected range is the assembly's
  segment for that timeline, else the current link. One shot may match several items (a split clip). Equal candidates are assigned in order
  and marked ambiguous. An item without a CW asset id is *unassigned*, never guessed.
- **N17 Tolerances.** Shot duration and source range: one frame. Total length against a planned target: 0.5 s (existing). Resolution and
  aspect: exact.
- **N18 A discrepancy is not an error.** Each says what was planned and what was read, and whether the timeline has been edited since
  the assembly. The founder can mark one as intended. That records the exact facts; when they change, it is shown as new again. Marking
  changes no plan, link, lock or timeline, and can be withdrawn.
- **N19 Unknown stays unknown.** A property Resolve did not return or returned as an error is listed as unknown, and any comparison that
  needs it is `unknown`, not a match and not a discrepancy.
- **N20 Optional.** Nothing here is a required step. Inspection works with no brief, direction, plan or Resolve project. Nothing is
  corrected, relinked, reassembled or rendered.

## 4. Acceptance criteria (pass = all of it, offline)
| ID | Criterion |
|----|-----------|
| A0 | Criteria committed before code; the working tree's earlier evidence files are not staged. |
| A1 | Audit (§2) names the code reused and what is new; no second ingestion path, media store or timeline store exists (source guard). |
| A2 | On fixtures with known properties the report gives the exact container, codec, size, duration, rates, audio layout, colour fields, sha256 and byte count, each with a basis (N9). |
| A3 | Rotation 90° and 270° swap the display size and orientation; 0° and 180° do not. Landscape, portrait and square are told apart. |
| A4 | Frame-rate states: each state of N10 is produced by a fixture or a direct unit input; a variable file is never reported constant; no text claims sync. |
| A5 | No audio stream, corrupt data, truncated file, wrong container, audio-only, symlink, missing and oversized files each give the stated result with no invented property and no server error. |
| A6 | Reuse only while the identity holds: a second request starts no ffprobe; after content, mtime or file replacement the old result is stale; a file changed during inspection stores nothing. |
| A7 | Bounds: timeout, memory, output size, missing ffprobe, critical and unreadable pressure each refuse safely, leave no child process and store no measurement; elevated pressure skips timestamps and says so. |
| A8 | One at a time (N4), shown with a held inspection and with a running analysis, upload and render. |
| A9 | Originals: sha256, size, mode and mtime of every fixture are identical before and after the whole suite; the module has no write, decode or encode call (source guard). |
| A10 | Every gap status of N12 is produced; findings are complete; missing targets give `unknown` (N13); shot ids, order, durations and locks are returned unchanged, and the plan row is byte-identical afterwards. |
| A11 | The W4-B coverage values, totals, preview digest and assembly are unchanged; their tests pass unmodified. |
| A12 | Timeline check finds each of: missing shot, extra item, unassigned item, reordered shot, shorter and longer shot, changed source range, disabled item, gap, layered items, wrong resolution and aspect, total length outside tolerance; and reports none of them on a timeline that matches its plan. |
| A13 | Unknown properties, no plan, no binding, no timeline and no stored readback each give a stated unknown or not-available result. |
| A14 | Intended deviations: marking hides nothing, records the facts, is undone by withdrawal, and lapses when the facts change. |
| A15 | No mutation: after every report and check the fake Resolve's state, the bridge's mutation journal, the plan, links, locks and assemblies are unchanged, and only `snapshot` reads reached the bridge. |
| A16 | Isolation: another workspace's or project's ids, files, inspections and marks are refused with 404 and appear in no response; the W1.5 route sweep covers the new routes. |
| A17 | Interface: Production shows inspection status, properties with basis, the gap report and the timeline check; Editing shows the timeline check; real clicks in headless Chrome; no timer or polling; opening a page starts no inspection and no Resolve read by this feature. |
| A18 | Adaptive entry: inspection works with no plan and no Resolve project; no page or action requires a report. |
| A19 | `docs/F4B_PROTOCOL.md` fixes the real-footage protocol with pass, fail and stop criteria. It contains no real-footage result. |
| A20 | Full regression and `autoeval` suites run one after the other; every failure and every change to an existing test is listed. |

## Results (session 64, 2026-12-15)
Built after the criteria commit `569cf7d`. Synthetic clips and the FAKE Resolve only: **nothing here was shown on real footage or live
Resolve**. No inference, download, install, spend or render of footage. Builder's results, waiting for independent review.
Evidence: `evidence/f4a/` (home paths replaced).

| ID | Result |
|----|--------|
| A0 | Pass. Older evidence files that test runs rewrite on disk were not staged |
| A1 | Pass. New: `cw/footage.py`, `cw/timeline_check.py`, `cw/web/footage.js`, schema v22 (two append-only tables), five endpoints on four paths |
| A2, A3 | Pass. 11 readable fixtures; every property has a basis and a source |
| A4 | Pass. `constant_measured`, `variable_measured` and `constant_in_sample` from files; the other states from direct inputs |
| A5 | Pass. Six unusable files give a stored reason and no property. Symlink, missing, oversized and path-like references are refused |
| A6 | Pass |
| A7 | Pass. Time, memory, output, hash time, missing ffprobe, critical or unreadable pressure, unreadable memory use. Children are reaped. Bounds were reached with stand-in probe programs, not with real media |
| A8 | Pass. Shown at the shared gate: an inspection held open, and the upload, analysis and render entry points held while an inspection is tried. Not shown with a long real analysis or render |
| A9 | Pass. Hash, size, mode and modification time of all original fixtures are the same after the suite (`originals_unchanged`) |
| A10, A11 | Pass. All 11 statuses produced in one 19-shot plan; the plan row is identical; W4-B tests unmodified and passing |
| A12, A13 | Pass. 13 simulated snapshots plus the fake bridge path |
| A14, A15 | Pass. Only `snapshot` reached the bridge from reports and checks |
| A16 | Pass, including a workspace folder replaced by a link to another workspace's folder |
| A17, A18 | Pass. Headless Chrome with real clicks; three screenshots |
| A19 | Pass. `docs/F4B_PROTOCOL.md`: not approved, not run |
| A20 | Pass. Regression **591/591** in one run (576 s; 569 earlier tests + 22 new). `autoeval` **66/66** (319 s), run afterwards |

**Failed development run kept** (`dev1.txt`, 20/21): the test expected the wrong status for the variable-rate clip. The fixture has 200
frames, not 171, so there was no frame-count conflict. The expectation was corrected; no rule or code changed.

**Changed existing tests (7 files, no threshold or behaviour assertion changed):** the schema version 21 → 22 in `test_f2b`, `test_f2c`,
`test_w1_5`, `test_w1e`, `test_w2a`, `test_w4c`, `test_w4c1`; the two new empty tables in the migration lists of `test_w1_5`, `test_w2a`
and `test_w4c`.

**Changed existing code:** `media.py` and `editing.py` gained the one-at-a-time gate. An upload check, an analysis, a source frame or a
render now waits for a running inspection. Between themselves they behave as before.

**How three rules were read in code**
- N8/N12: a different size, date or file number is `source_changed`. A different change time or device only (permissions, a restart) is
  `not_inspected`, because the content may be the same.
- `source_changed` also covers a file inspected again with other content than it had when it was linked. Linking again confirms it.
- A file over the size limit is reported as `unreadable`, with that reason.

**Limits**
- Nothing is decoded, so damage inside the picture data is not found.
- Matching clips to shots is inferred. A clip slipped to entirely different frames reads as a missing shot plus an extra clip.
- Speed changes, transitions, effects, grades and audio-only edits are not in the bridge's readback, so they are not reported.
- Reading the timeline briefly makes it current in Resolve and then restores the previous one (existing bridge behaviour).
- Variable-rate clips: Resolve's frame numbers may not mean the file's frames. The report asks for a check; it cannot settle it.
- The thresholds (2 % interval spread, one frame, 0.5 s) were chosen without real clips. F4-B may show that they are wrong.
- `cw/` and `tests/` changed, so F3-G resumes only from its checkout of `302d119` (unchanged consequence from F3-I).

**Stopped here.** F4-B, F4-C, AI first cuts, runtime qualification and the visual redesign wait for independent architectural review.

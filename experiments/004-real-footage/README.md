# Experiment 004 — Bridge reliability and heterogeneous footage

Status: see "Results". Results are filled in only from files under `out/`.

## Scope
1. Correct the independent review findings on the exp 003 bridge with the smallest safe changes.
2. Push heterogeneous phone/camera-like footage through the bridge: import, deterministic rough
   cut, GUI edit, targeted programmatic revision, 16:9 and 9:16 Full HD exports.

**Media: SYNTHETIC.** No founder-authorised footage existed when this ran (no media was supplied,
and unrelated personal files were not searched). `make_fixtures.sh` generates labelled synthetic
clips that reproduce the technical properties of phone footage (mixed frame rates, HEVC,
portrait, rotation metadata, VFR, no audio). They do **not** reproduce real sensor noise,
real colour profiles (HLG/Dolby Vision), long GOPs from phones, or real file sizes. A rerun with
founder clips is still required (see Blockers in `docs/PROGRESS.md`).

The rough cut is a **deterministic rule** (fixture order, each clip's source 0.5 s → 3.5 s). It
is not AI creative editing. The 9:16 output is **fit/letterbox**, not a reframe.

## Review findings — challenged before fixing
| # | Finding | Assessment | Change |
|---|---------|------------|--------|
| 1 | Ops can target unrelated projects by name | **Confirmed.** `project()` called `LoadProject(name)` for any name, so it could switch to and mutate any project in the database, and could switch the GUI away from a project a human was editing. | Ops take a bridge-issued `project_id` from a registry (`state/registry.json`). Names are bridge-generated (`CW-EXP004-` prefix). Mutating ops refuse unless the target is already the open project (409). `open_project`/`create_project` refuse to switch away from a project that is not bridge-registered (except Resolve's untitled default). |
| 2 | No expected-revision / conflict contract | **Confirmed.** | `revision` = sha256 of a canonical snapshot. Every timeline-mutating op and render requires `expected_revision`; mismatch → 409 and no change. Coverage is limited to what the API exposes (see "Revision coverage"). |
| 3 | Retried append may duplicate footage | **Confirmed** (no request identity). | Mutating ops require `request_id`; a journal (`state/journal.json`) replays the stored response for an identical retry, rejects the same id with different args (409), and refuses ids left `started` by a crash (409, re-read). The revision check is the backstop: a retry after a lost journal write still fails on revision, so it cannot append twice. |
| 4 | MP4 verifier can exit 0 on failure | **Confirmed.** `verify_mp4.py` printed `valid:false` and exited 0 on every path. | New `verify_export.py`: exit 0 only when valid, 1 when invalid, 2 on usage error. Fixture colour checks moved to `fixture_checks.py` (same exit contract). |
| 5 | Render settings, start result and outcome not enforced | **Confirmed.** Return values were recorded but never checked. | Each of format/codec, settings, `AddRenderJob`, job read-back (dir, name, size, timeline), `StartRendering` must succeed or the op fails. `completed` is true only for `JobStatus == Complete` at 100 %. The timeline revision is re-read after render; a change during render marks the result unusable. |
| 6 | Output filenames not validated or isolated | **Confirmed** (`CustomName` passed through). | Names must match `^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$`. Resolve writes only to `staging/<request_id>/`. Nothing in staging is a deliverable. `publish.py` (outside Resolve) promotes a file to `deliverables/` only after independent verification, atomically and never overwriting. |
| 7 | Single-threaded bridge cannot take cancel requests during a render | **Confirmed.** Adding threads would mean concurrent Resolve API calls, which are unsafe. | No threads. The render loop (same thread) polls a cancel file `cancel/<request_id>` and enforces a bounded `max_seconds`; it then calls `StopRendering` itself. HTTP requests sent during a render still wait. Limitation documented. |
| 8 | Schema, body size and connection timeouts unbounded | **Confirmed.** | Per-op schema (required fields, types, ranges, unknown fields rejected); token checked from a header before the body is read; `Content-Length` required and ≤ 64 KiB; JSON object only; 10 s per-socket-read timeout; non-POST → 405. |
| 9 | Snapshots capture limited properties | **Confirmed.** | Snapshot adds track names/enabled/locked, timeline start and settings (incl. resolution-mismatch behaviour), markers, per item: source start/end, offsets, enabled, clip colour, media pool item id, `GetProperty()` transform/crop/composite values, item markers. |
| 10 | Hardcoded paths limit reuse | **Partly valid.** The sandbox restricts Resolve to `~/Movies`, so a root under it is a platform constraint, not just style. | Root derived from the real home (`pwd`) + one constant; client takes `CW_BRIDGE_ROOT`. No user name in code. |

### Revision coverage (what conflict detection can and cannot see)
Covered: timeline settings, track names/enabled/locked, every item's position, duration, source
range, offsets, enabled state, clip colour, media pool item, `GetProperty()` values, markers.
**Not covered** (not exposed reliably by this API): colour grades/node graphs, Fusion
compositions, transitions, audio levels/fades/keyframes, effects and titles' internal settings,
retime curves. A manual change made only in those areas will **not** be detected as a conflict.
TimelineItem unique ids are recorded but excluded from the revision (stability across reload is
measured, not assumed).

### Source-of-truth contract
Resolve is authoritative for the editable timeline. Content Warrior stores workflow state,
request journal, registry and verified snapshots (with revisions). A CW snapshot is evidence of
what the timeline was at a time; it is never replayed to rebuild a timeline over newer manual
changes.

## Pass/fail criteria (defined before execution, 2026-12-04)
| ID | Criterion |
|----|-----------|
| T0 | Gate: one Scripts-menu click starts the v2 bridge; an authenticated `probe` returns the Resolve version. |
| T1 | Unrelated/unauthorised project access rejected: (a) unregistered `project_id` → 403; (b) legacy `project` name field (e.g. the exp 003 project name) → 400 schema reject; (c) with a second registered project open, a mutating op on the first → 409 and the open project is unchanged; (d) if a non-registered project is open at start, `create_project` → 409 (executed only if that state occurs; otherwise marked not exercised). |
| T2 | Malformed input rejected: wrong/missing token → 403; non-JSON → 400; JSON array → 400; unknown field → 400; wrong type → 400; out-of-range size → 400; missing Content-Length → 411; body > 64 KiB → 413; GET → 405; output names `../x`, `a/b`, `` (empty), `.hidden`, `x.mp4`, 65 chars, NUL byte → all 400; a stalled connection is dropped within 15 s and a subsequent probe succeeds. |
| T3 | Retry safety: an append completed with request id X, replayed identically → `replayed: true`, item count and revision unchanged; X with different args → 409; a new id with the pre-append revision → 409, unchanged. |
| T4 | A request carrying the pre-GUI-edit revision after a GUI edit → 409, and the timeline revision is unchanged by it. |
| T5 | A render cancelled via the cancel file is reported `completed: false`; `publish.py` refuses it (non-zero exit); no new file appears in `deliverables/`. |
| T6 | `verify_export.py` exits non-zero for: missing file, 0-byte file, the cancelled stub, a truncated copy of a good render, a good render checked against wrong expected dimensions; exits 0 for the good render. |
| T7 | sha256 of every file in `deliverables/` is identical before and after the failed/cancelled render and refused publishes; publishing to an existing name is refused. |
| T8 | sha256, size and mtime of every original fixture are identical before import and at the end. |
| T9 | After the GUI edit, a targeted append (with the current revision) adds exactly one V1 item of the requested length at the end; every item present in the post-GUI snapshot keeps start, end, duration, source start/end and properties. |
| T10 | Both deliverables pass `verify_export.py` (H.264, 1920×1080 / 1080×1920, 25 fps, frames = timeline length ±1, clean decode, audio present) and `fixture_checks.py` derived from the **final snapshot**: per segment, centre colour within ±30/channel of its fixture; fit bars (black ±25) present where the clip's displayed aspect differs; the rotated clip appears upright (its top band at the top, as ffmpeg displays it). |
| T11 | After quitting and relaunching Resolve (one click), `open_project` + snapshot of both timelines reproduce the final revisions recorded before quit. |
| T12 | Recorded: per-op latency, render seconds, Resolve RSS samples, bytes in media/staging/deliverables. |

Overall PASS requires T0–T12 (T1(d) only if exercised). Failed attempts are kept.

## Limits
No spend, installs or network beyond loopback. One Resolve instance; renders ≈ 20 s of 1080p.
Time box ≈ 2 h agent time.

## Results (run `20261204-184114`, 2026-12-04 18:41 → 2026-12-05 01:07, Apple M4 / 16 GB)
Evidence: `out/run-20261204-184114/`. `results.json` has every attempt, `calls.jsonl` every
logged bridge call, plus `snap_*.json`, `render_*.json`, `content_*.json`, `media_before.json` /
`media_after.json`, `registry.json`, `journal.json`, `bridge.log`, `renders.sha256`. MP4s are not
in the repo (`~/Movies/CW-EXP004/`).

**Outcome: 13/13 criteria PASS on the final attempt. 5 earlier attempts failed and are kept.**
Media is synthetic, and the GUI edit was made by the agent through computer-use, not by a human.

| ID | Result | Evidence (summary) |
|----|--------|--------------------|
| T0 | PASS | One Scripts click; probe OK (Resolve 21.0.3.7; project unique id available). |
| T1 | PASS (attempt 2) | Attempt 1 is the **(d) case, exercised**: the agent had opened a GUI project (`CW-EXP004-gui-start`, not registered). `create_project` → 409 and the open project was unchanged. The run stopped by design and continued after a GUI *Close Project*. Attempt 2: unregistered id → 403; legacy `project` name field → 400; exp 003 project name as id → 403; op on a registered but not-open project → 409, open project unchanged. |
| T2 | PASS | 26 cases, all as expected (403/400/411/413/405, 9 bad output names, out-of-range sizes, media escape). A stalled connection was dropped at 10.0 s, then the probe succeeded. |
| T3 | PASS | Identical retry → `replayed: true`, V1 count 6 and revision unchanged; same id with different args → 409; new id on the pre-append revision → 409. |
| T4 | PASS | The GUI edit changed the revision; an append with the pre-GUI revision → 409, timeline unchanged. |
| T5 | PASS (attempt 2) | Cancel file at 1 s → `Cancelled` at 33 %, `completed: false`; publish refused; nothing new in `deliverables/`. |
| T6 | PASS (attempt 2) | Exit 1 for missing, 0-byte, cancelled stub, truncated and wrong-dims files; 0 for the good file; 2 for a usage error. |
| T7 | PASS (attempt 2) | Deliverable sha256 identical before and after the cancelled render and refused publishes; overwrite of an existing name refused. |
| T8 | PASS | All 6 originals: sha256, size and mtime identical. No sidecar files appeared in `media/`. |
| T9 | PASS | F6 appended at 376–426 (50 frames, exclusive `endFrame` handled); V1 and A1 items from the post-GUI snapshot identical field-for-field. |
| T10 | PASS (attempt 2) | `cw004_main_16x9.mp4` 1920×1080 and `cw004_main_9x16.mp4` 1080×1920: H.264, 25 fps, 426 frames, AAC, clean decode. Content checks from the final snapshot: 30 + 36 samples, 0 failures (colours, black fit bars, rotated clip upright). |
| T11 | PASS | Quit Resolve, relaunch, GUI opened the *other* registered project, one click; `open_project` switched by registry identity. Both timeline revisions equal the pre-quit values; TimelineItem unique ids were also stable. |
| T12 | PASS | Render ≈ 2.9 s (16:9) and 3.0 s (9:16) for 17 s; render op round trip ≈ 4 s; snapshot median 0.035 s (max 0.76 s); create_project 1.3 s. Resolve RSS 467–931 MB (sampled during renders). Disk: media 1.3 MB, staging 3.4 MB, deliverables 3.1 MB. Fixture generation 3 s, 557 MB peak. |

### Failed attempts (kept)
- **Phase 2, first pass:** after `derive_vertical`, `main`'s revision changed although nothing
  was edited, so the 16:9 render and the cancel test were correctly rejected with 409. Cause
  (verified): **`GetIsTrackEnabled()` returns False for every track of a timeline that is not
  the current timeline.** T5, T6, T7 and T10 failed on that pass. Fix: `snapshot` makes the target
  current for the read and restores the previous timeline. After the fix, both revisions matched
  the earlier records exactly. Restarting the fixed bridge needed a **second Scripts click in the
  same Resolve session**, a deviation from one click per session, caused by the code change.
- T1 attempt 1: see above (intended stop, not a defect).

### Footage findings (synthetic, technical properties only)
| Fixture | ffprobe | Resolve reports | Outcome |
|---------|---------|-----------------|---------|
| F1 1920×1080 25p H.264 | CFR | 25 fps, 100 frames | OK |
| F2 1920×1080 29.97 HEVC | CFR | 29.97, 120 frames | Conformed to 25p timeline; colour OK |
| F3 1080×1920 30p, no audio | portrait | 30, Video only | Pillarboxed in 16:9; A1 gap (no audio) |
| F4 VFR (30 base, dropped frames) | avg 24, intervals 33/100 ms | **24 fps CFR, 96 frames** | Treated as constant 24 fps. Colour OK, but **timing/A-V sync not verified**; flat-colour fixtures cannot detect drift |
| F5 coded 1920×1080 50p HEVC, rotation 90 | display portrait | 1080×1920 | **Rotation honoured, upright** in both outputs |
| F6 end card 25p | CFR | 25, 50 frames | Appended exactly |

- **Fit, not reframe:** project setting `timelineInputResMismatchBehavior = scaleToFit`. Portrait
  clips are pillarboxed in 16:9 and landscape clips letterboxed in 9:16 (black bars verified). No
  subject-aware reframing exists.
- **The cancelled render stub here is a partly playable MP4** (80 video frames, audio, valid
  container), unlike exp 003's stub with no video stream. Only the frame-count/duration checks
  reject it. Existence or ffprobe success is never enough.
- Rough-cut rule defect: `round(0.5 × 25) = 12` (banker's rounding), so F1 got 76 frames, not 75.
  It is harmless but non-obvious; use explicit floor/ceil next time.
- Colour drift ≈ 10–20 per channel (unmanaged pipeline, as in exp 002), within the ±30 tolerance.

### Limits that remain
- Cancellation is file-polled inside the single bridge thread: HTTP requests sent during a render
  still wait. A cancel takes effect within about 0.1 s of the file appearing.
- Revision coverage excludes grades, Fusion, transitions, audio levels/fades/keyframes, effects
  and retime (see above). A manual change made only there is not detected.
- There is a millisecond window between the revision check and the mutation in which a GUI edit
  could interleave. The post-op preservation check reports, but cannot prevent, such a race.
- `bridge.json` holds the token at mode 0600; any process running as this user can read it.
  Loopback plus same-user is the trust boundary.
- The cancel file has no authentication: any same-user process can cancel a render (fail-safe direction).
- Not tested: real phone footage (HDR/HLG, Dolby Vision, real VFR, long GOP, large files),
  crash or power-loss recovery, long renders, concurrent clients.

### Offline harness
`fake_resolve.py` runs the bridge against an in-memory fake Resolve. It exercises the HTTP,
schema, registry, journal and render plumbing without the GUI. It was used before the real run.
It proves nothing about Resolve's behaviour.

## v2.1 failure-handling corrections (session 4, 2026-12-05)
A second independent review raised seven findings. Each was checked against the code before
changing anything. Changes are bounded (no rewrite). **v2.1 is verified only against the fake
Resolve harness** (`test_corrections.py`, fault injection). It has not been re-run in live
Resolve: that needs the bridge reinstalled in Resolve's Scripts folder, one click, and a rerun of
`run.py` (whose publish helper was updated to the new `publish.py` interface).

| # | Finding | Assessment | Change |
|---|---------|------------|--------|
| 1 | `op_append` reports `preserved_prior_v1` but does not enforce it | **Confirmed.** A `false` was returned with HTTP 200 and the journal marked it done. | Postconditions enforced: exactly one item added, prior V1 unchanged, exactly one new item with the requested asset at the expected start. Any failure → `needs_reconciliation`. Durations are not compared: exp 004 evidence shows mixed frame rates convert durations and `GetSourceEndFrame` is inconsistent (105 → 104, 50 → 49). |
| 2 | Save failures ignored | **Confirmed** (every `SaveProject()` call site). | `save_project()` raises on a falsy return. Saving the *previously open* project before a switch is checked first, and the switch is refused if it fails (nothing changed). |
| 3 | Multi-asset import can partially mutate before an error | **Confirmed.** A bad 3rd entry left the first two imported. | All entries (path, duplicate ids, including within the request) are validated before the first import. A mid-batch Resolve failure is reported as uncertain, with the count imported. Assets already imported stay registered (truthful). |
| 4 | Journal assumes 400/403/409 happen before mutation | **Confirmed** (`snapshot`, `media_item` and others can raise 409 after a change). | Replaced the code-based assumption with an explicit marker: `begin_mutation()` is called immediately before the first state-changing Resolve call. Any error after it → journal state `needs_reconciliation`, project flagged, response 500 with `needs_reconciliation: true`. Errors before it free the request id. |
| 5 | Export verification parameters supplied by the caller | **Confirmed.** | The render result now carries `expect` (width, height, timeline fps, snapshot length, codec, audio rule), bound inside the bridge to the request and the rendered snapshot. `publish.py` takes only the render **request id** and reads the result and expectations from the bridge journal. Caller-supplied verify args are rejected. |
| 6 | Verify-then-copy race at publication | **Confirmed.** | `publish.py` copies first (read-only private temp file in `deliverables/`), verifies that copy, re-hashes it, then hard-links it. The published bytes are the verified bytes. Residual risk: same-user processes can still modify the journal or the temp copy (not solvable without OS-level isolation). |
| 7 | Revision coverage and concurrent GUI editing | **Confirmed, still open.** | Not fixable by bounded changes. A concurrent GUI change between the revision check and the mutation is now *detected* for covered properties by the append/derive postconditions (and reported as uncertain), but not prevented. Uncovered areas (grades, Fusion, transitions, audio levels, effects, retime) remain invisible to conflict detection. |

**Reconciliation gate.** While any project is flagged, every automated mutating request is
refused with 409. `reconcile` with `state_digest: "inspect"` returns a read-only report
(timeline revisions, media pool vs registry, unregistered pool items) and its digest. Sending
that digest back clears the flag only if the state has not changed since. A request left
`started` by a crash is flagged when the bridge restarts.

**Tests** (`python3 test_corrections.py` → `out/v21-tests.json`): 30/30 pass on attempt 3.
Attempt 1 failed (`out/v21-tests-attempt1-FAILED.json`): the fake Resolve lacked
`GetCurrentTimeline`, which v2's snapshot already used, and v2.1 correctly reported each failure
as uncertain. Attempt 2 failed 1 check (`…attempt2-FAILED.json`): a real v2.1 bug, where the new
`expect` variable shadowed the job read-back dict in `op_render`, so every render would have
failed its read-back. Fixed by renaming.

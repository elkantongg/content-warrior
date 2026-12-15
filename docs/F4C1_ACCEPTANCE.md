# F4-C.1 Image foundation and moodboard records

**Criteria fixed before code (session 68, 2026-12-16).** Design: `docs/F4C_ARCHITECTURE.md`, §12 first. Fictional workspaces and synthetic pictures only. No Resolve, render, model, network, download, real photo or footage.
A criterion fails if any single case fails. Failed runs are kept and listed under Results.

## Scope
In: image corrections A1–A4, derived copies, plan export privacy, sources and permissions, reuse, deletion, schema v23, board records with revisions and decisions, routes, storage and recovery.
A small "source and permission" control on storyboard cards, because without it no picture could be released for export.
Out: the moodboard page, annotations in a page, compare, combine, board export (C.2); links, conversation panel, footage stills (C.3); everything with AI.

## Dependencies and budgets
- Installed only: Python 3.13 standard library, `ffmpeg` 8.1.2, SQLite. No new package.
- One image operation at a time, through the existing media gate. One `ffmpeg` per new picture, two threads, at most 20 s, 1 GiB resident (sampled every 50 ms), 50 million pixels.
- Stored copies: preview ≤ 640 px and 2 MiB; export copy ≤ 2560 px (1600 px with transparency) and 12 MiB.
- Tests: small synthetic pictures; one large flat picture near the pixel limit. Test files run one after the other. Before each run: pressure normal, thermal 0, all readings present; otherwise no run.
- No background work, no polling, no media work at migration.

## Criteria
| # | Pass when |
|---|---|
| **M1** | A v22 database with pictures (one duplicated within a workspace, one shared by two workspaces), plans and cards migrates to v23: image ids, hashes, sizes, file bytes, plans and directions identical; the duplicate becomes one picture with two uses; the two workspaces stay separate; foreign keys clean; a forced failure leaves v22 unchanged |
| **M2** | Pictures with synthetic GPS, device, EXIF, XMP, IPTC, comment, embedded thumbnail, second image and trailing data, as JPEG and PNG: none of the markers occurs in the preview, the export copy or the **decoded bytes inside an exported plan**, and only allow-listed parts exist there. The stored original is byte-identical |
| **M3** | All eight orientation values, JPEG and PNG: the four corners of a test picture are where they belong in both copies, and the stored width and height are the visible ones: 16/16 |
| **M4** | Undecodable, cut-off, wrong-signature, oversized file, oversized side, too many pixels, HEIC, WebP, GIF, SVG, animated PNG and CMYK JPEG: each refused with a reason, no row, no file, no reservation left |
| **M5** | A source correction adds an entry and changes none; withdrawal makes original, preview, export copy and plan export refuse the picture at once, in every use, also for plan and board revisions made before |
| **M6** | All 27 combinations of yes / no / not known for export, finished work and AI: only an explicit yes allows, each for itself |
| **M7** | Direct SQL: changing or deleting pictures, uses, permission entries, board revisions, decisions, a finished deletion, or a board's scope is refused, for every table |
| **M8** | Save with an old revision, the same save twice, approval of a revision that is no longer current: refused, database unchanged |
| **M9** | Every new route, with ids of another workspace and of another project: 404 and nothing changed. The existing route sweep covers them too |
| **M10** | AI origin, provenance, changed scope, unknown fields, false "brand" or "measured" colours in a board save: refused, unchanged |
| **M11** | Stop between file and record, at every step of an upload: the next start removes unfinished managed files, reports unknown ones without touching them, and the storage total equals the bytes on disk |

| # | Supplementary: pass when |
|---|---|
| **S1 Identity** | The same bytes uploaded to the same project, another project and the workspace: one picture, one history, separate uses. In another workspace: a separate picture, and the answer reveals nothing |
| **S2 Reuse** | Explicit reuse in a second project copies no file; permission and withdrawal set through one use apply to all; reuse or new placement of a withdrawn or deleted picture is refused; another workspace gets 404 |
| **S3 Deletion impact** | The list names every board, board revision, plan, plan revision, card, use and file of a prepared case, no more, no less. Without phrase, without code or with an outdated code: refused, unchanged |
| **S4 Deletion crash** | Stopped after each step (decision stored, each file, before the end mark): the picture is refused by every route at once, and the next start finishes. Other files in the folder keep their bytes |
| **S5 Repeats** | Deleting twice, and two requests at the same time: same answer, one tombstone |
| **S6 No return** | After withdrawal and after deletion: restoring an old board revision, duplicating the board, a new plan revision, re-upload and a fresh export do not bring the picture back. An export that started before a withdrawal is refused when it ends after it |
| **S7 Bounds** | Each bound (pixels, time, memory, output size, concurrent work) is exercised and refuses cleanly: the process is gone, no file, no row, no reservation |
| **S8 Readings** | The reading is taken after the gate is acquired. Thermal 1, pressure 2, a missing value or a failing reading: not started. The same while running: stopped |
| **S9 Space** | Eight simultaneous uploads with room for three: at most three stored, total never above the quota. Free-space reserve respected. Video uploads share the same book |
| **S10 Colour** | A wide-gamut profile is carried over as numbers without its text; colours of the copy are within 6 levels of the source in flat areas |
| **S11 Revisions** | Current and approved revision are both reported and differ after a later save; a new approval supersedes the old one; earlier content never changes |
| **S12 Locks and restore** | Changing or removing a locked item is refused until it is unlocked; restore makes a new revision, names locked items that would change and needs confirmation |
| **S13 Optional** | A board works in a workspace without any project. Without boards, plans, directions and approvals behave as before |
| **S14 Frozen contracts** | Registry 31 keys; f3-1 fixtures and package goldens unchanged; the board code imports no runtime, proposal or conversation module |
| **S15 Quiet** | The tests start no process other than `ffmpeg` and the test server, and open no connection except to 127.0.0.1 |
| **S16 Existing rules** | Existing tests changed by this contract are listed with the reason. None is loosened |

## Results (session 68, 2026-12-16)
**M1–M11 and S1–S16 pass** on synthetic pictures, offline. Own tests 26/26 (`tests/test_f4c1.py`). 30 targeted test files, **398/398** (`evidence/f4c1/targeted_runs.txt`). **Full regression not run.**

| Criterion | Evidence (`evidence/f4c1/`) |
|---|---|
| M1 | 4 images → 3 pictures; every v22 column, row and file identical; two forced failures leave v22 unchanged (`m1_migration.json`) |
| M2 | 7 pictures taken out of an exported plan and checked: no marker found, only allowed parts. A stored copy with an added comment is kept out of the export (`m2_metadata.json`) |
| M3, M4 | 16/16 orientations; 20 kinds of bad file refused (`m3_`, `m4_`) |
| M5–M10 | 27 permission combinations; refused direct SQL statements and cross-workspace requests are counted in `m6_`, `m7_`, `m9_`, `m10_*.json` |
| M11, S4 | 7 stop points of an upload and 7 of a deletion, each recovered (`m11_`, `s4_`) |
| S9 | 8 uploads at once, room for three: 3 stored, 5 refused. 8 simultaneous promises, room for three: 3 granted |
| S10 | Largest colour difference 1 level (limit 6) |
| S15 | Only `ffmpeg` and one test server were started |

### Failed and corrected runs (kept)
- `run1.txt`: 12 errors in 26 tests. One product defect (board ids were not on the list of valid ids) and one test error (a column name without quotes).
- `run2.txt`: reported 26/26, **but two tests were not good enough.** S9 had room for all eight pictures, so it could not fail; S4/S5 copied the folder while a second deletion ran, and one thread died unnoticed.
  Both tests were made stricter; no criterion and no product code changed. `run3.txt`: 26/26.

### Existing tests changed (S16)
| Test | Why |
|---|---|
| Schema number 22 → 23 in seven files; new table names in three | Schema v23. The comparison of old rows is unchanged |
| `test_w1d` D12, `test_w1e` R3 | Pictures are exported only after an explicit yes. Both now check "left out" first, then the old expectation |
| `test_w1e` picture fixture | It was random bytes in a PNG frame, which is now refused. Replaced by a real picture of the same size |
| `test_w1_5` route sweep | Real board added, so the sweep covers the new routes |
| `test_w1d_browser` | Added: permission control on a card, followed by the export |

### What changes for the founder
- **Old and new plan exports leave every picture out until it is marked "may be shown outside"** (button "Source and permission" on a storyboard card). The JSON export also leaves out the file name of a reference video.
- The first start with this version changes the database to v23. There is no way back to an older version: **copy the data folder first.** It was not tried on the founder's own data.

### Limits
- No moodboard page, and no page for deletion: both exist as routes only. **Moodboards are not complete until C.1–C.3 are built and validated.**
- Stops were simulated by copying the data folder at each step, not by cutting power or ending the process.
- Memory is sampled every 50 ms; a short peak above 1 GiB can be missed. A picture that decodes but shows damage is accepted.
- Colour profiles built on tables, and grey profiles, are dropped; such pictures can look slightly different. No real camera file was tried.
- A withdrawn reference video shows as a broken picture on older pages.
- Text packages for AI (manual bridge) are unchanged and contain no pictures, but they can name references. The permission "may be sent to an AI service" is stored and not yet used by anything.
- Copies that left the app earlier, backups and an open browser page are outside control (§12.3).
- F4-B.1 stays FAILED; S1 and S5 are unresolved; the resource reading after the bridge lock is still open.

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

## Results
Not run yet.

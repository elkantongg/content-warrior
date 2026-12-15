# F4-C.1R Review closeout of F4-C.1

**Criteria fixed before any reproduction or correction (session 69, 2026-12-16).** Review of `c026e53`: C.1 provisionally accepted, seven findings. M1–M11 and S1–S16 (`docs/F4C1_ACCEPTANCE.md`) stay in force unchanged.
Each finding is first run against the unchanged code. A finding that cannot be reproduced is recorded as such and its code is left alone. Synthetic pictures only.

## Expected from reading the code (before running anything)
| # | Finding | Expectation |
|---|---|---|
| F1 | Permission check and new use are separate transactions | `reuse` and the repeated upload: defect. Duplicating a board into a project checks inside its transaction: probably none |
| F2 | Decoder memory unavailable is ignored; no reading after processing | Defect, both |
| F3 | Parsing runs before admission, without a time limit | Defect. To measure: long runs of `FF` in a JPEG, many small `IDAT` parts, many `iCCP` parts, 16-bit pictures near the pixel limit |
| F4 | Decoder input copy is not reserved; free space is not looked at again | Defect, both |
| F5 | Impact names plan revisions, but cards only of the present plan | Defect |
| F6 | Labels "Founder", "Founder-uploaded image" | Defect in wording: the badge can be read as creator |
| F7 | Races around exports and serving | To find out, for every route that gives out picture bytes |

## Criteria
| # | Pass when |
|---|---|
| **R1** | Withdrawal and deletion placed exactly between check and insert, for reuse, repeated upload and duplication into a project: refused, no new use, no file. Also 20 rounds of truly simultaneous withdrawal and reuse: never a use created after the withdrawal was stored |
| **R2** | Memory of a running decoder unreadable: stopped, process gone, nothing stored. A decoder that has just ended is not mistaken for this. After processing: thermal 1, pressure 2, missing or failing reading each prevent publication, for uploads and for later copies |
| **R3** | No parsing or decompression before turn, gate and a good reading. One time limit covers parsing, PNG check and decoding. Elevated readings stop preprocessing too. Hostile files up to 5 MiB (long `FF` run, tiny `IDAT` parts, data after the end of the PNG stream, many `iCCP` parts) are refused or finished within the limit plus 2 s, and another thread keeps running meanwhile. Ordinary files still pass (M3, M4) |
| **R4** | The reservation covers the most that is on disk at once: original, decoder input, both copies. Measured peak of the working folder never above it. Free space falling during processing: refused before any file is published, nothing left |
| **R5** | The impact lists every card id that ever held the picture, with its plan and revisions, including cards removed or changed since. An id typed into a text is not listed. The code changes when this list changes |
| **R6** | Page and export say who **uploaded** the picture apart from stated **creator** and **origin**. Nothing stated: "not stated". "Not certain" is shown. No label calls the uploader the creator |
| **R7** | The point that decides is defined for every route that gives out picture, frame or video bytes, and is one database snapshot. Stored before that point: refused. Stored after it: the bytes may still arrive. Both tested deterministically. The export judges all its pictures in one snapshot. Delivered bytes cannot be recalled; documented |
| **R8** | Procedure for v22 → v23 with backup, check and restoration, rehearsed on a **synthetic** folder only: backup identical, old version runs on the restored folder, old version refuses a v23 folder |
| **R9** | `tests/test_f4c1.py` and the affected existing files pass; no criterion loosened; frozen registry, f3-1 and Q2 files untouched |

## Budget
One `ffmpeg` at a time. Hostile files are measured at small sizes first; the full size is only tried after the correction. Readings before each run; any thermal pressure or missing reading ends the work. No full regression.

## Results
Not run yet.

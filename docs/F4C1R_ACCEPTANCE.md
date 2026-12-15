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

## Results (session 69, 2026-12-16)
**R1–R9 pass**, offline, synthetic. Own tests 19/19 (`tests/test_f4c1r.py`), C.1 tests 26/26, 23 targeted files **327/327** (`evidence/f4c1r/targeted_runs.txt`). **Full regression not run.**

### What the unchanged code did (`before.txt`, `before_r3_corrected_test.txt`, `hostile_before.json`)
| # | Reproduced | Correction |
|---|---|---|
| F1 | **Yes**, `reuse` and repeated upload, with withdrawal and with deletion. Also: safe copies were stored for a picture withdrawn meanwhile. **Not reproduced** for duplicating a board: check and use already shared one transaction. 20 rounds of chance alone did not show the defect | `place()` judges the permission in the same write transaction as the new use. Storing copies checks withdrawal as well as deletion |
| F2 | **Yes**, both parts | Unreadable memory stops a decoder that is still running 50 ms later. Fresh reading directly before anything is stored |
| F3 | **Yes.** Parsing ran before turn, gate and reading, and had no time limit. **Serious:** a JPEG with a long run of `FF` took time with the square of its length (5 kB 0.05 s, 10 kB 0.2 s, 20 kB 1.0 s). Calculated for 5 MiB: about 19 hours, and the whole app would stand still. Many small `IDAT` parts after the end also grew too fast, less strongly. **Not a problem:** profile parts and 16-bit pictures | Search without repetition; data after the PNG stream is not read; small steps; one time limit and repeated readings from the first byte parsed to the end of decoding. 5 MiB files now take at most 0.83 s and hold up other work for at most 0.04 s (`r3_hostile.json`) |
| F4 | **Yes.** Reserved 5.0 MB, used 6.6 MB at the peak; free space was not looked at again | What stays counts for quota and disk, working files for the disk. Free space is checked again before storing |
| F5 | **Yes**, no such list | `cards`: plan, card id and revisions, for every card that ever held the picture; part of the code and of the tombstone |
| F6 | **Yes**, page and export | "Uploaded by you" / "by the founder" · creator · origin, each "not stated" when unknown; certainty shown. In exports only for pictures that may leave |
| F7 | **No wrong release found.** Every route checked after reading the file, or before opening it. Permission entries only ever go up, so checking several pictures one after another had the same result as one moment | No defect to correct. The checks are now one database snapshot each, because R7 asks for a defined moment; this changes no outcome that could be shown |

### The deciding moment (R7)
| Route | Decided |
|---|---|
| Picture (original, preview, export copy), reference frame | After the file is read, before the first byte is sent |
| Reference video | At each request, before the file is opened. One answer is at most 8 MiB; the next part is decided anew |
| Plan export, HTML and JSON | Once for the whole file, after it is finished, before the first byte is sent. Compared with what was true at the start; any new entry refuses it |
| New use of a picture, stored copies | Inside the write transaction that stores them |

A withdrawal or deletion stored before that moment prevents the answer. One stored after it does not stop bytes already on their way. **Delivered bytes cannot be recalled**, neither from a browser nor from an exported file.

### R8 Migration procedure
`docs/V23_MIGRATION.md`. Rehearsed with its own commands in a temporary home folder: 12 of 12 steps as stated, the old version refuses v23 and runs on the restored folder (`rehearsal.json`).
**Founder data was not opened, copied, inspected or migrated.**

### Failed and corrected runs (kept)
- One reproduction test could not fail, because the recording of started processes was not switched on. Corrected, then it failed on the unchanged code as expected.
- First rehearsal stopped: v22 refused the test picture. It also left its synthetic test server running; that one process was identified by its temporary folder and ended. The script now always ends its servers.

### Changed C.1 tests
- S8 "while running": readings now turn bad when the decoder starts. Before, they turned bad after the first reading, which is now caught earlier, without a decoder.
- S7: one case added, so that the time limit is also tested inside the decoder. No criterion changed.

### Limits
- The time limit covers work on a new picture. Checking a stored copy again at export is not part of it: at most 32 MiB per export, in time proportional to the size.
- Uploads are held in memory while they wait for their turn (5 MiB each, at most 32 requests). The memory of the app itself is not limited, only that of the decoder.
- A decoder that ends within 50 ms is not measured. Memory is sampled, not capped.
- Free space can still change between the last check and the moment of storing.
- F4-B.1 stays **FAILED**; S1, S5 and the reading after the bridge lock stay open. Registry, f3-1 and Q2 files unchanged; Q2 was not read.

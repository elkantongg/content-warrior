# v22 → v25: backup, migration, restoration

**Status: prepared and rehearsed on a synthetic folder up to v24. Not approved for, and not run on, the founder's data.** Nobody (including Claude) starts this version on `~/Movies/CW-WORKSPACE` or copies that folder without the founder's separate approval.

## What happens
- The first start of the current version changes `cw.sqlite3` from v22 to v25 (v23 pictures and moodboards, v24 links and stills, v25 the history action `restored`; this page described v23 until session 71 and v24 until session 77). One transaction for all three: it succeeds whole, or the file stays v22. A start can still fail **after** it (see "If the start fails").
- It adds tables and rebuilds `board_images`. v24 only adds two tables. v25 rebuilds `plan_revisions` and `direction_revisions` with the same columns, rows, row ids, index names and triggers, so that a restore can be recorded (F4-D.2). It reads no pictures or videos and changes none. At start-up, leftovers of unfinished uploads are removed, as before.
- **There is no way down.** An older version refuses a v25 folder (a v24 build says "unsupported database schema version 25"). The only way back is the backup, and it does not contain anything made after it.
- Afterwards, plan exports leave pictures out until each is marked as allowed outside.
- Renders in `~/Movies/CW-W3B` and the Resolve database are not part of this folder and are not touched. After a restoration, the old database does not know renders made since.
- **v27 (F4-D.3R) adds four indexes and nothing else:** `record_refs_history` (withdrawn references of a conversation) and `plan_revisions_made_in`,
  `direction_revisions_made_in`, `moodboard_revisions_made_in` (partial, `made_in IS NOT NULL`). No table, column, trigger or row changes. Verified by
  `tests/test_f4d3r.py` H5 on a v26 database written by the v26 code itself (`2686fe2`): rows equal, only these four objects added, a failing migration
  leaves v26 unchanged. Not rehearsed on founder data (D.4). After migration the current version prints `27`.
- **v26 (F4-D.3) adds, and changes no existing row:** a nullable `made_in` column on `plan_revisions`, `direction_revisions` and `moodboard_revisions`
  (old rows read NULL, "unknown"), and the empty tables `record_refs` and `restore_receipts` with their indexes and triggers. Verified by `tests/test_f4d3.py`
  V17/S24/E18 on a v25 database written by the v25 code itself (baseline `751329f`). The rehearsal below still checks an older version and was **not** re-run
  (D.4). After migration the current version prints `26`, and a v25 build refuses the folder.
- **v25 is verified by tests, not by this page's rehearsal:** `tests/test_f4d2.py` V17 (v24 → v25 on synthetic data: rows and row ids equal, only the two history tables' definitions differ, triggers, indexes and foreign keys work, a failing migration leaves v24 unchanged) and `tests/test_f4c3.py` Y12 (v23 → v25). `tests/rehearse_v23.py` still checks for `24` and was **not** re-run for v25; before founder data is migrated, update it to 25 and run it on request. Wherever this page says `24` below, the current version prints `25`.

## 1. Back up
Stop the app first with Ctrl-C in its terminal. This must print nothing:
```bash
pgrep -fl "m cw"
```
Size of the folder, then free space. Free space must be at least the size plus 10 GB:
```bash
du -sh "$HOME/Movies/CW-WORKSPACE"
```
```bash
df -h "$HOME/Movies"
```
The database must be at rest (no journal with content). This must print `at rest`:
```bash
test ! -s "$HOME/Movies/CW-WORKSPACE/cw.sqlite3-wal" && echo "at rest"
```
Copy. It stops if a backup with this name already exists:
```bash
test ! -e "$HOME/Movies/CW-WORKSPACE-v22-backup" && ditto "$HOME/Movies/CW-WORKSPACE" "$HOME/Movies/CW-WORKSPACE-v22-backup"
```
Compare every byte. This must print `identical`:
```bash
diff -r "$HOME/Movies/CW-WORKSPACE" "$HOME/Movies/CW-WORKSPACE-v22-backup" && echo "identical"
```
Version and health of the backup. This must print `22` and `ok`:
```bash
sqlite3 "file:$HOME/Movies/CW-WORKSPACE-v22-backup/cw.sqlite3?immutable=1" "PRAGMA user_version; PRAGMA integrity_check;"
```
**Go on only if all results are as stated.** A copy on the same disk does not help if the disk fails; a second copy on another disk is better.

## 2. Migrate
Start the new version as usual, in the repository folder:
```bash
python3 -m cw
```
Check: the link opens; workspaces, projects and one plan look as before; pictures show on their storyboard cards. Then stop the app and look at the version. This must print `24` and `ok`:
```bash
sqlite3 "file:$HOME/Movies/CW-WORKSPACE/cw.sqlite3?immutable=1" "PRAGMA user_version; PRAGMA integrity_check;"
```
### If the start fails
**Do not assume that the database is still v22.** The change to v24 is one of the first steps of a start. Later steps (finishing deletions, measuring storage, reading settings) can still fail, and then the database **is already v24**.
Keep the message, do not start again, and make sure that no app is running. Then look at the actual version. This reads a temporary copy of the database with its journal, because after a failed start the change may still sit in the journal, which the command above would miss:
```bash
T="$(mktemp -d)" && cp "$HOME/Movies/CW-WORKSPACE/"cw.sqlite3* "$T/" && sqlite3 "$T/cw.sqlite3" "PRAGMA user_version; PRAGMA integrity_check;"
```
| Result | Meaning | What to do |
|---|---|---|
| `22` and `ok` | The change did not happen | The old version still runs on this folder. Solve the cause before another attempt |
| `24` and `ok` | The change is complete; something after it failed | The old version refuses this folder. Solve the cause and start the new version, or restore (section 3) |
| Anything else, or an error | Not known | Change nothing more. Restore (section 3), and keep the folder that is put aside |

## 3. Restore (only if needed)
Stop the app. Put the v24 folder aside; it is **not** deleted:
```bash
test ! -e "$HOME/Movies/CW-WORKSPACE-v24-aside" && mv "$HOME/Movies/CW-WORKSPACE" "$HOME/Movies/CW-WORKSPACE-v24-aside"
```
Bring a copy of the backup back, so that the backup itself stays unused:
```bash
test ! -e "$HOME/Movies/CW-WORKSPACE" && ditto "$HOME/Movies/CW-WORKSPACE-v22-backup" "$HOME/Movies/CW-WORKSPACE"
```
```bash
diff -r "$HOME/Movies/CW-WORKSPACE-v22-backup" "$HOME/Movies/CW-WORKSPACE" && echo "identical"
```
Take the last v22 version out of the repository, into its own folder (run in the repository folder):
```bash
mkdir "$HOME/cw-v22" && git archive b60a88a | tar -x -C "$HOME/cw-v22"
```
Start it from there. Starting the newer version instead would migrate again:
```bash
cd "$HOME/cw-v22" && python3 -m cw
```
Never mix files of the two folders. Deleting a backup or the folder put aside is the founder's decision.

## Rehearsal
`tests/rehearse_v23.py` takes the commands **from this page** and runs them with a temporary home folder and fictional data. Results: `evidence/f4c1r/rehearsal.json` (session 69) and `evidence/f4c2/rehearsal.json` (session 70, with a start that fails after the change), both for v23; `evidence/f4c3/rehearsal.json` (session 71) for v24.
Not covered: a large folder, real data, another disk, loss of power during the migration.

### F4-D.4 rehearsal to v28 (session 83) — verified behaviour, synthetic data only
`tests/rehearse_f4d4.py` (under the supervisor; evidence `evidence/f4d4/rehearsal/v22.json`, `v24.json`, `v26.json`, `v27.json`; runs
`evidence/f4d4/runs/rehearsal/`, four failed harness runs kept, fifth passed 4/4). What it **verified**, for each of v22 (`b60a88a`), v24
(`2a0446d`), v26 (`2686fe2`) and v27 (`cbb46e1`):
- the database was written by that version's own code (`git archive`, started as `python -m cw`) through its own routes: a brand, a project,
  a picture, an approved direction, a plan with two saves; from v24 a board and a link; from v26 a conversation, a reference and a save made in
  it (with a v27 grant);
- the folder copy matches a SHA-256 manifest of every file;
- an injected failure in the last migration step leaves the database at its old version, byte-identical, with no file changed;
- the current code migrates it to v28 at its normal start; `integrity_check` ok, `foreign_key_check` empty; every old row of every old table
  equal by column name (sign-in tables judged as "every old row kept", since signing in adds a row); revisions from before v26 have
  `made_in` NULL (unknown); the picture is served byte-identical; no other workspace file changed (`workspace.lock` excepted: the running
  process rewrites it);
- after migration the `record_refs` scope trigger refuses a reference to a missing revision, `edit_receipts` refuses deletion, a granted save
  with an operation writes an `applied` receipt and a Check of another operation fences it;
- restoring the backup folder gives a byte-identical manifest, and the old version starts on it and serves the same picture.

**Not verified:** real data, a large folder, another disk, loss of power, the founder's own machine state. The commands above in §1–§3 are the
**proposed** founder instructions; this rehearsal ran its own copy and restore steps, not those command lines (that remains `tests/rehearse_v23.py`,
last run for v24). The founder workspace stays on v22; no real migration is authorised.

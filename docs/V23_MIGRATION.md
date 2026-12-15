# v22 → v23: backup, migration, restoration

**Status: prepared and rehearsed on a synthetic folder. Not approved for, and not run on, the founder's data.** Nobody (including Claude) starts this version on `~/Movies/CW-WORKSPACE` or copies that folder without the founder's separate approval.

## What happens
- The first start of commit `c026e53` or later changes `cw.sqlite3` to v23. One transaction: it succeeds whole, or the file stays v22.
- It adds tables and rebuilds `board_images`. It reads no pictures or videos and changes none. At start-up, leftovers of unfinished uploads are removed, as before.
- **There is no way down.** An older version refuses a v23 folder. The only way back is the backup, and it does not contain anything made after it.
- Afterwards, plan exports leave pictures out until each is marked as allowed outside.
- Renders in `~/Movies/CW-W3B` and the Resolve database are not part of this folder and are not touched. After a restoration, the old database does not know renders made since.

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
Check: the link opens; workspaces, projects and one plan look as before; pictures show on their storyboard cards. Then stop the app and look at the version. This must print `23` and `ok`:
```bash
sqlite3 "file:$HOME/Movies/CW-WORKSPACE/cw.sqlite3?immutable=1" "PRAGMA user_version; PRAGMA integrity_check;"
```
If the start fails, the database is still v22. Keep the message; do not repeat it many times.

## 3. Restore (only if needed)
Stop the app. Put the v23 folder aside; it is **not** deleted:
```bash
test ! -e "$HOME/Movies/CW-WORKSPACE-v23-aside" && mv "$HOME/Movies/CW-WORKSPACE" "$HOME/Movies/CW-WORKSPACE-v23-aside"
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
`tests/rehearse_v23.py` takes the commands **from this page** and runs them with a temporary home folder and fictional data. Result: `evidence/f4c1r/rehearsal.json`.
Not covered: a large folder, real data, another disk, loss of power during the migration.

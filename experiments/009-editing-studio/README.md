# Exp 009: W3-B Editing Studio bridge (v2.3) and live verification

Criteria: `docs/W3B_ACCEPTANCE.md` (F1–F18, L1–L10, fixed before build). Results are recorded there, not here.

## Files
- `cw_bridge.py`: bridge **v2.3.1** (2.3.1 adds the empty `CW-W3B-Scratch` start-project exception, below). It is v2.2.1 (exp 008, live-verified in W3-A) plus the following:
  - its own root `~/Movies/CW-W3B` and project prefix `CW-W3B-`, so W3-A's projects, registry and journal are never visible;
  - an `instance` id and `pid`/`parent_pid` in `probe`;
  - read-only `list_timelines`;
  - `export_still`, which calls Resolve's documented `Project.ExportCurrentFrameAsStill`. It is **not live-verified**, and CW refuses it outside a verification run;
  - a parent-process watchdog that stops the bridge and removes `bridge.json` when the process that started it is gone;
  - `v_file` accepts one folder level, for per-workspace media folders.

  Installed (founder-approved, session 30) as the new Scripts file `cw_bridge_w3b.py` in both Scripts folders; no other file changed.
- **Start-project precondition (live, Resolve 21):** the bridge leaves only Untitled Project, a registered `CW-W3B-` project, or a
  project named exactly `CW-W3B-Scratch` that is provably empty (no timeline, clip, bin or render job; not registered). Resolve 21
  would not create "Untitled Project", so open an empty `CW-W3B-Scratch` before starting the bridge for phase 1 and phase 4.
- `fake_live.py`: the **FAKE** Resolve for fixture tests. It is exp 008's fake plus:
  - cross-track ripple, matching the W3-A live observation;
  - a placeholder still;
  - render modes;
  - `gui_*` helpers that stand in for human edits in Resolve's GUI.

  It proves CW and bridge logic only, never Resolve behaviour.
- `live_checks.py`: the pass conditions as pure judges (tested by `tests/test_w3b_live_checks.py` against wrong outcomes).
- `dry_run.py`: runs prepare → phase2 in-process against the FAKE bridge, with simulated GUI edits (not evidence).
- `run_live.py`: the live driver. It runs only with founder approval. Every step goes through CW's own HTTP API, using a CW server it starts with `--bridge-root ~/Movies/CW-W3B` and a data dir in the run folder. Synthetic exp 004 fixtures F1, F3 and F6 only; fictional workspaces.

## Live run (founder-approved steps, in order)
```
python3 experiments/009-editing-studio/run_live.py prepare   # no Resolve: run dir, workspaces, media copies, hashes
python3 experiments/009-editing-studio/run_live.py install   # APPROVAL: new file cw_bridge_w3b.py in both Scripts folders
# Resolve: Workspace > Scripts > cw_bridge_w3b
python3 experiments/009-editing-studio/run_live.py phase1    # L1a L2 L3 L4 L9a L9b_export L9b_identity L7, screenshots
# founder: compare the still with Resolve's viewer at frame 125, then:
python3 experiments/009-editing-studio/run_live.py still-verdict yes|no '<timecode>'   # L9b_founder
# founder GUI edit in Resolve: trim the END of the V1 clip at 130 by ~10 frames; clip marker on the V1 clip at 120
python3 experiments/009-editing-studio/run_live.py phase2    # L5 L6 L8a (CW stops the bridge)
# start the bridge again
python3 experiments/009-editing-studio/run_live.py phase3    # quit Resolve while it waits: L8b watchdog
# relaunch Resolve, start the bridge
python3 experiments/009-editing-studio/run_live.py phase4    # L8c L10 L1b
```
Re-evaluation commands (each appends an attempt; earlier attempts are kept):
- `l1a`, `l1b`: re-run the Scripts/W3-A comparisons after the one-sided-exclusion fix.
- `identity-inset`: L9b_identity on the same still with the founder-approved inset method. It refuses unless
  `l9b_identity_inset_method.json` exists in the run folder.
- `rejudge-p2`: re-judge L5a (the recorded refresh) and L8a (process state from `ps`) with the corrected judges.

Live results (session 30): `docs/W3B_ACCEPTANCE.md`, under "Live verification".
Output goes to `experiments/009-editing-studio/out/run-*/`: `results.json` keeps every attempt, plus `calls.jsonl`, `state.json` and `still_frame125.png`. Screenshots, renders and the CW data dir are gitignored. After a pass of L9b, `cw/editing.py` `STILL_EXPORT_LIVE_VERIFIED` may be set to `True`, by a separate disclosed change.

## Dry run (FAKE Resolve, scratch folders; not evidence)
`python3 experiments/009-editing-studio/dry_run.py <scratch dir>` (session 29 closeout). Expected fake-only failures:
- L3: the fake reports 200 frames per clip;
- L8a: the in-process fake's pid is the dry-run process;
- L9b: a 4×2 placeholder still.

Everything else passes (`evidence/w3b_closeout/dry_run_FAKE_results.json`). Session 28 fixed two driver bugs, the status
key and the playhead read. Session 29 fixed L7a (stored name `<id>.mp4`) and found a CW unique-id defect (fixed; see
`docs/W3B_ACCEPTANCE.md` closeout).

The live L criteria have **not run**.

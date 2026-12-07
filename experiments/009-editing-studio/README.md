# Exp 009: W3-B Editing Studio bridge (v2.3) and live verification

Criteria: `docs/W3B_ACCEPTANCE.md` (F1–F18, L1–L10, fixed before build). Results are recorded there, not here.

## Files
- `cw_bridge.py`: bridge **v2.3.0**. It is v2.2.1 (exp 008, live-verified in W3-A) plus the following:
  - its own root `~/Movies/CW-W3B` and project prefix `CW-W3B-`, so W3-A's projects, registry and journal are never visible;
  - an `instance` id and `pid`/`parent_pid` in `probe`;
  - read-only `list_timelines`;
  - `export_still`, which calls Resolve's documented `Project.ExportCurrentFrameAsStill`. It is **not live-verified**, and CW refuses it outside a verification run;
  - a parent-process watchdog that stops the bridge and removes `bridge.json` when the process that started it is gone;
  - `v_file` accepts one folder level, for per-workspace media folders.

  It is not installed. The approved install target is a new Scripts file `cw_bridge_w3b.py`; no existing file is changed.
- `fake_live.py`: the **FAKE** Resolve for fixture tests. It is exp 008's fake plus:
  - cross-track ripple, matching the W3-A live observation;
  - a placeholder still;
  - render modes;
  - `gui_*` helpers that stand in for human edits in Resolve's GUI.

  It proves CW and bridge logic only, never Resolve behaviour.
- `run_live.py`: the live driver. It runs only with founder approval. Every step goes through CW's own HTTP API, using a CW server it starts with `--bridge-root ~/Movies/CW-W3B` and a data dir in the run folder. Synthetic exp 004 fixtures F1, F3 and F6 only; fictional workspaces.

## Live run (founder-approved steps, in order)
```
python3 experiments/009-editing-studio/run_live.py prepare   # no Resolve: run dir, workspaces, media copies, hashes
python3 experiments/009-editing-studio/run_live.py install   # APPROVAL: new file cw_bridge_w3b.py in both Scripts folders
# Resolve: Workspace > Scripts > cw_bridge_w3b
python3 experiments/009-editing-studio/run_live.py phase1    # L1a L2 L3 L4 L9 L7, screenshot
# founder GUI edit in Resolve (trim end of first V1 clip; clip marker on the clip at 120)
python3 experiments/009-editing-studio/run_live.py phase2    # L5 L6 L8a (CW stops the bridge)
# start the bridge again
python3 experiments/009-editing-studio/run_live.py phase3    # quit Resolve while it waits: L8b watchdog
# relaunch Resolve, start the bridge
python3 experiments/009-editing-studio/run_live.py phase4    # L8c L10 L1b
```
Output goes to `experiments/009-editing-studio/out/run-*/`: `results.json` keeps every attempt, plus `calls.jsonl`, `state.json` and `still_frame12.png`. Screenshots, renders and the CW data dir are gitignored. After a pass of L9b, `cw/editing.py` `STILL_EXPORT_LIVE_VERIFIED` may be set to `True`, by a separate disclosed change.

## Dry run (FAKE Resolve, scratch folders; not evidence)
The driver was exercised end to end against `fake_live.py` with `CW_BRIDGE_ROOT`, `CW_W3B_OUT` and `CW_W3B_SCRIPTS` pointing at scratch folders. Two driver bugs were found and fixed: the status key, and the playhead read after the still moved it. L8c was hardened so that an unreadable revision cannot pass. Expected fake-only failures:
- L3: the fake reports 200 frames per clip;
- L5: there is no GUI edit;
- L7a: the fake render is not the timeline;
- L8b: a SIGTERM kill leaves `bridge.json`, which the driver correctly reports as a FAIL.

The live L criteria have **not run**.

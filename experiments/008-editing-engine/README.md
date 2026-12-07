# Experiment 008: editing engine feasibility (W3-A)

Criteria, audit, operation inventory, results, live-run instructions and the integration design are all in
`docs/W3A_ACCEPTANCE.md`. They are not repeated here.

| File | What it is |
|---|---|
| `cw_bridge.py` | Bridge **v2.2** = v2.1 + all-track readback (link groups, gaps, item state), `add_track`, `place_clip`, `remove_items`, `trim_item` / `move_item` / `split_item` (**explicit item replacement**; the Resolve API has no native trim/move/split), `get/set_playhead`. Own state root `~/Movies/CW-W3A` and project prefix `CW-W3A-`. **Not installed in Resolve.** To be installed only after founder approval, as a new file `cw_bridge_w3a.py`. |
| `fake_resolve.py` | FAKE in-memory Resolve with fault injection. Its ripple/link behaviour is an assumption. It proves nothing about Resolve. `python3 fake_resolve.py cw_bridge.py` serves a dry-run bridge. |
| `test_editing.py` | Fixture tests F2–F10 (`--v21` also runs exp 004's v2.1 tests against v2.2; `--out FILE` writes JSON). Also part of `tests/test_w3a_bridge.py`. |
| `readback.py` | Pure diff of two snapshots by Resolve unique id (external/human edit readback). |
| `run_live.py` | Live driver for L1–L9 (`prepare`, `phase1`, `phase2`, `phase3`). It reuses exp 004's `client.py`, `inspect_media.py`, `publish.py`, `verify_export.py` and `fixture_checks.py`. Run it **only with founder approval**. |

Media for the live run: the six **synthetic** exp 004 fixtures (mixed 25/29.97/30/50 fps, VFR, HEVC, portrait, rotation,
one silent clip), copied read-only. No founder or client footage. The 9:16 output is fit/letterbox, not reframing.
Editing here is deterministic execution of explicit operations, not AI editing.

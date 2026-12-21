# CW-PARALLEL-SPECIALIST-RUN-CONTINUITY-01 — acceptance criteria

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-SPECIALIST-RUN-CONTINUITY-01 (READY, instruction commit `4284f76`, baseline main
`d3926bc`). Founder priority at the same section heading ("resume substantive agency product development"). Owner: Claude.
These criteria are committed **before** any code change. They are not relaxed after implementation.

## Scope
- Code: `cw/web/agency.js` `runsBlock` and helpers local to it only (baseline blob `4f71656669f8037f799d549a7bb91ff545bcc8c1`).
- New focused browser test source: `tests/test_runs_continuity_browser.py` (fixture runtime, NOT AI; fictional data).
- Unchanged: server (`cw/runs.py`, `cw/server.py`), AI contracts, F3-E X1–X14, F3-E.1 R1–R8, W4-C rules, every existing
  test, criterion and evidence file. No new storage, persistence, endpoint or external call. Bridge remains zero model calls.
- Not in scope: runtime, regression harness, integration of PR #56 or held candidates, merge, release, F4-E.
- Execution: **none**. No test, syntax check or CI run is authorised (founder priority, no spend, no Mac). Results below will
  record 0 executed. Authored cases are UNTESTED until an admitted run.

## Source findings at baseline (static reading; not proven runtime failures; server fail-closed stays authoritative)
- S1 `show()` awaits the preview while `order` stays mutable; an older response can render after a newer input change or a
  newer preview, and Confirm then posts the *current* `order` with the *older* digest (server refuses with 409 stale).
- S2 `load()` replaces every result row, so an unsent bridge reply and declared model are lost on any refresh (after an
  unrelated import, `next`, or confirm).
- S3 Import, `next` and `load()` have no single-flight or latest-response ownership; overlapping loads can render an older
  view last; a double click sends two imports (server: second is 409) or two `next` calls.
- S4 Confirm after a network failure or 5xx re-enables nothing and says nothing about whether the batch was created.
- S5 POST responses are not navigation-checked by `api()` (only workspace epoch); a response after the block is detached
  still runs follow-up work (`load()`).
- S6 `load()` can change the transport value (no explicit choice yet) while a preview for the other transport is shown.

## Criteria (C1–C5 map to acceptance items (1)–(5) of the instruction)
- **C1 Preview ownership.**
  - C1a Each preview snapshots the ordered task IDs and transport at request time and sends exactly that snapshot.
  - C1b Only the latest, still-current preview renders. A response is discarded if a newer preview was requested, any
    checkbox or transport changed, or the block is no longer in the document.
  - C1c Confirm sends the snapshot's order and transport with that preview's digest and call count, never the current
    mutable order. A response whose transport or run order differs from the snapshot is not confirmable (shown as an error).
  - C1d A tick/untick, an explicit transport change, or a programmatic transport change by `load()` clears the preview.
- **C2 Confirm.**
  - C2a One in-flight confirm per block. While it is in flight, Confirm, Preview, task ticks and transport are disabled.
  - C2b One request key per preview (F3-E.1 R6). No automatic retry. A known refusal (HTTP 4xx) is shown; the preview is
    spent and a fresh preview is required.
  - C2c Unknown outcome (network failure, HTTP 5xx or no status): the UI says the batch may or may not have been created and
    no AI call or package can be assumed either way. It offers a read-only "Check results" (GET only). Only after that check
    is an explicit "Retry with the same request key" offered; it resends the identical body (same key, digest, order,
    transport, call count), so the server replays an existing batch (R6) or refuses a stale one. Never a new key.
  - C2d A successful or replayed confirm clears the preview and refreshes results read-only.
- **C3 Load ownership and bridge drafts.**
  - C3a Each `load()` has a sequence number; only the latest response renders, and only while the block is in the document.
    Workspace change is already discarded by `api()` (StaleNavigation).
  - C3b Unsent bridge reply text and declared model are kept in memory per run ID for this block instance only, restored on
    every same-view re-render (refresh, unrelated import, `next`, confirm). No `localStorage`, server or `state` storage.
  - C3c A draft is dropped after that run's successful import, and when the run no longer offers a package. A new block
    (another project, brand or route) starts empty, so drafts never transfer across projects or workspaces.
- **C4 Import / next single-flight.**
  - C4a One in-flight import per run and one in-flight `next` per batch; the button is disabled while in flight.
  - C4b A failed import keeps the draft and shows one error per run (replaced, not stacked).
  - C4c Refused dependencies, run-without, placeholders, missing information, call counts, proposal links and labelled advice
    render as before. Run-without re-previews only if its preview is still current. Nothing runs without explicit confirm.
- **C5 Authored test cases (deterministic, controlled responses).** In-page `fetch` controller holds or fails chosen requests:
  - T1 stale preview: older preview response arriving after a newer one is discarded.
  - T2 order change during an in-flight preview discards it; confirm posts the snapshot order.
  - T3 transport change during an in-flight preview discards it.
  - T4 double confirm sends one POST.
  - T5 confirm network failure: unknown-outcome notice, read-only check, explicit retry reuses the same key.
  - T6 overlapping loads: the older response arriving last does not render.
  - T7 bridge draft survives a refresh and is removed after successful import.
  - T8 double import and double `next` send one POST each.
  - T9 navigation to another project mid-preview: the late response does not render into the new page; no draft carried.

## Results
(Recorded after implementation. Executed: 0.)

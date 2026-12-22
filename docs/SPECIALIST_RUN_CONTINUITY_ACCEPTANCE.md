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

## Results (21 Dec 2026; source only, UNTESTED)
- Criteria commit `97ed393` (before code). Implementation `456453b` (`cw/web/agency.js` only; `runsBlock` plus local helper
  `runUnknown`; nothing else in the file changed). Test source in the following commit.
- **Executed: 0.** No test, syntax check, CI or browser run (not authorised). Every criterion below is *implemented, not verified*.
- C1: per-preview sequence and snapshot; response discarded unless latest, inputs unchanged and block shown; confirm body built
  once from the snapshot and that preview (order, transport, digest, calls, key); transport/order mismatch shown, not confirmable;
  ticks, explicit transport change and a programmatic change by `load()` clear the preview.
- C2: `send()` is the only batch POST; inputs locked while in flight; 4xx says nothing was created and requires a fresh preview;
  network/5xx shows an unknown-outcome notice, a GET-only "Check results", then an explicit "Retry with the same request key"
  that resends the identical body. No automatic retry or refresh.
- C3: `load()` sequence plus detached-block check (a block never yet shown is still allowed, so the first render is not lost);
  memory-only `drafts` map per block, restored on re-render, dropped on successful import or when the run no longer offers a
  package. No storage added.
- C4: `importing` / `nexting` sets; failure re-enables the control as currently rendered and replaces one error slot per run;
  run-without re-previews only while its preview is current. Preview rows, refusals, dependencies, placeholders, missing
  information, call counts, proposal links and advice labels render as before.
- C5 authored: **11** cases in `tests/test_runs_continuity_browser.py` (T1, T2, T3, T4, T5, T5b known refusal, T6, T7, T8, T9,
  T9b workspace switch). The file writes no evidence or screenshots.

## Limitations
- Nothing is executed or verified; syntax errors or wrong selectors are possible until an admitted run.
- Draft removal after import is checked only through the next render (no paste field), not by inspecting the in-memory map.
- Returning to the same project after leaving it starts with no draft (memory per block, by design: no persistence).
- A late POST response after leaving the view is ignored by the UI; the server may still have applied it (server stays authoritative).
- "Unknown" is classified as no HTTP status or status >= 500; a 4xx is treated as a known refusal per the existing contract.
- Existing browser tests (`tests/test_f3e_browser.py`, `tests/test_w4c_browser.py`) were not re-run; they set transport without a
  change event, which this change keeps compatible by reading the value at preview time.

---

# CW-PARALLEL-SPECIALIST-RUN-CONTINUITY-02 — corrective criteria (committed before code)

Task: `docs/AGENT_HANDOVER.md` § CW-PARALLEL-SPECIALIST-RUN-CONTINUITY-02 (READY, instruction main `dc64326`; review of -01 at the
same commit). Base: PR #62 head `397d223`. Owner: Claude. One correction only; the -01 criteria and results above stay as written.
Scope: `runsBlock` / `runUnknown` and strictly local helpers in `cw/web/agency.js`, this doc, `tests/test_runs_continuity_browser.py`,
PROGRESS and Claude's handover section. No server/API/AI/schema/router/global-guard change. Execution: none (0 executed).

## Contract facts used (read from source at `397d223`; not executed)
- `RunsService.confirm` (`cw/runs.py`): every refusal raised inside the creating transaction is a `Conflict` (HTTP 409) whose text
  ends "nothing was created or sent", and the transaction rolls back. No other code in `cw/` uses that phrase. After COMMIT,
  `_run_integrated` / `_prepare_next` / `batch()` can still raise (e.g. 409 "the previous run is waiting…", bridge `Conflict`s,
  404, 5xx), so any other 4xx is **not** proof that nothing happened.
- `import_reply`: 400/404 are raised before or inside a rolled-back transaction; 409 "not waiting for a reply" likewise; 409 "…the
  reply was stored as invalid…" is raised **after** commit (the reply is stored). Import and `next` make no model call.
- `GET …/specialist-runs` returns at most 20 batches and no request key; `_sync` may reconcile existing runs (GET makes no new model
  call, it is not proof the DB is unchanged).

## Corrective criteria (map to review findings 1–4)
- **K1 Confirm state.** One block-level confirm record `{body, key, phase}` (phases: sending, unknown, checking) owns the attempt;
  body and key are built once per preview and never change. Only that record's own request may settle it.
- **K2 Check.** "Check results" is GET only. Only a successful, current (latest load, owner still live) GET enables
  "Retry with the same request key". A failed, superseded or stale GET leaves the outcome unknown with an explicit re-check; no
  automatic retry. The notice says the list shows at most 20 recent batches and no request key, so it cannot prove which batch
  belongs to this attempt or that none was created.
- **K3 Unknown is kept.** While unknown (or sending/checking): task ticks, transport, Preview and Run-without are disabled; a
  preview/input change cannot clear the notice or the key. Leaving it requires an explicit "Abandon" enabled only after ticking an
  acknowledgment that the earlier confirm may have run and a new confirm may run the tasks again. Memory only; no persistence or
  cross-view guarantee.
- **K4 Refusal classes.** Definitive refusal = HTTP 409 whose error contains "nothing was created or sent" (preview spent, fresh
  preview needed). Every other failure (network, no status, 5xx, other 4xx) and a 2xx without `{id: string, runs: array}` is unknown.
  Success text never says a post-commit conflict undid work.
- **K5 Freeze.** `load()` never changes the transport default while a confirm is unresolved or a run-without is pending. Run-without
  is serialised per block (one at a time) and disabled while a confirm is unresolved; Confirm is disabled while a run-without is
  pending.
- **K6 Ownership.** Operations start and settle only if the owner holds: same `state.nav` and `state.wsEpoch` as at creation, and the
  block is connected or (never yet connected and no other runs block is in the document). Previews also require the actual
  current inputs (order and transport) to equal the snapshot, not just the sequence. No change to `api()` or global guards.
- **K7 Drafts.** Drafts are pruned only when the run is positively listed in a successful load and no longer offers a package;
  absence from the capped list or a failed load keeps the draft. While an import is pending (or its outcome unknown) the submitted
  paste and model fields are read-only across re-renders, so no edit is lost by settlement.
- **K8 Import/next outcomes.** Import: success (valid shape) drops the draft; 409 "stored as invalid" is shown as stored-invalid and
  drops the draft; 400/404/other 409 are refusals that keep the draft and re-enable; anything else is unknown: fields stay frozen,
  import stays disabled, and a read-only check is offered; only a successful check that lists the run resolves it. `next`: success;
  4xx refusal (re-enable); unknown (button stays disabled until a successful check). A success followed by a failed refresh shows
  an accurate block note ("done; refreshing failed") with a read-only refresh; no automatic replay.
- **K9 Preserved.** Dependency/refusal/placeholder/missing-information/call-count/proposal/advice/bridge zero-call rendering and
  semantics; explicit transport choice semantics; no new endpoint, storage, timer, polling or automatic action.
- **K10 Authored cases (extend the existing file; 0 executed):** T10 GET fail then re-check; T11 superseded check / capped notice;
  T12 unknown confirm blocks input change, preview and new key; abandon needs acknowledgment; T13 post-commit-like 409 and malformed
  2xx are unknown, "nothing was created or sent" 409 is definitive; T14 transport default frozen during confirm; T15 pending
  run-without blocks confirm and a second run-without; T16 detached before first response renders nothing; T17 draft kept when the
  run is absent from the list and frozen while import is pending; T18 confirmed success with failed refresh shows accurate note.

## -02 results (21 Dec 2026; source only, UNTESTED)
- Criteria `58adad3` (before code). Implementation `29973d6` (`cw/web/agency.js` only: `runsBlock`, `runUnknown`, local helpers
  `runShape`, `RUN_PRECOMMIT`, `RUNS_GEN`). Test source `4634216`. Handover base merged from main `dc64326` (handover only).
- **Executed: 0.** No test, syntax check, browser or CI run. Every K item is *implemented, not verified*.
- K1 confirm record `{body (frozen), key, phase, tok}`; settlement checks record and token. K2 `load()` resolves true only for a
  successful latest GET with owner live; failed/superseded check keeps unknown with "Check again"; retry appears only after a successful
  check; capped-list/no-key disclosure shown. K3 status lives outside the preview; `invalidate()` refuses while unresolved; ticks,
  transport, preview, confirm and run-without frozen and reverted if forced; Abandon needs the acknowledgment checkbox. K4 definitive
  only for 409 containing "nothing was created or sent"; other 4xx, network, 5xx and malformed 2xx → unknown. K5 transport default
  frozen while confirm unresolved or run-without pending; run-without single-flight; confirm guard checks `frozen()`. K6 owner =
  `state.nav` + `state.wsEpoch` at creation + connected or (never shown and no newer block by generation); preview `mine()` also
  compares actual order/transport. K7 drafts pruned only for runs listed without a package; submitted fields read-only while import
  pending/unknown. K8 import success/stored-invalid/refusal/unknown, `next` success/refusal/unknown, success-then-failed-refresh note
  with read-only refresh; no automatic replay. K9 rendering paths unchanged.
- Authored: **20** methods total (11 from -01, **9 new**: T10–T18). **Changed test:** T7's failed-import step used a network failure
  (now unknown under K8); it now injects a 409 refusal (labelled INJECTED) to keep the C4b intent. CTL gained `fake` and `map` modes.

## -02 limitations
- Nothing executed; syntax errors, wrong selectors or timing assumptions are possible until an admitted run.
- The definitive-refusal rule depends on server error text ("nothing was created or sent"); a wording change in `cw/runs.py` would make
  refusals show as unknown (fail-safe direction). Import/next 4xx are treated as refusals from the current source reading only.
- The check cannot identify the batch for a key (no key in GET, latest 20 only); this is disclosed, not solved (needs a server change).
- Unknown import/next resolve only when a successful load lists the run/batch; if capped out of the list it stays unknown in this
  block (memory only). Leaving the view drops all in-memory state, including an unresolved confirm; no persistence was added.
- T13 and T7 use injected responses; T14 assumes the fixture runtime gate allows integrated (asserted as a precondition); T17 assumes
  storyboard is eligible in bridge after a recorded run-without.

# W1f-E unblinded evidence (published after the blind scores, commit `f768de0`)

**Seal check:** `sha256(blind_key.json)` = `f2fccffc…5c36b3` matches `../blind/blind_key.sha256`, committed in `2474ade`,
before the scores. **Mapping:** A = `challenger-lite` (Gemini 3.5 Flash-Lite, run `20261207T034247Z-live-challenger-lite`),
B = `control` (Groq `openai/gpt-oss-120b`, run `20261206T183551Z-live-control`). `../blind/` is unchanged.

**Contents:** sanitised copies of the local `raw/` folder: every run (complete, error and stopped), with its transcript,
the full `checks.json` (authority, app and model-behaviour checks), summary, payload hashes, checkpoint, journal and
`payloads.jsonl` (the exact outbound bodies, fictional data only), plus `ledger.json` and `blind_key.json`.
**Removed:** `state/data/` (the eval SQLite DB and `runtime.json`). The home path is replaced with `~`. No key, token or
authorization header appears in any file (scanned).

**Known record defect, kept as recorded:** `20261206T184608Z-live-challenger/summary.json` says `complete`. The ledger
entry was corrected to `error` (a harness client timeout; see `docs/W1F_E_ACCEPTANCE.md`, live log).

Per-claim inventory: `claims_inventory.md` (builder classification, not independent, not certified).

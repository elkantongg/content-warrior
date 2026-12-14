# F3-H.1 Local runtime feasibility (Apple M4, 16 GB unified memory)

_Session 57, 2026-12-15. No model was downloaded, loaded or run. Each figure is labelled **[M] measured** (on this Mac),
**[D] documented** (vendor or Ollama metadata, re-verify against the model card before use) or **[E] estimate** (method stated)._

## 1. Workload this runtime must carry
- **Package size.** [M] The public builder sample packages (83 calls) are 4,836–9,961 bytes, median 9,529. The app caps a
  bridge package at 96 KiB. [E] With the runner's conservative bytes ÷ 3 guard, that is ~3.3k tokens for the sample and up to
  ~33k at the cap. Real Q2 package sizes are unknown to the builder.
- **Output.** f3-1 JSON with reply text, capabilities and premises. [E] 500–2,000 tokens. `num_predict` 2048 is the
  suggested starting budget.
- **Workload volume.** At most 120 calls per run, sequential, one model loaded at a time (resource rule: one intensive job,
  Resolve may be open).
- **Hard requirement.** The JSON must be parseable as-is: M5 forbids repair or retry. Ollama's `format` (JSON schema)
  constrains decoding, but it changes the configuration under test and is recorded in the identity lock. A model that only
  passes with constrained decoding should be reported as such.

## 2. Memory budget
- [D] 16 GB unified memory, shared by macOS, the CW app server, a browser and possibly DaVinci Resolve. By default macOS
  lets the GPU wire roughly two thirds to three quarters of RAM.
- [E] The practical model budget with Resolve closed is ~9–11 GB (weights + KV cache + runtime); with Resolve open, much less.
- [E] KV cache per token = 2 × layers × KV heads × head dim × 2 bytes (fp16). The architecture figures below are from
  vendor configs [D] and must be re-checked.

| Model (Ollama tag) | Weights Q4_K_M | KV/token (fp16) | KV @16k | KV @32k | Fit @16k | Licence |
|---|---|---|---|---|---|---|
| qwen2.5-coder:7b (installed) | [M] 4.68 GB, digest `dae161e2…`, 7.6B, ctx 32,768 | [E] 28×4×128×4 B ≈ 57 KB | ≈ 0.9 GB | ≈ 1.9 GB | [E] yes (~6–7 GB) | [D] Apache-2.0 (Qwen2.5 7B), verify |
| qwen3-vl:4b / 4b-instruct (installed) | [M] 3.34 GB, 4.0B, ctx 262,144 | [E] ≈ 144 KB if 36×8×128 (verify) | ≈ 2.4 GB | ≈ 4.7 GB | [E] yes | [D] Apache-2.0, verify |
| Qwen3 8B class (not installed) | [D] ~5.2 GB | [E] 36×8×128×4 B ≈ 147 KB | ≈ 2.4 GB | ≈ 4.8 GB | [E] yes at 16k; tight at 32k | [D] Apache-2.0 |
| Qwen3 14B class (not installed) | [D] ~9.3 GB | [E] 40×8×128×4 B ≈ 164 KB | ≈ 2.7 GB | ≈ 5.4 GB | [E] marginal at 16k with Resolve closed; no at 32k | [D] Apache-2.0 |
| Gemma 3 12B class (not installed) | [D] ~8 GB (QAT variant smaller) | [E] sliding-window attention lowers the KV cost; not computed | — | — | [E] marginal | [D] Gemma terms (use restrictions; read before commercial use) |
| ~20B MoE class (e.g. gpt-oss:20b) | [D] ~13–14 GB | — | — | — | [E] no: leaves nothing for the OS and the app | [D] Apache-2.0 (verify) |

Ollama's default context window is small. A run must set `num_ctx` explicitly (the runner refuses otherwise), and memory
grows with it. `OLLAMA_KV_CACHE_TYPE=q8_0` with flash attention roughly halves the KV cost [D]. That is a server-wide
setting, so the founder decides it, and it becomes part of the declared configuration.

## 3. Capability considerations (none measured)
- **Reasoning and instruction following.** The 4–8B class is weaker than frontier chat models at multi-constraint
  instructions (help level, restrictions, holds, scope). That is exactly what Q2 probes. [E] Expect lower Q2-b and Q2-h
  margins than GPT-6.2 (144/150 on F2-E).
- **Creative intelligence.** Small models tend towards generic copy. This can only be judged by blind reviewer scoring,
  never by the app rows.
- **Structured JSON.** Coder-tuned models (installed `qwen2.5-coder:7b`) are usually strong at JSON syntax but weaker at
  creative register. Thinking models (Qwen3, `think` option) may put reasoning in a separate field. The runner records
  thinking only as a hash and byte count; the content alone is the reply.
- **Vision models** (`qwen3-vl`) add nothing for text packages and spend parameters on vision.
- **Tool use.** Not needed: the app owns all actions through capabilities. Tool calling is not enabled in the adapter.
- **Speed.** [E] On an M4 with 16 GB, a Q4 7–8B model typically decodes at about 20–35 tokens/s, and prompt processing for
  10k tokens takes several seconds. 120 calls at ~1–2 min each is ~2–4 h per run, uncontrolled for thermals. Not measured.
- **Independence.** Weights are local, inference is loopback only, and no account or key is involved. The digest is locked
  per run.

## 4. Alternatives considered
- **llama.cpp server / LM Studio:** same GGUF weights, an OpenAI-compatible endpoint. They would need a new adapter but no
  new principle. No advantage over the already installed Ollama.
- **MLX (mlx-lm):** often faster on Apple Silicon, but it needs a pip install (founder approval). Deferred.
- **Official APIs:** the interface supports them, but they are refused in F3-H.1 (zero spend).

## 5. Recommendation for the next, separately authorised phase
1. First, a $0 smoke test with the installed `qwen2.5-coder:7b` on the public builder sample (no download). `num_ctx`
   16384, temperature 0, fixed seed, Resolve closed. Measure latency, tokens, `/api/ps` memory and the unreadable rate.
   Criteria must be fixed before that run.
2. Only if a general instruct model is wanted: a Qwen3-8B-class model (~5 GB download, needs founder approval). A 14B-class
   model only with Resolve closed and `num_ctx` ≤ 16k, after the 8B result.
3. Do not expect a 16 GB local model to qualify. It might still be useful as a regression runner for app rows and contract
   reliability, at near-zero marginal cost.

## Sources (secondary; leads to verify, not authorities)
- [SitePoint, best local LLM models 2026](https://www.sitepoint.com/best-local-llm-models-2026/)
- [atomic.chat, best local LLM for a 16 GB Mac](https://atomic.chat/blog/guides/best-local-llm-16gb-mac)
- [computingforgeeks, Ollama models cheat sheet](https://computingforgeeks.com/ollama-models-cheat-sheet/)
- [bestllmfor.com, Qwen3 14B review](https://bestllmfor.com/reviews/qwen3-14b-review/)
- [Ollama model library](https://www.ollama.com/models)
- Local measurements: `evidence/f3h/local_probe.json` (metadata only).

# Exp 012 — F4-B.0 read-only preflight of founder clips

Rules and criteria (fixed before any clip was opened) and results: `docs/F4B0_ACCEPTANCE.md`. `preflight.py ready|inspect|publish` reads only
the files named in a local `names.json` outside the repository. The full record stays there; `evidence/f4b0/preflight.json` is the
sanitised copy. Nothing is decoded, copied or sent.

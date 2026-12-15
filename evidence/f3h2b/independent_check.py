"""F3-H.2B independent recomputation of the pilot's evidence. Reuses the F3-H.2A.1 checker (standard library only, no autoeval/
code) with this pilot's expected registration written out here, and adds the request-schema and candidate checks.

  python3 -I evidence/f3h2b/independent_check.py        # exit 0 = every check holds
"""
import contextlib
import importlib.util
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ic", HERE.parent / "f3h2a1" / "independent_check.py")
ic = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ic)
ic.ROOT = Path.home() / "CW-AUTO" / "f3h2b"
ic.NAMES = {"c": "f3h2b-pilot-schema"}
ic.IDENTITY = {"model": "qwen3-vl:4b-instruct", "digest": "84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318",
               "quantisation": "Q4_K_M", "format": "gguf", "family": "qwen3vl", "parameters": "4.0B", "context_length": 262144,
               "size_bytes": 3337225651, "version": "ollama 0.40.22", "adapter": "ollama", "genuine": True,
               "base_url": "http://127.0.0.1:11434",
               "license_sha256": "7339fa418c9ad3e8e12e74ad0fd26a9cc4be8703f9c110728a992b193be85cb2"}

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    ic.main("c")
out = json.loads(buf.getvalue())
start = [r["data"] for r in ic.load_chain(ic.ROOT / "stage-c")[0] if r["kind"] == "run_start"][0]
pilot_s = [r["data"] for r in ic.load_chain(Path.home() / "CW-AUTO" / "f3h2a1" / "stage-s")[0] if r["kind"] == "run_start"][0]
out["checks"]["config_identical_to_pilot_s_including_schema"] = start["config"] == pilot_s["config"]
out["ok"] = all(out["checks"].values())
print(json.dumps(out, indent=1, sort_keys=True))
sys.exit(0 if out["ok"] else 1)

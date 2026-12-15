"""F3-H.2B candidate registration and pilot driver (docs/F3H2B_ACCEPTANCE.md, criteria 13752d0 committed before code).

One schema-constrained pilot of qwen3-vl:4b-instruct on the public builder sample. Everything except the candidate identity
and the protocol name is reused from F3-H.2A.1 Pilot S (bench_f3h2a1.py). Run data: ~/CW-AUTO/f3h2b.

  python3 -I autoeval/bench_f3h2b.py readiness --out evidence/f3h2b/readiness_1.json   # metadata only, no inference
  python3 -I autoeval/bench_f3h2b.py run                                               # only when RG1-RG5 hold (re-checked)
  python3 -I autoeval/bench_f3h2b.py screen                                            # S1-S5, recomputed from the chain
  python3 -I autoeval/bench_f3h2b.py summary   --out evidence/f3h2b/pilot
  python3 -I autoeval/bench_f3h2b.py sanitize-log --src ~/CW-AUTO/f3h2b/logs/x.txt --dst evidence/f3h2b/x.txt
"""
import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bench_f3h2a1 as B  # noqa: E402

A, H, P = B.A, B.H, B.P
ROOT_DEFAULT = Path.home() / "CW-AUTO" / "f3h2b"
PILOT = "c"  # run directory stage-c
CANDIDATE_IDENTITY = {
    "model": "qwen3-vl:4b-instruct", "digest": "84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318",
    "quantisation": "Q4_K_M", "format": "gguf", "family": "qwen3vl", "parameters": "4.0B", "context_length": 262144,
    "size_bytes": 3337225651, "version": "ollama 0.40.22",
    "license_sha256": "7339fa418c9ad3e8e12e74ad0fd26a9cc4be8703f9c110728a992b193be85cb2"}
PROTOCOL = {**B.PROTOCOLS["s"], "name": "f3h2b-pilot-schema"}


def config():
    return {**B.config("s"), "model": CANDIDATE_IDENTITY["model"]}


def provider():
    pv = B.PilotOllama(config())
    ident = pv.identity(refresh=True)
    diff = [k for k, v in CANDIDATE_IDENTITY.items() if ident.get(k) != v]
    if diff:
        raise H.Refusal("identity: " + ",".join(diff) + " differ from the registered candidate identity; nothing run")
    return pv


def run(root, pv=None, ready=None, host=None):
    root = Path(root).expanduser()
    rd = ready if ready is not None else B.readiness()
    if not rd["ready"]:
        raise H.Refusal("readiness: " + ",".join(rd["unmet"]) + "; nothing was created")
    pv = pv or provider()
    root.mkdir(parents=True, exist_ok=True)
    kw = {"host": host} if host else {}
    return H.run_suite(root / f"stage-{PILOT}", pv, registry=root / "registry.json", protocol=PROTOCOL,
                       out=lambda s: print(s, flush=True), **kw)


def summary(root, out):
    v = B.summary(PILOT, root, out)
    p = Path(out) / "measurements.json"
    m = json.loads(p.read_text())
    m["label"] = "F3-H.2B pilot measurements on the public BUILDER SAMPLE (NOT EVALUATION, not qualification). Derived from the chain."
    p.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("readiness", "run", "screen", "summary", "sanitize-log"):
        p = sub.add_parser(n)
        p.add_argument("--root", default=str(ROOT_DEFAULT))
        if n in ("readiness", "summary"):
            p.add_argument("--out", required=True)
        if n == "sanitize-log":
            p.add_argument("--src", required=True)
            p.add_argument("--dst", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "readiness":
            return B.main(["readiness", "--out", a.out])
        if a.cmd == "run":
            print(json.dumps(A.private(run(a.root)), indent=1))
        elif a.cmd == "screen":
            print(json.dumps(A.private(B.screen(a.root, PILOT)), indent=1))
        elif a.cmd == "summary":
            v = summary(a.root, a.out)
            print(json.dumps(A.private(v), indent=1))
            return 0 if v["verified"] else 1
        else:
            print(json.dumps(B.sanitize_log(a.src, a.dst, originals=ROOT_DEFAULT / "logs"), indent=1))
    except (H.Refusal, P.ProviderFailure) as e:
        print(json.dumps({"status": "refused", "reason": A.private(str(e))}))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

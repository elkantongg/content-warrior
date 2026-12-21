"""Opt-in cloud verification entrypoint (CW-CLOUD-INTEGRATION-HARNESS-01 H2, H13, H14; corrected by -02 R1, R2). Source only, UNTESTED, and DISABLED.

`EXECUTION_AUTHORISED` is False in this package. With it False the entrypoint can only report refusals; it never starts a subprocess,
browser, ffmpeg or test suite, never writes, and never falls back to the original Mac harness. Enabling execution needs a separately
founder-approved commit and an independently admitted zero-overage venue (docs/CLOUD_INTEGRATION_HARNESS_ACCEPTANCE.md).

Usage (refusal report only): CW_CLOUD_HARNESS=1 python3 cloudharness/run_cloud.py <admission-record.json>
"""
import json
from collections.abc import Mapping
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import admission  # noqa: E402

EXECUTION_AUTHORISED = False
OPT_IN_ENV = "CW_CLOUD_HARNESS"
REPO = Path(__file__).resolve().parent.parent


MAX_RECORD_BYTES = 1 << 20


def _load_record(record_path):
    """Return (record, refusal). Size-capped; any read/decode/nesting error is a refusal. JSON null stays None and is refused by admit."""
    try:
        with open(record_path, "rb") as f:
            raw = f.read(MAX_RECORD_BYTES + 1)
        if len(raw) > MAX_RECORD_BYTES:
            return None, "entry:admission_record_oversize"
        return json.loads(raw.decode("utf-8")), None
    except Exception:  # noqa: BLE001 - OSError, UnicodeError, ValueError, RecursionError, TypeError: all fail closed
        return None, "entry:admission_record_unreadable"


def decide(env, record_path, checkout=REPO, authorised=None):
    """Return (admitted: bool, refusals: list). Never raises (R1, R2).

    Without opt-in or without execution authorisation the supplied path is not opened, stat-ed or parsed. Only opt-in + authorised (which
    this package never ships) reads the record; admit() is then always called, including for JSON null, and always returns the trust
    refusals while no independent verifier exists (R5)."""
    try:
        authorised = EXECUTION_AUTHORISED if authorised is None else authorised
        refusals = []
        if not isinstance(env, Mapping) or env.get(OPT_IN_ENV) != "1":
            refusals.append("entry:not_opted_in")
        if not isinstance(record_path, str) or not record_path:
            refusals.append("entry:no_admission_record")
        if authorised is not True:
            refusals.append("entry:execution_not_authorised")
        if refusals:
            return (False, refusals)
        record, refusal = _load_record(record_path)
        if refusal:
            return (False, [refusal])
        refusals = admission.admit(record, checkout)
        return (not refusals, refusals)
    except Exception:  # noqa: BLE001 - fail closed
        return (False, ["entry:check_error"])


def child_bootstrap(browser_path):
    """H14 binding, for a future admitted child process only: set harness.CHROME before cdp is imported. Not called in this package."""
    import harness  # tests/harness.py, unchanged
    if "cdp" in sys.modules:
        raise RuntimeError("cdp imported before browser binding")
    harness.CHROME = browser_path
    return harness


def main(argv, env):
    ok, refusals = decide(env, argv[1] if len(argv) > 1 else None)
    print(json.dumps({"admitted": ok, "refusals": refusals, "executed": 0}, indent=1))
    if ok:
        # Unreachable while EXECUTION_AUTHORISED is False. A future approved runner is added here, not by fallback.
        raise SystemExit("execution path not implemented in this package")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv, os.environ))

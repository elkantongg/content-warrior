"""Fail-closed admission contract for an opted-in cloud verification run (CW-CLOUD-INTEGRATION-HARNESS-01, rules H1-H14).

Source only, UNTESTED. Pure checks over supplied readings: no subprocess, no browser, no network and no file writes. Every check returns a
list of named refusals; an empty list from `admit` is the only admission. Nothing here proves the readings themselves; the founder-approved
admission record must name an independent source for each one (docs/CLOUD_INTEGRATION_HARNESS_ACCEPTANCE.md §2).
"""
import hashlib
import math
import os
import stat
from pathlib import Path

ALLOWED_PLATFORM = "linux"
ELF_MAGIC = b"\x7fELF"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CEILINGS = ("cpu_cores", "memory_bytes", "storage_bytes", "wall_seconds")
ROOTS = ("evidence", "scratch", "temp", "profiles")
PROTECTED = ("evidence", "tests", "cw", "autoeval", "experiments")
SUMMARY_ZERO = ("failures", "errors", "skipped", "expected_failures", "unexpected_successes", "load_errors")


def positive_number(v):
    """True only for a finite real number > 0 (bool and numeric strings refused)."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return False
    return math.isfinite(v) and v > 0


def nonneg_int(v):
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


# H4 ---------------------------------------------------------------------------------------------------------------------------------
def entitlement_refusals(ent, budget):
    if not isinstance(ent, dict):
        return ["entitlement:missing"]
    out = []
    for k in ("verified_by", "verified_at", "source"):
        if not isinstance(ent.get(k), str) or not ent.get(k).strip():
            out.append(f"entitlement:{k}_missing")
    if ent.get("overage_possible") is not False:
        out.append("entitlement:overage_not_excluded")
    if ent.get("incremental_cost") != 0 or isinstance(ent.get("incremental_cost"), bool):
        out.append("entitlement:incremental_cost_not_zero")
    allowance = ent.get("included_allowance")
    if not positive_number(allowance):
        out.append("entitlement:allowance_invalid")
    elif not positive_number(budget) or allowance < budget:
        out.append("entitlement:allowance_below_budget")
    return out


# H5 ---------------------------------------------------------------------------------------------------------------------------------
def ceiling_refusals(ceilings, caps):
    """ceilings[name] = {"mechanism": str, "enforced": True, "limit": number}; caps[name] = plan cap."""
    if not isinstance(ceilings, dict) or not isinstance(caps, dict):
        return ["ceiling:missing"]
    out = []
    for name in CEILINGS:
        c, cap = ceilings.get(name), caps.get(name)
        if not positive_number(cap):
            out.append(f"ceiling:{name}:cap_invalid")
            continue
        if not isinstance(c, dict):
            out.append(f"ceiling:{name}:missing")
            continue
        if not isinstance(c.get("mechanism"), str) or not c["mechanism"].strip():
            out.append(f"ceiling:{name}:mechanism_missing")
        if c.get("enforced") is not True:
            out.append(f"ceiling:{name}:not_enforced")
        if c.get("mechanism") in ("df", "statvfs", "sampled", "host"):
            out.append(f"ceiling:{name}:not_enforcing_source")
        if not positive_number(c.get("limit")):
            out.append(f"ceiling:{name}:limit_invalid")
        elif c["limit"] > cap:
            out.append(f"ceiling:{name}:above_cap")
    if isinstance(ceilings.get("storage_bytes"), dict):
        covered = ceilings["storage_bytes"].get("covers")
        if not isinstance(covered, (list, tuple)) or set(ROOTS) - set(covered):
            out.append("ceiling:storage_bytes:not_all_write_roots")
    return out


# H3 metric readings --------------------------------------------------------------------------------------------------------------------
def metric_refusals(readings, maxima):
    """readings[name] must be a finite non-negative number <= maxima[name]; thermal must be the literal 'unavailable' (H7)."""
    if not isinstance(readings, dict) or not isinstance(maxima, dict) or not maxima:
        return ["metric:missing"]
    out = []
    for name, limit in maxima.items():
        v = readings.get(name)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            out.append(f"metric:{name}:invalid")
        elif not positive_number(limit) or v > limit:
            out.append(f"metric:{name}:over_limit")
    if readings.get("thermal") != "unavailable":
        out.append("metric:thermal:not_marked_unavailable")
    return out


# H6 ---------------------------------------------------------------------------------------------------------------------------------
def browser_refusals(path, trust, write_roots=(), version=None):
    """path: candidate binary; trust: {"sha256": hex, "version": str}; version: version string reported by the binary (supplied)."""
    if not isinstance(path, str) or not path:
        return ["browser:missing"]
    if path == MAC_CHROME:
        return ["browser:mac_path_refused"]
    p = Path(path)
    if not p.is_absolute():
        return ["browser:not_absolute"]
    if not isinstance(trust, dict) or not isinstance(trust.get("sha256"), str) or not isinstance(trust.get("version"), str):
        return ["browser:no_trust_record"]
    try:
        st = os.lstat(p)
    except OSError:
        return ["browser:missing"]
    if stat.S_ISLNK(st.st_mode):
        return ["browser:symlink"]
    if not stat.S_ISREG(st.st_mode):
        return ["browser:not_regular_file"]
    if not st.st_mode & stat.S_IXUSR:
        return ["browser:not_executable"]
    for root in write_roots:
        if _inside(p, Path(root)):
            return ["browser:inside_write_root"]
    h = hashlib.sha256()
    with open(p, "rb") as f:
        head = f.read(4)
        h.update(head)
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    out = []
    if head != ELF_MAGIC:
        out.append("browser:not_elf")
    if h.hexdigest() != trust["sha256"].lower():
        out.append("browser:hash_mismatch")
    if version != trust["version"]:
        out.append("browser:version_mismatch")
    return out


# H7 ---------------------------------------------------------------------------------------------------------------------------------
def platform_refusals(platform, has_proc_stat, has_pidfd):
    out = []
    if platform != ALLOWED_PLATFORM:
        out.append("platform:unsupported")
    if has_proc_stat is not True:
        out.append("platform:no_proc_start_ticks")
    if has_pidfd is not True:
        out.append("platform:no_pidfd")
    return out


# H8 ---------------------------------------------------------------------------------------------------------------------------------
def _inside(child, parent):
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _has_symlink_component(p):
    cur = Path(p.anchor)
    for part in p.parts[1:]:
        cur = cur / part
        try:
            if stat.S_ISLNK(os.lstat(cur).st_mode):
                return True
        except OSError:
            return False
    return False


def roots_refusals(roots, checkout):
    """roots: {name: absolute path} for every name in ROOTS; each must exist, be empty, real, non-overlapping and outside protected dirs."""
    if not isinstance(roots, dict):
        return ["roots:missing"]
    out, resolved = [], {}
    checkout = Path(checkout)
    for name in ROOTS:
        raw = roots.get(name)
        if not isinstance(raw, str) or not raw:
            out.append(f"roots:{name}:missing")
            continue
        p = Path(raw)
        if not p.is_absolute():
            out.append(f"roots:{name}:not_absolute")
            continue
        if ".." in p.parts:
            out.append(f"roots:{name}:dotdot")
            continue
        if _has_symlink_component(p):
            out.append(f"roots:{name}:symlink")
            continue
        if not p.is_dir():
            out.append(f"roots:{name}:not_directory")
            continue
        if any(p.iterdir()):
            out.append(f"roots:{name}:not_fresh")
        if _inside(p, checkout) or _inside(checkout, p):
            out.append(f"roots:{name}:overlaps_checkout")
        for prot in PROTECTED:
            if _inside(p, checkout / prot):
                out.append(f"roots:{name}:inside_protected_{prot}")
        resolved[name] = p
    names = sorted(resolved)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if _inside(resolved[a], resolved[b]) or _inside(resolved[b], resolved[a]):
                out.append(f"roots:overlap:{a}:{b}")
    return out


def write_target_ok(root, relative):
    """True only if `relative` stays under `root` lexically and after resolution (no `..`, no absolute, no symlink escape)."""
    if not isinstance(relative, str) or not relative or os.path.isabs(relative) or ".." in Path(relative).parts:
        return False
    root = Path(root)
    target = root / relative
    if _has_symlink_component(target):
        return False
    return _inside(target.resolve(), root.resolve())


# H9 ---------------------------------------------------------------------------------------------------------------------------------
def fixture_refusals(manifest, fixture_root):
    if not isinstance(manifest, list) or not manifest:
        return ["fixtures:manifest_missing"]
    if not isinstance(fixture_root, str) or not os.path.isabs(fixture_root):
        return ["fixtures:root_not_absolute"]
    root = Path(fixture_root)
    out, declared = [], set()
    for e in manifest:
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) and e.get(k)
                                              for k in ("path", "sha256", "generator", "generator_version", "ground_truth_sha256")):
            out.append("fixtures:entry_malformed")
            continue
        if not write_target_ok(root, e["path"]):
            out.append(f"fixtures:{e['path']}:escape")
            continue
        declared.add(e["path"])
        f = root / e["path"]
        if not f.is_file():
            out.append(f"fixtures:{e['path']}:missing")
            continue
        if hashlib.sha256(f.read_bytes()).hexdigest() != e["sha256"].lower():
            out.append(f"fixtures:{e['path']}:hash_mismatch")
    if root.is_dir():
        for f in root.rglob("*"):
            if f.is_file() and f.relative_to(root).as_posix() not in declared:
                out.append(f"fixtures:{f.relative_to(root).as_posix()}:undeclared")
    return out


# H10 --------------------------------------------------------------------------------------------------------------------------------
def identity_matches(expected, observed):
    """expected/observed = (pid, start_tick, boot_id). All three must match exactly; any None refuses."""
    if not (isinstance(expected, tuple) and isinstance(observed, tuple) and len(expected) == len(observed) == 3):
        return False
    if any(x is None for x in expected + observed):
        return False
    if not (nonneg_int(expected[0]) and nonneg_int(expected[1])):
        return False
    return expected == observed


# H11 --------------------------------------------------------------------------------------------------------------------------------
def run_outcome(child_exit, watchdog_alive, final_ack, guard_write_ok):
    if watchdog_alive is not True or final_ack is not True or guard_write_ok is not True:
        return "failed_closed"
    if child_exit != 0 or isinstance(child_exit, bool):
        return "failed"
    return "passed"


# H12 --------------------------------------------------------------------------------------------------------------------------------
def summary_refusals(summary, expected, inventory_digest):
    if not isinstance(summary, dict):
        return ["summary:missing"]
    out = []
    if not nonneg_int(expected) or expected == 0:
        out.append("summary:expected_invalid")
    if not isinstance(inventory_digest, str) or summary.get("inventory_digest") != inventory_digest:
        out.append("summary:inventory_digest_mismatch")
    for k in ("discovered", "run"):
        if not nonneg_int(summary.get(k)):
            out.append(f"summary:{k}_malformed")
        elif summary[k] != expected:
            out.append(f"summary:{k}_not_expected")
    for k in SUMMARY_ZERO:
        v = summary.get(k)
        if not nonneg_int(v):
            out.append(f"summary:{k}_malformed")
        elif v != 0:
            out.append(f"summary:{k}_nonzero")
    if summary.get("exit") != 0 or isinstance(summary.get("exit"), bool):
        out.append("summary:exit_nonzero")
    if summary.get("ending_verified") is not True:
        out.append("summary:ending_not_verified")
    return out


def suites_outcome(summaries, plan):
    """plan: [(suite, expected, digest)]. Stops at the first non-clean suite; later suites are 'not_started', never run."""
    results, stopped = [], False
    for i, (suite, expected, digest) in enumerate(plan):
        if stopped:
            results.append((suite, "not_started", []))
            continue
        s = summaries[i] if isinstance(summaries, list) and i < len(summaries) else None
        r = summary_refusals(s, expected, digest)
        results.append((suite, "clean" if not r else "refused", r))
        stopped = bool(r)
    return results


# Whole admission (H2-H9) -----------------------------------------------------------------------------------------------------------
def admit(record, checkout):
    """record: the founder-approved admission record (dict). Returns refusals; [] is the only admission."""
    if not isinstance(record, dict):
        return ["record:missing"]
    if record.get("approved_by_founder") is not True or not isinstance(record.get("approval_ref"), str):
        return ["record:no_founder_approval"]
    roots = record.get("roots") if isinstance(record.get("roots"), dict) else {}
    out = []
    out += platform_refusals(record.get("platform"), record.get("has_proc_stat"), record.get("has_pidfd"))
    out += entitlement_refusals(record.get("entitlement"), record.get("budget"))
    out += ceiling_refusals(record.get("ceilings"), record.get("caps"))
    out += metric_refusals(record.get("readings"), record.get("metric_maxima"))
    out += roots_refusals(record.get("roots"), checkout)
    out += browser_refusals(record.get("browser_path"), record.get("browser_trust"),
                            [v for v in roots.values() if isinstance(v, str)], record.get("browser_version"))
    out += fixture_refusals(record.get("fixtures"), record.get("fixture_root") or "")
    return out

"""Fail-closed admission contract for an opted-in cloud verification run (CW-CLOUD-INTEGRATION-HARNESS-01 rules H1-H14, corrected by
CW-CLOUD-INTEGRATION-HARNESS-02 criteria R1-R12).

Source only, UNTESTED. Pure checks over supplied readings: no subprocess, no browser, no network and no file writes. Every check returns a
list of named refusals and never raises on malformed input (unexpected errors become `<area>:check_error`). `schema_refusals` checks only
shape; `admit` also returns the trust refusals because no independent entitlement/enforcement verifier exists (R5, BLOCKED). A schema-valid
record is a self-described assertion, never real admission. Browser and fixture checks are stand-in filesystem checks, not binary signing
trust or host confinement, and give no TOCTOU guarantee.
"""
import hashlib
import math
import os
import re
import stat
from pathlib import Path, PurePosixPath

ALLOWED_PLATFORM = "linux"
ELF_MAGIC = b"\x7fELF"
MAC_CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CEILINGS = ("cpu_cores", "memory_bytes", "storage_bytes", "wall_seconds")
# Normalised (stripped, lower-case) mechanism names accepted per ceiling. Naming one is still only an assertion (R5).
MECHANISMS = {
    "cpu_cores": frozenset({"cgroup-v2-cpu.max"}),
    "memory_bytes": frozenset({"cgroup-v2-memory.max"}),
    "storage_bytes": frozenset({"size-bounded-tmpfs", "xfs-project-quota"}),
    "wall_seconds": frozenset({"pidfd-watchdog-sigkill"}),
}
ROOTS = ("evidence", "scratch", "temp", "profiles")
STORAGE_COVERAGE = frozenset(ROOTS + ("checkout", "fixtures"))
PROTECTED = ("evidence", "tests", "cw", "autoeval", "experiments")
REQUIRED_METRICS = ("memory_psi_avg10", "cpu_psi_avg10", "io_psi_avg10")
SUMMARY_ZERO = ("failures", "errors", "skipped", "expected_failures", "unexpected_successes", "load_errors")
SUMMARY_KEYS = frozenset(SUMMARY_ZERO + ("inventory_digest", "discovered", "run", "exit", "ending_verified"))
FIXTURE_KEYS = frozenset({"path", "sha256", "generator", "generator_version", "ground_truth_sha256"})
FIXTURE_GENERATORS = {}  # name -> tuple of versions. Empty: no fixture generator exists yet (R8 BLOCKED).
EXPECTED_PLAN_DIGEST = None  # sha256 of the approved immutable plan. None: no discovered inventory approved (R11 BLOCKED).
TRUST_UNVERIFIED = ("trust:entitlement_unverified", "trust:enforcement_unverified")
MAX_NUMBER = 10 ** 18
MAX_FIXTURES = 10_000
HEX64 = re.compile(r"[0-9a-f]{64}")


def _guard(area, fn, *args):
    """Run one check; any unexpected exception is a named refusal, never a crash or an admission (R2)."""
    try:
        out = fn(*args)
    except Exception:  # noqa: BLE001 - fail closed by design
        return [f"{area}:check_error"]
    return out if isinstance(out, list) else [f"{area}:check_error"]


def finite_number(v):
    """Real, finite, |v| <= MAX_NUMBER; bool and strings refused; huge ints compared without float conversion (R3)."""
    if isinstance(v, bool):
        return False
    if isinstance(v, int):
        return -MAX_NUMBER <= v <= MAX_NUMBER
    if isinstance(v, float):
        return math.isfinite(v) and -MAX_NUMBER <= v <= MAX_NUMBER
    return False


def positive_number(v):
    return finite_number(v) and v > 0


def strict_int(v):
    return type(v) is int and -MAX_NUMBER <= v <= MAX_NUMBER


def nonneg_int(v):
    return strict_int(v) and v >= 0


def nonblank(v):
    return isinstance(v, str) and bool(v.strip())


def hex64(v):
    return isinstance(v, str) and HEX64.fullmatch(v) is not None


def exact_keys(d, keys):
    return isinstance(d, dict) and set(d) == set(keys)


# H4 ---------------------------------------------------------------------------------------------------------------------------------
def entitlement_refusals(ent, budget):
    if not isinstance(ent, dict):
        return ["entitlement:missing"]
    out = []
    for k in ("verified_by", "verified_at", "source"):
        if not nonblank(ent.get(k)):
            out.append(f"entitlement:{k}_missing")
    if ent.get("overage_possible") is not False:
        out.append("entitlement:overage_not_excluded")
    if not (type(ent.get("incremental_cost")) is int and ent.get("incremental_cost") == 0):
        out.append("entitlement:incremental_cost_not_zero")
    allowance = ent.get("included_allowance")
    if not positive_number(allowance):
        out.append("entitlement:allowance_invalid")
    elif not positive_number(budget) or allowance < budget:
        out.append("entitlement:allowance_below_budget")
    return out


# H5 ---------------------------------------------------------------------------------------------------------------------------------
def ceiling_refusals(ceilings, caps):
    """ceilings[name] = {"mechanism", "enforced", "limit"[, "covers"]}; caps[name] = plan cap. Exactly the four names (R4)."""
    if not isinstance(ceilings, dict) or not isinstance(caps, dict):
        return ["ceiling:missing"]
    out = []
    if not exact_keys(caps, CEILINGS):
        out.append("ceiling:caps_schema")
    if not exact_keys(ceilings, CEILINGS):
        out.append("ceiling:ceilings_schema")
    for name in CEILINGS:
        c, cap = ceilings.get(name), caps.get(name)
        if not positive_number(cap):
            out.append(f"ceiling:{name}:cap_invalid")
            continue
        if not isinstance(c, dict):
            out.append(f"ceiling:{name}:missing")
            continue
        allowed_keys = {"mechanism", "enforced", "limit"} | ({"covers"} if name == "storage_bytes" else set())
        if set(c) != allowed_keys:
            out.append(f"ceiling:{name}:schema")
        mech = c.get("mechanism")
        if not nonblank(mech):
            out.append(f"ceiling:{name}:mechanism_missing")
        elif mech.strip().lower() not in MECHANISMS[name]:
            out.append(f"ceiling:{name}:not_enforcing_source")
        if c.get("enforced") is not True:
            out.append(f"ceiling:{name}:not_enforced")
        if not positive_number(c.get("limit")):
            out.append(f"ceiling:{name}:limit_invalid")
        elif c["limit"] > cap:
            out.append(f"ceiling:{name}:above_cap")
    storage = ceilings.get("storage_bytes")
    if isinstance(storage, dict):
        covered = storage.get("covers")
        if (not isinstance(covered, list) or not all(isinstance(x, str) for x in covered)
                or len(covered) != len(set(covered)) or set(covered) != STORAGE_COVERAGE):
            out.append("ceiling:storage_bytes:not_all_write_roots")
    return out


# H3 metric readings --------------------------------------------------------------------------------------------------------------------
def metric_refusals(readings, maxima):
    """Exactly REQUIRED_METRICS (+ thermal == 'unavailable', H7); each finite, >= 0 and <= its finite positive maximum (R4)."""
    if not isinstance(readings, dict) or not isinstance(maxima, dict):
        return ["metric:missing"]
    out = []
    if not exact_keys(maxima, REQUIRED_METRICS):
        out.append("metric:maxima_schema")
    if not exact_keys(readings, REQUIRED_METRICS + ("thermal",)):
        out.append("metric:readings_schema")
    for name in REQUIRED_METRICS:
        v, limit = readings.get(name), maxima.get(name)
        if not finite_number(v) or v < 0:
            out.append(f"metric:{name}:invalid")
        elif not positive_number(limit):
            out.append(f"metric:{name}:maximum_invalid")
        elif v > limit:
            out.append(f"metric:{name}:over_limit")
    if readings.get("thermal") != "unavailable" or not isinstance(readings.get("thermal"), str):
        out.append("metric:thermal:not_marked_unavailable")
    return out


# Canonical path helpers (H6, H8, H9; R6-R8) ------------------------------------------------------------------------------------------
class Unsafe(Exception):
    pass


def _symlink_component(p, allow_missing_tail=False):
    """True if any existing component of absolute `p` is a symlink. A missing component raises Unsafe unless allow_missing_tail (then the
    rest cannot be a symlink yet). Any other OSError raises Unsafe: unknown is never 'safe' (R7)."""
    cur = Path(p.anchor)
    for part in p.parts[1:]:
        cur = cur / part
        try:
            if stat.S_ISLNK(os.lstat(cur).st_mode):
                return True
        except FileNotFoundError:
            if allow_missing_tail:
                return False
            raise Unsafe("missing")
        except OSError:
            raise Unsafe("unreadable")
    return False


def canonical_dir(raw):
    """Return (Path, None) for an absolute, `..`-free, symlink-free existing directory equal to its realpath; else (None, reason)."""
    if not isinstance(raw, str) or not raw or "\x00" in raw:
        return None, "missing"
    p = Path(raw)
    if not p.is_absolute():
        return None, "not_absolute"
    if ".." in p.parts:
        return None, "dotdot"
    try:
        if _symlink_component(p):
            return None, "symlink"
        st = os.lstat(p)
    except Unsafe as e:
        return None, str(e)
    except OSError:
        return None, "unreadable"
    if not stat.S_ISDIR(st.st_mode):
        return None, "not_directory"
    if os.path.realpath(p) != str(p):
        return None, "not_canonical"
    return p, None


def _inside(child, parent):
    try:
        Path(child).relative_to(Path(parent))
        return True
    except ValueError:
        return False


def _real(p):
    return Path(os.path.realpath(p))


def _group_other_writable(st):
    return bool(st.st_mode & (stat.S_IWGRP | stat.S_IWOTH))


# H6 ---------------------------------------------------------------------------------------------------------------------------------
def browser_refusals(path, trust, write_roots=(), version=None):
    """Stand-in identity check of a supplied binary against a pinned trust record. Not code-signing trust; no TOCTOU guarantee (R6)."""
    if not isinstance(path, str) or not path or "\x00" in path:
        return ["browser:missing"]
    if path == MAC_CHROME or os.path.normpath(path) == MAC_CHROME:
        return ["browser:mac_path_refused"]
    p = Path(path)
    if not p.is_absolute():
        return ["browser:not_absolute"]
    if ".." in p.parts:
        return ["browser:dotdot"]
    if not (isinstance(trust, dict) and set(trust) == {"sha256", "version"} and hex64(trust.get("sha256"))
            and nonblank(trust.get("version"))):
        return ["browser:no_trust_record"]
    try:
        if _symlink_component(p):
            return ["browser:symlink"]
        st = os.lstat(p)
        parent_st = os.lstat(p.parent)
    except Unsafe as e:
        return ["browser:missing" if str(e) == "missing" else "browser:unreadable"]
    except OSError:
        return ["browser:unreadable"]
    if os.path.realpath(p) != str(p) or _real(p) == _real(MAC_CHROME):
        return ["browser:not_canonical"]
    if not stat.S_ISREG(st.st_mode):
        return ["browser:not_regular_file"]
    if not st.st_mode & stat.S_IXUSR:
        return ["browser:not_executable"]
    if _group_other_writable(st) or _group_other_writable(parent_st):
        return ["browser:writable_by_others"]
    if not isinstance(write_roots, (list, tuple)):
        return ["browser:write_roots_malformed"]
    for root in write_roots:
        if not isinstance(root, str) or not root:
            return ["browser:write_roots_malformed"]
        if _inside(p, _real(root)) or _inside(p, Path(root)):
            return ["browser:inside_write_root"]
    h = hashlib.sha256()
    try:
        fd = os.open(p, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(fd, "rb") as f:
            head = f.read(4)
            h.update(head)
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return ["browser:unreadable"]
    out = []
    if head != ELF_MAGIC:
        out.append("browser:not_elf")
    if h.hexdigest() != trust["sha256"]:
        out.append("browser:hash_mismatch")
    if not isinstance(version, str) or version != trust["version"]:
        out.append("browser:version_mismatch")
    return out


# H7 ---------------------------------------------------------------------------------------------------------------------------------
def platform_refusals(platform, has_proc_stat, has_pidfd):
    out = []
    if platform != ALLOWED_PLATFORM or not isinstance(platform, str):
        out.append("platform:unsupported")
    if has_proc_stat is not True:
        out.append("platform:no_proc_start_ticks")
    if has_pidfd is not True:
        out.append("platform:no_pidfd")
    return out


# H8 ---------------------------------------------------------------------------------------------------------------------------------
def roots_refusals(roots, checkout):
    """roots: exactly ROOTS -> canonical absolute fresh directories, pairwise non-overlapping (also by inode), outside the checkout (R7)."""
    if not isinstance(roots, dict):
        return ["roots:missing"]
    out, resolved, inodes = [], {}, {}
    if set(roots) != set(ROOTS):
        out.append("roots:schema")
    checkout_p = _real(checkout) if isinstance(checkout, (str, Path)) and str(checkout) else None
    if checkout_p is None:
        out.append("roots:checkout_unknown")
    for name in ROOTS:
        p, reason = canonical_dir(roots.get(name))
        if p is None:
            out.append(f"roots:{name}:{reason}")
            continue
        try:
            st = os.lstat(p)
            fresh = not any(True for _ in os.scandir(p))
        except OSError:
            out.append(f"roots:{name}:unreadable")
            continue
        if not fresh:
            out.append(f"roots:{name}:not_fresh")
        if checkout_p is not None:
            if _inside(p, checkout_p) or _inside(checkout_p, p):
                out.append(f"roots:{name}:overlaps_checkout")
            for prot in PROTECTED:
                if _inside(p, checkout_p / prot):
                    out.append(f"roots:{name}:inside_protected_{prot}")
        resolved[name] = p
        inodes[name] = (st.st_dev, st.st_ino)
    names = sorted(resolved)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if (_inside(resolved[a], resolved[b]) or _inside(resolved[b], resolved[a]) or inodes[a] == inodes[b]):
                out.append(f"roots:overlap:{a}:{b}")
    return out


def write_target_ok(root, relative):
    """True only if `relative` stays under canonical `root` lexically and after resolution. Never raises (R7)."""
    try:
        if not isinstance(relative, str) or not relative or "\x00" in relative or os.path.isabs(relative):
            return False
        if ".." in Path(relative).parts:
            return False
        root_p, reason = canonical_dir(root if isinstance(root, str) else str(root))
        if root_p is None:
            return False
        target = root_p / relative
        if _symlink_component(target, allow_missing_tail=True):
            return False
        return _inside(target.resolve(), root_p)
    except Exception:  # noqa: BLE001 - fail closed
        return False


# H9 ---------------------------------------------------------------------------------------------------------------------------------
def _canonical_relative(p):
    if not isinstance(p, str) or not p or "\\" in p or "\x00" in p or p.startswith("/"):
        return False
    parts = p.split("/")
    if any(x in ("", ".", "..") for x in parts):
        return False
    return PurePosixPath(p).as_posix() == p


def _raise(err):
    raise err


def fixture_refusals(manifest, fixture_root, write_roots=(), checkout=None, generators=None):
    """Verified-manifest fixtures in a canonical root outside checkout/write roots. Stand-in check; generators allowlist is immutable input."""
    generators = FIXTURE_GENERATORS if generators is None else generators
    if not isinstance(manifest, list) or not manifest:
        return ["fixtures:manifest_missing"]
    if len(manifest) > MAX_FIXTURES:
        return ["fixtures:manifest_oversize"]
    root, reason = canonical_dir(fixture_root)
    if root is None:
        return [f"fixtures:root_{reason}"]
    out = []
    try:
        if _group_other_writable(os.lstat(root)):
            out.append("fixtures:root_writable_by_others")
    except OSError:
        return ["fixtures:root_unreadable"]
    if checkout is not None and (_inside(root, _real(checkout)) or _inside(_real(checkout), root)):
        out.append("fixtures:root_overlaps_checkout")
    for w in write_roots if isinstance(write_roots, (list, tuple)) else ():
        if isinstance(w, str) and w and (_inside(root, _real(w)) or _inside(_real(w), root)):
            out.append("fixtures:root_overlaps_write_root")
            break
    declared = {}
    for e in manifest:
        if not isinstance(e, dict) or set(e) != FIXTURE_KEYS:
            out.append("fixtures:entry_malformed")
            continue
        path = e["path"]
        if not _canonical_relative(path):
            out.append("fixtures:entry_path_not_canonical")
            continue
        if path in declared:
            out.append(f"fixtures:{path}:duplicate")
            continue
        if not (hex64(e["sha256"]) and hex64(e["ground_truth_sha256"])):
            out.append(f"fixtures:{path}:digest_malformed")
            continue
        gen, ver = e["generator"], e["generator_version"]
        allowed = generators.get(gen) if isinstance(generators, dict) and isinstance(gen, str) else None
        if not isinstance(ver, str) or not isinstance(allowed, tuple) or ver not in allowed:
            out.append(f"fixtures:{path}:unknown_provenance")
            continue
        declared[path] = e["sha256"]
    seen = set()
    try:
        for dirpath, dirnames, filenames in os.walk(root, followlinks=False, onerror=_raise):
            for d in list(dirnames):
                if stat.S_ISLNK(os.lstat(os.path.join(dirpath, d)).st_mode):
                    out.append("fixtures:symlink_inside_root")
                    dirnames.remove(d)
            for fn in filenames:
                full = os.path.join(dirpath, fn)
                rel = Path(full).relative_to(root).as_posix()
                st = os.lstat(full)
                if not stat.S_ISREG(st.st_mode):
                    out.append(f"fixtures:{rel}:not_regular_file")
                    continue
                if rel not in declared:
                    out.append(f"fixtures:{rel}:undeclared")
                    continue
                seen.add(rel)
                h = hashlib.sha256()
                fd = os.open(full, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
                with os.fdopen(fd, "rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        h.update(chunk)
                if h.hexdigest() != declared[rel]:
                    out.append(f"fixtures:{rel}:hash_mismatch")
    except OSError:
        out.append("fixtures:unreadable")
        return out
    for rel in sorted(set(declared) - seen):
        out.append(f"fixtures:{rel}:missing")
    return out


# H10 --------------------------------------------------------------------------------------------------------------------------------
def _valid_identity(t):
    return (type(t) is tuple and len(t) == 3 and strict_int(t[0]) and t[0] > 0 and nonneg_int(t[1]) and nonblank(t[2]))


def identity_matches(expected, observed):
    """(pid, start_tick, boot_id), validated symmetrically (R9); exact match only. Supplied tuples; no pid is read or signalled here."""
    if not (_valid_identity(expected) and _valid_identity(observed)):
        return False
    return expected == observed


# H11 --------------------------------------------------------------------------------------------------------------------------------
def run_outcome(child_exit, watchdog_alive, final_ack, guard_write_ok):
    """Classifies supplied values only. These booleans are not evidence of a real watchdog or acknowledgement (R10)."""
    if watchdog_alive is not True or final_ack is not True or guard_write_ok is not True:
        return "failed_closed"
    if type(child_exit) is not int or child_exit != 0:
        return "failed"
    return "passed"


# H12 --------------------------------------------------------------------------------------------------------------------------------
def _summary_refusals(summary, expected, inventory_digest):
    if not isinstance(summary, dict):
        return ["summary:missing"]
    out = []
    if set(summary) - SUMMARY_KEYS:
        out.append("summary:unknown_key")
    if not nonneg_int(expected) or expected == 0:
        out.append("summary:expected_invalid")
    if not hex64(inventory_digest):
        out.append("summary:expected_digest_invalid")
    elif summary.get("inventory_digest") != inventory_digest:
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
    if type(summary.get("exit")) is not int or summary.get("exit") != 0:
        out.append("summary:exit_nonzero")
    if summary.get("ending_verified") is not True:
        out.append("summary:ending_not_verified")
    return out


def summary_refusals(summary, expected, inventory_digest):
    return _guard("summary", _summary_refusals, summary, expected, inventory_digest)


def plan_digest(plan):
    """sha256 over the canonical text of a validated plan [(suite, expected, digest)]."""
    text = "\n".join(f"{s}\t{n}\t{d}" for s, n, d in plan)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def plan_refusals(plan, expected_plan_digest):
    if not isinstance(plan, list) or not plan:
        return ["plan:malformed"]
    names = []
    for entry in plan:
        if not (type(entry) is tuple and len(entry) == 3 and nonblank(entry[0]) and strict_int(entry[1]) and entry[1] > 0
                and hex64(entry[2])):
            return ["plan:malformed"]
        names.append(entry[0])
    if len(names) != len(set(names)):
        return ["plan:duplicate_suite"]
    if expected_plan_digest is None:
        return ["plan:unbound"]
    if not hex64(expected_plan_digest) or plan_digest(plan) != expected_plan_digest:
        return ["plan:digest_mismatch"]
    return []


def _suites_outcome(summaries, plan, expected_plan_digest):
    pr = plan_refusals(plan, expected_plan_digest)
    if not pr and isinstance(summaries, list) and len(summaries) > len(plan):
        pr = ["plan:extra_summaries"]
    if pr:
        suites = [e[0] if type(e) is tuple and e and isinstance(e[0], str) else "?" for e in plan] if isinstance(plan, list) else []
        return [("plan", "refused", pr)] + [(s, "not_started", []) for s in suites]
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


def suites_outcome(summaries, plan, expected_plan_digest=EXPECTED_PLAN_DIGEST):
    """Stops at the first non-clean suite; later suites are 'not_started', never run. Unbound/malformed plan starts nothing (R11)."""
    try:
        return _suites_outcome(summaries, plan, expected_plan_digest)
    except Exception:  # noqa: BLE001 - fail closed
        return [("plan", "refused", ["plan:check_error"])]


# Whole admission (H2-H9) -----------------------------------------------------------------------------------------------------------
def _schema(record, checkout, generators):
    if not isinstance(record, dict):
        return ["record:missing"]
    if record.get("approved_by_founder") is not True or not nonblank(record.get("approval_ref")):
        return ["record:no_founder_approval"]
    roots = record.get("roots") if isinstance(record.get("roots"), dict) else {}
    write_roots = [v for v in roots.values() if isinstance(v, str) and v]
    out = []
    out += _guard("platform", platform_refusals, record.get("platform"), record.get("has_proc_stat"), record.get("has_pidfd"))
    out += _guard("entitlement", entitlement_refusals, record.get("entitlement"), record.get("budget"))
    out += _guard("ceiling", ceiling_refusals, record.get("ceilings"), record.get("caps"))
    out += _guard("metric", metric_refusals, record.get("readings"), record.get("metric_maxima"))
    out += _guard("roots", roots_refusals, record.get("roots"), checkout)
    out += _guard("browser", browser_refusals, record.get("browser_path"), record.get("browser_trust"), write_roots,
                  record.get("browser_version"))
    out += _guard("fixtures", fixture_refusals, record.get("fixtures"), record.get("fixture_root"), write_roots, checkout, generators)
    return out


def schema_refusals(record, checkout, generators=None):
    """Shape and filesystem stand-in checks only. [] means well-formed, NOT admitted (R5)."""
    return _guard("record", _schema, record, checkout, generators)


def admit(record, checkout, generators=None):
    """Returns refusals; [] is the only admission. Always includes TRUST_UNVERIFIED while no independent verifier exists (R5 BLOCKED)."""
    out = schema_refusals(record, checkout, generators)
    if out == ["record:missing"]:
        return out
    return out + list(TRUST_UNVERIFIED)

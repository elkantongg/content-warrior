"""CW-CLOUD-SUPPLEMENT-01 (docs/CLOUD_SUPPLEMENT_ACCEPTANCE.md L3-L6): Linux container readings for a supplementary regression. Linux only.

Not cw/resources.py, which stays the macOS guard. Files only, no subprocess. A value that cannot be read is None, and None never passes. Thermal is not
exposed here: it is the string "unavailable", never a number, and it is not equivalent to macOS thermal pressure.
"""
import os
import re

GIB, MIB = 1 << 30, 1 << 20
THERMAL = "unavailable"
NOTE = "Linux container readings; thermal unavailable and not equivalent to macOS thermal pressure or memory pressure levels"
# L4 (start) and L5 (stop). Fixed before code; justified against the observed quota in §1.
START = {"mem_some10": 1.0, "mem_full10": 0.5, "cpu_some10": 25.0, "cg_share": 0.25, "mem_avail": 8 * GIB, "swap_used": GIB // 4, "free": 10 * GIB, "out_bytes": 0}
STOP = {"mem_some10": 10.0, "mem_full10": 5.0, "cpu_some60": 90.0, "cg_share": 0.60, "mem_avail": 4 * GIB, "swap_growth": GIB // 4, "free": 5 * GIB, "out_bytes": 256 * MIB}
KEYS = ("mem_some10", "mem_full10", "cpu_some10", "cpu_some60", "cg_used", "cg_limit", "mem_total", "mem_avail", "swap_used", "free", "out_bytes")
UNLIMITED = 1 << 62


def _text(path):
    with open(path) as f:
        return f.read()


def _cgroup_files(proc_cgroup="/proc/self/cgroup", root="/sys/fs/cgroup"):
    """(usage file, limit file) of this process's memory cgroup: v1 `memory` controller, else v2. None when neither is found."""
    try:
        lines = _text(proc_cgroup).splitlines()
    except OSError:
        return None
    for x in lines:
        _, ctl, path = x.split(":", 2)
        if "memory" in ctl.split(","):
            d = os.path.join(root, "memory", path.lstrip("/"))
            if os.path.exists(os.path.join(d, "memory.limit_in_bytes")):
                return os.path.join(d, "memory.usage_in_bytes"), os.path.join(d, "memory.limit_in_bytes")
    for x in lines:
        if x.startswith("0::"):
            d = os.path.join(root, x[3:].lstrip("/"))
            if os.path.exists(os.path.join(d, "memory.max")):
                return os.path.join(d, "memory.current"), os.path.join(d, "memory.max")
    return None


SOURCES = {"psi_memory": "/proc/pressure/memory", "psi_cpu": "/proc/pressure/cpu", "meminfo": "/proc/meminfo", "cgroup": None, "disk": None}


def _psi(path):
    """{('some'|'full', 'avg10'|'avg60'): float}"""
    out = {}
    for x in _text(path).splitlines():
        kind, *rest = x.split()
        for kv in rest:
            k, v = kv.split("=")
            if k in ("avg10", "avg60"):
                out[(kind, k)] = float(v)
    return out


def _meminfo(path):
    out = {}
    for x in _text(path).splitlines():
        m = re.match(r"(\w+):\s+(\d+) kB", x)
        if m:
            out[m.group(1)] = int(m.group(2)) * 1024
    return out


def _cgroup(files):
    used, limit = (_text(f).strip() for f in files)
    return int(used), (UNLIMITED if limit == "max" else int(limit))


def folder_bytes(path, cap=100000):
    """Bytes of regular files below `path` (0 when it does not exist yet). None after `cap` entries: too many to count is not a reading."""
    total, n = 0, 0
    if not os.path.exists(path):
        return 0
    for d, dirs, files in os.walk(path):
        for f in files:
            n += 1
            if n > cap:
                return None
            try:
                total += os.lstat(os.path.join(d, f)).st_size
            except FileNotFoundError:
                pass
    return total


def readings(out, src=None):
    """One reading. `out`: the run's output folder (its size, and the disk it lies on). Every key is present; unreadable ones are None."""
    s = {**SOURCES, **(src or {})}
    r = dict.fromkeys(KEYS)
    r["thermal"], r["note"] = THERMAL, NOTE
    try:
        p = _psi(s["psi_memory"])
        r["mem_some10"], r["mem_full10"] = p[("some", "avg10")], p[("full", "avg10")]
    except (OSError, KeyError, ValueError):
        pass
    try:
        p = _psi(s["psi_cpu"])
        r["cpu_some10"], r["cpu_some60"] = p[("some", "avg10")], p[("some", "avg60")]
    except (OSError, KeyError, ValueError):
        pass
    try:
        m = _meminfo(s["meminfo"])
        r["mem_total"], r["mem_avail"], r["swap_used"] = m["MemTotal"], m["MemAvailable"], m["SwapTotal"] - m["SwapFree"]
    except (OSError, KeyError, ValueError):
        pass
    try:
        files = s["cgroup"] or _cgroup_files()
        if files:
            r["cg_used"], r["cg_limit"] = _cgroup(files)
    except (OSError, ValueError):
        pass
    try:
        st = os.statvfs(s["disk"] or (out if os.path.exists(out) else os.path.dirname(os.path.abspath(out))))
        r["free"] = st.f_bavail * st.f_frsize
    except OSError:
        pass
    try:
        r["out_bytes"] = folder_bytes(out)
    except OSError:
        pass
    return r


def _unreadable(r):
    bad = [k for k in KEYS if r.get(k) is None]
    return "a reading is unavailable (%s)" % ", ".join(bad) if bad else None


def _limit(r):
    """The cgroup limit that applies, or None when it is effectively unlimited (larger than the machine), which is refused."""
    return r["cg_limit"] if r["cg_limit"] <= r["mem_total"] else None


def start_problem(r, fresh=True):
    """Why a suite must not start (L4), or None. `fresh`: the first suite, whose output folder must be empty; later suites keep the L5 size cap."""
    why = _unreadable(r)
    if why:
        return why
    if r["thermal"] != THERMAL:
        return "thermal must be recorded as unavailable"
    lim = _limit(r)
    checks = (
        (lim is None, "the memory cgroup has no limit at or below the machine's memory"),
        (r["mem_some10"] > START["mem_some10"], "memory PSI some avg10 is %.2f; the start limit is %.2f" % (r["mem_some10"], START["mem_some10"])),
        (r["mem_full10"] > START["mem_full10"], "memory PSI full avg10 is %.2f; the start limit is %.2f" % (r["mem_full10"], START["mem_full10"])),
        (r["cpu_some10"] > START["cpu_some10"], "CPU PSI some avg10 is %.2f; the start limit is %.2f" % (r["cpu_some10"], START["cpu_some10"])),
        (lim and r["cg_used"] > START["cg_share"] * lim, "cgroup memory use is %.1f%% of its limit; the start limit is %.0f%%" % (100 * r["cg_used"] / (lim or 1), 100 * START["cg_share"])),
        (r["mem_avail"] < START["mem_avail"], "%.1f GiB memory available; %.0f GiB needed to start" % (r["mem_avail"] / GIB, START["mem_avail"] / GIB)),
        (r["swap_used"] > START["swap_used"], "swap use is %.2f GiB; the start limit is %.2f" % (r["swap_used"] / GIB, START["swap_used"] / GIB)),
        (r["free"] < START["free"], "%.1f GiB disk free; %.0f GiB needed to start" % (r["free"] / GIB, START["free"] / GIB)),
        (fresh and r["out_bytes"] > START["out_bytes"], "the output folder is not empty"),
        (r["out_bytes"] > STOP["out_bytes"], "the output folder exceeded %d MiB" % (STOP["out_bytes"] // MIB)),
    )
    return next((why for bad, why in checks if bad), None)


def stop_problem(r, base):
    """Why a running suite must stop (L5), or None. `base`: the reading at the start."""
    why = _unreadable(r)
    if why:
        return why
    if r["thermal"] != THERMAL:
        return "thermal must be recorded as unavailable"
    lim = _limit(r)
    checks = (
        (lim is None, "the memory cgroup has no limit at or below the machine's memory"),
        (r["mem_some10"] > STOP["mem_some10"], "memory PSI some avg10 reached %.2f" % r["mem_some10"]),
        (r["mem_full10"] > STOP["mem_full10"], "memory PSI full avg10 reached %.2f" % r["mem_full10"]),
        (r["cpu_some60"] > STOP["cpu_some60"], "CPU PSI some avg60 reached %.2f" % r["cpu_some60"]),
        (lim and r["cg_used"] > STOP["cg_share"] * lim, "cgroup memory use reached %.1f%% of its limit" % (100 * r["cg_used"] / (lim or 1))),
        (r["mem_avail"] < STOP["mem_avail"], "memory available fell to %.1f GiB" % (r["mem_avail"] / GIB)),
        (base.get("swap_used") is None or r["swap_used"] - base["swap_used"] > STOP["swap_growth"], "swap grew by more than %.2f GiB" % (STOP["swap_growth"] / GIB)),
        (r["free"] < STOP["free"], "disk free fell to %.1f GiB" % (r["free"] / GIB)),
        (r["out_bytes"] > STOP["out_bytes"], "the output folder exceeded %d MiB" % (STOP["out_bytes"] // MIB)),
    )
    return next((why for bad, why in checks if bad), None)

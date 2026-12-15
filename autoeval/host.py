"""Host measurements for F3-H.2A (docs/F3H2A_ACCEPTANCE.md PF4, BP9, BP10). macOS sysctl reads only: no installs, no
privileges, nothing changed. Any value that cannot be read is null with a reason (the runner fails closed on null)."""
import functools
import getpass
import platform
import re
import shutil
import socket
import subprocess
from pathlib import Path

GIB = 1024 ** 3
_SWAP = re.compile(r"total = ([\d.]+)M\s+used = ([\d.]+)M")


def _sysctl(*names):
    p = subprocess.run(["/usr/sbin/sysctl", "-n", *names], capture_output=True, text=True, timeout=10)
    if p.returncode != 0:
        raise OSError(p.stderr.strip()[:80] or "sysctl failed")
    return p.stdout.splitlines()


def sample():
    """free %, pressure level (1 normal, 2 warn, 4 critical) and swap. Never raises."""
    try:
        lv, pr, sw = _sysctl("kern.memorystatus_level", "kern.memorystatus_vm_pressure_level", "vm.swapusage")
        m = _SWAP.search(sw)
        return {"free_pct": int(lv), "pressure_level": int(pr),
                "swap_total_bytes": int(float(m.group(1)) * 1024 ** 2) if m else None,
                "swap_used_bytes": int(float(m.group(2)) * 1024 ** 2) if m else None, "basis": "sysctl"}
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        return {"free_pct": None, "pressure_level": None, "swap_total_bytes": None, "swap_used_bytes": None,
                "basis": f"unavailable: {type(e).__name__}"}


def machine():
    """Static machine facts for the environment report (BP6/B6)."""
    out = {"os": platform.system(), "os_release": platform.mac_ver()[0] or None, "arch": platform.machine()}
    try:
        cpu, mem, ncpu, perf, eff, model = _sysctl("machdep.cpu.brand_string", "hw.memsize", "hw.ncpu", "hw.perflevel0.physicalcpu",
                                                   "hw.perflevel1.physicalcpu", "hw.model")
        out.update(cpu=cpu, memory_bytes=int(mem), cores=int(ncpu), performance_cores=int(perf), efficiency_cores=int(eff),
                   hw_model=model)
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        out["machine_error"] = type(e).__name__
    try:
        p = subprocess.run(["/usr/bin/sw_vers", "-buildVersion"], capture_output=True, text=True, timeout=10)
        out["os_build"] = p.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        out["os_build"] = None
    return out


def disk(path):
    u = shutil.disk_usage(path)
    return {"total_bytes": u.total, "free_bytes": u.free}


def intensive_processes(names=("DaVinci Resolve", "Resolve", "LM Studio", "llama-server", "Docker", "Final Cut", "Premiere")):
    """Names only (no arguments, no paths): which known intensive applications are running."""
    try:
        p = subprocess.run(["/bin/ps", "-axo", "comm="], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    comms = [c.rsplit("/", 1)[-1] for c in p.stdout.splitlines()]
    return sorted({n for n in names for c in comms if n.lower() in c.lower()})


# ---------------------------------------------------------------- F3-H.2A.1 (docs/F3H2A1_ACCEPTANCE.md A4, §2)
@functools.lru_cache(maxsize=1)
def private_terms():
    """(text, replacement) pairs for committed evidence: home, git e-mail, host names, account name (A4). Read locally only."""
    out = [(str(Path.home()), "~")]
    try:
        p = subprocess.run(["/usr/bin/git", "config", "user.email"], capture_output=True, text=True, timeout=10)
        if p.stdout.strip():
            out.append((p.stdout.strip(), "<email>"))
    except (OSError, subprocess.SubprocessError):
        pass
    host = socket.gethostname()
    for h in sorted({host, host.split(".")[0]}, key=len, reverse=True):
        if len(h) >= 4:
            out.append((h, "<host>"))
    user = getpass.getuser()
    if len(user) >= 4:
        out.append((user, "<user>"))
    return tuple(out)


def sanitize(text, terms=None):
    for a, b in terms or private_terms():
        text = text.replace(a, b)
    return text


def available_estimate():
    """vm_stat free + inactive + speculative pages (an estimate of memory obtainable without swapping; labelled as such)."""
    try:
        p = subprocess.run(["/usr/bin/vm_stat"], capture_output=True, text=True, timeout=10)
        page = int(re.search(r"page size of (\d+) bytes", p.stdout).group(1))
        n = {k: int(re.search(rf"Pages {k}:\s+(\d+)", p.stdout).group(1)) for k in ("free", "inactive", "speculative")}
        return {"bytes": page * sum(n.values()), "pages": n, "page_size": page,
                "basis": "vm_stat free + inactive + speculative (estimate)"}
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError) as e:
        return {"bytes": None, "basis": f"unavailable: {type(e).__name__}"}


def resident_apps(min_bytes=500 * 1024 ** 2):
    """Resident memory summed by application name (no arguments, no paths), those above min_bytes only."""
    try:
        p = subprocess.run(["/bin/ps", "-axo", "rss=,comm="], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    tot = {}
    for line in p.stdout.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit():
            continue
        comm = parts[1]
        m = re.search(r"/([^/]+)\.app/", comm)
        name = m.group(1) if m else comm.rsplit("/", 1)[-1]
        tot[name] = tot.get(name, 0) + int(parts[0]) * 1024
    return sorted(({"app": k, "resident_bytes": v} for k, v in tot.items() if v >= min_bytes),
                  key=lambda x: -x["resident_bytes"])

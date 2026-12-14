"""Host measurements for F3-H.2A (docs/F3H2A_ACCEPTANCE.md PF4, BP9, BP10). macOS sysctl reads only: no installs, no
privileges, nothing changed. Any value that cannot be read is null with a reason (the runner fails closed on null)."""
import platform
import re
import shutil
import subprocess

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

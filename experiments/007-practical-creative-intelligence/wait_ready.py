"""Attempt 2 readiness gate (written 2026-12-05 14:43, before any polling). Read-only.

Founder instruction: proceed with attempt 2 once system conditions are suitable; if load or memory
pressure is still excessive after a 10-minute cap, stop and report rather than force the benchmark.
"Suitable" is fixed here before polling and is NOT an acceptance criterion: it only decides whether
the run starts. The run's stop rules and acceptance criteria are unchanged (session.py, README §5).

Sample every 30 s for at most 600 s. Ready when ALL hold on one sample:
  * 1-min load average <= 3.0 and 5-min load average <= 4.0 (10-core M4; post-boot indexing was
    the suspected cause of the 14:40 re-screen stop, load 1m up to 6.47)
  * swap growth over the trailing 2 minutes (5 samples) <= 100 MB (swap is stable)
  * memory_pressure free >= 50 %
  * no thermal/performance warning, no model loaded in Ollama, Resolve not busy
Exit 0 when ready (prints READY), 3 when the cap is reached (prints NOT_READY). Log: argv[1] (JSON).
"""
import json
import sys
import time
import urllib.request

import session as S

CAP_S, EVERY_S, WINDOW = 600, 30, 5


def la():
    v = S._sh(["sysctl", "-n", "vm.loadavg"]).split()
    return float(v[1]), float(v[2])


def main(path):
    t0, log = time.time(), []
    while True:
        s = S.sample_system()
        s["load_1m"], s["load_5m"] = la()
        s["models_loaded"] = [m.get("name") for m in S._get("/api/ps").get("models", [])]
        s["resolve_busy"] = S.resolve_busy()
        log.append(s)
        sw = [x["swap_used_mb"] for x in log[-WINDOW:]]
        growth = sw[-1] - sw[0] if len(sw) == WINDOW and None not in sw else None
        checks = {"load_1m": s["load_1m"] <= 3.0, "load_5m": s["load_5m"] <= 4.0,
                  "swap_stable": growth is not None and growth <= 100,
                  "mem_free": (s["mem_free_pct"] or 0) >= 50, "no_thermal": not s["thermal_warning"],
                  "no_model": not s["models_loaded"], "resolve_idle": not s["resolve_busy"]}
        s["swap_growth_2min_mb"], s["checks"] = growth, checks
        el = round(time.time() - t0)
        print(el, s["load_1m"], s["load_5m"], s["swap_used_mb"], growth, s["mem_free_pct"],
              [k for k, v in checks.items() if not v], flush=True)
        ready = all(checks.values())
        if ready or el + EVERY_S > CAP_S:
            json.dump({"criteria": __doc__, "ready": ready, "elapsed_s": el, "samples": log}, open(path, "w"), indent=1)
            print("READY" if ready else "NOT_READY", flush=True)
            sys.exit(0 if ready else 3)
        time.sleep(EVERY_S)


if __name__ == "__main__":
    main(sys.argv[1])

"""Start Content Warrior: python3 -m cw [--port 8765] [--data-dir PATH] [--open]
New single-use link for the running app: python3 -m cw --new-link [--data-dir PATH]

Stop with Ctrl-C (or SIGTERM to this process's own PID).
"""
import argparse
import fcntl
import os
import signal
import subprocess
import sys
from pathlib import Path

import json

from .media import JobRunner, Limits, Paths, Uploader, measure_storage
from .server import LAUNCH_TTL, make_server
from .runtime import Runtime
from .store import Store

DEFAULT_DATA = Path.home() / "Movies" / "CW-WORKSPACE"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m cw", description="Content Warrior local workspace")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1", help="loopback only; anything else is refused")
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    ap.add_argument("--open", action="store_true", help="open the launch link in the default browser")
    ap.add_argument("--new-link", action="store_true", help="print a new single-use link for the running app")
    ap.add_argument("--max-upload-mb", type=float, default=2048, help="reference upload size limit (MiB)")
    ap.add_argument("--max-duration-s", type=float, default=600, help="reference duration limit (seconds)")
    ap.add_argument("--max-workspace-mb", type=float, default=50 * 1024,
                    help="workspace storage quota: originals + analysis outputs (MiB)")
    ap.add_argument("--bridge-root", type=Path, default=None,
                    help="state root of the Resolve bridge v2.3 (default ~/Movies/CW-W3B); W3-B Editing Studio")
    a = ap.parse_args(argv)

    if a.new_link:
        return new_link(a.data_dir.expanduser().resolve())

    if a.host not in ("127.0.0.1", "localhost"):
        print(f"Refusing to bind {a.host!r}: Content Warrior serves 127.0.0.1 only.", file=sys.stderr)
        return 2
    if not (0 <= a.port <= 65535):
        print("Invalid port.", file=sys.stderr)
        return 2

    os.umask(0o077)  # database and WAL files readable by this user only
    data_dir = a.data_dir.expanduser().resolve()
    data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    # W1c R2: exclusive ownership of the workspace comes before anything that reads or changes it.
    lock_fd, holder = acquire_workspace(data_dir)
    if lock_fd is None:
        print(f"Another Content Warrior process{f' (pid {holder})' if holder else ''} is already using {data_dir}. "
              f"Nothing was changed. Use that instance, or stop it first.", file=sys.stderr)
        return 3
    # W1c R1: claim the port before any recovery, so a failed start changes nothing.
    try:
        httpd, app = make_server(None, a.port)
    except OSError as e:
        print(f"Cannot listen on 127.0.0.1:{a.port} ({e.strerror}). Another program may be using it; "
              f"nothing was stopped or changed. Choose another port with --port.", file=sys.stderr)
        return 2
    store = Store(data_dir / "cw.sqlite3")
    paths = Paths(data_dir)
    limits = Limits(max_upload_bytes=int(a.max_upload_mb * 2**20), max_duration_s=a.max_duration_s,
                    max_workspace_bytes=int(a.max_workspace_mb * 2**20))
    n_up, interrupted = store.recover_interrupted()
    n_part = paths.clean_partials()
    from .media import Space  # F4-C.1: one book of promised space for videos and pictures
    from .pictures import Pictures
    space = Space(store, paths.root, limits)
    app.pictures = Pictures(store, paths, limits, space)
    pics = app.pictures.recover()  # before the storage walk: finishes decided deletions, removes files of unfinished uploads
    store.clear_launch_codes()
    storage_scan = measure_storage(store, paths)  # one bounded walk; later views use DB sums
    runner = JobRunner(store, paths, limits)
    media = {"paths": paths, "limits": limits, "uploader": Uploader(store, paths, limits, space), "runner": runner,
             "storage_scan": storage_scan}
    app.store, app.media = store, media  # no request is served before serve_forever below
    app.runtime = Runtime(data_dir)  # W1f: disabled unless the founder authorised a runtime in runtime.json
    from .editing import DEFAULT_ROOT, BridgeClient, Editing  # W3-B
    app.editing = Editing(store, data_dir, BridgeClient((a.bridge_root or DEFAULT_ROOT).expanduser()))
    from .footage import Footage  # F4-A
    app.footage = Footage(store, paths, app.editing)
    from .edit_assist import EditAssist  # W3-C
    app.assist = EditAssist(store, app.editing)
    n_edit = app.editing.recover_interrupted()
    if n_edit:
        print(f"{n_edit} editing request(s) were in progress when Content Warrior stopped: marked for reconciliation.", flush=True)
    n_assist = app.assist.recover()  # W3-C closeout: proposals left executing by a stop are settled from the op record
    if n_assist:
        print(f"{len(n_assist)} assisted edit(s) were executing when Content Warrior stopped: settled as {n_assist}.", flush=True)
    from .production import Production  # W4-B closeout S6: a download whose outcome was never recorded is settled, never completed
    n_dl = Production(store, app.editing).recover()
    if n_dl:
        print(f"{n_dl} download(s) were in progress when Content Warrior stopped: recorded as interrupted.", flush=True)
    if pics["deletions_finished"] or pics["unfinished_files_removed"] or pics["missing_files"]:
        print(f"Pictures: {pics['deletions_finished']} deletion(s) finished, {pics['unfinished_files_removed']} file(s) of unfinished uploads removed, "
              f"{len(pics['missing_files'])} recorded file(s) missing.", flush=True)
    if app.editing.cleaned:
        print(f"{len(app.editing.cleaned)} unpublished render file(s) removed from deliverable folders: {app.editing.cleaned}", flush=True)

    url = f"http://127.0.0.1:{app.port}/launch?code={app.new_launch_code()}"
    (data_dir / "server.json").write_text(json.dumps({"port": app.port, "pid": os.getpid()}))
    runner.start()
    print("Content Warrior (W1f) is running on 127.0.0.1 only.", flush=True)
    if n_up or interrupted or n_part:
        print(f"Recovered after an interrupted run: {n_up} upload(s) and {len(interrupted)} analysis job(s) "
              f"marked failed (interrupted); {n_part} partial item(s) removed.", flush=True)
    print(f"Data: {data_dir / 'cw.sqlite3'}", flush=True)
    rs = app.runtime.status()
    print(f"AI runtime: {rs['label']}" + (f" ({rs['problem']})" if rs.get("problem") else ""), flush=True)
    print(f"Open this link (single use): {url}", flush=True)
    print(f"Process id {os.getpid()}. Stop with Ctrl-C.", flush=True)
    if a.open:
        subprocess.run(["open", url], check=False)

    def _term(signum, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _term)
    signal.signal(signal.SIGINT, _term)  # also when started in the background, where SIGINT is ignored
    try:
        httpd.serve_forever(poll_interval=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        runner.shutdown()
        app.pictures.shutdown()
        app.footage.shutdown()  # F4-A: ends only this app's own running inspection child, if any
        httpd.server_close()
        try:
            if json.loads((data_dir / "server.json").read_text()).get("pid") == os.getpid():
                (data_dir / "server.json").unlink()
        except (OSError, ValueError):
            pass
        print("Content Warrior stopped.", flush=True)
    return 0


def acquire_workspace(data_dir):
    """Exclusive, non-blocking flock on <data>/workspace.lock, held for the life of the process.
    The OS releases it when the process ends in any way (including SIGKILL), so it never goes stale.
    Returns (fd, None) or (None, holder pid text)."""
    fd = os.open(data_dir / "workspace.lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        holder = os.pread(fd, 32, 0).decode("ascii", "replace").strip()
        os.close(fd)
        return None, holder if holder.isdigit() else None
    os.ftruncate(fd, 0)
    os.pwrite(fd, f"{os.getpid()}\n".encode(), 0)
    return fd, None


def workspace_in_use(data_dir):
    """True if a running instance holds the workspace lock (shared-lock probe; never blocks)."""
    try:
        fd = os.open(data_dir / "workspace.lock", os.O_RDONLY)
    except FileNotFoundError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        fcntl.flock(fd, fcntl.LOCK_UN)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def new_link(data_dir):
    """Issue a single-use launch code to the running app through the shared database (mode 600,
    readable only by this user, the same trust as the terminal that started the app)."""
    try:
        if not workspace_in_use(data_dir):
            raise OSError("workspace lock is free")
        info = json.loads((data_dir / "server.json").read_text())
    except (OSError, ValueError, KeyError):
        print("Content Warrior is not running for this data folder. Start it with: python3 -m cw", file=sys.stderr)
        return 2
    store = Store(data_dir / "cw.sqlite3")
    code = store.add_launch_code(LAUNCH_TTL)
    print(f"Open this link (single use, valid {LAUNCH_TTL // 60} min): "
          f"http://127.0.0.1:{info['port']}/launch?code={code}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

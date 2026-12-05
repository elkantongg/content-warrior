"""Start Content Warrior: python3 -m cw [--port 8765] [--data-dir PATH] [--open]

Stop with Ctrl-C (or SIGTERM to this process's own PID).
"""
import argparse
import os
import signal
import subprocess
import sys
from pathlib import Path

from .server import make_server
from .store import Store

DEFAULT_DATA = Path.home() / "Movies" / "CW-WORKSPACE"


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python3 -m cw", description="Content Warrior local workspace")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1", help="loopback only; anything else is refused")
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_DATA)
    ap.add_argument("--open", action="store_true", help="open the launch link in the default browser")
    a = ap.parse_args(argv)

    if a.host not in ("127.0.0.1", "localhost"):
        print(f"Refusing to bind {a.host!r}: Content Warrior serves 127.0.0.1 only.", file=sys.stderr)
        return 2
    if not (0 <= a.port <= 65535):
        print("Invalid port.", file=sys.stderr)
        return 2

    os.umask(0o077)  # database and WAL files readable by this user only
    data_dir = a.data_dir.expanduser().resolve()
    data_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    store = Store(data_dir / "cw.sqlite3")

    try:
        httpd, app = make_server(store, a.port)
    except OSError as e:
        print(f"Cannot listen on 127.0.0.1:{a.port} ({e.strerror}). Another program may be using it; "
              f"nothing was stopped. Choose another port with --port.", file=sys.stderr)
        return 2

    url = f"http://127.0.0.1:{app.port}/launch?code={app.new_launch_code()}"
    print("Content Warrior (W1a) is running on 127.0.0.1 only.", flush=True)
    print(f"Data: {data_dir / 'cw.sqlite3'}", flush=True)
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
        httpd.server_close()
        print("Content Warrior stopped.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

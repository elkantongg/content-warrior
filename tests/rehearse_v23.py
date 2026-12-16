"""F4-C.1R R8: rehearses docs/V23_MIGRATION.md with its own commands, a temporary HOME and fictional data. Never touches the real home folder.
F4-C.3: the same procedure now ends at v24 (file name kept).
Run on request: python3 tests/rehearse_v23.py"""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from tests import harness, test_f4c1 as T  # noqa: E402


def main():
    home = Path(tempfile.mkdtemp(prefix="cw-rehearsal-")).resolve()
    assert home != Path.home().resolve() and "cw-rehearsal-" in home.name
    env = dict(os.environ, HOME=str(home))
    movies, W = home / "Movies", home / "Movies/CW-WORKSPACE"
    movies.mkdir()
    cmds = re.findall(r"```bash\n(.+?)\n```", (REPO / "docs/V23_MIGRATION.md").read_text(), re.S)
    out = {"steps": []}

    def sh(start, want=None, code=0, cwd=REPO):
        c = next(x for x in todo if x.startswith(start))
        todo.remove(c)
        r = subprocess.run(["/bin/zsh", "-c", c], env=env, cwd=cwd, capture_output=True, text=True)
        got = r.stdout.strip()
        ok = r.returncode == code and (want is None or got == want)
        out["steps"].append({"command": c, "exit": r.returncode, "output": got.replace(str(home), "<home>")[:120], "as_stated": ok})
        assert ok, (c, r.returncode, got, r.stderr)

    class App(harness.Server):  # the documented start command, on a free port
        def __init__(self, cwd):
            real = subprocess.Popen
            harness.subprocess.Popen = lambda cmd, **k: real([sys.executable, "-m", "cw", "--port", "0"], **{**k, "cwd": cwd, "env": env})
            try:
                super().__init__(W)
                started.append(self)
            finally:
                harness.subprocess.Popen = real

    def files(d):
        return {str(f.relative_to(d)): hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(d.rglob("*")) if f.is_file()}

    def rows(db):
        c = sqlite3.connect(f"file:{db}?immutable=1", uri=True)
        try:
            return {t: c.execute(f"SELECT * FROM {t} ORDER BY rowid").fetchall() for t in ("brands", "projects", "plans", "plan_revisions")}
        finally:
            c.close()

    todo, started = list(cmds), []
    try:
        old = home / "old"
        old.mkdir()
        subprocess.run("git archive b60a88a | tar -x -C " + str(old), shell=True, cwd=REPO, check=True)
        s = App(old)
        c = harness.Client(s)
        c.login()
        b = c.call("POST", "/api/brands", {"name": "Rehearsal (fictional)"})[1]["id"]
        p = c.call("POST", f"/api/brands/{b}/projects", {"name": "Spring (fictional)"})[1]["id"]
        base = f"/api/brands/{b}/projects/{p}"
        j = T.jpg(T.flat(320, 200))
        d = j[:2] + T.seg(0xE1, b"Exif\0\0" + T.tiff(6, b"REHEARSAL")) + j[2:]  # v22 refuses files with data after the end mark
        st, _, im = c.raw("POST", base + "/board-images", d, {"Origin": s.origin, "X-CW-CSRF": c.csrf, "Content-Type": "application/octet-stream", "X-CW-Filename": "a.jpg", "X-CW-Authorisation": "confirmed"})
        assert st == 201, im
        im = json.loads(im)["id"]
        pl = c.call("POST", base + "/planning/plans", {"from": "new"})[1]
        ct = pl["content"]
        ct["storyboard"]["cards"] = [{"id": "sb_old001", "scene_id": None, "caption": "Old card", "image": T.up(im), "origin": "founder"}]
        assert c.call("PUT", f"{base}/planning/plans/{pl['id']}", {"revision": 1, "deliverables": [], "content": ct})[0] == 200
        s.stop()
        before, data = files(W), rows(W / "cw.sqlite3")
        # 1. back up. The process list is the machine's own and is only read, so its command is not judged here
        todo.remove(next(x for x in todo if x.startswith("pgrep")))
        sh("du")
        sh("df")
        sh("test ! -s", "at rest")
        again = next(x for x in todo if x.startswith("test ! -e") and "v22-backup" in x)
        sh("test ! -e")
        todo.insert(0, again)
        sh("test ! -e", code=1)  # a second backup never overwrites the first
        sh("diff -r", "identical")
        sh('sqlite3 "file', "22\nok")
        # 2. migrate
        todo.remove("python3 -m cw")
        s = App(REPO)
        c = harness.Client(s)
        c.login()
        st, _, got = c.raw("GET", f"{base}/board-images/{im}")
        out["new_version_shows_the_picture"] = (st, got == d)
        out["new_version_shows_the_plan"] = c.call("GET", f"{base}/planning/plans/{pl['id']}")[1]["content"] == ct
        c.call("POST", "/api/brands", {"name": "Made after the migration (fictional)"})
        s.stop()
        sh('sqlite3 "file', "24\nok")
        # 2b. a start that fails AFTER the change: the same backup, with a pictures folder that cannot be read
        os.rename(W, movies / "kept")
        shutil.copytree(movies / "CW-WORKSPACE-v22-backup", W)
        os.chmod(W / "boards", 0)
        try:
            App(REPO).stop()
            out["start_failed_after_the_change"] = False
        except RuntimeError as e:
            out["start_failed_after_the_change"] = "PermissionError" in str(e)
        os.chmod(W / "boards", 0o700)
        look = next(x for x in todo if x.startswith("T="))
        sh("T=", "24\nok")
        # the case the copy exists for: the change sits in the journal only. A second connection stays open while the folder is copied
        c1 = sqlite3.connect(W / "cw.sqlite3")
        c1.executescript("PRAGMA wal_checkpoint(TRUNCATE); PRAGMA user_version=25;")
        out["journal_in_use"] = (W / "cw.sqlite3-wal").stat().st_size > 0
        todo.insert(0, look)
        sh("T=", "25\nok")
        c1.close()
        shutil.rmtree(W)
        os.rename(movies / "kept", W)
        out["old_rows_unchanged_by_migration"] = {k: x for k, x in rows(W / "cw.sqlite3").items() if k != "brands"} == {k: x for k, x in data.items() if k != "brands"}
        out["backup_untouched_by_migration"] = files(movies / "CW-WORKSPACE-v22-backup") == before
        try:
            App(old).stop()
            out["old_version_refuses_v24"] = False
        except RuntimeError as e:
            out["old_version_refuses_v24"] = "unsupported database schema version 24" in str(e)
        # 3. restore
        sh("test ! -e")
        sh("test ! -e")
        sh("diff -r", "identical")
        sh("mkdir")
        assert todo == ['cd "$HOME/cw-v22" && python3 -m cw'], todo
        s = App(home / "cw-v22")
        c = harness.Client(s)
        c.login()
        st, _, got = c.raw("GET", f"{base}/board-images/{im}")
        out["old_version_runs_on_restored_folder"] = (st, got == d, [x["name"] for x in c.call("GET", "/api/brands")[1]["brands"]])
        s.stop()
        out["restored_rows_equal_the_first"] = rows(W / "cw.sqlite3") == data
        out["v24_folder_kept_aside"] = (movies / "CW-WORKSPACE-v24-aside/cw.sqlite3").is_file()
        ok = (out["new_version_shows_the_picture"] == (200, True) and out["old_version_runs_on_restored_folder"] == (200, True, ["Rehearsal (fictional)"])
              and all(out[k] is True for k in out if k not in ("steps", "new_version_shows_the_picture", "old_version_runs_on_restored_folder")))
        out["result"] = "pass" if ok else "fail"
    finally:
        for s in started:  # also after a failed step: no server may outlive the rehearsal
            if s.proc.poll() is None:
                s.stop()
        (REPO / "evidence/f4c3").mkdir(parents=True, exist_ok=True)
        (REPO / "evidence/f4c3/rehearsal.json").write_text(json.dumps(out, indent=1))
        shutil.rmtree(home, ignore_errors=True)
    print(out.get("result", "stopped"))
    return 0 if out.get("result") == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())

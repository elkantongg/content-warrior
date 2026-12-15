"""Reference media: streaming upload, validation, storage and the bounded analysis job runner.

Storage (under the data directory, all folders mode 700, never served directly):
  media/<asset_id>/original.<mp4|mov>    the uploaded bytes, unmodified, mode 400
  analysis/<asset_id>/<job_id>/          analysis.json and frames/ of a completed job
  partial/uploads/<upload_id>.part       an upload in progress (deleted on failure or restart)
  partial/jobs/<job_id>/                 a job in progress (deleted on failure, cancel or restart)
Every path is built from server-generated ids; no request text ever becomes a path.
"""
import contextlib
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from . import analysis
from .store import Conflict, new_id, now

REPO_ROOT = Path(__file__).resolve().parent.parent
CHUNK = 1 << 20
MAGIC_BOXES = {b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"}
VIDEO_CODECS = {"h264", "hevc", "prores", "mpeg4", "vp9", "av1"}
INGEST_CHECKS = ["box structure (truncation)", "ffprobe metadata via the MP4/MOV demuxer", "media limits",
                 "decode of the first second", "decode of the last second"]
AUTHORISATION_TEXT = ("The founder confirmed they are authorised to store and analyse this material "
                      "for internal study.")


@dataclass
class Limits:
    max_upload_bytes: int = 2 << 30
    max_duration_s: float = 600.0
    max_side_px: int = 4096
    max_fps: float = 120.0
    max_frames: int = 36000
    min_free_after_bytes: int = 5 << 30
    max_workspace_bytes: int = 50 << 30  # W1c R5: originals + analysis outputs
    max_job_output_bytes: int = 1 << 30
    probe_timeout_s: float = 30.0

    def job_timeout(self, duration_s):
        return min(1800.0, 120.0 + 10.0 * duration_s)

    def public(self):
        return {"max_upload_bytes": self.max_upload_bytes, "max_duration_s": self.max_duration_s,
                "max_side_px": self.max_side_px, "max_fps": self.max_fps, "max_frames": self.max_frames,
                "containers": ["mp4", "mov"], "video_codecs": sorted(VIDEO_CODECS),
                "max_workspace_bytes": self.max_workspace_bytes, "min_free_after_bytes": self.min_free_after_bytes,
                "max_job_output_bytes": self.max_job_output_bytes}


class HeavyWork(Conflict):
    """F4-B.0 K3: refused because another heavy operation of this app is running. Nothing was started."""


class MediaGate:
    """F4-A N4: a footage inspection never overlaps another media operation of this app. F4-B.0 K3: neither does a render.
    Other operations keep their own rules between each other. They wait for a running inspection, which is bounded; during a render
    a founder's request is refused and a background analysis waits."""

    def __init__(self):
        self.cv, self.active, self.inspecting, self.rendering = threading.Condition(), 0, False, False

    @contextlib.contextmanager
    def other(self, wait_render=False):
        with self.cv:
            if self.rendering and not wait_render:
                raise HeavyWork("a render is running: try again when it has finished")
            self.cv.wait_for(lambda: not self.inspecting and not (self.rendering and wait_render))
            if self.rendering:
                raise HeavyWork("a render is running: try again when it has finished")
            self.active += 1
        try:
            yield
        finally:
            with self.cv:
                self.active -= 1
                self.cv.notify_all()

    def busy(self):
        with self.cv:
            return bool(self.active or self.inspecting or self.rendering)

    @contextlib.contextmanager
    def render(self):
        with self.cv:
            if self.active or self.inspecting or self.rendering:
                raise HeavyWork("another media operation is running (upload check, analysis, frame, inspection or render)")
            self.active, self.rendering = 1, True
        try:
            yield
        finally:
            with self.cv:
                self.active, self.rendering = 0, False
                self.cv.notify_all()

    def try_inspect(self):
        with self.cv:
            if self.active or self.inspecting:
                return False
            self.inspecting = True
            return True

    def done_inspecting(self):
        with self.cv:
            self.inspecting = False
            self.cv.notify_all()


GATE = MediaGate()


class UploadRejected(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status, self.message = status, message


class Paths:
    def __init__(self, data_dir):
        self.root = Path(data_dir)
        self.media = self.root / "media"
        self.analysis = self.root / "analysis"
        self.part_up = self.root / "partial" / "uploads"
        self.part_jobs = self.root / "partial" / "jobs"
        for d in (self.media, self.analysis, self.part_up, self.part_jobs):
            d.mkdir(parents=True, exist_ok=True, mode=0o700)

    def original(self, asset):
        return self.media / asset["id"] / asset["storage_name"]

    def job_dir(self, asset_id, job_id):
        return self.analysis / asset_id / job_id

    def clean_partials(self):
        """Startup: anything partial belongs to work that did not finish."""
        n = 0
        for d in (self.part_up, self.part_jobs):
            for child in d.iterdir():
                if child.is_dir() and not child.is_symlink():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink(missing_ok=True)
                n += 1
        return n


def _rmtree(p):
    shutil.rmtree(p, ignore_errors=True)


def dir_bytes(p):
    total = 0
    for dp, _, fns in os.walk(p):
        for fn in fns:
            try:
                total += os.lstat(os.path.join(dp, fn)).st_size
            except OSError:
                pass
    return total


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(CHUNK), b""):
            h.update(b)
    return h.hexdigest()


# ---------------------------------------------------------------- validation of an uploaded file
def _run(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, timeout=timeout)


def _rate(s):
    try:
        a, b = s.split("/")
        return float(a) / float(b) if float(b) else 0.0
    except (ValueError, AttributeError):
        return 0.0


def check_box_structure(path):
    """Walk the top-level ISO-BMFF/QuickTime boxes. A box that claims more bytes than the file
    holds means the file was truncated (ffprobe can still read a truncated 'faststart' file)."""
    import struct
    size = os.path.getsize(path)
    pos, n = 0, 0
    with open(path, "rb") as f:
        while pos < size:
            f.seek(pos)
            hdr = f.read(8)
            if len(hdr) < 8:
                raise UploadRejected(422, "the file ends inside a box header (truncated)")
            box, kind = struct.unpack(">I4s", hdr)
            if box == 1:
                ext = f.read(8)
                if len(ext) < 8:
                    raise UploadRejected(422, "the file ends inside a box header (truncated)")
                box = struct.unpack(">Q", ext)[0]
            elif box == 0:
                box = size - pos
            if box < 8 or pos + box > size:
                raise UploadRejected(422, f"box '{kind.decode('latin-1')}' extends beyond the end of the file (truncated)")
            pos += box
            n += 1
            if n > 10000:
                raise UploadRejected(422, "too many top-level boxes")
    return n


def inspect_upload(path, limits):
    """Probe a received file with ffprobe (MP4/MOV demuxer and file protocol only) and enforce the
    media limits. Returns (container, media summary). Raises UploadRejected."""
    check_box_structure(path)
    try:
        r = _run(["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-f", "mov", "-show_streams",
                  "-show_format", "-of", "json", "file:" + str(path)], limits.probe_timeout_s)
    except subprocess.TimeoutExpired:
        raise UploadRejected(422, "the file could not be inspected within the time limit")
    if r.returncode != 0:
        raise UploadRejected(422, "the file is not a readable MP4/MOV video (malformed or truncated)")
    try:
        pj = json.loads(r.stdout)
        fmt = pj["format"]
        streams = pj.get("streams", [])
    except (ValueError, KeyError):
        raise UploadRejected(422, "the file could not be inspected")
    if "mov" not in fmt.get("format_name", "").split(","):
        raise UploadRejected(415, "unsupported container: MP4 or MOV only")
    v = next((s for s in streams if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v:
        raise UploadRejected(422, "no video stream (audio-only or empty file)")
    codec = v.get("codec_name")
    if codec not in VIDEO_CODECS:
        raise UploadRejected(415, f"unsupported video codec {codec!r}")
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    if not (0 < w <= limits.max_side_px and 0 < h <= limits.max_side_px):
        raise UploadRejected(422, f"resolution {w}x{h} is outside the limit (each side 1–{limits.max_side_px} px)")
    try:
        duration = float(fmt.get("duration") or v.get("duration") or 0)
    except ValueError:
        duration = 0.0
    if not 0 < duration <= limits.max_duration_s:
        raise UploadRejected(422, f"duration {duration:.2f} s is outside the limit (up to {limits.max_duration_s:g} s)")
    fps = _rate(v.get("avg_frame_rate")) or _rate(v.get("r_frame_rate"))
    if not 0 < fps <= limits.max_fps:
        raise UploadRejected(422, f"frame rate {fps:.3f} fps is outside the limit (up to {limits.max_fps:g})")
    nb = int(v.get("nb_frames") or 0) or int(round(duration * fps))
    if nb > limits.max_frames:
        raise UploadRejected(422, f"about {nb} frames exceeds the limit of {limits.max_frames}")
    # Ingest validation (W1c R3): the first and the last second must decode. This catches a broken
    # start or tail cheaply; it is NOT complete verification. The analysis job decodes every frame,
    # and that result is reported separately as the complete decode check.
    for label, window in (("first", ["-t", "1"]), ("last", None)):
        pre = ["-sseof", "-1"] if window is None else []
        try:
            d = _run(["ffmpeg", "-v", "error", "-xerror", "-threads", "2", *pre, *analysis.src(path), "-map", "0:v:0",
                      *(window or []), "-f", "null", "-"], limits.probe_timeout_s)
        except subprocess.TimeoutExpired:
            raise UploadRejected(422, f"the {label} second of the video could not be decoded within the time limit")
        if d.returncode != 0:
            raise UploadRejected(422, f"the {label} second of the video does not decode (malformed or truncated data)")
    rot = 0
    for sd in v.get("side_data_list", []):
        if "rotation" in sd:
            try:
                rot = int(sd["rotation"])
            except (TypeError, ValueError):
                rot = 0
    container = "mov" if (fmt.get("tags", {}).get("major_brand", "").strip() == "qt") else "mp4"
    disp_w, disp_h = (h, w) if rot % 180 else (w, h)
    media = {"duration_s": duration, "width": w, "height": h, "display_width": disp_w, "display_height": disp_h,
             "rotation": rot, "video_codec": codec, "profile": v.get("profile"), "pix_fmt": v.get("pix_fmt"),
             "avg_frame_rate": v.get("avg_frame_rate"), "r_frame_rate": v.get("r_frame_rate"), "fps": round(fps, 4),
             "frames_estimate": nb, "color_transfer": v.get("color_transfer"),
             "hdr_transfer": v.get("color_transfer") in ("smpte2084", "arib-std-b67"),
             "audio": ({"codec": a.get("codec_name"), "channels": a.get("channels"), "sample_rate": a.get("sample_rate")}
                       if a else None),
             "format_name": fmt.get("format_name"), "major_brand": fmt.get("tags", {}).get("major_brand"),
             "ingest_checks": INGEST_CHECKS}
    return container, media


# ---------------------------------------------------------------- streaming upload
class Space:
    """F4-C.1 S9: one book of the space promised to uploads that are still running, so that simultaneous ones cannot pass the same check.
    F4-C.1R R4: what stays (quota and disk) apart from working files that go away again (disk only)."""

    def __init__(self, store, root, limits):
        self.store, self.root, self.limits, self.lock, self.held, self.temp = store, root, limits, threading.Lock(), 0, 0

    def _check(self, n, temp=0):
        if shutil.disk_usage(self.root).free - self.held - self.temp - n - temp < self.limits.min_free_after_bytes:
            raise UploadRejected(507, "not enough free disk space for this upload (5 GiB must remain free)")
        if self.store.workspace_bytes()["total"] + self.held + n > self.limits.max_workspace_bytes:
            raise UploadRejected(507, "the workspace storage quota (originals + analysis outputs) would be exceeded")

    def check(self, n):
        with self.lock:
            self._check(n)

    @contextlib.contextmanager
    def reserve(self, n, temp=0):
        with self.lock:
            self._check(n, temp)
            self.held += n
            self.temp += temp
        try:
            yield
        finally:
            with self.lock:
                self.held -= n
                self.temp -= temp

    def recheck(self, n, temp=0):
        """Just before publication: this work's own files are already on the disk, the promises to others still count."""
        with self.lock:
            if shutil.disk_usage(self.root).free - (self.held + self.temp - n - temp) < self.limits.min_free_after_bytes:
                raise UploadRejected(507, "free disk space fell while the file was being processed (5 GiB must remain free); nothing was stored")


class Uploader:
    """One upload at a time. The body is streamed in 1 MiB chunks to a partial file while it is
    hashed; it becomes an asset only after the full declared length arrived and validation passed."""

    def __init__(self, store, paths, limits, space=None):
        self.store, self.paths, self.limits = store, paths, limits
        self.lock, self.space = threading.Lock(), space or Space(store, paths.root, limits)

    def precheck(self, declared):
        if declared <= 0:
            raise UploadRejected(400, "empty upload")
        if declared > self.limits.max_upload_bytes:
            raise UploadRejected(413, f"file exceeds the upload limit of {self.limits.max_upload_bytes} bytes")
        self.space.check(declared)

    def receive(self, rfile, brand_id, project_id, filename, declared):
        """Returns the asset dict. On any failure the upload row is `failed`, no file remains."""
        if not self.lock.acquire(blocking=False):
            raise UploadRejected(429, "another upload is in progress; try again when it finishes")
        try:
            self.precheck(declared)
            with self.space.reserve(declared):
                return self._receive(rfile, brand_id, project_id, filename, declared)
        finally:
            self.lock.release()

    def _receive(self, rfile, brand_id, project_id, filename, declared):
        upload_id = self.store.start_upload(brand_id, project_id, filename, declared)
        part = self.paths.part_up / f"{upload_id}.part"
        received, h = 0, hashlib.sha256()
        final_dir = None
        try:
            fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as out:
                while received < declared:
                    try:
                        chunk = rfile.read(min(CHUNK, declared - received))
                    except (OSError, ValueError):  # socket timeout or reset
                        chunk = b""
                    if not chunk:
                        raise UploadRejected(400, f"upload interrupted after {received} of {declared} bytes")
                    if received == 0 and (len(chunk) < 12 or chunk[4:8] not in MAGIC_BOXES):
                        raise UploadRejected(415, "not an MP4/MOV file (signature check failed)")
                    out.write(chunk)
                    h.update(chunk)
                    received += len(chunk)
            with GATE.other():
                container, media = inspect_upload(part, self.limits)
            asset_id = new_id("as")
            final_dir = self.paths.media / asset_id
            final_dir.mkdir(mode=0o700)
            final = final_dir / f"original.{container}"
            os.replace(part, final)
            os.chmod(final, 0o400)
            asset = {"id": asset_id, "storage_name": final.name, "container": container, "bytes": received,
                     "sha256": h.hexdigest(), "media": media, "authorisation": AUTHORISATION_TEXT,
                     "authorised_at": now()}
            self.store.complete_upload(upload_id, asset)
            return self.store.get_asset(brand_id, project_id, asset_id), upload_id
        except UploadRejected as e:
            self.store.fail_upload(upload_id, received, e.message)
            raise
        except Conflict as e:
            self.store.fail_upload(upload_id, received, str(e))
            raise UploadRejected(409, str(e))
        except BaseException as e:
            self.store.fail_upload(upload_id, received, f"internal error: {type(e).__name__}")
            raise
        finally:
            part.unlink(missing_ok=True)
            if final_dir is not None and not self._asset_exists(final_dir.name):
                if final_dir.exists():
                    for f in final_dir.iterdir():
                        os.chmod(f, 0o600)
                    _rmtree(final_dir)

    def _asset_exists(self, asset_id):
        with self.store._conn() as c:
            return c.execute("SELECT 1 FROM assets WHERE id=?", (asset_id,)).fetchone() is not None


# ---------------------------------------------------------------- analysis jobs
class JobRunner(threading.Thread):
    """Runs one analysis at a time in a worker process (`python3 -m cw.analysis`) started in its
    own process group, so it and its ffmpeg children can be stopped by that exact group id.
    Progress = stages the worker reports as completed. Enforces timeout, output size and cancel."""

    POLL = 0.2

    def __init__(self, store, paths, limits):
        super().__init__(name="cw-jobs", daemon=True)
        self.store, self.paths, self.limits = store, paths, limits
        self.wake = threading.Event()
        self.stopping = threading.Event()
        self.proc = None
        self.proc_lock = threading.Lock()
        self.last_pgid = None

    def run(self):
        while not self.stopping.is_set():
            job = self.store.next_queued_job()
            if not job:
                self.wake.wait(1.0)
                self.wake.clear()
                continue
            try:
                self.process(job)
            except Exception:
                import traceback
                traceback.print_exc()
                try:
                    self.store.finish_job(job["id"], "failed", "internal error in the job runner")
                except Exception:
                    pass

    def shutdown(self):
        """Called on application stop: the running worker group is stopped; the job is recorded
        as interrupted at the next start (never as completed)."""
        self.stopping.set()
        self.wake.set()
        with self.proc_lock:
            if self.proc is not None:
                self._kill_group(self.proc)

    @staticmethod
    def _reap(proc):
        """Reap the worker if it has exited (macOS refuses killpg with EPERM while the group
        leader is an unreaped zombie). Keeps its rusage for the job record."""
        if proc.returncode is not None:
            return
        try:
            pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
        except ChildProcessError:
            return
        if pid:
            proc.returncode = os.waitstatus_to_exitcode(status)
            proc.cw_rusage = ru

    def _kill_group(self, proc):
        pgid = proc.pid  # the worker is its own session leader: pgid == its pid (we started it)
        for sig, wait in ((signal.SIGTERM, 3.0), (signal.SIGKILL, 2.0)):
            try:
                os.killpg(pgid, sig)
            except ProcessLookupError:
                self._reap(proc)
                return
            except PermissionError:
                self._reap(proc)  # zombie leader; its children (if any) are signalled below
                try:
                    os.killpg(pgid, sig)
                except (ProcessLookupError, PermissionError):
                    pass
            t0 = time.time()
            while time.time() - t0 < wait:
                self._reap(proc)
                if not _group_alive(pgid):
                    return
                time.sleep(0.05)

    def process(self, job):
        with GATE.other(wait_render=True):  # F4-A N4, F4-B.0 K3
            self._process(job)

    def _process(self, job):
        if not self.store.start_job(job["id"]):
            return
        # W1c R5: a job may write up to max_job_output_bytes; refuse to start if that could break
        # the workspace quota or the free-disk reserve.
        used = self.store.workspace_bytes()["total"]
        if used + self.limits.max_job_output_bytes > self.limits.max_workspace_bytes:
            self.store.finish_job(job["id"], "failed", "not started: the workspace storage quota could be exceeded "
                                  "by this analysis's output (see Storage)")
            return
        if shutil.disk_usage(self.paths.root).free - self.limits.max_job_output_bytes < self.limits.min_free_after_bytes:
            self.store.finish_job(job["id"], "failed", "not started: not enough free disk space (5 GiB must remain free)")
            return
        asset = self.store.get_asset(job["brand_id"], job["project_id"], job["asset_id"])
        src = self.paths.original(asset)
        work = self.paths.part_jobs / job["id"]
        _rmtree(work)
        work.mkdir(mode=0o700)
        out = work / "out"
        params_file = work / "params.json"
        params = dict(job["params"])
        params_file.write_text(json.dumps(params))
        timeout = self.limits.job_timeout(asset["media"]["duration_s"])
        err_f = open(work / "stderr.txt", "wb")
        t0 = time.time()
        stages = list(analysis.STAGES)
        outcome, reason, rusage = None, None, None
        with self.proc_lock:
            if self.stopping.is_set():
                err_f.close()
                return
            proc = subprocess.Popen([sys.executable, "-m", "cw.analysis", str(src), str(out), str(params_file)],
                                    cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=err_f, stdin=subprocess.DEVNULL,
                                    start_new_session=True)
            self.proc = proc
            self.last_pgid = proc.pid
        lines = []
        reader = threading.Thread(target=lambda: [lines.append(l) for l in proc.stdout], daemon=True)
        reader.start()
        seen, last_size_check = 0, 0.0
        try:
            while True:
                while seen < len(lines):
                    try:
                        msg = json.loads(lines[seen])
                    except ValueError:
                        msg = {}
                    seen += 1
                    st = msg.get("stage_done")
                    if st in stages:
                        i = stages.index(st)
                        self.store.job_stage_done(job["id"], st, stages[i + 1] if i + 1 < len(stages) else "storing")
                pid, status, ru = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    proc.returncode = os.waitstatus_to_exitcode(status)
                    rusage = ru
                    break
                if self.stopping.is_set():
                    outcome, reason = "interrupted", "application stopping"
                elif self.store.cancel_requested(job["id"]):
                    outcome, reason = "cancelled", "cancelled by the founder during processing"
                elif time.time() - t0 > timeout:
                    outcome, reason = "failed", f"exceeded the processing time limit of {timeout:.0f} s"
                elif time.time() - last_size_check > 1.0:
                    last_size_check = time.time()
                    if dir_bytes(work) > self.limits.max_job_output_bytes:
                        outcome, reason = "failed", "exceeded the analysis output limit"
                if outcome:
                    self._kill_group(proc)
                    if proc.returncode is None:
                        try:
                            _, status, rusage = os.wait4(proc.pid, 0)
                            proc.returncode = os.waitstatus_to_exitcode(status)
                        except ChildProcessError:
                            pass
                    rusage = rusage or getattr(proc, "cw_rusage", None)
                    break
                time.sleep(self.POLL)
        finally:
            with self.proc_lock:
                self.proc = None
            reader.join(timeout=2)
            err_f.close()
        wall = time.time() - t0
        resources = {"wall_s": round(wall, 3), "worker_pid": proc.pid, "worker_returncode": proc.returncode,
                     "worker_group_alive_after": _group_alive(proc.pid)}
        if rusage is not None:
            resources.update({"worker_cpu_user_s": round(rusage.ru_utime, 3),
                              "worker_cpu_sys_s": round(rusage.ru_stime, 3),
                              "worker_peak_rss_mb_os": round(rusage.ru_maxrss / 2**20, 1)})
        if outcome == "interrupted":
            _rmtree(work)
            return  # recorded as interrupted by recover_interrupted() at the next start
        if outcome in ("cancelled", "failed"):
            _rmtree(work)
            self.store.finish_job(job["id"], outcome, reason, resources)
            return
        if proc.returncode != 0:
            tail = (work / "stderr.txt").read_bytes()[-600:].decode("utf-8", "replace")
            _rmtree(work)
            self.store.finish_job(job["id"], "failed", f"analysis worker exited {proc.returncode}: {tail.strip()[-400:]}",
                                  resources)
            return
        self._store_result(job, asset, work, out, resources)

    def _store_result(self, job, asset, work, out, resources):
        final = self.paths.job_dir(asset["id"], job["id"])
        try:
            res = json.loads((out / "analysis.json").read_text())
            for side in ("source_before", "source_after"):
                if res[side]["sha256"] != asset["sha256"]:
                    raise ValueError("the stored original's hash changed during analysis")
            resources.update({"analysis_wall_s": res["resources"]["wall_s"],
                              "worker_peak_rss_self_mb": res["resources"]["peak_rss_self_mb"],
                              "largest_child_peak_rss_mb": res["resources"]["peak_rss_largest_child_mb"],
                              "bytes_written": res["resources"]["bytes_written"]})
            summary = build_summary(res)
            final.parent.mkdir(mode=0o700, exist_ok=True)
            os.replace(out, final)
            self.store.complete_job(job, res["evidence"], summary, resources, res["version"], dir_bytes(final))
        except Exception as e:
            _rmtree(final)
            _rmtree(work)
            self.store.finish_job(job["id"], "failed", f"result could not be stored: {e}", resources)
            return
        _rmtree(work)


def _group_alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def build_summary(res):
    """What the interface needs beyond the evidence rows. Everything is copied from the analysis
    output; the audio envelope is a labelled reduction (max per bucket) of the 100 ms windows."""
    env = []
    if res.get("audio"):
        w = res["audio"]["windows_100ms"]
        step = max(1, -(-len(w) // 600))
        for k in range(0, len(w), step):
            b = w[k:k + step]
            env.append([round(b[0]["t"], 2), max(x["rms_dbfs"] for x in b), max(x["peak_dbfs"] for x in b)])
    v = res["metadata"].get("video") or {}
    rot = v.get("rotation", 0)
    return {
        "version": res["version"], "labels": res["labels"], "capabilities": res["capabilities"],
        "warnings": res["warnings"], "params": res["params"], "metadata": res["metadata"],
        "frame_count": res["frame_count"], "duration_s": res["duration_s"],
        "display": {"rotation": rot, "width": v.get("height") if rot % 180 else v.get("width"),
                    "height": v.get("width") if rot % 180 else v.get("height")},
        "extracted": {k: {"jpg": e.get("jpg"), "png": e.get("png"), "pts": e.get("pts")}
                      for k, e in res["extracted"].items() if "error" not in e},
        "audio_envelope": {"bucket_s": round(0.1 * (max(1, -(-len(res["audio"]["windows_100ms"]) // 600))), 2)
                           if res.get("audio") else None,
                           "columns": ["t_s", "max_rms_dbfs", "max_peak_dbfs"], "points": env},
        "low_margin_cuts": [c["frame"] for c in res["cuts"] if c.get("low_margin")],
        "source_sha256": res["source_after"]["sha256"],
    }


def measure_storage(store, paths):
    """Startup only (W1c R5/R6): measure completed jobs that have no stored size yet (jobs from
    before W1c), and list items on disk that no DB record accounts for. Nothing is deleted."""
    for job_id, asset_id in store.jobs_missing_storage():
        store.record_job_storage(job_id, dir_bytes(paths.job_dir(asset_id, job_id)))
    assets = store.asset_ids()
    jobs = store.completed_job_dirs()
    orphans = []
    with store._conn() as c:  # F4-C.1 A3: pictures and their copies
        known = {r[0] for r in c.execute("SELECT name FROM picture_files WHERE state='present'")}
    boards = paths.root / "boards"
    for f in sorted(boards.iterdir()) if boards.is_dir() else []:
        if f.name not in known:
            orphans.append({"area": "boards", "name": f.name, "bytes": dir_bytes(f) if f.is_dir() and not f.is_symlink() else f.lstat().st_size})
    for d in sorted(paths.media.iterdir()):
        if d.name not in assets:
            orphans.append({"area": "media", "name": d.name, "bytes": dir_bytes(d) if d.is_dir() else d.lstat().st_size})
    for a in sorted(paths.analysis.iterdir()):
        kids = list(a.iterdir()) if a.is_dir() and not a.is_symlink() else [a]
        for j in kids:
            if (a.name, j.name) not in jobs:
                orphans.append({"area": "analysis", "name": f"{a.name}/{j.name}" if j is not a else a.name,
                                "bytes": dir_bytes(j) if j.is_dir() else j.lstat().st_size})
    return {"scanned_at": now(), "unaccounted": orphans[:200], "unaccounted_count": len(orphans),
            "unaccounted_bytes": sum(o["bytes"] for o in orphans)}

"""F4-C.3 stills from source footage (docs/F4C3_ACCEPTANCE.md M26, Y8-Y10). One explicit click takes one numbered frame of a clip that was inspected and has
not changed since. The app does not know what the frame shows. The picture itself, its copies and its permission belong to cw/pictures.py."""
import json

from . import validation as v
from .footage import replaced, stat_of
from .pictures import blocked, deleted, place, still_of
from .store import Conflict, NotFound

MAX_FRAME = 4500  # the decoder reads every frame before the wanted one, inside the time limit


class Stills:
    def __init__(self, store, pictures, footage):
        self.store, self.pictures, self.footage = store, pictures, footage

    def take(self, b, p, body):
        """(picture, taken now?). A frame that was taken before is the same picture: nothing is decoded again."""
        self.store.get_project(b, p)
        v._check_keys(body, ["source", "ref", "frame", "clip_sha256", "authorised"], required=("source", "ref", "frame", "clip_sha256", "authorised"))
        if body["authorised"] is not True:
            raise Conflict("confirm that you are authorised to use this clip")
        n, (path, name, _) = v._int("frame", body["frame"], 0), self.footage.locate(b, p, body["source"], body["ref"])
        with self.store._conn() as c:
            st = self.footage.file_state(c, b, p, body["source"], body["ref"])
            if st["state"] != "inspected":
                raise Conflict(f"no still: {st['reason'] or st['state']}. Inspect the clip first")
            ins = st["inspection"]
            sha, P, t = ins["identity"]["sha256"], ins["properties"], ins["timing"] or {}
            if sha != body["clip_sha256"]:
                raise Conflict("no still: this is not the clip that was shown to you; look at it again")
            if blocked(c, b, sha):
                raise Conflict("permission for this clip was withdrawn; no still can be taken")
            got = c.execute("SELECT p.id, p.sha256 FROM picture_stills s JOIN pictures p ON p.id=s.picture_id WHERE s.brand_id=? AND s.clip_sha256=? AND s.frame=?", (b, sha, n)).fetchone()
            if got and deleted(c, b, got["sha256"]):
                raise Conflict("the still of this frame was permanently deleted from this workspace and cannot be taken again")
        title = f"{name[:200]} frame {n}.jpg"
        if got:
            return self._use(b, p, got["id"], title), False
        if n >= MAX_FRAME:
            raise v.ValidationError(f"stills are limited to the first {MAX_FRAME} frames of a clip")
        if t.get("complete") and n >= t.get("packets", n + 1):
            raise v.ValidationError(f"this clip has {t['packets']} frames; the last one is {t['packets'] - 1}")
        if P["hdr"]["value"] or P["dolby_vision"]["value"]:
            raise Conflict("no still: this is HDR footage, and its colours cannot be converted correctly here")
        size = (P["display_width"]["value"], P["display_height"]["value"])
        if not all(size) or max(size) > 8192:
            raise Conflict("no still: the shown size of this clip is not known or too large")

        def unchanged():
            now_, why = stat_of(path)
            if why or replaced(ins["identity"], now_):
                raise Conflict(f"no still: {why or 'the clip changed since it was inspected'}. Inspect it again")
        ms = t.get("median_interval_ms")
        return self.pictures.add_still(b, p, path, {"frame": n, "time_s": round(n * ms / 1000, 3) if ms and t.get("state") == "constant_measured" else None, "size": size, "filename": title,
                                                    "source": body["source"], "ref": body["ref"], "file_name": name, "clip_sha256": sha, "identity": ins["identity"]}, unchanged), True

    def _use(self, b, p, pid, title):
        def run(c):
            return place(c, b, p, pid, title, None)[0]
        return self.pictures.get(b, p, self.pictures.tx(run))

    def state(self, b, p, iid):
        """Where a still came from, and whether that file is still the same one. One look at the folder entry; the clip is not opened."""
        u = self.pictures.get(b, p, iid)
        with self.store._conn() as c:
            s = still_of(c, b, u["sha256"])
        if not s:
            raise NotFound("source frame of this picture")
        try:
            now_, why = stat_of(self.footage.locate(b, s["project_id"], s["source"], s["ref"])[0])
        except NotFound:
            now_, why = None, "the file is missing"
        changed = now_ and replaced(json.loads(s["clip_identity"]), now_)
        return {"image": u, "taken_at": s["created_at"], "clip": {"state": "missing" if why else "changed" if changed else "unchanged",
                "reason": why or ("the clip on disk is no longer the file this still was taken from" if changed else None)}}

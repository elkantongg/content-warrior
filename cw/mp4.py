"""F4-B.1R FI1, FI5: the sizes an MP4/MOV container states about its video track, read from the index (moov) only.

The stream's own size comes from ffprobe; a file can say something else here. Nothing is decoded, the file is opened read-only, and
whatever is missing, broken or over a limit is simply not returned: this reader never decides whether a file is usable.
"""
import os
import struct

MAX_MOOV = 64 << 20
MAX_BOXES = 20000


class Unusable(Exception):
    pass


def _u32(d, a):
    return struct.unpack_from(">I", d, a)[0]


def _boxes(d, a, b, left):
    """(type, start, end) of the boxes in d[a:b]. `left` is a one-item list that bounds all boxes of one file."""
    while a + 8 <= b:
        left[0] -= 1
        if left[0] < 0:
            raise Unusable("too many boxes")
        n, t, h = _u32(d, a), bytes(d[a + 4:a + 8]), 8
        if n == 1:
            if a + 16 > b:
                raise Unusable("a broken box")
            n, h = struct.unpack_from(">Q", d, a + 8)[0], 16
        elif n == 0:
            n = b - a
        if n < h or a + n > b:
            raise Unusable("a broken box")
        yield t, a + h, a + n
        a += n


def _moov(path):
    with open(path, "rb") as f:
        end, a = os.fstat(f.fileno()).st_size, 0
        for _ in range(10000):
            if a + 8 > end:
                break
            f.seek(a)
            h = f.read(16)
            n = _u32(h, 0)
            n = struct.unpack_from(">Q", h, 8)[0] if n == 1 and len(h) == 16 else n or end - a
            if n < 8 or a + n > end:
                break
            if h[4:8] == b"moov":
                if n > MAX_MOOV:
                    raise Unusable("the index is larger than %d MiB" % (MAX_MOOV >> 20))
                f.seek(a)
                return f.read(n)
            a += n
    raise Unusable("no index found")


def _child(d, box, path, left):
    for name in path:
        box = next((x for x in _boxes(d, box[1], box[2], left) if x[0] == name), None)
        if box is None:
            return None
    return box


def video_track(path, track_id=None):
    """{track_size, sample_size, pixel_aspect, clean_aperture} of one video track; None where the container does not say."""
    try:
        d, left = _moov(path), [MAX_BOXES]
        root = next(_boxes(d, 0, len(d), left))
        found = []
        for trak in [x for x in _boxes(d, root[1], root[2], left) if x[0] == b"trak"]:
            head, kind, desc = (_child(d, trak, p, left) for p in ((b"tkhd",), (b"mdia", b"hdlr"), (b"mdia", b"minf", b"stbl", b"stsd")))
            if head and kind and bytes(d[kind[1] + 8:kind[1] + 12]) == b"vide":
                found.append((_u32(d, head[1] + (20 if d[head[1]] == 1 else 12)), head, desc))
        mine = [x for x in found if x[0] == track_id] or (found if len(found) == 1 else [])
        if len(mine) != 1:
            raise Unusable("the video track could not be identified")
        _, head, desc = mine[0]
        size = [_u32(d, head[2] - 8) / 65536, _u32(d, head[2] - 4) / 65536]
        out = {"track_size": size if min(size) > 0 else None, "sample_size": None, "pixel_aspect": None, "clean_aperture": None}
        if desc and _u32(d, desc[1] + 4) == 1:  # several sample descriptions: no single stated size
            a = desc[1] + 8
            n = _u32(d, a)
            if n < 86 or a + n > desc[2]:
                raise Unusable("a broken sample description")
            size = list(struct.unpack_from(">HH", d, a + 32))
            out["sample_size"] = size if min(size) > 0 else None
            try:
                kids = {t: (x, y) for t, x, y in _boxes(d, a + 86, a + n, left)}
            except Unusable:
                kids = {}  # QuickTime may end this list with four zero bytes
            if b"pasp" in kids and kids[b"pasp"][1] - kids[b"pasp"][0] >= 8:
                out["pixel_aspect"] = list(struct.unpack_from(">II", d, kids[b"pasp"][0]))
            if b"clap" in kids and kids[b"clap"][1] - kids[b"clap"][0] >= 32:
                w, wd, h, hd = struct.unpack_from(">IIII", d, kids[b"clap"][0])
                out["clean_aperture"] = [w / wd, h / hd] if wd and hd else None
        return out, None
    except (Unusable, OSError, struct.error, StopIteration, IndexError) as e:
        return None, str(e) if isinstance(e, Unusable) else "the index could not be read"

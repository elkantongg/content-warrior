"""Read-only look at the MP4 header (moov) of the F4-B.1 copies: what each metadata source says about size, length and rate.
Nothing is decoded. Prints JSON without names, paths or dates. Usage: python3 boxes.py <folder with R1.mp4..R4.mp4>"""
import json
import struct
import sys
from collections import Counter
from pathlib import Path

BOXES = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts"}
u32 = lambda d, o: struct.unpack_from(">I", d, o)[0]  # noqa: E731
u16 = lambda d, o: struct.unpack_from(">H", d, o)[0]  # noqa: E731


def walk(d, a, b):
    while a + 8 <= b:
        n, t, h = u32(d, a), d[a + 4:a + 8], 8
        if n == 1:
            n, h = struct.unpack_from(">Q", d, a + 8)[0], 16
        n = n or b - a
        if n < h:
            return
        yield t, a + h, a + n
        a += n


def moov(path):
    with open(path, "rb") as f:
        end, a = path.stat().st_size, 0
        while a < end:
            f.seek(a)
            h = f.read(16)
            n = u32(h, 0)
            n = struct.unpack_from(">Q", h, 8)[0] if n == 1 else n or end - a
            if h[4:8] == b"moov":
                f.seek(a)
                return f.read(n)
            a += n


class Bits:
    def __init__(s, d):
        s.v, s.p = "".join("{:08b}".format(x) for x in d.replace(b"\x00\x00\x03", b"\x00\x00")), 0

    def u(s, n):
        s.p += n
        return int(s.v[s.p - n:s.p], 2)

    def ue(s):
        z = 0
        while s.u(1) == 0:
            z += 1
        return (1 << z) - 1 + (s.u(z) if z else 0)

    def se(s):
        k = s.ue()
        return (k + 1) // 2 if k % 2 else -(k // 2)


def sps(nal):
    """ITU-T H.264 7.3.2.1.1: macroblock size, cropping and the VUI shape and timing flags."""
    b = Bits(nal[1:])
    prof = b.u(8)
    b.u(16), b.ue()
    chroma = 1
    if prof in (100, 110, 122, 244, 44, 83, 86, 118, 128):
        chroma = b.ue()
        b.ue(), b.ue(), b.u(1)
        if b.u(1):
            return {"unread": "scaling matrix"}
    b.ue()
    t = b.ue()
    if t == 0:
        b.ue()
    elif t == 1:
        b.u(1), b.se(), b.se()
        for _ in range(b.ue()):
            b.se()
    b.ue(), b.u(1)
    w, h = (b.ue() + 1) * 16, b.ue() + 1
    frame = b.u(1)
    h = h * 16 * (2 - frame)
    if not frame:
        b.u(1)
    b.u(1)
    crop = [b.ue() for _ in range(4)] if b.u(1) else [0] * 4
    cx, cy = (2, 2 * (2 - frame)) if chroma == 1 else (1, 2 - frame)
    out = {"macroblock_size": [w, h], "crop_units": crop, "cropped_size": [w - cx * (crop[0] + crop[1]), h - cy * (crop[2] + crop[3])], "vertical_crop_step": cy, "aspect_in_vui": None, "vui_timing": None}
    if b.u(1):
        if b.u(1):
            i = b.u(8)
            out["aspect_in_vui"] = [b.u(16), b.u(16)] if i == 255 else i
        if b.u(1):
            b.u(1)
        if b.u(1):
            b.u(4)
            if b.u(1):
                b.u(24)
        if b.u(1):
            b.ue(), b.ue()
        if b.u(1):
            tick, scale = b.u(32), b.u(32)
            out["vui_timing"] = {"units": tick, "scale": scale, "fixed": b.u(1), "implied_fps": scale / tick / 2}
    return out


def table(d, a, signed=False):
    return [struct.unpack_from(">Ii" if signed else ">II", d, a + 8 + 8 * i) for i in range(u32(d, a + 4))]


def look(path):
    d, out = moov(path), {"tracks": []}

    def rec(a, b, t):
        for k, x, y in walk(d, a, b):
            v = d[x]
            if k == b"trak":
                t = {}
                out["tracks"].append(t)
            if k in BOXES:
                rec(x, y, t)
            elif k == b"mvhd":
                out["movie_s"] = round(u32(d, x + 16) / u32(d, x + 12), 5) if v == 0 else "64-bit"
                out["movie_scale"] = u32(d, x + 12)
            elif k == b"tkhd":
                t["tkhd_size"] = [u32(d, y - 8) / 65536, u32(d, y - 4) / 65536]
                t["matrix_identity"] = d[y - 44:y - 8] == struct.pack(">9I", 65536, 0, 0, 0, 65536, 0, 0, 0, 1 << 30)
            elif k == b"mdhd":
                t["scale"], t["media_s"] = u32(d, x + 12), round(u32(d, x + 16) / u32(d, x + 12), 5)
            elif k == b"hdlr":
                t["kind"] = d[x + 8:x + 12].decode()
            elif k == b"elst":
                t["edits"] = [struct.unpack_from(">Ii", d, x + 8 + 12 * i) for i in range(u32(d, x + 4))]
            elif k == b"stts":
                t["stts"] = table(d, x)
            elif k == b"ctts":
                t["ctts"] = table(d, x, True)
            elif k == b"stsd" and t.get("kind") == "vide":
                e = x + 8
                t["sample_entry_size"] = [u16(d, e + 32), u16(d, e + 34)]
                kids = {q: (m, n) for q, m, n in walk(d, e + 86, e + u32(d, e))}
                t["sample_entry_boxes"] = sorted(q.decode("latin1") for q in kids)
                if b"pasp" in kids:
                    t["pasp"] = [u32(d, kids[b"pasp"][0]), u32(d, kids[b"pasp"][0] + 4)]
                if b"clap" in kids:
                    t["clap"] = list(struct.unpack_from(">8i", d, kids[b"clap"][0]))
                m = kids[b"avcC"][0]
                t["h264_sps"] = sps(d[m + 8:m + 8 + u16(d, m + 6)])
    rec(0, len(d), None)
    for t in out["tracks"]:
        s = t.pop("stts")
        n, total = sum(c for c, _ in s), sum(c * x for c, x in s)
        c = t.pop("ctts", None)
        if t["kind"] == "vide":
            hist, dts, p = Counter(), 0, []
            off = [o for q, o in c for _ in range(q)] if c else [0] * n
            durs = [x for q, x in s for _ in range(q)]
            for x, o in zip(durs, off):
                p.append(dts + o)
                dts += x
            p.sort()
            hist = Counter(b - a for a, b in zip(p, p[1:]))
            sc = t["scale"]
            t.update(samples=n, sum_of_durations=total, sample_durations=dict(Counter(durs)), display_intervals=dict(hist), irregular_decode_positions=[i for i, x in enumerate(durs) if x != Counter(durs).most_common(1)[0][0]],
                     rates={"frames / sum of durations": round(n * sc / total, 4), "scale / shortest duration": round(sc / min(durs), 4), "scale / most common duration": round(sc / Counter(durs).most_common(1)[0][0], 4),
                            "(frames - 1) / first-to-last display time": round((n - 1) * sc / (p[-1] - p[0]), 4), "frames / movie length": round(n / out["movie_s"], 4), "mean of per-sample rates": round(sum(sc / x for x in durs) / n, 4)})
        else:
            t.update(samples=n, sum_of_durations=total)
    return out


if __name__ == "__main__":
    print(json.dumps({k: look(Path(sys.argv[1]) / (k + ".mp4")) for k in ("R1", "R2", "R3", "R4")}, indent=1))

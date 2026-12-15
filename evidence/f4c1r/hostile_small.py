"""F3 measurement: small hostile files, time against size. Byte parsing only, no decoder. Run from the repository root."""
import json, struct, sys, time, zlib
sys.path.insert(0, ".")
from cw import pictures as P
from tests import test_f4c1 as T

IHDR = lambda w, h, d=8, c=2: P._chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, d, c, 0, 0, 0))  # noqa: E731
j = T.jpg(T.flat(64, 36))
good = T.flat(64, 36)
idat = P._chunk(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(192) for _ in range(36))))
icc = P._chunk(b"iCCP", b"x\0\0" + zlib.compress(bytes(4 << 20)))


def took(f):
    t = time.perf_counter()
    try:
        f()
        r = "accepted"
    except Exception as e:  # noqa: BLE001
        r = str(e)[:60]
    return round(time.perf_counter() - t, 4), r


def full(d):
    p = P.read_picture(d)
    if p["mime"] == "image/png":
        P._png_complete(p)


out = {}
for n in (5000, 10000, 20000):
    out[f"jpeg, {n} x FF then 00"] = took(lambda: full(j[:-2] + b"\xff" * n + b"\0" + j[-2:]))
for n in (20000, 40000, 80000):
    out[f"png, {n} one-byte parts after the end of the stream"] = took(lambda: full(P.PNG_SIG + IHDR(64, 36) + idat + P._chunk(b"IDAT", b"x") * n + P._chunk(b"IEND", b"")))
for n in (50, 100, 200):
    out[f"png, {n} iCCP parts of {len(icc)} bytes"] = took(lambda: full(P.PNG_SIG + IHDR(64, 36) + icc * n + idat + P._chunk(b"IEND", b"")))
z = zlib.compressobj(9)
big = b"".join(z.compress(bytes(1 + 7000 * 8)) for _ in range(7000)) + z.flush()
out["png, 49 million pixels, 16 bit with transparency"] = took(lambda: full(P.PNG_SIG + IHDR(7000, 7000, 16, 6) + P._chunk(b"IDAT", big) + P._chunk(b"IEND", b"")))
print(json.dumps(out, indent=1))

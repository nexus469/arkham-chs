"""人物资料的「故事」（文本框 351）、录音带文字（390）：把行距从 -8 / -8.5 放宽到 -5 / -5.5，中文 20 号字的行距约 25 像素（字高的 1.26 倍）。
这两个框在 BmGame.u 的 CharacterBio 动画里；动画重新压缩后不比原来长，尾巴补 0，包里别的字节不变。bio_box.py 输出CookedPC目录"""
import struct, sys, zlib
from pathlib import Path
from upk import Upk, GAME
def tags(b, q, e):
    while q < e:
        h, = struct.unpack_from("<H", b, q); q += 2; n = h & 63
        if n == 63: n, = struct.unpack_from("<I", b, q); q += 4
        yield h >> 6, q, n; q += n
def z0(b, p): e = b.index(0, p); return b[p:e].decode("utf8", "replace"), e + 1
def rect(b, p):
    v = int.from_bytes(b[p:p + 20], "big"); n = v >> 155; r = [(v >> (155 - n * (i + 1))) & ((1 << n) - 1) for i in range(4)]
    return [x - (1 << n) if n and x >> (n - 1) else x for x in r], p + (5 + 4 * n + 7) // 8
WANT = {351: (-160, -100), 390: (-170, -110)}   # 编号 → (原行距, 新行距)，单位 1/20 像素
def lead_at(b, q):
    r, p = rect(b, q + 2); f1, f2 = b[p], b[p + 1]; p += 2
    if f1 & 1: p += 2
    if f2 & 0x80: _, p = z0(b, p)
    if f1 & 1 or f2 & 0x80: p += 2
    p += (4 if f1 & 4 else 0) + (2 if f1 & 2 else 0); assert f2 & 0x20; return p + 7
g = GAME / "BmGame/CookedPC/BmGame.u"; raw = g.read_bytes(); u = Upk(g); i = next(i for i in range(u.en) if u.path(i + 1) == "CharacterBio.CharacterBio"); a, n = u.obj(i)["RawData"]; a += 4; n -= 4; r = u.b[a:a+n]
b = bytearray(r[:8] + (zlib.decompress(r[8:]) if r[:1] == b"C" else r[8:])); k = 0
for t, q, l in tags(b, rect(b, 8)[1] + 4, len(b)):
    if t == 37 and (d := struct.unpack_from("<H", b, q)[0]) in WANT: p = lead_at(b, q); assert struct.unpack_from("<h", b, p)[0] == WANT[d][0], (d, struct.unpack_from("<h", b, p)); struct.pack_into("<h", b, p, WANT[d][1]); k += 1
assert k == len(WANT)
if r[:1] == b"C":
    best = None
    for m in (8, 9):
        for s in range(5): c = zlib.compressobj(9, 8, 15, m, s); x = c.compress(bytes(b[8:])) + c.flush(); best = x if best is None or len(x) < len(best) else best
    x = bytes(b[:8]) + best
else: x = bytes(b)
print("动画", len(r), "→", len(x)); assert len(x) <= n, "压不进原来的长度"; new = bytearray(u.b); new[a:a+n] = x + b"\0" * (n - len(x))
from write_upk import repack
f = Path(sys.argv[1]) / "BmGame.u"; f.write_bytes(repack(raw, u, new)); v = Upk(f); assert v.b[:a][:0] == b"" and len(v.b) == len(u.b) and v.exp == u.exp and v.name == u.name; h = max(u.eo, u.no)
assert v.b[h:a] == u.b[h:a] and v.b[a+n:] == u.b[a+n:]; y = v.b[a:a+n]; assert zlib.decompressobj().decompress(y[8:]) == bytes(b[8:]) if r[:1] == b"C" else y == bytes(b); print("BmGame.u", len(raw), "→", f.stat().st_size, "改了", k, "个文本框")

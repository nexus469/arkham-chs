"""独立读 data.chs，把某个文件拼成完整的（不用外挂和生成程序的代码，核对用）。expand.py 游戏目录 输出目录 [名字里带的字]；格式见 common/delta.py"""
import struct, sys, zlib
from pathlib import Path
def index(p):
    f = open(p, "rb"); m, n, isz, at = struct.unpack("<8sIIQ8x", f.read(32)); assert m == b"CHSDELT1"; f.seek(at); b = f.read(isz); q = 0; r = {}
    for _ in range(n):
        nc, ns, nsz, osz, crc, _ = struct.unpack_from("<IIQQII", b, q); q += 32; nm = b[q:q + 2 * nc - 2].decode("utf-16le"); q += (2 * nc + 7) & ~7; r[nm.replace("\\", "/")] = (nsz, osz, crc, [struct.unpack_from("<QQ", b, q + 16 * i) for i in range(ns)]); q += 16 * ns
    assert q == isz; return f, r
def pieces(g, f, e):
    """依次给出 (新文件起点, 长度, 是否新内容, 取内容的函数)"""
    nsz, osz, crc, S = e; o = open(g, "rb"); o.seek(0, 2); assert o.tell() == osz; o.seek(0); assert zlib.crc32(o.read(4096)) == crc
    for i, (a, s) in enumerate(S): z = S[i + 1][0] if i + 1 < len(S) else nsz; b = s >> 63; yield a, z - a, b, (f if b else o), s & ~(1 << 63)
if __name__ == "__main__":
    G, O = Path(sys.argv[1]), Path(sys.argv[2]); f, R = index(G / "CHS/data.chs"); w = sys.argv[3] if len(sys.argv) > 3 else ""
    for nm, e in R.items():
        if w not in nm: continue
        p = O / nm; p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "wb") as t:
            for a, n, b, h, s in pieces(G / ("BmGame/CookedPC/" + nm.split("/")[-1] if nm.startswith("_font/") else nm), f, e):
                h.seek(s)
                while n: x = h.read(min(n, 1 << 22)); assert x; t.write(x); n -= len(x)
        assert p.stat().st_size == e[0]; print(nm, e[0] >> 20, "MB", len(e[3]), "段")

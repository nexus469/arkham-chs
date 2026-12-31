"""读《阿卡姆疯人院》upk / umap（文件版本 576/21，LZO 分块）。标准 UE3 结构，属性带名字。只读。用 。"""
import struct, sys, lzo, zlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from env import GAME
class Upk:
    def __init__(s, p):
        s.b = b = Path(p).read_bytes(); m, s.ver, s.lic, s.hs, n = struct.unpack_from("<IHHIi", b); assert m == 0x9E2A83C1, p
        q = 16 + n; s.flags, s.nn, s.no, s.en, s.eo, s.im, s.io, s.dep = struct.unpack_from("<I7i", b, q); q += 48
        g, = struct.unpack_from("<i", b, q); q += 4 + 12 * g; s.eng, s.cook, s.cf, cn = struct.unpack_from("<4i", b, q); q += 16
        if cn:
            ch = [struct.unpack_from("<4i", b, q + 16 * i) for i in range(cn)]; out = bytearray(b[:ch[0][0]])
            for uo, us, co, cs in ch:
                mm, bs, ct, ut = struct.unpack_from("<I3i", b, co); assert mm == 0x9E2A83C1 and len(out) == uo
                k = (ut + bs - 1) // bs; t = struct.unpack_from(f"<{2*k}i", b, co + 16); p = co + 16 + 8 * k
                for i in range(k): r = b[p:p + t[2*i]]; out += zlib.decompress(r) if s.cf == 1 else lzo.decompress(r, False, t[2*i+1]); p += t[2*i]
            s.b = b = bytes(out)
        p = s.no; s.name = []
        for _ in range(s.nn): x, p = fstr(b, p); p += 8; s.name.append(x)
        s.imp = [struct.unpack_from("<7i", b, s.io + 28 * i) for i in range(s.im)]; s.exp = []; p = s.eo
        for _ in range(s.en):  # (类, 外层, 名, 号, 大小, 偏移)
            c, _, ou, n, nn = struct.unpack_from("<5i", b, p); sz, of, _, ng = struct.unpack_from("<4i", b, p + 32); p += 68 + 4 * ng; s.exp.append((c, ou, n, nn, sz, of))
    def N(s, i, k): return s.name[i] + (f"_{k-1}" if k else "")
    def ref(s, r): return "" if r == 0 else s.N(*(s.imp[-r-1][5:7] if r < 0 else s.exp[r-1][2:4]))
    def path(s, r):
        o = []
        while r: o.append(s.ref(r)); r = s.imp[-r-1][4] if r < 0 else s.exp[r-1][1]
        return ".".join(reversed(o))
    def cls(s, i): return s.ref(s.exp[i][0]) or "Class"
    def obj(s, i):
        _, _, _, _, sz, of = s.exp[i]; d, p = s.props(of + 4); assert p <= of + sz; return d
    def props(s, p):
        """→ ({名: 值}, 结束位置)。数组给原始 bytes，用 arr() / refs() 解。"""
        d = {}; b = s.b
        while True:
            a, k = struct.unpack_from("<ii", b, p); p += 8; n = s.name[a]
            if n == "None": return d, p
            t, _, sz, ai = struct.unpack_from("<4i", b, p); p += 16; t = s.name[t]
            if t == "BoolProperty": d[n], = struct.unpack_from("<i", b, p); p += 4; continue
            if t == "StructProperty": p += 8
            v = b[p:p + sz]
            if t in ("IntProperty", "ObjectProperty"): v, = struct.unpack("<i", v)
            elif t == "FloatProperty": v, = struct.unpack("<f", v)
            elif t == "NameProperty": v = s.N(*struct.unpack("<ii", v))
            elif t == "StrProperty": v = fstr(v, 0)[0]
            elif t == "ArrayProperty": v = (p, sz)
            d[n] = v; p += sz
    def arr(s, v):
        """结构数组 → [属性表]"""
        p, sz = v; e = p + sz; n, = struct.unpack_from("<i", s.b, p); p += 4; o = []
        for _ in range(n): d, p = s.props(p); o.append(d)
        assert p == e, (p, e); return o
    def refs(s, v): p, sz = v; n, = struct.unpack_from("<i", s.b, p); return struct.unpack_from(f"<{n}i", s.b, p + 4)
def fstr(b, p):
    l, = struct.unpack_from("<i", b, p); p += 4
    if l >= 0: return b[p:p + l].decode("cp1252", "replace").rstrip("\0"), p + l
    return b[p:p - 2 * l].decode("utf-16le").rstrip("\0"), p - 2 * l

"""读 ozzyarchive.ara（Armature 引擎资源包）。
头 0x1c：'ARMA' 版本2 文件数 桶数 文件表偏移 数据偏移 0；桶表 u32×桶数（指到 {个数,(名字校验值,编号)×个数}，桶=校验值&(桶数-1)）；
文件表 20 字节：u64 位置, u32 原大小, u32 包内大小, u32 0。包内大小<原大小的是压缩的。"""
import struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from env import GAME
class Ara:
    def __init__(s, p=GAME / "GameData/ozzyarchive.ara"):
        s.f = open(p, "rb"); m, v, n, b, t, d, z = struct.unpack("<4s6I", s.f.read(28)); assert m == b"ARMA" and v == 2
        s.n = n; bk = struct.unpack(f"<{b}I", s.f.read(4 * b)); start = 28 + 4 * b; raw = s.f.read(t - start); s.hash = {}
        for o in bk:
            if o:
                o -= start; c, = struct.unpack_from("<I", raw, o)
                for i in range(c):
                    h, k = struct.unpack_from("<II", raw, o + 4 + 8 * i); s.hash[k] = h
        s.f.seek(t); r = s.f.read(20 * n); s.ent = [struct.unpack_from("<QIII", r, 20 * i) for i in range(n)]
    def raw(s, i): o, a, c, z = s.ent[i]; s.f.seek(o); return s.f.read(c)
def name_hash(s):
    """名字校验值：'$/ozzy/…' 去掉 $，转大写，FNV-1a"""
    s = s.lstrip("$")
    h = 0x811c9dc5
    for c in s.upper().replace("\\", "/").encode(): h = ((h ^ c) * 0x1000193) & 0xffffffff
    return h
def names(a):
    """编号 → 路径（从资源清单和各文件里引用的路径反推，13671 里认得出大多数）"""
    import re, functools
    H = {h: i for i, h in a.hash.items()}; r = {}
    for p in re.findall(rb"\$/[ -~]+?\.[a-z0-9]{2,5}", a.raw(1)):
        p = p.decode(); i = H.get(name_hash(p))
        if i is not None: r[i] = p
    return r

"""量宽度用：从游戏包取出自带字体 → DIN.ttf（取过就直接用）；W(字符串) = 几个汉字宽"""
import struct, sys, zlib, logging; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from env import WORK; from fontTools.ttLib import TTFont
P = WORK / "DIN.ttf"; logging.getLogger("fontTools").setLevel(logging.ERROR)
if not P.exists():
    import pak; v, m, I = pak.index(); b = pak.read(I, "ArkhamVR/Content/UI/Fonts/DINNextLTPro-BoldCondensed.uasset", v); q = b.find(bytes.fromhex("c1832a9e"), 4)
    while struct.unpack_from("<QQ", b, q) != (0x9E2A83C1, 131072): q = b.find(bytes.fromhex("c1832a9e"), q + 4)
    _, cs, _, tu = struct.unpack_from("<QQQQ", b, q); n = (tu + cs - 1) // cs; S = [struct.unpack_from("<Q", b, q + 32 + 16 * k)[0] for k in range(n)]; p = q + 32 + 16 * n; r = b""
    for a in S: r += zlib.decompress(b[p:p + a]); p += a
    assert len(r) == tu; P.write_bytes(r[min(x for x in (r.find(b"\0\1\0\0"), r.find(b"OTTO")) if x >= 0):])
_t = TTFont(P, lazy=True); CM = _t.getBestCmap(); _h = _t["hmtx"]; _e = _t["head"].unitsPerEm; _c = {}
def w(c):
    if c not in _c: _c[c] = _h[CM[ord(c)]][0] / _e if ord(c) in CM else 0
    return _c[c]
def W(s): return sum(map(w, s))

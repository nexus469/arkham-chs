"""Flash 字体库。菜单正文：汉字用思源宋体粗，英文、数字用游戏原来的 Rockwell；标题、侦探模式两款由 common/fontlib.py 填。
思源宋体_粗_子集.ttf 是从 Noto Serif SC 可变字体取 700 粗细、合并重叠轮廓切的，字不够用再重切。"""
import struct, sys, zlib
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
from fontTools.pens.basePen import BasePen
from fontTools.ttLib import TTFont
import fontlib
from env import FONTS
from upk import GAME, Upk
NAME = b"Rockwell WGL\0"; EM = 20480; BOUND = b"\x08\0"   # BOUND：每个字的边框，写空的
def tags(b):
    q = 8 + (5 + (b[8] >> 3) * 4 + 7) // 8 + 4
    while q < len(b):
        p = q; h, = struct.unpack_from("<H", b, q); q += 2; n = h & 63
        if n == 63: n, = struct.unpack_from("<I", b, q); q += 4
        yield h >> 6, p, q, n; q += n
        if h >> 6 == 0: break
def split(x):
    r = 5 + x[4]; n, = struct.unpack_from("<H", x, r); hd = x[:r]; r += 2; assert x[2] == 0x8C; of = struct.unpack_from(f"<{n+1}I", x, r); q = r + of[n]; cd = struct.unpack_from(f"<{n}H", x, q); q += 2 * n; met = x[q:q+6]; adv = struct.unpack_from(f"<{n}h", x, q + 6)
    return hd, met, {c: (x[r+of[i]:r+of[i+1]], adv[i]) for i, c in enumerate(cd)}, x[q + 6 + 2 * n:]
class Rec(BasePen):   # 部件字拆开、省略的点补上，只剩移动 / 直线 / 一段一段的二次曲线
    def __init__(s, gs): super().__init__(gs); s.v = []
    def _moveTo(s, p): s.v.append(("M", p))
    def _lineTo(s, p): s.v.append(("L", p))
    def _qCurveToOne(s, c, e): s.v.append(("Q", c, e))
    def _closePath(s): s.v.append(("Z",))
class Bits:
    def __init__(s): s.v = 0; s.n = 0
    def u(s, x, n): s.v = s.v << n | (x & ((1 << n) - 1)); s.n += n
    def out(s): k = -s.n % 8; return (s.v << k).to_bytes((s.n + k) // 8, "big")
def need(*v): return max(2, max((x if x >= 0 else ~x).bit_length() + 1 for x in v))
def shape(rec):
    """轮廓 → SWF 字形：1 种填充，每个轮廓一次移动，后面直线 / 二次曲线"""
    b = Bits(); b.u(1, 4); b.u(0, 4); X = Y = 0; first = True; P = lambda p: (round(p[0] * EM / 1000), round(-p[1] * EM / 1000)); st = (0, 0)
    def line(p):
        nonlocal X, Y
        dx, dy = p[0] - X, p[1] - Y
        if not dx and not dy: return
        n = need(dx, dy); b.u(3, 2); b.u(n - 2, 4)
        if dx and dy: b.u(1, 1); b.u(dx, n); b.u(dy, n)
        elif dx: b.u(0, 2); b.u(dx, n)
        else: b.u(1, 2); b.u(dy, n)
        X, Y = p
    for op, *a in rec:
        if op == "M":
            st = P(a[0]); n = need(*st); b.u(0, 1); b.u(3 if first else 1, 5); b.u(n, 5); b.u(st[0], n); b.u(st[1], n)   # 第一次顺带选左侧填充 1
            if first: b.u(1, 1); first = False
            X, Y = st
        elif op == "L": line(P(a[0]))
        elif op == "Q":
            c, e = P(a[0]), P(a[1]); v = (c[0] - X, c[1] - Y, e[0] - c[0], e[1] - c[1]); n = need(*v); b.u(2, 2); b.u(n - 2, 4); [b.u(x, n) for x in v]; X, Y = e
        elif op == "Z": line(st)
        else: raise ValueError(op)
    b.u(0, 6); return b.out()
def original():
    """游戏原来的字体库"""
    u = Upk(GAME / "BmGame/CookedPC/Startup_INT.upk"); i = next(i for i in range(u.en) if u.path(i + 1) == "fonts_en.fonts_en"); p, n = u.obj(i)["RawData"]; d = u.b[p+4:p+n]; return d[:8] + zlib.decompress(d[8:]) if d[:1] == b"C" else d
def main(used, out):
    """used = 译文用到的字。返回 正文字体的 字 → 宽（1 = 一个字宽）"""
    e = original(); _, emet, lat, _ = split(next(e[q:q+n] for t, _, q, n in tags(e) if t == 75 and e[q+5:q+5+len(NAME)] == NAME)); t = TTFont(FONTS / "思源宋体_粗_子集.ttf"); cm = t.getBestCmap(); gs = t.getGlyphSet(); G = {}
    for c, (g, a) in lat.items():
        if c < 0x2000 and c != 0xB7: G[c] = (g, a)   # 英文、数字、带符号字母；中文标点一律用思源
    for c, nm in cm.items():
        if c in G or c < 0x80: continue
        p = Rec(gs); gs[nm].draw(p); G[c] = (shape(p.v), round(gs[nm].width * EM / 1000))
    new = fontlib.fill("阿卡姆疯人院", fontlib.specs(H / "fonts/fonts_en.json"), used); b = fontlib.shell(H / "fonts/fonts_en.shell", None); r = bytearray(); last = 0
    for k, p, q, n in tags(b):
        if k != 75: continue
        nm = b[q+5:q+5+b[q+4]].rstrip(b"\0").decode()
        if nm in new: x = new[nm].pack()
        else:   # 正文。上下留白（emet）用原版 Rockwell 的：界面的行距都是照它设的
            assert nm == NAME[:-1].decode(); hd = b[q:q+5+b[q+4]]; C = sorted(G); gl = [G[c][0] for c in C]; of = []; o = 4 * (len(C) + 1)
            for g in gl: of.append(o); o += len(g)
            x = hd + struct.pack("<H", len(C)) + struct.pack(f"<{len(C)+1}I", *of, o) + b"".join(gl) + struct.pack(f"<{len(C)}H", *C) + emet + struct.pack(f"<{len(C)}h", *(G[c][1] for c in C)) + BOUND * len(C) + b"\0\0"
        r += b[last:p] + struct.pack("<HI", 75 << 6 | 63, len(x)) + x; last = q + n
    r += b[last:]; struct.pack_into("<I", r, 4, len(r)); Path(out).write_bytes(bytes(r[:8]) + zlib.compress(bytes(r[8:]), 9))
    lack = {ord(c) for c in used if not c.isspace()} - set(G); assert not lack, ("菜单正文缺字", "".join(map(chr, sorted(lack)))); print("  菜单正文", len(G), "字"); return {c: a / EM for c, (_, a) in G.items()}

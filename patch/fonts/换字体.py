"""给中文补丁换字体。四作通用：阿卡姆疯人院、阿卡姆之城、阿卡姆起源、阿卡姆骑士。游戏原文件不动，只改 CHS 文件夹里的。

看补丁里有哪几款字体、各用在哪：
    python 换字体.py 游戏目录
换成自己的（TTF 或 OTF，可变字体在后面写粗细）：
    python 换字体.py 游戏目录 正文=我的字体.ttf 标题=另一款.ttf@900
恢复成换之前的：
    python 换字体.py 游戏目录 --恢复

要先装：pip install fonttools skia-pathops
新字体会自动缩放到跟原来一样大，汉字占的宽度也照原来的，所以换行不会乱。新字体里没有的字用“备用字体”补（本文件旁边放一份叫“思源黑体.ttf”的就用它，没放就保留补丁原来的字形）。
"""
import re, struct, sys, zlib
from pathlib import Path

# ———— 哪块界面用的是哪款字体（改这里就能改默认值）————
# 叫法: (字体文件里的内部名, 界面设置 GFxFonts.int 里的名字, 用在哪, 上传版用的字体, 粗细, 横向压缩；None = 照原来的宽窄)
SLOTS = {
    "阿卡姆疯人院": {
        "正文": ("Rockwell WGL", "Game", "菜单正文、人物档案、故事、任务说明", None, None),   # 本来就是思源宋体 粗，英文数字是游戏原来的 Rockwell
        "标题": ("Bou Collegiate", "Title", "菜单和各页的大标题", "思源黑体.ttf", 900),
        "侦探": ("Vox", "OCR", "侦探模式、扫描结果", "资源圆体.ttf", 500),
    },   # 对话字幕不在这里：是贴图字体（思源黑体 中等），换不了
    "阿卡姆之城": {
        "正文": ("tmpBatman-M-GBK", "Game", "对话字幕、按键设置、菜单选项", "思源黑体.ttf", 500),
        "标题": ("tmpBatman-H-GBK", "Title", "主菜单、暂停菜单和选项页的大标题", "思源黑体.ttf", 900),
        "侦探": ("tmpMJNgai HKS BBBBBBB", "OCR", "地图、升级、人物档案、任务目标、侦探模式扫描（用得最多）", "资源圆体.ttf", 500),
    },
    "阿卡姆起源": {
        "正文": ("tmpBatman-M-GBK", "Game", "对话字幕", "思源黑体.ttf", 500),
        "说明": ("tmpBatman-L-GBK", "GameLine、OCR", "说明文字、任务、侦探模式", "思源黑体.ttf", 500),
        "标题": ("tmpBatman-H-GBK", "GameChain、Title", "菜单、标题", "思源黑体.ttf", 900),
    },
    "阿卡姆骑士": {
        "正文": ("tmpBatman-M-GBK", "Game、OCR", "对话字幕、制作名单、多数界面、侦探模式", "思源黑体.ttf", 600),
        "标题": ("tmpBatman-H-GBK", "Title", "目标提示、死亡提示、统计页", "思源黑体.ttf", 900),
        "哈莉": ("tmpHarley", "Harley", "哈莉·奎茵故事包的屏幕提示和疯念头", "马善政楷书.ttf", None),
        "备用": ("MS PGothic", "（没查到哪里在用）", "字体库里带着的备用字体", "思源黑体.ttf", 500),
    },
}
# 字体在 CHS 里的位置。疯人院的压在 data.chs 里，换的时候拼出整个文件放到 CHS，外挂会先用它
FILES = {
    "阿卡姆疯人院": ["BmGame/CookedPC/Startup_INT.upk"],
    "阿卡姆之城": ["BmGame/CookedPCConsole/fonts_en.upk"],
    "阿卡姆起源": ["SinglePlayer/BMGame/CookedPCConsole/fonts_en.upk", "Online/BmGame/CookedPCConsole/fonts_en.upk"],
    "阿卡姆骑士": ["BmGame/CookedPCConsole/fonts_en.upk"],
}
HERE = Path(__file__).resolve().parent
BACKUP = HERE / "思源黑体.ttf"
EM = 20480   # 界面字体的一个字高 = 1024 × 20

# ———— Flash 字体（DefineFont3）————
def tags(b):
    q = 8 + (5 + (b[8] >> 3) * 4 + 7) // 8 + 4
    while q < len(b):
        p = q; h, = struct.unpack_from("<H", b, q); q += 2; n = h & 63
        if n == 63: n, = struct.unpack_from("<I", b, q); q += 4
        yield h >> 6, p, q, n; q += n
        if h >> 6 == 0: break

class Font:
    def __init__(s, x):
        r = 5 + x[4]; s.name = x[5:r].decode("latin1").rstrip("\0"); s.head = bytearray(x[:r]); n, = struct.unpack_from("<H", x, r); r += 2
        assert x[2] & 4 and x[2] & 0x80; k, w = ("I", 4) if x[2] & 8 else ("H", 2)
        of = struct.unpack_from(f"<{n+1}{k}", x, r); s.gl = [x[r+of[i]:r+of[i+1]] for i in range(n)]; q = r + of[n]
        s.code = list(struct.unpack_from(f"<{n}H", x, q)); q += 2 * n; s.met = x[q:q+6]; q += 6; s.adv = list(struct.unpack_from(f"<{n}h", x, q))
    def pack(s):
        n = len(s.code); of = []; p = 4 * (n + 1); s.head[2] |= 8
        for g in s.gl: of.append(p); p += len(g)
        return bytes(s.head) + struct.pack("<H", n) + struct.pack(f"<{n+1}I", *of, p) + b"".join(s.gl) + struct.pack(f"<{n}H", *s.code) + s.met + struct.pack(f"<{n}h", *s.adv) + b"\0" * n + b"\0\0"   # 每字的边框写空的，没有字距表

def box(g):
    """字形的外框（左, 上, 右, 下），没有笔画的返回 None"""
    v = int.from_bytes(g, "big"); L = len(g) * 8; p = 0
    def u(n):
        nonlocal p
        p += n; return v >> (L - p) & ((1 << n) - 1)
    def i(n): a = u(n); return a - (1 << n) if n and a >> (n - 1) else a
    fb, lb = u(4), u(4); x = y = 0; X, Y = [], []
    while p < L:
        if not u(1):
            f = u(5)
            if not f: break
            if f & 1: n = u(5); x, y = i(n), i(n); X.append(x); Y.append(y)
            if f & 2: u(fb)
            if f & 4: u(fb)
            if f & 8: u(lb)
        elif u(1):
            n = u(4) + 2
            if u(1): x += i(n); y += i(n)
            elif u(1): y += i(n)
            else: x += i(n)
            X.append(x); Y.append(y)
        else:
            n = u(4) + 2; a, b, c, d = i(n), i(n), i(n), i(n); X += [x + a / 2 + c / 4, x + a + c]; Y += [y + b / 2 + d / 4, y + b + d]; x += a + c; y += b + d
    return (min(X), min(Y), max(X), max(Y)) if X else None

def shape(rec):
    """轮廓 → Flash 字形。rec 里是 M 移动 / L 直线 / Q 二次曲线 / Z 闭合，坐标已经换成 Flash 的（y 向下）"""
    v = n_ = 0
    def u(x, n):
        nonlocal v, n_
        v = v << n | (x & ((1 << n) - 1)); n_ += n
    def need(*a): return max(2, max((x if x >= 0 else ~x).bit_length() + 1 for x in a))
    u(1, 4); u(0, 4); X = Y = 0; first = True; st = (0, 0)
    def line(p):
        nonlocal X, Y
        dx, dy = p[0] - X, p[1] - Y
        if not dx and not dy: return
        n = need(dx, dy); u(3, 2); u(n - 2, 4)
        if dx and dy: u(1, 1); u(dx, n); u(dy, n)
        elif dx: u(0, 2); u(dx, n)
        else: u(1, 2); u(dy, n)
        X, Y = p
    for op, *a in rec:
        if op == "M":
            st = a[0]; n = need(*st); u(0, 1); u(3 if first else 1, 5); u(n, 5); u(st[0], n); u(st[1], n)
            if first: u(1, 1); first = False
            X, Y = st
        elif op == "L": line(a[0])
        elif op == "Q": c, e = a; d = (c[0] - X, c[1] - Y, e[0] - c[0], e[1] - c[1]); n = need(*d); u(2, 2); u(n - 2, 4); [u(x, n) for x in d]; X, Y = e
        else: line(st)
    u(0, 6); k = -n_ % 8; return (v << k).to_bytes((n_ + k) // 8, "big")

# ———— 读 TTF / OTF ————
class Face:
    cache = {}
    @classmethod
    def get(cls, path, wght, codes):
        k = (str(path), wght)
        if k not in cls.cache or not cls.cache[k].codes >= set(codes): cls.cache[k] = cls(path, wght, codes)
        return cls.cache[k]
    def __init__(s, path, wght, codes):
        from fontTools import subset
        from fontTools.pens.boundsPen import BoundsPen
        from fontTools.ttLib import TTFont
        s.codes = set(codes); t = TTFont(path, fontNumber=0); o = subset.Options(layout_features=[], notdef_outline=True, hinting=False); z = subset.Subsetter(o); z.populate(unicodes=codes); z.subset(t)
        if "fvar" in t:
            from fontTools.varLib import instancer
            t = instancer.instantiateVariableFont(t, {a.axisTag: (wght or a.defaultValue) if a.axisTag == "wght" else a.defaultValue for a in t["fvar"].axes})
        try:
            from fontTools.ttLib.removeOverlaps import removeOverlaps; removeOverlaps(t, ignoreErrors=True)   # 笔画叠着的地方会变成空洞，要先合并
        except ImportError: print("  没装 skia-pathops：笔画重叠的字可能有空洞")
        s.t = t; s.cm = t.getBestCmap(); s.gs = t.getGlyphSet(); s.upm = t["head"].unitsPerEm
    def box(s, c):
        from fontTools.pens.boundsPen import BoundsPen
        p = BoundsPen(s.gs); s.gs[s.cm[c]].draw(p); return p.bounds
    def glyph(s, c, kx, ky, dy, dx=0):
        from fontTools.pens.basePen import BasePen
        from fontTools.pens.cu2quPen import Cu2QuPen
        v = []; P = lambda p: (round(p[0] * kx + dx), round(dy - p[1] * ky))
        class Rec(BasePen):
            def _moveTo(s, p): v.append(("M", P(p)))
            def _lineTo(s, p): v.append(("L", P(p)))
            def _qCurveToOne(s, a, b): v.append(("Q", P(a), P(b)))
            def _closePath(s): v.append(("Z",))
            def _endPath(s): v.append(("Z",))
        g = s.gs[s.cm[c]]; g.draw(Cu2QuPen(Rec(s.gs), s.upm / 1000)); return shape(v), round(g.width * kx)

REF = "国目田回图固永中警黑意高其真直事里重骨量"   # 用这些字量大小和上下位置
han = lambda c: 0x2E80 <= c < 0xFF00 or c >= 0xFF00
DASH = {0x2014, 0x2015, 0x2500}   # 破折号要拉满整格，两个连写才不断开
def remake(f, path, wght, need=(), clean=False):
    """把一款 Flash 字体的字形全换成 path 的：大小、上下位置、汉字宽度照旧，英文的平均宽度也照旧（换行、框宽都不用重算）。
    clean = 旧字形一个不留（上传版用）。返回 (新字体, 用备用字体补的, 保留旧字形的)"""
    A = Face.get(path, wght, f.code + list(need)); old = dict(zip(f.code, zip(f.gl, f.adv))); R = [ord(c) for c in REF if ord(c) in old and ord(c) in A.cm]; mean = lambda v: sum(v) / len(v)
    def fit(face):
        B = [(box(old[c][0]), face.box(c)) for c in R if c in face.cm]; ky = mean([a[3] - a[1] for a, _ in B]) / mean([b[3] - b[1] for _, b in B]); kx = mean([a[2] - a[0] for a, _ in B]) / mean([b[2] - b[0] for _, b in B])
        return kx, ky, mean([(a[1] + a[3]) / 2 + (b[1] + b[3]) / 2 * ky for a, b in B]), mean([(a[0] + a[2]) / 2 - (b[0] + b[2]) / 2 * kx for a, b in B])
    ka = fit(A); C = sorted(set(f.code) | set(need)); lack = [c for c in C if c not in A.cm]
    lack += [c for c in C if c in A.cm and not A.box(c) and c in old and box(old[c][0])]   # 新字体里有编码但是空的，也算没有
    icon = {c for c in old if 0xF000 <= c < 0xF100 or c == 0x20AD} - set(need); lack = sorted({*lack, *icon}); A.cm = {c: g for c, g in A.cm.items() if c not in icon}   # 手柄按键、升级点图标（骑士），留着游戏原来的
    S = Face.get(BACKUP, wght or 500, lack + R) if lack and BACKUP.exists() and Path(path).resolve() != BACKUP else None; kb = fit(S) if S else None
    gl, adv, code, sub, keep = [], [], [], [], []; wide = old[ord("国")][1]; lk = set(lack)
    abc = [c for c in list(range(48, 58)) + list(range(65, 91)) + list(range(97, 123)) if c in old and c in A.cm]; en = sum(old[c][1] for c in abc) / sum(A.gs[A.cm[c]].width * ka[0] for c in abc) if abc else 1
    for c in C:
        T, k = (A, ka) if c in A.cm and c not in lk else (S, kb) if S and c in S.cm else (None, None)
        if not T:
            if c in old and (not clean or not box(old[c][0])): keep.append(c) if box(old[c][0]) else None; code.append(c); gl.append(old[c][0]); adv.append(old[c][1])
            continue
        if T is S: sub.append(c)
        kx, x0 = (k[0], 0) if han(c) else (k[0] * en, 0); a = old[c][1] if c in old and (han(c) or c in DASH) else wide if han(c) or c in DASH else None
        if c == 0x2026 and c in old: a = old[c][1]; kx = a / A.gs[A.cm[c]].width if T is A else kx   # 省略号照旧宽
        elif c in DASH: b = T.box(c); kx = a * 1.02 / (b[2] - b[0]); x0 = -b[0] * kx - a * .01
        elif a and not 0x3400 <= c < 0xA000 and (b := T.box(c)) and (b[2] * kx > a * 1.02): a = max(a, round((b[2] - b[0]) * kx * 1.16)); x0 = (a - (b[0] + b[2]) * kx) / 2   # 全角标点：旧的位置窄、新的放不下，去掉两边空白再放
        g, w = T.glyph(c, kx, k[1], k[2], x0); code.append(c); gl.append(g); adv.append(min(a or w, 32767))
    n = Font(f.pack()); n.gl, n.adv, n.code = gl, adv, code; return n, sub, keep

# ———— 字体所在的 upk（不压缩的）————
def movie(d):
    """→ (Flash 文件起点, 占用长度, 解开的内容)。取最后一个，前面可能还有一份英文的"""
    for m in reversed(list(re.finditer(b"CFX", d))):
        a = m.start(); s, z, n = struct.unpack_from("<3i", d, a - 12)
        if s == n + 4 and z == 0 and 0 < n <= len(d) - a:
            try: return a, n, d[a:a+8] + zlib.decompress(d[a+8:a+n])
            except zlib.error: pass
    raise SystemExit("这个文件里没找到字体")
def names(b): return {f.name: f for t, _, q, n in tags(b) if t == 75 and b[q+2] & 0x80 for f in [Font(b[q:q+n])]}
def put(d, new):
    """换掉几款字体，返回新的 upk。new = {内部名: Font}"""
    a, n, b = movie(d); r = bytearray(); last = 0
    for t, p, q, m in tags(b):
        if t != 75: continue
        nm = b[q+5:q+5+b[q+4]].rstrip(b"\0").decode("latin1")
        if nm in new and b[q+2] & 0x80: x = new[nm].pack(); r += b[last:p] + struct.pack("<HI", 75 << 6 | 63, len(x)) + x; last = q + m
    r += b[last:]; struct.pack_into("<I", r, 4, len(r)); z = bytes(r[:8]) + zlib.compress(bytes(r[8:]), 9)
    # 文件目录里记着这个对象的大小和位置：两个数挨着，照“把字体整个包住”来认
    H = [(k, s, o) for k in range(0, min(a, 1 << 22) - 8) for s, o in [struct.unpack_from("<2i", d, k)] if a - 4096 < o < a and a + n <= o + s <= min(a + n + 64, len(d))]
    assert len(H) == 1, ("目录里认不准字体对象", H); k, s, o = H[0]; assert o + s == len(d), "字体不在文件末尾"
    out = bytearray(d[:a-12] + struct.pack("<3i", len(z) + 4, 0, len(z)) + z + d[a+n:]); struct.pack_into("<i", out, k, s + len(z) - n); return bytes(out)

def assemble(game, rel):
    """data.chs + 游戏原文件 → 完整的中文文件（疯人院用）"""
    P = game / "CHS/data.chs"; b = P.read_bytes(); q, = struct.unpack_from("<Q", b, 16)
    while q < len(b):
        nc, ns, nsz, osz, crc = struct.unpack_from("<2I2QI", b, q); q += 32; nm = b[q:q+2*nc-2].decode("utf-16le").replace("\\", "/"); q += (2 * nc + 7) & ~7; seg = [struct.unpack_from("<2Q", b, q + 16 * i) for i in range(ns)]; q += 16 * ns
        if nm.lower() != rel.lower(): continue
        d = (game / rel).read_bytes(); assert len(d) == osz and zlib.crc32(d[:4096]) == crc, "游戏原文件跟做补丁时的不一样"
        return b"".join((b if s >> 63 else d)[(s & (1 << 63) - 1):][:(seg[i+1][0] if i + 1 < ns else nsz) - at] for i, (at, s) in enumerate(seg))
    raise SystemExit("data.chs 里没有 " + rel)

def which(root):
    for g, F in FILES.items():
        for r in F:
            if g == "阿卡姆疯人院" and (root / "CHS/data.chs").exists() and (root / r).exists(): return g
            if (root / "CHS" / r).exists():
                if g in ("阿卡姆之城", "阿卡姆骑士"): return "阿卡姆骑士" if (root / "Binaries/Win64").exists() else "阿卡姆之城"
                return g
    raise SystemExit("这个文件夹里没有装中文补丁（要有 CHS 文件夹）：" + str(root))

def main(av):
    if not av: raise SystemExit(__doc__)
    root = Path(av[0]); g = which(root); T = SLOTS[g]; F = [r for r in FILES[g] if (root / "CHS" / r).exists() or g == "阿卡姆疯人院"]; print(f"《{g}》")
    if "--恢复" in av:
        for r in F:
            p = root / "CHS" / r; k = p.with_name(p.name + ".原字体")
            if k.exists(): p.unlink(); k.rename(p); print("  已恢复", r)
            elif g == "阿卡姆疯人院" and p.exists(): p.unlink(); print("  已恢复", r)
        return
    want = {}
    for a in av[1:]:
        k, _, v = a.partition("="); v, _, w = v.partition("@"); assert k in T, f"没有叫“{k}”的，只有：{'、'.join(T)}"; assert Path(v).exists(), "找不到字体文件 " + v; want[k] = (v, float(w) if w else None)
    if not want:
        for k, x in T.items(): print(f"  {k}：{x[2]}（GFxFonts.int 里叫 {x[1]}，字体内部名 {x[0]}）")
        return
    for r in F:
        p = root / "CHS" / r; d = p.read_bytes() if p.exists() else assemble(root, r); N = names(movie(d)[2]); new = {}
        for k, (v, w) in want.items():
            f, sub, keep = remake(N[T[k][0]], v, w); new[T[k][0]] = f; print(f"  {k} ← {Path(v).name}：{len(f.code)} 字，备用字体补 {len(sub)}，保留原字形 {len(keep)}")
        x = put(d, new)
        if p.exists() and not (b := p.with_name(p.name + ".原字体")).exists(): p.rename(b)
        p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(x); print("  写好", r)
if __name__ == "__main__": main(sys.argv[1:])

"""对话和过场字幕的贴图字体。疯人院的字幕不走 Flash，是引擎用 BmFonts.MediumFont 直接画的（画面窄于 800 用 SmallFont），原字体没有中文。
sub_font.py 输出目录 → 输出目录/<字高>/CommonGame_LOC_INT.upk，字高 18 / 27 / 36 / 54 对应 720 / 1080 / 1440 / 2160 行；外挂按分辨率挑，行距也由外挂改（引擎写死 26）。
从游戏里的英文原包读；换两个 Font、三张贴图，放到文件末尾，存成不压缩的包"""
import io, math, struct, sys
from pathlib import Path
import functools, numpy as np
from PIL import Image, ImageDraw, ImageFont
from upk import Upk, GAME
from env import FONTS, rows
from write_upk import walk, tagged, I
H = Path(__file__).resolve().parent; TTF = FONTS / "SourceHanSansSC-Medium.otf"; N = "CommonGame_LOC_INT.upk"; P = 2048
SIZES = {720: 18, 1080: 27, 1440: 36, 2160: 54}
@functools.lru_cache(1)
def chars():
    U = {c for n in ("lines", "ui") for r in rows(H / f"text/{n}.tsv") for c in r["zh"]}
    return sorted({ord(c) for c in U if c not in "\r\n\t"} | set(range(32, 127)) | set(range(0xA0, 0x100)))
def widths(em=54):
    """给断行用：字 → 占几个字宽 × 20480"""
    f = ImageFont.truetype(str(TTF), em); return {c: f.getlength(chr(c)) / em * 20480 for c in chars()}
def render(em):
    f = ImageFont.truetype(str(TTF), em); h = math.ceil(em * 1.2); top = round(em * 0.1); asc = f.getmetrics()[0]; base = top + round(em * 0.88)
    pages = [Image.new("L", (P, P))]; d = ImageDraw.Draw(pages[0]); x = y = 1; C = [(0, 0, 0, h, 0)]; M = {0: 0, 127: 0}
    for c in chars():
        w = max(1, round(f.getlength(chr(c))))
        if x + w + 1 > P: x = 1; y += h + 2
        if y + h + 1 > P: pages.append(Image.new("L", (P, P))); d = ImageDraw.Draw(pages[-1]); x = y = 1
        d.text((x, y + base), chr(c), font=f, fill=255, anchor="ls"); M[c] = len(C); C.append((x, y, w, h, len(pages) - 1)); x += w + 2
    assert len(pages) <= 3, len(pages); return pages, C, M
def dxt5(im):
    """灰度字形 → DXT5：颜色全白，字形放透明通道（端点固定 255 / 0，八级）。原字体也是这样，不是灰度图（12-26 认错过，字幕花屏）"""
    a = np.asarray(im, dtype=np.uint16); l = (a * 7 + 127) // 255; k = np.where(l == 7, 0, np.where(l == 0, 1, 8 - l)).astype(np.uint64); h, w = k.shape
    k = k.reshape(h // 4, 4, w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16); bits = (k << (np.arange(16, dtype=np.uint64) * np.uint64(3))).sum(1).astype("<u8")
    o = np.zeros((len(k), 16), np.uint8); o[:, 0] = 255; o[:, 2:8] = bits.view(np.uint8).reshape(-1, 8)[:, :6]; o[:, 8:12] = 255; return o.tobytes()
def undxt5(b, w, h):
    """用 PIL 自带的 DDS 解码器解，跟上面的编码互不相干"""
    hd = b"DDS " + struct.pack("<7I44x", 124, 0x81007, h, w, len(b), 0, 1) + struct.pack("<2I4s5I", 32, 4, b"DXT5", 0, 0, 0, 0, 0) + struct.pack("<5I", 0x1000, 0, 0, 0, 0); return Image.open(io.BytesIO(hd + b)).convert("RGBA")
def build(em, out):
    g = GAME / "BmGame/CookedPC" / N; raw = g.read_bytes(); u = Upk(g); b = bytearray(u.b); assert u.cf == 2, "不是英文原包"
    pages, C, M = render(em); ix = {u.path(i + 1): i for i in range(u.en)}; T = [ix["BmFonts.MediumFont.MediumFont_PageA"], ix["BmFonts.MediumFont.MediumFont_PageB"], ix["BmFonts.SmallFont.SmallFont_PageA"]]; new = {}
    cs = I(len(C)) + b"".join(struct.pack("<4iBi", x, y, w, h, p, 0) for x, y, w, h, p in C); mp = I(len(M)) + b"".join(struct.pack("<2H", k, v) for k, v in sorted(M.items()))
    for n in ("BmFonts.MediumFont", "BmFonts.SmallFont"):
        of = u.exp[ix[n]][5]; L, z = walk(u, of + 4); o = u.b[of:of + 4]
        for m, a, q, e in L: o += tagged(u.b[a:q], cs) if m == "Characters" else tagged(u.b[a:q], I(3, *(t + 1 for t in T))) if m == "Textures" else u.b[a:e]
        new[ix[n]] = lambda at, o=o + u.b[z - 8:z] + mp: o
    for k, t in enumerate(T):
        of, sz = u.exp[t][5], u.exp[t][4]; L, z = walk(u, of + 4); o = u.b[of:of + 4]; v = {"SizeX": P, "SizeY": P, "MipTailBaseIdx": 11}
        for m, a, q, e in L: o += u.b[a:q] + I(v[m]) if m in v else u.b[a:e]
        o += u.b[z - 8:z]; tail = u.b[z:of + sz]; assert tail[:12] == bytes(12) and struct.unpack_from("<2i", tail, 16) == (1, 0); n0, = struct.unpack_from("<i", tail, 24); rest = tail[36 + n0 + 8:]; assert struct.unpack_from("<2i", tail, 28) == (n0, of + (z - of) + 36) and len(rest) == 16
        assert u.name[struct.unpack_from("<i", u.b, next(q for m, a, q, e in L if m == "Format"))[0]] == "PF_DXT5"; px = dxt5(pages[k] if k < len(pages) else Image.new("L", (P, P)))
        new[t] = lambda at, o=o, px=px, rest=rest: o + I(0, 0, 0, at + len(o) + 16) + I(1, 0, len(px), len(px), at + len(o) + 36) + px + I(P, P) + rest
    q = 16 + struct.unpack_from("<i", raw, 12)[0] + 48; gn, = struct.unpack_from("<i", raw, q); q += 4 + 12 * gn + 8; cn = struct.unpack_from("<2i", raw, q)[1]
    struct.pack_into("<2i", b, q, 0, 0); b[q+8:q+16] = raw[q+8+16*cn:q+16+16*cn]; fp = 16 + struct.unpack_from("<i", raw, 12)[0]; struct.pack_into("<I", b, fp, u.flags & ~0x02000000)
    pe = u.eo; pos = []
    for k in range(u.en): pos.append(pe); pe += 68 + 4 * struct.unpack_from("<i", b, pe + 44)[0]
    for i, mk in new.items(): at = len(b); d = mk(at); b += d; struct.pack_into("<2i", b, pos[i] + 32, len(d), at)
    f = out / str(em) / N; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(b)
    v = Upk(f); assert v.name == u.name and all(v.b[y[5]:y[5]+y[4]] == u.b[x[5]:x[5]+x[4]] for i, (x, y) in enumerate(zip(u.exp, v.exp)) if i not in new)   # 别的对象一个字节没变
    for n in ("BmFonts.MediumFont", "BmFonts.SmallFont"):
        i = ix[n]; d, e = v.props(v.exp[i][5] + 4); a, l = d["Characters"]; k, = struct.unpack_from("<i", v.b, a); assert l == 4 + 21 * k and v.refs(d["Textures"]) == tuple(t + 1 for t in T); m, = struct.unpack_from("<i", v.b, e); assert e + 4 + 4 * m == v.exp[i][5] + v.exp[i][4]
        R_ = dict(struct.unpack_from("<2H", v.b, e + 4 + 4 * j) for j in range(m)); assert set(chars()) <= set(R_)
    # 从写好的包里把一句话拼出来，跟人眼看的一样
    D = [undxt5(v.b[(o := struct.unpack_from("<i", v.b, (z := walk(v, v.exp[t][5] + 4)[1]) + 32)[0]):o + P * P], P, P) for t in T]
    for k, g_ in enumerate(pages): df = np.abs(np.asarray(D[k].getchannel("A")).astype(int) - np.asarray(g_).astype(int)).max(); assert df <= 19 and np.asarray(D[k])[:, :, :3].min() == 255, df   # 八级，最多差半级
    t = T[0]; z = walk(u, u.exp[t][5] + 4)[1]; n, = struct.unpack_from("<i", u.b, z + 24); og = undxt5(u.b[z + 36:z + 36 + n], 256, 256); Image.composite(Image.new("RGB", og.size, "white"), Image.new("RGB", og.size, "#304050"), og.getchannel("A")).save(out / "英文原字体.png")   # 同一个解码器解原版，对照用
    s = "你完蛋了，蝙蝠侠！阿卡姆疯人院 Arkham 1234……“小丑”"; W = [struct.unpack_from("<4iB", v.b, a + 4 + 21 * R_[ord(c)]) for c in s]; im = Image.new("RGB", (sum(w[2] for w in W) + 8, W[0][3] + 8), "#304050"); x = 4
    for X, Y, w, h, p in W:   # 照引擎的画法：四遍黑边、一遍白字
        g_ = D[p].crop((X, Y, X + w, Y + h)).getchannel("A")
        for dx, dy, c in ((-1, -1, "black"), (-1, 1, "black"), (1, 1, "black"), (1, -1, "black"), (0, 0, "white")): im.paste(c, (x + dx, 4 + dy), g_)
        x += w
    im.save(f.parent / "样子.png"); print("字高", em, "字", len(C), "贴图", len(pages), "包", len(b) >> 20, "MB")
if __name__ == "__main__":
    for em in SIZES.values(): build(em, Path(sys.argv[1]))

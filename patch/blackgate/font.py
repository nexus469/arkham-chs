"""给 6 个字体加汉字（console 是调试用，不动）。结果是 fonts/ 下的 .cfon 和 .ctxr，外加 样子_*.png。
- 原来的字、按键图标照搬；汉字插在图标前面（程序拿「第一个图标的编号」分界），图标编号顺移。
- 贴图上字的大小跟显示大小分开：cfon 末尾记的宽高是显示用的，小字体的真贴图放大一倍，更清楚。
- 空格宽度改成 0，只当断行点；看得见的空格写 U+00A0。"""
import io, struct, sys; from pathlib import Path
import numpy as np; from PIL import Image, ImageDraw, ImageFont, ImageFilter
from ara import Ara, names, name_hash
from env import FONTS, WORK, rows
import txtr
R = Path(__file__).resolve().parent; OUT = WORK / "fonts"; TTF = lambda w: str(FONTS / f"SourceHanSansSC-{w}.otf"); G = ">bbbB4f"
F = {"voxbold": (1, "Bold"), "linefeed": (1, "Medium"), "bm_game": (1, "Bold"), "bm_header": (0, "Bold"), "chainprinter": (0, "Medium"), "chainprinter_small": (0, "Medium")}   # 1 = 带黑边；粗细跟原来的英文配
def chars(): return sorted({c for r in rows(R / "text/lines.tsv") for c in r["zh"] if ord(c) > 0x7f and c not in "«»"} | set("—…“”·"))
def read(b):
    """一档字体 → 字典"""
    pt, row, n = struct.unpack_from(">IfI", b); p = 12; g = [list(struct.unpack_from(G, b, p + 20 * i)) for i in range(n)]; p += 20 * n; v = []
    for f in "HHHHIHIH":
        c, = struct.unpack_from(">I", b, p); p += 4; v.append(list(struct.unpack_from(f">{c}{f}", b, p))); p += c * struct.calcsize(f)
    l = b[p]; s = b[p + 1:p + 1 + l]; p += 1 + l; W, H, B = struct.unpack_from(">IIf", b, p); assert p + 12 == len(b); return dict(pt=pt, row=row, g=g, v=v, tex=s.decode(), W=W, H=H, B=B)
def write(d):
    o = struct.pack(">IfI", d["pt"], d["row"], len(d["g"])) + b"".join(struct.pack(G, *x) for x in d["g"])
    for f, a in zip("HHHHIHIH", d["v"]): o += struct.pack(f">I{len(a)}{f}", len(a), *a)
    s = d["tex"].encode(); return o + bytes([len(s)]) + s + struct.pack(">IIf", d["W"], d["H"], d["B"])
def split(b):
    n, = struct.unpack_from(">I", b, 8); p = 12 + 8 * n; r = []
    for k in range(n): h, l = struct.unpack_from(">II", b, 12 + 8 * k); r.append((h, b[p:p + l])); p += l
    assert p == len(b); return r
def join(r): return b"FONT" + struct.pack(">II", 12, len(r)) + b"".join(struct.pack(">II", h, len(b)) for h, b in r) + b"".join(b for _, b in r)
def dxt5(im):
    """颜色用 PIL 压；透明通道自己压（两端固定 255 / 0，八级），PIL 压出来的边缘发毛"""
    f = io.BytesIO(); im.save(f, "DDS", pixel_format="DXT5"); o = np.frombuffer(f.getvalue()[128:], np.uint8).reshape(-1, 16).copy(); assert o.size == im.width * im.height
    a = np.asarray(im.getchannel("A"), np.uint16); l = (a * 7 + 127) // 255; k = np.where(l == 7, 0, np.where(l == 0, 1, 8 - l)).astype(np.uint64); h, w = k.shape
    k = k.reshape(h // 4, 4, w // 4, 4).transpose(0, 2, 1, 3).reshape(-1, 16); q = (k << (np.arange(16, dtype=np.uint64) * np.uint64(3))).sum(1).astype("<u8"); o[:, 0] = 255; o[:, 1] = 0; o[:, 2:8] = q.view(np.uint8).reshape(-1, 8)[:, :6]; return o.tobytes()
def extend(d, im, line, wt):
    S = 2 if d["pt"] < 24 else 1; em = round(d["pt"] * 1.08); hg = d["g"][ord("H")]; hh = (hg[7] - hg[5]) * d["H"]; mid = hg[2] + hh / 2; k3 = 2 * hh - hg[3]; ow = (1 if d["pt"] < 24 else 2) if line else 0
    im = im.crop((0, 0, im.width, im.getchannel("A").getbbox()[3] + 2)); W = max(2048, im.width * S); assert im.width == d["W"]
    f = ImageFont.truetype(TTF(wt), em * S); cell = (em + 2 * ow + 2) * S; per = W // cell; C = chars(); top = -(-im.height * S // 4) * 4; H = -(-(top + -(-(len(C) + 3) // per) * cell) // 256) * 256
    fill = Image.new("L", (W, H)); dr = ImageDraw.Draw(fill); new = []; asc = (ow + 1 + em * 0.5 + em * 0.38) * S   # 0.38em = 汉字中线到基线
    C.remove("—"); C.append("—")   # 破折号放最后，左右各空一格：线画满整格，两个连着用才接得上
    for i, c in enumerate(C):
        i += c == "—"; i += c == "—" and i % per == 0; x, y = i % per * cell, top + i // per * cell; dr.text((x + (ow + 1) * S, y + asc), c, font=f, fill=255, anchor="ls")
        if c == "—": b = fill.crop((x, y, x + cell, y + cell)).getbbox(); dr.rectangle((x, y + b[1], x + cell - 1, y + b[3] - 1), 255)
        a = em; new.append([-(ow + 1) + ow // 2, a + ow // 2 * 2 if line else a, round(mid - cell / S / 2), int(min(255, max(0, 2 * cell / S - k3))), x / W, y / H, (x + cell) / W, (y + cell) / H])
    al = fill
    if ow:
        r = ow * S; Z = np.asarray(fill, np.float32); al = np.zeros_like(Z)
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                q = np.hypot(dx, dy)
                if q <= r + 0.5: al = np.maximum(al, np.roll(Z, (dy, dx), (0, 1)) * min(1, r + 0.5 - q if q > r - 0.5 else 1))
        al = Image.fromarray(al.astype(np.uint8)); t = Image.merge("RGBA", (fill, fill, fill, al))
    else: t = Image.merge("RGBA", (Image.new("L", (W, H), 255),) * 3 + (al,))
    o = im.resize((im.width * S, im.height * S), Image.BICUBIC) if S > 1 else im; t.paste(o, (0, 0))
    for g in d["g"]: g[4:] = [g[4] * d["W"] * S / W, g[5] * d["H"] * S / H, g[6] * d["W"] * S / W, g[7] * d["H"] * S / H]
    asc_, i2, k2, i3, k3_, i4, k4, ctl = d["v"][0], *d["v"][1:]; ico = [x for x in ctl if x > 1]; at = min(ico) if ico else len(d["g"]); assert not ico or (len(d["g"]) == max(ico) + 1 and max(asc_ + i2 + i3) < at)
    sp = d["g"][32]; nb = [0, sp[1], sp[2], 0, 0, 0, 0, 0]; sp[1] = 0; new.append(nb); C = C + ["\u00a0"]
    d["g"][at:at] = new; d["v"][7] = [x + len(new) if x > 1 else x for x in ctl]
    for ks, ix, n in ((k2, i2, 2), (k3_, i3, 3)):
        m = dict(zip(ks, ix)); m.update({int.from_bytes(c.encode(), "big"): at + j for j, c in enumerate(C) if len(c.encode()) == n}); ks[:] = sorted(m); ix[:] = [m[k] for k in ks]
    d["W"], d["H"] = W // S, H // S; assert W % S == H % S == 0; return t
def draw(d, t, s, bg="#304050"):
    """照游戏的画法把一句话画出来：查字表 → 字形 → 位置"""
    S = t.width // d["W"]; m = {**dict(zip(d["v"][2], d["v"][1])), **dict(zip(d["v"][4], d["v"][3]))}; ls = s.split("\n"); im = Image.new("RGBA", (max(len(l) for l in ls) * round(d["pt"] * 1.3) * S + 20, round(d["row"] * len(ls) + 16) * S), bg)
    for r, l in enumerate(ls):
        x = 4
        for c in l:
            b = c.encode(); g = d["g"][d["v"][0][b[0]] if len(b) == 1 else m[int.from_bytes(b, "big")]]; q = t.crop(tuple(round(v) for v in (g[4] * t.width, g[5] * t.height, g[6] * t.width, g[7] * t.height)))
            if q.width and q.height: im.alpha_composite(q, (max(0, round((x + g[0]) * S)), max(0, round((8 + r * d["row"] + g[2]) * S))))
            x += g[1]
    return im
def main():
    OUT.mkdir(parents=True, exist_ok=True); a = Ara(); H = {h: i for i, h in a.hash.items()}; get = lambda p: a.raw(H[name_hash(p)])
    for n, (line, wt) in F.items():
        p = f"$/ozzy/fonts/_win/{n}.cfon"; b = get(p); r = split(b); assert join([(h, write(read(x))) for h, x in r]) == b; out = []; shots = []; done = {}
        for h, x in r:
            d = read(x); raw = get(d["tex"]); im = txtr.load(raw); assert (im.width, im.height) == (d["W"], d["H"]), (im.size, d["W"], d["H"])
            t = extend(d, im, line, wt); px = dxt5(t); hd = bytearray(raw[:0x84]); struct.pack_into(">HH", hd, 12, *t.size); struct.pack_into(">I", hd, 0x80, len(px)); o = bytes(hd) + px + raw[-28:]
            assert d["tex"] not in done or done[d["tex"]] == o, "两档共用一张贴图"; done[d["tex"]] = o; back = txtr.load(o); out.append((h, write(d))); (OUT / d["tex"].split("/")[-1]).write_bytes(o)
            A, Z = np.asarray(back).astype(int), np.asarray(t).astype(int); e = np.abs(A - Z)[..., 3].max(); q = (np.abs(A - Z)[..., :3].max(-1) * (Z[..., 3] > 128)).mean(); assert e <= 19 and q < 8, (e, q); print(n, h, "字形", len(d["g"]), "贴图", t.size, "透明最多差", e, "颜色平均差", round(float(q), 2)); shots.append(draw(d, back, "蝙蝠侠：进了黑门，你就咕噜不出来了。\nCatwoman 123：“小丑”——在行政楼……HgAx"))
        (OUT / f"{n}.cfon").write_bytes(join(out)); w = max(s.width for s in shots); im = Image.new("RGB", (w, sum(s.height + 6 for s in shots))); y = 0
        for s in shots: im.paste(s, (0, y)); y += s.height + 6
        im.save(OUT / f"样子_{n}.png")
if __name__ == "__main__": main()

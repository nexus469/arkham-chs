"""台词写进 upk：SoundNodeWave 原地改，长度一个字节都不变，只重新压缩碰到的压缩块。读游戏目录，写到输出目录。
write_upk.py 输出目录 份号 总份数 断好行的译文.json
Subtitles 换中文；LocalizedSubtitles 的 14 项改成「INT 中文 + 一项空格占位（凑长度）+ 12 项空」。写完重新打开逐条核对，别的字节必须一样。"""
import json, lzo, struct, sys, zlib
from pathlib import Path
from upk import Upk, GAME
C = GAME / "BmGame/CookedPC"; I = lambda *a: struct.pack(f"<{len(a)}i", *a)
def walk(u, p):
    """属性表 → [(名, 标记起点, 数据起点, 终点)], 结束位置"""
    o = []
    while True:
        a, k = struct.unpack_from("<ii", u.b, p); n = u.name[a]
        if n == "None": return o, p + 8
        t, _, sz, _ = struct.unpack_from("<4i", u.b, p + 8); t = u.name[t]; q = p + 24 + (4 if t == "BoolProperty" else 8 if t == "StructProperty" else 0); e = q if t == "BoolProperty" else q + sz
        o.append((n, p, q, e)); p = e
def text(s):
    if s.isascii(): return I(len(s) + 1) + s.encode() + b"\0"
    e = s.encode("utf-16le") + b"\0\0"; return I(-(len(e) // 2)) + e
def tagged(tag, v): return tag[:16] + I(len(v)) + tag[20:24] + v
def subs(u, a, zh):
    """一个字幕数组属性（标记起点, 数据起点）→ 换好文字的整个属性"""
    n, p, q, e = a; assert struct.unpack_from("<i", u.b, q)[0] == 1, "不止一段"; L, z = walk(u, q + 4); assert z == e; o = I(1)
    for m, x, y, w in L: o += tagged(u.b[x:y], text(zh)) if m == "Text" else u.b[x:w]
    return tagged(u.b[p:q], o + u.b[z - 8:z])
def rebuild(u, of, sz, zh):
    P, end = walk(u, of + 4); D = {x[0]: x for x in P}; A, L = D["Subtitles"], D["LocalizedSubtitles"]; assert A[1] < L[1]; b = u.b
    n, = struct.unpack_from("<i", b, L[2]); F, z = walk(u, L[2] + 4); S = {x[0]: x for x in F}["Subtitles"]; none = b[z - 8:z]
    first = b"".join(subs(u, x, zh) if x[0] == "Subtitles" else b[x[1]:x[3]] for x in F) + none
    T = walk(u, S[2] + 4)[0]; tt = next(b[x:y] for m, x, y, w in T if m == "Text"); st = b[S[1]:S[2]]; head = b[of:A[1]] + subs(u, A, zh) + b[A[3]:L[1]]; tail = b[L[3]:of + sz]
    pad = lambda k: tagged(st, I(1) + tagged(tt, I(k) + b" " * (k - 1) + b"\0") + none) + none
    mk = lambda k: head + tagged(b[L[1]:L[2]], I(n) + first + pad(k) + none * (n - 2)) + tail
    k = sz - len(mk(1)) + 1; assert k >= 1, f"放不下，差 {1-k}"; o = mk(k); assert len(o) == sz; return o
def repack(raw, u, new):
    """解开的整包 → 照原来的分块重压，只压变了的块。返回文件内容；分块表位置记在 repack.at"""
    q = 16 + struct.unpack_from("<i", raw, 12)[0] + 48; g, = struct.unpack_from("<i", raw, q); q += 4 + 12 * g + 8; cf, cn = struct.unpack_from("<2i", raw, q); q += 8
    if not cn: res = bytes(new)
    else:
        ch = [struct.unpack_from("<4i", raw, q + 16 * k) for k in range(cn)]; res = bytearray(raw[:ch[0][2]])
        for k, (uo, us, co, cs) in enumerate(ch):
            m, bs, ct, ut = struct.unpack_from("<I3i", raw, co); nb = (ut + bs - 1) // bs; t = struct.unpack_from(f"<{2*nb}i", raw, co + 16); s = co + 16 + 8 * nb; w = uo; Z = []
            for j in range(nb):
                a, z = t[2*j], t[2*j+1]; v = bytes(new[w:w + z]); Z.append((raw[s:s + a] if v == u.b[w:w + z] else zlib.compress(v) if cf == 1 else lzo.compress(v, 1, False), z)); s += a; w += z
            c0 = len(res); res += struct.pack("<I3i", m, bs, sum(len(a) for a, _ in Z), ut) + b"".join(I(len(a), z) for a, z in Z) + b"".join(a for a, _ in Z); struct.pack_into("<2i", res, q + 16 * k + 8, c0, len(res) - c0)
    repack.at = (q, cn, ch[0][0] if cn else 0); return res
def patch(p, T, out):
    u = Upk(p); raw = p.read_bytes(); E = []
    for i in range(u.en):
        if u.cls(i) != "SoundNodeWave": continue
        zh = T.get(u.path(i + 1).lower())
        if zh: _, _, _, _, sz, of = u.exp[i]; E.append((i, of, rebuild(u, of, sz, zh), zh))
    if not E: return 0
    new = bytearray(u.b)
    for _, of, b, _ in E: new[of:of + len(b)] = b
    res = repack(raw, u, new); q, cn, at = repack.at
    f = out / p.relative_to(C); f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(res)
    v = Upk(f); assert v.b[:q] == u.b[:q] and len(v.b) == len(u.b) and v.exp == u.exp; H = q + 16 * cn   # 核对：分块表以外的包头、台词以外的内容
    assert v.b[H:at] == u.b[H:at] or not cn
    for i, of, b, zh in sorted(E, key=lambda x: x[1]):
        assert v.b[at:of] == u.b[at:of], "别的内容变了"; at = of + len(b); d = v.obj(i); L = v.arr(d["LocalizedSubtitles"]); assert v.arr(d["Subtitles"])[0]["Text"] == zh == v.arr(L[0]["Subtitles"])[0]["Text"] and len(L) == len(u.arr(u.obj(i)["LocalizedSubtitles"]))
    assert v.b[at:] == u.b[at:]; return len(E)
if __name__ == "__main__":
    out = Path(sys.argv[1]); k, n = map(int, sys.argv[2:4]); T = json.loads(Path(sys.argv[4]).read_text("utf8"))
    F = sorted(C.rglob("*_INT.upk"), key=lambda p: -p.stat().st_size); tot = fs = 0; bad = []
    for p in F[k::n]:
        try: m = patch(p, T, out); tot += m; fs += m > 0
        except Exception as e: bad.append((str(p.relative_to(C)), repr(e)[:160]))
    print(f"份{k} 扫了 {len(F[k::n])} 个，写了 {fs} 个包 {tot} 处", "出错", bad[:5], len(bad)); assert not bad

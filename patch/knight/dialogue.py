"""骑士的台词对象。DialogueText 有 11 种语言，第 0 种换成中文，其余清空，省下的字节在最后一种语言里用空格补齐。"""
import struct
import delta
from packages import I, MAGIC, NoRoom, Pkg, fstr, i32, wstr
CLASSES = {"AkDialogueEvent"}; TAIL = 4293591619; BS = 131072
def text(u, b):
    """找 DialogueText → (长度字段, 数据起, 止)，没有返回 None"""
    p = 0; r = None
    while True:
        t, = struct.unpack_from("<H", b, p)
        if not t: assert p + 2 == len(b), "台词对象长度不对"; return r
        p += 4
        if t in (2, 3, 4, 16): p += 4
        elif t == 13: n = i32(b, p); p += 4 + (n if n >= 0 else -2 * n)
        elif t == 1: p += 16 + max(i32(b, p + 8), 1)
        elif t == 9:
            k, n = i32(b, p), i32(b, p + 8); p += 16; assert 0 <= k < len(u.name) and n >= 0 and p + n <= len(b), "台词数组不对"
            if u.name[k] == "DialogueText": r = (p - 8, p, p + n)
            p += n
        else: raise AssertionError(f"台词里有不认识的标记 {t}")
def rebuild(u, cls, b, s):
    x = text(u, b)
    if not x: return None
    _, a, z = x
    if fstr(b, a + 4) == s: return b
    k = i32(b, a)
    if k < 2: raise NoRoom   # 只有一种语言
    w = I(k) + wstr(s) + bytes(4 * (k - 2)); fill = z - a - len(w) - 4
    if fill < 0: raise NoRoom
    return b[:a] + w + I(fill) + (b" " * (fill - 1) + b"\0" if fill else b"") + b[z:]
def check(u, cls, b, s):
    x = text(u, b)
    if x: assert fstr(b, x[1] + 4) == s, "台词没写对"
    return bool(x)
def english(u, T): t = u.read(u.size - 12, 12); return not (struct.unpack_from("<I", t, 8)[0] == TAIL and i32(t, 0) == i32(t, 4))   # 旧汉化在包尾留了记号
def append(u, T):
    """原地放不下的几个小包：新台词接到包尾，导出表指过去；前两个分块不动，其余内容连同新台词并成最后一整块。
    新台词不能另起一块：游戏加载时跳到后面的分块取台词会读到乱数据，一进游戏就崩（实机试过）。"""
    d = u.d; add = b""; ex = {}; n = 0; want = {}
    for i, c in u.talk:
        if (k := u.key(i)) not in T: continue
        b = u.obj(i); x = text(u, b)
        if x: ln, a, z = x; w = b[a:a+4] + wstr(T[k]) + bytes(4 * (i32(b, a) - 1)); b = b[:ln] + struct.pack("<q", len(w)) + b[a:a] + w + b[z:]; n += 1; want[i] = T[k]
        ex[u.pos[i] + 36] = I(len(b), u.size + len(add)); add += b
    add += struct.pack("<3I", u.size, u.size, TAIL)
    def edit(x, uo):
        """套用导出表的改动，没碰到返回 None"""
        c = None
        for p, v in ex.items():
            for q in range(8):
                if 0 <= p + q - uo < len(x): c = c or bytearray(x); c[p+q-uo] = v[q]
        return c and bytes(c)
    if not u.flag: o = (edit(d, 0) or d) + add
    else:
        assert len(u.ch) >= 2, "分块太少"; C = []; k = 0
        for uo, us, co, _ in u.ch[:2]:
            Z = []; assert not us or i32(d, co + 4) == BS
            while k < len(u.bl) and u.st[k] < uo + us: _, y, p, cs, _ = u.bl[k]; e = edit(u.block(k), u.st[k]); Z.append((y, u.pack(e) if e else d[p:p+cs])); k += 1
            C.append(Z)
        x = b"".join(u.block(j) for j in range(k, len(u.bl))); x = (edit(x, u.st[k]) if k < len(u.bl) else None) or x; x += add; C.append([(len(x[j:j+BS]), u.pack(x[j:j+BS])) for j in range(0, len(x), BS)])
        rest = d[u.table + 8 + 16 * len(u.ch):u.ch[0][2]]; at = u.table + 8 + 16 * len(C) + len(rest); uo = u.ch[0][0]; tab = body = b""
        for Z in C: us = sum(y for y, _ in Z); h = struct.pack("<I3i", MAGIC, BS, sum(len(z) for _, z in Z), us) + b"".join(I(len(z), y) for y, z in Z) + b"".join(z for _, z in Z); tab += I(uo, us, at, len(h)); at += len(h); uo += us; body += h
        o = d[:u.table+4] + I(len(C)) + tab + rest + body
    v = Pkg(o, CLASSES); assert v.name == u.name and v.en == u.en and all(check(v, c, v.obj(i), want[i]) for i, c in v.talk if i in want); lo, hi = u.eo, u.eo + 72 * u.en   # 导出表和台词以外一个字节不许变
    assert v.read(u.no, lo - u.no) == u.read(u.no, lo - u.no) and v.read(hi, u.size - hi) == u.read(hi, u.size - hi) and all(a == b or i in dict(u.talk) for i, (a, b) in enumerate(zip(u.exp, v.exp))), "原内容变了"
    return delta.match(d, o), n

"""之城的台词对象。属性 = u16 类型 + u16 编号 + 数据。原来 LocalizedSubtitles 里有 11 种语言，换成「INT 中文 + 一项占位」，占位项的语言名是一串空格，用来凑长度。"""
import struct
from packages import I, fstr, i32, wstr
CLASSES = {"RDialogueEvent", "RSubtitle"}
def props(b, p):
    """一段属性 → {编号: (起, 数据起, 止)}, 结束位置"""
    r = {}
    while True:
        t, = struct.unpack_from("<H", b, p)
        if not t: return r, p + 2
        k, = struct.unpack_from("<H", b, p + 2); a = p; p += 4; x = p
        if t in (2, 4, 16): p += 4
        elif t == 3: p += 17
        elif t == 6: p += 8
        elif t == 13: n = i32(b, p); p += 4 + (n if n >= 0 else -2 * n)
        elif t == 1: p += 16 + max(i32(b, p + 8), 1)
        elif t == 9: n = i32(b, p + 8); p += 16; x = p; assert n >= 0 and p + n <= len(b), "数组不对"; p += n
        else: raise AssertionError(f"不认识的标记 {t}")
        r.setdefault(k, (a, x, p))
def subs(b):
    """字幕数组 → [(文字, 时间属性的原样字节)]"""
    p = 4; o = []
    for _ in range(i32(b, 0)): r, e = props(b, p); o.append((fstr(b, r[0][1]) if 0 in r else "", b[r[12][0]:r[12][2]] if 12 in r else b"")); p = e
    assert p == len(b), "字幕数组长度不对"; return o
def langs(b): r, _ = props(b, 4); assert 12 in r, "第一种语言没有字幕"; return i32(b, 0), fstr(b, r[0][1]) if 0 in r else "", r[12]
def arr(k, name, v): return struct.pack("<2H", 9, k) + name + struct.pack("<q", len(v)) + v
def rebuild(u, cls, b, S):
    """RDialogueEvent 有 0x5c 和 0x9c 两处，RSubtitle 只有 0x3c 一处"""
    r, e = props(b, 4); assert e == len(b), "台词对象长度不对"; L = r.get(0x3C if cls == "RSubtitle" else 0x9C); A = r.get(0x5C) if cls != "RSubtitle" else None; assert L, "没有多语言字幕"
    v = b[L[1]:L[2]]; _, first, s = langs(v); assert first == "INT", "第一种语言不是 INT"; old = subs(v[s[1]:s[2]]); assert len(old) == len(S), "段数不对"
    new = I(len(S)) + b"".join(b"\x0d\0\0\0" + wstr(z) + t + b"\0\0" for z, (_, t) in zip(S, old)); it = I(2) + b"\x0d\0\0\0" + I(4) + b"INT\0" + arr(12, v[s[0]+4:s[0]+12], new) + b"\0\0" + b"\x0d\0\0\0"
    if A: assert A[0] < L[0], "属性顺序不对"; head = b[:A[0]] + arr(0x5C, b[A[0]+4:A[0]+12], new) + b[A[2]:L[0]]
    else: head = b[:L[0]]
    tail = b[L[2]:]; fill = len(b) - len(head) - len(tail) - 20 - len(it) - 6; assert fill >= 1, f"放不下，差 {1 - fill} 字节"
    return head + arr(struct.unpack_from("<H", b, L[0] + 2)[0], b[L[0]+4:L[0]+12], it + I(fill) + b" " * (fill - 1) + b"\0\0\0") + tail
def check(u, cls, b, S):
    r, e = props(b, 4); assert e == len(b); q = lambda v: [x for x, _ in subs(v)]; assert cls == "RSubtitle" or q(b[r[0x5C][1]:r[0x5C][2]]) == S, "台词没写对"
    p = r[0x3C if cls == "RSubtitle" else 0x9C]; v = b[p[1]:p[2]]; k, f, s = langs(v); assert k == 2 and f == "INT" and q(v[s[1]:s[2]]) == S, "台词没写对"; return 1
def english(u, T):
    """是不是英文原包（多语言字幕还在）。看全部：有的包第一句只有韩文"""
    for i, c in u.talk:
        if u.nm(i).startswith("Default__"): continue
        b = u.obj(i); L = props(b, 4)[0].get(0x3C if c == "RSubtitle" else 0x9C)
        if L and i32(b, L[1]) > 2: return True
    return False

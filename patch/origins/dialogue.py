"""起源的台词对象。属性带名字：u16 类型 + 名字序号 i32 + 名字编号 i32 + 长度 i32 + 下标 i32 + 数据；u16 0 结束。
怎么凑长度：LocalizedSubtitles 里 11 种语言的项数、顺序都留着，LANG_Int 换成中文，再从后面的语言起清空，直到腾够地方；剩下的字节在最后清空的那种语言里用一串空格补齐。
（Startup.upk 里还有之城留下的 41 条旧电台，那个包有指纹校验，改了游戏就退出，所以不写。）"""
import struct
from packages import I, fstr, i32, wstr
CLASSES = {"RDialogueEvent"}; EXTRA = True; PAD = 2 + 16 + 4 + 1 + 2
def props(u, b, p):
    """→ {名字: (起, 数据起, 止, 类型)}, 结束位置。布尔占 1 字节，结构（10）前面多 8 字节结构名"""
    r = {}
    while True:
        t, = struct.unpack_from("<H", b, p)
        if not t: return r, p + 2
        k, _, n, _ = struct.unpack_from("<4i", b, p + 2); a = p; p += 18
        if t == 3: n = 1
        elif t == 10: p += 8
        assert 0 <= k < len(u.name) and n >= 0 and p + n <= len(b), "属性不对"; r.setdefault(u.name[k], (a, p, p + n, t)); p += n
def put(b, x, v): return b[x[0]:x[0]+10] + I(len(v)) + b[x[0]+14:x[1]] + v   # 换掉一个属性的数据，头照抄、长度改对
def subs(u, b):
    p = 4; o = []
    for _ in range(i32(b, 0)): r, e = props(u, b, p); o.append(fstr(b, r["Text"][1]) if "Text" in r else ""); p = e
    assert p == len(b), "字幕数组长度不对"; return o
def text(u, b, S):
    """字幕数组换字：每段只换 Text，别的（时间等）原样"""
    n = i32(b, 0); assert n == len(S), "段数不对"; w = [I(n)]; p = 4
    for z in S:
        r, e = props(u, b, p); t = r.get("Text")
        if t: w += [b[p:t[0]], put(b, t, wstr(z)), b[t[2]:e]]
        else: assert not z, "原来没有字的一段"; w.append(b[p:e])
        p = e
    assert p == len(b), "字幕数组长度不对"; return b"".join(w)
def langs(u, b):
    """→ [[语言名, 起, 止, 字幕属性]]"""
    p = 4; o = []
    for _ in range(i32(b, 0)):
        r, e = props(u, b, p); l = r.get("Language"); o.append((("" if not l else fstr(b, l[1]) if l[3] == 13 else u.name[i32(b, l[1])]), p, e, r.get("Subtitles"))); p = e
    assert p == len(b), "语言数组长度不对"; return o
def rebuild(u, cls, b, S):
    r, e = props(u, b, 4); assert e == len(b), "台词对象长度不对"; assert "Subtitles" not in r, "多了一处字幕"; A = r.get("LocalizedSubtitles"); assert A, "没有多语言字幕"; v = b[A[1]:A[2]]; L = langs(u, v); N = [v[a:z] for _, a, z, _ in L]
    at = [i for i, x in enumerate(L) if x[0] == "LANG_Int" and x[3]]; assert len(at) == 1, "英文字幕不是一份"; at = at[0]; swap = lambda i, z: v[L[i][1]:L[i][3][0]] + put(v, L[i][3], z) + v[L[i][3][2]:L[i][2]]; s = L[at][3]
    if subs(u, v[s[1]:s[2]]) == S: return b
    N[at] = swap(at, text(u, v[s[1]:s[2]], S)); need = len(N[at]) - (L[at][2] - L[at][1])
    for i in range(len(L) - 1, -1, -1):   # need > 0 要腾地方，< 0 要补。一种一种清空，剩余为 0 或够放一段空格时收工
        if not need: break
        s = L[i][3]
        if i == at or not s or not i32(v, s[1]): continue
        old = v[s[1]:s[2]]; t = props(u, old, 4)[0].get("Text")
        if not t: continue
        N[i] = swap(i, bytes(4)); need -= len(old) - 4
        if need <= -PAD: k = -need - (PAD - 1); N[i] = swap(i, I(1) + put(old, t, I(k) + b" " * (k - 1) + b"\0") + b"\0\0"); need = 0
    tail = b[A[2]:]
    if need:   # 只有英文、没别的语言可清的：差的几个字节由调试用的名字栏补（末尾加空格或截短；游戏显示用的是另一栏 CharacterName）
        n = r.get("debugSubtitleCharacterName"); assert n and n[0] >= A[2] and i32(b, n[1]) > max(need, 0), f"放不下，差 {need} 字节"; d = b[n[1]+4:n[2]-1]; d = d[:len(d)-need] if need > 0 else d + b" " * -need; tail = b[A[2]:n[0]] + put(b, n, I(len(d) + 1) + d + b"\0") + b[n[2]:]
    return b[:A[0]] + put(b, A, I(len(L)) + b"".join(N)) + tail
def english_text(u, b):
    A = props(u, b, 4)[0].get("LocalizedSubtitles"); v = b[A[1]:A[2]] if A else I(0); return [subs(u, v[s[1]:s[2]]) for n, _, _, s in langs(u, v) if n == "LANG_Int" and s]
def check(u, cls, b, S): assert english_text(u, b) == [S], "台词没写对"; return 1
def english(u, T): return not any("\u2e80" < c < "\ufff0" for i, _ in u.talk if u.key(i) in T for L in english_text(u, u.obj(i)) for x in L for c in x)   # 英文栏里还没有汉字

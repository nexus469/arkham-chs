"""右对齐文字的断行，各作共用（12-30）。居中的字幕走wrap.py，右对齐的一律走这里的 right()。
做法照官方日文版：按意思断行，行末不留逗号句号，右边才齐。「？！…”」这类有语气的留着。
哪些文字右对齐：各作自己的 right-align.tsv，一行一类：开关 TAB 名称 TAB 文件正则 TAB 节正则 TAB 键正则 TAB 框宽 TAB 字号 TAB 最多几行
自动断得不好的写进各作的手工表，手工的优先。"""
import math, re
from pathlib import Path
END = "，。、；："
def trim(t, nl="\n"): return nl.join(l.strip(" ").rstrip(END) for l in t.split(nl))   # 去掉每行末尾的标点
def same(a, b, nl="\n"):
    """断过的 b 跟原句 a 比：只许在换行处和句末少掉标点、空格，别的一个字符都不能差"""
    p = 0
    for l in b.split(nl):
        while p < len(a) and a[p] in END + " " and not a.startswith(l, p): p += 1
        if not a.startswith(l, p): return False
        p += len(l)
    return not a[p:].strip(END + " ")
def hand(path):
    """手工表：一行一句，“ / ”是换行，行末不写标点。返回 函数(原句) → 断好的样子或 None；.left() 是没用上的"""
    T = [l.replace(" / ", "\n") for l in Path(path).read_text("utf8").splitlines() if l.strip() and l[0] != "#"]; used = set(); K = {}
    q = lambda x: re.sub(r"[，。、；：\s]", "", x)
    for t in T: assert q(t) not in K, ("重复", t); K[q(t)] = t
    def go(s):
        t = K.get(q(s))
        if t: assert same(s, t), ("手工断行跟译文不一样", s, t); used.add(t); return t
    go.left = lambda: [t for t in T if t not in used]; return go
class Rules:
    def __init__(s, path):
        s.L = []
        for l in Path(path).read_text("utf8").splitlines():
            if l.strip() and l[0] != "#":
                on, name, f, sec, k, w, z, n = l.split("\t"); assert on in "开关", l; s.L.append((on == "开", name, re.compile(f), re.compile(sec), re.compile(k), float(w), float(z), int(n)))
    def find(s, f, sec, k):
        """这条文字属于哪类右对齐 → (名称, 一行几个汉字宽, 最多几行)；不是或没开 → None"""
        for on, name, a, b, c, w, z, n in s.L:
            if a.fullmatch(f) and b.fullmatch(sec) and c.fullmatch(k): return (name, (w - 4) / (z * .96) - .3, n) if on else None   # 每边 2 像素、字体缩放 0.96，再留一点余量
PU = END + "？！…"
def cost(s, i, v):
    """断在 i 的代价。标点后照 stops 给的；不在标点后的加重，书名号两边、断口前后只剩几个字的再加重"""
    if s[i-1] in PU or s[i-1] == "”" and s[i-2] in PU: return v
    v = v * 1.6 + 1
    if s[i-1] in "》」" or s[i] in "《「": v += 5
    a = i
    while a and s[a-1] not in PU: a -= 1
    b = i
    while b < len(s) and s[b] not in PU: b += 1
    if a and i - a <= 5: v += 6      # “……，如果 / 侦测到”
    if b < len(s) and b - i <= 4: v += 6   # “解决 / 该目标，”
    return v
def right(s, width, stops, box, most=99):
    """s 断成适合右对齐的样子，返回带换行符的句子；放不下返回 None。
    width(字) = 这个字几个汉字宽；stops(句) = {能断的位置: 代价}（wrap.py 里的）。行末标点会去掉，所以不算宽度。"""
    X = [0]
    for c in s: X.append(X[-1] + width(c))
    P = {i: cost(s, i, v) for i, v in stops(s).items()}; C = [0] + sorted(P) + [len(s)]; n = len(C)
    def w(a, b):
        while b > a and s[b-1] in END + " ": b -= 1
        while a < b and s[a] == " ": a += 1
        return X[b] - X[a]
    if w(0, len(s)) <= box: return trim(s)
    lo = max(2, math.ceil(w(0, len(s)) / box)); top = None
    for k in range(lo, max(lo, min(most, lo + 9)) + 1):   # 行数取最少；多一行能断得更顺也行
        if top and k > first + 1: break
        avg = X[-1] / k; D = [{0: (0.0, None)}] + [{} for _ in range(k)]
        for r in range(1, k + 1):
            for j in range(1, n):
                best = None
                for i, (c0, _) in D[r-1].items():
                    if i >= j: continue
                    x = w(C[i], C[j])
                    if x > box: continue
                    c = c0 + ((x - avg) / 4) ** 2 + (6 if x < 4 else 0) + (P[C[j]] * 1.5 if j < n - 1 else 0)
                    if best is None or c < best[0]: best = (c, i)
                if best and (j < n - 1 or r == k): D[r][j] = best
        if n - 1 in D[k]:
            if not top: first = k
            tot = D[k][n-1][0] + 3 * (k - first)
            if not top or tot < top[0]:
                cut = []; j = n - 1
                for r in range(k, 0, -1): j = D[r][j][1]; cut.append(C[j])
                cut = sorted(cut)[1:]; top = (tot, trim("\n".join(s[a:b] for a, b in zip([0] + cut, cut + [len(s)]))))
    return top and top[1]
def maker(root, width, stops, nl="\\n"):
    """出包脚本用：root = 这一作的目录（读 right-align.tsv、ui-breaks.txt）。返回 函数(文件, 节, 键, 译文) → 出包的样子（换行写成 nl）；全部跑完调 .end() 查手工表有没有没用上的"""
    Q = Rules(Path(root) / "right-align.tsv"); H = hand(Path(root) / "ui-breaks.txt"); N = {}
    def go(a, s, k, v):
        r = Q.find(a, s, k)
        if not r or not v: return v
        name, box, most = r; y = H(v)
        if y: assert all(sum(map(width, l)) <= box for l in y.split("\n")), ("手工断行太宽，会再折", y)
        else: y = right(v, width, stops, box, most)
        assert y and same(v, y), ("右对齐断行出错", a, s, k, v, y); N[name] = N.get(name, 0) + 1; return y.replace("\n", nl)
    def end(): assert not H.left(), ("ui-breaks.txt 没用上", H.left()); print("右对齐断行", N)
    go.end = end; go.rules = Q; return go

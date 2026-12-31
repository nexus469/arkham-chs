"""包3 台词折行：每屏重新折，按词断，每行不超过 LIM 个汉字宽（英文手动分过的最宽一行），能一行放下就一行，优先在标点后面断。只在出包时折，库里不存；自动断得不好的和界面的写在 hand-breaks.txt。"""
import logging, re, sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import jieba; from env import words; from font import W
jieba.setLogLevel(logging.ERROR); LIM = 19.4   # 字幕框宽 800、字号 40 = 20 个汉字；英文手动分行最宽 19.36
R = Path(__file__).resolve().parent
FOL = set("，。、；：？！…—）》”’%·"); LEAD = set("（《“‘["); han = lambda c: "\u4e00" <= c <= "\u9fff"
TAIL = set("的了吗呢吧啊着过们地得儿里上下中内外么嘛呀呗啦个些次枚件条张份间台块把座家种格层间"); HEAD = set("请有于正不没很最也都就还再又把被在是从向往对给让叫跟和与或这那每各第一两三几我你他她它您可会能要想得该别太更只但而若如为以将")
for w in words(R / "terms.txt"): jieba.add_word(w, 100000)
for w in words(R / "break-words.txt"): jieba.add_word(w, 1000000)
def cuts(s):   # 能断的下标 → 代价
    p = set(); t = 0; D = {}
    for w in jieba.cut(s, HMM=False): t += len(w); p.add(t)
    inn = {i for m in re.finditer(r"《[^》]{1,14}》", s) for i in range(m.start() + 1, m.end())}   # 书名号里不断
    for i in range(1, len(s)):
        if i in inn: continue
        x, y = s[i - 1], s[i]
        if y in FOL or x in LEAD or x == "·" or y == "·": continue
        if x in "。！？": D[i] = 0; continue
        if x in "，；：、…—”》）": D[i] = 30 if x == "》" and s[i:i + 2] == "体验" else {"、": 2.5, "》": 6, "”": 5}.get(x, 1.5); continue
        if y in "“《（": D[i] = 5; continue
        if i not in p or not (han(x) and han(y)) and x != " " and not (han(x) ^ han(y)): continue
        if x.isdigit() or x == "第" and y.isdigit(): continue
        c = 7
        if y in TAIL and (i + 1 in p or i + 1 == len(s)) or x in HEAD and (i - 1 in p or i == 1): c = 30
        if x == "的": c = 5.5
        D[i] = c
    return D
def fold(s, lim=LIM):   # s：一屏，不含换行
    if W(s) <= lim: return [s]
    D = cuts(s); n = len(s); best = {0: (0, None)}; P = sorted(D) + [n]; m = re.match(r"[^：。，]{1,8}：", s); pre = m.end() if m else 0
    K = 2
    while True:
        T = [{0: (0.0, None)}]; avg = W(s) / K
        for k in range(K):
            N = {}
            for a, (c, _) in T[-1].items():
                for b in P:
                    if b <= a: continue
                    w = W(s[a:b].strip())
                    if w > lim: break
                    if k == 0 and b < pre: continue
                    if k == 0 and b == pre: c1 = 14
                    else: c1 = 0
                    if len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", s[a:b])) < 2 + (k == 0 and pre) and not (k == 0 and b == pre): continue
                    v = c + c1 + (D[b] if b < n else 0) + abs(w - avg) * .35
                    if b not in N or v < N[b][0]: N[b] = (v, a)
            T.append(N)
        if n in T[K]:
            o = []; b = n
            for k in range(K, 0, -1): a = T[k][b][1]; o.append(s[a:b].strip()); b = a
            return o[::-1]
        K += 1
        if K > 5: raise ValueError(s)
def join(z): return re.sub(r"(?<=[A-Za-z0-9])\n(?=[A-Za-z0-9])", " ", z.strip("\n")).replace("\n", "")
import right_align   # 右对齐文字的断行，各作共用
HAND = {}; USED = set()   # hand-breaks.txt：去掉换行的原文 → 折好的样子
sec = ""
for l in (R / "hand-breaks.txt").read_text("utf8").splitlines():
    if l.startswith("## "): sec = l
    if l and not l.startswith("#"):
        k = l.replace(" / ", ""); assert k not in HAND, "重复 " + k; HAND[k] = l.replace(" / ", "\n")
        if "案件、证物说明" in sec: HAND[k] = right_align.trim(HAND[k])   # 右对齐的框：行末不留标点，右边才齐（12-30，日文版也这么做）
def hand(s):
    if s in HAND: USED.add(s); return HAND[s]
def cook(z): return "|".join(hand(join(p)) or "\n".join(fold(join(p))) for p in z.split("|"))
def ui(z): return hand(z.replace("\n", "")) or z   # 界面整条对上才换，别的照译稿
def unused(): return sorted(set(HAND) - USED)   # 译文改过、表里没跟着改的

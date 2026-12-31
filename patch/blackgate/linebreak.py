"""断行：游戏自己按框宽断，只认空格；空格在字库里是零宽的。这里在词与词之间插空格，看得见的空格换成 U+00A0。
分词断错了：把词加进 break-words.txt，不改译文。"""
import logging, re, sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import jieba
from env import PATCH, words as load_words
jieba.setLogLevel(logging.ERROR); R = Path(__file__).resolve().parent; NB = "\u00a0"
FOL = set("，。、；：？！…—）》”’%·"); LEAD = set("（《“‘"); han = lambda c: "\u4e00" <= c <= "\u9fff"; TOK = re.compile(r"%[A-Z0-9_]+%")
TAIL = set("的了吗呢吧啊着过们地得儿里上下中内外么嘛呀呗啦个些次枚件条张份间台块把座家种格层间")   # 不打头
HEAD = set("不没很最也都就还再又把被在是从向往对给让叫跟和与或这那每各第一两三几我你他她它您可会能要想得该别太更只但而若如为以将")   # 不收尾
CLOSE = {"WHITE"}
def words():
    for w in load_words(PATCH / "common/glossary-words.txt") + load_words(R / "terms.txt"): jieba.add_word(w, 100000)
    for l in load_words(R / "break-words.txt"):
        for w in l.split(): jieba.add_word(w, 1000000)
def points(s):
    """能断的下标（在它前面断），s 是一行、不含换行"""
    a = [m.span() for m in TOK.finditer(s)]; ins = {i for x, y in a for i in range(x + 1, y)}; opens = {x for x, y in a if s[x + 1:y - 1] not in CLOSE}; ends = {y for _, y in a}
    p = set(); t = 0
    for w in jieba.cut(TOK.sub(lambda m: "\u3000" * len(m[0]), s), HMM=False): t += len(w); p.add(t)
    r = []
    for i in sorted(p - {len(s)}):
        x, y = s[i - 1], s[i]
        if i in ins or y in FOL and i not in opens or x in LEAD or x == " " or y == " " or not (han(x) or han(y) or x in FOL): continue
        if i in ends and s[:i].endswith("%WHITE%") is False: continue                    # 图标、开头的颜色后面不断
        if y == "%" and i not in opens: continue
        if x.isdigit() or x in "+-/[" or y in "+-/]" or x == "·" or y.isdigit() and x == "第": continue
        w1 = i - 1 in p or i == 1 or not han(s[i - 2]); w2 = i + 1 in p or i + 1 == len(s)
        if y in TAIL and w2 and x not in FOL or x in HEAD and w1: continue                                  # 只管单字词
        r.append(i)
    def n(a, b): return len(re.findall("[\u4e00-\u9fffA-Za-z0-9%“”《》]", TOK.sub("%", s[a:b])))
    k = 0
    while k < len(r):   # 只有一个字的段并掉：带标点的并给前面，否则并给后面
        a = r[k - 1] if k else 0; b = r[k]; e = r[k + 1] if k + 1 < len(r) else len(s)
        if n(b, e) <= 1 and (s[e - 1] in FOL or e == len(s)) and s[b - 1] not in FOL: r.pop(k); k = max(0, k - 1); continue
        if n(a, b) <= 1 and s[b - 1] not in FOL: r.pop(k); continue
        k += 1
    return r
def cook(s):
    """译文 → 写进游戏的"""
    if not re.search(r"[\u4e00-\u9fff]", s): return latin(s)
    o = []
    for l in s.split("\n"):
        q = [0] + points(l) + [len(l)]; o.append(" ".join(l[a:b].replace(" ", NB) for a, b in zip(q, q[1:])).replace(f"{NB}-{NB}", f"{NB}-{NB} "))
    return "\n".join(o)
def latin(s): return s.replace(" ", NB + " ")
words()

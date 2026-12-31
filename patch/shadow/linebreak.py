"""断行。出包时按词组加标记，译文表里不存。两条路（route）：
字幕：游戏的 WordWrapUtility 会自己折行，这里先排好行和页，让它不用再折（见 game_en）。
TMP（菜单、教学、资料库、目标等）：文本框折，用 <nobr>；每个汉字后面都能断，处在 <nobr> 里的除外，所以词组最后一个字留在外面。
分词断错了：把词加进 terms.tsv（词、分量），不改译文。"""
import functools, logging, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import jieba
H = Path(__file__).resolve().parent
jieba.setLogLevel(logging.ERROR)
SKIP_TBL = {"DecoderWords", "Investigations", "_Characters"}      # 密码词；这些界面的文本框关了富文本，标签会原样显示
SKIP_CAT = {"1 名词"}
FOL = set(")]｝〕〉》」』】’”?!・、%,.:;。！？：；}…·—"); LEAD = set("([「『《【‘“—…·")
cjk = lambda c: "\u2e80" <= c <= "\u9fff" or "\u3000" <= c <= "\u303f" or "\uff00" <= c <= "\uffef"
han = lambda c: "\u4e00" <= c <= "\u9fff"
AFTER = set("的了着过地得们吗呢吧啊呀嘛啦哦哟么里上下中内外前后时间边起来去到成完掉住开给者些点儿都就才也还")   # 单字时贴前一词
AFTER -= set("都就才也还给到来去点")
BEFORE = set("不没别很太更最再又也都就才还只可能会要想该被把让给和跟与在从向对比为是有我你他她它咱这那哪每各某第一二两三四五六七八九十几多好小老大")  # 单字时贴后一词
MAXU = 7
@functools.lru_cache(1)
def load():
    for l in (H / "terms.tsv").read_text("utf8").splitlines(): w, n = l.split("\t"); jieba.add_word(w, int(n))
def units(run):
    """一段连续汉字 → 词组"""
    load(); u = []
    pend = ""
    for w in jieba.cut(run, HMM=False):
        if len(w) == 1 and w in AFTER and (u or pend):
            if pend: pend += w; u.append(pend); pend = ""
            elif len(u[-1]) < MAXU: u[-1] += w
            else: u.append(w)
        elif len(w) == 1 and w in BEFORE and len(pend) < 3: pend += w
        else:
            u.append(pend + w); pend = ""
    if pend:
        if u and len(u[-1]) + len(pend) <= MAXU: u[-1] += pend
        else: u.append(pend)
    out = []                                  # 剩下的单字并到短的一边
    for i, w in enumerate(u):
        if len(w) == 1 and out and len(out[-1]) < 5: out[-1] += w
        elif out and len(out[-1]) == 1: out[-1] += w
        else: out.append(w)
    if len(out) > 1 and len(out[-1]) <= 2 and len(out[-2]) + len(out[-1]) <= 8: w = out.pop(); out[-1] += w   # 句尾不剩一两个字
    return out
TOK = re.compile(r"<[^<>]*>|\{[^{}]*\}")
UNIT = set("号年月日岁个名次米秒分点楼层级把支辆具条磅英公里吨度倍枚发件人天小时周回合区队")   # 数字和后面的量词、单位不拆开
def nobreak(s):
    """返回每个位置「这个字后面不许断」；标签和 {变量} 不参与"""
    ban = [False] * len(s)
    for m in re.finditer(r"[\u4e00-\u9fff]+", TOK.sub(lambda m: "\0" * len(m[0]), s)):
        p = m.start()
        for w in units(m[0]):
            for i in range(p, p + len(w) - 1): ban[i] = True
            p += len(w)
        if p < len(s) and s[p] == "·": ban[p - 1] = True
    for m in re.finditer(r"([\u4e00-\u9fff]+)·([\u4e00-\u9fff]+)", s):      # 人名不在「·」处断，除非连起来太长
        if len(units(m[1])[-1]) + len(units(m[2])[0]) <= 9: ban[m.start(2) - 1] = True
    # 整段最后一小截（「…, 医生.」「…, 了.」）只有一两个字时，跟前面的词连着走
    m = re.search(r"([\u4e00-\u9fff]{2,4})([,;:.!?」]+) ([「]?[\u4e00-\u9fff]{1,2})[.!?」…]*$", s)
    if m:
        for i in range(m.start(2) - 1, m.start(3)): ban[i] = True
    return ban
def mark(s):
    if not any(han(c) for c in s) or "<nobr>" in s: return s
    return "\n".join(_mark(x) for x in s.split("\n"))
def _mark(s):
    if sum(map(han, s)) < 3: return s
    ban = nobreak(s); out = []; on = False
    for c, b in zip(s, ban):
        if b != on: out.append("<nobr>" if b else "</nobr>"); on = b
        out.append(c)
    if on: out.append("</nobr>")
    r = "".join(out); assert strip(r) == s, s
    return r
strip = lambda s: re.sub(r"</?nobr>", "", s)
# 两种文字走两条路：
#  TMP：文本框自己折 → 加 <nobr>
#  字幕：游戏的 WordWrapUtility 折（按字符数，不认标签），由 game_en 排好
TMP_CAT = {"2 界面", "3 玩法", "7 资料"}
SUB_TBL = {"AdditionalContent_CharacterViewer"}
MAXC = 13      # 每行字符上限
def route(tbl, cat, z):
    if tbl in SKIP_TBL or cat in SKIP_CAT: return None
    if tbl == "Cinematics": return "TMP"           # 过场视频的字幕不经过 WordWrapUtility
    if tbl in SUB_TBL or "-->" in z or cat not in TMP_CAT: return "字幕"
    return "TMP"
def stops(s):
    """能断的位置 → 代价，给右对齐的 right_align 用（s 是全角标点的）"""
    ban = nobreak(s); return {j + 1: 0 if s[j] in "。！？" else 1 if s[j] in "，；：" else 2 if s[j] == "、" else 4 for j in range(len(s) - 1) if can_break(s, ban, j)}
def rights():
    """右对齐的文字（right-align.tsv）单独断行，做法在 common/right_align.py。返回 函数(表, 键, 译文) → 断好的样子，不是右对齐的返回 None。库里是半角标点，断的时候先换成全角，断完换回来"""
    import right_align as A
    m = A.maker(H, lambda c: .45 if c in "，。" else wd(c), stops, "\n")
    def go(tbl, key, z):
        if not m.rules.find(tbl, "", key) or not any(map(han, z)): return None
        x = re.sub(r"[.,](?= |$)", lambda k: {".": "。", ",": "，"}[k[0]], " ".join(z.split())); x = re.sub(r"(?<=[。，]) ", "", x)
        y = m(tbl, "", key, x); y = "\n".join(re.sub("[。，]", lambda k: {"。": ". ", "，": ", "}[k[0]], l).strip() for l in y.split("\n"))
        q = lambda t: re.sub(r"[\s.,]", "", t); assert q(y) == q(z), (z, y); return mark(y)
    go.end = m.end; return go
def can_break(s, ban, j):
    nx = s[j + 1] if j + 1 < len(s) else ""
    return bool(nx) and not ban[j] and (s[j] == " " or (cjk(s[j]) and s[j] not in LEAD and nx not in FOL - {"·"} and nx != " ") or (not cjk(s[j]) and cjk(nx) and nx not in FOL and s[j] not in LEAD and s[j] not in '"\''))
def game(z): return "\n".join(_game(l) for l in z.split("\n"))
def _game(s):
    if len(s) <= MAXC or not any(map(han, s)) or "-->" in s: return s      # 不超上限的行游戏原样显示，不能有分隔空格
    ban = nobreak(s); out = []; cur = ""
    for i in range(len(s) - 1):   # 只管字幕；菜单走 <nobr>，不能把数字拆开加标记
        if s[i].isdigit() and s[i+1] in UNIT: ban[i] = True
    for j, c in enumerate(s):
        cur += "\u00a0" if c == " " else c
        if can_break(s, ban, j): out.append(cur); cur = ""
    if cur: out.append(cur)
    r = " ".join(out); assert r.replace(" ", "").replace("\u00a0", " ") == s, s
    return r
def game_lines(r, M=None):
    """照 WordWrapUtility.TryWrap / BreakLines 的办法把一段排成几行"""
    M = M or MAXC
    if len(r) <= M: return [r]
    w = [x for t in r.split(" ") if t for x in ([t] if len(t) <= M else list(t))]
    n = len(w); INF = 2 ** 31 - 1; cost = [0] + [INF] * n; prev = [-1] * (n + 1)
    for i in range(n):
        ln = 0
        for j in range(i, n):
            ln += len(w[j])
            if ln > M: break
            est = 0
            for k in range(j + 1, n):
                if est + len(w[k]) > M: break
                est += len(w[k])
            p = (M - ln) ** 2 + (500 if est > 0 and j < n - 1 and M - ln > M // 2 else 0)
            if cost[i] + p < cost[j + 1]: cost[j + 1] = cost[i] + p; prev[j + 1] = i
    L = []; e = n
    while e > 0: L.insert(0, "".join(w[max(prev[e], 0):e])); e = max(prev[e], 0)
    return L
# ---- 英文槽 ----
# 英文时 WordWrapUtility 先按 <br>、\\n 切段，再按空格切词；一段不超过 EN_MAX 个字符就原样显示，每段是一页。所以行和页由我们排好：
# 页之间放 \\n；一页里两行之间放大写的 <BR>：切段只认小写的，TextMeshPro 大小写都认。13 + 4 + 13 = 30，正好不超
EN_MAX = 30; EN_BR = "<BR>"
EN_SEP = r"(<br/>|<br>|<br />|\r\n|\n|\r)"      # 游戏认的切段记号，切开就翻页
def game_en(z): return "".join(x if i % 2 else _game_en(x) if x.strip() else x for i, x in enumerate(re.split(EN_SEP, z)))
bare = lambda t: re.sub(EN_SEP + r"|<BR>|[\u00a0 ]", "", t)
def _game_en(s):
    if not any(map(han, s)) or "-->" in s: return s
    L = [s.replace(" ", "\u00a0")] if len(s) <= MAXC else game_lines(_game(s))
    L = [x.strip("\u00a0 ") for x in L]; r = "\n".join(EN_BR.join(L[i:i + 2]) for i in range(0, len(L), 2)); assert bare(r) == bare(s), (s, r); return r      # 行尾空格去掉，居中才准
def pages_en(r):
    """照游戏英文时的算法算出每页显示什么（反汇编 TryWrap / BreakLines / SplitLongWords 核过）"""
    seg = [x for x in re.split(EN_SEP, r)[::2] if x]
    if len(seg) == 1 and len(r) <= EN_MAX: return [r]
    P = []
    for x in seg:
        w = [y for t in x.split(" ") if t for y in ([t] if len(t) <= EN_MAX else [t[i:i + EN_MAX] for i in range(0, len(t), EN_MAX)])]; L = []; cur = ""
        for t in w:
            if cur and len(cur) + 1 + len(t) > EN_MAX: L.append(cur); cur = t
            else: cur = cur + " " + t if cur else t
        L.append(cur); P += [EN_BR.join(L[i:i + 2]) for i in range(0, len(L), 2)]
    return P
def export_en(tbl, cat, z):
    r = route(tbl, cat, z); return mark(z) if r == "TMP" else game_en(z) if r == "字幕" else z
wd = lambda c: 1.0 if cjk(c) else .2 if c in " ,.!?:;'" else .45

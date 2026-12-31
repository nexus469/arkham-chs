"""字幕断行，之城、起源、骑士、疯人院共用。译文里不存换行，出包时按词组断：行数取最少，各行尽量匀，优先断在标点后。
字幕框在 BmGame.upk 的 FrontMostLayer：宽 512、18 号字、居中、行数不限，每边留 2 像素。游戏会在字幕前加「角色名: 」，所以第一行要给名字留位置。
分词断错了：把词加进这一作的 break-words.txt（一行一个，当整体不拆），不改译文。"""
import functools, logging, math, re
import jieba
from env import PATCH, words
jieba.setLogLevel(logging.ERROR); EM = 20480; BOX = (512 - 4) / 18; MIX = []; STAR = False
FOL = set("，。、；：？！…—）》」』”’％·,.;:!?)]%～"); LEAD = set("（《「『“‘([")
han = lambda c: "\u4e00" <= c <= "\u9fff"
def setup(game_dir, mix=False, star=False, extra=()):
    """装上整词表。mix = 中英混写的整词（AR训练程序）里面也不断；star = 起源的 *强调* 和“代号10”不拆"""
    global STAR
    for w in words(PATCH / "common/glossary-words.txt"): jieba.add_word(w, 100000)
    B = words(game_dir / "break-words.txt") if game_dir else []
    for w in B: jieba.add_word(w, 1000000)
    for w in extra: jieba.add_word(w, 100000)
    STAR = star
    if mix: MIX.extend(w for w in B if re.search("[A-Za-z]", w))
AFTER = set("的了着过地得们吗呢吧啊呀嘛啦哦哟么里上下中内外前后时间边起来去到成完掉住开给者些点儿都就才也还")   # 单字时贴前一词
AFTER -= set("都就才也还给到来去点")
BEFORE = set("不没别很太更最再又也都就才还只可能会要想该被把让给和跟与在从向对比为是有我你他她它咱这那哪每各某第一二两三四五六七八九十几多好小老大")  # 单字时贴后一词
BEFORE |= set("另全均正刚便则且若如因由将已曾仍却而但于以所并并非至")
MAXU = 7
@functools.lru_cache(None)
def units(run):
    """一段连续汉字 → 词组"""
    u = []; pend = ""
    for w in jieba.cut(run, HMM=False):
        if len(w) == 1 and w in AFTER and (u or pend):
            if pend: pend += w; u.append(pend); pend = ""
            elif len(u[-1]) < MAXU: u[-1] += w
            else: u.append(w)
        elif len(w) == 1 and w in BEFORE and len(pend) < 3: pend += w
        else: u.append(pend + w); pend = ""
    if pend:
        if u and len(u[-1]) + len(pend) <= MAXU: u[-1] += pend
        else: u.append(pend)
    out = []   # 剩下的单字并到短的一边
    for w in u:
        if len(w) == 1 and out and len(out[-1]) < 5: out[-1] += w
        elif out and len(out[-1]) == 1: out[-1] += w
        else: out.append(w)
    if len(out) > 1 and len(out[-1]) <= 2 and len(out[-2]) + len(out[-1]) <= 8: w = out.pop(); out[-1] += w   # 句尾不剩一两个字
    return out
UNIT = set("号年月日岁个名次米秒分点楼层级把支辆具条磅英公里吨度倍枚发件人天小时周回合区队")   # 数字和后面的量词、单位不拆开
def stops(s):
    """能断的位置 → 代价：句末 0，逗号 1，词组之间 4；别处不断"""
    P = {}
    for m in re.finditer(r"[\u4e00-\u9fff]+", s):
        p = m.start()
        for w in units(m[0])[:-1]: p += len(w); P[p] = 4
    for i in range(1, len(s)):
        a, b = s[i-1], s[i]
        if b in FOL or a in LEAD or STAR and (b in "*/" or b.isdigit() and s[max(0, i-2):i] == "代号"): P.pop(i, None); continue
        if a in "。！？…—" or (a in "”』」" and i > 1 and s[i-2] in "。！？…"): P[i] = 0 if a != "—" else 1
        elif a in "，；：、": P[i] = 1 if a != "、" else 2
        elif (a in FOL and a != "·") or b in LEAD: P[i] = 2
        elif a == " " and b != " ": P[i] = 3
        elif a.isdigit() and b in UNIT: P.pop(i, None); continue
        elif han(a) != han(b) and "·" not in (a, b): P[i] = 5
        if i in P and b in "的了着过地得们吗呢吧啊呀嘛啦" and a in FOL | set("”》」』"): P[i] = 9
        if i in P and P[i] == 4 and (b in "的了着们吗呢吧" or a in BEFORE): P[i] = 7
    for w in MIX:
        for m in re.finditer(re.escape(w), s):
            for p in range(m.start() + 1, m.end()): P.pop(p, None)
    return P
def lay(s, F, box=None, pre=0.0):
    """按词组断行，返回带换行符的句子，放不下返回 None。F = 字 → 宽（一个字宽 = EM）；box = 一行几个字宽；第一行扣掉角色名的宽度 pre"""
    box = box or BOX
    if "|" in s: return "|".join(lay(x, F, box, pre) for x in s.split("|"))  # 原版台词里的「|」是分页，每页单独断
    if "\n" in s: a, *b = s.split("\n"); return "\n".join([lay(a, F, box, pre)] + [lay(x, F, box) for x in b])
    W = [F.get(ord(c), F[0x53E3]) / EM for c in s]; X = [0]
    for w in W: X.append(X[-1] + w)
    if X[-1] + pre <= box: return s
    P = stops(s); C = [0] + sorted(P) + [len(s)]; n = len(C); width = lambda a, b: X[b] - X[a] - (W[b-1] if s[b-1] == " " else 0)
    for k in range(math.ceil((X[-1] + pre) / box), len(s) + 1):
        avg = (X[-1] + pre) / k; D = [{0: (0.0, None)}] + [{} for _ in range(k)]
        for r in range(1, k + 1):
            for j in range(1, n):
                best = None
                for i, (c0, _) in D[r-1].items():
                    if i >= j: continue
                    w = width(C[i], C[j]) + (pre if r == 1 else 0)
                    if w > box: continue
                    c = c0 + ((w - avg) / 3) ** 2 + (P.get(C[j], 0) * 1.2 if j < n - 1 else 0)
                    if best is None or c < best[0]: best = (c, i)
                if best and (j < n - 1 or r == k): D[r][j] = best
        if n - 1 in D[k]:
            cut = []; j = n - 1
            for r in range(k, 0, -1): j = D[r][j][1]; cut.append(C[j])
            cut = sorted(cut)[1:]; return "\n".join(s[a:b].strip(" ") for a, b in zip([0] + cut, cut + [len(s)]))
    return None

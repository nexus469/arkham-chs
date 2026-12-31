"""生成网站 → site/out/。只读仓库里的 TSV。games.tsv 里 status 填了 ready 的作品才做；use(作品) 切换当前作品。没有的页面显示成灰字，不给链接。
build.py    用浏览器打开 site/out/index.html"""
import itertools, urllib.parse, fnmatch, html, json, os, re, shutil, sys
from collections import OrderedDict, Counter
from pathlib import Path
import people
from people import ROOT, rd
OUT = ROOT / "site/out"; GAMES = rd(ROOT / "games.tsv"); RELEASE = [g["id"] for g in GAMES]; GAMES.sort(key=lambda g: "asylum city knight origins blackgate vr shadow".split().index(g["id"]))  # 全站的作品先后（用户定：三部曲在前）；RELEASE 是发售先后
GN = {g["id"]: g["zh"] for g in GAMES}; READY = [g["id"] for g in GAMES if g["status"]]; N = people.names()
M = "main-game/"; _c = {}; DATA = {}
KNIGHT_PLACE = {"archives/riddles": "riddles", "archives/showcase": "showcase", "archives/gotham-stories": "stories/index", "archives/audio-tapes": "tapes", "archives/characters": "", "gameplay/ar-challenges": "challenges/index"}
PLACES_OF = {"knight": KNIGHT_PLACE, "asylum": {"archives/riddles": "riddles", "archives/interview-tapes": "tapes", "archives/spirit-of-arkham": "chronicle", "archives/characters": ""},
    "city": {"archives/riddles": "riddles", "archives/interview-tapes": "tapes", "archives/arkham-city-stories": "stories/index", "archives/characters": ""},
    "origins": {"archives/case-files": "cases", "archives/audio-files": "tapes", "archives/intelligence": "intelligence", "archives/characters": ""},
    "blackgate": {"archives/case-files": "cases", "archives/catwoman-notes": "notes"},
    "shadow": {"archives/investigations": "cases", "archives/patient-tapes": "tapes", "archives/echoes": "echoes", "archives/pinkney-log": "pinkney-log", "archives/character-quotes": "quotes", "archives/characters": ""},
    "vr": {"archives/riddles": "riddles", "archives/case-files": "cases", "archives/characters": ""}}  # 有专门页面的文件 → 页面；空的是人物页
MERGE = {"knight", "city", "origins"}  # 这些作品的 DLC：只有剧情、闲谈、战斗语音、案件档案单独成页，其余和不到 30 句的并进总览；一个 DLC 只剩一页、又不到 200 句时也并进去
def merged(g, C):
    """并进 DLC 总览页的文件 → 总览页地址"""
    X = [x["file"] for x in C if g in MERGE and x["file"].startswith("dlc/")]; tiny = {x["file"] for x in C if int(x["lines"]) < 30}; big = [f for f in X if (f.split("/")[2] in ("story", "ambient", "combat") or f.endswith("case-files.tsv")) and f not in tiny]; n = Counter(part_of(f) for f in big); short_ = {x["file"] for x in C if int(x["lines"]) < 200}
    return {f: f"{g}/{part_of(f)}/index.html" for f in X if f not in big or n[part_of(f)] == 1 and f in short_} | {x["file"]: f"{g}/multiplayer/index.html" for x in C if g in MERGE and x["file"].startswith("multiplayer/") and int(x["lines"]) < 100 and not x["file"].endswith("archives/characters.tsv")}  # 联机版：不到 100 条的并进去
def part_of(f): p = f.split("/"); return "/".join(p[:2]) if p[0] == "dlc" else p[0]
SYSPAGE = {"asylum", "city", "origins", "knight"}  # 这几作的菜单类文件（main-game/menus/）合成一页
# 只有几句的小页并进同类：作品 → {合页地址: (页名, [文件…])}，按这里的先后排
JOIN = {"asylum": {"combat/scarecrow-and-zsasz": ("稻草人与萨斯的语音", ["scarecrow", "zsasz"]), "gameplay/hints": ("操作提示和教学", ["hints", "gadgets", "upgrades"])},
    "city": {"side-missions/others": ("其他支线", ["azrael", "tyger-cameras", "killer-croc"]), "ambient/streets-7": ("街头闲谈：十号协议期间与君主剧院前后", ["streets-7", "streets-8"]), "ambient/broadcasts": ("反派广播与电台监听", ["broadcasts", "radio-scanner"]), "gameplay/hints": ("操作提示和教学", ["hints", "gadgets", "upgrades"]), "gameplay/objectives": ("任务目标", ["objectives", "side-objectives"])},
    "knight": {"side-missions/mission-updates": ("任务进展通报与骑士陨落协议", ["mission-updates", "knightfall-protocol"]), "combat/others": ("其他战斗语音", ["vehicle-chases", "ar-training"]), "gameplay/hints": ("操作提示和教学", ["hints", "gadgets", "batmobile", "upgrades"]), "gameplay/objectives": ("任务目标", ["objectives", "side-objectives"])},
    "origins": {"combat/others": ("其他战斗语音", ["deadshot-thugs", "batman", "surrender"]), "gameplay/hints": ("操作提示和教学", ["hints", "gadgets", "upgrades"]), "gameplay/objectives": ("任务目标", ["objectives", "side-objectives"]),
        "multiplayer/gameplay/hints": ("操作提示和教学", ["hints", "gadgets"]), "multiplayer/menus/menus": ("菜单、按键与账号", ["menus", "controls", "online-account"])},
    "shadow": {"ambient/radio-and-films": ("片头电台、过场字幕与展览解说", ["radio-and-films", "museum"]), "gameplay/tips": ("教学和失败提示", ["tutorials", "tips", "skills"]), "menus/menus": ("菜单与界面文字", ["menus", "gameplay/prompts-ui", "gameplay/scorecard"])},
    "blackgate": {"gameplay/hints": ("操作提示和教学", ["hints", "gadgets"]), "menus/menus": ("菜单、地图与任务目标", ["gameplay/objectives", "gameplay/map", "menus"])},
    "vr": {"menus/menus": ("菜单与界面文字", ["menus", "gameplay/batcave", "gameplay/crime-scene"])}}
def joins(g):
    """合页地址（不带作品和 .html）→ (页名, [文件…])；文件写成 gameplay/x 的在别的类里"""
    D = {}
    for u, (t, L) in JOIN.get(g, {}).items(): r = "multiplayer/" if u.startswith("multiplayer/") else M; q = u.removeprefix(r); D[r + q] = (t, [f"{r}{x if '/' in x else q.split('/')[0] + '/' + x}.tsv" for x in L])
    return D
SYSMORE = {"asylum": ["challenges"], "city": ["challenges"], "origins": ["challenges"]}  # 说明已在“资料 › 挑战”，剩下的界面字并进菜单页
def join_titles(g, C):
    """目录里只留合页的第一行，标题换成合页的名字；own 是原来的标题"""
    D = {x["file"]: x for x in C}
    for u, (t, L) in joins(g).items(): D[L[0]].update(own=D[L[0]]["title"], title=t, sum=sum(int(D[f]["lines"]) for f in L)); [D[f].update(own=D[f]["title"], hide=1) for f in L[1:]]
    C.sort(key=lambda x: (x["file"].startswith(M) and bool(re.match("其他|任务进展", x["title"])) and "sum" in x) and 1)  # “其他……”排到那一栏最后
    if g == "blackgate": D[M + "ambient/catwoman-chatter.tsv"]["hide"] = 1  # 并进“猫女的台词与字条”
def load(g):
    gp = ROOT / "games" / g; c = rd(gp / "contents.tsv"); pp, oth = people.load(g); th = gp / "player-thoughts.txt"
    join_titles(g, c)
    DATA[g] = dict(G=g, GP=gp, C=c, TITLE={x["file"]: x for x in c}, P=pp, OTHER=oth, BYSP={s: k for k, v in pp.items() for s in v["speakers"]}, THINK=set(th.read_text("utf8").split()) if th.exists() else set(), KINDS=dict(l.split("\t") for l in kf.read_text("utf8").splitlines()) if (kf := th.with_name("scene-kinds.tsv")).exists() else {}, HEADS=dict(l.split("\t") for l in hf.read_text("utf8").splitlines()) if (hf := th.with_name("scene-headings.tsv")).exists() else {}, PLACE={f"{M}{k}.tsv": f"{g}/{v}.html" if v else f"{g}/people.html" for k, v in PLACES_OF[g].items()} | {x["file"]: f"{g}/people.html" for x in c if x["file"].endswith("archives/characters.tsv")} | merged(g, c) | {x["file"]: f"{g}/menus.html" for x in c if g in SYSPAGE and x["file"].startswith(M + "menus/")} | {f"{M}gameplay/{k}.tsv": f"{g}/menus.html" for k in SYSMORE.get(g, ())} | {x["file"]: f"{g}/people.html" for x in c if x["file"] == M + "archives/names.tsv"} | {x["file"]: "library/skins.html" for x in c if x["file"] == M + "gameplay/skins.tsv"} | {f: f"{g}/{u}.html" for u, (_, L) in joins(g).items() for f in L} | ({M + "ambient/catwoman-chatter.tsv": "blackgate/notes.html"} if g == "blackgate" else {}), B=[("index.html", "首页"), (f"{g}/index.html", GN[g])])
def use(g): globals().update(DATA[g])
PLAY = "objectives side-objectives gadgets batmobile vehicles upgrades skills challenges ar-challenges riddler-challenges riddler-grid detective-mode crime-scene collectibles shop map signs batcave batcomputer hints tutorials loading-tips tips dialogue-choices calibration devices decoder-words scorecard achievements concept-art showcase names prompts-ui menus controls launcher online-account saves-and-errors".split()  # “玩法和界面”的先后：有内容的在前，按钮文字垫底
def arrange(g):
    """支线：反派的在前，照人物分组的先后，全城活动在后；玩法和界面照 PLAY。DLC 里也一样"""
    C, P = DATA[g]["C"], DATA[g]["P"]; K = [k for l in (ROOT / "shared/people/groups.txt").read_text("utf8").splitlines() if l and l[0] != "#" and not l.startswith(("群众", "设备")) for k in l.split(" = ")[1].split()]
    own = {"penguin-arms": "penguin", "riddler-informants": "riddler", "enigma": "riddler", "nora-fries": "mr-freeze", "joker-puppets": "joker"}; ok = [k for k in K if k not in ("batman", "alfred", "lucius-fox", "gordon", "barbara-gordon", "robin", "nightwing", "aaron-cash", "vicki-vale", "jack-ryder", "catwoman")]
    def side(x):
        s_ = Path(x["file"]).stem; k = own.get(s_) or (s_ if s_ in ok else next((k for k in ok if k in P and s_ in P[k]["files"]), None)); return 900 if x["title"].startswith(("其他", "任务进展")) else ok.index(k) if k else 800
    play = lambda x: PLAY.index(s_) if (s_ := Path(x["file"]).stem) in PLAY else 500
    for pick, key in ((lambda x: "/side-missions/" in x["file"], side), (lambda x: re.search(r"/(gameplay|menus)/|/archives/(names|concept-art|collectibles|showcase)\.", x["file"]), play)):
        for part in dict.fromkeys(part_of(x["file"]) for x in C): I = [n for n, x in enumerate(C) if part_of(x["file"]) == part and pick(x)]; [C.__setitem__(n, x) for n, x in zip(I, sorted((C[n] for n in I), key=key))]
[load(g) for g in READY]; [arrange(g) for g in READY]; use("knight")
def T(f):
    if (G, f) not in _c: _c[G, f] = rd(GP / f)
    return _c[G, f]
def every(): 
    """每一作的每个文件：切到那一作，给出目录行"""
    for g in READY:
        use(g)
        for c in DATA[g]["C"]: yield g, c
def tail(r): return r["id"].split("/")[-1]
RARE = dict(zip("咔咧嗒嘞噩坩埚妞崛忏悖戟暹湮珀琪癫笞羁芙蚺蝙蝠螂蟑蟒衲谕遢邋铠镖阱飙鲨鳄鹫", "卡裂搭勒恶甘锅纽决颤背己先烟破其颠吃机福然编福郎张莽纳玉塌拉凯标井标沙恶就"))
def py(z):
    """按拼音排序用的键：国标一级字的编码就是拼音先后，不在里头的常用字换成同音字；开头的引号、方括号不算"""
    return "".join(RARE.get(c, c) for c in re.sub(r"^[“《「\[（(]+", "", z)).lower().encode("gb18030", "replace")
JOBS = OrderedDict()  # 地址 → 生成它的函数；链接只给登记过的页
LOC, DONE = {}, set()  # 每一行在哪页哪个锚点（搜索用）；哪些行已经放上网页
done = lambda r: DONE.add((G, r["id"])); isdone = lambda r: (G, r["id"]) in DONE
def put(r, cur, a=""):
    done(r); LOC.setdefault((G, r["id"]), (cur, a))
PAD = dict(A="A 键", B="B 键", X="X 键", Y="Y 键", LB="LB", RB="RB", LT="LT", RT="RT", START="开始键", BACK="返回键", LEFTSTICK="左摇杆", RIGHTSTICK="右摇杆", LEFTSTICK_CLICK="按下左摇杆", RIGHTSTICK_CLICK="按下右摇杆", DPADU="方向键上", DPADD="方向键下", DPADL="方向键左", DPADR="方向键右", R1="RB", R2="RT", L1="LB", L2="LT")
def key(m):
    k = m[1]
    if k in ("UI_TITLE", "CO"): return ""
    if k in ("LabelHold", "LabelTap", "LabelRelease"): t = {"LabelHold": "按住", "LabelTap": "轻按", "LabelRelease": "松开"}[k]
    elif k.startswith("PAD_"): t = PAD[k[4:]]
    elif k.startswith("pUI_"): t = PAD.get(k[4:], "按键")
    elif k == "PC_LMB": t = "鼠标左键"
    elif k in ("Network", "Id", "Nickname"): t = {"Network": "网络名", "Id": "账号名", "Nickname": "昵称"}[k]
    else: t = "按键"
    return f'<span class="key">{t}</span>'
SPR = {"R_Trigger": "右扳机", "L_Trigger": "左扳机", "R_Grip": "右握把", "L_Grip": "左握把", "R_Stick": "右摇杆", "L_Stick": "左摇杆", "R_Stick_Up": "右摇杆上推", "L_Stick_Up": "左摇杆上推", "R_Stick_Press": "按下右摇杆", "Start": "菜单键"}
CODE = {"CASE_NAME": "案件名", "CLUE_NAME": "线索名", "CLUES_FOUND": "已找到几条", "MAX_CLUES": "共几条", "HINTOVERRIDE": "提示"}
def code(m):
    """黑门的占位符：颜色去掉，变量写明是什么，其余是按键图标"""
    return "" if m[1] in ("WHITE", "GREEN", "RED", "DARKGRAY", "BETACOLOR") else f"〔{CODE[m[1]]}〕" if m[1] in CODE else '<span class="key">按键</span>'
def tx(s):
    """译文、原文 → 网页：换行、按键图标、颜色标记"""
    s = html.escape(re.sub(r'^""(.*)""$', r'"\1"', s.strip(), flags=re.S), quote=False); s = re.sub(r"&lt;/?(?:FONT|I|B)\b.*?&gt;", "", s, flags=re.I).replace("&amp;#", "&#"); s = re.sub(r"\{([^{}]*)\}", key, s)
    if G == "shadow": s = re.sub(r"&lt;/?(?:color|size|nobr|sprite=)[^&]*&gt;", "", re.sub(r"&lt;br ?/?&gt;", " ", re.sub(r"&lt;sprite [^&]*?name=\"?(\w+)\"?&gt;", lambda m: f'<span class="key">{SPR.get(m[1], m[1] + " 键")}</span>', s)))
    if G == "blackgate": s = re.sub(r"%([A-Z_0-9]+)%", code, s).replace("%%", "%")
    s = re.sub(r"^/[A-Z]/ ?", '<span class="key">按键</span>', s)
    return re.sub(r"(?:\s*\\n\s*)+", "<br>", s).strip()
def ttl(s):
    """全大写的英文标题 → 首字母大写"""
    if s != s.upper(): return s
    small = {"OF", "THE", "AND", "TO", "A", "AN", "IN", "ON", "AT", "FOR", "FROM", "WITH"}; keep = {"AR", "TV", "GCPD", "ACE", "MK", "II", "III", "IV", "TT", "HQ", "DLC", "EMP", "UI"}
    w = lambda m: m[0] if m[0] in keep else m[0].lower() if m[0] in small and m.start() else m[0][0] + m[0][1:].lower()
    return re.sub(r"[A-ZÀ-Þ]+(?:['’][A-Z]+)?", w, s)
ALIAS = {}  # 合成一页的人物：原来的页名 → 合页#代号，register() 里填
def link(cur, to, t, cls=""):
    to = ALIAS.get(to, to)
    if to.split("#")[0] not in JOBS: return f'<span class="soon">{t}</span>'
    return f'<a{f" class={cls}" if cls else ""} href="{os.path.relpath(to, os.path.dirname(cur) or ".")}">{t}</a>'
def rel(cur, to): return os.path.relpath(to, os.path.dirname(cur) or ".")
SHORTNAME = {"戈登": "gordon", "阿尔弗雷德": "alfred", "卢修斯": "lucius-fox", "芭芭拉": "barbara-gordon", "哈莉": "harley-quinn", "斯特兰奇": "hugo-strange", "夏普": "quincy-sharp", "塔利亚": "talia-al-ghul", "丹特": "two-face", "拉斯": "ras-al-ghul", "萨斯": "victor-zsasz", "凯什": "aaron-cash", "布鲁斯": "batman", "尼格玛": "riddler", "诺拉": "nora-fries", "维琪": "vicki-vale", "法尔科内": "carmine-falcone"}  # 介绍文字里常用的简称；“科波特”多半指祖先亨利或庄园，不收
NOTNAME = {"典狱长", "广播", "罗马人", "大嘴巴", "镰刀", "消防队长", "马罗尼", "疤脸", "猪面", "阿卡姆骑士", "阿卡姆之魂", "警用电台", "疯人院广播", "疯人院宣传片", "英格玛"}  # 会误标的，不自动加链接
def PROSE():
    """能在成段文字里自动加链接的人名 → 代号"""
    if "prose" not in _c: _c["prose"] = {x: k for k, v in N.items() if v["cat"] == "有名有姓" for x in [v["zh"], *v["alias"].split("、")] if len(x) > 1 and x not in NOTNAME} | SHORTNAME
    return _c["prose"]
def names_in(cur, x, seen=None):
    """一段文字里每个人第一次提到时加链接；书名号里的、已有链接的、本页自己的不加"""
    D = PROSE(); seen = set() if seen is None else seen
    if "nre" not in _c: _c["nre"] = re.compile(r"《[^》]*》|<a\b.*?</a>|<[^>]+>|(?<!·)(" + "|".join(map(re.escape, sorted(D, key=len, reverse=True))) + r")(?!·|[一-鿿]?帮|家族)")
    def one(m):
        k = m[1] and D[m[1]]; u = k and ALIAS.get(f"people/{k}.html", f"people/{k}.html")
        if not k or k in seen or u.split("#")[0] == cur or cur.startswith(f"people/{k}/"): return m[0]
        seen.add(k); return f'<a class="t" href="{rel(cur, u)}">{m[0]}</a>'
    return _c["nre"].sub(one, x)
WROTE = set()
LIB = OrderedDict(places=("地点", "各作去过和提到的岛屿、街区、建筑和房间，按作品和层级排列。", r"\w+/main-game/gameplay/map\.html"), organizations=("组织", "警方、企业、媒体、帮派与秘密组织，按作品排列。", r"(?!)"), gear=("武器装备", "蝙蝠侠、其他角色与敌人的装备和载具，按作品排列。", r"\w+/main-game/gameplay/hints\.html|shadow/main-game/gameplay/tips\.html|origins/multiplayer/gameplay/(items|hints)\.html"), moves=("招式与升级", "格斗、潜行、移动等招式与升级的效果，按作品排列。", r"(asylum|city|knight|origins)/main-game/gameplay/hints\.html|shadow/main-game/gameplay/tips\.html"), skins=("战衣与皮肤", "蝙蝠侠等人的各套战衣与蝙蝠车外观，按作品排列。", r"knight/showcase\.html|origins/multiplayer/gameplay/items\.html"), riddles=("谜语", "谜语人在各处留下的谜语，点击可查看谜底。", r"\w+/riddles\.html"), cases=("案件", "犯罪现场与侦探案件的案情、证物和真相，按作品分类。", r"\w+/cases\.html|origins/dlc/cold-cold-heart/archives/case-files\.html"), challenges=("挑战", "格斗、潜行、竞速等挑战地图，以及战役、目标与调整项，按作品分类。", r"(asylum|city|origins)/menus\.html|\w+/challenges/index\.html"), defeats=("失败画面台词", "蝙蝠侠落败后，反派与盟友说的话，按作品和人物排列。", r"\w+/main-game/combat/death-screens\.html|shadow/main-game/ambient/game-over\.html"), tapes=("录音", "访谈录音、录音带与电话留言，按作品排列。", r"\w+/tapes\.html"), stories=("故事", "解锁后可阅读的短篇、地点介绍、编年史与日志。", r"\w+/stories/index\.html"), glossary=("译名表", "全系列名词的中英对照，可按类别和作品筛选，也可检索旧译名。", r"(?!)"))  # 资料：页名 → 名字、说明、哪些作品页要链过来
REPO = "https://github.com/nexus469/arkham-chs"
GH = f'<a class="gh" href="{REPO}" target="_blank" rel="noopener" title="GitHub" aria-label="GitHub"><svg viewBox="0 0 16 16" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27s1.36.09 2 .27c1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.01 8.01 0 0 0 16 8c0-4.42-3.58-8-8-8z"/></svg></a>'
def foot(cur): return f'<footer class="ft">非官方、非营利的玩家站点。{"" if cur == "credits.html" else link(cur, "credits.html", "版权与来源") + " · "}<a href="{REPO}" target="_blank" rel="noopener">GitHub</a> · <a href="{REPO}/issues" target="_blank" rel="noopener">反馈错误</a></footer>'
def page(cur, title, body, crumb=()):
    body = re.sub(r'<div class="(?:two|intro)">.*?</div>', lambda m: names_in(cur, m[0]) if m[0].startswith('<div class="intro"') else (lambda once: re.sub(r"<p>.*?</p>", lambda p: names_in(cur, p[0], once), m[0], flags=re.S))(set()), body, flags=re.S)
    new = cur not in ("index.html", "search.html"); at = "people/index.html" if cur.startswith("people/") else "library/index.html" if cur.startswith("library/") else "index.html" if cur != "search.html" else ""
    nav = "".join(link(cur, u, t, "on" if u == at else "") for u, t in (("index.html", "作品"), ("people/index.html", "人物"), ("library/index.html", "资料")))
    if (w := [x for x in LIB if re.fullmatch(LIB[x][2], cur) and cur[:8] != "library/"]): body = body.replace("</p>", "".join(f'　{link(cur, f"library/{x}.html", f"查看全系列的{LIB[x][0]} ›")}' for x in w) + "</p>", 1)
    cr = f'<div class="crumb">{" › ".join(link(cur, u, t) if u else t for u, t in crumb)}</div>' if crumb else ""
    css = os.path.relpath("style.css", os.path.dirname(cur) or "."); g = cur.split("/")[0]; g = g if g in CREDIT else "series"  # 整页后面的大图
    h = f'<!DOCTYPE html>\n<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(title)} - 蝙蝠侠阿卡姆中文Wiki</title><link rel="stylesheet" href="{css}"></head><body class="{"wide " if new else ""}bg g-{g}">\n<header class="top"><div><b>{link(cur, "index.html", "蝙蝠侠阿卡姆中文Wiki")}</b><nav>{nav}</nav><form action="{rel(cur, "search.html")}"><input name="q" type="search" placeholder="搜索中文或英文" aria-label="搜索"></form>{GH}</div></header>\n'
    if new:
        import tree; body, toc = tree.toc(body)
        h += f'<div class="wrap three">{tree.nav(cur)}{toc}<main id="top">{cr}{body}{foot(cur)}</main></div>\n<script src="{rel(cur, "nav.js")}"></script>\n</body></html>\n'
    else: h += f'<div class="wrap one"><main>{cr}{body}{foot(cur)}</main></div>\n</body></html>\n'
    assert cur in JOBS and cur not in WROTE, cur; save(cur, h)
def save(cur, h):
    WROTE.add(cur); q = OUT / cur; b = h.encode("utf8")  # 没变的不重写，D 盘小文件写得慢
    if q.exists() and q.stat().st_size == len(b) and q.read_bytes() == b: return
    q.parent.mkdir(parents=True, exist_ok=True); q.write_bytes(b)
def aid(i): return re.sub(r"[^\w-]", "-", i)
def lines(cur, R, back=None, mark=None, pre="", turns=False):
    """对白：同场景连着排，换场景空一截；同一个人连说只写一次名字"""
    o, sc, who, had = [], None, None, {}
    for r in R:
        k = (r.get("real", r["scene"]), r["speaker"], r["zh"], r["en"])  # 同一场景里一模一样的只列一次（几个编号共用一句）
        if k in had: back or put(r, cur, had[k]); continue
        had[k] = aid(r["id"])
        if r["scene"] != sc:
            if sc is not None: o.append("</div>")
            o.append('<div class="sc">'); sc, who = r["scene"], None
        w = r["speaker"]; k = BYSP.get(w); n = "" if w == who and not turns else (link(cur, f"people/{k}.html", w) if k and not cur.startswith("people/") else html.escape(w)); who = w; a = aid(r["id"])
        if not back: put(r, cur, a)
        z = tx(r["zh"]); z = mark(z, r) if mark else z
        o.append(f'<div class="ln" id="{pre}{a}"><div class="who">{n}</div><div>{z}<span class="en">{tx(r["en"])}</span></div><a class="pl" href="{back(r) if back else "#" + a}" title="这一句的链接">#</a></div>')
    return '<div class="dl">' + "\n".join(o) + "</div></div>"
def pairs(R):
    seen, o = set(), []
    for r in R:
        done(r)
        if r["zh"] in seen or "ENTER BUG" in r["en"]: continue
        seen.add(r["zh"]); o.append(f'<li>{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></li>')
    return "".join(o)
pname = lambda s: re.sub("^DLC ", "", s)
def cat(c): return [x for x in C if x["file"].startswith("main-game/" + c + "/") and not x.get("hide")]
def url(f): return PLACE.get(f) or f"{G}/{f[:-4]}.html"
def short(t): m = re.match(r"(第\d+章|序章) (.*)", t); return f"{m[1]}　{m[2]}" if m else t
# 有两种结局的页：每种结局单独一段（场景顺序.txt 里记 ① ②）
ENDINGS = {"knight/dlc/season-of-infamy/story/ras-al-ghul.html": [("结局一：让拉斯复原", "将拉撒路之源交给忠诚派，拉斯复活。"), ("结局二：不救拉斯", "摧毁维持其生命的机器，联盟由妮莎接管。")]}
def talk(cur, R):
    """正文在前；提醒、全城广播、没标步骤的通话各收成一段放后面（都按游戏自己的场景名和类型分，不猜）"""
    D = OrderedDict((k, []) for k in ("", "end1", "end2", "call", "alt", "random", "tv", "hint", "demo")); m = marker(cur)
    for r in R: k = r["scene"]; D["hint" if k in THINK and KINDS.get(k) != "body" else KINDS[k] if KINDS.get(k) in ("random", "demo", "alt", "call", "hint", "end1", "end2") else "tv" if k.startswith("scenes_tv_scarecrow_city") else "call" if k not in KINDS and re.match(r"scenes_(gauntlet|tv)_", k) and not re.search(r"_s\d", k) and "/story/" in cur else ""].append(r)
    if not D[""]: D[""], D["call"] = D["call"], []
    # 正文按小标题切开。场景名自带中文小节（小节/台词名）的几作，一句一个场景名：同一小节连着排，没另写标题的拿小节名当标题
    named = G in ("blackgate", "vr", "shadow"); own = any(r["scene"] in HEADS for r in R); P_, sc, sub = [["", []]], None, None
    for r in D[""]:
        t = r["scene"].split("/")[0]; new = r["scene"] != sc and HEADS.get(r["scene"]) or (named and not own and t != sub and t)
        if new: P_.append([new, []])
        sc, sub = r["scene"], t; P_[-1][1].append({**r, "scene": P_[-1][0], "real": r["scene"]} if named else r)
    lost = {HEADS[r["scene"]] for r in R if r["scene"] in HEADS} - {t for t, _ in P_}; assert not lost, ("小标题没放上", cur, lost)
    h = "".join((f"<h2>{t}</h2>" if t else "") + lines(cur, X, mark=m) for t, X in P_ if X)
    for k, t, n in (("end1", *ENDINGS.get(cur, [("", "")] * 2)[0]), ("end2", *ENDINGS.get(cur, [("", "")] * 2)[1]), ("call", "其他通话与电视画面", "游戏未标明所属步骤，先后次序未必准确。"), ("alt", "其他流程台词", "以不同顺序或方式完成时的台词，以及失败时的台词，单次流程只会听到其中一种；重复的备份也收于此处。"), ("random", "随机语音", "游戏在同一场合随机播放一句，并非连续对话。"), ("tv", "稻草人的全城广播", "本章中在城内活动时，由大屏幕随机播放。"), ("hint", "任务提示与自言自语", "走错方向、停留过久或需要使用某件装备时，主角的自语。出现时机因玩法而异，故置于最后。"), ("demo", "试玩版台词", "游戏文件中标为试玩版（demo），正式版中未必出现。")):
        if D[k]: h += f'<h2 id="{k}">{t}（{len(D[k])} 句）</h2><p class="note">{n}</p>{lines(cur, [{**r, "scene": r["scene"].split("/")[0], "real": r["scene"]} for r in D[k]] if named else D[k], mark=m)}'
    return h
def bykey(f, t):
    """一页的句子按场合归堆：默认看场景名；分段表里写了 key（正则）的，从台词编号里取；key+ 是从“场景名/编号”里取"""
    x = re.search(r"(?m)^key(\+?) (.*)$", t); S = OrderedDict(); [S.setdefault(re.match(x[2], (r["scene"] + "/" if x[1] else "") + tail(r))[1] if x else r["scene"], []).append(r) for r in T(f)]; return S
def groups(f):
    """喊话页的分段表（games/作品/scene-groups/）：[(大类, 说明, [(场合, [(步骤, [(场景名, 要不要倒序)…])…])…])…]；没有表的页返回 None"""
    p = GP / "scene-groups" / (f[:-4].replace("/", "__") + ".txt")
    if not p.exists(): return None
    txt = p.read_text("utf8"); S = bykey(f, txt); left, cut, D = dict.fromkeys(S), "", []
    for l in txt.splitlines():
        if not l or l[0] == "#" or l.startswith(("key ", "key+ ")): continue
        if l.startswith("cut "): cut = l[4:]
        elif l.startswith("== "): D[-1][2].append((l[3:], []))
        elif l.startswith("= "): t, _, n = l[2:].partition(" | "); D.append((t, n, []))
        else:
            n, x = l.split(": ", 1); g = []
            for w in x.split():
                m = [k for k in left if fnmatch.fnmatchcase(k.removeprefix(cut), w.lstrip("<"))]; assert m, ("分段表里有、台词里没有", f, l); g += [(k, w[0] == "<") for k in m]; [left.pop(k) for k in m]
            D[-1][2][-1][1].append((n, g))
    assert not left, ("分段表没排到", f, list(left)[:5]); return D, S
shown = lambda R: len({(r["scene"], r["speaker"], r["zh"], r["en"]) for r in R})  # 网页上实际列出几句（同一场景一模一样的只列一次）
def barks(cur, f, D):
    """喊话页：整段对话一段一个框，单句喊话按场合列成单子"""
    D, S = D; h, m = "", marker(cur)
    for i, (t, note, X) in enumerate(D):
        get = lambda g: [r for k, back in g for r in (S[k][::-1] if back else S[k])]
        h += f'<h2>{t}（{sum(shown(get(g)) for _, L in X for _, g in L):,} 句）</h2>' + (f'<p class="note">{note}</p>' if note else "")
        for j, (w, L) in enumerate(X):
            h += f'<h3{"" if i == j == 0 else " data-shut"}>{w}（{sum(shown(get(g)) for _, g in L):,} 句）</h3>'
            for n, g in L:
                cv = t.startswith("整段对话") or n[0] == "@"; n = n.lstrip("@")
                h += f'<div class="bk{" cv" if cv else ""}"><p class="st">{n}</p>' + lines(cur, get(g) if cv else [{**r, "scene": n, "real": r["scene"]} for r in get(g)], mark=m, turns=cv) + "</div>"
    return h
def family(f):
    """左栏：同一部分、同一类的其他页；DLC 列整个 DLC"""
    q = part_of(f); L = [x for x in C if part_of(x["file"]) == q and (q == "main-game" or x["file"] not in PLACE) and (q != "main-game" or x["file"].split("/")[1] == f.split("/")[1] and not x.get("hide"))]
    return L, [(url(x["file"]), short(x["title"])) for x in L]
def crumbs(f, t=""):
    c = TITLE[f]; return B + ([(f"{G}/{part_of(f)}/index.html", pname(c["part"]))] if part_of(f) != "main-game" else [("", c["category"])]) + [("", t or c["title"])]
def nextprev(cur, L, f):
    i = [x["file"] for x in L].index(f); one = lambda d, s: link(cur, url(L[i + d]["file"]), s % short(L[i + d]["title"])) if 0 <= i + d < len(L) else "<span></span>"; return f'<div class="pn">{one(-1, "‹ %s")}{one(1, "%s ›")}</div>'
def who_in(cur, f): k = [x for x in P if Path(f).stem in P[x]["files"] or part_of(f).split("/")[-1] in P[x]["files"]]; return f'<p class="note">相关人物：{"、".join(link(cur, f"people/{x}.html", N[x]["zh"]) for x in k)}</p>' if k else ""
def openings():
    """shared/chapter-openings.txt → {作品/文件夹/文件名: {目标: [编号…], 引语: [编号…]}}"""
    if "open" not in _c:
        D = {}
        for l in (ROOT / "shared/chapter-openings.txt").read_text("utf8").splitlines():
            if l.startswith("["): k = l[1:-1]; D[k] = {}
            elif l and l[0] != "#": a, v = l.split(" = "); D[k][a] = v.split()
        _c["open"] = D
    return _c["open"]
BGMOVIE = dict(x.split() for x in "CATWOMAN 01|CATWOMAN_CAPTURED 03|GORDON_MEETING 04|ARRIVE_AT_BLACKGATE 05|FIND_CATWOMAN 06|PENGUIN_RUN_IN 07|BRONZE_TIGER_DEFEAT 08|PENGUIN_INTRO 09|PENGUIN_OUTRO 10|JOKER_RUN_IN 11|DEADSHOT_INTRO 12|DEADSHOT_OUTRO 13|WARDEN 14|JOKER_INTRO 15|JOKER_OUTRO 16|BLACKMASK_RUN_IN 17|BLACKMASK_INTRO 18|BLACKMASK_OUTRO 19|ARKHAM_WING 20|OPENING_VAULT_A 23|OPENING_VAULT_B 23|OPENING_VAULT_C 23|CATWOMAN_FIGHT_INTRO 32|CATWOMAN_FIGHT_OUTRO 24|JOKER_SECRET 25|PENGUIN_SECRET 26|BLACKMASK_SECRET 27|WALLER_END 28|WALLER_CUTAWAY 29|WALLER_CUTAWAY_BRONZETIGER 30|WALLER_CUTAWAY_DEADSHOT 31".split("|"))  # 《黑门监狱》过场标题 → 影片号，读自游戏的过场回放菜单
def bgmovies():
    """《黑门监狱》：[(影片号, [标题…], 剧情页, 剧情里那一场第一句)]，照剧情先后。场景名开头的两位数就是影片号"""
    D, at = OrderedDict(), {}
    for x in C:
        if x["file"].startswith(M + "story/"):
            for r in T(x["file"]):
                if m := re.match(r"(\d\d)_", r["scene"].split("/")[-1]): at.setdefault(m[1], (x["file"], r))
    I = {r["id"][9:]: r for r in T(M + "archives/concept-art.tsv") if r["id"].startswith("UI_MOVIE_")}
    for k, n in BGMOVIE.items(): D.setdefault(n, []).append(I[k])
    P_ = list(at); return sorted(((n, X, *at.get(n, (None, None))) for n, X in D.items()), key=lambda x: P_.index(x[0]) if x[0] in at else P_.index("04") + .5)
def qpic(r):
    if G == "blackgate": return "blackgate/movies", BGMOVIE.get(r["id"][9:], "")
    n = tail(r)[7:]; return ("quotes", n) if G == "knight" else (f"{G}/quotes", str(int(n)) if n.isdigit() else n)
def haspic(r): d, k = qpic(r); return k in PICS.get(d, ())
def sidefilm(cur, f):
    """支线页的读盘画面和引语，归属写在 chapter-openings.txt"""
    ks = openings().get(f"{G}/{f.removeprefix(M)[:-4]}", {}).get("引语", [])
    if not ks: return ""
    I = {tail(r): r for r in T(M + "gameplay/objectives.tsv")}; Q = [I["Caption" + k] for k in ks]; [put(r, cur, "film") for r in Q]; return film(cur, Q).replace('<div class="film"', '<div class="film" id="film"', 1)
def film(cur, Q):
    """读盘画面：一张图配一句引语，横着排，可左右滑"""
    one = lambda k, X: f'<figure>{pic(cur, *k, "")}<figcaption>' + "<br>".join(f'{tx(r["zh"])}<span class="en">{tx(r["en"])}</span>' for r in X) + "</figcaption></figure>"
    return f'<div class="film" tabindex="0" aria-label="剧情画面与引语">{"".join(one(k, list(X)) for k, X in itertools.groupby(Q, key=qpic))}</div>'
def opening(cur, f):
    """章节开头的框：本章任务目标、读盘画面上的引语，都是游戏原文"""
    F = "main-game/gameplay/objectives.tsv"
    if F not in TITLE or not f.startswith("main-game/story/"): return ""
    R = T(F); O, Q, de = [], [], {}
    if G == "knight": n = int(re.search(r"/(\d+)-", f)[1]); I = {tail(r): r for r in R}; O = [I[k] for k in openings().get(f"{G}/{f[len(M):-4]}", {}).get("目标", [])]; Q = [r for r in R if re.match(rf"Caption{n:02d}_", tail(r))]
    elif G == "shadow":
        X = [r for r in R if r["scene"] == TITLE[f]["title"].split(" ", 1)[-1]]; O = sorted((r for r in X if r["id"].endswith("_Title") and not r["id"].startswith("Mission_")), key=lambda r: r["id"]); de = {r["id"].rsplit("_", 1)[0] + "_Title": r for r in X if re.search(r"_(Desc|Description)$", r["id"]) and not r["zh"].endswith("说明")}
    else:
        x = openings().get(f"{G}/{f[len(M):-4]}", {}); I = {}; [I.setdefault(k, r) for r in R for k in (tail(r), "/".join(r["id"].split("/")[-2:]))]; O = [I[k] for k in x.get("目标", [])]; Q = [I["Caption" + k] for k in x.get("引语", [])]
        Z = {r["zh"] for r in O}; [put(r, cur, "goals") for r in R if r["zh"] in Z]  # 同一句话换个编号又存了一遍的，也算放上了
    if G == "blackgate": Q = [r for _, X, a, _ in bgmovies() if a == f for r in X]
    if not O + Q: return ""
    [put(r, cur, "goals") for r in O + (Q if G != "blackgate" else []) + list(de.values())]; seen, li = set(), ""
    for r in O:
        d = de.get(r["id"])
        if r["zh"] not in seen: seen.add(r["zh"]); li += f'<li>{tx(r["zh"])}<span class="en">{tx(r["en"])}</span>' + (f'<span class="note">{tx(d["zh"])}</span><span class="en">{tx(d["en"])}</span>' if d and d["zh"] != r["zh"] else "") + "</li>"
    cols = lambda n: ' class="cols"' if n > 6 else ""; lead = "".join(f'<p class="bi">{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>' for k, r in de.items() if k.startswith("Mission_"))
    if Q and all(map(haspic, Q)):  # 引语本来就是配着读盘画面出的
        if not O and not lead: return film(cur, Q)
        return film(cur, Q) + '<div class="box wide-box" id="goals">' + lead + (f"<b>本章任务目标</b><ol{cols(len(seen))}>{li}</ol>" if O else "") + "</div>"
    return '<div class="box wide-box" id="goals">' + lead + (f"<b>本章任务目标</b><ol{cols(len(seen))}>{li}</ol>" if O else "") + ("" if not Q else f"<b>剧情引语</b><ul>{pairs(Q)}</ul>" if len(Q) < 5 else f"<details><summary>剧情引语（{len(Q)}）</summary><ul{cols(len(Q))}>{pairs(Q)}</ul></details>") + "</div>"
def story(f):
    cur = url(f); L, fam = family(f); t = TITLE[f]["title"]; main = f.startswith("main-game/"); b = f'<h1>{short(t) if main else re.sub("^DLC ", "", TITLE[f]["part"]) + ("" if t == "剧情" else "：" + t)}</h1><p class="note">共 {len(T(f))} 句，大致按剧情先后排列。</p>{who_in(cur, f)}{opening(cur, f)}'
    page(cur, t, b + talk(cur, T(f)) + nextprev(cur, L, f), crumbs(f, t.split(" ")[0] if main and G != "shadow" else ""))
# 支线文件 → 任务面板里的节；丧钟是“裁军大行动”的收尾，跟拆炸弹共用一节
MISSION = {"riddler": "Riddler", "two-face": "Bank", "penguin": "Penguin", "professor-pyg": "Pyg", "firefly": "Firefly", "man-bat": "ManBat", "hush": "Hush", "azrael": "Azrael", "deacon-blackfire": "Blackfire", "deathstroke": "Drones", "fire-crews": "Firecrews", "watchtowers": "WatchTowers", "checkpoints": "Militia", "apcs": "APC", "bombs-and-drones": "Drones"}
DS = {"P2", "P4", "P5", "S3", "S4", "S5"}
INF = {"mr-freeze": "DLC_Freeze", "mad-hatter": "DLC_MadHatter", "killer-croc": "DLC_Croc", "ras-al-ghul": "DLC_Ras"}
def brief(cur, sec, F, k="", pre="MostWanted/"):
    """任务卡：名字、简介、步骤、任务面板上的其他文字"""
    M = OrderedDict((tail(r), r) for r in T(F) if r["scene"] == pre + sec)
    if sec == "Drones": M = OrderedDict((x, r) for x, r in M.items() if x == "H" or (x in DS) == (k == "deathstroke"))
    num = lambda x: int(re.sub(r"\D", "", x) or 0); ok = lambda r: not re.search(r"case file closed|currently no", r["en"], re.I)
    S = [M[x] for x in sorted((x for x in M if re.fullmatch(r"S\d+", x)), key=num) if ok(M[x])]; Q = [M[x] for x in sorted((x for x in M if re.fullmatch(r"P\d+", x)), key=num) if ok(M[x])]; h = M.get("H") or M.get("CaseFileName"); use = {id(r) for r in S + Q} | {id(h)}; rest = [r for r in M.values() if id(r) not in use]
    [done(r) for r in M.values()]; t = f'<span class="en">{tx(h["zh"])} {tx(ttl(h["en"]))}</span>' if h else ""
    b = '<div class="box">' + (f'<b>简介</b><ul>{pairs(S)}</ul>' if S else "") + (f'<b>步骤</b><ol>{pairs(Q)}</ol>' if Q else "") + (f'<details><summary>任务面板上的其他文字</summary><ul>{pairs(rest)}</ul></details>' if pairs(rest) else "") + "</div>"
    return t, b
CITYCASE = {"azrael": "Azrael", "bane": "Bane", "deadshot": "DeadShot", "hush": "Hush", "mad-hatter": "Mad_Hatter", "nora-fries": "Nora", "zsasz": "Zsasz", "political-prisoners": "Bullies", "riddler": "Riddler"}  # 之城的案件档案
def mission(f):
    k = Path(f).stem; cur = url(f); L, fam = family(f); t = TITLE[f]["title"]; inf = k in INF and G == "knight"; h, b = brief(cur, INF[k], "dlc/season-of-infamy/gameplay/objectives.tsv") if inf else brief(cur, MISSION[k], "main-game/gameplay/side-objectives.tsv", k) if k in MISSION and G == "knight" else brief(cur, CITYCASE[k], "main-game/gameplay/side-objectives.tsv", pre="Progress/") if k in CITYCASE and G == "city" else ("", "")
    page(cur, t, f'{pic(cur, "wheel", WHEEL.get(k, ""), "whp") if G == "knight" else pic(cur, f"{G}/bio", {"zsasz": "victor-zsasz", "enigma": "riddler", "penguin-arms": "penguin", "shiva": "lady-shiva"}.get(k, k), "whp")}<h1>{t}{h}</h1>{who_in(cur, f)}{sidefilm(cur, f)}{b}{"" if any(r["scene"] in HEADS for r in T(f)) else f"<h2>对白（{len(T(f))} 句）</h2>"}' + talk(cur, T(f)) + nextprev(cur, L, f), crumbs(f))
def chatter(f):
    cur = url(f); L, fam = family(f); c = TITLE[f]; w = "同一场合有多种说法，游戏中随机播放一句，相邻各句通常不构成对话。" if c["category"] == "战斗语音" else "行走或停留时听到的对话。每个分隔的小段为一次对话，各段之间不连续。"
    page(cur, c["title"], f'<h1>{c["title"]}</h1><p class="note">共 {shown(T(f)):,} 句。{"按以下类别划分，点击标题展开。" + ("左侧带竖线的为多人对答，其余多为独立语句。" if any(n[0] == "@" for _, _, X in D[0] for _, L in X for n, _ in L) else "") if (D := groups(f)) else w}</p>{who_in(cur, f)}' + (barks(cur, f, D) if D else talk(cur, T(f))) + nextprev(cur, L, f), crumbs(f))
def joinpage(u):
    """几个小文件合成一页，一个文件一节；装备加皮肤仍是一张可筛选的表"""
    t, F = joins(G)[u]; cur = f"{G}/{u}.html"; L, _ = family(F[0]); cr = B + ([("origins/multiplayer/index.html", "联机版")] if u.startswith("multiplayer/") else [("", "玩法文字" if "/menus/" in u else TITLE[F[0]]["category"])]) + [("", t)]
    if re.search("/(gameplay|menus)/", u): return terms(cur, t, [r for f in F for r in T(f) if not isdone(r)], "各章、各支线页面已列出的目标与引语，此处不再重复。" if u.endswith("objectives") else "装备、招式与升级的说明，资料栏已收录的不再重复，此处列出其余内容。" if any("gadgets" in f or "skills" in f for f in F) else "", cr)
    b = f'<h1>{t}</h1><p class="note">共 {sum(shown(T(f)) for f in F):,} 句，内容较少的几类合为一页。</p>'
    for f in F:
        k = Path(f).stem; h, box = brief(cur, CITYCASE[k], "main-game/gameplay/side-objectives.tsv", pre="Progress/") if k in CITYCASE and G == "city" and "/side-missions/" in u else ("", "")
        x = barks(cur, f, D) if (D := groups(f)) else talk(cur, T(f)); x = x.replace("<h3", "<h4").replace("</h3>", "</h4>").replace('<h2 id="', f'<h3 id="{k}-').replace("<h2", "<h3").replace("</h2>", "</h3>"); b += f'<h2 id="j-{k}">{TITLE[f]["own"]}{h}（{shown(T(f)):,} 句）</h2>{who_in(cur, f)}{box}{x}'
    page(cur, t, b + nextprev(cur, L, F[0]), cr)
def tapes(f, inside=False):
    """录音带页；inside：只要正文，放进 DLC 总览"""
    cur = url(f); D = OrderedDict(); m = marker(cur); no = dict(one=1, two=2, three=3, four=4, five=5, six=6)
    GR = [("vill_meet", "反派们的录音"), ("stagg", "斯塔格的合伙人赛多利斯"), ("film", "哈莉和小丑感染者"), ("hideout", "被囚禁的杰森·托德"), ("ak_sc", "阿卡姆骑士和稻草人"), ("side_pyg", "猪面教授")]
    for r in T(f): D.setdefault(re.sub(r"_\d+[a-z]?$", "", r["scene"]), []).append(r)
    def order(k): return next((i for i, (g, _) in enumerate(GR) if g in k), 9), no.get(k.rsplit("_", 1)[-1], 0)
    b = f'<h1>录音带</h1><p class="note">共 {len(D)} 盘，每盘为一段，按先后排列。</p>'; last = None
    for k in sorted(D, key=order):
        g = next((t for x, t in GR if x in k), "")
        if g and g != last: b += f"<h2>{g}</h2>"; last = g
        w = list(OrderedDict.fromkeys(r["speaker"] for r in D[k] if r["speaker"])); n = no.get(k.rsplit("_", 1)[-1]); b += f'<h3>{f"第 {n} 盘：" if n else ""}{"、".join(w)}</h3>{lines(cur, [{**r, "scene": k} for r in D[k]], mark=m)}'
    if inside: q = itertools.count(1); b = re.sub("<h3>(?:第 .*?：)?", lambda m: f"<h3 data-shut>第 {next(q)} 盘：", b)
    if inside: return f"<h2>录音带（{len(D)} 盘）</h2>" + b.split("</p>", 1)[1]
    page(cur, "录音带", b, crumbs(f))
FIELDS = [("02_REALNAME", "真名"), ("03_OCCUPATION", "职业"), ("04_BASE", "所在地"), ("05_EYES", "瞳色"), ("06_HAIR", "发色"), ("07_HEIGHT", "身高"), ("08_WEIGHT", "体重"), ("09_FIRST", "首次登场"), ("11_ALIAS", "别名"), ("10_STATUS", "现状")]
def para(z, e):
    a, b = [[p for p in re.split(r"\\n", s) if p.strip()] for s in (z, e)]
    if len(a) != len(b): a, b = [z], [e]
    return '<div class="two">' + "".join(f'<p>{tx(x)}</p><p class="en">{tx(y)}</p>' for x, y in zip(a, b)) + "</div>"
PICS = {}  # 图的文件夹 → 有哪些；文件名 = 游戏里的编号。《阿卡姆骑士》的直接在 images/ 下，别的作品在 images/作品/ 下
for _f in (ROOT / "site/images").rglob("*.webp"): PICS.setdefault(_f.parent.relative_to(ROOT / "site/images").as_posix(), set()).add(_f.stem)
def pic(cur, d, k, cls): return f'<img class="{cls}" src="{rel(cur, f"images/{d}/{k}.webp")}" alt="" loading="lazy">' if k in PICS.get(d, ()) else ""
WHEEL = dict(x.split() for x in "azrael azrael|two-face bank|deacon-blackfire blackfire|killer-croc croc|mr-freeze freeze|mad-hatter madhatter|ras-al-ghul ras|deathstroke drones|bombs-and-drones drones_unknown|fire-crews firecrews|firefly firefly|hush hush|man-bat manbat|penguin penguin|professor-pyg pyg|riddler riddler|watchtowers watchtowers|apcs apc|checkpoints militia".split("|"))  # 支线页 → 任务轮盘上的图
GADPIC = dict(x.split() for x in "batarang RBatarangBm|remote-batarang RBatarang_Controllable|batmobile-remote RBatmobileRemoteBm|disruptor RDisruptorSniperBM|explosive-gel RGooSprayBm|batclaw RHarpoonGunBm|rec RMagneticBlastBm|remote-hacking-device RRHDBm|zip-kick RRobinBatClaw|shuriken RBatarangRb|bolas RCwBolas|whip RCwBullWhip|caltrops RCwCaltrops|freeze-blast RFreezeSprayBm|line-launcher RLineLauncherBm|electrical-blast RNightwingSticks|escrima-sticks RNightwingSticksBounceThrow|wrist-dart RNightwingWristDart|bullet-shield RRobinStaffShield|snap-flash RRobinStickyBomb|smoke-pellet RSmokeBombBm|voice-synthesizer RVoiceSynthesiserBm".split("|"))
SHOTS = {x.stem: x.name for x in (ROOT / "site/images/showcase").glob("*.jpg")}; ARPIC = {x.stem for x in (ROOT / "site/images/ar").glob("*.jpg")}
def shot(cur, m, cls="th"): return f'<img class="{cls}" src="{rel(cur, f"images/showcase/{SHOTS[m]}")}" alt="" loading="lazy">' if m in SHOTS else ""
GEARPIC = dict(x.split() for x in "rattler AKLightTank|twin-rattler AKLightTankDoubleBarrel|diamondback AKLightTankArmour|mamba AKLightTankMissile|python AKMissileLauncher|cobra AKHeavyTank|dragon AKPredatorDrone|serpent AKAirborneDrone|boa AKMiniPredatorDrone|relay-drone AKRelayDrone|apc AKAPC|excavator AKExcavator|cloudburst AKCommanderTank|batwing Batwing".split("|"))  # 装备 → 展示菜单里的模型
def card(cur, S, m, who="", main=False):
    d = S.get(m + "_Desc") or S.get(m + "_desc"); n = tx(S[m]["zh"]); n = link(cur, f"people/{who}.html", n) if who else n; a = aid(S[m]["id"]) if main else ""
    if main: put(S[m], cur, a); d and put(d, cur, a)
    return f'<div{f" id={chr(34)}{a}{chr(34)}" if a else ""}>{shot(cur, m) if S[m]["id"].startswith("GFxUI/Showcase/") else f"""<a href="{rel(cur, f"images/concept/{m.lower()}.webp")}">{pic(cur, "concept", m.lower(), "cp")}</a>""" if S[m]["id"].startswith("GFxUI/CONCEPT/") and m.lower() in PICS["concept"] else ""}<b>{n}</b><span class="en">{tx(S[m]["en"])}</span>' + (f'<p>{tx(d["zh"])}<span class="en">{tx(d["en"])}</span></p>' if d else "") + "</div>"
BIO = {"RealName": "02_REALNAME", "Occupation": "03_OCCUPATION", "BaseOfOps": "04_BASE", "Eyes": "05_EYES", "Hair": "06_HAIR", "Height": "07_HEIGHT", "Weight": "08_WEIGHT", "FirstAppear": "09_FIRST", "CharacterName": "INFO_01_NAME", "Story": "STORY"}  # 疯人院的栏名 → 骑士的
SPLIT = set("batman joker alfred riddler harley-quinn jason-todd bane penguin scarecrow barbara-gordon catwoman two-face gordon".split())  # 台词太多的人：主页只放介绍，台词一作一页（people/代号/作品.html）
def said(k, g):
    """这个人在一作里的台词：[(出处文件, 句子)…]"""
    use(g); sp = P[k]["speakers"]; A = [(c, [r for r in T(c["file"]) if r["speaker"] in sp]) for c in C]; return [(c, r) for c, r in A if r]
GROUPPAGE = OrderedDict([("minor", ("次要人物", ["次要人物", "仅有语音的人物", "帮派成员"], "戏份较少的人物，按首次出场的作品排列，点击姓名展开。")), ("mentioned", ("仅被提及的人物", ["仅被提及的人物"], "只在档案、录音或他人对话中提到，没有台词。")), ("crowds", ("群众", ["群众：罪犯与帮派", "群众：警察、守卫与士兵", "群众：平民与医护"], "没有姓名的角色，按身份分类。台词数量较多，此处只列出处。"))])
OWNPAGE = set("joe-chill vic-sage rob-touchstone amadeus-arkham cyrus-pinkney lefty-leblanc".split())  # 归在次要的几组里、但内容多，仍单独一页
def grouped_people(x):
    """合页上的人：[(小节, [代号…])…]"""
    import tree
    L = [(t, [k for k in tree.groups()[t] if k not in OWNPAGE and any(k in DATA[g]["P"] for g in READY)]) for t in GROUPPAGE[x][1]]
    if x == "crowds": return [(t.split("：")[1], K) for t, K in L]
    D = OrderedDict((g, []) for g in READY); [D[next(g for g in RELEASE if k in DATA[g]["P"])].append(k) for _, K in L for k in K]; return [(f"《{GN[g]}》", K) for g, K in D.items() if K]
FACES = {}
for _f in sorted((ROOT / "site/images/portraits").glob("*.jpg"), key=lambda x: x.stem): FACES.setdefault(re.sub(r"-[23]$", "", _f.stem), []).append(_f.name)
FACESRC = dict(l.split(" = ") for l in (ROOT / "site/images/portraits/sources.txt").read_text("utf8").splitlines() if l and l[0] != "#")
ICONS = {x.stem for x in (ROOT / "site/images/icons").glob("*.png")}
def face(cur, k): return f'<img class="av" src="{rel(cur, f"images/portraits/{FACES[k][0]}")}" alt="" loading="lazy">' if k in FACES else ""
def faces(cur, k): return f'<figure class="cover por">{"".join(f"""<img src="{rel(cur, f"images/portraits/{x}")}" alt="{N[k]["zh"]}">""" for x in FACES[k])}</figure>' if k in FACES else ""
def icon(cur, kind, a, ids=()):
    """名字前的小图标：先用《阿卡姆骑士》的，没有再用《阿卡姆起源》的（o-编号）"""
    k = next((x for x in [f"{kind}-{a}"] + ["o-" + re.sub(r"_?(LongDesc|Desc|mini|Title)$", "", y.split("/")[-1]).removeprefix("Batman_") for y in ids] if x in ICONS), "")
    return f'<img class="ic" src="{rel(cur, f"images/icons/{k}.png")}" alt="" loading="lazy">' if k else '<span class="ic"></span>' if kind == "move" else ""
def grouppage(x):
    cur = f"people/{x}.html"; t, _, note = GROUPPAGE[x]; L = grouped_people(x); b = f'<h1>{t}</h1><p class="note">{note}共 {sum(len(K) for _, K in L)} {"类" if x == "crowds" else "人"}。</p>'
    for h, K in L:
        b += f"<h2>{h}</h2>"
        for k in K:
            n = N[k]; b += f'<h3 id="{k}"{"" if x == "mentioned" else " data-shut"}>{n["zh"]}<span class="en">{"　".join(y for y in (n["en"], n["note"] if "剧透" not in n["note"] else "", "、".join(f"《{GN[g]}》" for g in READY if k in DATA[g]["P"]) if x == "crowds" else "") if y)}</span></h3>' + "".join(f'<p class="note">{y}</p>' for y in (n["alias"] and "也叫：" + n["alias"], tapelinks(cur, k)) if y)
            I = [(g, y) for g in READY if k in DATA[g]["P"] and (y := person_in(k, g))]
            for g, y in I: b += (f'<p class="st">《{GN[g]}》</p>' if len(I) > 1 or f"《{GN[g]}》" != h else "") + re.sub(r'<p class="note">(按出处分组|数量较多).*?</p>', "", y).replace("<h3", "<h4").replace("</h3>", "</h4>").replace('<details class="box src" open>', '<details class="box src">' if y.count('class="ln"') > 12 else '<details class="box src" open>')
    page(cur, t, b, [("index.html", "首页"), ("people/index.html", "人物"), ("", t)])
def person(k):
    cur = f"people/{k}.html"; n = N[k]; GS = [g for g in READY if k in DATA[g]["P"]]; b = faces(cur, k) + f'<h1>{n["zh"]}<span class="en">{n["en"]}</span></h1>' + (f'<p class="note">也叫：{n["alias"]}</p>' if n["alias"] else "") + (f'<p class="note">{n["note"]}。</p>' if n["note"] and "剧透" not in n["note"] else "") + (f'<p class="note">{x_}</p>' if (x_ := tapelinks(cur, k)) else "")
    I = {g: person_in(k, g) for g in GS}
    for g, x in I.items():
        if re.sub('^<img class="bio"[^>]*>', "", x): b += f'<h2 class="g" id="{g}">《{GN[g]}》</h2>' + x
    page(cur, n["zh"], b, [("index.html", "首页"), ("people/index.html", "人物"), ("", n["zh"])])
def person_in(k, g):
    """一个人在一作里的档案、模型、相关任务、台词"""
    use(g); cur = ALIAS.get(f"people/{k}.html", f"people/{k}.html").split("#")[0]; n, p = N[k], P[k]; bio = {}; b = pic(cur, f"{g}/bio", k, "bio"); mk = marker(cur); H = lambda s: f"<h3>{s}</h3>"
    for q, r in ((part_of(c["file"]), r) for c in C if c["file"].endswith("archives/characters.tsv") for r in T(c["file"])): bio.setdefault((q, r["scene"].split("/")[-1] if "Bios" == r["scene"].split("/")[0] else r["id"].split("/")[1]), {})[BIO.get(tail(r), tail(r).upper() if tail(r).startswith("Attrib") else tail(r))] = r
    have = [(q, s) for s in p["bios"] for q in dict.fromkeys(x for x, _ in bio) if (q, s) in bio]; assert {s for _, s in have} == set(p["bios"]), (k, g)
    for q, s in have:
        d = bio[q, s]; h = f"bio-{g}-{s}" + ("" if q == "main-game" else "-" + q); [put(r, cur, h) for r in d.values()]; dl = "".join(f'<dt>{l}</dt><dd>{tx(d[x]["zh"]).replace("<br>", "")} <span class="en">{tx(d[x]["en"]).replace("<br>", " ")}</span></dd>' for x, l in FIELDS if x in d)
        at = "".join(f'<p>{tx(d[x]["zh"])} <span class="en">{tx(d[x]["en"])}</span></p>' for x in sorted(d, key=lambda x: (len(x), x)) if x.startswith("ATTRIB")); nm = (g != "vr" and d.get("INFO_01_NAME") or d["02_REALNAME"])["zh"]
        b += f'<h3 id="{h}">档案{"：" + tx(nm) if len(p["bios"]) > 1 or g == "shadow" and tx(nm) != n["zh"] else ""}{"" if q == "main-game" else "（联机版）"}</h3>' + (pic(cur, f"{g}/bio", s, "bio") if g in ("vr", "shadow") else "") + (f'<div class="box"><dl class="f dos">{dl}' + (f"<dt>特征</dt><dd>{at}</dd>" if at else "") + "</dl></div>" if dl or at else "") + f'{para(d["STORY"]["zh"], d["STORY"]["en"]).replace('class="two"', 'class="two one"', 1) if "STORY" in d else ""}'
    if p["models"]: S = {tail(r): r for r in T("main-game/archives/showcase.tsv")}; b += H(f'模型（{len(p["models"])}）') + '<div class="gal">' + "".join(card(cur, S, m) for m in p["models"]) + "</div>"
    fs = [c for c in C if Path(c["file"]).stem in p["files"]] + [x for x in OrderedDict((part_of(c["file"]), c) for c in C if part_of(c["file"]) != "main-game").values() if part_of(x["file"]).split("/")[-1] in p["files"]]
    if fs: b += H("相关章节和任务") + "<p>" + "、".join(link(cur, url(c["file"]), c["title"]) if Path(c["file"]).stem in p["files"] else link(cur, f'{G}/{part_of(c["file"])}/index.html', c["part"]) for c in fs) + "</p>"
    A = said(k, g); tot = sum(len(r) for _, r in A); crowd = n["cat"] == "群众"; WHERE = lambda c: f'{c["part"]} · {c["category"]} · {c["title"]}'
    if A and f"people/{k}/{g}.html" in JOBS: b += H(f"台词（{tot:,} 句）") + f'<p class="go">{link(cur, f"people/{k}/{g}.html", f"看《{GN[g]}》里的全部台词 ›")}</p>'
    elif A and crowd: b += H(f"台词（{tot:,} 句）") + '<p class="note">数量较多，此处不全部列出，请点击出处查看。</p><div class="idx">' + "".join(f'<div>{link(cur, url(c["file"]), WHERE(c))}<i>{len(R):,} 句</i></div>' for c, R in A) + "</div>"
    elif A:
        b += H(f"台词（{tot:,} 句）") + '<p class="note">按出处分组，仅列该人物本人的台词。点击每句右侧的 # 可跳转至原对白。</p>'
        for i, (c, R) in enumerate(A): b += f'<details class="box src"{" open" if i == 0 else ""}><summary>{WHERE(c)}（{len(R):,}）</summary><p class="note">{f'<a href="{rel(cur, url(c["file"]))}#{aid(R[0]["id"])}">查看完整对白</a>'}</p>{lines(cur, R, lambda r, u=url(c["file"]): rel(cur, u) + "#" + aid(r["id"]), mk, g + "-")}</details>'
    return b
def person_lines(k, g):
    """台词分页：按类别、出处分两层，出处默认收起，只展开第一个"""
    A = said(k, g); cur = f"people/{k}/{g}.html"; mk = marker(cur); n = N[k]; tot = sum(len(r) for _, r in A); gl = [x for x in READY if f"people/{k}/{x}.html" in JOBS]; use(g); i = gl.index(g)
    b = f'<h1>{n["zh"]}：《{GN[g]}》的台词</h1><p class="note">共 {tot:,} 句，仅列该人物本人的台词，按出处分组，点击标题展开。点击每句右侧的 # 可跳转至原对白。</p>'; D = OrderedDict()
    for c, R in A: D.setdefault(("" if c["part"] == "本体" else pname(c["part"]) + "：") + c["category"], []).append((c, R))
    for j, (t, X) in enumerate(D.items()):
        b += f"<h2>{t}（{sum(len(R) for _, R in X):,} 句）</h2>"
        for m, (c, R) in enumerate(X): b += f'<h3{"" if j == m == 0 else " data-shut"}>{short(c["title"])}（{len(R):,} 句）</h3><p class="note">{f'<a href="{rel(cur, url(c["file"]))}#{aid(R[0]["id"])}">查看完整对白</a>'}</p>{lines(cur, R, lambda r, u=url(c["file"]): rel(cur, u) + "#" + aid(r["id"]), mk, g + "-")}'
    one = lambda d, s: link(cur, f"people/{k}/{gl[i + d]}.html", s % GN[gl[i + d]]) if 0 <= i + d < len(gl) else "<span></span>"
    page(cur, f'{n["zh"]}：《{GN[g]}》的台词', b + f'<div class="pn">{one(-1, "‹ 《%s》")}{one(1, "《%s》 ›")}</div>', [("index.html", "首页"), ("people/index.html", "人物"), (f"people/{k}.html", n["zh"]), ("", f"《{GN[g]}》的台词")])
def gamepeople():
    """作品里的“人物”：只列这一作的人，点名字到他人物页上这一作的那一节"""
    import tree
    g = G; cur = f"{g}/people.html"; b = f'<h1>《{GN[g]}》的人物</h1><p class="note">点击人名查看其在本作的档案与台词。{link(cur, "people/index.html", "查看全系列人物 ›")}</p>'
    for t, ids in tree.groups().items():
        K = [k for k in ids if k in P]; x = ""
        for k in K:
            n = sum(len(r) for _, r in said(k, g)); use(g); u = ALIAS.get(f"people/{k}.html", f"people/{k}.html"); v = N[k]; has = person_in(k, g) != ""; use(g); w = [v["alias"], v["note"] if "剧透" not in v["note"] else ""]
            x += f'<div>{face(cur, k)}<b><a href="{rel(cur, u)}{"" if "#" in u or not has else "#" + g}">{v["zh"]}</a></b><span class="en">{v["en"]}</span><p>' + "".join(y + "<br>" for y in w if y) + f'<span class="soon">{"有档案，" if P[k]["bios"] else ""}{f"{n:,} 句台词" if n else "没有台词"}</span></p></div>'
        if x: b += f'<h2>{t}（{len(K)}）</h2><div class="gal">{x}</div>'
    if (f := M + "archives/names.tsv") in TITLE: b += terms(cur, TITLE[f]["title"], T(f), "", (), "t-names")
    page(cur, "人物", b, B + [("", "人物")])
def people_index():
    cur = "people/index.html"; cnt, has, inn = Counter(), set(), {}
    for g, c in every():
        for r in T(c["file"]): cnt[BYSP.get(r["speaker"])] += 1
    for g in READY:
        for k, p in DATA[g]["P"].items(): (has.add(k) if p["bios"] else 0); inn.setdefault(k, []).append(f"《{GN[g]}》")
    b = '<h1>人物</h1><p class="note">同一人物的不同身份合并为一页，例如芭芭拉·戈登既是神谕，也是蝙蝠女。</p>'
    import tree
    for t, ids in tree.groups().items():
        b += f'<h2>{t}</h2><div class="gal">' + "".join(f'<div>{face(cur, k)}<b>{link(cur, f"people/{k}.html", v["zh"])}</b><span class="en">{v["en"]}</span><p>{v["alias"] + "<br>" if v["alias"] else ""}<span class="soon">{"、".join(inn[k])}：{"有档案，" if k in has else ""}{f"{cnt[k]:,} 句台词" if cnt[k] else "没有台词"}</span></p></div>' for k, v in ((k, N[k]) for k in ids if k in inn)) + "</div>"
    page(cur, "人物", b, crumb=[("index.html", "首页"), ("", "人物")])
REGION = {"vr": [("Suit", "穿上战衣"), ("Cave", "蝙蝠洞"), ("Dead", "死路：夜翼的现场"), ("Tipping", "临界点：企鹅人的楼顶"), ("Morgue", "弹片：停尸房"), ("Bird", "鸟笼：下水道"), ("Reflect", "镜中倒影：疯人院")], "knight": [("CityZ", "布里克岛"), ("CityX", "米亚加尼岛"), ("CityY", "创始人岛"), ("Film", "潘尼萨制片厂"), ("Stagg", "斯塔格飞艇"), ("Hideout", "阿卡姆骑士总部")], "asylum": [("Max", "强化治疗区"), ("Medical", "医疗大楼"), ("Cave", "洞穴"), ("Admin", "阿卡姆老宅"), ("Cell", "监狱"), ("Garden", "植物园"), ("Overworld", "阿卡姆岛"), ("OverworldEast", "阿卡姆岛东"), ("OverworldWest", "阿卡姆岛西")],
    "city": [("OWA", "公园街"), ("OWB", "游乐区"), ("OWC", "工业区"), ("OWD", "地铁"), ("OWE", "包厘街"), ("Steel", "钢铁厂"), ("Museum", "博物馆"), ("Underworld", "奇迹之城")]}
WHOTAPE = OrderedDict([("JOKER", "小丑"), ("HARLEY", "哈莉·奎茵"), ("RIDDLER", "谜语人"), ("SCARECROW", "稻草人"), ("IVY", "毒藤女"), ("CROC", "杀手鳄"), ("ZSASZ", "维克多·萨斯")])
def interviews():
    """疯人院的访谈录音：每个病人 5 盘"""
    f = "main-game/archives/interview-tapes.tsv"; cur = url(f); D = OrderedDict(); m = marker(cur); b = '<h1>病人访谈录音</h1><p class="note">七名病人，每人五盘，按先后排列。游戏中未标明说话人，此处由本站依内容逐盘标注。</p>'
    for r in T(f): D.setdefault(r["scene"].split("TAPE_")[1], []).append(r)
    for w, z in WHOTAPE.items():
        b += f'<h2 id="{w}">{z}</h2>'
        for k in sorted(x for x in D if x.startswith(w + "_")):
            h = [r for r in D[k] if tail(r).lower() == "title"]; [put(r, cur, w) for r in h]; b += f'<h3>第 {k[-1]} 盘{"：" + tx(h[0]["zh"]) if h else ""}{f"<span class={chr(34)}en{chr(34)}>{tx(h[0]['en'])}</span>" if h else ""}</h3>' + lines(cur, [r for r in D[k] if r not in h], mark=m)
    assert set(x.rsplit("_", 1)[0] for x in D) == set(WHOTAPE); page(cur, "病人访谈录音", b, B + [("", "病人访谈录音")])
CITYTAPE = [("Joker", "小丑"), ("Penguin", "企鹅人"), ("TwoFace", "双面人"), ("Riddler", "谜语人"), ("Catwoman", "猫女"), ("MadHatter", "疯帽匠"), ("Freeze", "急冻人"), ("VICKIVALE", "维琪·维尔"), ("Crime_Alley", "犯罪巷"), ("J_Answer", "小丑的电话留言")]
def citytapes():
    f = "main-game/archives/interview-tapes.tsv"; cur = url(f); D = OrderedDict(); m = marker(cur); b = '<h1>访谈录音和电话留言</h1><p class="note">以斯特兰奇与囚犯的谈话为主，一盘一段。</p>'; n = 0
    for r in T(f): D.setdefault(r["scene"].split("/")[1], []).append(r)
    for k, z in CITYTAPE:
        L = sorted(x for x in D if re.fullmatch(k + r"(_\d)?", x)); n += len(L); b += f'<h2 id="{k}">{z}</h2>' + "".join((f"<h3>第 {x[-1]} 段</h3>" if len(L) > 1 else "") + lines(cur, D[x], mark=m) for x in L)
    assert n == len(D), set(D); page(cur, "访谈录音和电话留言", b, B + [("", "访谈录音和电话留言")])
ORGTAPE = [("JOKER", "小丑"), ("CANDY", "坎迪"), ("FALCONE", "法尔科内"), ("BRANDEN", "布兰登"), ("GCPD", "警官"), ("LOEB", "洛布局长"), ("GORDON", "戈登"), ("WARDEN", "约瑟夫典狱长"), ("HOBO", "流浪汉"), ("ANARKY", "安纳奇"), ("SHIVA", "西瓦"), ("BANE", "贝恩")]
def orgtapes():
    f = "main-game/archives/audio-files.tsv"; cur = url(f); D = OrderedDict(); m = marker(cur); b = '<h1>录音</h1><p class="note">收集英格玛的勒索资料后解锁的录音，每段为一次谈话。</p>'; n = 0
    for r in T(f): D.setdefault(r["scene"].split("/")[0][4:], OrderedDict()).setdefault(r["scene"], []).append(r)
    assert set(D) == {k for k, _ in ORGTAPE}, set(D)
    for k, z in ORGTAPE:
        b += f'<h2 id="{k}">{z}</h2>' + "".join((f"<h3>第 {i} 段</h3>" if len(D[k]) > 1 else "") + lines(cur, R, mark=m) for i, R in enumerate(D[k].values(), 1))
    page(cur, "录音", b, B + [("", "录音")])
# 《阿卡姆起源》的案件：游戏里的编号 → (报告编号, 证据卡, 相关剧情页, 那一页的小标题)。证据归哪个案子，是对着案件报告和台词定的
OCASE = OrderedDict([("07", ("CS7", "17 18 19 190 20", "side-missions/enigma", "命案现场，取得信号塔的门禁卡")), ("09", ("CS9", "5 6 7 8 9 10 11 12 13 14 15 16", "story/03-gcpd-building", "勘查命案现场")), ("05", ("CS5", "37 38 39 40", "side-missions/crime-scenes", "银行职员布莱恩·墨菲坠楼案")), ("08", ("CS8", "1 2 3 4 48", "side-missions/deadshot", "勘查现场，查出死亡射手")), ("03", ("CS3", "28 29 30 31", "side-missions/crime-scenes", "特警内特·拉莫命案")),
    ("01", ("CS1", "21 22 23 24", "side-missions/crime-scenes", "记者欧文·格兰特命案")), ("04", ("CS4", "32 33 34 35 36", "side-missions/crime-scenes", "军火贩子亚历克斯·凯恩命案")), ("02", ("CS2", "25 26 27", "side-missions/crime-scenes", "安德鲁·卡特毒液杀人案")), ("06", ("CS6", "41 42 43 44", "side-missions/crime-scenes", "霍勒斯·莱利与克拉丽莎·罗德里格斯命案"))])
OEXTRA = [("copperhead", "钢铁厂：铜头蛇的毒素", "这些化验没有案件编号，对应主线中勘查铜头蛇毒素的一段。", "47 52 53"), ("others", "其他证据", "游戏文件未标明属于哪起案件。", "45 46 49 50 51")]
OSNOW = [("victims", "低温武器的受害者", "被急冻人与企鹅人手下冰封的人，以及现场的液体痕迹。", "54 55 56"), ("lab", "弗莱斯实验室事故", "勘查哥谭集团的实验室，查明维克托·弗莱斯如何成为急冻人。", "57 58 59 60 61 62 63 64 65 66")]
bi2 = lambda r: f'{tx(r["zh"])} <span class="en">{tx(ttl(r["en"]))}</span>' if r else ""
def evidence(cur, f):
    """证据卡：编号 → 那张卡；顺带给出不是卡片的行"""
    D, rest = OrderedDict(), []
    for r in T(f):
        m = re.fullmatch(r"Evidence(\d+)(SubTitle|Title|RowTitle\d+|RowData\d+)(#\d+)?", tail(r)) if r["scene"].endswith("/BillboardData") else None
        if m: D.setdefault(m[1] if r["scene"].startswith("GFxUI/") else "test", {}).setdefault(m[2], r); put(r, cur, "e" + m[1] if r["scene"].startswith("GFxUI/") else "etest")
        else: rest.append(r)
    def card(n):
        d = D.pop(n); I = sorted({int(re.search(r"\d+$", x)[0]) for x in d if x.startswith("Row")}); return f'<div class="box" id="e{n}"><b>{bi2(d.get("Title"))}</b>' + (f'<p class="note">{bi2(d["SubTitle"])}</p>' if "SubTitle" in d else "") + '<dl class="f">' + "".join(f'<dt>{bi2(d.get(f"RowTitle{i}"))}</dt><dd>{bi2(d.get(f"RowData{i}"))}</dd>' for i in I) + "</dl></div>"
    return D, rest, card
def casefiles(f):
    """《阿卡姆起源》的案件档案：一案一节，案情、证据、真相；DLC 的只有证据卡"""
    cur = url(f); D, rest, card = evidence(cur, f); R = {tail(r): r for r in rest}; used = set(); dlc_ = f.startswith("dlc"); both = bi2
    b = f'<h1>案件档案</h1><p class="note">{"勘查现场时，蝙蝠电脑显示的证据" if dlc_ else f"共 {len(OCASE)} 起案件，按案件编号排列，点击标题展开"}。证据与案件的对应关系由本站依剧情整理。</p>'
    if not dlc_:
        X = {tail(r): r for r in T("main-game/gameplay/detective-mode.tsv") if r["scene"] == "FORENSICS/CrimeScene"}; NAMES = [("Crime", "案件类型"), ("Victim", "受害者"), ("MaleVictim", "男性受害者"), ("FemaleVictim", "女性受害者"), ("CauseOfDeath", "死因"), ("Note", "备注"), ("Suspect", "嫌犯")]
        for n, (cs, ev, page_, head) in OCASE.items():
            k = f"CrimeScene{n}"; no = re.search(r"1224-\d", X[k + "_CaseFile"]["zh"])[0]; sc = next(a for a, v in HEADS.items() if v == head); first_ = next(r for r in T(f"{M}{page_}.tsv") if r["scene"] == sc); P_ = {a[3:]: r for a, r in R.items() if a.startswith(cs)}
            row_ = lambda l, rs: f"<dt>{l}</dt><dd>" + "<br>".join(both(r) for r in rs) + "</dd>" if rs else ""; F = {l: [r for a, r in P_.items() if re.fullmatch(p + r"(Name|ID\d?)?", a)] for p, l in NAMES}; [put(r, cur, "c" + n) for r in P_.values()]; used |= {r["id"] for r in P_.values()}; assert sum(map(len, F.values())) == len(P_), (cs, set(P_))
            b += f'<h2 id="c{n}" data-shut>{tx(X[k]["zh"])}<span class="en">{tx(ttl(X[k]["en"]))}</span></h2><p class="note">案件编号 {no}，{tx(X[k + "_Location"]["zh"])}。<a href="{rel(cur, url(f"{M}{page_}.tsv"))}#{aid(first_["id"])}">查看相关对白 ›</a></p><p class="bi">{tx(X[k + "_SummaryIntro"]["zh"])}<span class="en">{tx(X[k + "_SummaryIntro"]["en"])}</span></p><div class="duo">{pic(cur, "origins/crime", n + "-0", "")}{pic(cur, "origins/crime", n + "-1", "")}</div><div class="box"><dl class="f">' + "".join(row_(l, F[l]) for _, l in NAMES if l != "嫌犯") + "</dl></div><h4>证据</h4>" + "".join(card(x) for x in ev.split())
            so = X[k + "_SummaryOutro"]; b += '<details class="box"><summary>看真相</summary>' + (f'<p class="bi">{tx(so["zh"])}<span class="en">{tx(so["en"])}</span></p>' if so["zh"] != X[k + "_SummaryIntro"]["zh"] else "") + f'<dl class="f">{row_("嫌犯", F["嫌犯"])}</dl></details>'
    for i, h, note, ev in OSNOW if dlc_ else OEXTRA: b += f'<h2 id="{i}"{"" if dlc_ else " data-shut"}>{h}</h2><p class="note">{note}</p>' + "".join(card(x) for x in ev.split())
    if "test" in D: b += '<h2 id="test" data-shut>测试用的证据卡</h2><p class="note">开发时留下的，游戏中不会出现。</p>' + card("test")
    assert not D, ("证据没归案", list(D)); q, tb = set(), ""
    for r in rest:
        if r["id"] in used: continue
        put(r, cur, "words")
        if (r["zh"], r["en"].lower()) not in q: q.add((r["zh"], r["en"].lower())); tb += f'<tr><td>{tx(r["zh"])}</td><td class="en">{tx(r["en"])}</td></tr>'
    page(cur, "案件档案", b + (f'<h2 id="words" data-shut>界面文字</h2><table class="term">{tb}</table>' if tb else ""), crumbs(f) if dlc_ else B + [("", "案件档案")])
# 《阿卡姆之影》的现场调查：现场 → (现场名的编号, 相关剧情页, [(证物名的编号, [(栏名, 编号)…])…])；编号去掉了 ui_investigations_ 开头
_i = lambda pre, *F: (pre + "_Desc", [(l, f"{pre}_{x}") for l, x in F]); _p = lambda w: (f"Apartment_{w}_Description", [("规格", f"Apartment_{w}_format"), ("分析", f"Apartment_{w}_Analysis"), ("备注", f"Apartment_{w}_Notes"), ("异常", f"Apartment_{w}_Anomalie")])
SITES = OrderedDict([("rooftop", ("Rooftop", "06-beacon-hotel-sniper", [("Investigations/ui_fieldcontent_snipersnest_burntpaper_Description", [("时间", "fieldcontent_snipersnest_burntpaper_Timestamp"), ("分析", "Investigations/ui_fieldcontent_snipersnest_burntpaper_Analysis"), ("指纹身份", "Investigations/ui_fieldcontent_snipersnest_burntpaper_FingerprintID")]), ("fieldcontent_snipernest_cbutts", [("分析", "fieldcontent_3_snipernest_analysis"), ("备注", "fieldcontent_snipernest_notes")]), ("fieldcontent_snipersnest_guncleanerspill_desc", [("成分", "fieldcontent_snipernest_guncleanerspill_Heptane_acetone_methanol"), ("类型", "fieldcontent_snipernest_guncleanerspill_aerosol"), ("异常", "fieldcontent_snipersnest_guncleanerspill_anom"), ("来源", "fieldcontent_snipersnest_guncleanerspill_brokencontainer")])])),
    ("apartment", ("Apartment", "07-shrike-apartment", [("Apartment_Graffiti_Description", [("分析", "fieldcontent_apartment_analysis"), ("时间", "fieldcontent_apartment_age"), ("备注", "Apartment_Graffiti_Notes"), ("异常", "Apartment_Graffiti_Anomolies")]), ("Apartment_Machine_Description", [("分析", "Apartment_Machine_Analysis"), ("备注", "Apartment_Machine_Notes")]), ("Apartment_GCPD_Description", [("规格", "Apartment_GCPDPhoto_format"), ("分析", "Apartmtent_GCPD_Analysis"), ("备注", "Apartment_GCPD_Notes"), ("异常", "Apartment_GCPDPhoto_anomalies")]), ("Apartment_CourthousePhoto_Description", _p("CourthousePhoto")[1][:3] + [("异常", "Apartment_CourthousePhoto_Anomolie")]), _p("BlackgatePhoto")])),
    ("boiler", ("BoilerRoom", "07-shrike-apartment", [("Nitrocellulose_Description", [("成分", "fieldcontent_boiler_nitrocellulose_ingredients"), ("数量", "fieldcontent_boiler_nitrocellulose_quantity"), ("备注", "fieldcontent_boiler_nitrocellulose_notes")]), ("Film_Description", [("规格", "Film_Format"), ("每米帧数", "Film_FramesPerMeter"), ("材质", "Film_Material")]), ("FingerPrint_Description", [("分析", "Fingerprint_Analysis"), ("身份 #1", "Fingerprint_ID1"), ("职业", "fieldcontent_boiler_Fingerprint_occupation"), ("身份 #2", "Fingerprint_ID2")])])),
    ("otis", ("OtisCell", "18-ratcatcher-of-blackgate", [(x, []) for x in ("Otis_Calendar", "Otis_Journal", "Otis_Book_SermonOTM", "Otis_Book_CrimeAP", "Otis_Cell_Droppings")])),
    ("chapel", ("Chapel", "22-faith-on-death-row", [("BrokenPew", _i("Chapel_BrokenPew", ("受害者身份", "VictimID"), ("袭击者", "Assailant"), ("分析", "Analysis"), ("备注", "Notes"))[1]), _i("Chapel_Kneeler", ("凶器", "Weapon"), ("分析", "Anaylsis"), ("指纹身份", "FingerprintID")), _i("Chapel_Manifesto", ("分析", "Analysis"), ("受害者身份", "VictimID"), ("备注", "Notes")), _i("Chapel_BurlapSack", ("分析", "Analysis"), ("备注", "Notes")), _i("Chapel_BulletProof", ("分析", "Analysis"), ("备注", "Notes"), ("其他备注", "OtherNotes")), _i("Chapel_Wax", ("分析", "Analysis"), ("脚印身份", "FootprintIDs"), ("备注", "Notes"), ("其他备注", "OtherNotes"))])),
    ("crane", ("CraneOffice", "31-missing-inmates", [("cranesoffice_brokenmachinery_description", [("分析", "cranesoffice_brokenmachinery_analysis"), ("异常", "cranesoffice_brokenmachinery_anomalies"), ("备注", "cranesoffice_brokenmachinery_notes")]), _i("Crane_ArnoldPrints", ("异常", "Anom"), ("备注", "Notes"), ("其他备注", "Ano")), _i("Crane_Desk", ("材质", "Material"), ("冲击力", "ImpactForce"), ("备注", "Notes")), _i("Crane_Bat", ("分析", "Anal"), ("异常", "Anom"), ("备注", "Notes")), _i("Crane_BulletImpact", ("分析", "Anal"), ("异常", "Anom"), ("备注", "Notes")), _i("Crane_ReagentBottle", ("容量", "Capacity"), ("备注", "Notes"), ("其他备注", "OtherNotes")), _i("Crane_Acrolein", ("特性", "Properties"), ("用途", "Uses"), ("备注", "Notes"))]))])
def shadowcases():
    f = M + "archives/investigations.tsv"; cur = url(f); R = {r["id"].removeprefix("ui_investigations_"): r for r in T(f)}; tail_ = lambda x: next(r for k, r in R.items() if k == x); used = set()
    b = f'<h1>现场调查</h1><p class="note">共 {len(SITES)} 处现场，按剧情先后排列，点击标题展开。证物与现场的对应关系由本站依编号整理。</p>'
    for i, (n, st, E) in SITES.items():
        h = R["ui_investigation_" + n]; used.add(h["id"]); put(h, cur, i); b += f'<h2 id="{i}" data-shut>{tx(h["zh"])}<span class="en">{tx(h["en"])}</span></h2><p class="note">{link(cur, url(f"{M}story/{st}.tsv"), "查看相关剧情 ›")}</p>'
        for e, F in E:
            X = [(l, tail_(k)) for l, k in F]; [(put(r, cur, i), used.add(r["id"])) for r in [tail_(e)] + [r for _, r in X]]
            b += f'<div class="box"><b>{tx(tail_(e)["zh"])} <span class="en">{tx(tail_(e)["en"])}</span></b>' + ('<dl class="f">' + "".join(f'<dt>{l}</dt><dd>{tx(r["zh"])} <span class="en">{tx(r["en"])}</span></dd>' for l, r in X) + "</dl>" if X else "") + "</div>"
    q, tb = set(), ""
    for r in R.values():
        if r["id"] in used: continue
        put(r, cur, "words")
        if (r["zh"], r["en"].lower()) not in q: q.add((r["zh"], r["en"].lower())); tb += f'<tr><td>{tx(r["zh"])}</td><td class="en">{tx(r["en"])}</td></tr>'
    page(cur, "现场调查", b + f'<h2 id="words" data-shut>其他证物名与界面文字</h2><table class="term">{tb}</table>', B + [("", "现场调查")])
# 挑战地图的类型：作品 → [(锚点, 类型, 说明, 编号…)]。《阿卡姆之城》《阿卡姆起源》菜单里标了格斗 / 猎手；没标的看目标（肃清房间 = 猎手，最高分 = 格斗）；《阿卡姆疯人院》没标，依玩法归的
CHMAP = {"asylum": [("combat", "格斗挑战", "", "9 13 17 21 25 29"), ("predator", "猎手挑战", "", "11 15 19 23 26 27 28"), ("nightmare", "稻草人噩梦", "", "30"), ("joker", "小丑挑战", "以小丑为操控角色。", "1 2 3 4 5 6 7 8")],
    "city": [("combat", "格斗挑战", "", "11 12 13 14 15 16 51 52 53 55"), ("predator", "猎手挑战", "", "31 32 33 34 35 36 54 56 57"), ("campaign", "战役", "把几张地图连起来，并在其中分配调整项。", "64 65 66 67 68 69 70 71 72 73 74 75 76 77")],
    "origins": [("combat", "格斗挑战", "", "11 12 13 14 15 16 51 52 53 55 122 123 124 125 126 127 128 129"), ("predator", "猎手挑战", "", "31 32 33 34 35 36 54 56 57 132 133 134 135 136 137"), ("campaign", "战役", "把几张地图连起来，并在其中分配调整项。", "64 65 66 67 68 69 70 71 72 73 74 75 76 77 78 79 80"), ("training", "训练", "每项训练有三个练习目标。", "101 102 103 104 105 106 107 108 109 110 111 112")]}
XTR = "（极限）"
def chmaps(g):
    """一作的挑战：{编号: (名字, 简介, 有没有极限版)}，极限版并进原版"""
    use(g); R = T(M + "gameplay/challenges.tsv"); D, ds = OrderedDict(), {}
    for r in R:
        if m := re.search(r"/C(\d+)_(Title|Desc|Description)$", r["id"]): (D if m[2] == "Title" else ds).setdefault(m[1], r)
    mm = {tail(r): r for r in R if r["scene"].endswith("/MapMenu")}; by = {r["zh"]: mm.get(k[:-5] + "Desc") for k, r in mm.items() if k.endswith("_Title")}
    X = {r["zh"][:-len(XTR)] for r in D.values() if r["zh"].endswith(XTR)}; out = {k: (r, ds.get(k) or by.get(r["zh"]), r["zh"] in X) for k, r in D.items() if not r["zh"].endswith(XTR)}
    K = [k for *_, v in CHMAP[g] for k in v.split()]; assert sorted(K) == sorted(out), (g, "挑战没归类或重了", set(K) ^ set(out)); return out
def chgame(g):
    """资料 › 挑战 › 一作：地图、战役、训练、黑暗骑士系统、目标、调整项"""
    cur = f"{g}/challenges/index.html"; D = chmaps(g); R = T(M + "gameplay/challenges.tsv"); P_ = lambda r: f'<p>{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>' if r else ""
    b = f'<h1>挑战</h1><p class="note"><a href="{rel(cur, f"{g}/menus.html")}#t-challenges">查看挑战模式的其他界面文字 ›</a>' + (f'　{link(cur, f"{g}/dlc/packs.html", "查看 DLC 挑战包 ›")}' if any(x[1] == g for x in CHPACKS) else "") + "</p>"; CT = {}
    for r in R:
        if r["scene"] == "GFxUI/CombatTraining" and (m := re.fullmatch(r"CT_(\d+)_C(\d)_(\w+)", tail(r))): CT.setdefault(m[1], {}).setdefault(m[2], {})[m[3]] = r
    for i, h, note, v in CHMAP[g]:
        b += f'<h2 id="{i}">{h}（{len(v.split())}）</h2>' + (f'<p class="note">{note}</p>' if note else "")
        if i == "training":
            for k in v.split(): r = D[k][0]; b += f'<h3 id="c{k}" data-shut>{tx(r["zh"])}<span class="en">{tx(ttl(r["en"]))}</span></h3>' + pic(cur, f"{g}/ch", k, "wd") + "".join(f'<h4>{tx(y["Title"]["zh"])}<span class="en">　{tx(ttl(y["Title"]["en"]))}</span></h4>' + "".join(f'<p class="bi">{tx(y[z]["zh"])}<span class="en">{tx(y[z]["en"])}</span></p>' for z in ("Goal", "Description") if z in y) for _, y in sorted(CT.get(k, {}).items()))
        else:
            c = Counter(D[k][1]["zh"].rstrip("。") for k in v.split() if D[k][1]); same = c.most_common(1)[0][0] if c and c.most_common(1)[0][1] > 2 else None; one = next((D[k][1] for k in v.split() if D[k][1] and D[k][1]["zh"].rstrip("。") == same), None); b += f'<p class="bi">{tx(one["zh"])}<span class="en">{tx(one["en"])}</span></p>' if one else ""  # 几张地图共用的简介只在节首说一次
            b += '<div class="gal">' + "".join(f'<div id="c{k}">{pic(cur, f"{g}/ch", k, "th") or (pic(cur, "city/ch", k, "th") if g == "origins" else "")}<b>{tx(r["zh"])}{"<small>　另有极限版</small>" if x else ""}</b><span class="en">{tx(ttl(r["en"]))}</span>{P_(d if d and d["zh"].rstrip("。") != same else None)}</div>' for k in v.split() for r, d, x in [D[k]]) + "</div>"
    def table(i, h, note, X):
        """名字＋说明的表；一样的只列一次"""
        L = list(OrderedDict(((tx(a["zh"]), tx(d["zh"])), (a, d)) for a, d in X).values())
        return f'<h2 id="{i}" data-shut>{h}（{len(L)}）</h2><p class="note">{note}</p><table class="term">' + "".join(f'<tr><td><b>{tx(a["zh"])}</b><br>{tx(d["zh"])}</td><td class="en"><b>{tx(ttl(a["en"]))}</b><br>{tx(d["en"])}</td></tr>' for a, d in L) + "</table>" if L else ""
    if g == "origins":
        K = {tail(r): r for r in R if r["scene"] == "GFxUI/DarkKnight"}; b += '<h2 id="dark-knight">黑暗骑士系统</h2><p class="note">主线与自由探索中随时可以完成的挑战，分四条路线，每条由易到难。</p>'
        for p in ("ShadowVigilante", "WorstNightmare", "SilentGuardian", "WorldsGreatestDetective"):
            q = p if p != "WorldsGreatestDetective" else "World"; X = [k[:-6] for k in K if k.startswith(q) and k.endswith("_Title")]; b += f'<h3 data-shut>{tx(K[p]["zh"])}<span class="en">{tx(ttl(K[p]["en"]))}</span>（{len(X)}）</h3>' + "".join(f'<h4>{n}. {tx(K[k + "_Title"]["zh"])}<span class="en">　{tx(ttl(K[k + "_Title"]["en"]))}</span></h4>' + "".join(f'<p class="bi">{tx(K[y]["zh"])}<span class="en">{tx(K[y]["en"])}</span></p>' for y in (k, k + "_Desc") if y in K) for n, k in enumerate(X, 1))
    N1, N2 = OrderedDict(), {}
    for r in R:
        if not r["scene"].endswith("/Challenge"): continue
        if m := re.fullmatch(r"Pred_?goal(?:Desc_(\d+)|_(\d+)(_Desc)?((?:_DK|_NB)?))", tail(r), re.I): (N2 if m[1] or m[3] else N1)[m[1] or m[2] + m[4]] = r
    b += table("goals", "猎手挑战的目标", "猎手地图中以指定方式解决敌人的目标，每张地图选用其中几个。", [(r, N2[k]) for k, r in N1.items() if k in N2])
    O = {tail(r): r for r in R if r["scene"] == "GFxUI/Modifiers"}; b += table("modifiers", "调整项", "战役中附加的有利或不利条件。", [(r, O[k[:-5] + "Desc"]) for k, r in O.items() if k.startswith("Mod_") and k.endswith("_Title") and k[:-5] + "Desc" in O])
    use(g)
    page(cur, "挑战", b, B + [("", "挑战")])
# 《阿卡姆之影》的挑战：(锚点, 类型, [(配图, 名字的编号, 有没有极限版, 三个目标的编号)])。读自游戏的挑战总表 ARChallengeManagerConfig
_s = lambda s: [(a, n, x == "1", v.split()) for a, n, x, v in (l.split("|") for l in s.strip().split("\n"))]
SHCH = [("combat", "格斗挑战", _s("""Combat_Monarch_Premiere|name_monarch|1|
Combat_FalconeWarehousel|location_falconewarehouse|1|
Combat_FloodedBoiler_BigHouse|name_floodedboiler|0|
Combat_GuardTower|location_guardtower|0|
Combat_AftDeck_Stowaway|name_aftdeck|1|""")), ("predator", "猎手挑战", _s("""Pred_Jezebel|location_warehouse|1|SilenceIsGolden MindYourHead AerialAssault
Pred_Transfer_TheRoman|name_transfer|0|BlastZone GrateMoves KnockKnock
Pred_Processing_Hangmen|name_processing|1|HaveaNiceTrip ChaosTheory BulletProof
Pred_Glasshouse_Disorderlies|name_glasshouse|0|ConfiscatedWeapon BreakYourFall DontTouchThatDial
Pred_ForeDeck|names_fightclub|1|FireHazard RoundTheBend ScareTactics
Pred_Archives|names_archives|0|SilenceIsGolden BlastZone MindYourHead
Pred_Dissection|names_dissection|0|AerialAssault KnockKnock ChaosTheory
Pred_Oasis|names_oasis|0|GrateMoves FireHazard DontTouchThatDial""")), ("endless", "无尽挑战", _s("""Combat_FightClub|location_fightclub|0|
Combat_CranesNightmare|name_SBM|0|
Pred_Gardens|location_gardens|0|InfiniteOne InfiniteTwo InfiniteThree"""))]
def shmenus(): return {r["id"].removeprefix("ui_menus_"): r for r in T(M + "menus/menus.tsv")}
def shchallenges():
    """《阿卡姆之影》的挑战页"""
    cur = "shadow/challenges/index.html"; I = shmenus(); n = sum(len(X) for *_, X in SHCH); bi_ = lambda r: f'<p class="bi">{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>'; b = f'<h1>挑战</h1><p class="note">共 {n} 个，其中 6 个另有极限版。猎手挑战各有三个附加目标。</p>'
    for i, h, X in SHCH:
        b += f'<h2 id="{i}">{h}（{len(X)}）</h2>'
        for k in {"combat": ["artraining_combatchallenges_desc"], "predator": ["artraining_predchallenges_desc"], "endless": ["artraining_combatchallenges_infinite_desc", "artraining_predchallenges_infinite_desc"]}[i]: put(I[k], cur, i); b += bi_(I[k])
        b += '<div class="gal">'
        for a, k, x, V in X:
            r = I["challenges_" + k]; put(r, cur, a); e = next((I[y] for y in ("challenges_" + k + "_extreme", "challenges_" + k.replace("name_", "location_") + "_extreme") if y in I), None); assert (e is not None) == x, k; e and put(e, cur, a); o = ""
            for v in V: y, d = I[f"predatortactics_{v}_name"], I[f"predatortactics_{v}_description"]; [put(q, cur, a) for q in (y, d)]; o += f'<p><b>{tx(y["zh"])}</b>：{tx(d["zh"])}<span class="en">{tx(y["en"])}: {tx(d["en"])}</span></p>'
            b += f'<div id="{a}">{pic(cur, "shadow/ch", a, "th")}<b>{tx(r["zh"])}</b><span class="en">{tx(ttl(r["en"]))}</span><div>{f"""<p class="soon">另有：{tx(e["zh"])}</p>""" if x else ""}{o}</div></div>'
        b += "</div>"
    page(cur, "挑战", b, B + [("", "挑战")])
def lib_challenges():
    cur = "library/challenges.html"; b = '<h1>挑战</h1><p class="note">点击名称查看简介与目标。</p>'; L = lambda u, r: f'<a href="{rel(cur, u)}">{tx(r["zh"])}</a>'
    for g in ("asylum", "city", "knight", "origins"):
        use(g)
        if g == "knight": D = challenges(); X = {tail(r): r for r in T(AR) if r["scene"] == "ARChallenges/Category"}; rows = [(X[k]["zh"], [L(f"knight/challenges/index.html#c{i}", ctitle(D[i])) for i in v.split()]) for k, v in ARKIND.items()]; more = ""
        else: D = chmaps(g); rows = [(h.removesuffix("挑战"), [L(f"{g}/challenges/index.html#c{k}", D[k][0]) for k in v.split()]) for _, h, _, v in CHMAP[g]]; more = f'<p class="go">另有' + "、".join(f'<a href="{rel(cur, f"{g}/challenges/index.html")}#{a}">{h}</a>' for a, h in (("dark-knight", "黑暗骑士系统"), ("goals", "猎手挑战的目标"), ("modifiers", "调整项")) if (a == "goals" or g != "asylum") and (a != "dark-knight" or g == "origins")) + "</p>"
        b += f'<h2 id="{g}">《{GN[g]}》（{sum(len(x) for _, x in rows)}）</h2><dl class="f who">' + "".join(f"<dt>{h}</dt><dd>{'、'.join(x)}</dd>" for h, x in rows) + "</dl>" + more
    use("shadow"); I = shmenus(); b += f'<h2 id="shadow">《{GN["shadow"]}》（{sum(len(X) for *_, X in SHCH)}）</h2><dl class="f who">' + "".join(f"<dt>{h.removesuffix('挑战')}</dt><dd>{'、'.join(L('shadow/challenges/index.html#' + a, I['challenges_' + k]) for a, k, *_ in X)}</dd>" for _, h, X in SHCH) + "</dl>"
    libpage("challenges", "挑战", b)
def defeats():
    """失败画面台词：{人物代号或说话人: {作品: [句子…]}}，照人物分组的先后。《阿卡姆起源》的散在各章里，编号带 _OBF"""
    import tree
    W = OrderedDict()
    for g in READY:
        use(g)
        for c in C:
            f = c["file"]; R = T(f) if f.endswith(("combat/death-screens.tsv", "ambient/game-over.tsv")) else [r for r in T(f) if "_OBF_" in r["id"]] if g == "origins" else [r for r in T(f) if r["scene"] == "PDLC/Death"] if g == "city" else []
            for r in R: W.setdefault(BYSP.get(r["speaker"]) or r["speaker"], OrderedDict()).setdefault(g, []).append(r)
    A = list(tree.groups().values()); K = [k for L in A[1:] + A[:1] for k in L if k in W]; return OrderedDict((k, W[k]) for k in K + [k for k in W if k not in K])
def lib_defeats():
    """按作品排，作品里再按人物"""
    cur = "library/defeats.html"; W = defeats(); m = marker(cur); n = lambda R: shown([{**r, "scene": ""} for r in R]); tot = sum(n(R) for G_ in W.values() for R in G_.values()); b = f'<h1>失败画面台词</h1><p class="note">蝙蝠侠落败后，反派与盟友说的话，共 {tot} 句，按作品排列，点击人名展开。点击每句右侧的 # 可跳转至原文。</p>'
    for g in READY:
        X = [(k, G_[g]) for k, G_ in W.items() if g in G_]; use(g)
        if X: b += f'<h2 id="{g}">《{GN[g]}》（{sum(n(R) for _, R in X)} 句）</h2>'
        for k, R in X:
            z = "暗影蝙蝠侠" if k == "batman" else N[k]["zh"] if k in N else k; b += f'<h3 id="{g}-{k if k in N else aid(k)}" data-shut>{z}（{n(R)} 句）</h3>' + lines(cur, [{**r, "scene": "" if g != "shadow" else r["scene"]} for r in R], lambda r, g=g: rel(cur, LOC[g, r["id"]][0]) + "#" + aid(r["id"]), m, g + "-") + (f'<p class="note">{link(cur, f"people/{k}.html", "人物页 ›")}</p>' if k in N else "")
    libpage("defeats", "失败画面台词", b)
def lib_cases():
    """资料 › 案件"""
    cur = "library/cases.html"; b = '<h1>案件</h1><p class="note">点击案名查看案情、证物和真相。</p>'; box = lambda u, z, e, n: f'<div><b><a href="{rel(cur, u)}">{z}</a></b><span class="en">{e}</span><p>{n}</p></div>'; H = lambda g, t, X: f'<h2 id="{g}">《{GN[g]}》：{t}（{len(X)}）</h2><div class="gal">{"".join(X)}</div>'
    use("origins"); X = {tail(r): r for r in T("main-game/gameplay/detective-mode.tsv") if r["scene"] == "FORENSICS/CrimeScene"}
    b += H("origins", "犯罪现场", [box(f"origins/cases.html#c{n}", tx(X[k]["zh"]), tx(ttl(X[k]["en"])), tx(X[k + "_SummaryIntro"]["zh"])) for n in OCASE for k in [f"CrimeScene{n}"]] + [box(f"origins/dlc/cold-cold-heart/archives/case-files.html#{i}", h, "DLC 冰冷的心", n) for i, h, n, _ in OSNOW])
    use("blackgate"); D = OrderedDict()
    for r in T("main-game/archives/case-files.tsv"):
        if m := re.match(r"DC_(\d+)_(.*)$", r["id"]): D.setdefault(m[1], {})[m[2]] = r
    b += H("blackgate", "侦探案件", [box(f"blackgate/cases.html#c{n}", tx(v["zh"]), tx(ttl(v["en"])), "线索：" + "、".join(tx(r["zh"]) for k, r in D[n].items() if re.fullmatch(r"ITEM[A-Z]_TITLE", k))) for n in sorted(D) for v in [next(v for k, v in D[n].items() if k.endswith("_NAME") and not k.startswith("ITEM"))]])
    use("vr"); V = {r["id"]: r for r in T("main-game/archives/case-files.tsv")}; b += H("vr", "旧案档案", [box(f"vr/cases.html#{c}", tx(V[f"Case/{c}/0/TITLE"]["zh"]), tx(ttl(V[f"Case/{c}/0/TITLE"]["en"])), tx(V[f"Case/{c}/0/DESC"]["zh"])) for c in ("AA", "AC", "RID")])
    use("shadow"); R = {r["id"]: r for r in T("main-game/archives/investigations.tsv")}; b += H("shadow", "现场调查", [box(f"shadow/cases.html#{i}", tx(R["ui_investigation_" + n]["zh"]), tx(R["ui_investigation_" + n]["en"]), f"{len(E)} 件证物") for i, (n, _, E) in SITES.items()])
    libpage("cases", "案件", b)
def cases():
    """黑门：一件案子的名字、线索、真相放一起"""
    f = "main-game/archives/case-files.tsv"; cur = url(f); D = OrderedDict(); b = ""; both = lambda r: f'{tx(r["zh"])} <span class="en">{tx(ttl(r["en"]))}</span>'
    for r in T(f): m = re.match(r"DC_(\d+)_(.*)$", r["id"]); D.setdefault(m[1] if m else "", {})[m[2] if m else r["id"]] = r
    rest = D.pop("", {}); L = []
    for n in sorted(D):
        d = D[n]; name = next(v for k, v in d.items() if k.endswith("_NAME") and not k.startswith("ITEM")); sol = next(v for k, v in d.items() if k.endswith("_SOLVED")); L.append((f"c{n}", tx(name["zh"]))); [put(r, cur, f"c{n}") for r in d.values()]
        scan = lambda k: "".join(f'<br>扫描时显示：{both(v)}' for x, v in d.items() if x.startswith(k[:-6] + "_") and x.endswith("_NAME") and v["zh"] != d[k]["zh"]); items = "".join(f'<dt>{both(d[k])}</dt><dd>{pic(cur, "blackgate/crime", f"{n}-{k[4]}", "evi")}{tx(d[k[:-6] + "_FLAVORTEXT"]["zh"])}<br><span class="en">{tx(d[k[:-6] + "_FLAVORTEXT"]["en"])}</span>{scan(k)}</dd>' for k in d if re.fullmatch(r"ITEM[A-Z]_TITLE", k)); b += f'<h2 id="c{n}">{both(name)}</h2><div class="box"><b>线索</b><dl class="f">{items}</dl><details><summary>看真相</summary><p>{tx(sol["zh"])}</p><p class="en">{tx(sol["en"])}</p></details></div>'
    if rest: [put(r, cur, "rest") for r in rest.values()]; b += '<h2 id="rest">界面文字</h2><table class="term">' + "".join(f'<tr><td>{tx(r["zh"])}</td><td class="en">{tx(r["en"])}</td></tr>' for r in rest.values()) + "</table>"
    page(cur, "侦探案件", f'<h1>侦探案件</h1><p class="note">共 {len(D)} 件。集齐线索即可破案。</p>{b}', B + [("", "侦探案件")])
SHPAGE = OrderedDict([("tapes", ("patient-tapes", "病人录音带", "医生与病人的谈话录音，散布于黑门监狱各处。", "盘")), ("echoes", ("echoes", "回声：前作的回忆", "触发回声后，可听到《阿卡姆起源》与《阿卡姆起源 黑门监狱》中的旧对白。", "段")), ("pinkney-log", ("pinkney-log", "赛勒斯·平克尼的日志", "建筑师平克尼 1910 年在黑门岛写下的日志，扫描古代符文后播放。", "")), ("quotes", ("character-quotes", "人物语录", "“人物”菜单中各人物的语录。", ""))])
def shadowpage(k):
    n, t, note, _ = SHPAGE[k]; f = f"main-game/archives/{n}.tsv"; cur = url(f); R = T(f); H = list(OrderedDict.fromkeys(r["scene"].split("/")[0] for r in R)); page(cur, t, f'<h1>{t}</h1><p class="note">{note}</p>' + talk(cur, R), B + [("", t)])
def vrcases():
    """VR：蝙蝠洞里的三份案件档案，说明、朗读、证物放一起"""
    f = "main-game/archives/case-files.tsv"; cur = url(f); D = OrderedDict(); L = []; b = '<h1>案件档案</h1><p class="note">蝙蝠洞中的三份旧案，回顾前作剧情。</p>'; m = marker(cur); V = [r for r in T("main-game/ambient/database-voice.tsv") if "CASE_FILES_" in r["id"]]
    for r in T(f): _, c, n, k = r["id"].split("/"); D.setdefault(c, {}).setdefault(n, {})[k] = r
    for c, d in sorted(D.items(), key=lambda x: ["AA", "AC", "RID"].index(x[0])):
        t = d["0"]["TITLE"]; L.append((c, tx(t["zh"]))); [put(r, cur, c) for x in d.values() for r in x.values()]; b += f'<h2 id="{c}">{tx(t["zh"])}<span class="en">{tx(ttl(t["en"]))}</span></h2>{para(d["0"]["DESC"]["zh"], d["0"]["DESC"]["en"]).replace('class="two"', 'class="two one"', 1)}<div class="box"><b>证物</b><dl class="f">' + "".join(f'<dt>{tx(x["TITLE"]["zh"])} <span class="en">{tx(ttl(x["TITLE"]["en"]))}</span></dt><dd>{pic(cur, "vr/crime", f"{c}-{n}", "evi")}{tx(x["DESC"]["zh"])}<br><span class="en">{tx(x["DESC"]["en"])}</span></dd>' for n, x in d.items() if n != "0") + "</dl></div><h3>蝙蝠电脑朗读</h3>" + lines(cur, [r for r in V if f"CASE_FILES_{c}_" in r["id"]], back=lambda r: rel(cur, url("main-game/ambient/database-voice.tsv")) + "#" + aid(r["id"]), mark=m)
    page(cur, "案件档案", b, B + [("", "案件档案")])
def notes():
    f = "main-game/archives/catwoman-notes.tsv"; cur = url(f); b = '<h1>猫女的字条</h1><p class="note">猫女在监狱各处留下的字条，提示下一个目标的位置。</p>'
    for r in T(f): put(r, cur, aid(r["id"])); b += f'<div class="box" id="{aid(r["id"])}">{para(r["zh"], r["en"])}</div>'
    X = T("main-game/ambient/catwoman-chatter.tsv"); b = b.replace("猫女的字条</h1>", "猫女的台词与字条</h1>").replace("猫女在监狱各处留下的字条，提示下一个目标的位置。", "追逐途中的台词，以及她在监狱各处留下的字条；字条提示下一个目标的位置。").replace("</p>", f'</p><h2>途中台词（{len(X)} 句）</h2>{lines(cur, X, mark=marker(cur))}<h2>字条（{len(T(f))} 张）</h2>', 1)
    page(cur, "猫女的台词与字条", b, B + [("", "猫女的台词与字条")])
def intelligence():
    f = "main-game/archives/intelligence.tsv"; cur = url(f); D = {tail(r): r for r in T(f)}; L = sorted((k for k in D if re.fullmatch(r"Location\d+", k) and "LocationDescription" + k[8:] in D), key=lambda k: int(k[8:])); b = f'<h1>哥谭情报<span class="en">Gotham Intelligence</span></h1><p class="note">发现地标与涂鸦后解锁的介绍，共 {len(L)} 篇。</p>'
    for k in L: d = D["LocationDescription" + k[8:]]; a = aid(D[k]["id"]); put(D[k], cur, a); put(d, cur, a); b += f'<h3 id="{a}">{tx(D[k]["zh"])}<span class="en">{tx(ttl(D[k]["en"]))}</span></h3>{pic(cur, f"{G}/intel", k[8:], "itp")}{para(d["zh"], d["en"])}'
    page(cur, "哥谭情报", b, B + [("", "哥谭情报")])
def chronicle():
    f = "main-game/archives/spirit-of-arkham.tsv"; cur = url(f); D = OrderedDict(); m = marker(cur); b = '<h1>阿卡姆编年史<span class="en">Spirit of Arkham</span></h1><p class="note">扫描岛上石碑后播放的留言，共 24 段，按编号排列。</p>'
    for r in T(f): D.setdefault(re.search(r"Cypher(\d+)", r["id"], re.I)[1], []).append(r)
    for k in sorted(D): h = [r for r in D[k] if not r["speaker"]]; [put(r, cur, "c" + k) for r in h]; b += f'<h3 id="c{k}">{tx(h[0]["zh"])}<span class="en">{tx(h[0]["en"])}</span></h3>' + lines(cur, [r for r in D[k] if r["speaker"]], mark=m)
    page(cur, "阿卡姆编年史", b, B + [("", "阿卡姆编年史")])
def riddles():
    cur = f"{G}/riddles.html"; A = {r["id"]: r["answer"] for r in rd(GP / "riddle-answers.tsv")}; R = OrderedDict((r["id"], r) for r in T("main-game/archives/riddles.tsv")); RG = REGION[G]; area = lambda i: re.split("[/_]", i)[1]; num = lambda r: int(re.split("[/_]", r["id"])[-1])
    b = f'<h1>谜语<span class="en">Riddles</span></h1><p class="note">谜语人留在{ {"knight": "哥谭", "asylum": "阿卡姆岛", "city": "阿卡姆之城", "vr": "各关"}[G] }各处的谜语，共 {len(A)} 条。找到谜面所指之物并扫描，即可解开。谜底来源：{ {"knight": "多家英文", "asylum": "一家英文", "city": "两家", "vr": "一家英文"}[G] }攻略。</p>'; n = 0
    for k, t in RG:
        X = sorted((r for i, r in R.items() if area(i) == k), key=num); b += f'<h2 id="{k}">{t}（{len(X)}）</h2>{pic(cur, "areas", k, "arp ar2") if G == "knight" else ""}'
        for r in X: n += 1; put(r, cur, aid(r["id"])); b += f'<div class="rid" id="{aid(r["id"])}">{pic(cur, f"{G}/riddles", "_".join(r["id"].split("/")[1:]), "rdp")}{tx(r["zh"])}<span class="en">{tx(r["en"])}</span><details><summary>查看谜底</summary><p class="a">{tx(A[r["id"]])}</p></details></div>'
    assert n == len(A); page(cur, "谜语", b + (cityriddles(cur) if G == "city" else ""), B + [("", "谜语")])
def cityriddles(cur, h="h2"):
    """《阿卡姆之城》谜语机的五条谜语，和各种收集品的谜语式提示"""
    D = {r["id"]: r for r in T(M + "gameplay/riddler-challenges.tsv")}; E_, Z = "GFxUI/Enygma/", "RIDDLER/Grid/"; b = f'<{h} id="enigma">谜语机（5）</{h}><p class="note">谜语人的谜语机给出的谜语，谜底出自游戏。</p>'
    for i in "12345":
        q, a = D[f"{E_}R{i}_QUESTION"], D[f"{E_}R{i}_ANSWER"]; [put(r, cur, "enigma") for r in (q, a, D[f"{E_}Riddle{i}"])]
        b += f'<div class="rid">{tx(q["zh"])}<span class="en">{tx(q["en"])}</span><details><summary>查看谜底</summary><p class="a">{tx(a["zh"])}<span class="en">{tx(a["en"])}</span></p></details></div>'
    X = OrderedDict()
    for k, r in D.items():
        if k.startswith(Z) and k.endswith("Desc"): q = D[k[:-4]]; [put(x, cur, "hints") for x in (q, r)]; X.setdefault((q["zh"], q["en"]), []).append(r)
    b += f'<{h} id="hints">收集目标的提示（{sum(map(len, X.values()))}）</{h}><p class="note">谜语人方格中，各类收集目标所附的提示。</p><dl class="f who gear">' + "".join(f'<dt>{tx(z)}<span class="en">{tx(e)}</span></dt><dd>' + "".join(f'<p>{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>' for r in L) + "</dd>" for (z, e), L in X.items()) + "</dl>"
    return b
def showcase():
    cur = f"{G}/showcase.html"; R = T("main-game/archives/showcase.tsv"); S = {tail(r): r for r in R if r["scene"] == "GFxUI/Showcase"}; K = {tail(r): r for r in R if r["scene"] == "GFxUI/CONCEPT"}; V = {tail(r): r for r in R if r["scene"] == "GFxUI/AutoVista"}
    skin = lambda m: bool(re.search(r"SKIN|BATSUIT|皮肤|战衣", S[m]["en"] + S[m]["zh"])); who = [(m, k) for k, p in P.items() for m in p["models"]]; veh = OTHER["车辆机器"]
    sec = [("p", "人物", [(m, k) for m, k in who if N[k]["cat"] == "有名有姓" and not skin(m)]), ("g", "群众", [(m, k) for m, k in who if N[k]["cat"] == "群众"]), ("v", "车辆和机器", [(m, "") for m in veh if not skin(m)]), ("o", "动物和幻觉", [(m, "") for m in OTHER["动物和幻觉"]]), ("s", "皮肤和战衣", [(m, k) for m, k in who if skin(m)] + [(m, "") for m in veh if skin(m)])]
    assert sum(len(x[2]) for x in sec) + len(OTHER["界面标题"]) == len(people.model_keys(G))
    c = [k for k in K if not k.lower().endswith("_desc")]; sec2 = [(i, t, "".join(card(cur, S, m, k, True) for m, k in X), len(X)) for i, t, X in sec] + [("c", "概念图", "".join(card(cur, K, k, "", True) for k in c), len(c))]
    v = [k for k in V if not re.search(r"_?BodyText\d*$", k)]; h = ""
    for k in v:
        a = aid(V[k]["id"]); X = [V[x] for x in V if re.fullmatch(re.escape(k) + r"_?BodyText\d*", x)]; [put(r, cur, a) for r in [V[k]] + X]; h += f'<div id="{a}"><b>{tx(V[k]["zh"])}</b><span class="en">{tx(V[k]["en"])}</span>' + "".join(f'<p>{tx(x["zh"])}<span class="en">{tx(x["en"])}</span></p>' for x in X) + "</div>"
    sec2.append(("b", "蝙蝠车和装备讲解", h, len(v)))
    b = '<h1>图鉴<span class="en">Showcase</span></h1><p class="note">收录游戏“展示”菜单中角色、车辆模型与概念图，点击概念图可看大图。点击人名可进入人物页。</p>' + "".join(f'<h2 id="{i}">{t}（{n}）</h2><div class="gal">{h}</div>' for i, t, h, n in sec2); page(cur, "图鉴", b, B + [("", "图鉴")])
def bgconcept():
    """《黑门监狱》：概念图 18 张，过场画面 29 张（库门那场三种版本共用一张）"""
    f = M + "archives/concept-art.tsv"; cur = url(f); I = {r["id"]: r for r in T(f)}; used = set(); b = '<h1>概念图与过场画面</h1><p class="note">点击图片查看大图。</p><h2 id="art">概念图（18）</h2><div class="gal">'
    cell = lambda a, d, k, X, more="": f'<div id="{a}"><a href="{rel(cur, f"images/{d}/{k}.webp")}">{pic(cur, d, k, "cp")}</a>' + "".join(f'<b>{tx(r["zh"])}</b><span class="en">{tx(ttl(r["en"]))}</span>' for r in X) + more + "</div>"
    for n in sorted(PICS["blackgate/concept"]):
        r, u = I[f"UI_ART_{n}_NAME"], I[f"UI_ART_{n}_UNLOCK"]; used |= {r["id"], u["id"]}; [put(x, cur, "p" + n) for x in (r, u)]; z, e = (tx({**u, k: u[k].replace("：\\n", "：").replace("\\n", " ")}[k]) for k in ("zh", "en")); b += cell("p" + n, "blackgate/concept", n, [r], f'<p>{z}<span class="en">{e}</span></p>')
    L = bgmovies(); b += f'</div><h2 id="movies">过场画面（{len(L)}）</h2><div class="gal">'
    for n, X, a, r in L: used |= {x["id"] for x in X}; [put(x, cur, "m" + n) for x in X]; b += cell("m" + n, "blackgate/movies", n, X, f'<p><a href="{rel(cur, url(a))}#{aid(r["id"])}">查看对白 ›</a></p>' if a else "")
    page(cur, "概念图与过场画面", b + "</div>" + terms(cur, "其他文字", [r for r in T(f) if r["id"] not in used], "", (), "t-rest"), B + [("", "概念图与过场画面")])
def conceptpage():
    if G == "blackgate": return bgconcept()
    """概念图：一张一格，点开看大图；其余提示文字放最后"""
    f = "main-game/archives/concept-art.tsv"; cur = url(f); H = {int(x): x for x in PICS[f"{G}/concept"]}; D = OrderedDict(); [D.setdefault(int(tail(r)), []).append(r) for r in sorted((r for r in T(f) if tail(r).isdigit() and int(tail(r)) in H), key=lambda r: int(tail(r)))]; R = [r for X in D.values() for r in X if r["zh"] == X[0]["zh"]]; b = f'<h1>概念图</h1><p class="note">共 {len(D)} 张，点击查看大图。</p><div class="gal">'
    for n, X in D.items(): r = X[0]; [put(x, cur, f"p{n}") for x in X]; b += f'<div id="p{n}"><a href="{rel(cur, f"images/{G}/concept/{H[n]}.webp")}">{pic(cur, f"{G}/concept", H[n], "cp")}</a><b>{tx(r["zh"])}</b><span class="en">{tx(r["en"])}</span></div>'
    page(cur, "概念图", b + "</div>" + terms(cur, "解锁提示", [r for r in T(f) if r not in R], "", (), "t-rest"), B + [("", "概念图")])
STORY = {"knight": ("gotham-stories", "哥谭故事", "Gotham City Stories"), "city": ("arkham-city-stories", "阿卡姆之城故事", "Arkham City Stories")}
def gothams(): R = {tail(r): r for r in T(f"main-game/archives/{STORY[G][0]}.tsv")}; return R, sorted(k[:2] for k in R if k.endswith("_a"))
def gotham_index():
    """短篇故事：一作一页，一篇一节，默认收起"""
    cur = f"{G}/stories/index.html"; R, L = gothams(); marker(cur); b = f'<h1>{STORY[G][1]}<span class="en">{STORY[G][2]}</span></h1><p class="note">解开谜语后可在资料库中阅读的短篇，共 {len(L)} 篇，点击标题展开。</p>'
    for k in L:
        t = R[k + "_a"]; X = [R[f"{k}_{s}"] for s in ("b", "b1", "b2") if f"{k}_{s}" in R]; [put(r, cur, "s" + k) for r in [t] + X]; z, e = ["\\n".join(x[y] for x in X) for y in ("zh", "en")]
        cut = lambda s, h: s[len(h):] if s.startswith(h + "\\n") else s  # 正文第一行重复标题的去掉；要整行都是标题，人名开头的正文不能动
        b += f'<h2 id="s{k}" data-shut>{int(k)}　{t["zh"]}<span class="en">{ttl(t["en"])}</span></h2>{pic(cur, "stories" if G == "knight" else f"{G}/stories", k, "stp")}{para(cut(z, t["zh"]), cut(e, t["en"]))}'
    page(cur, STORY[G][1], b, crumb=B + [("", STORY[G][1])])
CHAR = OrderedDict([("", "蝙蝠侠"), ("ROBIN", "罗宾"), ("NIGHTWING", "夜翼"), ("CATWOMAN", "猫女"), ("AZRAEL", "死亡天使"), ("DLCHARLEYQUINN", "哈莉·奎茵"), ("DLCBATGIRL", "蝙蝠女"), ("DLCREDHOOD", "红头罩")])
AR = "main-game/gameplay/ar-challenges.tsv"
def challenges():
    if "ar" not in _c:
        D = {}
        for r in T(AR):
            m = re.fullmatch(r"(\d+)_(.*)", tail(r))
            if m: D.setdefault(m[1], {})[m[2]] = r
        ok = lambda v: (t := v.get("Title") or v.get("TitleMC") or v.get("TItleMC")) and not re.search(r"DLC TEST|^TEST|^TEMP", t["en"], re.I)
        _c["ar"] = {k: v for k, v in sorted(D.items()) if ok(v)}; _c["ar-dev"] = [r for v in D.values() if not ok(v) for r in v.values()]
    return _c["ar"]
def ctitle(d): return d.get("Title") or d.get("TitleMC") or d.get("TItleMC")
ARKIND = OrderedDict([("0", "102 201 204 503"), ("1", "103 104 109 202 601 618 619 620 623 625 701 703 705 706 707 710 712 713 715 716 717 718 721 723 724 813 814 815"), ("2", "203 205 507 615 616 617 624 626 702 704 708 709 711 714 719 720 722 725 726 816"), ("3", "302 303"), ("4", "402 404 407 423 425 426 801 802 803 804 805 806 807 808 809 810 811 812 818 819 820 822"), ("5", "304 501 502 504 505 506 510 513 823"), ("6", "301 406 602 821"), ("8", "901 902 903")])  # 类型代号（游戏里的）→ 挑战编号；游戏没写哪个归哪类，看简介和目标归的
def challenge(i, cur):
    """一个挑战：标题、简介、目标、解锁条件等，放在合页里，默认收起"""
    D = challenges(); d = D[i]; t = ctitle(d); g = {}; [put(r, cur, "c" + i) for r in d.values()]
    for k, r in d.items():
        m = re.fullmatch(r"Goal_(\d)(?:_(\w+))?", k)
        if m: g.setdefault(m[2] or "", {})[m[1]] = r
    if len(g) > 1 and "" in g:  # 没标角色的那组属于主角：其他角色都单独标了，缺谁就是谁（跟简介里点名的一致）；725 全标了，主角是哈莉
        q = [c for c in CHAR if c and c not in g] + ([] if "BATMAN" in g else ["BATMAN"]); assert len(q) == 1 or i == "725", (i, q); g = {**({q[0]: g[""]} if q else {"": g[""]}), **{c: v for c, v in g.items() if c}}
    g = {("" if c == "BATMAN" else "*" if c == "" and i == "725" else c): v for c, v in g.items()}
    CH_ = {"*": "哈莉·奎茵（默认）", **CHAR}; first_ = next(iter(g), ""); assert set(g) <= set(CH_), (i, g.keys()); cell = lambda r: f'<td>{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></td>' if r else "<td></td>"; b = f'<h3 id="c{i}" data-shut>{t["zh"]}<span class="en">{ttl(t["en"])}</span></h3>' + (f'<img class="arp" src="{rel(cur, f"images/ar/{i}.jpg")}" alt="" loading="lazy">' if i in ARPIC else "") + (f'<p class="bi">{tx(d["Description"]["zh"])}<span class="en">{tx(d["Description"]["en"])}</span></p>' if "Description" in d else ""); one = len(g) == 1; has = [x for x in "123" if any(x in v for v in g.values())]
    if "Characters" in d: b += f'<p class="note">角色：{tx(d["Characters"]["zh"])}<span class="en">　{tx(ttl(d["Characters"]["en"]))}</span></p>'
    if g: b += '<div class="scroll"><table class="goal"><tr>' + ("" if one else "<th>角色</th>") + "".join(f"<th>目标{h}</th>" if len(has) > 1 else "<th>目标</th>" for x, h in zip("123", "一二三") if x in has) + "</tr>" + "".join(f'<tr>{"" if one else f"<td>{CH_[c]}</td>"}{"".join(cell(g[c].get(x)) for x in has)}</tr>' for c in sorted(g, key=lambda c: (c != first_, list(CH_).index(c)))) + "</table></div>"
    for l, p in (("解锁条件", r"Lock"), ("超出部分的计分", r"Rival"), ("完成后的说明", r"Debrief"), ("失败提示", r"Failure")):
        X = [r for k, r in d.items() if k.startswith(p) and r["zh"] != d.get("Description", {}).get("zh")]
        if X: b += f'<h4>{l}</h4><ul class="bi">{pairs(X)}</ul>'
    return b
def challenge_index():
    cur = f"{G}/challenges/index.html"; D = challenges(); X = {tail(r): r for r in T(AR) if r["scene"] == "ARChallenges/Category"}; [done(r) for r in X.values()]; K = [i for v in ARKIND.values() for i in v.split()]; assert sorted(K) == sorted(D), ("挑战没归类或重了", set(K) ^ set(D))
    both = lambda r: f'<p class="bi">{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>' if r else ""
    b = f'<h1>AR 挑战<span class="en">AR Challenges</span></h1><p class="note">共 {len(D)} 个，点击名称展开。类型名与说明出自游戏，各挑战所属类型由本站依内容归类。</p>'
    for k, v in ARKIND.items(): b += f'<h2 id="k{k}">{X[k]["zh"]}<span class="en">{ttl(X[k]["en"])}</span>（{len(v.split())}）</h2>{both(X.get("Description_" + k))}' + "".join(challenge(i, cur) for i in v.split())
    b += '<h2 id="other" data-shut>其他类型说明</h2><p class="note">游戏文件中另有以下类型，未标明包含哪些挑战。</p>' + "".join(f'<h4>{X[k]["zh"]}<span class="en">　{ttl(X[k]["en"])}</span></h4>{both(X.get("Description_" + k))}' for k in sorted((k for k in X if k.isdigit() and k not in ARKIND), key=int))
    page(cur, "AR 挑战", b, crumb=B + [("", "AR 挑战")])
_n = {}
for l in """操作提示 HelpText ThugEatingPlants|教学 Tutorial|按键提示 Buttonpress Prompt PromptWords|失败提示 DeathTips Fail_Screen|读盘提示 Tips LoadBmSTip LoadCombatTip LoadPredBMTip LoadPredCWTip LoadPredNWTip LoadPredRoTips LoadBGTips LoadPredTip LoadFFCTip|装备说明 Gadgets|装备操作 GadgetHelp|装备选择栏 GadgetSelect|远程黑客装置 RHD|干扰器 Disruptor|蝙蝠车武器 BatmobileWeapons|蝙蝠车 Batmobile Vehicles|升级说明 Upgrade|升级提醒 Upgrades GauntletUpgrade|格斗招式 CombatMoves|格斗结算 CombatFlow|猎手击倒 PredatorTakedowns|经验结算 XPSummary|扫描说明 Detective|犯罪现场 CrimeScene|哈莉视角提示 PsychosisLabels|哈莉的疯念头 PsychosisRandomThoughts PsychosisThoughts|地图标记 MapIcon|地图界面 Map|地点名 MapLoc|区域名 LevelDesc|蝙蝠车挑战 BatmobileChallenge|皮肤名 CharSelect Charselect Skins|抬头显示 HUD Hud ModularHud|取证扫描 Scanner PhotoScan|蝙蝠扫描仪 BatScanner|破解密码 PasswordCracker|密码（靠字母拼，留英文） Passwords|追踪信号 Tracking|监控录像 VidSurv|视频通话 VideoOverlay|语音合成器 VoiceSynthMiniGame|小型解谜 Minigame MadHatterBomb MadHatterMinigame|谜题中的单词 Sequencer_PuzzleFake Sequencer_PuzzleReal|剧情中的屏幕 InGame|下载进度 Download DownloadProgress|DLC 信标 ContentBeacons|黑客入侵 Hacking ControlHack|抢劫 Robbery|可破坏物 Breakables|距离警告 Error|爆炸装置难度 Side_Stories|任务目标 Objectives Objectives_GS_DLC NoLocationObjective|剧情引语和简介 Synopsis|故事简介 Story|游戏说话人 NAMES NAMES_CUSTOM NAMES_SPECIAL NAMES_STATIONS|人名 CharacterNames Tapes|主菜单和设置 Menu|通用界面 UI|任务选择 MissionWheel|拍照模式 PhotoMode|统计 Statistics|弹窗 PopUpMsg|页面标题 ScreenTitle|开始画面 FrontEnd|月份 Months|失败画面 GameOver|过场视频 Movie|片头字幕 IntroCredits|通用 Global|暂停菜单 Backscreen|支线提示 SideStory|难度说明 DifficultyInfo|读盘 Loading|进度 Progress|剧情章节菜单 ArkhamEpisodes|存档 TRC Save|DLC 提示 DLC|结局 Ending|设置说明 ToolTip|键盘按键 KeyboardControls|手柄按键 Controller Controller_Batmobile Controls Device|键名 Keypad Keys KeysShort Tags|启动器 BmLauncher|自动运行 AutoRun|安装程序 Installer|性能测试 Benchmark|WB 账号 WBID WBPlay|WB 活动 Events|WB 奖励 Rewards|WB 解锁 Unlocks|按键动作 ControllerTags_Sony ControllerTags_Xbox|语音口令 Test General|成就名 Achievements_Name|成就说明 Achievements_Description|谜语人挑战 Riddler|挑战详情 Details|可用角色 Playable|展示 Showcase CONCEPT Concepts Gallery AutoVista|档案界面 Bios|哥谭故事 ArkhamCityStories|谜语 NotRevealed""".split("|"):
    a, *k = re.split(r" (?=[A-Z])", l); [_n.__setitem__(x, a) for y in k for x in y.split()]
MW = {"APC": "装甲运兵车", "ARChallenge": "AR挑战", "DLC1": "DLC 占位", "Default": "通用", "GCPD": "警局公告板", "Game": "游戏进度", "KnightFall": "骑士陨落协议", "Prometheus": "普罗米修斯（没做完的任务）", "Riots": "暴乱", "Scarecrow": "稻草人", "Summary": "总结", "Tutorial": "教学", "UI": "任务面板"}
_a = {"HelpText": "操作提示", "ButtonPress": "按键提示", "Tutorial": "教学", "CrimeScene": "犯罪现场", "GadgetExplanation": "装备说明", "Investigate": "扫描画面", "Items": "物件", "Scenery": "环境", "People": "人", "Batstuff": "蝙蝠侠的东西", "Trails": "追踪线索", "WHISKEY": "追踪线索", "Challenge": "挑战名、说明和目标", "Frontend": "开始画面", "Bio": "人物档案界面", "UI_MiscMovies": "屏幕和弹出文字", "ArmoredBatman": "装甲蝙蝠侠", "TRC": "存档", "Demo": "弹窗", "Presence": "在线状态", "Presence_Challenge": "在线状态", "Presence_Story": "在线状态", "Ripple": "启动器", "Error": "报错", "Device": "存储设备", "General": "存档", "Objectives": "目标界面", "Map": "地图界面"}
_sign = {"Admin": "阿卡姆老宅", "Caves": "洞穴", "Cells": "监狱", "Gardens": "植物园", "Generic": "通用", "Max": "强化治疗区", "Medical": "医疗大楼", "OW": "阿卡姆岛室外", "Visitor": "访客中心"}
def sect(sc):
    if G in ("blackgate", "vr", "shadow"): return sc
    if G == "city": return sect_city(sc)
    if G == "origins": return sect_origins(sc)
    if G != "asylum": return sect_knight(sc)
    if sc.startswith("目标 "): return f"第 {sc[5]} 章的目标"
    f, s = sc.split("/", 1)
    if f == "Achievements": return "成就"
    if f == "Signs": return _sign[s]
    if f == "Objectives": return "目标提示"
    if f.startswith("DLC"): return "追加的挑战地图"
    if re.match(r"(Admin|Cave|Cells|Garden|Max|Medical|Overworld)_|Tutorial$|IVY$", f): return "教学"
    if f == "Xbox" and s == "UI": return "存档"
    if f == "PC" and s == "UI": return "电脑版提示"
    return _a.get(s) or _n[s]
_org = {}
for l in """数据库界面 Database|哥谭情报界面 GothamIntelligence|案件档案 CrimeScenes Billboard DBCrimeReportCSI OngoingInvestigation CaseFiles|案件里的证据 BillboardData|最高通缉 MostWanted|楼层 FloorNames|韦恩科技 WayneTech WayneTechPrompt|招式和装备名 AbilityNames|证据名 Evidence|环境扫描 EnvScanner|通讯塔和中继器 Enigma|黑暗骑士系统 DarkKnight|挑战模式的解锁提示 ChallengeMode|格斗训练 CombatTraining|经验值 XPMisc|猎手训练 PersonalTraining|选择战衣 BatSuitSelect|解锁提示 Profiles TAPES Theme UpgradeText WeaponCache IOSCompanion|暂停菜单 PM_MainMenu|商店 Store ItemDescription ItemName FirstPartyConsumable BlindBox Consumable|主题 Themes|手柄屏幕 LAM Gusto DRCCalibration|游戏内聊天和邮箱 IGS|每日消息 MOTD multiplayer|章节简介 Desc Story|收集品 MapDLCF AnarkyTag|人名 characters|目标 ObjectiveText|消耗品 Consumables|自定义外观 CustomisationMenuPrompt Customistation CustomisationMenuTitle Appearance None Popup|阵亡画面 DeathScreen Obituaries|比赛结算 EndGameOutro EndGameReview Scoreboard|得分事件 ExperienceEventText GameplayAwards|超级反派和英雄选拔 HeroLottery SuperVillainNotification|菜单 ListBoxMenuTitle MainMenu OptionsStepper Spectate SpectatorCam|配装 Loadout LoadoutBreadcrumb|目标标记 ObjectiveMarkers PlayerIFFText|等级 PlayerLevel|按钮 ButtonLabel|按钮说明 ButtonTooltip ButtonToolTip|操作方案 ControlSchemes|网络 Network|报错 Installing StateTransitionError IncorrectDiscText IncorrectDiscTitle|角色类型 Archetype|头部装备 FaceGear|脸部彩绘 FacePaint|胡子 FacialHair|发型 Hair|英雄皮肤 HeroSkin|装备 Item|下装 Lower|罩衣 Overlays|纹身 Tattoo|上装 Upper|武器 Weapon|武器皮肤 WeaponSkin""".split("|"):
    a, *k = re.split(r" (?=[A-Za-z])", l, maxsplit=1); [_org.__setitem__(x, a) for x in k[0].split()]
def sect_origins(sc):
    f, s = sc.split("/", 1)
    if s.startswith("Sequencer"): return "破解用的词"
    if f == "SDGFxUI" and s == "Store": return "商店"
    if f in ("TutorialVideos", "IndoctrinationVideos", "SDDeathScreenTips", "SDLoadingScreenTips", "LobbyMapInfo"): return {"TutorialVideos": "教学视频", "IndoctrinationVideos": "加入帮派时的视频", "SDDeathScreenTips": "阵亡提示", "SDLoadingScreenTips": "读盘提示", "LobbyMapInfo": "地图介绍"}[f]
    if f == "BmGame": return "击杀方式" if s.startswith(("RDmg", "RDamage")) else "观战镜头" if s == "ArenaCams" else "比赛通告和目标标记"
    if s.startswith("Load") and s not in ("Loading", "Loadout", "LoadoutBreadcrumb"): return "读盘提示"
    return _org.get(s) or _city.get(s) or _n[s]
_city = {}
for l in """人名 CopName|案件：AR训练 ARTraining|案件档案的其他文字 Progress/FreezeCluster Progress/IceBergCops Progress/SideMission|案件档案 Progress/Azrael Progress/Bane Progress/Bullies Progress/DeadShot Progress/Hush Progress/Mad_Hatter Progress/Nora Progress/Zsasz Progress/Riddler|地图标注 MapOverlays|通关后的读盘提示 LoadCh9Tip|读盘提示 LoadDLCJokerTip|取证扫描 DroneScanning Trails|直升机扫描 HelicopterScan|机械守卫扫描 RobotScan|谜语人挑战界面 Enygma|体能挑战 BatChal|谜语人的收集目标 Grid|挑战目标 Goals|挑战名、说明和界面 GFxUI/Challenge|追加的挑战地图 Challenge|排行榜 Leaderboard|联机 LiveLan Lobby|战役 MapMenu|调整项 Modifiers|破解用的词 Sequencer_Cameo Sequencer_DeadshotFake Sequencer_DeadshotReal Sequencer_MuseumReal Sequencer_OWReal Sequencer_PuzzleTyReal Sequencer_PuzzleReal Sequencer_PuzzleFake Sequencer_SecretMunReal Sequencer_SideReal Sequencer_SteelReal Sequencer_UnderFake Sequencer_UnderReal Sequencer_Bomb Sequencer_OW|符号扫描 GFxUI/Azrael|急冻人战的分析画面 Boss|剧情中的屏幕 CinematicOverlay CutScenes UI_MiscMovies CH3_MUSEUM_A1_BM_FREEZESUIT TVMOVIE|证物标签 EvidenceLabel|电台扫描 RadioScanner|追踪萨斯 GFxUI/Zsasz|菜单 Menus Options TabMenu Titles|菜单说明 MenusDesc|章节简介 DESC|字幕卡 Huds Title1|存档 General|报错 Error|概念图 Concepts|概念图提示 Gallery""".split("|"):
    a, *k = re.split(r" (?=[A-Z])", l); [_city.__setitem__(x, a) for y in k for x in y.split()]
def sect_city(sc):
    f, s = sc.split("/", 1); return _city.get(sc) or _city.get(s) or _n[s]
def sect_knight(sc):
    f, s = sc.split("/", 1)
    if f == "MostWanted": return MW.get(re.sub(r"^DLC\d$", "DLC1", s)) or MW["Default"]
    if f == "ARChallenges" and s in ("General", "UI"): return "挑战界面"
    if f == "VoiceRecog": return "语音口令"
    if f == "PC" and s in ("Error", "Prompt", "UI"): return "电脑版提示"
    return _n[s]
KIND = re.compile(r"(.*?)_?(Title|title|Desc|desc|Info|info|Description|Controls\d+|mini)(_\d+)?$")
def pair_asylum(r, titled):
    if G == "shadow":
        t = tail(r); m = re.fullmatch(r"(.*?)_?(title|name|header|desc|description|info|details|tut)(_\w*|\.\w+)?", re.sub(r"(achievement)_(name|desc)_(\w+)|(.*scan)(header|info)_(.*)", lambda m: f"{m[1]}_{m[3]}_{m[2]}" if m[1] else f"{m[4]}_{m[6]}_{'title' if m[5] == 'header' else 'desc'}", t), re.I); s = m and m[2].lower()
        return (m[1].lower() + (m[3] or ""), "title" if s in ("title", "name", "header") else "ctl" if s == "tut" else "desc") if m else (t, "title")
    if G == "vr":
        i = r["id"].split("/"); return ("/".join(i[:-1]), i[-1].lower()) if i[-1] in ("TITLE", "DESC") else (r["id"], "title")
    if G == "blackgate":
        m = re.fullmatch(r"(.*?)(?:_POPUP)?_(TITLE|NAME|AQUIRED|FOUND|DESCRIPTION\w*|HOWTO\w*|UNLOCK)", tail(r)); s = m and m[2]
        return m and (m[1], "title" if s in ("TITLE", "NAME", "AQUIRED", "FOUND") else "desc" if s.startswith("DESC") else "ctl")
    """疯人院：没带后缀的那行是说明（另有 xxx_title 是名字）；挑战目标的名字和说明写法不一样"""
    k = tail(r); m = re.fullmatch(r"pred_?goal(desc)?_(\d+)", k, re.I)
    if G != "asylum": return None
    if m: return "goal" + m[2], "desc" if m[1] else "title"
    if (r["scene"], k) in titled: return k, "desc"
FIND = '<script>q.oninput=()=>{const v=q.value.trim().toLowerCase();let a=0;document.querySelectorAll("section,main .sec").forEach(s=>{let c=0;s.querySelectorAll("tr").forEach(t=>{const h=!v||t.textContent.toLowerCase().includes(v);t.hidden=!h;c+=h});s.hidden=!c;if(v&&c&&"open" in s)s.open=true;a+=c});none.hidden=!!a};if(location.hash.startsWith("#q=")){q.value=decodeURIComponent(location.hash.slice(3));q.oninput()}</script>'  # 页内筛选；地址带 #q=文字 的进来就筛好
def syspage():
    """菜单、按键、启动器、账号、报错合成一页，每类一节，默认收起"""
    cur = f"{G}/menus.html"; X = [c for c in C if PLACE.get(c["file"]) == cur]
    b = f'<h1>菜单与系统文字</h1><p class="note">共 {sum(int(c["lines"]) for c in X):,} 条，点击标题展开。相同内容仅列一次，灰色方框表示按键图标的位置。</p><input class="find" id="q" type="search" placeholder="仅在本页筛选" aria-label="筛选这一页"><p class="note" id="none" hidden>这一页没有。</p>' + "".join(terms(cur, c["title"], T(c["file"]), "", (), "t-" + Path(c["file"]).stem, True) for c in X) + terms(cur, "资料库和挑战的界面文字", [r for f in PLACE if PLACE[f] != cur for r in T(f) if not isdone(r) and r not in _c.get("ar-dev", ()) and "TEMP" not in r["en"]], "", (), "t-library", True) + FIND
    page(cur, "菜单与系统文字", b, B + [("", "菜单与系统文字")])
SECFIRST = "装备说明|升级说明|格斗招式|猎手击倒|招式和装备名|扫描说明|教学|操作提示|挑战名、说明和界面|挑战名、说明和目标|挑战目标|战役|调整项|地点名|区域名|任务目标|读盘提示|失败提示".split("|")  # 界面页的小节：有说明的在前
SECLAST = "远程黑客装置|干扰器|装备操作|装备选择栏|按键提示|升级提醒|韦恩科技|经验结算|格斗结算|经验值|挑战模式的解锁提示|联机|排行榜|皮肤名|选择战衣|DLC 信标|下载进度|可破坏物|抢劫".split("|")  # 按钮和提示在后
def terms(cur, title, R, note, cr, inside="", find=False):
    """查词表（inside：只要正文，折叠着放进 DLC 总览，锚点用这个前缀）：按界面位置分节；名称、说明、操作拆成几行的拼回一行；一样的只列一次"""
    S = OrderedDict()
    same = {(r["scene"], r["zh"]) for r in R if tail(r) == "Description"}
    for r in R:
        if tail(r) == "Hint" and (r["scene"], r["zh"]) in same: put(r, cur, "=" if find else inside or "="); continue  # 成就的提示跟说明一样
        S.setdefault(sect(r["scene"]), []).append(r)
    lib = inlib() if not inside or cur.endswith("/menus.html") else {}; hit = lambda r: (G, r["zh"], r["en"]) in lib; [put(r, *lib[G, r["zh"], r["en"]]) for r in R if hit(r)]
    b, L = "", []; titled = {(r["scene"], tail(r)[:-6]) for r in R if tail(r).lower().endswith("_title")}; named = {(r["scene"], m[1]) for r in R if (m := KIND.match(tail(r))) and m[2].lower() == "title" and not m[3]}  # 名字叫 xxxTitle、说明就叫 xxx 的
    rank = lambda k: (0, ("教学", "操作提示").index(k)) if k in ("教学", "操作提示") and cur.endswith("/hints.html") else (1, SECFIRST.index(k)) if k in SECFIRST else (3, SECLAST.index(k)) if k in SECLAST else (2, 0)
    for t, X in sorted(S.items(), key=lambda q: (0, q[0]) if re.match(r"第 \d 章|可选的载具", q[0]) else (*rank(q[0]), 0 if G == "shadow" else -len(q[1]))):
        E, seen, h, n = OrderedDict(), set(), "", 0
        for r in X:
            put(r, cur, "=" if find else inside or "=")
            m = KIND.match(tail(r)); k, w = pair_asylum(r, titled) or ((m[1] + (m[3] or ""), m[2].lower()) if m and (m[1] or G == "asylum" and "/" in r["scene"]) else (tail(r), "title")); w = "desc" if (r["scene"], tail(r)) in named and k == tail(r) else "title" if w == "mini" else "desc" if w in ("desc", "info", "description") else "ctl" if w.startswith("controls") else w
            e = E.setdefault((r["scene"], k), {}); e.setdefault(w, []) if w == "ctl" else None
            if w == "ctl": e[w].append(r)
            elif w not in e: e[w] = r
            elif e[w]["zh"] != r["zh"]: E[(r["scene"], tail(r), r["id"])] = {"title": r}  # 键要独一份，否则会盖掉前一条
        if "人名" in title:
            import tree
            rk = {k: n for n, k in enumerate(k for L_ in tree.groups().values() for k in L_)}; z_ = lambda e: (e.get("title") or e.get("desc"))["zh"]; E = OrderedDict(sorted(E.items(), key=lambda x: (rk.get(BYSP.get(z_(x[1])) or PROSE().get(z_(x[1])), 999), py(z_(x[1])))))
        for e in E.values():
            if ("title" not in e or hit(e["title"])) and ("desc" not in e or hit(e["desc"])):  # 名字和说明资料栏里都有：只剩操作
                e.pop("desc", 0)
                if not e.get("ctl") or all(map(hit, e["ctl"])): continue
            def col(y):
                a = [f'<b>{tx(e["title"][y])}</b>' if "desc" in e and "title" in e else tx(e["title"][y])] if "title" in e else []
                return "<br>".join(x for x in a + ([tx(e["desc"][y])] if "desc" in e else []) + [tx(x[y]) for x in e.get("ctl", [])] if x)
            q = (col("zh"), col("en").lower())
            if q in seen or "ENTER BUG" in q[1].upper(): continue
            seen.add(q); n += 1; who = "人名" in title and (BYSP.get(q[0]) or PROSE().get(q[0])); h += f'<tr><td>{link(cur, f"people/{who}.html", q[0]) if who else q[0]}</td><td class="en">{col("en")}</td></tr>'
        if n: a = f"s{len(L)}"; L.append((a, t)); b += f'<section id="{a}"><h2>{t}（{n}）</h2><table class="term">{h}</table></section>'
    if inside: return "" if not L else f'<h2 id="{inside}" data-shut>{title}</h2>' + "".join(re.sub(r"</?section[^>]*>", "", x).replace("<h2>", "<h3>").replace("</h2>", "</h3>") if len(L) > 1 else re.sub(r"</?section[^>]*>|<h2>.*?</h2>", "", x) for x in [b])
    b = f'<h1>{title}</h1><p class="note">{note}相同内容仅列一次，灰色方框表示按键图标的位置。</p><input class="find" id="q" type="search" placeholder="仅在本页筛选" aria-label="筛选这一页"><p class="note" id="none" hidden>这一页没有。</p>' + b
    b += FIND
    page(cur, title, b, cr)
def table(f):
    cur = url(f); L, fam = family(f); R = [r for r in T(f) if not isdone(r) or part_of(f) != "main-game"]; c = TITLE[f]
    if G == "city" and f.endswith("riddler-challenges.tsv"): Y = {(r["zh"], r["en"]) for r in R if r["scene"] == "RIDDLER/BatChal"}; W = [r for r in R if r["scene"] == "GFxUI/Riddler" and (r["zh"], r["en"]) in Y]; [put(r, cur, "=") for r in W]; R = [r for r in R if r not in W]  # 体能挑战在文件里有两份
    if G == "vr" and f.endswith("gameplay/vehicles.tsv"):  # 七辆可选的载具配图，其余文字列在后面
        I = {r["id"]: r for r in R if r["id"].startswith("Vehicle/")}; [put(r, cur, "v" + r["id"].split("/")[1]) for r in I.values()]; b = f'<h1>载具</h1><h2 id="cars">可选的载具（7）</h2><div class="gal">'
        for n in "1234567": a, d = I[f"Vehicle/{n}/TITLE"], I[f"Vehicle/{n}/DESC"]; b += f'<div id="v{n}">{pic(cur, "vr/vehicles", n, "car")}<b>{tx(a["zh"])}</b><span class="en">{tx(ttl(a["en"]))}</span><p>{tx(d["zh"])}<span class="en">{tx(d["en"])}</span></p></div>'
        assert len(I) == 14; return page(cur, "载具", b + "</div>" + terms(cur, "其他文字", [r for r in R if r["id"] not in I], "", (), "t-rest"), crumbs(f))
    if G == "shadow" and f.endswith("gameplay/shop.tsv"):  # 商品配图，按摆放的位置分
        I = {r["id"].removeprefix("ui_shopitem_"): r for r in R if r["id"].startswith("ui_shopitem_")}; [put(r, cur, "p-" + k.rsplit("_", 1)[0]) for k, r in I.items()]; K = list(OrderedDict.fromkeys(k.rsplit("_", 1)[0] for k in I)); b = f'<h1>{c["title"]}</h1><p class="note">共 {len(K)} 件，买来装饰牢房用。</p>'
        for s_, h in (("desk", "桌面物品"), ("hangable", "悬挂物品"), ("poster", "墙面物品")):
            X = [k for k in K if k.startswith(s_ + "_")]; b += f'<h2 id="{s_}">{h}（{len(X)}）</h2><div class="gal">'
            for k in X: a, d = I[k + "_name"], I.get(k + "_desc"); b += f'<div id="p-{k}">{pic(cur, "shadow/shop", k, "th")}<b>{tx(a["zh"])}</b><span class="en">{tx(a["en"])}</span>' + (f'<p>{tx(d["zh"])}<span class="en">{tx(d["en"])}</span></p>' if d else "") + "</div>"
            b += "</div>"
        return page(cur, c["title"], b + terms(cur, "界面文字", [r for r in R if r not in I.values()], "", (), "t-rest"), crumbs(f))
    terms(cur, c["title"], R, "任务名称与步骤见各支线页面，此处收录其余内容。" if f.endswith("side-objectives.tsv") else "主线各章的任务目标与剧情引语见各章页面开头，此处收录其余内容。" if f == "main-game/gameplay/objectives.tsv" and G != "vr" else "", crumbs(f))
class Row(str): u = t = ""
def row(cur, u, t, n): x = Row(f"<div>{link(cur, u, t)}<i>{n}</i></div>"); x.u, x.t = u, t; return x
def sec(t, X, note=""): return "" if not X else f"<h2>{t}</h2>" + (f'<p class="note">{note}</p>' if note else "") + f'<div class="idx">{"".join(X)}</div>'
def fl(cur, L, w="句"): return [row(cur, url(x["file"]), short(x["title"]), f'{int(x.get("sum") or x["lines"]):,} {w}') for x in L]
def dlcs():
    d = OrderedDict()
    for x in C:
        if part_of(x["file"]) != "main-game": d.setdefault(part_of(x["file"]), []).append(x)
    return d
GOALS = {"dlc/a-matter-of-family": "SaveGordon CableCartHostage AccessAmusementPark DefuseBombFishEntrance LocateHostages SaveHostages FerrisWheelHostage GhostShipHostage MerryGoRoundHostage DefuseBombMegalodon GetInsideOilRig_Objective GS_HackableCrane_LookAt RobinSignal EnterBigTop DefeatJoker", "dlc/a-flip-of-a-coin": "TF_Main_01 TF_Main_Sub_01 TF_Main_02",
    "dlc/catwoman-pack": "CW2_Main_Ivy CW2_Sub_Gadgets CW2_Sub_Lair CW3_Main_Break_In_Storage CW3_Sub_Pickpocket CW3_Sub_Unlock_Vault CW3_Main_Break_In_Vault CW3_Main_Batman CW3_Main_Escape CW9_Main_Valuables CW9_Main_TwoFace CW9_Main_Loot",
    "dlc/cold-cold-heart": "CH1_WM_Main_StopMrFreeze CH1_WM_Sub_GetSuitBatCave CH2_WM_Sub_FindBoyle CH3_OW_Main_LocateMrFreeze CH3_OW_Sub_FindEvidence CH3_OW_Sub_FollowTrail CH3_OW_Sub_InvestigateDeal CH3_OW_Sub_InterogateThug CH3_OW_Sub_EnterGothCorp CH3_GC_Sub_LowerLevel CH3_GC_Sub_InvestigateGreenHouse CH3_GC_Main_DestroyTheIceWall CH4_OW_Sub_GoGetEESSuit Ch4_OW_Main_InterrogateLooseLips CH4_OW_Main_Get3Components CH4_OW_Sub_GettheComponents CH4_OW_Sub_Get2Components CH4_OW_Sub_GetComponent02 CH4_OW_Sub_Get1Components CH4_OW_Sub_GoBackToGothCorp CH5_GC_Sub_2SwitchToGo CH5_GC_Sub_1SwitchToGo CH5_GC_Sub_StartVentilation CH5_GC_Sub_SolveCrime CH5_GC_Main_ApprehendFreeze CH5_GC_Sub_Disable_CryoGenerator CH5_GC_Sub_Disable_CryoGenerator1Done CH5_GC_Sub_Disable_CryoGenerator2Done CH5_GC_Sub_TakedownFreeze CH5_GC_Sub_SaveFreeze"}  # 编号看不出先后的，照剧情排
def dlcintro(k):
    """游戏里没有简介的 DLC：(各段, 任务 → 一句话, 出处)，见 shared/introductions.txt"""
    m = re.search(rf"^\[{G}/{k}\]\n(.*?)(?=^\[|^#|\Z)", (ROOT / "shared/introductions.txt").read_text("utf8"), re.S | re.M); L = m[1].strip().split("\n") if m else []
    F = [x.split(" = ", 1) for x in L if " = " in x]; return [x for x in L if " = " not in x], {a[3:]: v for a, v in F if a.startswith("任务 ")}, [v.split(" | ") for a, v in F if a == "出处"]
def dlchub(k):
    """DLC 总览：简介、人物、任务目标、各长页的入口、录音带，最后是折叠的玩法和菜单文字"""
    cur = f"{G}/{k}/index.html"; X = dlcs()[k]; t = pname(X[0]["part"]); net = k == "multiplayer"; O = T(f) if (f := f"{k}/gameplay/objectives.tsv") in TITLE and not net else []; sc = lambda s: [r for r in O if r["scene"].split("/")[-1] == s]
    S = {tail(r).lower(): r for r in sc("Story")}
    if k.endswith("harley-quinns-revenge"): D = {r["id"]: r for r in T(f"{k}/gameplay/devices.tsv")}; S = {"title": D["StoryDLC1/Title1/Title"]}
    if k.endswith("cold-cold-heart"): S = {"title": next(r for r in T(f"{k}/menus/menus.tsv") if tail(r) == "DLCFSTORYUITITLE")}
    en = f'<span class="en">{tx(ttl(S["title"]["en"]))}</span>' if S else ""; inn = [x for x in X if PLACE.get(x["file"]) == cur]; own = [x for x in X if x not in inn and not x.get("hide")]
    say = Counter(BYSP.get(r["speaker"]) for x in X if x["category"] in ("主线剧情", "战斗语音") for r in T(x["file"]))  # 人物表里登记的，加上剧情和战斗里说了 5 句以上的有名人物
    who = [x for x in P if k.split("/")[-1] in P[x]["files"] or any(Path(c["file"]).stem in P[x]["files"] for c in X) or say[x] >= 5 and N[x]["cat"] == "有名有姓"]
    b = f'<h1>{t}{en}</h1><p class="note">《{GN[G]}》{"的多人模式，为独立程序" if net else "的 DLC"}，共 {sum(int(x["lines"]) for x in X):,} 句。</p>'
    c_ = cover(cur, f"{G}/{k}", t); b = b + c_ if "many" in c_ else c_ + b
    [put(r, cur, "top") for r in S.values()]; b += f'<p class="bi">{tx(S["description"]["zh"])}<span class="en">{tx(S["description"]["en"])}</span></p>' if "description" in S else ""
    I, each, src = dlcintro(k); b += ('<div class="intro">' + "".join(f"<p>{x}</p>" for x in I) + "</div>" if I else "")
    if P_ := [x for x in {"dlc/cold-cold-heart": "300 301 302", "dlc/initiation": "200 201 202 203 204 205"}.get(k, "").split() if G == "origins"]: b += '<div class="film" tabindex="0" aria-label="剧情画面">' + "".join(f"<figure>{pic(cur, 'origins/quotes', x, '')}</figure>" for x in P_) + "</div>"  # 这两个 DLC 的读盘画面没有引语
    if who: b += "<h2>主要人物</h2><p>" + "、".join(link(cur, f"people/{x}.html", N[x]["zh"]) for x in who) + "</p>"
    Y = sorted(sc("Synopsis"), key=lambda r: ("End" in tail(r), int(re.search(r"\d*$", tail(r))[0] or 0))); cap = [r for r in Y if "Caption" in tail(r)]; nar = [r for r in Y if r not in cap] + [r for r in sc("DESC") if tail(r).isdigit()]
    if nar: [put(r, cur, "plot") for r in nar]; b += '<h2 id="plot">剧情概要</h2>' + "".join(f'<p class="bi">{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>' for r in nar if not haspic(r)) + (film(cur, W_) if (W_ := [r for r in nar if haspic(r)]) else "")
    if Y := [r for r in sc("Objectives") + sc("Objectives_GS_DLC") if r["en"] != "REMOVE OBJECTIVE" and not re.search(r"^(OW_|Mapobj|CryoTrail)|UpgradeUnlocked", tail(r))]:  # 占位的、计数的、地图标注归“其他任务文字”
        L = GOALS.get(k, "").split(); at = {x: i for i, x in enumerate(L)}; assert set(L) <= {tail(r) for r in Y}, (k, "目标顺序表里有认不出的"); [put(r, cur, "goals") for r in Y]
        b += f'<h2 id="goals">任务目标</h2><ol class="bi">{pairs(sorted(Y, key=lambda r: at.get(tail(r), 99)))}</ol>'
    if k.endswith("season-of-infamy"):  # 四条任务各有剧情页，步骤在那边
        b += '<h2 id="cases">四条任务</h2><ul class="bi">'
        for x in own:
            q = Path(x["file"]).stem
            if q not in INF: continue
            M_ = {tail(r): r for r in O if r["scene"] == "MostWanted/" + INF[q]}; [put(r, url(x["file"])) for r in M_.values()]
            b += f'<li>{link(cur, url(x["file"]), x["title"] + "：" + tx(M_["H"]["zh"]))}（{int(x["lines"])} 句）<span class="en">{tx(ttl(M_["H"]["en"]))}</span>{each[q]}</li>'
        b += "</ul>"
    if net:
        for c in OrderedDict.fromkeys(x["category"] for x in own): b += sec(c, fl(cur, [x for x in own if x["category"] == c], "条" if c in ("玩法文字", "菜单") else "句"))
    else: b += sec("其他对白与语音", fl(cur, [x for x in own if Path(x["file"]).stem not in INF])) if k.endswith("season-of-infamy") else sec("剧情、语音与案件档案" if any("case-files" in x["file"] for x in own) else "剧情与语音", fl(cur, own))
    for x in inn:
        f = x["file"]; c = f.split("/")[-2]
        if c in ("story", "ambient", "combat"): h = barks(cur, f, D) if (D := groups(f)) else talk(cur, T(f)); b += h if h.startswith("<h2") else f'<h2>{"对白" if c == "story" else x["title"]}（{len(T(f))} 句）</h2>{h}'; b = b.replace(f'<h2>{x["title"]}（', f'<h2 data-shut>{x["title"]}（') if net else b
        elif f.endswith("audio-tapes.tsv"): b += tapes(f, True)
    if k.endswith("harley-quinns-revenge"): cap = [r for r in T(M + "gameplay/objectives.tsv") if re.fullmatch(r"Caption15\d", tail(r))]
    if cap: [put(r, cur, "quotes") for r in cap]; b += f'<h2 id="quotes" data-shut>剧情引语</h2><p class="note">读盘画面上显示的短句。</p>{film(cur, cap) if all(map(haspic, cap)) else f"""<ul class="bi">{pairs(cap)}</ul>"""}'
    for x in inn:
        f = x["file"]; R = [r for r in T(f) if (G, r["id"]) not in LOC]
        if f.split("/")[-2] in ("gameplay", "menus", "archives") and R: b += terms(cur, "其他任务文字" if f.endswith("objectives.tsv") and not net else x["title"], R, "", (), "t-" + Path(f).stem)
    page(cur, t, b, B + [("", t)])
def dlc(k):
    if G in MERGE: return dlchub(k)
    cur = f"{G}/{k}/index.html"; X = dlcs()[k]; tail_k = k.split("/")[-1]; t = re.sub("^DLC ", "", X[0]["part"]); w = [x for x in P if tail_k in P[x]["files"] or any(Path(c["file"]).stem in P[x]["files"] for c in X)]; b = f'<h1>{t}</h1><p class="note">《{GN[G]}》{"的 DLC" if k.startswith("dlc") else "的多人模式，为独立程序"}，共 {sum(int(x["lines"]) for x in X):,} 句。</p>' + (f'<p class="note">相关人物：{"、".join(link(cur, f"people/{x}.html", N[x]["zh"]) for x in w)}</p>' if w else "")
    G2 = OrderedDict(); [G2.setdefault(x["category"], []).append(x) for x in X]; b += "".join(sec(c, fl(cur, L, "条" if c in ("玩法文字", "菜单") else "句")) for c, L in G2.items()); page(cur, t, b, B + [("", t)])
SILENT = {"city": ["nora-fries"], "blackgate": ["solomon-grundy"], "vr": ["nightwing"]}  # 出场了但没台词，也要列进主要人物的
def cast(cur, g):
    """作品主页的主要人物：在这一作里有台词的，顺序照 shared/people/groups.txt"""
    import tree
    D = tree.groups(); K = list(D); here = {k for k in P if said(k, g)} | set(SILENT.get(g, ()))
    R = [("主角与盟友", D[K[0]]), ("反派", [k for t in K[1:4] for k in D[t] if k != "azrael"]), ("其他重要人物", D[K[4]] + ["azrael"])]
    return '<h2>主要人物</h2><dl class="f who">' + "".join(f"<dt>{t}</dt><dd>" + "、".join(link(cur, f"people/{k}.html", N[k]["zh"]) for k in L if k in here) + "</dd>" for t, L in R if here & set(L)) + "</dl>"
CREDIT = dict(l.strip().split(" = ", 1) for l in (ROOT / "site/images/credits.txt").read_text("utf8").splitlines() if l and l[0] != "#")
def hero(cur, g, h1):
    """主页顶上的横幅，作品名压在图上"""
    return f'<div class="hero"><img src="{rel(cur, f"images/{g}-banner.jpg")}" alt="">{h1}</div>' if g in CREDIT else h1
COVER, PACKS, CHPACKS = {}, [], []
for _l in (ROOT / "site/images/dlc.txt").read_text("utf8").splitlines():
    if _l[:1] in ("[", "{"): _i, _x = re.split(r"[\]}] ", _l[1:], maxsplit=1); (PACKS if _l[0] == "[" else CHPACKS).append((_i, *_x.split(" | ")))
    elif _l and _l[0] != "#": _k, _x = _l.split(" = ", 1); _v, _w = _x.split(" | "); COVER[_k] = (_v.split(), _w)
def cover(cur, k, alt):
    """DLC 封面：一张放右上角，几张排成一排；见 site/images/dlc.txt"""
    if k not in COVER: return ""
    L, w = COVER[k]; return f'<figure class="cover{" many" if len(L) > 1 else " tall" if L[0].startswith(("city-", "origins-")) else ""}">' + "".join(f'<img src="{rel(cur, f"images/dlc/{i}.jpg")}" alt="{alt}" loading="lazy">' for i in L) + "</figure>"
def packpage():
    """作品 › DLC › 其他 DLC：没有剧情、单独卖的角色包、挑战包、皮肤包，见 site/images/dlc.txt"""
    g = G; cur = f"{g}/dlc/packs.html"; Z = {a: (k, z) for k, (_, L) in skins().items() for a, z, _, _ in L}; D = chmaps(g) if g in CHMAP else {}; use(g); WHO = {"batman": "蝙蝠侠", "robin": "罗宾", "nightwing": "夜翼", "catwoman": "猫女", "batmobile": "蝙蝠车"}; row_ = lambda h, L: f"<p>{h}：{'、'.join(L)}</p>" if L else ""
    X = [("挑战包和角色包", [x for x in CHPACKS if x[1] == g]), ("皮肤包", [x for x in PACKS if x[1] == g])]
    b = f'<h1>其他 DLC</h1><p class="note">单独发售、没有剧情的 DLC，点击名称跳转至对应的地图或战衣。中文名由本站翻译。</p>'
    for h, L in X:
        if not L: continue
        b += f'<h2>{h}（{len(L)}）</h2><div class="gal packs">'
        for i, _, e, z, w in L:
            w = w.split(); b += f'<div><img src="{rel(cur, f"images/dlc/{i}.jpg")}" alt="{z}" loading="lazy"><b>{z}</b><span class="en">{e}</span>' + row_("可操控角色", [link(cur, f"people/{x[2:]}.html", N[x[2:]]["zh"]) for x in w if x[:2] == "人="]) + row_("挑战", [f'<a href="{rel(cur, f"{g}/challenges/index.html")}#c{x[1:]}">{tx(D[x[1:]][0]["zh"])}</a>' for x in w if x[0] == "#"])
            S_ = OrderedDict(); [S_.setdefault(WHO.get(Z[x[1:]][0], "皮肤"), []).append(f'<a href="{rel(cur, f"{g}/skins.html")}#{x[1:]}">{Z[x[1:]][1]}</a>') for x in w if x[0] == "@"]
            b += "".join(row_(h_, L_) for h_, L_ in S_.items()) + "".join(f"<p>另有{x}</p>" for x in w if x[0] not in "#@人") + "</div>"
        b += "</div>"
    page(cur, "其他 DLC", b, B + [("", "其他 DLC")])
def intro(g):
    """作品主页开头的介绍，见 shared/introductions.txt"""
    t = re.search(rf"^\[{g}\]\n(.*?)(?=^\[|\Z)", (ROOT / "shared/introductions.txt").read_text("utf8"), re.S | re.M)[1].strip().split("\n"); t = [x for x in t if x[:1] != "#"]; q = lambda x: html.escape(x, quote=False)
    F = [x.split(" = ", 1) for x in t if " = " in x]; w = dict(F).pop("wiki")
    return '<div class="intro">' + "".join(f"<p>{q(x)}</p>" for x in t if " = " not in x) + '</div><div class="box"><dl class="f">' + "".join(f"<dt>{k}</dt><dd>{q(v)}</dd>" for k, v in F if k != "wiki") + f'</dl></div>'
INFO = {"shadow": "Quest 版 1.4.1", "vr": "PC / Steam 版", "blackgate": "PC / Steam 豪华版", "origins": "PC / Steam 版，本体、2 个 DLC 和联机版", "city": "PC / Steam 年度版，本体和 2 个 DLC", "knight": "PC / Steam 版，本体和 9 个 DLC", "asylum": "PC / Steam 年度版"}
def sections():
    """这一作的目录：(分类, 各行, 说明)。作品首页和左栏的树都用它"""
    if ("sec", G) in _c: return _c["sec", G]
    cur = f"{G}/index.html"; has = lambda f: M + f + ".tsv" in TITLE; S = [("主线", fl(cur, cat("story")), ""), ("支线", fl(cur, cat("side-missions")), "")]
    X = [row(cur, f"{G}/people.html", "人物", f"{n} 人有档案" if (n := sum(bool(p["bios"]) for p in P.values())) else f"{len(P)} 类人物"), *([row(cur, f"{G}/riddles.html", "谜语", f'{len(rd(GP / "riddle-answers.tsv"))} 条')] if f"{G}/riddles.html" in JOBS else [])]
    if G == "knight": X += [row(cur, f"{G}/showcase.html", "图鉴：模型和概念图", f"{len(people.model_keys(G)) - len(OTHER['界面标题']) + 64} 个"), row(cur, f"{G}/stories/index.html", "哥谭故事", f"{len(gothams()[1])} 篇"), row(cur, f"{G}/tapes.html", "录音带", f'{len({re.sub(r"_[0-9]+[a-z]?$", "", r["scene"]) for r in T("main-game/archives/audio-tapes.tsv")})} 盘'), row(cur, f"{G}/challenges/index.html", "AR 挑战", f"{len(challenges())} 个")]
    if G == "city": X += [row(cur, f"{G}/stories/index.html", STORY[G][1], f"{len(gothams()[1])} 篇"), row(cur, f"{G}/tapes.html", "访谈录音和电话留言", f'{len({r["scene"] for r in T("main-game/archives/interview-tapes.tsv")})} 段')]
    if G == "origins": X += [row(cur, f"{G}/cases.html", "案件档案", f"{len(OCASE)} 起"), row(cur, f"{G}/tapes.html", "录音", f'{len({r["scene"] for r in T("main-game/archives/audio-files.tsv")})} 段'), row(cur, f"{G}/intelligence.html", "哥谭情报", f'{sum(tail(r).startswith("LocationDesc") for r in T("main-game/archives/intelligence.tsv"))} 篇')]
    if G == "shadow": X += [row(cur, f"{G}/challenges/index.html", "挑战", f"{sum(len(x) for *_, x in SHCH)} 个"), row(cur, f"{G}/cases.html", "现场调查", f"{len(SITES)} 处")] + [row(cur, f"{G}/{k}.html", t, f'{len({r["scene"].split("/")[0] for r in T(f"main-game/archives/{n}.tsv")})} {u}' if u else "") for k, (n, t, _, u) in SHPAGE.items()]
    if G == "vr": X += [row(cur, f"{G}/cases.html", "案件档案", "3 份")]
    if G == "blackgate": X += [row(cur, f"{G}/cases.html", "侦探案件", "14 件"), row(cur, f"{G}/notes.html", "猫女的台词与字条", "")]
    if G == "asylum": X.append(row(cur, f"{G}/tapes.html", "病人访谈录音", "35 盘"))
    if G in CHMAP: g_ = G; n = len(chmaps(g_)); use(g_); X.append(row(cur, f"{G}/challenges/index.html", "挑战", f"{n} 个"))
    if has("archives/spirit-of-arkham"): X.append(row(cur, f"{G}/chronicle.html", "阿卡姆编年史", "24 段"))
    if G == "blackgate": X.append(row(cur, f"{G}/main-game/archives/concept-art.html", "概念图与过场画面", "47 张"))
    elif f"{G}/concept" in PICS: X.append(row(cur, f"{G}/main-game/archives/concept-art.html", "概念图", f"{len({int(tail(r)) for r in T(M + 'archives/concept-art.tsv') if tail(r).isdigit()} & set(map(int, PICS[f'{G}/concept'])))} 张"))
    g_ = G; N_ = {k: len(ownlist(k, g_)) for k in OWN}; use(g_); X += [row(cur, f"{G}/{k}.html", OWN[k][0], f"{n} {OWN[k][1]}") for k, n in N_.items() if n]
    X.append(row(cur, f"{g_}/places.html", "地点", f'{sum(x[1] not in ("归类", "又称") for x in ptree(g_)) + len(placeof(g_, "仅提及"))} 处'))
    if o_ := sum(map(len, orgof(g_).values())): X.append(row(cur, f"{g_}/organizations.html", "组织", f"{o_} 个"))
    S += [("资料", X, ""), ("环境对话", fl(cur, cat("ambient")), ""), ("战斗语音", fl(cur, cat("combat")), "同一场合有多种说法，游戏中随机播放一句，并非连续对话。"), ("玩法和界面", fl(cur, [x for x in C if re.match("main-game/(gameplay|menus)/|main-game/archives/(names|concept-art|case-files|collectibles|investigations)", x["file"]) and (x["file"] not in PLACE or "sum" in x) and not (x["file"].endswith("concept-art.tsv") and f"{G}/concept" in PICS)], "条") + ([row(cur, f"{G}/menus.html", "菜单与系统文字", f'{sum(int(x["lines"]) for x in C if PLACE.get(x["file"]) == f"{G}/menus.html"):,} 条')] if G in SYSPAGE else []), "")]
    if dlcs(): S.append(("DLC" + ("和联机版" if "multiplayer" in dlcs() else ""), [row(cur, f"{G}/{k}/index.html", re.sub("^DLC ", "", v[0]["part"]), f"{sum(int(x['lines']) for x in v):,} 句") for k, v in dlcs().items() if k != "multiplayer"] + ([row(cur, f"{G}/dlc/packs.html", "其他 DLC（挑战包、皮肤包）" if any(x[1] == G for x in CHPACKS) else "其他 DLC（皮肤包）", f"{n} 个")] if (n := sum(x[1] == G for x in PACKS + CHPACKS)) else []) + [row(cur, f"{G}/{k}/index.html", "联机版", f"{sum(int(x['lines']) for x in v):,} 句") for k, v in dlcs().items() if k == "multiplayer"], ""))
    _c["sec", G] = [(t, [x for x in X if x], n) for t, X, n in S if X]; return _c["sec", G]
GRAB = [l.strip().split(" = ", 1) for l in (ROOT / "site/images/shots/captions.txt").read_text("utf8").splitlines() if l and l[0] != "#"]
def grabs(cur, g):
    """作品主页的一排实机截图，见 site/images/shots/captions.txt"""
    L = [(k, z) for k, z in GRAB if k.rsplit("-", 1)[0] == g]
    return '<h2>实机截图</h2><div class="grab">' + "".join(f'<figure><img src="{rel(cur, f"images/shots/{k}.jpg")}" alt="{GN[g]}：{z}" loading="lazy"><figcaption>{z}</figcaption></figure>' for k, z in L) + "</div>" if L else ""
def game():
    cur = f"{G}/index.html"; q = next(g for g in GAMES if g["id"] == G); b = hero(cur, G, f'<h1>{GN[G]}<span class="en">{q["en"]}，{q["year"]}</span></h1>') + f'<p class="note">{INFO[G]}，共 {sum(int(c["lines"]) for c in C):,} 句。</p>' + intro(G) + grabs(cur, G) + cast(cur, G) + "".join(sec(*x) for x in sections())
    page(cur, GN[G], b, crumb=[("index.html", "首页"), ("", GN[G])])
def home():
    import tree
    cur = "index.html"; b = '<h1>蝙蝠侠阿卡姆中文Wiki</h1><p class="note">收录蝙蝠侠阿卡姆系列七部作品的剧情对白、人物档案、地点、武器装备、谜语、案件与录音，全部附中英文对照。可按作品、人物和资料浏览，也可直接搜索台词。</p><form class="big" action="search.html"><input class="find" name="q" type="search" placeholder="搜索台词、人名、名词，支持中文和英文" aria-label="搜索"></form><h2>作品</h2><div class="games home">'
    for g in GAMES: s = f'<b>{g["zh"]}</b><span class="en">{g["en"]}</span>{g["year"]}' + ("" if g["status"] else "，整理中"); b += f'<a href="{g["id"]}/index.html"' + (f' class="pic g-{g["id"]}"' if g["id"] in CREDIT else "") + f'>{s}</a>' if g["status"] else f"<div>{s}</div>"
    page(cur, "首页", b + "</div><h2>人物</h2><dl class='f who'>" + "".join(f"<dt>{t}</dt><dd>" + "、".join(link(cur, f"people/{k}.html", N[k]["zh"]) for k in L) + "</dd>" for t, L in list(tree.groups().items())[:4]) + f'</dl><p>{link(cur, "people/index.html", "全部人物")}</p><h2>资料</h2><p>{"、".join(link(cur, f"library/{k}.html", v[0]) for k, v in LIB.items())}。</p>')
# ---- 名词
TERMS = []; _s = Counter(); TOK = {}
norm = lambda s: s.lower().replace("’", "'")
for t in rd(ROOT / "shared/glossary/terms.tsv"):
    k = re.sub(r"[^a-z0-9]+", "-", re.sub(r"['’]", "", t["en"].lower().translate(str.maketrans("üéāūóñ", "ueauon")))).strip("-")[:50] or "x"; _s[k] += 1; t["slug"] = k if _s[k] == 1 else f"{k}-{_s[k]}"; TERMS.append(t)
    t["alts"] = [a for x in re.split(r"[/／]", re.sub(r"（.*?）", "", t["zh"])) if len(a := x.strip(" 《》“”")) > 1]; t["re"] = re.compile(r"(?<!\w)" + re.escape(norm(t["en"])) + r"(?:'?s)?(?!\w)"); t["tok"] = re.findall(r"[\w']+", norm(t["en"]))
_o = {}; [_o.setdefault((x["group"], x["category"]), len(_o)) for x in TERMS]; _k = {x["slug"]: n for n, x in enumerate(TERMS)}
TERMS.sort(key=lambda x: (_o[x["group"], x["category"]], b"" if x["group"] == "地方" else py(x["zh"]), _k[x["slug"]]))  # 每个小类里按拼音；地方照层级
PLACES = rd(ROOT / "shared/glossary/places.tsv"); BYEN = {(t["en"], t["zh"]): t for t in TERMS if t["group"] == "地方"}; ROOMS, WHEREIS, _st = set(), {}, []
for r in PLACES:
    """每个地方：对应的名词、上面各层"""
    d = int(r["depth"]); _st = [x for x in _st if x[0] == r["section"]][:d]; r["terms"] = [BYEN[k] for k in zip(r["en"].split(" | "), r["zh"].split(" | "))] if r["en"] else []; r["up"] = [x[1] for x in _st]; _st.append((r["section"], r))
    for t in r["terms"]: WHEREIS.setdefault(t["slug"], []).append(r); ROOMS.add(t["slug"]) if r["level"] in ("区域", "房间") else None
PROPER = [t for t in TERMS if t["group"] in ("地方", "组织", "装备", "载具和武器", "物件和机关", "招式和战斗", "任务和挑战", "菜单和系统") and t["slug"] not in ROOMS and t["category"] not in ("潜行击倒", "移动和滑翔", "格斗招式") and not re.search("挑战$|赛道$", t["category"]) and re.match("[A-Z]", t["en"]) and t["alts"] and t["tok"]]
_cap, _low = Counter(), Counter()  # 单个词的名词：平时也小写着用的是普通词（屋顶、街道、控制），正文里不标
for _, _x in every():
    for _r in T(_x["file"]): _w = re.findall(r"[A-Za-z]+", _r["en"]); _cap.update(w.lower() for w in _w if w[0].isupper() and not w.isupper()); _low.update(w for w in _w if w.islower())
def named(t):
    k = [w for w in t["tok"] if w not in ("the", "a", "of")]; return len(k) > 1 or t["en"].isupper() or bool(k) and (_low[k[0]] < 3 or k[0].startswith("bat"))
PROPER = [t for t in PROPER if named(t)]
CASE = lambda t, e: re.search(r"(?<!\w)" + re.escape(t["en"].replace("’", "'")) + r"(?!\w)", e) or t["en"].upper() in e  # 正文里也得是大写开头的
NAMES = [dict(slug="", en=v, tok=re.findall(r"[\w']+", norm(v)), re=re.compile(r"(?<!\w)" + re.escape(norm(v)) + r"(?:'?s)?(?!\w)")) for v in {x["en"] for x in N.values()} | {t["en"] for t in TERMS if t["group"] == "人物"} if re.search("[A-Za-z]", v)]  # 人名只用来挡住里面的短词（阿卡姆骑士里的“阿卡姆”）
for t in PROPER + NAMES: TOK.setdefault(t["tok"][0], []).append(t)
[v.sort(key=lambda t: -len(t["en"])) for v in TOK.values()]
NAMESAKE = {norm(x) for v in N.values() for x in (v["en"], v["zh"])} | {x for v in N.values() for x in re.split("[·、与]", v["zh"] + "、" + v["alias"])}  # 人物有自己的页，不标成名词
def marker(cur):
    """每页每个名词只标第一次：中英文都对得上才标"""
    seen = set()
    def go(z, r):
        e = norm(r["en"])
        for w in dict.fromkeys(re.findall(r"[\w']+", e)):
            for t in TOK.get(w, ()):
                if not t["re"].search(e) or t["slug"] and not CASE(t, r["en"].replace("’", "'")): continue
                if not t["slug"] or t["slug"] in seen or norm(t["en"]) in NAMESAKE or t["zh"] in NAMESAKE: break
                for a in t["alts"]:
                    m = re.search(re.escape(html.escape(a, quote=False)) + r"(?![^<]*>)(?![^<]*</a>)", z)
                    if m: seen.add(t["slug"]); z = z[:m.start()] + f'<a class="t" href="{rel(cur, tpath(t))}">{m[0]}</a>' + z[m.end():]; break
                break
        return z
    return go
def examples():
    """名词 → 用到它的句子。先按词建表再逐条核对"""
    if "ex" in _c: return _c["ex"]
    I, A = {}, [(c, r, norm(r["en"]), g) for g, c in every() for r in T(c["file"])]
    for i, (_, _, e, _) in enumerate(A): [I.setdefault(w, set()).add(i) for w in set(re.findall(r"\w+", e))]
    out = {}
    for t in TERMS:
        w = re.findall(r"\w+", norm(t["en"])); s = [I.get(x, set()) | (I.get(x + "s", set())) for x in w]
        if s and t["alts"]: out[t["slug"]] = [A[i] for i in sorted(set.intersection(*s)) if t["re"].search(A[i][2]) and any(a in A[i][1]["zh"] for a in t["alts"])]
    _c["ex"] = out; return out
def pick3(t, only=""):
    """一个词在小类页上放哪几句：每作先轮一句，长短合适的优先，最多 3 句。返回 (要放的, 搜索能搜到几句)"""
    G_, seen = OrderedDict((g, []) for g in READY), set()
    for c, r, _, g in examples().get(t["slug"], []):
        if only in ("", g) and (g, r["en"], r["zh"]) not in seen: seen.add((g, r["en"], r["zh"])); G_[g].append((c, r, g))
    for g in G_: G_[g].sort(key=lambda x: not 12 <= len(x[1]["en"]) <= 180)
    out = [x for row in itertools.zip_longest(*G_.values()) for x in row if x]; return out[:3], len({(LOC[g, r["id"]][0], plain(r["en"]), plain(r["zh"])) for c, r, g in out if (g, r["id"]) in LOC and t["en"].lower() in plain(r["en"]).lower().replace("’", "'")})  # 只数搜索搜得到的
def landmark(t):
    """《阿卡姆起源》哥谭情报里有没有这个名词的介绍 → [(是谁写的, 锚点)…]"""
    if "land" not in _c:
        g0 = G; use("origins"); D = {tail(r): r for r in T(M + "archives/intelligence.tsv")}; _c["land"] = X = {}
        for k, r in D.items():
            if re.fullmatch(r"Location\d+", k) and "LocationDescription" + k[8:] in D: m = re.fullmatch(r"(.*?)（(.*?)）", r["zh"]); X.setdefault(norm(re.sub(r" \(.*", "", r["en"])), []).append((m[2] if m else "", aid(r["id"])))
        use(g0)
    return _c["land"].get(norm(t["en"]), [])
def usedin(t):
    """这个名词出现在哪几作：按例句；没有整句例句的看词表里标的出处"""
    if t["group"] == "地方": return list(placein(t))
    return [g for g in READY if g in {x[3] for x in examples().get(t["slug"], ())}] or [g for g in READY if GN[g] == t["only"]]
def entry(cur, t, tag="h2", own="", home=""):
    """地点、组织页上的一个词。own=作品：例句只列这一作的，另外写“也出现在”（链到 作品/home.html）"""
    X, n = pick3(t, own); e_ = lambda v: html.escape(v, quote=False); who = next((k for k, v in N.items() if norm(v["en"]) == norm(t["en"]) or v["zh"] == t["zh"]), None); same = [x for x in TERMS if norm(x["en"]) == norm(t["en"]) and x is not t]
    b = f'<{tag} id="{t["slug"]}">{e_(t["zh"])}{"" if own and t["zh"] == t["en"] else f"""<span class="en">{e_(t["en"])}</span>"""}</{tag}>'; m = []
    if who: m.append(link(cur, f"people/{who}.html", "人物页 ›"))
    if t["group"] == "地方" and not own and (w := whereis(cur, t)): m.append("在哪儿：" + w)
    m += [f'<a href="{rel(cur, "origins/intelligence.html")}#{a}">{w or "哥谭情报"}的介绍 ›</a>' for w, a in landmark(t) if own in ("", "origins")]
    if t["note"]: m.append(e_(t["note"]))
    if t["old"]: m.append("旧译名：" + e_(t["old"].replace("/", "、")))
    if t["only"] and not own: m.append("出自《阿卡姆之影》")
    if same: m.append("同一英文另译作：" + "、".join(link(cur, tpath(x), e_(x["zh"])) for x in same))
    m.append("依据：" + e_(t["basis"])) if t["basis"] and not own else None
    b += f'<p class="note">{"　｜　".join(m)}</p>' if m else ""
    for c, r, g in X:
        use(g); u, a = LOC.get((g, r["id"]), (url(c["file"]), "")); z = tx(r["zh"]) if len(r["zh"]) < 300 else tx(r["zh"][:200]) + "……"; e = tx(r["en"]) if len(r["en"]) < 600 else tx(r["en"][:400]) + "…"
        b += f'<div class="rid">{z}<span class="en">{e}</span><span class="note">{r["speaker"] + "，" if r["speaker"] else ""}<a href="{rel(cur, u)}{("#" + a) if a and a != "=" else ""}">{"" if own else f"《{GN[g]}》"}{c["title"]}</a></span></div>'
    if n > 3: b += f'<p class="go"><a href="{rel(cur, "search.html")}?q={urllib.parse.quote(t["en"])}{"&amp;g=" + own if own else ""}">查看更多例句 ›</a></p>'
    b += "" if X else '<p class="note">游戏中没有使用该词的完整语句。</p>'
    return b + (f'<p class="note">也出现在：{"、".join(link(cur, f"{x}/{home}.html#{t["slug"]}", f"《{GN[x]}》") for x in q)}</p>' if own and (q := [x for x in usedin(t) if x != own]) else "")
def areafilm(cur):
    """黑门监狱各分区的场景图，取自《黑门监狱》的读档界面"""
    g0 = G; use("blackgate"); I = {r["id"]: r for r in T(M + "gameplay/map.tsv")}; b = "".join(f'<figure>{pic(cur, "blackgate/areas", k, "")}<figcaption>{tx(I["UI_HUB_LOAD_" + k]["zh"])}<span class="en">{tx(ttl(I["UI_HUB_LOAD_" + k]["en"]))}</span></figcaption></figure>' for k in "CELLBLOCKS ADMIN IND ARKHAM LIGHTHOUSE".split()); use(g0)
    return f'<div class="film" tabindex="0" aria-label="黑门监狱各分区">{b}</div>'
GENPLACE = ("别的城市和国家", "通用叫法（不专指一处）")
def placein(t):
    """这个地点在哪几作 → {作品: 去过 / 仅提及}；通用地点返回 {}。自动的规则和手工表见 shared/glossary/place-games.txt"""
    if "pin" not in _c:
        W, g, k = {}, "", ""; every_ = set()
        for l in (ROOT / "shared/glossary/place-games.txt").read_text("utf8").splitlines():
            if l.startswith("## "): g = l[3:]
            elif l and l[0] != "#":
                k, x = l.split("：", 1) if l[:3] in ("去过：", "仅提及") else ("", l)
                for z in x.split("、"): W.setdefault(z, OrderedDict())[g] = k; every_.add(z)
        P_ = [x for x in TERMS if x["group"] == "地方"]; assert not (m := every_ - {x["zh"] for x in P_}), ("place-games.txt 里的地名对不上", m); D = {}
        for x in P_:
            q = W.get(x["zh"], {}); c = x["category"]; o = {}
            if c in GENPLACE or "general" in q: D[x["slug"]] = {}; continue
            if c.startswith("三座岛"): o["knight"] = "去过"
            if c == "阿卡姆之城": o["city"] = "去过"
            if c.startswith(("老城区", "黑门监狱")) and any(y[3] == "shadow" for y in examples().get(x["slug"], ())): o["shadow"] = "去过"
            o.update(q); D[x["slug"]] = {g: o[g] for g in READY if g in o}; assert o, ("地点没写在哪一作", x["zh"], x["en"])
        _c["pin"] = D
    return _c["pin"][t["slug"]]
def isgen(t): return t["group"] == "地方" and not placein(t)
def placeof(g, how): return [t for L in grouped()[0]["地方"].values() for t in L if placein(t).get(g) == how]
PORDER = {"knight": "三座岛", "city": "阿卡姆之城", "blackgate": "黑门监狱"}  # 几个地区里都有的地点，先照哪个地区的上下层排；别的作品先照“老城区和新城区”
def ptree(g):
    """这一作的地点层级 → [(深度, 级别, 中文, 英文, 名词或 None)…]。有 place-tree.txt 的照它（楼里的房间按关卡编号展开），没有的照译名表的层级"""
    if ("ptree", g) in _c: return _c["ptree", g]
    V = placeof(g, "去过"); S_ = {t["slug"]: t for t in V}; ZH, EN = {}, {}; [(ZH.setdefault(t["zh"], []).append(t), EN.setdefault(norm(t["en"]), t)) for t in V]; m = re.search(rf"^## {g}\n(.*?)(?=^## |\Z)", (ROOT / "shared/glossary/place-tree.txt").read_text("utf8"), re.S | re.M); out = []
    if m:
        use(g); IX = OrderedDict(); used, up = set(), {}
        for c in C:
            if c["file"].endswith("gameplay/map.tsv"):
                for r in T(c["file"]): k = {"LevelDesc": "L", "Map": "M", "MapLoc": "O"}.get(r["scene"].split("/")[-1], "K"); IX.setdefault(f"{k}:{tail(r)}", r)
        def add(d, lv, z, e, t=None, r=None):
            e = re.sub(r" a$", " A", e); key = norm(e) or z; q = tuple(up[x] for x in range(d) if x in up); up[d] = key; [up.pop(x) for x in list(up) if x > d]
            t = t or EN.get(norm(e)) or next(iter(ZH.get(z, ())), None)
            if (q, key) in used or (t and lv == "房间" and t["slug"] in used): return
            used.add((q, key)); [used.add(x["slug"]) for x in (ZH.get(t["zh"], [t]) if t else ())]; out.append((d, lv, z, e, t))
        fixed = {plain(IX[x]["zh"]) if x in IX else x[1:].rstrip("”") for l in m[1].splitlines() if l.strip() for x in [l.strip().split(" | ")[0]]}   # 单列了的，展开房间时不再出
        for l in m[1].splitlines():
            if not l.strip() or l[0] == "#": continue
            d = (len(l) - len(l.lstrip())) // 2; x, _, lv = l.strip().partition(" | ")
            if x[0] == "*":
                n = 0
                for k, r in IX.items():
                    if k.startswith("L:" + x[1:]) and not re.search(r"^(ventilation|alcove|scarecrow boss|gotham city$)|_Desc$", r["en"] + ("_Desc" if k.endswith("_Desc") else ""), re.I): n += 1; plain(r["zh"]) in fixed or add(d, "房间", re.sub(r"^海门游乐园 - ", "", plain(r["zh"])), re.sub("^SEAGATE AMUSEMENT PARK - ", "", ttl(plain(r["en"])), flags=re.I))
                assert n, ("place-tree.txt 的前缀没有对上", g, x)
            elif x[0] == "=": assert x[1:] in ZH, ("place-tree.txt 的地名这一作没去过", g, x); t = ZH[x[1:]][0]; add(d, lv, t["zh"], t["en"], t)
            elif x[0] == "“": add(d, lv, x[1:-1], "")
            else: assert x in IX, ("place-tree.txt 的编号没有", g, x); r = IX[x]; add(d, lv, plain(r["zh"]).strip("/ "), ttl(plain(r["en"]).strip("/ ")))
        if L := [t for t in V if t["slug"] not in used and not any(norm(e) and norm(e) in (norm(t["en"]), "the " + norm(t["en"])) or z == t["zh"] for _, _, z, e, _ in out)]:
            if not (out and any(x[2] == "没写明在哪一片" for x in out)): add(0, "归类", "没写明在哪一片", "")
            for t in L:
                if t["slug"] not in used: r = next(iter(WHEREIS.get(t["slug"], ())), None); add(1, r["level"] if r else "", t["zh"], t["en"], t)
    else:
        p = PORDER.get(g, "老城区"); put_, done_ = set(), set(); own = lambda r: [t for t in r["terms"] if t["slug"] in S_]; kids = {id(u) for r in PLACES if own(r) for u in r["up"] if not u["terms"]}   # 没有名词的上一层，下面有东西才写
        for r in sorted(PLACES, key=lambda r: not r["section"].startswith(p)):
            T_ = [t for t in own(r) if t["slug"] not in done_]
            if not T_ and not (id(r) in kids and any(own(x) and not {t["slug"] for t in own(x)} <= done_ for x in PLACES if any(u is r for u in x["up"]))): continue
            n = sum(id(u) in put_ for u in r["up"]); put_.add(id(r)); done_ |= {t["slug"] for t in T_}
            if T_: [out.append((n, r["level"], t["zh"], "，".join(x["en"] for x in T_ if x["zh"] == t["zh"]), t)) for t in OrderedDict((x["zh"], x) for x in T_[::-1]).values()]
            else: out.append((n, r["level"], r["zh"], "", None))
    if m := re.search(rf"^## {g}补\n(.*?)(?=^## |\Z)", (ROOT / "shared/glossary/place-tree.txt").read_text("utf8"), re.S | re.M):   # 照译名表层级的那几作，译名表没收的
        use(g); R_ = {tail(r): r for r in T(M + "gameplay/map.tsv")}
        for l in m[1].splitlines():
            if not l.strip() or l[0] == "#": continue
            up_, k, lv = [x.strip() for x in l.split("|")]; i = next(i for i, x in enumerate(out) if x[2] == up_) if up_ else -1; j = i + 1
            while up_ and j < len(out) and out[j][0] > out[i][0]: j += 1
            out.insert(j if up_ else len(out), (out[i][0] + 1 if up_ else 0, lv, plain(R_[k]["zh"]), plain(R_[k]["en"]), None))
    _c["ptree", g] = out; return out
def treehtml(X):
    h, d = "", -1
    for i, (n, lv, z, e, t) in enumerate(X):
        n = min(n, d + 1); h += "<ul>" * (n > d) + ("" if n > d else "</li>" + "</ul></li>" * (d - n)); d = n
        h += f'<li><div class="r" id="p{i}"><small>{"" if lv == "归类" else lv}</small>' + (f'<a href="#{t["slug"]}">{html.escape(z)}</a>' if t else html.escape(z)) + (f'<i class="en">{html.escape(e)}</i>' if e else "") + "</div>"
    return '<div class="tree">' + h + "</li>" + "</ul></li>" * d + "</ul></div>"
def placepage():
    """作品 › 地点：先是层级，再逐个列这一作的例句；只提到的放后面"""
    g = G; cur = f"{g}/places.html"; V, W = placeof(g, "去过"), placeof(g, "仅提及"); tm = lambda L: '<div class="tm">' + "".join(entry(cur, t, "h3", g, "places") for t in L) + "</div>"
    X = ptree(g); nt = sum(x[1] not in ("归类", "又称") for x in X)
    b = f'<h1>地点</h1><p class="note">《{GN[g]}》收录 {nt + len(W)} 处，例句只取自这一作。{link(cur, "library/places.html", "查看其他作品的地点 ›")}</p>' + (areafilm(cur) if g == "blackgate" else "") + f'<h2>层级（{nt}）</h2><p class="note">按“岛 › 街区 › 建筑 › 房间”排列。绿色的有例句，点击可跳转。</p>{treehtml(X)}<h2>译名与例句</h2>{tm(V)}'
    if W: b += f'<h2>仅提及（{len(W)}）</h2><p class="note">只在对白、档案或电话名录里提到，在这一作里没有去过。</p>{tm(W)}'
    use(g); page(cur, "地点", b, B + [("", "地点")])
def genplaces():
    """资料 › 地点 › 通用地点：每作都有的、别的城市和国家、泛称"""
    cur = "library/places/general.html"; D = grouped()[0]["地方"]; X = [("哥谭市", [t for L in D.values() for t in L if isgen(t) and t["category"] not in GENPLACE])] + [(k, D[k]) for k in GENPLACE]
    libpage("places/general", "通用地点", '<h1>通用地点</h1><p class="note">几乎每作都有的地名、别的城市和国家，以及不专指一处的叫法，例句取自各作。</p>' + "".join(f'<h2>{h}（{len(L)}）</h2><div class="tm">' + "".join(entry(cur, t, "h3") for t in L) + "</div>" for h, L in X), [("library/places.html", "地点")])
def lib_places():
    cur = "library/places.html"; b = '<h1>地点</h1><p class="note">按作品排列，几作都有的在每一作里各列一次。这里只列到建筑，房间见各作的页面。</p>'; e_ = lambda t: html.escape(t["zh"], quote=False); one = lambda L, u: "、".join(link(cur, f"{u}#{t['slug']}", z) for z, t in OrderedDict((e_(t), t) for t in L).items())
    for g in READY:
        X, W = ptree(g), placeof(g, "仅提及"); u = f"{g}/places.html"; D = OrderedDict(); top = ""
        for i, (n, lv, z, e, t) in enumerate(X):
            if n == 0: top = (i, z, lv); D[top] = []
            elif lv not in ("房间", "又称") or top[2] == "归类": D[top].append((i, z))   # 总目录只列到建筑，房间去各作的页看
        lone = [k for k, L in D.items() if not L]; go_ = lambda i, z: f'<a href="{rel(cur, u)}#p{i}">{html.escape(z)}</a>'
        b += f'<h2 id="{g}">《{GN[g]}》（{sum(x[1] not in ("归类", "又称") for x in X) + len(W)}）</h2><p class="go">{link(cur, u, "查看层级和例句 ›")}</p><dl class="f who">' + "".join(f"<dt>{k[1] if k[2] == '归类' else go_(k[0], k[1])}</dt><dd>{'、'.join(go_(*x) for x in L)}</dd>" for k, L in D.items() if L) + (f"<dt>其他</dt><dd>{'、'.join(go_(k[0], k[1]) for k in lone)}</dd>" if lone else "") + (f"<dt>仅提及</dt><dd>{one(W, u)}</dd>" if W else "") + "</dl>"
    u = "library/places/general.html"; L = [t for X in grouped()[0]["地方"].values() for t in X if isgen(t)]; b += f'<h2 id="general">通用地点（{len(L)}）</h2><p class="go">{link(cur, u, "查看例句 ›")}</p><p>{one(L, u)}</p>'
    libpage("places", "地点", b)
def orgof(g): return OrderedDict((k, Y) for k, L in grouped()[0]["组织"].items() if (Y := [t for t in L if g in usedin(t)]))
def orgpage():
    """作品 › 组织：这一作里出现过的，例句只列这一作的"""
    g = G; cur = f"{g}/organizations.html"; D = orgof(g); b = "".join(f'<h2>{k}（{len(L)}）</h2><div class="tm">' + "".join(entry(cur, t, "h3", g, "organizations") for t in L) + "</div>" for k, L in D.items())
    use(g); page(cur, "组织", f'<h1>组织</h1><p class="note">《{GN[g]}》里出现过 {sum(map(len, D.values()))} 个，包括只在对白和档案里提到的，每个最多列 3 句例句。{link(cur, "library/organizations.html", "查看其他作品的组织 ›")}</p>' + b, B + [("", "组织")])
def lib_organizations():
    cur = "library/organizations.html"; b = '<h1>组织</h1><p class="note">按作品排列，几作都有的在每一作里各列一次。点击名称查看译名与例句。</p>'
    for g in READY:
        D = orgof(g); u = f"{g}/organizations.html"
        if D: b += f'<h2 id="{g}">《{GN[g]}》（{sum(map(len, D.values()))}）</h2><p class="go">{link(cur, u, "查看全部例句 ›")}</p><dl class="f who">' + "".join(f'<dt>{k}</dt><dd>{"、".join(link(cur, f"{u}#{t["slug"]}", html.escape(t["zh"], quote=False)) for t in {x["zh"]: x for x in L[::-1]}.values().__reversed__())}</dd>' for k, L in D.items()) + "</dl>"
    libpage("organizations", "组织", b)
FILTER = '<script>q.oninput=()=>{const v=q.value.trim().toLowerCase();document.querySelectorAll("section").forEach(s=>{let c=0;s.querySelectorAll(".r").forEach(t=>{const h=!v||(t.textContent+(t.dataset.o||"")).toLowerCase().includes(v);t.hidden=!h;c+=h});s.hidden=!c})}</script>'
def whereis(cur, t):
    """名词页的“在哪儿”：从外到里"""
    L = [" › ".join([html.escape(r["section"])] * (not r["up"] or not r["up"][0]["terms"]) + [link(cur, tpath(u["terms"][0]), u["terms"][0]["zh"]) if u["terms"] else html.escape(u["zh"]) for u in r["up"]]) for r in WHEREIS.get(t["slug"], [])]
    return "；".join(L)
gs = lambda X: f' data-g="{" ".join(sorted({x[3] for x in X}))}"' if X else ""
GRP = OrderedDict([("人物", "people"), ("地方", "places"), ("组织", "organizations"), ("装备", "gadgets"), ("载具和武器", "vehicles-and-weapons"), ("物件和机关", "objects"), ("招式和战斗", "combat"), ("任务和挑战", "missions"), ("菜单和系统", "menus"), ("作品", "titles"), ("词句", "phrases")])  # 名词大类 → terms/groups/ 下的页名
def grouped():
    """{大类: {小类: [词]}}；小类带全站统一的编号，左栏和页内锚点都用它"""
    if "tg" not in _c:
        D = OrderedDict(); [D.setdefault(t["group"], OrderedDict()).setdefault(t["category"], []).append(t) for t in TERMS]; assert set(D) == set(GRP), set(D) ^ set(GRP)
        for k, X in D["地方"].items(): o = {x["slug"]: n for n, x in enumerate(x for r in PLACES if r["section"] == k for x in r["terms"])}; X.sort(key=lambda x: o.get(x["slug"], 999))  # 地点照层级
        _c["tg"] = D, {(g, k): i for i, (g, k) in enumerate(((g, k) for g in D for k in D[g]), 1)}
    return _c["tg"]
def homes():
    """名词 → 有内容的那一页：{编号: 地址#锚点}。地点、组织有自己的页；装备、招式、挑战、故事、人物到各自的页；剩下的在译名表"""
    if "homes" not in _c:
        g0, X = G, {}; put_ = lambda D, k, u: [D.setdefault(x, u) for x in k if x]; ge, mo, ch, st, pe = {}, {}, {}, {}, {}
        for k, (_, _, L) in gears().items(): [put_(ge, [a[1], *map(norm, a[2].split(" / "))], f"{next(g for g in RELEASE if g in a[4])}/gear.html#{a[0]}") for a in L]
        for k, (_, _, L) in moves().items(): [put_(mo, [n["zh"], norm(n["en"])], f"{next(g for g in RELEASE if g in G_)}/moves.html#{a}") for a, _, G_, _ in L for Y in G_.values() for n, _, _ in Y]
        for g in CHMAP: [put_(ch, [r["zh"], norm(r["en"])], f"{g}/challenges/index.html#c{k}") for k, (r, _, _) in chmaps(g).items()]
        use("knight"); [put_(ch, [ctitle(d)["zh"], norm(ctitle(d)["en"])], f"knight/challenges/index.html#c{k}") for k, d in challenges().items()]
        for g in ("city", "knight"): use(g); R, L = gothams(); [put_(st, [R[k + "_a"]["zh"], norm(R[k + "_a"]["en"])], f"{g}/stories/index.html#s{k}") for k in L]
        for k, v in N.items(): put_(pe, [v["zh"], norm(v["en"]), *v["alias"].split("、")], ALIAS.get(f"people/{k}.html", f"people/{k}.html"))
        for x, k in SHORTNAME.items(): pe.setdefault(x, f"people/{k}.html")
        use(g0); W = {"人物": (pe,), "装备": (ge, mo), "载具和武器": (ge, mo), "物件和机关": (ge,), "招式和战斗": (mo, ge), "任务和挑战": (ch,), "作品": (st,)}
        for t in TERMS: X[t["slug"]] = (next((f"{g}/places.html" for h in ("去过", "仅提及") for g in RELEASE if placein(t).get(g) == h), "library/places/general.html") + "#" + t["slug"]) if t["group"] == "地方" else next((f"{g}/organizations.html#{t['slug']}" for g in RELEASE if g in usedin(t)), "") if t["group"] == "组织" else next((D[x] for D in W.get(t["group"], ()) for x in (t["zh"], norm(t["en"])) if x in D), "")
        _c["homes"] = X
    return _c["homes"]
tpath = lambda t: homes()[t["slug"]] or "library/glossary.html#" + t["slug"]
def pick(W):
    """“只看这一作用到的”下拉框。W = 每个词用在哪几作"""
    return '<label>只看这一作用到的 <select id="kn"><option value="">全部</option>' + "".join(f'<option value="{g}">{GN[g]}（{n:,}）</option>' for g in READY if (n := sum(g in w for w in W))) + "</select></label>"
def lib_glossary():
    """译名表：全部名词一张表，按大类分节，可按类别、作品筛选"""
    cur = "library/glossary.html"; D, _ = grouped(); ex = examples(); q = lambda v: html.escape(v, quote=False); used = {t["slug"]: {x[3] for x in ex.get(t["slug"], ())} for t in TERMS}
    b = f'<h1>译名表</h1><p class="note">全系列通用，共 {len(TERMS):,} 个词。中文带链接的，点击查看详细内容。{link(cur, "library/contexts.html", "同一英文词的分场合译法 ›")}</p><input class="find" id="q" type="search" placeholder="中文、英文、旧译名" aria-label="搜译名"><p>{pick(used.values())}</p><p class="note" id="none" hidden>没有找到。</p>'
    for g, K in D.items():
        b += f'<h2 id="g-{GRP[g]}">{"地点" if g == "地方" else g}（{sum(map(len, K.values())):,}）</h2><table class="term gl"><tr class="hd"><th>中文</th><th>英文</th><th>类别</th><th>说明</th></tr>'
        for k, L in K.items():
            for t in L:
                u = homes()[t["slug"]]; m = [q(t["note"])] * bool(t["note"]) + [f'旧译名：{q(t["old"].replace("/", "、"))}'] * bool(t["old"]) + [f'<a href="{rel(cur, "origins/intelligence.html")}#{a}">{w or "哥谭情报"}的介绍 ›</a>' for w, a in landmark(t)] + [f"依据：{q(t['basis'])}"] * bool(t["basis"]) + ([f'<a href="{rel(cur, "search.html")}?q={urllib.parse.quote(t["en"])}">搜例句 ›</a>'] if used[t["slug"]] else ["游戏中没有完整语句"])
                b += f'<tr id="{t["slug"]}" data-g="{" ".join(sorted(used[t["slug"]]))}"><td>' + (f'<a href="{rel(cur, u)}">{q(t["zh"])}</a>' if u else q(t["zh"])) + f'</td><td class="en">{q(t["en"])}</td><td class="note">{k}</td><td class="note">{"；".join(m)}</td></tr>'
        b += "</table>"
    libpage("glossary", "译名表", b + "<script>" + GLOSSJS + "</script>")
GLOSSJS = """(()=>{const R=[...document.querySelectorAll(".gl tr:not(.hd)")].map(r=>[r,r.textContent.toLowerCase().replace(/’/g,"'")]),S=[...document.querySelectorAll("main .sec")];
const go=()=>{const v=q.value.trim().toLowerCase().replace(/’/g,"'"),g=kn.value;let n=0;R.forEach(([r,t])=>{const h=(!v||t.includes(v))&&(!g||r.dataset.g.split(" ").includes(g));r.hidden=!h;n+=h});S.forEach(s=>{s.hidden=!s.querySelector("tr:not(.hd):not([hidden])");if(v)s.open=true});none.hidden=!!n};
q.oninput=kn.onchange=go;if(q.value||kn.value)go()})()"""
def contexts():
    cur = "library/contexts.html"; D = OrderedDict(); [D.setdefault(r["section"], []).append(r) for r in rd(ROOT / "shared/glossary/contexts.tsv")]; q = lambda s: html.escape(s, quote=False)
    b = '<h1>分场合的译法</h1><p class="note">同一英文词在不同场合的不同译法。</p><input class="find" id="q" type="search" placeholder="中文或英文" aria-label="筛选">' + "".join(f'<section id="c{i}"><h2>{k}</h2><div class="scroll"><table><tr><th>英文</th><th>适用场合</th><th>译成</th><th>例</th></tr>' + "".join(f'<tr class="r"><td>{q(r["en"])}</td><td>{q(r["where"]) or "都这样"}</td><td>{q(r["zh"])}</td><td>{q(r["example"])}</td></tr>' for r in L) + "</table></div></section>" for i, (k, L) in enumerate(D.items()))
    libpage("contexts", "分场合的译法", b + FILTER, [("library/glossary.html", "译名表")])
# ---- 搜索
# ---- 资料：跨作品的谜语、录音、故事
def libpage(k, t, b, up=()): page(f"library/{k}.html", t, b, [("index.html", "首页"), *([("library/index.html", "资料")] if k != "index" else []), *up, ("", t)])
def alltapes():
    """全系列的录音：[(作品, 那一盘的标题, 句子)…]"""
    if "tapes" in _c: return _c["tapes"]
    out = []
    for g, fs, key in (("asylum", ["interview-tapes"], lambda s: s.split("TAPE_")[1]), ("city", ["interview-tapes"], lambda s: s), ("knight", ["audio-tapes"], lambda s: re.sub(r"_\d+[a-z]?$", "", s)), ("origins", ["audio-files"], lambda s: s), ("shadow", ["patient-tapes"], lambda s: s.split("/")[0])):
        use(g); D = OrderedDict()
        for c in C:
            if Path(c["file"]).stem in fs:
                for x in T(c["file"]): D.setdefault((c["file"], key(x["scene"])), []).append(x)
        no = dict(one=1, two=2, three=3, four=4, five=5, six=6); KO = ["vill_meet", "stagg", "film", "hideout", "ak_sc", "side_pyg"]; at = lambda L, x: next((i for i, y in enumerate(L) if y in x), len(L))
        o = {"knight": lambda k: (k[0] != "main-game/archives/audio-tapes.tsv", at(KO, k[1]), no.get(k[1].rsplit("_", 1)[-1], 0)), "city": lambda k: (at([f"/{x}" for x, _ in CITYTAPE], k[1]), k[1]), "shadow": lambda k: 0}.get(g, lambda k: k[1])  # 先后跟各作自己的录音页一样
        for k in sorted(D, key=o):
            h = [x for x in D[k] if tail(x).lower() == "title"]; out.append((g, tx(h[0]["zh"]) if h else "电话留言" if "J_Answer" in k[1] else "", [{**x, "scene": k[1], "file": k[0]} for x in D[k] if x not in h]))
    _c["tapes"] = out; return out
def tapewho():
    """谁 → 他在里头说话的录音；没有一个有名字的人的归 others"""
    if "tapewho" in _c: return _c["tapewho"]
    import tree; W = {}
    for t in alltapes():
        K = {DATA[t[0]]["BYSP"].get(x["speaker"]) for x in t[2]}; K = {k for k in K if k and N[k]["cat"] == "有名有姓"} or {"others"}
        for k in K: W.setdefault(k, []).append(t)
    _c["tapewho"] = D = OrderedDict((k, W[k]) for L in tree.groups().values() for k in L if k in W); D["others"] = W.get("others", []); return D
def tapeat(t):
    """这一段录音的地址：本体的在 作品/tapes.html，DLC 的在那个 DLC 的页上"""
    g0 = G; use(t[0]); x = t[2][0]; u = f"{t[0]}/tapes.html" if x["file"].startswith("main-game/") else url(x["file"]); use(g0); return f"{u}#{aid(x['id'])}"
def tapelinks(cur, k):
    """人物页上的“录音”：每作几段，点了到那一作录音页里他的第一段"""
    D = OrderedDict(); [D.setdefault(t[0], []).append(tapeat(t)) for t in tapewho().get(k, ())]
    return "录音：" + "、".join(f'<a href="{rel(cur, X[0].split("#")[0])}#{X[0].split("#")[1]}">《{GN[g]}》{len(X)} 段</a>' for g, X in D.items()) if D else ""
def lib_tapes():
    """按作品排，标题照各作录音页里的小标题（那几页先生成）"""
    cur = "library/tapes.html"; A = Counter(t[0] for t in alltapes()); b = f'<h1>录音</h1><p class="note">全系列共 {sum(A.values())} 段，按作品排列。点击名称查看全文。</p>'; cl = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", re.sub(r'<span class="en">.*?</span>', "", x))).strip()
    for g in READY:
        u = f"{g}/tapes.html"
        if not A[g]: continue
        H = [(m[1], m[2], cl(m[3])) for m in re.finditer(r'<h([23])[^>]*? ?id="([^"]+)"[^>]*>(.*?)</h\1>', (OUT / u).read_text("utf8"), re.S)]; D = OrderedDict(); last = ""; assert (OUT / u).exists() and u in WROTE and H, u
        for n, (lv, i, z) in enumerate(H):
            if lv == "2" and n + 1 < len(H) and H[n + 1][0] == "3": last = z; continue
            if lv == "3": D.setdefault(last, []).append((i, z)); continue
            m = re.fullmatch(r"(.*?)(第 \d+ 盘：.*)", z); D.setdefault(m[1] if m else z, []).append((i, m[2] if m else "全文"))
        D = OrderedDict((k, [(f"{u}#{i}", z) for i, z in L]) for k, L in D.items()); use(g)
        for t in alltapes():
            if t[0] == g and not t[2][0]["file"].startswith("main-game/"): L_ = D.setdefault(next(c["part"] for c in C if c["file"] == t[2][0]["file"]), []); L_.append((tapeat(t), f"第 {len(L_) + 1} 段：" + (t[1] or "、".join(x for x in OrderedDict.fromkeys(y["speaker"] for y in t[2]) if x))))
        assert (n_ := sum(map(len, D.values()))) == A[g], ("录音目录漏了", g, n_, A[g])
        b += f'<h2 id="{g}">《{GN[g]}》（{A[g]}）</h2><p class="go">{link(cur, u, "查看全文 ›")}</p><dl class="f who">' + "".join(f"<dt>{k}</dt><dd>" + "、".join(f'<a href="{rel(cur, i.split("#")[0])}#{i.split("#")[1]}">{z}</a>' for i, z in L) + "</dd>" for k, L in D.items()) + "</dl>"
    libpage("tapes", "录音", b)
def lib_riddles():
    cur = "library/riddles.html"; b = ""; tot = 0
    for g in READY:
        use(g)
        if not (GP / "riddle-answers.tsv").exists(): continue
        A = {r["id"]: r["answer"] for r in rd(GP / "riddle-answers.tsv")}; R = {r["id"]: r for r in T("main-game/archives/riddles.tsv")}; num = lambda i: int(re.split("[/_]", i)[-1]); tot += len(A); b += f'<h2 id="{g}">《{GN[g]}》（{len(A)}）</h2>'
        for k, t in REGION[g]:
            X = sorted((i for i in A if re.split("[/_]", i)[1] == k), key=num); b += f"<h3>{t}（{len(X)}）</h3>" + "".join(f'<div class="rid">{pic(cur, f"{g}/riddles", "_".join(i.split("/")[1:]), "rdp")}{tx(R[i]["zh"])}<span class="en">{tx(R[i]["en"])}</span><details><summary>查看谜底</summary><p class="a">{tx(A[i])}</p></details></div>' for i in X)
        if g == "city": b += cityriddles(cur, "h3"); tot += 5
    X_ = [(g, u, t) for g, u, t in (("asylum", "gameplay/riddler-challenges", "谜语人挑战"), ("asylum", "side-missions/riddler", "谜语人的台词"), ("city", "gameplay/riddler-challenges", "谜语人挑战"), ("city", "side-missions/riddler", "谜语人的台词"), ("city", "side-missions/riddler-informants", "审问谜语人的线人"), ("origins", "gameplay/riddler-challenges", "英格玛的谜题"), ("origins", "side-missions/enigma", "英格玛的台词"), ("knight", "gameplay/riddler-challenges", "谜语人挑战"), ("knight", "side-missions/riddler", "谜语人和猫女"), ("vr", "gameplay/riddler-grid", "谜语人网格"), ("vr", "side-missions/riddler", "谜语人的嘲讽"))]
    b += '<h2 id="more">谜语人的其他内容</h2><div class="idx">' + "".join(row(cur, f"{g}/main-game/{u}.html", t, f"《{GN[g]}》") for g, u, t in X_) + "</div>"
    libpage("riddles", "谜语", f'<h1>谜语</h1><p class="note">全系列共 {tot} 条，按作品与地点分类。扫描谜语的谜底来自攻略。《阿卡姆起源》《阿卡姆起源 黑门监狱》《阿卡姆之影》没有此类扫描谜语。</p>' + b)
def lib_stories():
    cur = "library/stories.html"; b = '<h1>故事</h1><p class="note">点击标题阅读全文，中英对照。</p>'
    for g in ("city", "knight"):
        use(g); R, L = gothams(); b += f'<h2 id="{g}">《{GN[g]}》：{STORY[g][1]}（{len(L)}）</h2><div class="idx">' + "".join(f'<div>{link(cur, f"{g}/stories/{x}.html", str(int(x)) + "　" + tx(R[x + "_a"]["zh"]))}<i class="en">{ttl(R[x + "_a"]["en"])}</i></div>' for x in L) + "</div>"
    use("origins"); D = {tail(r): r for r in T("main-game/archives/intelligence.tsv")}; L = sorted((k for k in D if re.fullmatch(r"Location\d+", k) and "LocationDescription" + k[8:] in D), key=lambda k: int(k[8:]))
    b += f'<h2 id="origins">《{GN["origins"]}》：哥谭情报（{len(L)}）</h2><div class="idx">' + "".join(f'<div><a href="{rel(cur, "origins/intelligence.html")}#{aid(D[k]["id"])}">{tx(D[k]["zh"])}</a><i class="en">{ttl(D[k]["en"])}</i></div>' for k in L) + "</div>"
    b += '<h2 id="more">其他文献</h2><div class="idx">' + "".join(row(cur, u, t, GN[u.split("/")[0]]) for u, t in (("asylum/chronicle.html", "阿卡姆编年史"), ("blackgate/notes.html", "猫女的字条"), ("shadow/echoes.html", "回声：前作的回忆"), ("shadow/pinkney-log.html", "赛勒斯·平克尼的日志"))) + "</div>"
    libpage("stories", "故事", b)
def gears():
    """shared/gear.txt → {页名: (小类, 说明, [(锚点, 中文, 英文, 是什么, {作品: (主说明的行, 升级的行)}, 小组, 是不是变种)…])}"""
    if "gear" in _c: return _c["gear"]
    D, IX = OrderedDict(), {}
    for g in READY:
        use(g)
        for c in C:
            for x in T(c["file"]):
                p = x["id"].split("/"); [IX.setdefault((g, "/".join(p[-n:])), OrderedDict()).setdefault(x["id"], x) for n in range(1, len(p) + 1)]
    def one(g, i):
        X = IX.get((g, i), {}); X = [x for k, x in X.items() if not k.startswith(("PC/", "online/"))] or list(X.values()); assert X and len({x["zh"] for x in X}) == 1, ("gear.txt 的编号找不到或不止一条", g, i, len(X)); x = X[0]
        b = re.sub(r"(_Desc|Desc|_desc|_DESCRIPTION|LongDesc|Description)$", "", re.sub("LongDesc$", "", x["id"])); q = next((y for k in (b, b + "_NAME", b + "_title", b + "_name", b + "_TITLE", b + "_Title") for y in IX.get((g, k), {}).values() if y is not x), None); return x, q
    for l in (ROOT / "shared/gear.txt").read_text("utf8").splitlines():
        if l.startswith("## "): (k, t, n), h = l[3:].split(" | "), ""; D[k] = (t, n, [])
        elif not l or l[0] == "#": continue
        elif l[0] == "=": h = l[2:]
        elif l[0] in "[+": up, a, z, e, w = re.fullmatch(r"(\+?)\[([\w-]+)\] (.*?) \| (.*?) \| (.*)", l).groups(); D[k][2].append((a, z, e, w, OrderedDict(), h, bool(up)))
        else: g, op, ids = re.fullmatch(r"(\w+)([:>-]) ?(.*)", l).groups(); D[k][2][-1][4].setdefault(g, ([], []))[op == ">"].extend(one(g, i) for i in ids.split())
    _c["gear"] = D; return D
def gear():
    """作品 › 武器装备：这一作有的，一件一件列说明和图（资料都按作品分，几作都有的每作各列，互相链接）。资料栏的“武器装备”只是目录，指到这里"""
    g = G; cur = f"{g}/gear.html"; en = {}; [en.setdefault(norm(t["en"]), t) for t in TERMS]; n_ = 0; b = ""
    def item(L, z=None): return "".join(f'<p class="bi">{(f"<b>{tx(q["zh"])}</b><br>" if q and q["zh"] != z else "")}{tx(x["zh"])}<span class="en">{tx(x["en"])}</span></p>' for x, q in L)
    for t, h, X in gearof(g):
        b += f'<h2>{t}{"：" + h if h else ""}（{len(X)}）</h2>'; n_ += len(X); base = False
        for a, z, e, w, G_, _, up in X:
            use(g); t_ = "h4" if up and base else "h3"; base = base or not up; tm = next((t for t in TERMS if t["zh"] == z), None) or en.get(norm(e)); more = [q for q in READY if q in G_ and q != g]; L, U = G_[g]
            b += f'<{t_} id="{a}">{icon(cur, "gear", a, [x["id"] for l in G_.get("origins", ((), ())) for x, _ in l])}{z}<span class="en">{e}</span></{t_}>' + ((shot(cur, GEARPIC.get(a, ""), "gi") or pic(cur, "gadgets", GADPIC.get(a, ""), "gi") if g == "knight" else "") or upg(cur, g, [x["id"] for l in (L, U) for x, _ in l]).replace('class="upg"', 'class="gi"') or (pic(cur, "vr/upg", a, "gi") if g == "vr" else "")) + (item(L, z) or f"<p>{w}</p>")
            if U: b += f'<details class="up"><summary>升级（{len(U)}）</summary>{item(U)}</details>'
            m = ([f'也出现在：{"、".join(link(cur, f"{q}/gear.html#{a}", f"《{GN[q]}》") for q in more)}'] if more else []) + ([f"""<a href="{rel(cur, "search.html")}?q={urllib.parse.quote(tm["en"])}&amp;g={g}">搜例句 ›</a>"""] if tm else []); b += f'<p class="note">{"　".join(m)}</p>' if m else ""
    use(g); page(cur, "武器装备", f'<h1>武器装备</h1><p class="note">《{GN[g]}》共 {n_} 件，变种列在所属装备之下。说明取自游戏原文，游戏里没有说明的由本站补一句简介。{link(cur, "library/gear.html", "查看其他作品的武器装备 ›")}</p>' + b, B + [("", "武器装备")])
def gearof(g):
    """这一作的装备：[(大类, 小组, [gears() 里的一件…])…]"""
    return [(t, h, Y) for t, _, L in gears().values() for h, X in itertools.groupby(L, key=lambda x: x[5]) if (Y := [x for x in X if g in x[4]])]
MVSKIP = re.compile(r"PROMPT|Prompt|Locked|Secret|Category|Moves|Page|(Com|Nav|Pred|Mobile|Combat|Predator|Gadgets\d?|Batmobile|BatmobileWeapons|Batsuit|Agility|Defense)$|UNLOCK")
def moves():
    """shared/moves.txt → {页名: (大类, 说明, [(锚点, 名字的行, {作品: [(名字, 说明, 操作)…]}, 小组)…])}。名字和说明从各作的升级文件按英文名取"""
    if "moves" in _c: return _c["moves"]
    IG = {(g, x["id"]) for _, _, X in gears().values() for *_, G_, _, _ in X for g, L in G_.items() for l in L for x, _ in l}; A, need = {}, set(); key = lambda s: re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s.lower().replace("beat down", "beatdown"))).strip()
    for g, f in (("asylum", "upgrades"), ("city", "upgrades"), ("origins", "upgrades"), ("knight", "upgrades"), ("shadow", "skills")):
        use(g); D = OrderedDict()
        for r in T(f"{M}gameplay/{f}.tsv"):
            k = tail(r)
            if g == "shadow": m = re.fullmatch(r"ui_waynetechskill_(\w+?_\w+)_(name|desc|tut)", k); p = m and {"name": "n", "desc": "d", "tut": "c"}[m[2]]
            else: m = None if r["scene"] != "GFxUI/Upgrade" or MVSKIP.match(k) else re.fullmatch(r"(.*?)_?(LongDesc|Desc|mini|Title|Controls\d*)?", k); p = m and {"LongDesc": "l", "Desc": "d", "mini": "m", None: "n", "Title": "n"}.get(m[2], "x")
            if g == "knight" and p == "d" and not k.endswith("_Desc"): p = "x"  # 《阿卡姆之城》留下的旧说明
            if p: D.setdefault(m[1], {}).setdefault(p, r)
        for v in D.values():
            n, d = v.get("m") or v.get("n"), v.get("l") or v.get("d")
            if n and d: k = key(n["en"]); A.setdefault(k, OrderedDict()).setdefault(g, []).append((n, d, v.get("c"))); any((g, v[x]["id"]) in IG for x in "ld" if x in v) or need.add(k)
    D, h, used = OrderedDict(), "", set()
    for l in (ROOT / "shared/moves.txt").read_text("utf8").splitlines():
        if l.startswith("## "): k, t, n = l[3:].split(" | "); D[k] = (t, n, []); h = ""
        elif not l or l[0] == "#": continue
        elif l[0] == "=": h = l[2:]
        elif l[0] == "!": used |= {x.strip() for x in l[1:].split(" | ")[0].split(",")}
        else:
            a, ks = re.fullmatch(r"\[([\w-]+)\] (.*)", l).groups(); K = [x.strip() for x in ks.split(",")]; used |= set(K); G_ = OrderedDict((g, X) for g in READY if (X := [y for x in K for y in A.get(x, {}).get(g, [])])); assert G_, ("moves.txt 的英文名找不到", a, K)
            D[k][2].append((a, next(A[x][g][0][0] for x in K if x in A for g in A[x]), G_, h))
    assert not need - used, ("招式没归类", sorted(need - used)); _c["moves"] = D; return D
def upg(cur, g, ids):
    """升级界面里的配图：images/作品/upg/编号.webp"""
    for i in ids:
        k = re.sub(r"_?(LongDesc|Desc|mini|Title)$", "", i.split("/")[-1]); k = k if k in PICS.get(f"{g}/upg", ()) else re.sub(r"_?(LongDesc|Desc|mini|Title)$", "", k)
        if k in PICS.get(f"{g}/upg", ()): return pic(cur, f"{g}/upg", k, "upg")
    return ""
def moveof(g):
    """这一作的招式：[(大类, 小组, [(锚点, 总名的行, {作品: [(名字, 说明, 操作)…]})…])…]"""
    return [(t, h, Y) for t, _, L in moves().values() for h, X in itertools.groupby(L, key=lambda x: x[3]) if (Y := [x for x in X if g in x[2]])]
def movepage():
    """作品 › 招式与升级：写法跟 gear() 一样，只写这一作自己的名字、说明、图"""
    g = G; cur = f"{g}/moves.html"; b = ""; n_ = 0
    for t, h, X in moveof(g):
        b += f'<h2>{t}{"：" + h if h else ""}（{len(X)}）</h2>'; n_ += len(X)
        for a, n, G_, _ in X:
            use(g); L = G_[g]; z = L[0][0]; more = [q for q in READY if q in G_ and q != g]
            b += f'<h3 id="{a}">{icon(cur, "move", a, [x["id"] for Y in G_.get("origins", ()) for x in Y if x])}{tx(z["zh"])}<span class="en">{tx(ttl(z["en"]))}</span></h3>' + upg(cur, g, [x["id"] for Y in L for x in Y if x]).replace('class="upg"', 'class="gi"')
            b += "".join(dict.fromkeys(f'<p class="bi">{f"<b>{tx(nm["zh"])}</b><br>" if nm["zh"] != z["zh"] else ""}{tx(d["zh"])}<span class="en">{tx(d["en"])}</span></p>' + (f'<p class="note bi">{tx(c["zh"])}<span class="en">{tx(c["en"])}</span></p>' if c else "") for nm, d, c in L))
            if more: b += f'<p class="note">也出现在：{"、".join(link(cur, f"{q}/moves.html#{a}", f"《{GN[q]}》") for q in more)}</p>'
    use(g); page(cur, "招式与升级", f'<h1>招式与升级</h1><p class="note">《{GN[g]}》共 {n_} 项，说明取自游戏原文。装备自身的升级见{link(cur, f"{g}/gear.html", "武器装备")}。{link(cur, "library/moves.html", "查看其他作品的招式与升级 ›")}</p>' + b, B + [("", "招式与升级")])
def lib_moves():
    cur = "library/moves.html"; b = f'<h1>招式与升级</h1><p class="note">按作品排列，几作都有的在每一作里各列一次。点击名称查看效果。装备自身的升级见{link(cur, "library/gear.html", "武器装备")}。</p>'
    for g in READY:
        X = moveof(g); u = f"{g}/moves.html"
        if X: b += f'<h2 id="{g}">《{GN[g]}》（{sum(len(L) for *_, L in X)}）</h2><p class="go">{link(cur, u, "查看全部说明 ›")}</p><dl class="f who">' + "".join(f'<dt>{h or t}</dt><dd>{"、".join(link(cur, f"{u}#{x[0]}", tx(x[2][g][0][0]["zh"])) for x in L)}</dd>' for t, h, L in X) + "</dl>"
    libpage("moves", "招式与升级", b)
SKSRC = {"c": ("city", M + "gameplay/skins.tsv"), "k": ("knight", M + "gameplay/skins.tsv"), "s": ("knight", M + "archives/showcase.tsv"), "o": ("origins", M + "gameplay/skins.tsv"), "m": ("origins", "multiplayer/gameplay/items.tsv"), "b": ("blackgate", M + "gameplay/gadgets.tsv")}
def skins():
    """shared/skins.txt → {页内大类: (名字, [(锚点, 中文, 小组, [(作品, 出处代号, 名字的行, [说明的行…])…])…])}"""
    if "skins" in _c: return _c["skins"]
    g0, IX, D, h, used = G, {}, OrderedDict(), "", set()
    for k, (g, f) in SKSRC.items(): use(g); IX[k] = {(r["id"].split("/")[0] if k in "cko" else tail(r)).lower() + ("" if k not in "cko" else "/" + tail(r).lower()): r for r in T(f) if k not in "cko" or r["scene"].lower().endswith("charselect") and tail(r).lower() in ("name", "source")}
    def one(x):
        k, i = x.split(":"); X = IX[k]; i = i.lower(); K = [i + "/name", i + "/source"] if k in "cko" else [i, i + "_desc"] if k in "sm" else [f"inv_{i}_title", f"inv_{i}_description", f"inv_{i}_howto_unlock"]; assert K[0] in X, ("skins.txt 的编号找不到", x)
        used.update((k, y) for y in K); return SKSRC[k][0], k, X[K[0]], [X[y] for y in K[1:] if y in X and "TEMP" not in X[y]["en"]]
    for l in (ROOT / "shared/skins.txt").read_text("utf8").splitlines():
        if l.startswith("## "): k, z = l[3:].split(" | "); D[k] = (z, []); h = ""
        elif not l or l[0] == "#": continue
        elif l[0] == "=": h = l[2:]
        else: a, z, w = re.fullmatch(r"\[([\w-]+)\] (.*?) \| (.*)", l).groups(); D[k][1].append((a, z, h, [one(x) for x in w.split()]))
    miss = [(k, y) for k in "ckom" for y in IX[k] if (k, y) not in used and (y.endswith("/name") or k == "m" and "/HeroSkin/" in IX[k][y]["id"])]; assert not miss, ("战衣没归类", miss); use(g0); _c["skins"] = D; return D
SKSAME = {("origins", "arkham-origins"): "batman"}  # 联机版的“《阿卡姆起源》版”就是默认装扮
SKDEF = {"batman": "BatmanMK8", "robin": "Robin", "nightwing": "Nightwing", "catwoman": "Catwoman"}  # 《阿卡姆骑士》默认装扮 → 图鉴里的图
NOPC = {"knight": set("blackest-night new-52-graphic earth-2 animated catwoman-animated alex-ross jim-lee robin-damian batgirl-tv batgirl-new-52 classic-tv justice-league-3000".split())}  # 文字里有名字、PC 版没有角色包（Playable_*.upk）的；后两套是 PlayStation 4 限定，图鉴里有图
def skinpic(cur, a, X, g):
    """战衣的图：只用这一作自己的，没有就空着，不借别作的。《阿卡姆骑士》用图鉴里的"""
    if g == "knight": return next((y for _, s_, n, _ in X if s_ == "s" and (y := shot(cur, tail(n)))), "") or shot(cur, SKDEF.get(a, ""))
    return pic(cur, f"{g}/skins", SKSAME.get((g, a), a), "th")
def skinof(g):
    """这一作的战衣：[(大类, 小组, [(锚点, 中文, 小组, 各作的行)…])…]"""
    return [(t, h, Y) for t, L in skins().values() for h, X in itertools.groupby(L, key=lambda x: x[2]) if (Y := [x for x in X if any(y[0] == g for y in x[3])])]
def skinpage():
    """作品 › 战衣与皮肤：一套一格，图在左；只写这一作自己的名字和说明"""
    g = G; cur = f"{g}/skins.html"; b = ""; n_ = 0; last = ""; O = skinof(g); tot = Counter(); [tot.update({t: len(X)}) for t, _, X in O]; pk = any(x[1] == g for x in PACKS)
    for t, h, X in O:
        b += (f"<h2>{t}（{tot[t]}）</h2>" if t != last else "") + (f"<h3>{h}</h3>" if h else "") + '<div class="gal sk">'; last = t; n_ += len(X)
        for a, z, _, V in X:
            use(g); M_ = [v for v in V if v[0] == g]; S_ = OrderedDict(); more = list(OrderedDict.fromkeys(v[0] for v in V if v[0] != g and a not in NOPC.get(v[0], ()))); [put(r, cur, a) for _, s_, n, d in M_ if s_ != "s" for r in [n, *d]]
            for _, s_, n, d in M_: S_.setdefault((tx(n["zh"]), tx(ttl(n["en"]))), OrderedDict()).update((f'<p>{tx(r["zh"])}<span class="en">{tx(r["en"])}</span></p>', 1) for r in d)
            p_ = skinpic(cur, a, V, g)
            bare = lambda v: re.sub("蝙蝠侠|皮肤|战衣|罗宾|夜翼|猫女|版|[《》：™ ]", "", v); seen = set(); x = ""
            for (c, e), d in S_.items():  # 只差“蝙蝠侠”“皮肤”这种字的名字算同一个，不重复列
                if bare(c) not in seen: x += f'<span class="en">{e}</span>' if bare(c) == bare(z) else f'<p>{c}<span class="en">{e}</span></p>'
                seen.add(bare(c)); x += "".join(d)
            w = "PC 版没有这套皮肤，只有名称。" if a in NOPC.get(g, ()) else "仅联机版。" if all(v[1] == "m" for v in M_) else ""; w += f'也出现在：{"、".join(link(cur, f"{q}/skins.html#{a}", f"《{GN[q]}》") for q in more)}' if more else ""
            b += f'<div id="{a}">{p_ or "<i class=th></i>"}<b>{z}</b><div>{x}{f"""<p class="soon">{w}</p>""" if w else ""}</div></div>'
        b += "</div>"
    use(g); page(cur, "战衣与皮肤", f'<h1>战衣与皮肤</h1><p class="note">《{GN[g]}》共 {n_} 套，名称与说明取自游戏原文。{link(cur, f"{g}/dlc/packs.html", "查看皮肤包 ›") + "　" if pk else ""}{link(cur, "library/skins.html", "查看其他作品的战衣与皮肤 ›")}</p>' + b, B + [("", "战衣与皮肤")])
def lib_skins():
    cur = "library/skins.html"; b = '<h1>战衣与皮肤</h1><p class="note">按作品排列，几作都有的在每一作里各列一次。点击名称查看图和说明。</p>'
    for g in READY:
        O = skinof(g); u = f"{g}/skins.html"; D = OrderedDict(); [D.setdefault(t, []).extend(X) for t, _, X in O]
        if O: b += f'<h2 id="{g}">《{GN[g]}》（{sum(map(len, D.values()))}）</h2><p class="go">{link(cur, u, "查看全部图和说明 ›")}</p><dl class="f who">' + "".join(f'<dt>{t}</dt><dd>{"、".join(link(cur, f"{u}#{x[0]}", x[1]) for x in L)}</dd>' for t, L in D.items()) + "</dl>"
    libpage("skins", "战衣与皮肤", b)
def inlib():
    """资料栏（武器装备、招式与升级、战衣、挑战）已经列出的原文：{(作品, 中文, 英文): (页, 锚点)}。玩法页里就不再列"""
    if "inlib" in _c: return _c["inlib"]
    g0, D = G, {}; add = lambda g, r, u, a: r and D.setdefault((g, r["zh"], r["en"]), (u, a))
    for k, (_, _, L) in gears().items():
        for a, z, _, _, G_, _, _ in L: [add(g, r, f"{g}/gear.html", a) for g, V in G_.items() for i, l in enumerate(V) for x, q in l for r in (x, q) if r is x or r and (i or True)]
    for k, (_, _, L) in moves().items(): [add(g, r, f"{g}/moves.html", a) for a, _, G_, _ in L for g, Y in G_.items() for x in Y for r in x]
    for _, L in skins().values(): [add(g, r, f"{g}/skins.html", a) for a, _, _, X in L for g, s_, n, d in X if s_ != "s" for r in [n, *d]]
    for g in CHMAP:
        u = f"{g}/challenges/index.html"
        for k, (r, d, _) in chmaps(g).items(): add(g, r, u, "c" + k); add(g, d, u, "c" + k)
        R = T(M + "gameplay/challenges.tsv"); O = {tail(r) for r in R if r["scene"] == "GFxUI/Modifiers"}; gd = {re.search(r"\d+", tail(r))[0] + "".join(re.findall("_DK|_NB", tail(r))) for r in R if r["scene"].endswith("/Challenge") and re.match(r"Pred_?goal(Desc_\d+|_\d+_Desc)", tail(r), re.I)}
        for r in R:
            k = tail(r)
            if (m := re.fullmatch(r"CT_(\d+)_C\d_(Title|Goal|Description)", k)) and r["scene"] == "GFxUI/CombatTraining": add(g, r, u, "c" + m[1])
            elif r["scene"].endswith("/Challenge") and re.fullmatch(r"Pred_?goal(?:Desc_\d+|_\d+(?:_Desc)?(?:_DK|_NB)?)", k, re.I) and re.search(r"\d+", k)[0] + "".join(re.findall("_DK|_NB", k)) in gd: add(g, r, u, "goals")
            elif r["scene"] == "GFxUI/Modifiers" and k.startswith("Mod_") and k.endswith(("_Title", "_Desc")) and {re.sub("_(Title|Desc)$", "", k) + x for x in ("_Title", "_Desc")} <= O: add(g, r, u, "modifiers")
    use(g0); _c["inlib"] = D; return D
OWN = {"gear": ("武器装备", "件"), "moves": ("招式与升级", "项"), "skins": ("战衣与皮肤", "套")}
def ownlist(k, g):
    """这一作有的装备 / 招式 / 战衣：[(大类, 小组, 名字, 英文, 资料栏地址, 锚点)…]"""
    if k == "gear": return [(t, h, z, e, f"{g}/gear.html", a) for t, _, L in gears().values() for a, z, e, _, G_, h, _ in L if g in G_]
    if k == "moves": return [(t, h, G_[g][0][0]["zh"], ttl(G_[g][0][0]["en"]), f"{g}/moves.html", a) for t, _, L in moves().values() for a, _, G_, h in L if g in G_]
    return [(t, h, z, "", f"{g}/skins.html", a) for t, L in skins().values() for a, z, h, X in L if any(x[0] == g for x in X)]
def lib_gear():
    cur = "library/gear.html"; b = '<h1>武器装备</h1><p class="note">按作品排列，几作都有的在每一作里各列一次。点击名称查看说明。如仅查询译名，请参阅' + link(cur, "library/glossary.html", "译名表") + "。</p>"
    for g in READY:
        X = gearof(g); u = f"{g}/gear.html"
        if X: b += f'<h2 id="{g}">《{GN[g]}》（{sum(len(L) for *_, L in X)}）</h2><p class="go">{link(cur, u, "查看全部说明 ›")}</p><dl class="f who">' + "".join(f'<dt>{h or t}</dt><dd>{"、".join(link(cur, f"{u}#{x[0]}", x[1]) for x in L)}</dd>' for t, h, L in X) + "</dl>"
    libpage("gear", "武器装备", b)
def inline(css):
    """界面小图直接写进样式表：本地打开网页时，浏览器不准用外部文件当遮罩"""
    import base64
    return re.sub(r"url\(images/ui/([\w-]+)\.(png|svg)\)", lambda m: f'url("data:image/{"svg+xml" if m[2] == "svg" else "png"};base64,{base64.b64encode((ROOT / "site/images/ui" / (m[1] + "." + m[2])).read_bytes()).decode()}")', css)
def credits():
    """版权与来源：全站只在这一页写"""
    cur = "credits.html"; I = ROOT / "shared/introductions.txt"; x = I.read_text("utf8"); q = lambda v: html.escape(v, quote=False); W = OrderedDict()
    b = """<h1>版权与来源</h1><p>本站由玩家自制，非官方、非营利，与华纳兄弟、DC、Rocksteady、Meta 等公司没有关系。</p>
<h2>版权</h2><p>蝙蝠侠阿卡姆系列的游戏内容，包括英文原文、图片、角色与商标，版权归华纳兄弟娱乐、DC 及相关权利人所有；《阿卡姆之影》另属 Meta。本站引用仅供介绍与学习。权利人如有异议，本站会删除相应内容。</p><p>中文译文由本站翻译。</p>
<h2>图片</h2><table><tr><th>图片</th><th>来源</th></tr>"""
    R = [("人物头像与全身像、剧情画面、概念图、故事配图、挑战配图、战衣、装备和招式图", "各作的游戏文件"), ("界面图标、六边形边框、两侧蜂窝纹", "《阿卡姆骑士》的游戏界面")] + [(f"《{GN[g]}》的横幅与背景", v.split(" | ")[0]) for g, v in CREDIT.items()]
    for k, (_, w) in COVER.items(): W.setdefault(w, []).append(re.sub("^DLC ", "", next(c["part"] for c in DATA[k.split("/")[0]]["C"] if part_of(c["file"]) == k.split("/", 1)[1])))
    R += [("DLC 封面：" + "、".join(v), w) for w, v in W.items()] + [("“其他 DLC”页的封面", "Steam 商店，以及 Backloggd、IGDB 收录的官方封面")]
    b += "".join(f"<tr><td>{a}</td><td>{w}</td></tr>" for a, w in R) + '</table><h2>文字</h2><table><tr><th>内容</th><th>来源</th></tr><tr><td>对白、档案、界面文字</td><td>各作的游戏文件</td></tr><tr><td>谜语的谜底</td><td>英文攻略，见各作的谜语页</td></tr>'
    for g in READY: b += f'<tr><td>《{GN[g]}》的介绍</td><td>参考英文维基百科条目 {q(dict(l.split(" = ", 1) for l in re.search(rf"^\[{g}\]\n(.*?)(?=^\[|\Z)", x, re.S | re.M)[1].split(chr(10)) if " = " in l)["wiki"])}</td></tr>'
    for m in re.finditer(r"^\[(\w+)/([\w/-]+)\]$", x, re.M):
        use(m[1]); src = dlcintro(m[2])[2]; n = pname(dlcs()[m[2]][0]["part"])
        if src: b += f'<tr><td>《{GN[m[1]]}》{n}的介绍</td><td>参考{"、".join(f"""<a href="{u}">{z}</a>""" for z, u in src)}</td></tr>'
    page(cur, "版权与来源", b + "</table><p>介绍的中文均由本站撰写。</p>", [("index.html", "首页"), ("", "版权与来源")])
def lib_index():
    cur = "library/index.html"; libpage("index", "资料", '<h1>资料</h1><p class="note">汇总七部作品中的同类内容。</p><div class="hexes">' + "".join(f'<a href="{rel(cur, f"library/{k}.html")}"><span class="hx i-{k}"><i></i></span><b>{t}</b><span>{d}</span></a>' for k, (t, d, _) in LIB.items()) + '</div>')
def plain(s): return html.unescape(re.sub(r"<[^>]+>", " ", tx(s).replace("<br>", " "))).replace("  ", " ").strip()
def search():
    """每作一份数据，搜索页按需载入"""
    cur = "search.html"; tot = 0
    for g in READY:
        use(g); PG, pid, cats, E, seen = [], {}, [], [], set()
        for c in C:
            for r in T(c["file"]):
                if (g, r["id"]) not in LOC: continue
                u, a = LOC[g, r["id"]]; z, e = plain(r["zh"]), plain(r["en"])
                if (u, z, e) in seen and (a in ("=", "top", "plot", "goals", "quotes", "words") or a.startswith("t-")) or not z: continue
                seen.add((u, z, e)); w = f'{c["part"]} · {c["title"]}'
                if (u, w) not in pid: pid[u, w] = len(PG); PG.append([u, w])
                k = c["category"]; cats.append(k) if k not in cats else None; E.append([pid[u, w], a if a != aid(r["id"]) else 0, r["id"] if a == aid(r["id"]) else "", cats.index(k), r["speaker"], z, e])
        save(f"search-{g}.js", f"(window.DATA=window.DATA||{{}}).{g}=" + json.dumps(dict(pages=PG, cats=cats, rows=E), ensure_ascii=False, separators=(",", ":")) + ";\n"); tot += len(E)
    old = [[o.strip(), t["zh"]] for t in TERMS for o in re.split("[/、]", t["old"]) if len(o.strip()) > 1]
    save("search-terms.js", "window.WORDS=" + json.dumps(dict(old=old, terms=[[t["zh"], t["en"], tpath(t)] for t in TERMS], games=[[g, GN[g]] for g in READY]), ensure_ascii=False, separators=(",", ":")) + ";\n")
    b = '<h1>搜索</h1><form id="f" class="big"><input class="find" id="q" name="q" type="search" placeholder="台词、人名、名词，支持中文和英文" aria-label="搜索" autofocus></form><div class="filt"><label>作品 <select id="gm"><option value="">全部</option>' + "".join(f'<option value="{g}">{GN[g]}</option>' for g in READY) + '</select></label><label>类别 <select id="cat"><option value="">全部</option></select></label><label>说话人 <select id="who"><option value="">全部</option></select></label></div><p class="note" id="st"></p><div id="tm"></div><div id="res"></div><script src="search-terms.js"></script>'
    b += "<script>" + (ROOT / "site/search.js").read_text("utf8") + "</script>"; page(cur, "搜索", b, crumb=[("index.html", "首页"), ("", "搜索")]); return tot
def register():
    for x in GROUPPAGE: JOBS[f"people/{x}.html"] = lambda x=x: grouppage(x); ALIAS.update({f"people/{k}.html": f"people/{x}.html#{k}" for _, K in grouped_people(x) for k in K})
    J = JOBS; J["index.html"] = home; J["people/index.html"] = people_index; J["library/glossary.html"] = lib_glossary; J["library/contexts.html"] = contexts; J["library/places.html"] = lib_places; J["library/organizations.html"] = lib_organizations; J["library/places/general.html"] = genplaces; J["search.html"] = search; J["credits.html"] = credits; late = {"index.html", "search.html"}; J["library/index.html"] = lib_index; J["library/riddles.html"] = lib_riddles; J["library/cases.html"] = lib_cases; J["library/defeats.html"] = lib_defeats; J["library/moves.html"] = lib_moves; J["library/challenges.html"] = lib_challenges; [J.__setitem__(f"{g}/challenges/index.html", lambda g=g: chgame(g)) for g in CHMAP]; J["library/gear.html"] = lib_gear; J["library/skins.html"] = lib_skins; J["library/tapes.html"] = lib_tapes; J["library/stories.html"] = lib_stories
    for k in N:
        if any(k in DATA[g]["P"] for g in READY) and f"people/{k}.html" not in ALIAS: J[f"people/{k}.html"] = lambda k=k: person(k)
        if k in SPLIT:
            for g in READY:
                if k in DATA[g]["P"] and sum(len(r) for _, r in said(k, g)) > 25: J[f"people/{k}/{g}.html"] = lambda k=k, g=g: person_lines(k, g)
    for g in READY:
        use(g); on = lambda u, fn, g=g: J.__setitem__(f"{g}/{u}.html", lambda: (use(g), fn())); on("index", game); on("people", gamepeople); any(x[1] == g for x in PACKS + CHPACKS) and on("dlc/packs", packpage); orgof(g) and on("organizations", orgpage); on("places", placepage); [on(k, {"gear": gear, "moves": movepage, "skins": skinpage}[k]) for k in OWN if ownlist(k, g)]; use(g); (GP / "riddle-answers.tsv").exists() and on("riddles", riddles)
        if g == "shadow": on("challenges/index", shchallenges)
        if g == "knight":
            on("showcase", showcase); on("stories/index", gotham_index); on("challenges/index", challenge_index)
            for k in gothams()[1]: ALIAS[f"{g}/stories/{k}.html"] = f"{g}/stories/index.html#s{k}"
            for k in challenges(): ALIAS[f"{g}/challenges/{k}.html"] = f"{g}/challenges/index.html#c{k}"
        if g == "city":
            on("stories/index", gotham_index); on("tapes", citytapes)
            for k in gothams()[1]: ALIAS[f"{g}/stories/{k}.html"] = f"{g}/stories/index.html#s{k}"
        if g == "origins": on("tapes", orgtapes); on("intelligence", intelligence)
        if g == "origins": on("cases", lambda: casefiles(M + "archives/case-files.tsv"))
        if g == "shadow": on("cases", shadowcases); [on(k, lambda k=k: shadowpage(k)) for k in SHPAGE]
        if g in SYSPAGE: on("menus", syspage)
        for u in joins(g): on(u, lambda u=u: joinpage(u))
        if g == "vr": on("cases", vrcases)
        if g == "blackgate": on("cases", cases); on("notes", notes)
        if g == "asylum": on("tapes", interviews); on("chronicle", chronicle)
        for k in dlcs(): on(f"{k}/index", lambda k=k: dlc(k))
        for c in C:
            f = c["file"]; p = f.split("/")[-2]; u = url(f)[len(g) + 1:-5]
            if u.endswith("/index"): continue
            if p == "archives" and f.endswith("audio-tapes.tsv"): on(u, lambda f=f: tapes(f))
            elif f in PLACE: continue
            elif f.endswith("main-game/archives/concept-art.tsv") and f"{g}/concept" in PICS: on(u, conceptpage)
            elif f.endswith("archives/case-files.tsv") and g == "origins": on(u, lambda f=f: casefiles(f))
            else: on(u, lambda f=f, w={"story": mission if Path(f).stem in INF else story, "side-missions": mission, "ambient": chatter, "combat": chatter}.get(p, table): w(f))
    first = lambda u: 0 if u.endswith("/skins.html") and u[:7] != "library" else 3 if u.startswith("library/") else 0 if re.search("story|side-missions|challenges|people/|riddles|showcase|stories|tapes|chronicle", u) else 4 if u in late else 2 if u.endswith("/menus.html") else 1
    return sorted(J, key=first)
FILES = set()  # out/ 里现有的文件
def check():
    """每页的链接和锚点都要对得上；没有漏出来的代码"""
    H = {p.relative_to(OUT).as_posix(): p.read_text("utf8") for p in (OUT / x for x in FILES if x.endswith(".html"))}; ids, bad = {}, []
    for u, t in H.items():
        L = re.findall(r'\bid="([^"]+)"', t); assert len(L) == len(set(L)), (u, [k for k, v in Counter(L).items() if v > 1][:3]); ids[u] = set(L)
    for k in ("games", "people", "library"):  # 左栏的树：文件在，条目都是链接
        q = OUT / f"tree-{k}.js"
        if not q.exists() or 'class=\\"soon' in q.read_text("utf8"): bad.append((f"tree-{k}.js", "没生成或有点不了的条目"))
    for u, t in H.items():
        if (i := t.find('<aside class="nav"')) >= 0 and re.search(r'href="[^"]*#', t[i:t.index("</aside>", i)]): bad.append((u, "左栏混进了页内小节"))
        if (i := t.find('<aside class="nav"')) >= 0 and 'class="soon"' in t[i:t.index("</aside>", i)]: bad.append((u, "左栏有点不了的条目"))
        d = os.path.dirname(u); body = re.sub(r"<script.*?</script>", "", t, flags=re.S)
        for h in set(re.findall(r'(?:href|action)="([^"]+)"', body)) - set(re.findall(r'href="(https://[^"]+)"', body)):  # 外部网址不查
            f, _, a = h.partition("#"); f = f.split("?")[0]; q = os.path.normpath(os.path.join(d, f)) if f else u
            if q.endswith(".css"): continue
            if q.endswith((".webp", ".jpg")):
                if q not in FILES: bad.append((u, h))
                continue
            if q not in H or a and a not in ids[q]: bad.append((u, h))
        left = re.findall(r"\\n|\{[?\w]+\}|&lt;/?FONT", body)
        if left: bad.append((u, left[:3]))
    return len(H), bad
if __name__ == "__main__":
    import time; t0 = time.time(); OUT.mkdir(parents=True, exist_ok=True); sys.modules["build"] = sys.modules["__main__"]; order = register(); save("nav.js", (ROOT / "site/nav.js").read_text("utf8")); save("style.css", inline("".join((ROOT / "site" / x).read_text("utf8") for x in ("style.css", "theme.css") if (ROOT / "site" / x).exists())))
    import tree; tree.files()
    n = [JOBS[u]() for u in order if u != "search.html"] and JOBS["search.html"]()
    from concurrent.futures import ThreadPoolExecutor
    def copy_(x):  # 图很多，读盘慢：十六个一起查
        a, q = ROOT / "site/images" / x, OUT / "images" / x
        if not q.exists() or q.stat().st_size != a.stat().st_size: q.parent.mkdir(parents=True, exist_ok=True); q.write_bytes(a.read_bytes())
    PL = set([f"{g}-{k}.jpg" for g in CREDIT for k in ("banner", "bg")] + [f"dlc/{i}.jpg" for i in {x for L, _ in COVER.values() for x in L} | {x[0] for x in PACKS} | {x[0] for x in CHPACKS}] + [f"{d}/{x}.webp" for d, X in PICS.items() for x in X] + [f"showcase/{x}" for x in SHOTS.values()] + [f"ar/{x}.jpg" for x in ARPIC] + [f"shots/{k}.jpg" for k, _ in GRAB] + [f"portraits/{x}" for L in FACES.values() for x in L] + [f"icons/{x}.png" for x in ICONS] + ["series-bg.jpg", "asylum-card.jpg", "city-card.jpg", "knight-card.jpg"]); WROTE.update("images/" + x for x in PL)
    with ThreadPoolExecutor(16) as ex: list(ex.map(copy_, PL))
    FILES.update(os.path.relpath(os.path.join(d, x), OUT) for d, _, X in os.walk(OUT) for x in X); [(OUT / x).unlink() for x in FILES - WROTE]; FILES.intersection_update(WROTE)
    A = [(g + "/" + c["file"], r) for g, c in every() for r in T(c["file"]) if not isdone(r) and r not in _c["ar-dev"]]; print("没放上网页的行", len(A), [(f, r["id"]) for f, r in A][:12])
    h, bad = check(); print(h, "页，搜索", n, "条，坏链接", len(bad), bad[:6], f"{time.time() - t0:.0f} 秒"); sys.exit(bool(bad))

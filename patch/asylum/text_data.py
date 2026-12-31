"""《阿卡姆疯人院》的译文：字幕断行、人物资料垫空格、写 INT。build.py 调 build_data.py，build_data.py 调这里"""
import sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
import wrap as W0
from env import dec, enc, int_files, rows, words
SUB = 36   # 对话字幕是引擎用贴图字体画的（sub_font.py），居中；一行最多 36 个字宽，约占画面宽的一半
BOX = 446 / 20; NO = set("，。、；：？！…—）》」』”’·,.;:!?)]%"); OPEN = set("（《「『“‘([")
def subtitles(F):
    """F = 字幕字体的字宽 → {台词对象: 断好行的译文}"""
    W0.setup(H, extra=words(H / "terms.txt")); T = {}
    for r in rows(H / "text/lines.tsv"): y = W0.lay(r["zh"], F, SUB); assert y, r; T[f"{r['group']}.{r['name']}".lower()] = y
    return T
def wrap(z, W):
    """人物资料「故事」：框宽 450、20 号字（可用 446，合 22.3 个字宽），Flash 不认标点避头，会让逗号跑到行首。
    按同样的宽度模拟折行，要出现行首标点时，在前一个字前面垫全角空格，把那个字连标点一起挤到下一行。返回 (垫好空格的整段, 各行)"""
    s = list(z); L = []; a = 0; i = 0; x = 0.0
    while i < len(s):
        w = W.get(ord(s[i]), 1.0)
        if x + w > BOX and s[i] != " ":
            j = i
            if s[j] in NO or (j and s[j-1] in OPEN):
                while j > a + 1 and (s[j] in NO or s[j-1] in OPEN): j -= 1
                gap = BOX - sum(W.get(ord(c), 1.0) for c in s[a:j]); k = int(gap); s[j:j] = ["\u3000"] * k; L.append("".join(s[a:j])); j += k   # 剩下不到一个字宽，后面的字放不下，自然换行
            elif s[j].isascii() and s[j].isalnum() and s[j-1].isascii() and s[j-1].isalnum():
                while j > a and s[j-1].isascii() and s[j-1] != " ": j -= 1
                L.append("".join(s[a:j]))
            else: L.append("".join(s[a:j]))
            a = i = j; x = 0.0; continue
        x += w; i += 1
    L.append("".join(s[a:])); return "".join(s), L
def story(z, W):
    P = [wrap(p, W) for p in z.split("\\n")]; y = "\\n".join(p[0] for p in P); L = [l for p in P for l in p[1]]
    assert y.replace("\u3000", "") == z and not any(l and l.lstrip("\u3000")[:1] in NO for l in L[1:]), z; return y
def write_int(out, W):
    """只换「=」后面的译文，其余行原样；统一存 UTF-16 LE。W = 菜单正文字体的字宽"""
    U = {}
    for r in rows(H / "text/ui.tsv"): i = "|".join((r["file"], r["section"], r["key"])); U[i] = story(r["zh"], W) if r["file"] == "Bio.int" and r["key"] == "Story" else r["zh"]
    used = set(); out.mkdir(parents=True, exist_ok=True)
    for p in int_files("BmGame/Localization/INT"):
        raw = dec(p); sec = ""; o = []; seen = {}
        for l in raw.splitlines(keepends=True):
            b = l.rstrip("\r\n"); e = l[len(b):]
            if b.startswith("["): sec = b.strip().strip("[]")
            elif "=" in b and not b.startswith(";"):
                k, v = b.split("=", 1); i = f"{p.name}|{sec}|{k.strip()}"; seen[i] = seen.get(i, 0) + 1
                if seen[i] > 1: i += f"#{seen[i]}"   # 同一节里重复的键，译文表里第二份记作 键#2
                if i in U: q = v.strip(); a = '"' if len(q) > 1 and q[0] == q[-1] == '"' and not U[i].startswith('"') else ""; b = f"{k}={a}{U[i]}{a}"; used.add(i)
            o.append(b + e)
        (out / p.name).write_bytes(enc("".join(o)))
    assert used == set(U), ("没写进去", list(set(U) - used)[:5]); print("界面", len(used), "条")

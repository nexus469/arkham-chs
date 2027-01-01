"""《阿卡姆骑士》：text/*.tsv + 游戏的英文界面文件 → data/（INT/*.int、DLC350172/*.int、台词.json、视频.json、fonts_en.upk），给 common/packages.py 用"""
import re, shutil, sys, unicodedata
from collections import defaultdict
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
import fontlib, wrap
from env import GAME, enc, int_files, rows
from packages import Pkg
from ue3 import DATA, dump, name_width, patch_int, rights, same, sections
wrap.BOX = (512 - 4) / (18 * .96); TAPE = (466 - 4) / (18 * .96)   # 骑士的字体有 0.96 的缩放；音频文件在人物档案里放，字幕框只有 466 宽
ICON = {0x20AD, *range(0xF000, 0xF100)}   # 20AD 是韦恩科技升级点的图标
INTS = {"": ("BmGame/Localization/INT", "INT"), "DLC/": ("DLC/350172/Content/BmGame/Localization/INT", "DLC350172")}
def plain(s): return "".join(unicodedata.normalize("NFD", x)[0] if "À" <= x <= "ž" else x for x in s).replace("Ł", "L").replace("ł", "l")   # 制作名单里的外文字母去符号，字体里没有
# 路人进游戏后可能换成更长的叫法，断行时按最长的留
LONG = [("混混", "企鹅人混混"), ("手下", "企鹅人混混"), ("民兵", "民兵广播频道"), ("警", "菲茨杰拉德警官"), ("消防", "消防员理查德森"), ("市民", "杰西卡·休斯顿")]
def icons(orig, f):
    """手柄按键等图标是字体里的特殊字符（PC.int 的 [ControllerTags_*]：&#xf000; = A 键），开源字体里没有，从游戏自己的英文字体里取"""
    u = Pkg(orig.read_bytes(), ()); g = fontlib.F.names(fontlib.F.movie(u.obj(max(range(len(u.exp)), key=lambda i: u.exp[i][9])))[2])["DIN Next LT Pro Condensed"]; W = {c: (c, x, a) for c, x, a in zip(f.code, f.gl, f.adv)}
    I = {c: (c, x, a) for c, x, a in zip(g.code, g.gl, g.adv) if c in ICON}; W.update(I); f.code, f.gl, f.adv = map(list, zip(*(W[c] for c in sorted(W)))); lack = {int(x, 16) for r in rows(H / "text/ui.tsv") for x in re.findall(r"&#x([0-9a-fA-F]+);", r["zh"])} - set(f.code) - {0xF015, 0xF016}; assert not lack, ("缺图标", lack)   # F015、F016 英文原版也没有
    print("  按键等图标", len(I))
def main():
    S = fontlib.specs(H / "fonts/fonts_en.json"); F = fontlib.widths(S["tmpBatman-M-GBK"]); wrap.setup(H, mix=True); NW = name_width(F); used = set(); U = defaultdict(dict); RA = rights(H, F); N = {}
    for r in rows(H / "text/ui.tsv"):
        f, s, k, z = r["file"], r["section"], r["key"], r["zh"]; assert "\n" not in z, r; v = RA(f, s, k, z)
        if f == "CREDITS.int": v = plain(v)
        used.update(v); U[f][s.lower(), k.lower()] = (s, k, v)
        if f == "CHARACTER.int" and s == "NAMES": N[k.lower().replace("_", "")] = z
        if f == "PC.int" and s == "KeysShort" and r["en"].startswith("_") and len(r["en"]) > 1: assert v == r["en"], ("图标代号不能翻", k, v)   # _LMB 这种是图标名
    RA.end(); n = 0; [shutil.rmtree(DATA / d, ignore_errors=True) for _, d in INTS.values()]
    for pre, (rel, d) in INTS.items():
        if pre and not (GAME / rel).is_dir(): print("没装 DLC 350172，跳过它的界面"); U = {k: v for k, v in U.items() if not k.startswith(pre)}; continue
        I = {k.rsplit("/", 1)[-1].lower(): k for k in U if k.startswith("DLC/") == bool(pre)}
        for p in int_files(rel):
            k = I.pop(p.name.lower(), None)
            if k: n += patch_int(p, U.pop(k), DATA / d / k.rsplit("/", 1)[-1])
            elif not pre: (DATA / d).mkdir(parents=True, exist_ok=True); shutil.copyfile(p, DATA / d / p.name); print("  原样带上", p.name)
    for k in [k for k in U if "/" not in k]:   # 有的版本少一两个文件，照译文新写一份
        L = {}; W = U.pop(k); [L.setdefault(s, []).append(f"{a}={v}") for s, a, v in W.values()]; (DATA / "INT" / k).write_bytes(enc("\r\n".join(x for s, l in L.items() for x in (f"[{s}]", *l, "")))); print("  新写", k)
    assert not U, ("游戏里没有这些界面文件", list(U)); print("界面改行", n)
    def name(v):
        a = v.lower().replace("_", ""); b = re.sub("(pred|combat|noncloned|tape)$", "", a); return next((N[x] for x in (a, b, b + "1", re.sub(r"\d+$", "", a)) if x in N), "")
    def br(z, box=None, pre=0.0):
        if "<" in z: return z
        r = wrap.lay(z, F, box, pre); assert r and same(r, z), z; return r
    T = {}
    for r in rows(H / "text/lines.tsv"):
        k = f"{r['group']}|{r['name']}".lower(); n = [x for x in {name(v) for v in r["voices"].split(";") if v} if x]; n += [b for x in n for a, b in LONG if a in x]; used.update(r["zh"])
        T[k] = br(r["zh"].replace("\\n", "\n"), TAPE if "tape" in k else None, max(map(NW, n), default=0.0))
    dump("台词.json", {"文件": (H / "text/packages.txt").read_text("utf8").split("\n")[:-1], "台词": T}); M = defaultdict(list)
    for r in rows(H / "text/movies.tsv"): used.update(r["zh"]); M[r["file"]].append([int(r["start"]), br(r["zh"])])
    dump("视频.json", M); print("台词", len(T), "视频", len(M))
    O = GAME / "BmGame/CookedPCConsole/fonts_en.upk"; new = fontlib.fill("阿卡姆骑士", S, used); icons(O, new["tmpBatman-M-GBK"]); fontlib.make(H / "fonts/fonts_en.shell", O, new, DATA / "fonts_en.upk")
if __name__ == "__main__": main()

"""《阿卡姆之城》：text/*.tsv + 游戏的英文界面文件 → data/（INT/*.int、台词.json、视频.json、fonts_en.upk），给 common/packages.py 用"""
import re, shutil, sys
from collections import defaultdict
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
import fontlib, wrap
from env import GAME, enc, int_files, rows
from ue3 import DATA, dump, name_width, patch_int, rights, same
def main():
    S = fontlib.specs(H / "fonts/fonts_en.json"); F = fontlib.widths(S["tmpBatman-M-GBK"]); wrap.setup(H); NW = name_width(F); used = set()
    U = defaultdict(dict); RA = rights(H, F); N = {}; q = lambda s: s.lower().replace("_", "").replace(" ", "")
    for r in rows(H / "text/ui.tsv"):
        f, s, k, z = r["file"], r["section"], r["key"], r["zh"]; assert "\n" not in z, r; used.update(z); U[f][s.lower(), k.lower()] = (s, k, RA(f, s, k, z))
        if s == "CharacterNames": N[q(k)] = z
    RA.end(); shutil.rmtree(DATA / "INT", ignore_errors=True); n = 0
    for p in int_files("BmGame/Localization/INT"):
        if p.name in U: n += patch_int(p, U.pop(p.name), DATA / "INT" / p.name)
    if "GFxWBID.int" in U:   # Steam 英文版没有这个文件（WBID 账号界面），照译文新写一份
        L = defaultdict(list); [L[s].append(f"{k}={v}") for s, k, v in U.pop("GFxWBID.int").values()]; (DATA / "INT").mkdir(parents=True, exist_ok=True)
        (DATA / "INT/GFxWBID.int").write_bytes(enc("\r\n".join(x for s, l in L.items() for x in (f"[{s}]", *l, "")))); print("  新写 GFxWBID.int")
    assert not U, ("游戏里没有这些界面文件", list(U)); (DATA / "INT/GFxFonts.int").write_bytes(enc((H / "fonts/GFxFonts.txt").read_text("utf8").replace("\n", "\r\n"))); print("界面改行", n)
    def br(z, name=""):
        if "\\n" in z: return z   # 档案故事，不是字幕，游戏自己折
        r = wrap.lay(z, F, pre=NW(name)); assert r and same(r, z), z; return r
    T = defaultdict(list)
    for r in rows(H / "text/lines.tsv"):
        L = T[f"{r['group']}|{r['name']}".lower()]; assert len(L) == int(r["seq"]) and r["zh"], r; used.update(r["zh"])
        L.append(br(r["zh"], "GCPD电台监听" if r["speaker"] == "@radio" else N.get(q(r["speaker"]), "")))   # 电台监听的来源名不确定，按最长的留
    dump("台词.json", {"文件": (H / "text/packages.txt").read_text("utf8").split("\n")[:-1], "台词": T}); M = defaultdict(list)
    for r in rows(H / "text/movies.tsv"): m = re.match(r"\d+\.\d+\|", r["en"]); used.update(r["zh"]); M[r["file"]].append([int(r["start"]), m[0] + br(r["zh"])])   # 英文字幕开头的“时长|”要照留
    dump("视频.json", M); print("台词", len(T), "视频", len(M))
    fontlib.make(H / "fonts/fonts_en.shell", GAME / "BmGame/CookedPCConsole/fonts_en.upk", fontlib.fill("阿卡姆之城", S, used), DATA / "fonts_en.upk")
if __name__ == "__main__": main()

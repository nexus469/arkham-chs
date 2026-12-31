"""《阿卡姆起源》：text/*.tsv + 游戏的英文界面文件 → data/（界面/、界面.json、台词.json、视频.json、两份字体），给 common/packages.py 用"""
import re, shutil, sys
from collections import defaultdict
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common"))
import fontlib, wrap
from env import GAME, INT, dec, enc, find, int_files, rows
from ue3 import DATA, dump, name_width, rights, sections
LOC = {"main": ["SinglePlayer/BMGame/Localization/INT"], "online": ["Online/BmGame/Localization/INT"], "dlc237619": ["SinglePlayer/DLC/237619", "SinglePlayer/DLC/237619/int"], "dlc277830": ["SinglePlayer/DLC/277830", "SinglePlayer/DLC/277830/int"]}
ALIAS = {"main": dict(Game="tmpBatman-M-GBK", GameChain="tmpBatman-H-GBK", GameLine="tmpBatman-L-GBK", OCR="tmpBatman-L-GBK", Title="tmpBatman-H-GBK"), "online": dict(GameChain="tmpBatman-H-GBK", GameLine="tmpBatman-L-GBK")}
MORE = ["Game=tmpBatman-M-GBK", "OCR=tmpBatman-L-GBK", "Title=tmpBatman-H-GBK"]   # 联机版的界面用到了 $Game、$OCR（视频字幕就是 $Game），原来的表里没有
def ints(X, RA):
    D = DATA / "界面"; shutil.rmtree(D, ignore_errors=True); I = {}; used = set(); n = 0
    for d, tos in LOC.items():
        P = {}
        for to in tos:
            if (INT / to).is_dir():
                for p in int_files(to): P.setdefault(p.name.lower(), p)
        if not P: print("  没装，跳过", d); used |= {q for q in X if q[0] == d}; continue
        for p in P.values():
            t = dec(p); nl = "\r\n" if "\r\n" in t else "\n"; L = t.splitlines(); hit = 0; name = names.get((d, p.name.lower()), p.name)
            for k, (i, s, a, v) in enumerate(sections(list(L))):
                q = (d, name, s, a.strip(), str(k))
                if q in X:
                    e, z = X[q]; assert e.strip().strip('" ') == v.strip().strip('" '), ("英文原文对不上，游戏版本不同？", q, e, v); x = v.strip(); z = RA(name, s, a.strip(), z)
                    if len(x) > 1 and x[0] == x[-1] == '"' and not z.startswith('"'): z = f'"{z}"'
                    assert not (s == "KeysShort" and x.startswith(("_", "[")) and z != x), ("图标代号不能翻", q, z); L[i] = a + "=" + z; used.add(q); hit += 1
                elif name.lower() == "gfxfonts.int" and s == "Fonts" and a.strip() in ALIAS.get(d, {}): L[i] = f"{a}={ALIAS[d][a.strip()]}"; hit += 1
            if not hit: continue
            if d == "online" and name.lower() == "gfxfonts.int": i = next(i for i, l in enumerate(L) if l.startswith("GameLine=")); L[i] += nl + nl.join(MORE)
            f = D / d / name; f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(enc(nl.join(L) + (nl if t.endswith(("\n", "\r")) else ""))); n += hit
            for to in tos:
                g = find(GAME / to, p.name)
                if g: I[f"{to}/{g.name}"] = f"界面/{d}/{name}"
    assert not set(X) - used, ("没写进去", list(set(X) - used)[:5]); print("界面改行", n, "放到", len(I), "个位置"); return I
def main():
    global names
    S = fontlib.specs(H / "fonts/fonts_en.json"); F = fontlib.widths(S["tmpBatman-M-GBK"]); wrap.setup(H, star=True); NW = name_width(F); X = {}; N = {}; used = set(); low = lambda s: s.lower().replace("_", "").replace(" ", "")
    for r in rows(H / "text/ui.tsv"):
        X[r["source"], r["file"], r["section"], r["key"], r["nth"]] = (r["en"], r["zh"]); used.update(r["zh"]); assert "\n" not in r["zh"], r
        if r["section"] == "CharacterNames" and r["source"] != "online": N[low(r["key"])] = r["zh"]
    names = {(q[0], q[1].lower()): q[1] for q in X}; RA = rights(H, F); I = ints(X, RA); RA.end()
    def br(z, sp=""):
        if not any(map(wrap.han, z)): return z   # 没有中文的（开发测试句）不动
        r = wrap.lay(z, F, pre=NW(N.get(low(sp), sp))); assert r and re.sub(r"[\n ]", "", r) == re.sub(r"[\n ]", "", z), z; return r
    T = defaultdict(list)
    for r in rows(H / "text/lines.tsv"): L = T[f"{r['group']}|{r['name']}".lower()]; assert len(L) == int(r["seq"]), r; used.update(r["zh"]); L.append(br(r["zh"], r["speaker"]) if r["zh"] else r["en"])
    T = {k: v for k, v in T.items() if any(x.strip() for x in v)}; dump("台词.json", {"文件": (H / "text/packages.txt").read_text("utf8").split("\n")[:-1], "台词": T}); M = defaultdict(list)
    for r in rows(H / "text/movies.tsv"): used.update(r["zh"]); M[f"SinglePlayer/BMGame/Movies/{r['file']}"].append([int(r["start"]), br(r["zh"])])
    dump("视频.json", M); print("台词", len(T), "视频", len(M)); G = fontlib.fill("阿卡姆起源", S, used)
    for w, r in (("main", "SinglePlayer/BMGame"), ("online", "Online/BmGame")):
        p = GAME / r / "CookedPCConsole/fonts_en.upk"
        if p.exists(): fontlib.make(H / f"fonts/{w}.shell", p, G, DATA / f"fonts_{w}.upk"); I[f"{r}/CookedPCConsole/fonts_en.upk"] = f"fonts_{w}.upk"
    dump("界面.json", I)
if __name__ == "__main__": main()

"""《阿卡姆疯人院》：text/*.tsv + 游戏的英文原文件 → full/（整个的中文文件）和 subfont/（四种清晰度的字幕字体），再由 slim.py 瘦身成 data.chs"""
import json, shutil, subprocess, sys
from pathlib import Path
H = Path(__file__).resolve().parent; sys.path.insert(0, str(H.parent / "common")); sys.path.insert(0, str(H))
from env import WORK, rows
def run(*a): return subprocess.Popen([sys.executable, *map(str, a)], cwd=H)
def wait(P):
    if any([p.wait() for p in P]): raise SystemExit("有一步出错了，看上面")
def main():
    import menu_font, sub_font, text_data
    O = WORK / "full"; C = O / "CookedPC"; shutil.rmtree(O, ignore_errors=True); shutil.rmtree(WORK / "subfont", ignore_errors=True); C.mkdir(parents=True); used = {c for n in ("lines", "ui") for r in rows(H / f"text/{n}.tsv") for c in r["zh"]}
    T = text_data.subtitles(sub_font.widths()); (WORK / "subtitles.json").write_text(json.dumps(T, ensure_ascii=False), "utf8"); print("台词", len(T))
    text_data.write_int(O / "Localization/INT", menu_font.main(used, WORK / "fonts_zh.gfx"))
    wait([run("write_font.py", C, WORK / "fonts_zh.gfx"), run("bio_box.py", C)]); wait([run("sub_font.py", WORK / "subfont")])
    wait([run("write_upk.py", C, k, 2, WORK / "subtitles.json") for k in (0, 1)])
if __name__ == "__main__": main()

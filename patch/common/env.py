"""路径和读表。build.py 先设好这几个环境变量再调各作的脚本：
ARKHAM_GAME 游戏目录（只读）；ARKHAM_INT 英文界面文件另放在哪（不写就用游戏目录里的）；ARKHAM_WORK 中间文件放哪；ARKHAM_FONTS 开源字体文件放哪。"""
import os
from pathlib import Path
PATCH = Path(__file__).resolve().parents[1]
GAME = Path(os.environ.get("ARKHAM_GAME", "."))
INT = Path(os.environ.get("ARKHAM_INT") or GAME)
WORK = Path(os.environ.get("ARKHAM_WORK", PATCH / "_work"))
FONTS = Path(os.environ.get("ARKHAM_FONTS", PATCH / "fonts"))
def rows(p):
    """text/*.tsv → 一行一个字典。⏎ 是真换行，⇥ 是制表符"""
    L = Path(p).read_text("utf8").split("\n"); K = L[0].split("\t")
    for l in L[1:]:
        if l: v = l.split("\t"); assert len(v) == len(K), (str(p), l); yield dict(zip(K, (x.replace("⏎", "\n").replace("⇥", "\t") for x in v)))
def words(p): return [w.strip() for w in Path(p).read_text("utf8").split("\n") if w.strip() and w[0] != "#"]
def dec(p): b = Path(p).read_bytes(); return b.decode("utf-16") if b[:2] in (b"\xff\xfe", b"\xfe\xff") else b.decode("cp1252")
def enc(t): return b"\xff\xfe" + t.encode("utf-16-le")
def find(d, name):
    """不分大小写找文件：同一个文件在不同电脑上大小写可能不一样"""
    p = Path(d) / name
    if p.exists(): return p
    return next((x for x in Path(d).iterdir() if x.name.lower() == name.lower()), None) if Path(d).is_dir() else None
def int_files(rel):
    """英文界面文件夹里的 .int，按名字排好。已经直接汉化过的（内容里有汉字）提醒一声"""
    d = INT / rel; assert d.is_dir(), f"找不到 {d}"; L = sorted((p for p in d.iterdir() if p.suffix.lower() == ".int"), key=lambda p: p.name)
    bad = [p.name for p in L if sum("\u4e00" <= c <= "\u9fff" for c in dec(p)) > 5]
    if bad: print(f"  注意：{d} 里有 {len(bad)} 个文件已经是中文的（{'、'.join(bad[:5])}），多半以前装过直接改文件的汉化。最好先在 Steam 里“验证游戏文件的完整性”再做")
    return L

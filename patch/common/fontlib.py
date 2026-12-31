"""中文字体库：fonts/*.json（哪些字、多宽、上下留白）+ fonts/*.shell（空壳）+ 开源字体 → 游戏用的 fonts_en.upk。
哪块界面用哪款字体在 ../fonts/换字体.py 开头的 SLOTS，改那里就行。字宽固定，换字体不影响断行。"""
import base64, importlib.util, json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from env import FONTS, PATCH
def _tool():
    s = importlib.util.spec_from_file_location("change_font", PATCH / "fonts/换字体.py"); m = importlib.util.module_from_spec(s); sys.modules["change_font"] = m; s.loader.exec_module(m); return m
F = _tool(); F.BACKUP = (FONTS / "思源黑体.ttf").resolve(); _box = F.box; F.box = lambda g: _box(g) if isinstance(g, (bytes, bytearray)) else g   # 没有字形、只有外框的字，直接给外框
def codes(t):
    for x in t.split(): a, _, b = x.partition("-"); yield from range(int(a, 16), int(b or a, 16) + 1)
class Spec(F.Font):
    """只有字宽、没有字形的字体，给换字体工具当“旧字体”用"""
    def __init__(s, name, d):
        s.name = name; s.head = bytearray.fromhex(d["head"]); s.met = bytes.fromhex(d["met"]); W = {c: int(a) for a, t in d["widths"].items() for c in codes(t)}; s.code = sorted(W); s.adv = [W[c] for c in s.code]
        s.gl = [bytes.fromhex(d["blank"][k]) if (k := f"{c:x}") in d["blank"] else tuple(d["ref"].get(k, (0, 0, 1, 1))) for c in s.code]
    def pack(s): a = s.gl, s.code, s.adv; s.gl, s.code, s.adv = [], [], []; b = F.Font.pack(s); s.gl, s.code, s.adv = a; return b
def specs(p): return {n: Spec(n, d) for n, d in json.loads(Path(p).read_text("utf8")).items()}
def widths(f): return dict(zip(f.code, f.adv))
def _one(a): f, ttf, wt, need = a; r, sub, keep = F.remake(f, ttf, wt, need, True); return f.name, r, len(sub), keep
def fill(game, S, need):
    """S = specs()，need = 译文用到的全部字 → {内部名: 填好字形的字体}"""
    need = sorted({ord(c) for c in need if 0x20 < ord(c) < 0x10000 and not c.isspace()}); J = []
    for k, (nm, _, use, ttf, wt, *_) in F.SLOTS[game].items():
        if ttf: assert (p := FONTS / ttf).exists(), f"缺字体文件 {p}，看 patch/README.md"; J.append((S[nm], p, wt, need))
    out = {}
    with ProcessPoolExecutor(2) as ex:
        for nm, f, sub, keep in ex.map(_one, J):
            lack = [c for c in need if c not in f.code]; assert not keep and not lack, (nm, "缺字", "".join(map(chr, lack))); out[nm] = f; print(f"  字体 {nm}：{len(f.code)} 字，备用字体补 {sub}")
    return out
def shell(p, orig):
    d = json.loads(Path(p).read_text("utf8")); O = Path(orig).read_bytes() if orig else b""; assert len(O) == d["size"], f"{orig} 跟做补丁时的不一样大，多半不是英文原版"; return b"".join(base64.b64decode(x) if isinstance(x, str) else O[x[0]:x[0]+x[1]] for x in d["parts"])
def make(shell_file, orig, fonts, out): b = F.put(shell(shell_file, orig), fonts); Path(out).parent.mkdir(parents=True, exist_ok=True); Path(out).write_bytes(b); print(f"  {Path(out).name} {len(b) >> 20} MB")

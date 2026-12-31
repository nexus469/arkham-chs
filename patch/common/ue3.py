"""之城、骑士、起源共用：.int 文件的读写、右对齐、断行、写 json"""
import json, sys
import fontlib, right_align, wrap
from env import WORK, dec, enc
DATA = WORK / "data"
def sections(t):
    """逐行走一遍 → (行号, 节, 键, 值)，不是「键=值」的行跳过"""
    s = ""
    for i, l in enumerate(t):
        if l.startswith("["): s = l.strip().strip("[]")
        elif "=" in l and not l.lstrip().startswith(";"): k, v = l.split("=", 1); yield i, s, k, v
def patch_int(src, W, dst):
    """只换 W = {(节, 键) 小写: (节, 键, 值)} 里有的值；原文件没有的键补到该节末尾，没有该节就补在文件末尾。写完读回核对"""
    t = dec(src); nl = "\r\n" if "\r\n" in t else "\n"; L = t.split(nl); left = dict(W); end = {}; n = 0
    for i, l in enumerate(L):
        if l.startswith("["): end[l.strip().strip("[]").lower()] = i
    for i, s, k, v in list(sections(L)):
        q = (s.lower(), k.strip().lower()); end[s.lower()] = i
        if q in W: left.pop(q, None); n += v != W[q][2]; L[i] = k + "=" + W[q][2]
    add = {}
    for (a, _), (sn, kn, v) in left.items(): add.setdefault(a, []).append((sn, f"{kn}={v}"))
    for a in sorted(add, key=lambda a: -end.get(a, 1 << 30)):
        ls = [x[1] for x in add[a]]
        if a in end: L[end[a] + 1:end[a] + 1] = ls
        else: L += ["[" + add[a][0][0] + "]", *ls, ""]
    dst.parent.mkdir(parents=True, exist_ok=True); dst.write_bytes(enc(nl.join(L))); got = {}
    for _, s, k, v in sections(dec(dst).split(nl)): got.setdefault((s.lower(), k.strip().lower()), set()).add(v)
    for q, (_, _, v) in W.items(): assert got.get(q) == {v}, (src.name, q, got.get(q), v)
    if left: print("  补键", src.name, len(left))
    return n
def rights(game_dir, F):
    """右对齐的界面文字单独断行（跟居中的字幕不是一套），做法在 right_align.py 的 maker()"""
    return right_align.maker(game_dir, lambda x: F.get(ord(x), F[0x53E3]) / wrap.EM, wrap.stops)
def name_width(F): return lambda n: sum(F.get(ord(x), F[0x53E3]) for x in n + ": ") / wrap.EM if n else 0.0
def dump(name, x): DATA.mkdir(parents=True, exist_ok=True); (DATA / name).write_text(json.dumps(x, ensure_ascii=False), "utf8")
def same(a, b): q = lambda s: s.replace("\n", "").replace(" ", ""); return q(a) == q(b)

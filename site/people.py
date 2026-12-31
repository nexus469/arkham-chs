"""人物表和各作对照的读取。人物表 shared/people/people.txt；对照 games/作品/people.txt。都是从工程导出的，不在这里改。"""
import csv, re
from collections import OrderedDict
from fnmatch import fnmatchcase
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def rd(p):
    with open(p, encoding="utf8", newline="") as h: return list(csv.DictReader(h, delimiter="\t"))
sp = lambda s: [x.strip() for x in s.split(",") if x.strip()]
def names():
    out, cat = OrderedDict(), ""
    for l in (ROOT / "shared/people/people.txt").read_text("utf8").splitlines():
        l = l.strip()
        if not l or l[0] == "#": continue
        if l[0] == "[": cat = l[1:-1]; continue
        k, v = l.split(" = ", 1); v = [x.strip() for x in v.split("|")] + ["", "", ""]; assert k not in out, k
        out[k] = dict(id=k, cat=cat, zh=v[0], en=v[1], alias=v[2], note=v[3])
    return out
def model_keys(game):
    f = ROOT / f"games/{game}/main-game/archives/showcase.tsv"
    if not f.exists(): return []
    k = [r["id"].split("/")[-1] for r in rd(f) if r["scene"] == "GFxUI/Showcase"]
    return [x for x in k if not x.lower().endswith("_desc")]
def load(game):
    """→ {代号: {speakers, bios, models, files}}，{不是人的类: [模型]}。带 * 的不抢别行点名的"""
    keys = model_keys(game); P, O, exact = OrderedDict(), OrderedDict(), set()
    L = [[x.strip() for x in l.split("|")] for l in (ROOT / f"games/{game}/people.txt").read_text("utf8").splitlines() if l.strip() and l[0] != "#"]
    who = lambda c: bool(re.match("[a-z]", c[0]))
    for c in L: c += [""] * (5 - len(c)); exact |= {m for m in sp(c[3] if who(c) else c[1]) if "*" not in m}
    def models(s):
        o = []
        for m in sp(s):
            h = [k for k in keys if fnmatchcase(k, m) and not ("*" in m and k in exact)]; assert h, ("没有这个模型", m); o += h
        return o
    for c in L:
        if who(c): assert c[0] not in P, c[0]; P[c[0]] = dict(speakers=sp(c[1]), bios=sp(c[2]), models=models(c[3]), files=sp(c[4]))
        else: O[c[0]] = models(c[1])
    return P, O

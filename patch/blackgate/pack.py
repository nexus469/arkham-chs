"""把译文、字库装成补丁包 ozzypatcharchive.ara（原包不动；游戏先找补丁包）。build_data.py 调。
- 文字表：第 0 列（英文）换成译文；别的语言和没译的，只把空格换成「U+00A0 + 零宽空格」，不然字库里空格没宽度，字会粘在一起。
- 51 个法律文本同样只换空格。pack.py 写完自己读回来核对。"""
import json, struct, sys; from collections import defaultdict; from pathlib import Path
from ara import Ara, names, name_hash
import locl
from env import WORK
OUT = WORK / "pack/GameData/ozzypatcharchive.ara"; NB = "\u00a0"; lat = lambda s: s.replace(" ", NB + " ")
def table(b, tr):
    """tr: 键 → 段列表（已断行）"""
    L, P, C = locl.parse(b); P = list(P); new = {}; hit = 0; O = []
    def put(x):
        k = json.dumps(x)
        if k not in new: new[k] = len(P); P.append(x)
        return new[k]
    for ci, c in enumerate(C):
        o = []
        for k, v in c:
            key = P[k][0][0]; x = P[v]
            if ci == 0 and key in tr: assert len(tr[key]) == len(x), key; y = [(z, a, e) for z, (_, a, e) in zip(tr[key], x)]; hit += 1
            else: y = [(lat(s), a, e) for s, a, e in x]
            o.append((k, put([list(q) for q in y]) if [list(q) for q in y] != [list(q) for q in x] else v))
        O.append(o)
    r = locl.build(L, P, O); assert hit == len(tr), (hit, len(tr)); return r
def write(files, path):
    """files: 名字校验值 → 内容"""
    n = len(files); nb = 1
    while nb < n: nb *= 2
    hs = sorted(files); bk = defaultdict(list)
    for i, h in enumerate(hs): bk[h & (nb - 1)].append((h, i))
    q = 28 + 4 * nb; bt = []; bl = b""
    for k in range(nb):
        if bk[k]: bt.append(q + len(bl)); bl += struct.pack("<I", len(bk[k])) + b"".join(struct.pack("<II", *x) for x in bk[k])
        else: bt.append(0)
    ft = q + len(bl); d0 = -(-(ft + 20 * n) // 16) * 16; at = d0; e = b""
    for h in hs: l = len(files[h]); e += struct.pack("<QIII", at, l, l, 0); at = -(-(at + l) // 16) * 16
    with open(path, "wb") as f:
        f.write(struct.pack("<4s6I", b"ARMA", 2, n, nb, ft, d0, 0) + struct.pack(f"<{nb}I", *bt) + bl + e); f.write(bytes(d0 - f.tell()))
        for h in hs: f.write(files[h]); f.write(bytes(-f.tell() % 16))
def main(lines):
    """lines = [文字表编号, 键, 第几段, 断好行的译文]"""
    OUT.parent.mkdir(parents=True, exist_ok=True); a = Ara(); N = names(a); T = defaultdict(lambda: defaultdict(dict)); F = {}
    for t, k, g, z in lines: T[t][k][g] = z
    want = {}
    for i in range(a.n):
        if a.ent[i][2] < 12 or a.ent[i][2] > 3_000_000 or a.ent[i][0] >> 40: continue
        a.f.seek(a.ent[i][0] & 0xffffffff); m = a.f.read(12)
        if m[:4] == b"LOCL": want[i] = "L"
        elif m[:3] == b"\xef\xbb\xbf" and i < 130: want[i] = "T"
    assert set(T) <= {i for i, x in want.items() if x == "L"}; nl = 0
    for i, x in want.items():
        b = a.raw(i); F[a.hash[i]] = table(b, {k: [v[j] for j in range(len(v))] for k, v in T[i].items()}) if x == "L" else lat(b.decode("utf8")).encode("utf8"); nl += len(T[i]) if x == "L" else 0
    H = set(a.hash.values())
    for p in sorted((WORK / "fonts").glob("*.c*")):
        h = name_hash("$/ozzy/fonts/_win/" + ("_win/" if p.suffix == ".ctxr" else "") + p.name); assert h in H, p; F[h] = p.read_bytes()
    write(F, OUT); v = Ara(OUT); assert v.n == len(F) and {h: v.raw(i) for i, h in v.hash.items()} == F
    c = 0   # 从包里把译文读回来，跟库里一字一字对
    for i in T:
        L, P, C = locl.parse(F[a.hash[i]]); L0, P0, C0 = locl.parse(a.raw(i)); assert L == L0 and len(C) == len(C0)
        for (k, x), (k0, x0) in zip(C[0], C0[0]):
            assert k == k0
            if P[k][0][0] in T[i]: assert [s[0] for s in P[x]] == [T[i][P[k][0][0]][j] for j in range(len(P[x]))] and [s[1:] for s in P[x]] == [s[1:] for s in P0[x0]]; c += 1
    print("文件", len(F), "文字表", sum(x == "L" for x in want.values()), "法律文本", sum(x == "T" for x in want.values()), "译文条", nl, "读回核对", c, "大小", round(OUT.stat().st_size / 1e6, 1), "MB")

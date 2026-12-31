"""疯人院瘦身：整个的中文文件（full/、subfont/）→ CHS/data.chs，INT 整份放。台词包重新压缩后面全部挪位，所以用 delta.match 找相同的段。写完只靠 data.chs 和原文件拼回来核对。"""
import shutil, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import delta
from env import GAME, WORK
def one(a): n, new, old = a; d = old.read_bytes(); return n, delta.match(d, new.read_bytes()), len(d), d[:4096]
def main():
    F, S, C = WORK / "full", WORK / "subfont", WORK / "pack/CHS"; C.mkdir(parents=True, exist_ok=True); J = []
    for p in sorted(x for x in F.rglob("*") if x.is_file()):
        r = p.relative_to(F).as_posix()
        if p.suffix == ".int": t = C / "BmGame" / r; t.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(p, t)
        else: J.append((f"BmGame/{r}", p, GAME / "BmGame" / r))
    J += [(f"_font/{p.relative_to(S).as_posix()}", p, GAME / "BmGame/CookedPC" / p.name) for p in sorted(S.rglob("*.upk"))]; w = delta.Writer(C / "data.chs"); most = 0
    with ProcessPoolExecutor(3) as ex:
        for n, P, size, head in ex.map(one, J): w.add(n, head, size, P)
    w.close(); b = (C / "data.chs").read_bytes(); R = delta.read(b)
    for n, new, old in J: assert delta.assemble(b, R[n], old.read_bytes()) == new.read_bytes(), ("拼回来不一样", n); most = max(most, len(R[n][3]))
    print(f"按段存 {len(J)} 个文件，{len(b) >> 20} MB，最多 {most} 段；全部拼回核对一致")
if __name__ == "__main__": main()

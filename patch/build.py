"""做中文补丁：python build.py 作品 --game "游戏目录"  →  _out/作品-chs.zip，解压到游戏目录就能用。
作品：asylum city origins knight blackgate vr shadow。游戏目录只读不改，要是英文原版。要装什么看 README.md。
--int 目录    英文界面文件（.int）另放一处时用，里面的层次跟游戏目录一样。装过直接改文件的旧汉化、又不想重新验证时用
--fonts 目录  开源字体文件放哪，默认 fonts/
--work 目录   中间文件放哪，默认 _work/作品（最多几百 MB，做完可以删）
--out 文件    压缩包放哪"""
import argparse, json, os, shutil, subprocess, sys, tempfile, time, zipfile
from pathlib import Path
H = Path(__file__).resolve().parent
NAME = dict(asylum="阿卡姆疯人院", city="阿卡姆之城", origins="阿卡姆起源", knight="阿卡姆骑士", blackgate="阿卡姆起源 黑门监狱", vr="阿卡姆 VR", shadow="阿卡姆之影")
HAS = dict(asylum="Binaries/ShippingPC-BmGame.exe", city="Binaries/Win32/BatmanAC.exe", origins="SinglePlayer/Binaries/Win32/BatmanOrigins.exe", knight="Binaries/Win64/BatmanAK.exe", blackgate="GameData/ozzyarchive.ara", vr="ArkhamVR/Content/Paks/ArkhamVR-WindowsNoEditor.pak", shadow="")
FONTS = dict(asylum=["思源黑体.ttf", "资源圆体.ttf", "思源宋体_粗_子集.ttf", "SourceHanSansSC-Medium.otf"], city=["思源黑体.ttf", "资源圆体.ttf"], origins=["思源黑体.ttf"], knight=["思源黑体.ttf", "马善政楷书.ttf"], blackgate=["SourceHanSansSC-Medium.otf", "SourceHanSansSC-Bold.otf"])
def run(*a, cwd=None): r = subprocess.run([str(x) for x in a], cwd=cwd); r.returncode and sys.exit(f"这一步出错了，看上面：{a[0]} {a[1]}")
def script(p): run(sys.executable, H / p)
def loader(W, bits):
    """编译 dinput8.dll"""
    z = [os.environ["ZIG"]] if os.environ.get("ZIG") else [sys.executable, "-m", "ziglang"]; T = W / "loader"; T.mkdir(parents=True, exist_ok=True); o = T / "dinput8.dll"; L = H / "loader"
    if bits == 32: run(*z, "cc", "-target", "x86-windows-gnu", "-shared", "-O2", "-s", "-fno-builtin", "-nodefaultlibs", "-Wl,--entry=DllMain", "-o", o, L / "dinput8.c", L / "dinput8.def", "-lkernel32", "-luser32")
    else: run(*z, "cc", "-target", "x86_64-windows-gnu", "-shared", "-O2", "-s", "-fno-builtin", "-o", o, L / "dinput8.c", L / "dinput8_64.def", "-lkernel32", "-luser32")
    return o
def ue3(g, W, G):
    """之城、起源、骑士：译文 → data/ → 读游戏原文件，生成 CHS 文件夹"""
    script(f"{g}/build_data.py"); D = W / "data"; O = W / "pack"; shutil.rmtree(O, ignore_errors=True); C = O / "CHS"; sys.path.insert(0, str(H / "common")); import packages
    packages.build(H / g, G, D, C, **({"slack": 0, "only_en": False} if g == "knight" else {"pre": g == "origins"}))
    def put(a, to): t = C / to; t.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(a, t)
    if g == "origins":
        for to, a in json.loads((D / "界面.json").read_text("utf8")).items(): put(D / a, to)
    else:
        put(D / "fonts_en.upk", "BmGame/CookedPCConsole/fonts_en.upk")
        for d, to in (("INT", "BmGame/Localization/INT"), ("DLC350172", "DLC/350172/Content/BmGame/Localization/int")):
            for p in (D / d).glob("*") if (D / d).is_dir() else (): put(p, f"{to}/{p.name}")
    x = loader(W, 64 if g == "knight" else 32)
    for d in {"city": ["Binaries/Win32"], "knight": ["Binaries/Win64"], "origins": [f"{e}/Binaries/Win32" for e in ("SinglePlayer", "Online") if (G / e / "Binaries/Win32").is_dir()]}[g]: (O / d).mkdir(parents=True); shutil.copy(x, O / d)
    return O
def asylum(g, W, G): O = W / "pack"; shutil.rmtree(O, ignore_errors=True); (O / "Binaries").mkdir(parents=True); script("asylum/build_data.py"); script("asylum/slim.py"); shutil.copy(loader(W, 32), O / "Binaries"); return O
def single(g, W, G): O = W / "pack"; shutil.rmtree(O, ignore_errors=True); O.mkdir(parents=True, exist_ok=True); script(f"{g}/build_data.py"); return O
def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("name", choices=NAME); a.add_argument("--game", required=True); a.add_argument("--int"); a.add_argument("--fonts"); a.add_argument("--work"); a.add_argument("--out"); v = a.parse_args(); g = v.name; t0 = time.time()
    G = Path(v.game).resolve(); W = Path(v.work or H / "_work" / g).resolve(); F = Path(v.fonts or H / "fonts").resolve(); (G / HAS[g]).exists() or sys.exit(f"这里不是《{NAME[g]}》的游戏目录：{G}（没有 {HAS[g]}）")
    lack = [f for f in FONTS.get(g, []) if not (F / f).exists()]; lack and sys.exit(f"{F} 里缺字体文件：{'、'.join(lack)}。先运行 python fonts/get.py")
    W.mkdir(parents=True, exist_ok=True); os.environ.update(ARKHAM_GAME=str(G), ARKHAM_INT=str(Path(v.int).resolve()) if v.int else "", ARKHAM_WORK=str(W), ARKHAM_FONTS=str(F), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    print(f"《{NAME[g]}》", flush=True); O = (asylum if g == "asylum" else ue3 if g in ("city", "origins", "knight") else single)(g, W, G); z = Path(v.out or H / "_out" / f"{g}-chs.zip"); z.parent.mkdir(parents=True, exist_ok=True); P = sorted(p for p in O.rglob("*") if p.is_file())
    X = [(H / g / "readme.txt", "说明.txt")] + ([(H / "fonts/字体授权.txt", "字体授权.txt")] if g != "vr" else []) + ([(H / "fonts/换字体.py", "换字体/换字体.py")] if g in ("asylum", "city", "origins", "knight") else [])
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as f:
        for p in P: f.write(p, p.relative_to(O).as_posix())
        for p, n in X: f.writestr(n, p.read_text("utf8").replace("\n", "\r\n").encode("utf-8-sig") if n == "说明.txt" else p.read_bytes())
    print(f"做好了：{z}，{z.stat().st_size >> 20} MB，{round(time.time() - t0)} 秒")
if __name__ == "__main__": main()

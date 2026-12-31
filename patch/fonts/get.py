"""下载做补丁要用的开源字体，放到本文件夹：python fonts/get.py。约 130 MB，已经有的不重复下。
都从官方地址下载，下完核对校验值。思源宋体_粗_子集.ttf 是从官方的可变字体取 700 粗细、只留简体常用字切出来的。"""
import hashlib, io, sys, urllib.request
from pathlib import Path
H = Path(__file__).resolve().parent; G = "https://raw.githubusercontent.com/google/fonts/"; A = "https://raw.githubusercontent.com/adobe-fonts/source-han-sans/a4f7cf94edfb9d7ffbdfc4841de276358bd7e0f2/OTF/SimplifiedChinese/"
FILES = {   # 文件名: (地址, SHA-256 开头 16 位)
    "思源黑体.ttf": (G + "a85815a42757630ce188fdad368c2dfc444d4773/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf", "a3041811a78c361b"),
    "马善政楷书.ttf": (G + "406197b91ff39a93061c2c2eeaee67ddf2ae1f0d/ofl/mashanzheng/MaShanZheng-Regular.ttf", "6d2546bb189c732a"),
    "SourceHanSansSC-Medium.otf": (A + "SourceHanSansSC-Medium.otf", "1df61d31687d04fd"),
    "SourceHanSansSC-Bold.otf": (A + "SourceHanSansSC-Bold.otf", "df2b90f5bcc6d01d"),
    "资源圆体.ttf": ("https://github.com/CyanoHao/Resource-Han-Rounded/releases/download/v0.990/RHR-CN-0.990.7z#ResourceHanRoundedCN-Medium.ttf", "b2ec1727fbc04b70"),
}
SERIF = (G + "2e61f4355afd22b801791b0df176065082423b87/ofl/notoserifsc/NotoSerifSC%5Bwght%5D.ttf", "050080d9255a8680"); EXTRA = "\xb7\u2014\u220b\u2245\u5570\u7606"   # 国标以外译文用到的
def down(u):
    u, _, inner = u.partition("#"); b = urllib.request.urlopen(u, timeout=300).read()
    if not inner: return b
    import py7zr, tempfile
    with tempfile.TemporaryDirectory() as d:
        with py7zr.SevenZipFile(io.BytesIO(b)) as z: z.extract(d, [inner])
        return (Path(d) / inner).read_bytes()
def check(n, b, h): assert hashlib.sha256(b).hexdigest().startswith(h), f"{n} 下载下来的跟预期不一样，再试一次"
def serif(b, out):
    from fontTools import subset
    from fontTools.ttLib import TTFont
    from fontTools.ttLib.removeOverlaps import removeOverlaps
    from fontTools.varLib import instancer
    C = set(range(0x20, 0x7F)) | set(map(ord, EXTRA))
    for x in range(0xA1, 0xF8):
        for y in range(0xA1, 0xFF):
            try: C.add(ord(bytes([x, y]).decode("gb2312")))
            except UnicodeDecodeError: pass
    t = TTFont(io.BytesIO(b)); s = subset.Subsetter(subset.Options(layout_features=[], hinting=False)); s.populate(unicodes=C); s.subset(t); t = instancer.instantiateVariableFont(t, {"wght": 700}); removeOverlaps(t); t.save(out)
def main():
    for n, (u, h) in FILES.items():
        p = H / n
        if not p.exists(): print("下载", n, flush=True); b = down(u); check(n, b, h); p.write_bytes(b)
    p = H / "思源宋体_粗_子集.ttf"
    if not p.exists(): print("下载并裁切", p.name, flush=True); b = down(SERIF[0]); check(p.name, b, SERIF[1]); serif(b, p)
    print("字体齐了")
if __name__ == "__main__": main()

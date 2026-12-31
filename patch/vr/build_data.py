"""《阿卡姆 VR》：text/lines.tsv → 写回 Game/en/Game.locres → pack/ 下另加的补丁包（版本 3，zlib，只有这一个文件）。只读游戏包"""
import hashlib, struct, sys, zlib; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
import pak; from env import WORK, rows
SRC = "ArkhamVR/Content/Localization/Game/en/Game.locres"; OUT = WORK / "pack/ArkhamVR/Content/Paks"; NAME = "ArkhamVR-WindowsNoEditor_P.pak"
def fs(s):   # FString：全是单字节就单字节，否则 UTF-16
    if not s: return struct.pack("<i", 0)
    if all(ord(c) < 128 for c in s): return struct.pack("<i", len(s) + 1) + s.encode() + b"\0"
    b = (s + "\0").encode("utf-16le"); return struct.pack("<i", -(len(b) // 2)) + b
def write(b, T):   # 逐条走一遍，译了的换字，没译的照抄原字节
    q = 0; o = bytearray(); hit = {}
    def raw(k): nonlocal q; o.extend(b[q:q + k]); q += k
    n, = struct.unpack_from("<I", b, 0); raw(4)
    for _ in range(n):
        _, e = pak.fstr(b, q); raw(e - q); c, = struct.unpack_from("<I", b, q); raw(4)
        for _ in range(c):
            k, e = pak.fstr(b, q); raw(e - q); raw(4); s, e = pak.fstr(b, q)
            if k in T:
                en, zh = T[k]; assert en.rstrip() == s.rstrip() or en == s, (k, en, s); lead = s[:len(s) - len(s.lstrip())] if en != s else ""
                o.extend(fs(zh)); q = e; hit[k] = hit.get(k, 0) + 1
            else: raw(e - q)
    assert q == len(b); return bytes(o), hit
def entry(off, comp, raw, sha, blocks, bs): return struct.pack("<QQQI", off, comp, raw, 1) + sha + struct.pack("<I", len(blocks)) + b"".join(struct.pack("<QQ", *x) for x in blocks) + struct.pack("<BI", 0, bs)
def pack(name, data, mount, bs=65536):
    Z = [zlib.compress(data[i:i + bs]) for i in range(0, len(data), bs)]; H = 8 + 8 + 8 + 4 + 20 + 4 + 16 * len(Z) + 5; p = H; B = []
    for z in Z: B.append((p, p + len(z))); p += len(z)
    body = b"".join(Z); sha = hashlib.sha1(body).digest(); f = entry(0, len(body), len(data), sha, B, bs) + body
    ix = fs(mount) + struct.pack("<I", 1) + fs(name) + entry(0, len(body), len(data), sha, B, bs)
    return f + ix + struct.pack("<IIQQ", 0x5A6F12E1, 3, len(f), len(ix)) + hashlib.sha1(ix).digest()
def translations():   # 台词出包时才按词折行（linebreak.py）；界面照译稿，hand-breaks.txt 里有的换成折好的
    from linebreak import cook, ui, unused
    T = {k: (e, cook(z) if "KINKS" in k else ui(z)) for k, e, z in ((r["key"], r["en"], r["zh"]) for r in rows(Path(__file__).resolve().parent / "text/lines.tsv"))}
    assert not unused(), ("hand-breaks.txt 对不上译稿", unused()); return T
if __name__ == "__main__":
    v, m, I = pak.index(); b = pak.read(I, SRC, v); T = translations(); d, hit = write(b, T)
    print("原表", len(b), "新表", len(d), "译文", len(T), "写进", len(hit), "同一编号出现多次", {k: n for k, n in hit.items() if n > 1}, "没写进", sorted(set(T) - set(hit))[:9])
    OUT.mkdir(parents=True, exist_ok=True); (OUT / NAME).write_bytes(pack(SRC, d, m)); print(OUT / NAME, (OUT / NAME).stat().st_size)

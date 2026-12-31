"""字体：把三款中文 Flash 字体写进 Startup_INT.upk。write_font.py 输出CookedPC目录 字体库.gfx
字体对象变大，放到文件末尾，别的对象原地不动；写成不压缩的包。字体库由 menu_font.py 出。"""
import struct, sys
from pathlib import Path
from upk import Upk, GAME
N = "Startup_INT.upk"
g = GAME / "BmGame/CookedPC" / N; u = Upk(g); raw = g.read_bytes(); F = Path(sys.argv[2]).read_bytes()
i = next(i for i in range(u.en) if u.path(i + 1) == "fonts_en.fonts_en"); _, _, _, _, sz, of = u.exp[i]; o = u.b[of:of + sz]; p, n = u.obj(i)["RawData"]; a = p - of; assert a + n == sz - 8
# 标记里的大小在数据前：名8 类8 大小4 序号4 → 数据（个数4 + 字节）
new = o[:a - 8] + struct.pack("<i", len(F) + 4) + o[a - 4:a] + struct.pack("<i", len(F)) + F + o[a + n:]
q = 16 + struct.unpack_from("<i", raw, 12)[0] + 48; g, = struct.unpack_from("<i", raw, q); q += 4 + 12 * g + 8; cf, cn = struct.unpack_from("<2i", raw, q)
b = bytearray(u.b); at = len(b); b += new; pe = u.eo
for k in range(i): pe += 68 + 4 * struct.unpack_from("<i", b, pe + 44)[0]
assert struct.unpack_from("<2i", b, pe + 32) == (sz, of); struct.pack_into("<2i", b, pe + 32, len(new), at); struct.pack_into("<2i", b, q, 0, 0); b[q+8:q+16] = raw[q+8+16*cn:q+16+16*cn]   # 压缩方式 0、分块 0；分块表后面还有 8 字节包头，要接上来
fl, = struct.unpack_from("<I", b, 16 + struct.unpack_from("<i", raw, 12)[0]); struct.pack_into("<I", b, 16 + struct.unpack_from("<i", raw, 12)[0], fl & ~0x02000000)   # 去掉「整包压缩」标志
f = Path(sys.argv[1]) / N; f.write_bytes(b); v = Upk(f)
assert v.en == u.en and all(v.b[y[5]:y[5] + y[4]] == u.b[x[5]:x[5] + x[4]] for k, (x, y) in enumerate(zip(u.exp, v.exp)) if k != i); p, n = v.obj(i)["RawData"]; assert v.b[p + 4:p + n] == F
print("字体", len(F), "包", len(b), "标志", hex(fl))

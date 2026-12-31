"""TXTR 贴图解码：头 0x80，0xC 宽 0xE 高，0x15 格式（0=BGRA 6=DXT1 8=DXT5），0x18 层数；0x80 数据长度，0x84 起是数据，尾巴 28 字节。"""
import io, struct
from PIL import Image
def load(b):
    w, h = struct.unpack_from(">HH", b, 12); f = b[0x15]; d = b[0x84:]
    if f == 0: return Image.frombytes("RGBA", (w, h), d[:w * h * 4], "raw", "BGRA")
    cc = {6: b"DXT1", 8: b"DXT5", 7: b"DXT3"}[f]; n = max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * (8 if f == 6 else 16)
    hd = struct.pack("<4s7I44x", b"DDS ", 124, 0x81007, h, w, n, 0, 1) + struct.pack("<2I4s5I", 32, 4, cc, 0, 0, 0, 0, 0) + struct.pack("<5I", 0x1000, 0, 0, 0, 0)
    return Image.open(io.BytesIO(hd + d[:n])).convert("RGBA")

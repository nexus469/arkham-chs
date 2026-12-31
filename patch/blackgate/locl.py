"""LOCL 文字表读写（大端）：'LOCL' 版本7 27×语言列号（地区×语言→列） 池个数 池[u32 段数 ×{变长长度 串 f32 起 f32 止}] 列数 键数 列×键×(键池号,值池号)。
列：0英 1法 2德 3意 4西 5西(美洲) 6俄。"""
import struct
def parse(b):
    assert b[:4] == b"LOCL"; v, n = struct.unpack_from(">II", b, 4); assert v == 7
    lang = struct.unpack_from(f">{n}I", b, 12); p = 12 + 4 * n; c, = struct.unpack_from(">I", b, p); p += 4; pool = []
    for _ in range(c):
        k, = struct.unpack_from(">I", b, p); p += 4; x = []
        for _ in range(k):
            l = sh = 0
            while True:
                q = b[p]; p += 1; l |= (q & 127) << sh; sh += 7
                if q < 128: break
            x.append((b[p:p + l].decode("utf8"), *struct.unpack_from(">ff", b, p + l))); p += l + 8
        pool.append(x)
    nc, nk = struct.unpack_from(">II", b, p); p += 8; cols = []
    for _ in range(nc):
        r = struct.unpack_from(f">{2 * nk}I", b, p); p += 8 * nk; cols.append(list(zip(r[::2], r[1::2])))
    assert p == len(b), (p, len(b)); return lang, pool, cols
def build(lang, pool, cols):
    o = [b"LOCL", struct.pack(">II", 7, len(lang)), struct.pack(f">{len(lang)}I", *lang), struct.pack(">I", len(pool))]
    for x in pool:
        o.append(struct.pack(">I", len(x)))
        for s, a, z in x:
            s = s.encode("utf8"); l = len(s); h = bytearray()
            while True:
                q = l & 127; l >>= 7; h.append(q | (128 if l else 0))
                if not l: break
            o += [bytes(h), s, struct.pack(">ff", a, z)]
    o.append(struct.pack(">II", len(cols), len(cols[0])))
    for c in cols:
        for kv in c: o.append(struct.pack(">II", *kv))
    return b"".join(o)

"""瘦身包 data.chs：每个文件只存「跟英文原文件不一样的几段」，外挂 dinput8.dll 读原文件时在内存里换上。
格式（小端）：头 32 字节 = "CHSDELT1"、文件数 u32、索引大小 u32、索引位置 u64、空 8；中间是各段内容；末尾索引，每个文件 =
  名字字数（含结尾 0）u32、段数 u32、新大小 u64、原大小 u64、原文件前 4096 字节的 CRC32 u32、空 u32、名字 UTF-16 补齐到 8、每段 {新文件里的起点 u64、来源 u64}；来源最高位 1 = 本文件里的偏移，0 = 原文件里的偏移
下面说的“段” = (长度, 原文件里的位置, None) 或 (长度, -1, 新内容)。"""
import struct, zlib
NEW = 1 << 63
class Writer:
    def __init__(s, path): s.f = open(path, "wb"); s.f.write(bytes(32)); s.at = 32; s.idx = []; s.n = 0
    def add(s, rel, head, size, P):
        """head = 原文件开头 4096 字节，size = 原文件大小"""
        S = []; at = 0; prev = -2
        for n, o, b in P:
            if not n: continue
            if o < 0: assert len(b) == n; s.f.write(b); S.append((at, s.at | NEW)); s.at += n; prev = -2
            else:
                if o != prev: S.append((at, o))   # 接着上一段的原文件内容就并成一段
                prev = o + n
            at += n
        nm = (rel.replace("/", "\\") + "\0").encode("utf-16-le"); b = struct.pack("<2I2Q2I", len(nm) // 2, len(S), at, size, zlib.crc32(head[:4096]), 0) + nm; s.idx.append(b + bytes(-len(b) % 8) + b"".join(struct.pack("<2Q", *x) for x in S)); s.n += 1
    def close(s):
        s.f.write(bytes(-s.at % 8)); s.at += -s.at % 8; x = b"".join(s.idx); s.f.write(x); s.f.seek(0); s.f.write(b"CHSDELT1" + struct.pack("<2IQ", s.n, len(x), s.at)); s.f.close(); return s.at + len(x)
def read(b):
    """data.chs 的内容 → {名字: (新大小, 原大小, 原文件 CRC, [(起点, 来源)])}"""
    q, = struct.unpack_from("<Q", b, 16); R = {}
    while q < len(b): nc, ns, z, o, crc, _ = struct.unpack_from("<2I2Q2I", b, q); q += 32; nm = b[q:q+2*nc-2].decode("utf-16-le").replace("\\", "/"); q += (2 * nc + 7) & ~7; R[nm] = (z, o, crc, list(struct.iter_unpack("<2Q", b[q:q+16*ns]))); q += 16 * ns
    return R
def assemble(b, e, d):
    """b = data.chs，e = read() 里的一条，d = 原文件 → 完整的中文文件"""
    z, o, crc, S = e; assert len(d) == o and zlib.crc32(d[:4096]) == crc, "原文件跟做补丁时的不一样"; v, w = memoryview(b), memoryview(d); r = bytearray()
    for i, (a, s) in enumerate(S): n = (S[i+1][0] if i + 1 < len(S) else z) - a; r += (v if s & NEW else w)[(s & NEW - 1):(s & NEW - 1) + n]
    assert len(r) == z; return bytes(r)
def join(P, d): return b"".join(b if o < 0 else d[o:o+n] for n, o, b in P)
def grid(d, o, z, step=512):
    """两边同一位置比前 z 字节，每 step 字节一格 → 段"""
    P = []; a = 0
    while a < z:
        k = o[a:min(a+step, z)] == d[a:min(a+step, z)]; e = a
        while e < z and (o[e:min(e+step, z)] == d[e:min(e+step, z)]) == k: e = min(e + step, z)
        P.append((e - a, a, None) if k else (e - a, -1, o[a:e])); a = e
    return P
def _common(d, i, o, j):
    """d[i:] 和 o[j:] 从头起有多少字节一样"""
    n = 0; w = 64; m = min(len(d) - i, len(o) - j)
    while n < m:
        w = min(w, m - n); a, b = d[i+n:i+n+w], o[j+n:j+n+w]
        if a == b: n += w; w = min(w * 4, 1 << 20); continue
        x = int.from_bytes(a, "little") ^ int.from_bytes(b, "little"); return n + ((x & -x).bit_length() - 1) // 8
    return n
def match(d, o, W=32, MIN=64):
    """内容会挪位的文件：原文件每 32 字节一格建表，新文件逐字节找，找到就往两头延伸 → 段。要 numpy"""
    import numpy as np
    K = [np.uint64(x) for x in (0x9E3779B97F4A7C15, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0x27D4EB2F165667C5)]
    def mix(a): h = a[0] * K[0]; h ^= a[1] * K[1]; h ^= a[2] * K[2]; h ^= a[3] * K[3]; return h
    g = np.frombuffer(d[:len(d) // W * W], "<u8").reshape(-1, 4).T; keys, first = np.unique(mix(g), return_index=True) if g.size else (np.zeros(0, np.uint64), np.zeros(0, np.int64)); STEP = 1 << 20
    def hits(at):
        """新文件里从 at 起，一兆一兆地给出能在表里查到的位置"""
        while at + W <= len(o) and len(keys):
            n = min(STEP, len(o) - W + 1 - at); v = np.empty(n + 24, "<u8"); t = o[at:at+n+31]
            for k in range(8): x = np.frombuffer(t, "<u8", (len(t) - k) // 8, k); v[k::8] = x[:len(v[k::8])]
            h = mix((v[:n], v[8:n+8], v[16:n+16], v[24:n+24])); j = np.searchsorted(keys, h); j[j == len(keys)] = 0; ok = np.flatnonzero(keys[j] == h); yield at, n, ok + at, first[j[ok]] * W; at += n
    P = []; lit = i = 0; nxt = None
    while True:
        jumped = False
        for at, n, pos, src in hits(i):
            k = int(np.searchsorted(pos, i))
            while k < len(pos):
                i = int(pos[k]); s = int(src[k])
                if nxt is not None and (q := i + nxt) + W <= len(d) and q >= 0 and d[q:q+W] == o[i:i+W]: s = q   # 先试接着上一段的位置
                elif d[s:s+W] != o[i:i+W]: k += 1; continue
                a, b = i, s
                while a > lit and b > 0 and o[a-1] == d[b-1]: a -= 1; b -= 1
                z = i + W + _common(d, s + W, o, i + W)
                if z - a < MIN: k += 1; continue
                if a > lit: P.append((a - lit, -1, o[lit:a]))
                P.append((z - a, b, None)); lit = i = z; nxt = b - a
                if i >= at + n: jumped = True; break
                k = int(np.searchsorted(pos, i))
            if jumped: break
        if not jumped: break
    if lit < len(o): P.append((len(o) - lit, -1, o[lit:]))
    return P

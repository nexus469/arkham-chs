"""之城、起源、骑士的 upk 包：台词对象原地改，长度一个字节都不变，所以导出表、分块结构、别的对象全都不动，只重新压缩碰到的压缩块。
怎么换字三作不一样，写在各作的 dialogue.py：CLASSES（台词对象的类名）、rebuild(包, 类名, 对象, 译文) → 同样长度的新对象、check(包, 类名, 对象, 译文)。"""
import bisect, importlib.util, json, struct, sys, zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import lzo
import delta
MAGIC = 0x9E2A83C1; I = lambda *a: struct.pack(f"<{len(a)}i", *a); i32 = lambda b, p: struct.unpack_from("<i", b, p)[0]
def fstr(b, p):
    """p 处的字符串"""
    n = i32(b, p); return (b[p+4:p+4+n].decode("latin-1") if n >= 0 else b[p+4:p+4-2*n].decode("utf-16-le", "replace")).rstrip("\0")
def wstr(s): e = s.encode("utf-16-le") + b"\0\0"; return I(-(len(e) // 2)) + e
class Pkg:
    def __init__(s, d, classes, extra=False):
        """extra = 导出表每项后面还跟着一串数（起源）"""
        s.d = d; assert len(d) > 200 and struct.unpack_from("<I", d)[0] == MAGIC, "不是 upk 包"; s.data, n = struct.unpack_from("<2i", d, 8); q = 16 + (n if n >= 0 else -2 * n); s.nn, s.no, s.en, s.eo, s.im, s.io = struct.unpack_from("<6i", d, q + 4)
        s.table = q + 68 + 12 * i32(d, q + 64) + 8; s.flag, cn = struct.unpack_from("<2i", d, s.table); s.ch = [struct.unpack_from("<4i", d, s.table + 8 + 16 * k) for k in range(cn)] if s.flag else []; s.bl = []; s.cache = {}
        assert s.flag in (0, 1, 2), s.flag
        for k, (uo, us, co, cs) in enumerate(s.ch):   # 分块：解开后位置、大小，压缩后位置、大小。每块再分成 128K 的压缩块
            assert not k or s.ch[k-1][0] + s.ch[k-1][1] == uo, "分块不连续"
            if not us: continue
            m, bs, _, ut = struct.unpack_from("<I3i", d, co); assert m == MAGIC and ut == us, "分块头不对"; nb = (ut + bs - 1) // bs; p = co + 16 + 8 * nb; T = struct.unpack_from(f"<{2*nb}i", d, co + 16)
            for j in range(nb): s.bl.append((uo, T[2*j+1], p, T[2*j], k)); uo += T[2*j+1]; p += T[2*j]
            assert uo == sum(s.ch[k][:2]) and p == co + cs, "分块内容不对"
        s.st = [x[0] for x in s.bl]; s.size = sum(s.ch[-1][:2]) if s.flag else len(d); b = s.read(s.no, s.io - s.no); p = 0; s.name = []
        for _ in range(s.nn):
            l = i32(b, p); e = p + 4 + (l if l >= 0 else -2 * l); s.name.append((b[p+4:e].decode("latin-1") if l >= 0 else b[p+4:e].decode("utf-16-le", "replace")).rstrip("\0")); p = e + 8
        b = s.read(s.io, 28 * s.im); C = {-k - 1: c for k in range(s.im) if (c := s.name[i32(b, 28 * k + 20)]) in classes}; s.exp = []; s.pos = []
        if extra:
            b = s.read(s.eo, max(s.data - s.eo, 72 * s.en)); p = 0
            for _ in range(s.en): x = struct.unpack_from("<13i", b, p); s.exp.append(x); s.pos.append(s.eo + p); assert 0 <= x[12] < 64, "导出表不对"; p += 72 + 4 * x[12]
        else: b = s.read(s.eo, 72 * s.en); s.exp = [x[:12] for x in struct.iter_unpack("<18i", b)]; s.pos = range(s.eo, s.eo + 72 * s.en, 72)
        s.talk = [(i, C[x[0]]) for i, x in enumerate(s.exp) if x[0] in C]   # 台词对象：(序号, 类名)
    def block(s, i):
        if i not in s.cache:
            if len(s.cache) > 300: s.cache.clear()
            _, us, p, cs, _ = s.bl[i]; r = s.d[p:p+cs]; s.cache[i] = r if cs == us else lzo.decompress(r, False, us) if s.flag == 2 else zlib.decompress(r); assert len(s.cache[i]) == us
        return s.cache[i]
    def read(s, off, n):
        if not s.flag: return s.d[off:off+n]
        i = bisect.bisect_right(s.st, off) - 1; o = []
        while n > 0: a = off - s.st[i]; x = s.block(i)[a:a+n]; assert x, "读出界"; o.append(x); n -= len(x); off += len(x); i += 1
        return b"".join(o)
    def nm(s, i): e = s.exp[i]; return s.name[e[3]] + (f"_{e[4]-1}" if e[4] > 0 else "")
    def key(s, i):
        g = []; k = s.exp[i][2] - 1
        while k >= 0: g.append(s.nm(k)); k = s.exp[k][2] - 1
        return (".".join(reversed(g)) + "|" + s.nm(i)).lower()
    def obj(s, i): return s.read(s.exp[i][10], s.exp[i][9])
    def pack(s, b):
        z = lzo.compress(bytes(b), 1, False) if s.flag == 2 else zlib.compress(bytes(b)); return z
class NoRoom(Exception): pass
def inplace(u, M, T, extra):
    """→ (段, 台词处数)，没有要改的段是 None"""
    E = []; n = 0
    for i, c in u.talk:
        k = u.key(i)
        if k not in T: continue
        b = u.obj(i)
        try: o = M.rebuild(u, c, b, T[k])
        except AssertionError as e: raise AssertionError(f"{k}：{e}") from None
        if o is None: continue   # 没有字幕的对象
        n += 1; assert len(o) == len(b), (k, "长度变了", len(b), len(o))
        if o != b: E.append((u.exp[i][10], o))
    if not E: return None, n
    d = u.d
    if not u.flag:
        o = bytearray(d)
        for a, b in E: o[a:a+len(b)] = b
        o = bytes(o); P = delta.grid(d, o, len(d)); N = {}
    else:
        N = {}
        for a, b in E:
            i = bisect.bisect_right(u.st, a) - 1
            while i < len(u.bl) and u.st[i] < a + len(b):
                x = N.setdefault(i, bytearray(u.block(i))); k = a - u.st[i]; v = b[max(0, -k):len(x) - k]; k = max(0, k); x[k:k+len(v)] = v; i += 1
        c0 = u.ch[0][2]; h = bytearray(d[:c0]); P = []; at = c0; k = 0
        for i, (uo, us, co, cs) in enumerate(u.ch):
            a = k
            while k < len(u.bl) and u.bl[k][4] == i: k += 1
            if a == k: assert not cs; struct.pack_into("<2i", h, u.table + 16 + 16 * i, at, 0); continue
            Z = []
            for j in range(a, k):
                _, y, p, z, _ = u.bl[j]; x = u.pack(N[j]) if j in N else None
                if x is not None and len(x) >= y: x = bytes(N[j]) if extra else x   # 起源：压不小就存原样
                Z.append((len(x), -1, x) if x is not None else (z, p, None))
            H = struct.pack("<I3i", MAGIC, i32(d, co + 4), sum(x[0] for x in Z), us) + b"".join(I(x[0], u.bl[a+j][1]) for j, x in enumerate(Z)); P += [(len(H), -1, H), *Z]; n1 = len(H) + sum(x[0] for x in Z); struct.pack_into("<2i", h, u.table + 16 + 16 * i, at, n1); at += n1
        P = delta.grid(d, bytes(h), c0) + P; o = delta.join(P, d)
    # 重新打开核对：结构不变，换过的压缩块解开等于想要的，没换的原样搬过来；台词再读一遍等于译文
    v = Pkg(o, M.CLASSES, extra); assert v.size == u.size and len(v.bl) == len(u.bl) and v.exp == u.exp and v.name == u.name, "包结构变了"
    for i, x in enumerate(v.bl): y = u.bl[i]; assert x[:2] == y[:2] and (v.block(i) == N[i] if i in N else o[x[2]:x[2]+x[3]] == d[y[2]:y[2]+y[3]]), "别的内容变了"
    m = 0
    for i, c in v.talk:
        if (k := v.key(i)) in T: m += M.check(v, c, v.obj(i), T[k])
    assert m == n, ("条数不对", m, n); return P, n
def movie(path, S, pre=False, only_en=True, slack=6):
    """.usm 视频字幕：同一时刻各种语言的字幕块并成一块只留中文，总长度不变，所以文件其他内容不挪位置。S = [(毫秒, 字幕)]。
    pre = 把英文字幕开头的“时长|”照抄到中文前面。→ (原文件开头, 原大小, 段)"""
    G = []
    with open(path, "rb") as f:
        size = f.seek(0, 2); at = 0
        while at + 32 <= size:
            f.seek(at); h = f.read(32); n = struct.unpack_from(">I", h, 4)[0] + 8
            if h[:4] == b"@SBT" and not h[15] & 3:
                assert h[9] == 24, "字幕块头不对"; x = f.read(n - 32); lg, fr, sa, du = struct.unpack_from("<4I", x); ts, = struct.unpack_from(">I", h, 16); g = G[-1] if G else None; en = lg == 0; t = x[20:].split(b"|", 1)[0] + b"|" if pre and en else b""
                if g and g["at"] + g["n"] == at and g["start"] == sa and g["ts"] == ts and not (pre and g["en"] and en):
                    g["n"] += n
                    if en: g.update(en=True, dur=du, pre=t)
                else: G.append(dict(at=at, n=n, h=h, ts=ts, fr=fr, start=sa, dur=du, en=en, pre=t))
            at += n
        f.seek(0); head = f.read(4096)
    if only_en: G = [g for g in G if g["en"]]   # 只含别的语言的块不碰
    assert len(G) == len(S), ("字幕条数不对", len(G), len(S)); P = []; at = 0
    for g, (ms, z) in zip(G, S):
        assert abs(g["start"] * 1000 // g["fr"] - ms) <= slack, ("字幕时间不对", z); t = g["pre"] + z.encode() + b"\0"; room = g["n"] - 52 - len(t); assert room >= 0, ("字幕放不下", z); h = bytearray(g["h"]); struct.pack_into(">I", h, 4, g["n"] - 8)
        if only_en and struct.unpack_from(">H", h, 10)[0] > room: struct.pack_into(">H", h, 10, room)   # 末尾填充字节不能盖住字幕
        P += [(g["at"] - at, at, None), (g["n"], -1, bytes(h) + struct.pack("<5I", 0, g["fr"], g["start"], g["dur"], len(t)) + t + bytes(room))]; at = g["at"] + g["n"]
    return head, size, P + [(size - at, at, None)]
def _init(mod, data, paths):
    global M, T
    sys.path[:0] = paths; s = importlib.util.spec_from_file_location("dialogue", mod); M = importlib.util.module_from_spec(s); s.loader.exec_module(M); T = json.loads(Path(data).read_text("utf8"))["台词"]
def _one(a):
    root, rel = a; p = Path(root) / rel
    if not p.exists(): return rel, None, 0, 0, None, ""
    try:
        d = p.read_bytes(); u = Pkg(d, M.CLASSES, getattr(M, "EXTRA", False)); assert M.english(u, T), "不是英文原版，先在 Steam 里“验证游戏文件的完整性”"
        try: P, n = inplace(u, M, T, getattr(M, "EXTRA", False))
        except NoRoom: P, n = M.append(u, T)   # 骑士有几个小包只有英文，原地放不下
        return rel, P, n, len(d), d[:4096], ""
    except Exception as e: return rel, None, 0, 0, None, f"{type(e).__name__} {e}"[:300]
def build(game_dir, root, data, out, **kw):
    """台词包、视频 → out/data.chs。game_dir = 各作脚本的目录，data = build_data.py 做好的数据目录"""
    out.mkdir(parents=True, exist_ok=True); D = json.loads((data / "台词.json").read_text("utf8")); F = D["文件"]; w = delta.Writer(out / "data.chs"); bad = []; tot = miss = 0
    with ProcessPoolExecutor(3, initializer=_init, initargs=(str(game_dir / "dialogue.py"), str(data / "台词.json"), [str(Path(__file__).parent)])) as ex:
        for k in range(0, len(F), 60):   # 一批批交，免得做好的攒在内存里
            for rel, P, n, size, head, e in ex.map(_one, [(str(root), r) for r in F[k:k+60]]):
                tot += n; miss += head is None and not e
                if e: bad.append(f"{rel}：{e}")
                elif P: w.add(rel, head, size, P)
            print(f"  台词包 {min(k + 60, len(F))} / {len(F)}", flush=True)
    for rel, S in json.loads((data / "视频.json").read_text("utf8")).items():
        if (root / rel).exists():
            try: h, z, P = movie(root / rel, S, **kw); w.add(rel, h, z, P)
            except AssertionError as e: bad.append(f"{rel}：{e}")
    if bad: raise SystemExit(f"有 {len(bad)} 个文件没写成：\n  " + "\n  ".join(bad[:20]))
    n = w.n; print(f"  台词 {tot} 处，按段存的文件 {n} 个，{w.close() >> 20} MB" + (f"；跳过 {miss} 个没安装的（多半是没有的 DLC）" if miss else ""))

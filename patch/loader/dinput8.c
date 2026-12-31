// 蝙蝠侠系列中文外挂：dinput8.dll 代理，四作共用：起源、疯人院、之城用 32 位的，骑士用 dinput8_64.dll（装的时候改名）。游戏读「CHS 文件夹里有同名文件」的文件时，改读 CHS 里的；原文件一个字节都不动。
// 放在游戏主程序旁边；CHS 在游戏根目录（从 dll 往上找），里面的路径跟游戏一样。日志：CHS\\log_主程序名.txt，每次启动重写。
// 瘦身：CHS\\data.chs 只存改过的几段（格式见 common/delta.py），读原文件时在内存里换上，拼出来跟完整的中文文件一样。原文件的大小、开头 4096 字节对不上就不换，日志里写明。
// 起源：不许往 CHS 里放 Startup.upk 等有指纹的包，这里也写死跳过。
// 疯人院：字幕是引擎用贴图字体画的，按分辨率挑 _font\\字高 那一档字体包（data.chs 里的，或 CHS\\_font 里整份的），再把写死的行距改大。
#include <windows.h>
typedef HRESULT(WINAPI *DI8)(HINSTANCE, DWORD, const void *, void **, void *);
typedef HANDLE(WINAPI *CFW)(LPCWSTR, DWORD, DWORD, LPSECURITY_ATTRIBUTES, DWORD, DWORD, HANDLE);
typedef DWORD(WINAPI *GAW)(LPCWSTR);
typedef BOOL(WINAPI *GAX)(LPCWSTR, GET_FILEEX_INFO_LEVELS, void *);
typedef HANDLE(WINAPI *FFW)(LPCWSTR, LPWIN32_FIND_DATAW);
typedef HANDLE(WINAPI *FFX)(LPCWSTR, FINDEX_INFO_LEVELS, void *, FINDEX_SEARCH_OPS, void *, DWORD);
static CFW oCFW; static GAW oGAW; static GAX oGAX; static FFW oFFW; static FFX oFFX;
#define N 4096
static WCHAR root[MAX_PATH]; static int rlen; static WCHAR *tab[N], *alt[N]; static WCHAR altp[400]; static int count; static WCHAR pool[1 << 19]; static int used; static HANDLE lg = INVALID_HANDLE_VALUE; static LONG lines; static BYTE seen[N]; static int origins;
static const WCHAR *SKIP[] = {L"startup.upk", L"frontend.upk", L"bmgame.upk", L"core.upk", L"engine.upk", L"gfxui.upk", L"akaudio.upk", L"ipdrv.upk", L"onlinesubsystemsteamworks.upk"};
static WCHAR low(WCHAR c) { return c == '/' ? '\\' : c >= 'A' && c <= 'Z' ? c + 32 : c; }
static int eq(const WCHAR *a, const WCHAR *b) { while (*a && low(*a) == low(*b)) a++, b++; return low(*a) == low(*b); }
static unsigned hash(const WCHAR *s) { unsigned h = 2166136261u; for (; *s; s++) h = (h ^ low(*s)) * 16777619u; return h % N; }
static int slot(const WCHAR *s) { unsigned h = hash(s); while (tab[h] && !eq(tab[h], s)) h = (h + 1) % N; return h; }
static void put(const WCHAR *a, const WCHAR *b) {
    char u[1200]; int n = 0; DWORD w; const WCHAR *p[2] = {a, b};
    if (lg == INVALID_HANDLE_VALUE || InterlockedIncrement(&lines) > 4000) return;
    for (int i = 0; i < 2; i++) if (p[i]) { int k = WideCharToMultiByte(CP_UTF8, 0, p[i], -1, u + n, sizeof u - n - 4, 0, 0); if (k > 0) n += k - 1; }
    u[n++] = '\r'; u[n++] = '\n'; WriteFile(lg, u, n, &w, 0);
}
static void walk(WCHAR *d, int n, int base) {   // d = 目录（不带末尾斜杠），登记下面所有文件的相对路径
    WIN32_FIND_DATAW f; lstrcpyW(d + n, L"\\*"); HANDLE h = FindFirstFileW(d, &f); if (h == INVALID_HANDLE_VALUE) return;
    do {
        int k = lstrlenW(f.cFileName); if (f.cFileName[0] == '.' || f.cFileName[0] == '_' || n + k + 4 > MAX_PATH) continue;
        d[n] = '\\'; lstrcpyW(d + n + 1, f.cFileName);
        if (f.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) { walk(d, n + 1 + k, base); continue; }
        if (n < base + 1) continue;   // CHS 根下的日志、说明不算
        int no = 0; for (int i = 0; i < (int)(sizeof SKIP / sizeof *SKIP); i++) no |= eq(SKIP[i], f.cFileName);
        int l = lstrlenW(d + base + 1) + 1, s = slot(d + base + 1);
        if (no && origins) { put(L"跳过有指纹的包 ", d + base + 1); continue; }
        if (!tab[s] && count < N - 64 && used + l < (int)(sizeof pool / sizeof *pool)) { tab[s] = pool + used; lstrcpyW(tab[s], d + base + 1); used += l; count++; }
    } while (FindNextFileW(h, &f)); FindClose(h);
}
static const WCHAR *redir(const WCHAR *p, WCHAR *o) {   // 有中文版就返回新路径，没有就原样
    WCHAR t[600]; if (!p || !count) return p; DWORD e = GetLastError(); DWORD n = GetFullPathNameW(p, 600, t, 0); SetLastError(e);
    if (!n || n >= 600) return p; WCHAR *q = t; if (q[0] == '\\' && q[1] == '\\' && q[2] == '?' && q[3] == '\\') q += 4;
    for (int i = 0; i < rlen; i++) if (low(q[i]) != low(root[i])) return p;
    if (q[rlen] != '\\') return p; int s = slot(q + rlen + 1); if (!tab[s]) return p;
    lstrcpyW(o, root); lstrcatW(o, L"\\CHS\\"); lstrcatW(o, alt[s] ? alt[s] : tab[s]); if (!seen[s]) { seen[s] = 1; put(L"中文 ", tab[s]); } return o;
}
// ---- 瘦身：原文件 + 改过的几段 ----
typedef unsigned long long u64;
typedef BOOL(WINAPI *RDF)(HANDLE, void *, DWORD, DWORD *, OVERLAPPED *); typedef DWORD(WINAPI *SFP)(HANDLE, LONG, LONG *, DWORD); typedef BOOL(WINAPI *SFX)(HANDLE, LARGE_INTEGER, LARGE_INTEGER *, DWORD);
typedef DWORD(WINAPI *GFS)(HANDLE, DWORD *); typedef BOOL(WINAPI *GFX)(HANDLE, LARGE_INTEGER *); typedef BOOL(WINAPI *CLH)(HANDLE); typedef BOOL(WINAPI *GIH)(HANDLE, BY_HANDLE_FILE_INFORMATION *);
static RDF oRDF; static SFP oSFP; static SFX oSFX; static GFS oGFS; static GFX oGFX; static CLH oCLH; static GIH oGIH;
typedef struct { u64 at, src; } SEG;   // 新文件里的起点；最高位 1 = data.chs 里的偏移，0 = 原文件里的偏移
typedef struct { u64 nsz, osz; const WCHAR *name; const SEG *g; DWORD n, crc; BYTE bad, said; } DF;
typedef struct { HANDLE h; DF *d; u64 pos; } OPN;
#define MO 1024
#define BLOB (1ull << 63)
static DF *df; static int dn, dtab[N]; static HANDLE pk = INVALID_HANDLE_VALUE; static OPN op[MO]; static volatile LONG nop; static SRWLOCK lk = SRWLOCK_INIT;
static BOOL rdat(HANDLE h, u64 at, void *b, DWORD n) {   // 从指定位置读满
    BYTE *p = b; while (n) { OVERLAPPED o; DWORD k = 0; for (int i = 0; i < (int)sizeof o; i++) ((volatile char *)&o)[i] = 0; o.Offset = (DWORD)at; o.OffsetHigh = (DWORD)(at >> 32); if (!(oRDF ? oRDF : ReadFile)(h, p, n, &k, &o) || !k) return 0; p += k; at += k; n -= k; } return 1;
}
static DWORD crc(const BYTE *b, int n) { DWORD c = ~0u; for (int i = 0; i < n; i++) { c ^= b[i]; for (int k = 0; k < 8; k++) c = c >> 1 ^ (0xEDB88320u & (0u - (c & 1))); } return ~c; }
static void loadpk(const WCHAR *dir) {
    WCHAR p[MAX_PATH + 40], m[120]; BYTE hd[32]; lstrcpyW(p, dir); lstrcatW(p, L"\\data.chs"); HANDLE h = CreateFileW(p, GENERIC_READ, FILE_SHARE_READ, 0, OPEN_EXISTING, 0, 0); if (h == INVALID_HANDLE_VALUE) { put(L"没有 data.chs", 0); return; }
    DWORD isz; u64 io; int nf; BYTE *b; if (!rdat(h, 0, hd, 32) || *(u64 *)hd != 0x31544c4544534843ull) { put(L"data.chs 不认识", 0); CloseHandle(h); return; }
    nf = *(int *)(hd + 8); isz = *(DWORD *)(hd + 12); io = *(u64 *)(hd + 16); b = VirtualAlloc(0, isz + nf * sizeof(DF) + 64, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE);
    if (!b || !rdat(h, io, b, isz)) { put(L"data.chs 读不全", 0); CloseHandle(h); return; }
    df = (DF *)(b + ((isz + 15) & ~15u)); for (int i = 0; i < N; i++) dtab[i] = -1;
    for (int i = 0; i < nf && i < N - 64; i++) {
        DWORD nc = *(DWORD *)b, ns = *(DWORD *)(b + 4); DF *d = df + dn; d->nsz = *(u64 *)(b + 8); d->osz = *(u64 *)(b + 16); d->crc = *(DWORD *)(b + 24); d->n = ns; d->bad = d->said = 0; b += 32; d->name = (WCHAR *)b; b += (nc * 2 + 7) & ~7u; d->g = (SEG *)b; b += ns * sizeof(SEG);
        const WCHAR *f = d->name; for (const WCHAR *q = f; *q; q++) if (*q == '\\') f = q + 1; int no = 0; for (int k = 0; k < (int)(sizeof SKIP / sizeof *SKIP); k++) no |= eq(SKIP[k], f);
        if (no && origins) { put(L"跳过有指纹的包 ", d->name); continue; }
        unsigned x = hash(d->name); while (dtab[x] >= 0) x = (x + 1) % N; dtab[x] = dn++;
    }
    pk = h; wsprintfW(m, L"data.chs：%d 个文件按段换", dn); put(m, 0);
}
static DF *dfind(LPCWSTR p) {
    WCHAR t[600]; if (!p || !dn) return 0; DWORD e = GetLastError(); DWORD n = GetFullPathNameW(p, 600, t, 0); SetLastError(e); if (!n || n >= 600) return 0;
    WCHAR *q = t; if (q[0] == '\\' && q[1] == '\\' && q[2] == '?' && q[3] == '\\') q += 4; for (int i = 0; i < rlen; i++) if (low(q[i]) != low(root[i])) return 0;
    if (q[rlen] != '\\') return 0; unsigned x = hash(q + rlen + 1); while (dtab[x] >= 0) { if (eq(df[dtab[x]].name, q + rlen + 1)) return df[dtab[x]].bad ? 0 : df + dtab[x]; x = (x + 1) % N; } return 0;
}
static int ofind(HANDLE h) { for (int i = 0, k = nop; i < MO && k > 0; i++) if (op[i].d) { if (op[i].h == h) return i; k--; } return -1; }
static OPN *track(HANDLE h) { if (!nop) return 0; AcquireSRWLockShared(&lk); int i = ofind(h); ReleaseSRWLockShared(&lk); return i < 0 ? 0 : op + i; }
static BOOL adopt(HANDLE h, DF *d) {   // 核对原文件，登记
    static BYTE b[4096]; static SRWLOCK bl = SRWLOCK_INIT; LARGE_INTEGER z; int ok; AcquireSRWLockExclusive(&bl); DWORD n = d->osz < 4096 ? (DWORD)d->osz : 4096; ok = (oGFX ? oGFX : GetFileSizeEx)(h, &z) && (u64)z.QuadPart == d->osz && rdat(h, 0, b, n) && crc(b, n) == d->crc; ReleaseSRWLockExclusive(&bl);
    if (!ok) { d->bad = 1; put(L"原文件跟做补丁时的不一样（游戏版本不同，或者不是英文原版），没换成中文 ", d->name); return 0; }
    AcquireSRWLockExclusive(&lk); int i = 0; while (i < MO && op[i].d) i++; if (i < MO) { op[i].h = h; op[i].pos = 0; op[i].d = d; nop++; } ReleaseSRWLockExclusive(&lk);
    if (i == MO) { put(L"同时打开的文件太多 ", d->name); return 0; } if (!d->said) { d->said = 1; put(L"中文 ", d->name); } return 1;
}
static BOOL vread(HANDLE h, DF *d, u64 at, BYTE *b, DWORD n) {
    DWORD lo = 0, hi = d->n; while (hi - lo > 1) { DWORD m = (lo + hi) / 2; if (d->g[m].at <= at) lo = m; else hi = m; }
    while (n) { u64 e = lo + 1 < d->n ? d->g[lo + 1].at : d->nsz, s = d->g[lo].src; DWORD k = e - at < n ? (DWORD)(e - at) : n; if (!rdat(s & BLOB ? pk : h, (s & ~BLOB) + (at - d->g[lo].at), b, k)) return 0; b += k; at += k; n -= k; lo++; } return 1;
}
static BOOL WINAPI hRDF(HANDLE h, void *b, DWORD n, DWORD *r, OVERLAPPED *o) {
    OPN *p = track(h); if (!p) return oRDF(h, b, n, r, o); u64 at = o ? (u64)o->OffsetHigh << 32 | o->Offset : p->pos; DF *d = p->d; if (r) *r = 0;
    if (at >= d->nsz) { if (!o) return 1; o->Internal = 0xC0000011; o->InternalHigh = 0; if (o->hEvent) SetEvent((HANDLE)((ULONG_PTR)o->hEvent & ~(ULONG_PTR)1)); SetLastError(ERROR_HANDLE_EOF); return 0; }
    if (n > d->nsz - at) n = (DWORD)(d->nsz - at); if (!vread(h, d, at, b, n)) { put(L"读不出来 ", d->name); return 0; }
    p->pos = at + n; if (r) *r = n; if (o) { o->Internal = 0; o->InternalHigh = n; if (o->hEvent) SetEvent((HANDLE)((ULONG_PTR)o->hEvent & ~(ULONG_PTR)1)); } return 1;
}
static BOOL seek(OPN *p, long long v, DWORD m, u64 *out) { long long a = m == FILE_BEGIN ? v : m == FILE_CURRENT ? (long long)p->pos + v : (long long)p->d->nsz + v; if (a < 0) { SetLastError(ERROR_NEGATIVE_SEEK); return 0; } p->pos = a; *out = a; return 1; }
static DWORD WINAPI hSFP(HANDLE h, LONG l, LONG *hi, DWORD m) {
    OPN *p = track(h); if (!p) return oSFP(h, l, hi, m); u64 a; if (!seek(p, hi ? (long long)((u64)(DWORD)*hi << 32 | (DWORD)l) : l, m, &a)) return INVALID_SET_FILE_POINTER; if (hi) *hi = (LONG)(a >> 32); SetLastError(0); return (DWORD)a;
}
static BOOL WINAPI hSFX(HANDLE h, LARGE_INTEGER l, LARGE_INTEGER *r, DWORD m) { OPN *p = track(h); if (!p) return oSFX(h, l, r, m); u64 a; if (!seek(p, l.QuadPart, m, &a)) return 0; if (r) r->QuadPart = a; return 1; }
static DWORD WINAPI hGFS(HANDLE h, DWORD *hi) { OPN *p = track(h); if (!p) return oGFS(h, hi); if (hi) *hi = (DWORD)(p->d->nsz >> 32); SetLastError(0); return (DWORD)p->d->nsz; }
static BOOL WINAPI hGFX(HANDLE h, LARGE_INTEGER *z) { OPN *p = track(h); if (!p) return oGFX(h, z); z->QuadPart = p->d->nsz; return 1; }
static BOOL WINAPI hGIH(HANDLE h, BY_HANDLE_FILE_INFORMATION *i) { BOOL r = oGIH(h, i); OPN *p; if (r && (p = track(h))) { i->nFileSizeLow = (DWORD)p->d->nsz; i->nFileSizeHigh = (DWORD)(p->d->nsz >> 32); } return r; }
static BOOL WINAPI hCLH(HANDLE h) { if (nop) { AcquireSRWLockExclusive(&lk); int i = ofind(h); if (i >= 0) { op[i].d = 0; op[i].h = 0; nop--; } ReleaseSRWLockExclusive(&lk); } return oCLH(h); }
static HANDLE WINAPI hCFW(LPCWSTR p, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD c, DWORD f, HANDLE t) {
    WCHAR o[700]; const WCHAR *q = p;
    if (c == OPEN_EXISTING && !(a & (GENERIC_WRITE | GENERIC_ALL | FILE_WRITE_DATA | FILE_APPEND_DATA | DELETE))) q = redir(p, o);
    DF *d = q == p && c == OPEN_EXISTING && (a & (GENERIC_READ | FILE_READ_DATA)) && !(a & (GENERIC_WRITE | GENERIC_ALL | FILE_WRITE_DATA | FILE_APPEND_DATA | DELETE)) ? dfind(p) : 0;
    if (d) {   // 我们按偏移同步读，去掉异步和不缓存（不缓存要求对齐）
        HANDLE h = oCFW(p, a, s, sa, c, f & ~(FILE_FLAG_OVERLAPPED | FILE_FLAG_NO_BUFFERING), t); if (h == INVALID_HANDLE_VALUE) return h; DWORD e = GetLastError(); if (adopt(h, d)) { SetLastError(e); return h; } (oCLH ? oCLH : CloseHandle)(h);
    }
    HANDLE h = oCFW(q, a, s, sa, c, f, t); if (h == INVALID_HANDLE_VALUE && q != p) { put(L"打不开，改读原文件 ", q); h = oCFW(p, a, s, sa, c, f, t); } return h;
}
static HANDLE WINAPI hCFA(LPCSTR p, DWORD a, DWORD s, LPSECURITY_ATTRIBUTES sa, DWORD c, DWORD f, HANDLE t) {
    WCHAR w[600]; if (!p || !MultiByteToWideChar(AreFileApisANSI() ? CP_ACP : CP_OEMCP, 0, p, -1, w, 600)) { SetLastError(ERROR_INVALID_PARAMETER); return INVALID_HANDLE_VALUE; } return hCFW(w, a, s, sa, c, f, t);
}
static DWORD WINAPI hGAW(LPCWSTR p) { WCHAR o[700]; return oGAW(redir(p, o)); }
static BOOL WINAPI hGAX(LPCWSTR p, GET_FILEEX_INFO_LEVELS l, void *d) { WCHAR o[700]; const WCHAR *q = redir(p, o); BOOL r = oGAX(q, l, d); DF *x; if (r && q == p && l == GetFileExInfoStandard && (x = dfind(p))) { WIN32_FILE_ATTRIBUTE_DATA *w = d; w->nFileSizeLow = (DWORD)x->nsz; w->nFileSizeHigh = (DWORD)(x->nsz >> 32); } return r; }
static void fixsz(LPCWSTR p, WIN32_FIND_DATAW *d) { DF *x = dfind(p); if (x) { d->nFileSizeLow = (DWORD)x->nsz; d->nFileSizeHigh = (DWORD)(x->nsz >> 32); } }
static HANDLE WINAPI hFFW(LPCWSTR p, LPWIN32_FIND_DATAW d) { WCHAR o[700]; const WCHAR *q = redir(p, o); HANDLE h = oFFW(q, d); if (h != INVALID_HANDLE_VALUE && q == p) fixsz(p, d); return h; }
static HANDLE WINAPI hFFX(LPCWSTR p, FINDEX_INFO_LEVELS l, void *d, FINDEX_SEARCH_OPS s, void *r, DWORD f) { WCHAR o[700]; const WCHAR *q = redir(p, o); HANDLE h = oFFX(q, l, d, s, r, f); if (h != INVALID_HANDLE_VALUE && q == p) fixsz(p, d); return h; }
#ifdef _WIN64
// 64 位：改每个已加载模块的导入表（这时主程序和运行库的导入都已填好）
static void *hook(const char *n, void *to) {
    void *f = (void *)GetProcAddress(GetModuleHandleW(L"kernel32.dll"), n), *g = (void *)GetProcAddress(GetModuleHandleW(L"kernelbase.dll"), n); int k = 0; if (!f) return 0;
    const WCHAR *M[] = {0, L"msvcr100.dll", L"msvcp100.dll"};
    for (int i = 0; i < 3; i++) {
        BYTE *m = (BYTE *)GetModuleHandleW(M[i]); if (!m) continue; IMAGE_NT_HEADERS *h = (IMAGE_NT_HEADERS *)(m + ((IMAGE_DOS_HEADER *)m)->e_lfanew); DWORD v = h->OptionalHeader.DataDirectory[1].VirtualAddress; if (!v) continue;
        for (IMAGE_IMPORT_DESCRIPTOR *d = (void *)(m + v); d->Name; d++) for (void **t = (void **)(m + d->FirstThunk); *t; t++) if (*t == f || (g && *t == g)) { DWORD o; if (VirtualProtect(t, 8, PAGE_READWRITE, &o)) { *t = to; VirtualProtect(t, 8, o, &o); k++; } }
    }
    WCHAR b[80]; wsprintfW(b, L"%S 接管 %d 处", n, k); put(b, 0); return f;
}
#else
static BYTE *tramp;
static void *hook(const char *n, void *to) {   // 系统函数开头改成跳到我们这里；开头 5 字节搬到跳板。别的程序（Steam 界面）先钩过的（E9）也接得上
    BYTE *f = (BYTE *)GetProcAddress(GetModuleHandleW(L"kernelbase.dll"), n); DWORD o; if (!f) return 0; BYTE *t = tramp;
    static const BYTE H[5] = {0x8b, 0xff, 0x55, 0x8b, 0xec};
    if (f[0] == 0xe9) { t[0] = 0xe9; *(int *)(t + 1) = (int)(f + 5 + *(int *)(f + 1) - (t + 5)); }
    else {   // 开头是 mov edi,edi / push ebp / mov ebp,esp（5 字节）或 push 小数 / push 大数（7 字节）才敢动
        int k = 5; for (int i = 0; i < 5; i++) if (f[i] != H[i]) k = 0; if (!k && f[0] == 0x6a && f[2] == 0x68) k = 7; if (!k) { WCHAR b[80]; wsprintfW(b, L"%S 开头不认识", n); put(b, 0); return 0; }
        for (int i = 0; i < k; i++) t[i] = f[i]; t[k] = 0xe9; *(int *)(t + k + 1) = (int)(f + k - (t + k + 5));
    }
    tramp += 16; if (!VirtualProtect(f, 5, PAGE_EXECUTE_READWRITE, &o)) return 0;
    *(int *)(f + 1) = (int)((BYTE *)to - (f + 5)); f[0] = 0xe9; VirtualProtect(f, 5, o, &o); FlushInstructionCache(GetCurrentProcess(), f, 5); return t;
}
static int resy(void) {   // 疯人院设置里的画面高度；读不到就用桌面的
    typedef HRESULT(WINAPI *SGF)(HWND, int, HANDLE, DWORD, LPWSTR); WCHAR p[MAX_PATH + 100]; int y = 0; HMODULE m = GetModuleHandleW(L"shell32.dll"); SGF f = m ? (SGF)GetProcAddress(m, "SHGetFolderPathW") : 0;
    if (f && f(0, 5, 0, 0, p) == 0) {
        lstrcatW(p, L"\\Square Enix\\Batman Arkham Asylum GOTY\\BmGame\\Config\\UserEngine.ini"); HANDLE h = CreateFileW(p, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, 0, OPEN_EXISTING, 0, 0);
        if (h != INVALID_HANDLE_VALUE) { static WCHAR b[8192]; DWORD n = 0; ReadFile(h, b, sizeof b - 2, &n, 0); CloseHandle(h); n /= 2; b[n] = 0; for (DWORD i = 0; i + 6 < n; i++) if (b[i] == 'R' && b[i+1] == 'e' && b[i+2] == 's' && b[i+3] == 'Y' && b[i+4] == '=') { for (i += 5; b[i] >= '0' && b[i] <= '9'; i++) y = y * 10 + b[i] - '0'; break; } }
    }
    if (y < 300) { DEVMODEW d; for (int i = 0; i < (int)sizeof d; i++) ((char *)&d)[i] = 0; d.dmSize = sizeof d; if (EnumDisplaySettingsW(0, ENUM_CURRENT_SETTINGS, &d)) y = d.dmPelsHeight; }
    return y;
}
static void asylum(void) {
    static const int H[4][2] = {{720, 18}, {1080, 27}, {1440, 36}, {2160, 54}}; static const DWORD AT[3] = {0x9457ed, 0x945891, 0x95614e}; int y = resy(), k = 0; WCHAR b[MAX_PATH + 64]; DWORD o;
    for (int i = 1; i < 4; i++) { int a = y - H[i][0], c = y - H[k][0]; if ((a < 0 ? -a : a) < (c < 0 ? -c : c)) k = i; }
    static const WCHAR r[] = L"BmGame\\CookedPC\\CommonGame_LOC_INT.upk"; int s = slot(r), j = 0; wsprintfW(altp, L"_font\\%d\\CommonGame_LOC_INT.upk", H[k][1]); lstrcpyW(b, root); lstrcatW(b, L"\\CHS\\"); lstrcatW(b, altp);
    while (j < dn && !eq(df[j].name, altp)) j++;
    if (j < dn) { df[j].name = r; unsigned h = hash(r); while (dtab[h] >= 0) h = (h + 1) % N; dtab[h] = j; }   // 瘦身包里有这一档：改名成游戏要读的那个
    else if (GetFileAttributesW(b) == INVALID_FILE_ATTRIBUTES) { put(L"没有字幕字体 ", b); return; }
    else { if (!tab[s]) { tab[s] = pool + used; lstrcpyW(tab[s], r); used += lstrlenW(r) + 1; count++; } alt[s] = altp; }
    int step = (H[k][1] * 5 + 2) / 4, ok = 0; BYTE *m = (BYTE *)GetModuleHandleW(0);   // 指令 lea r,[r*8+0x12]：宽 800 以上行距 = 8 + 这个数
    DWORD img = ((IMAGE_NT_HEADERS *)(m + ((IMAGE_DOS_HEADER *)m)->e_lfanew))->OptionalHeader.SizeOfImage;
    for (int i = 0; i < 3; i++) { BYTE *p = m + AT[i]; if (AT[i] + 7 < img && p[0] == 0x8d && p[1] == (i == 2 ? 0x0c : 0x04) && p[2] == (i == 2 ? 0xcd : 0xc5) && *(int *)(p + 3) == 0x12 && VirtualProtect(p + 3, 4, PAGE_EXECUTE_READWRITE, &o)) { *(int *)(p + 3) = step - 8; VirtualProtect(p + 3, 4, o, &o); ok++; } }
    wsprintfW(b, L"疯人院字幕：画面高 %d，字高 %d，行距 %d，改了 %d / 3 处", y, H[k][1], step, ok); put(b, 0);
}
#endif
static void init(HMODULE me) {
    WCHAR d[MAX_PATH + 16], x[MAX_PATH], b[MAX_PATH + 64]; int n = GetModuleFileNameW(me, d, MAX_PATH);
    for (int k = 0;; k++) {   // 从 dll 往上找带 CHS 的那一层
        while (n && d[n] != '\\') n--; d[n] = 0; if (!n || k > 4) return;
        lstrcpyW(d + n, L"\\CHS"); if (GetFileAttributesW(d) != INVALID_FILE_ATTRIBUTES) break; d[n] = 0;
    }
    d[n] = 0; lstrcpyW(root, d); rlen = n; lstrcatW(d, L"\\CHS");
    n = GetModuleFileNameW(0, x, MAX_PATH); while (n && x[n - 1] != '\\') n--;
    lstrcpyW(b, d); lstrcatW(b, L"\\log_"); lstrcatW(b, x + n); lstrcatW(b, L".txt"); lg = CreateFileW(b, GENERIC_WRITE, FILE_SHARE_READ, 0, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, 0);
    origins = eq(x + n, L"BatmanOrigins.exe"); walk(d, rlen + 4, rlen + 4); d[rlen + 4] = 0; loadpk(d);   /* walk 会往 d 后面接东西，用完截回来 */ 
#ifndef _WIN64
    if (eq(x + n, L"ShippingPC-BmGame.exe")) asylum();
#endif
    wsprintfW(b, L"%d 个中文文件，游戏目录 ", count); put(b, root); if (!count && !dn) return;
#ifndef _WIN64
    tramp = VirtualAlloc(0, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE); if (!tramp) return;
#endif
    // 先填好跳板再改开头：hook() 里跳板先写完；加载 DLL 时别的线程还没开始跑
    oGAW = (GAW)hook("GetFileAttributesW", hGAW); oGAX = (GAX)hook("GetFileAttributesExW", hGAX); oFFW = (FFW)hook("FindFirstFileW", hFFW); oFFX = (FFX)hook("FindFirstFileExW", hFFX);
    if (dn) {   // 先接管读取，再接管打开：打开以后才会有登记的句柄
        oRDF = (RDF)hook("ReadFile", hRDF); oSFP = (SFP)hook("SetFilePointer", hSFP); oSFX = (SFX)hook("SetFilePointerEx", hSFX); oGFS = (GFS)hook("GetFileSize", hGFS); oGFX = (GFX)hook("GetFileSizeEx", hGFX); oGIH = (GIH)hook("GetFileInformationByHandle", hGIH); oCLH = (CLH)hook("CloseHandle", hCLH);
        if (!(oRDF && oSFP && oSFX && oGFS && oGFX && oGIH && oCLH)) { dn = 0; put(L"读取函数没接管全，按段换停用", 0); }
    }
    oCFW = (CFW)hook("CreateFileW", hCFW);
    if (oCFW) hook("CreateFileA", hCFA); put(oCFW && oGAW && oGAX && oFFW && oFFX ? L"钩子都装上了" : L"有钩子没装上", 0);
}
__declspec(dllexport) HRESULT WINAPI DirectInput8Create(HINSTANCE i, DWORD v, const void *r, void **o, void *u) {
    static DI8 f; if (!f) { WCHAR p[MAX_PATH]; int n = GetSystemDirectoryW(p, MAX_PATH - 16); lstrcpyW(p + n, L"\\dinput8.dll"); HMODULE m = LoadLibraryW(p); if (m) f = (DI8)GetProcAddress(m, "DirectInput8Create"); if (!f) return E_FAIL; }
    return f(i, v, r, o, u);
}
BOOL WINAPI DllMain(HINSTANCE h, DWORD r, LPVOID p) { if (r == DLL_PROCESS_ATTACH) { DisableThreadLibraryCalls(h); init(h); } return TRUE; }

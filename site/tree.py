"""新布局的左栏（三棵树：作品、人物、资料，上面有切换按钮）和右栏（本页目录）。build.py 的 page() 调用，数据都从 build 里拿。
页面里只写自己那棵树；另外两棵存成 tree-*.js，点切换按钮才载入，nav.js 把这一页提到的标出来（看正文里有哪些链接）"""
import json, re
from collections import OrderedDict
import build as b
from people import ROOT
li = lambda cur, u, t, cls="": f'<li{cls}>' + (f'<span class="on">{t}</span>' if u == cur else b.link(cur, u, t)) + "</li>"
def branch(name, items, op): return f'<li><details{" open" if op else ""}><summary>{name}</summary><ul>{"".join(items)}</ul></details></li>' if items else ""
def game(cur, g, full=False):
    b.use(g); D, o = b.dlcs(), [li(cur, f"{g}/index.html", "作品首页" if full else b.GN[g], "" if full else ' class="root"')]
    for t, X, _ in b.sections():
        L, hit = [], False
        for x in X:
            d = x.u[len(g) + 1:-len("/index.html")] if x.u.endswith("/index.html") else ""; near = d and cur.startswith(f"{g}/{d}/"); hit |= x.u == cur or bool(near)
            if d in D: K = [c for c in D[d] if b.url(c["file"]) != x.u and not c.get("hide")]; L.append(branch(x.t, [li(cur, x.u, "总览")] + [li(cur, b.url(c["file"]), b.short(c["title"])) for c in K], near) if K else li(cur, x.u, x.t))
            else: L.append(li(cur, x.u, x.t))
        o.append(branch(t, L, hit))
    return o if full else o + [branch("其他作品", [li(cur, f"{x}/index.html", b.GN[x]) for x in b.READY if x != g], False)]
def groups():
    if "grp" not in b._c:
        b._c["grp"] = D = OrderedDict((l.split(" = ")[0], l.split(" = ")[1].split()) for l in (ROOT / "shared/people/groups.txt").read_text("utf8").splitlines() if l and l[0] != "#")
        A = [x for v in D.values() for x in v]; assert sorted(A) == sorted(b.N), ("人物分组漏了或重了", set(A) ^ set(b.N))
    return b._c["grp"]
def people(cur):
    k = cur.split("/")[1].removesuffix(".html"); kid = [f"people/{k}/{g}.html" for g in b.READY if f"people/{k}/{g}.html" in b.JOBS]
    sub = lambda x: "" if x != k or not kid else "<ul>" + "".join(li(cur, u, f'《{b.GN[u.split("/")[2][:-5]]}》的台词') for u in kid) + "</ul>"
    D = groups(); one = lambda x: li(cur, f"people/{x}.html", b.N[x]["zh"]).removesuffix("</li>") + sub(x) + "</li>"; page_ = lambda x: li(cur, f"people/{x}.html", b.GROUPPAGE[x][0])
    minor = b.GROUPPAGE["minor"][1]; o = [li(cur, "people/index.html", "全部人物", ' class="root"')]
    for t, L in D.items():  # 左栏只列页：合成一页的人不逐个列，那是右边页内目录的事
        x = next((x for x, (_, G, _) in b.GROUPPAGE.items() if t in G), None)
        if x == "minor":
            if t == minor[0]: O = [k for g in minor for k in D[g] if f"people/{k}.html" in b.JOBS]; o.append(branch(t, [li(cur, "people/minor.html", "次要人物合集")] + [one(k) for k in O], cur == "people/minor.html" or k in O))
        elif x: o += [page_(x)] if t == b.GROUPPAGE[x][1][0] else []
        else: o.append(branch(t, [one(k) for k in L if f"people/{k}.html" in b.JOBS], k in L))
    return o
def library(cur):
    li_ = lambda u, t: li(cur, u, t); g = lambda k, L=(): [li_(f"library/{k}.html", "全部" + b.LIB[k][0])]; one = lambda k: li_(f"library/{k}.html", b.LIB[k][0]); on = lambda k: cur.startswith(f"library/{k}")
    return [li(cur, "library/index.html", "全部资料", ' class="root"'), branch("地点", g("places") + [li_(f"{x}/places.html", b.GN[x]) for x in b.READY] + [li_("library/places/general.html", "通用地点")], on("places")), branch("组织", g("organizations", []) + [li_(f"{x}/organizations.html", b.GN[x]) for x in b.READY if b.orgof(x)], on("organizations")),
            branch("武器装备", g("gear", []) + [li_(f"{x}/gear.html", b.GN[x]) for x in b.READY if b.gearof(x)], on("gear")),
            branch("招式与升级", g("moves", []) + [li_(f"{x}/moves.html", b.GN[x]) for x in b.READY if b.moveof(x)], on("moves")),
            branch("战衣与皮肤", g("skins", []) + [li_(f"{x}/skins.html", b.GN[x]) for x in b.READY if b.skinof(x)], on("skins")), one("riddles"), one("cases"),  # 只有一页的不展开
            branch("挑战", g("challenges", []) + [li_(f"{x}/challenges/index.html", b.GN[x]) for x in ("asylum", "city")] + [li_("knight/challenges/index.html", b.GN["knight"]), li_("origins/challenges/index.html", b.GN["origins"]), li_("shadow/challenges/index.html", b.GN["shadow"])], on("challenges")),
            one("defeats"),
            branch("录音", g("tapes", []) + [li_(f"{x}/tapes.html", b.GN[x]) for x in b.READY if f"{x}/tapes.html" in b.JOBS], on("tapes")), one("stories"), one("glossary"), li_("library/contexts.html", "分场合的译法")]
KIND = (("games", "作品"), ("people", "人物"), ("library", "资料"))
def nav(cur):
    k = cur.split("/")[0]; k = "library" if cur == "credits.html" else k if k in ("people", "library") else "games"; L = library(cur) if k == "library" else people(cur) if k == "people" else game(cur, cur.split("/")[0])
    sw = "".join(f'<button type="button" data-k="{x}" aria-pressed="{"true" if x == k else "false"}">{t}</button>' for x, t in KIND)
    return f'<aside class="nav" data-k="{k}"><details open class="all"><summary>目录</summary><div class="sw" role="group" aria-label="按什么找">{sw}</div><div data-t="{k}"><ul>{"".join(L)}</ul></div></details></aside>'
def files():
    """三棵完整的树，地址从网站根目录算"""
    T = dict(people=people("people/.html"), library=library(""), games=[branch(b.GN[g], game("", g, True), False) for g in b.READY])
    T["people"] = [re.sub(r'href="([^"]+)"', lambda m: 'href="people/' + m[1] + '"', x) for x in T["people"]]
    for k, L in T.items(): b.save(f"tree-{k}.js", f"(window.TREE=window.TREE||{{}}).{k}=" + json.dumps("<ul>" + "".join(L) + "</ul>", ensure_ascii=False) + ";\n")
VOID = {"br", "hr", "img", "input", "meta", "link", "wbr"}
def fold(body):
    """每个小标题连同下面的内容包成可折叠的一节：到下一个同级或更高的标题、上一层结束、翻页栏或脚本为止"""
    out, at, stack, secs = [], 0, [], []  # stack 开着的标签；secs = [(标题级别, 所在层数)…]
    def close(keep):
        while secs and not keep(secs[-1]): secs.pop(); out.append("</div></details>")
    for m in re.finditer(r"<script\b.*?</script>|<(/?)([a-z][a-z0-9]*)\b[^>]*>", body, flags=re.S):
        out.append(body[at:m.start()]); at = m.end(); d = len(stack); t = m[2]
        if t is None or m[0].startswith('<div class="pn"'):
            close(lambda s: s[1] < d)
            if t: stack.append(t)
        elif m[1]:
            assert stack and stack[-1] == t, ("标签没配对", m[0], stack[-3:]); close(lambda s: s[1] < d); stack.pop()
            if t in ("h2", "h3"): out.append(m[0] + '</summary><div class="in">'); secs.append((t, d - 1)); continue
        elif t in ("h2", "h3"): close(lambda s: s[1] < d or s[0] < t); stack.append(t); out.append(f'<details class="sec"{"" if "data-shut" in m[0] else " open"}><summary>')
        elif t not in VOID: stack.append(t)
        out.append(m[0])
    out.append(body[at:]); close(lambda s: False); assert not stack, stack; return "".join(out)
def toc(body):
    """正文里的小标题 → 右栏；没有锚点的补上"""
    L, n = [], 0
    def one(m):
        nonlocal n
        tag, at, x = m[1], m[2], m[3]; a = re.search(r'\bid="([^"]+)"', at)
        if not a: n += 1; at += f' id="h{n}"'
        t = re.sub(r"<[^>]+>", "", re.sub(r'<span class="en">.*?</span>', "", x)).strip(); L.append((tag, a[1] if a else f"h{n}", re.sub(r"(里的例句)?（[\d,]+( 句)?）$", "", t))); return f"<{tag}{at}>{x}</{tag}>"
    body = re.sub(r"<(h[23])([^>]*)>(.*?)</\1>", one, body, flags=re.S)
    body = fold(body)
    return body, "" if not L else '<aside class="toc"><details open class="all"><summary>本页目录</summary><button type="button" class="all-fold" hidden>全部收起</button><ul><li class="h2"><a href="#top">开头</a></li>' + "".join(f'<li class="{g}"><a href="#{a}">{t}</a></li>' for g, a, t in L) + "</ul></details></aside>"

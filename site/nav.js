// 左栏跟着人走，不跟着页面走：点了链接，只要目标在当前这棵树里，就还用这棵树，展开的、滚到哪都不变；
// 目标不在这棵树里、从搜索或网址直接进来，才用那一页自己的树；点切换按钮和最上面的导航才换树；后退、刷新照离开时的样子
// 左栏：切换三棵树，标出这一页提到的；右栏：标出读到哪一段；窄屏先收起
(() => {
  const nav = document.querySelector(".nav"), box = nav.querySelector(".all"), toc = document.querySelector(".toc .all"), main = document.querySelector("main");
  const root = document.currentScript.src.replace(/nav\.js.*$/, ""), own = nav.dataset.k, wide = () => innerWidth >= 832;
  const middle = el => { if (el && wide()) box.scrollTop += el.getBoundingClientRect().top - box.getBoundingClientRect().top - box.clientHeight / 3; };
  if (toc && innerWidth < 1120) toc.open = false;
  if (!wide()) box.open = false;
  addEventListener("resize", () => { if (wide()) box.open = true; });

  const load = k => window.TREE?.[k] ? Promise.resolve() : new Promise((ok, no) => {
    const s = document.createElement("script"); s.src = `${root}tree-${k}.js`; s.onload = ok; s.onerror = no; document.head.append(s);
  });
  // 完整的树：正文里有链接指过去的，就是跟这一页有关的
  const build = (k, quiet) => {
    const d = document.createElement("div"); d.dataset.t = k; d.innerHTML = window.TREE[k];
    const said = new Set([...main.querySelectorAll("a[href]")].filter(a => !a.closest(".crumb,.pn")).map(a => a.href.split("#")[0]));
    const seen = new Set();
    d.querySelectorAll("a[href]").forEach(a => {
      a.href = root + a.getAttribute("href");
      if (a.href === location.href.split("#")[0]) { a.className = "on"; for (let p = a.closest("details"); p; p = p.parentElement.closest("details")) p.open = true; }
      else if (!quiet && k !== own && said.has(a.href) && !a.closest(".root")) { a.className = "hit"; seen.add(a.href); }
    });
    d.querySelectorAll("details").forEach(x => {
      const n = new Set([...x.querySelectorAll("a.hit")].map(a => a.href)).size; if (!n) return;
      x.querySelector("summary").insertAdjacentHTML("beforeend", `<b>${n}</b>`);
      if (seen.size <= 40 || !x.parentElement.closest("details")) x.open = true;
    });
    if (!quiet && k !== own) d.insertAdjacentHTML("afterbegin", `<p class="tip">${seen.size ? `带圆点的跟这一页有关，共 ${seen.size} 个` : "没有跟这一页有关的"}</p>`);
    return d;
  };
  const top = document.querySelector("header.top nav"), tops = { games: "index.html", people: "people/index.html", library: "library/index.html" };
  const show = async (k, quiet) => {
    let d = box.querySelector(`[data-t="${k}"]`);
    if (!d) {
      try { await load(k); } catch { return; }
      d = box.querySelector(`[data-t="${k}"]`) || build(k, quiet); box.append(d);
    }
    box.querySelectorAll("[data-t]").forEach(x => x.hidden = x !== d);
    box.querySelectorAll(".sw button").forEach(x => x.setAttribute("aria-pressed", x.dataset.k === k));
    top?.querySelectorAll("a").forEach(a => a.classList.toggle("on", a.href === root + tops[k]));
    now = k; if (!quiet) { box.scrollTop = 0; middle(d.querySelector(".on")); } return d;
  };
  box.querySelector(".sw").addEventListener("click", e => { const k = e.target.dataset.k; if (k) show(k).then(keep); });

  // 记住现在是哪棵树、展开了哪些、滚到哪
  let now = own;
  const here = location.href.split("#")[0], path = x => { const p = []; for (; x && box.contains(x) && x !== box; x = x.parentElement.closest("details")) p.unshift(x.querySelector("summary").firstChild.textContent); return p.join("/"); };
  const tree = () => box.querySelector(`[data-t="${now}"]`), look = () => ({ k: now, top: box.scrollTop, open: [...tree().querySelectorAll("details[open]")].map(path) });
  const keep = () => { try { history.replaceState({ ...history.state, tree: look() }, ""); } catch {} };
  const put = (d, st) => {
    d.querySelectorAll("details").forEach(x => { if (st.open.includes(path(x))) x.open = true; });
    box.scrollTop = st.top; const on = d.querySelector(".on"); if (!on) return;
    const a = on.getBoundingClientRect(), b = box.getBoundingClientRect(); if (a.top < b.top + 40 || a.bottom > b.bottom - 10) middle(on);  // 高亮的那一项看不见才滚
  };
  document.addEventListener("click", e => {
    const a = e.target.closest("a[href]"); if (!a || a.href.split("#")[0] === here || a.closest("header.top")) return;
    try { sessionStorage.setItem("tree", JSON.stringify({ to: a.href.split("#")[0], ...look() })); } catch {}
  }, true);
  addEventListener("pagehide", keep);
  (async () => {
    let st = history.state?.tree;
    if (!st) try { const x = JSON.parse(sessionStorage.getItem("tree")); if (x?.to === here) st = x; sessionStorage.removeItem("tree"); } catch {}
    if (!st) return middle(nav.querySelector(".on"));
    if (st.k === own) return put(tree(), st);
    box.style.visibility = "hidden";
    try {
      await load(st.k); const d = document.createElement("div"); d.innerHTML = window.TREE[st.k];
      if (history.state?.tree || [...d.querySelectorAll("a[href]")].some(a => root + a.getAttribute("href") === here)) put(await show(st.k, true), st); else middle(nav.querySelector(".on"));
    } catch { middle(nav.querySelector(".on")); }
    box.style.visibility = "";
  })();

  // 正文的小节可以折叠；跳进收起来的小节时先展开；筛选时全展开
  const secs = [...main.querySelectorAll("details.sec")], openTo = id => { for (let p = document.getElementById(id)?.closest("details"); p; p = p.parentElement.closest("details")) p.open = true; };
  const jump = () => { const id = decodeURIComponent(location.hash.slice(1)), t = id ? document.getElementById(id) : null; if (t?.closest("details:not([open])")) { openTo(id); t.scrollIntoView(); } };
  addEventListener("hashchange", jump); jump();
  main.querySelector("input.find")?.addEventListener("input", () => secs.forEach(x => x.open = true));
  if (!toc) return;
  toc.addEventListener("click", e => { const a = e.target.closest("a"); if (a) openTo(decodeURIComponent(a.hash.slice(1))); });
  const all = toc.querySelector(".all-fold");
  if (secs.length > 1) {
    all.hidden = false; const name = () => all.textContent = secs.some(x => x.open) ? "全部收起" : "全部展开";
    all.addEventListener("click", () => { const o = !secs.some(x => x.open); secs.forEach(x => x.open = o); });
    secs.forEach(x => x.addEventListener("toggle", name));
  }
  const L = [...toc.querySelectorAll("a")], T = L.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1))));
  let last, wait;
  const go = () => {
    let i = 0;
    T.forEach((t, k) => { if (k && t.getClientRects().length && t.getBoundingClientRect().top < 110) i = k; });
    if (i && innerHeight + scrollY >= document.documentElement.scrollHeight - 4) i = T.length - 1;
    if (i === last) return;
    L[last]?.classList.remove("on"); L[last = i].classList.add("on");
    if (innerWidth >= 1120) toc.scrollTop += L[i].getBoundingClientRect().top - toc.getBoundingClientRect().top - toc.clientHeight / 2;
  };
  addEventListener("scroll", () => { wait ||= setTimeout(() => { wait = 0; go(); }, 60); }, { passive: true });
  go();
})();
// 点图原地放大，再点一下（或按 Esc）关掉
document.addEventListener("click", e => {
  const z = document.getElementById("zoom");
  if (z) return z.remove();
  const m = e.target.closest(".grab img, .film img");
  if (!m) return;
  const d = document.createElement("div"), i = new Image(), t = document.createElement("p");
  d.id = "zoom"; i.src = m.src; i.alt = m.alt; t.textContent = m.alt || m.closest("figure")?.querySelector("figcaption")?.firstChild?.textContent || "";
  d.append(i, t); document.body.append(d);
});
addEventListener("keydown", e => { if (e.key === "Escape") document.getElementById("zoom")?.remove(); });

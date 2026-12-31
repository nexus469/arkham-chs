const $=i=>document.getElementById(i),P=new URLSearchParams(location.search),W=window.WORDS;$("q").value=P.get("q")||"";$("gm").value=P.get("g")||"";
let D=[],NG=0,wait=0;const GAMES=W.games;
const opt=(el,L,v)=>{while(el.length>1)el.remove(1);L.forEach(([a,b])=>el.add(new Option(b,a)));el.value=v;if(el.value!==v)el.value=""};
function load(){const L=GAMES.filter(g=>(!$("gm").value||g[0]===$("gm").value)&&!(window.DATA||{})[g[0]]);if(!L.length)return start();$("st").textContent="正在载入……";wait=L.length;L.forEach(g=>{const s=document.createElement("script");s.src="search-"+g[0]+".js";s.onload=()=>{--wait||start()};document.head.append(s)})}
function start(){D=GAMES.filter(g=>!$("gm").value||g[0]===$("gm").value).map(g=>{const d=window.DATA[g[0]];d.name=g[1];d.low=d.low||d.rows.map(r=>(r[5]+"\n"+r[6]).toLowerCase().replace(/’/g,"'"));return d});
 const n={},c=[];D.forEach(d=>{d.cats.forEach(x=>c.includes(x)||c.push(x));d.rows.forEach(r=>r[4]&&(n[r[4]]=(n[r[4]]||0)+1))});
 opt($("cat"),c.map(x=>[x,x]),$("cat").value||P.get("cat")||"");opt($("who"),Object.keys(n).sort((a,b)=>n[b]-n[a]).map(w=>[w,w+"（"+n[w]+"）"]),$("who").value||P.get("who")||"");go()}
let t;$("q").oninput=()=>{clearTimeout(t);t=setTimeout(()=>wait||go(),150)};$("gm").onchange=load;$("cat").onchange=$("who").onchange=()=>wait||go();$("f").onsubmit=e=>{e.preventDefault();wait||go()};
function mark(el,s,q){const l=s.toLowerCase().replace(/’/g,"'");let i=0,k;if(q)while((k=l.indexOf(q,i))>=0){el.append(s.slice(i,k));const m=document.createElement("mark");m.textContent=s.slice(k,k+q.length);el.append(m);i=k+q.length}el.append(s.slice(i))}
function go(){const raw=$("q").value.trim(),q=raw.toLowerCase().replace(/’/g,"'"),c=$("cat").value,w=$("who").value,R=$("res"),M=$("tm");R.textContent="";M.textContent="";
 const u=new URLSearchParams();if(raw)u.set("q",raw);if(c)u.set("cat",c);if(w)u.set("who",w);if($("gm").value)u.set("g",$("gm").value);try{history.replaceState(null,"","?"+u)}catch(e){}
 if(!q&&!w){$("st").textContent="可搜索"+D.map(d=>"《"+d.name+"》").join("")+"，共 "+D.reduce((a,d)=>a+d.rows.length,0).toLocaleString()+" 条。";return}
 if(q){const o=[...new Set(W.old.filter(x=>x[0].toLowerCase()===q&&x[1]!==raw).map(x=>x[1]))];if(o.length){const p=document.createElement("p");p.append("“"+raw+"”为旧译名，现译作：");o.forEach(z=>{const a=document.createElement("a");a.href="?q="+encodeURIComponent(z);a.textContent=z;p.append(a," ")});M.append(p)}
  const T=W.terms.filter(t=>t[0].toLowerCase()===q||t[1].toLowerCase()===q);if(T.length){const p=document.createElement("p");p.append("相关页面：");T.forEach(t=>{const a=document.createElement("a");a.href=t[2];a.textContent=t[0]+" "+t[1];p.append(a,"　")});M.append(p)}}
 // 先后：整句相同 → 以它开头 → 含有它，同档里短的在前，整句相同的每作只出一次；各作轮流出，免得前 200 条全是一作。只选了说话人时照原来的先后
 const H=[];let n=0;for(const d0 of D){const A=[];for(let i=0;i<d0.rows.length;i++){const r=d0.rows[i];if(c!==""&&d0.cats[r[3]]!==c||w&&r[4]!==w||q&&!d0.low[i].includes(q))continue;n++;const l=d0.low[i],b=l.indexOf("\n");A.push([!q?0:l.slice(0,b)===q||l.slice(b+1)===q?0:l.startsWith(q)||l.startsWith(q,b+1)?1:2,q?Math.min(r[5].length,400):0,i,d0,r])}
  A.sort((x,y)=>x[0]-y[0]||x[1]-y[1]||x[2]-y[2]);const k={},one=new Set();A.forEach(x=>{if(q&&!x[0]){const y=x[4][5]+"\n"+x[4][6].toLowerCase();if(one.has(y))return;one.add(y)}x[2]=k[x[0]]=(k[x[0]]||0)+1;H.push(x)})}
 if(q)H.sort((x,y)=>x[0]-y[0]||x[2]-y[2]);
 const F=document.createDocumentFragment();for(const [,,,d0,r] of H.slice(0,200)){const d=document.createElement("div");d.className="rid";const z=document.createElement("div");mark(z,cut(r[5],q),q);const e=document.createElement("span");e.className="en";mark(e,cut(r[6],q),q);const s=document.createElement("span");s.className="note";if(r[4])s.append(r[4]+"，");const a=document.createElement("a"),p=d0.pages[r[0]];a.href=p[0]+(r[2]?"#"+r[2].replace(/[^\p{L}\p{N}_-]/gu,"-"):r[1]==="="?"#q="+encodeURIComponent(r[5].slice(0,30)):r[1]?"#"+r[1]:"");a.textContent=d0.name+" · "+p[1];s.append(a);d.append(z,e,s);F.append(d)}
 R.append(F);$("st").textContent=!n&&M.firstChild?"":n?"找到 "+n.toLocaleString()+" 条"+(n>200?"，仅显示前 200 条，请使用更长的关键词或选择类别以缩小范围":""):"未找到结果。请更换关键词，或使用英文搜索。"}
function cut(s,q){if(s.length<260)return s;const k=Math.max(0,s.toLowerCase().indexOf(q)-80);return(k?"……":"")+s.slice(k,k+240)+"……"}
load();

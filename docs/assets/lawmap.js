// The law map on map.html: 마인드맵, 관계망 and 목록 over data/map.json and data/laws/<법령ID>.json.
// Needs common.js.
(function(){
const NORM = {definition:"정의", duty:"의무", prohibition:"금지", permission:"허용", power:"권한", procedure:"절차", penalty:"벌칙", other:"기타"};
const DOCKINDS = ["법률","시행령","시행규칙"];
const ID = 0, NAME = 1, SHORT = 2, TYPE = 3, PARENT = 4, FIELD = 5, DEPT = 6, COUNT = 7;
const canvas = $("#mapcanvas"), detail = $("#mapdetail");
const LIMIT = 40, SIDE = 12, RING = 80;

let M, byId = new Map(), family = new Map(), out = new Map(), into = new Map(), faults = new Map();
const cache = new Map();
const S = {group:"field", key:"", doc:"", art:0, view:"mind", kind:"", open:new Set(), more:new Map(), sel:"", turn:0};

/* ---------- names and lookups ---------- */
const artName = n => n ? `제${Math.floor(n/100)}조${n%100 ? "의"+n%100 : ""}` : "";
const artNum = s => { const x = /^제(\d+)조(?:의(\d+))?/.exec(s || ""); return x ? +x[1]*100 + +(x[2]||0) : 0; };
const short = n => n[SHORT] || n[NAME];
const act = n => M.nodes[n[PARENT]];
const url = (n, a) => "https://www.law.go.kr/" + encodeURIComponent("법령") + "/" + encodeURIComponent(n[NAME].replace(/\s+/g,"")) + (a ? "/" + encodeURIComponent(artName(a)) : "");
const groupKeys = n => S.group === "field" ? [String(act(n)[FIELD])] : (n[DEPT].length ? n[DEPT] : ["소관 부처 없음"]);
const groupName = k => S.group === "field" ? M.fields[k-1] : k;
const cut = (s, n) => s.length > n ? s.slice(0, n-1) + "…" : s;
const faultsOf = (n, a) => (faults.get(n[NAME]) || []).filter(r => !a || r._art === a);
const faultCount = n => faultsOf(n).length;
const plural = (xs, n) => xs.reduce((s, x) => s + n(x), 0);

function groups(){
  const g = new Map();
  M.nodes.forEach(n => { if (n[TYPE] === "법률") groupKeys(n).forEach(k => g.has(k) ? g.get(k).push(n) : g.set(k, [n])); });
  const list = [...g].map(([k, laws]) => ({k, laws: laws.sort((a,b) => short(a).localeCompare(short(b), "ko"))}));
  return list.sort((a,b) => S.group === "field" ? a.k - b.k : b.laws.length - a.laws.length);
}
async function bundle(n){
  const id = act(n)[ID];
  if (!cache.has(id)) cache.set(id, fetch(`data/laws/${id}.json`).then(r => { if (!r.ok) throw Error(r.status); return r.json(); })
    .catch(e => { cache.delete(id); throw e; }));
  return cache.get(id);
}

/* ---------- mind map ---------- */
// A node: {id, label, tag, count, bad, kids: () => [nodes], pick: () => void}
const lawNode = n => ({id:"d"+n[ID], label:short(n), title:n[NAME], bad:faultCount(n), go:true, pick:() => go({doc:n[ID]})});

function docTree(n, docs){
  const d = docs.find(x => x.id === n[ID]);
  const names = new Map(docs.map(x => [x.id, new Map(x.arts.map(a => [a[0], a[1]]))]));
  const label = (id, a) => `${artName(a)} ${names.get(id)?.get(a) || ""}`.trim();
  const ext = new Map(), links = new Map();
  const add = (m, k, v) => m.has(k) ? m.get(k).push(v) : m.set(k, [v]);
  d.ext.forEach(e => add(ext, e[0], e));
  const ups = decreeLinks(n, docs);
  ups.forEach(u => add(links, u.here, u));
  const article = a => ({
    id:"a"+a[0], label:`${artName(a[0])} ${a[2] ? "삭제" : a[1]}`, off:a[2], bad:faultsOf(n, a[0]).length, pick:() => pickArt(a[0]),
    n:(links.get(a[0])||[]).length + (ext.get(a[0])||[]).length,
    kids:() => [
      ...(links.get(a[0])||[]).map(u => ({id:`a${a[0]}-${u.doc[ID]}-${u.there}`, tag:u.doc[TYPE], label:label(u.doc[ID], u.there), go:true, pick:() => go({doc:u.doc[ID], art:u.there})})),
      ...(ext.get(a[0])||[]).map(e => { const t = byId.get(e[1]);
        return {id:`a${a[0]}-${e[1]}-${e[2]}`, tag:"인용", label:`${t ? short(t) : e[1]} ${artName(e[2])}`, title:`「${t ? t[NAME] : e[1]}」 ${artName(e[2])}`, go:!!t, off:!t, pick:() => t && go({doc:t[ID], art:e[2]})}; })
    ]});
  const root = {id:"root", label:short(n), title:n[NAME], list:[], pick:() => pickDoc()};
  const stack = [{lv:0, node:root}];
  d.ch.forEach(([t, lv, at], i) => {
    while (stack[stack.length-1].lv >= lv) stack.pop();
    const end = i+1 < d.ch.length ? d.ch[i+1][2] : d.arts.length;
    const node = {id:"c"+i, label:t, list:d.arts.slice(at, end).map(article)};
    stack[stack.length-1].node.list.push(node); stack.push({lv, node});
  });
  root.list.unshift(...d.arts.slice(0, d.ch.length ? d.ch[0][2] : d.arts.length).map(article));
  const seal = x => { if (x.list) { const l = x.list; l.forEach(seal); x.kids = () => l; x.n = l.length; } };
  seal(root);
  // where the selected article sits, so that opening it opens its chapter
  const find = (x, id, path) => x.id === id ? path : (x.list||[]).reduce((r, y) => r || find(y, id, [...path, x.id]), null);
  return {root, path:id => find(root, id, [])};
}

// Links between this document and its act / decrees, from either side.
function decreeLinks(n, docs){
  const res = [], node = id => byId.get(id), acts = docs[0].id;
  const decree = docs.find(x => node(x.id)[TYPE] === "시행령");
  docs.forEach(x => x.up.forEach(([a, to, b]) => {
    const target = to ? decree && decree.id : acts;
    if (x.id === n[ID] && target) res.push({here:a, doc:node(target), there:b});
    else if (target === n[ID]) res.push({here:b, doc:node(x.id), there:a});
  }));
  return res;
}

function mindRoot(docs){
  if (S.doc) return docTree(byId.get(S.doc), docs).root;
  const gs = groups();
  const g = x => ({id:"g"+x.k, label:groupName(x.k), n:x.laws.length, bad:plural(x.laws, faultCount), kids:() => x.laws.map(lawNode), pick:() => pickGroup(x)});
  if (S.key) { const x = gs.find(y => y.k === S.key); return {...g(x), id:"root"}; }
  return {id:"root", label:"대한민국 법률", n:gs.length, kids:() => gs.map(g), pick:() => pickAll()};
}

function drawMind(docs, anchor){
  const H = 34, W = 252, NW = 214, nodes = [], links = [];
  let y = 0;
  const walk = (x, depth, parent) => {
    const open = depth === 0 || S.open.has(x.id);
    const me = {x:12 + depth*W, node:x, depth, parent, open:open && !!x.kids && (x.n !== 0)};
    nodes.push(me);
    let kids = me.open ? x.kids() : [];
    const max = S.more.get(x.id) || LIMIT;
    if (kids.length > max) {
      const rest = kids.length - max;
      // never hide the branch the reader opened
      kids = kids.filter((k, i) => i < max || S.open.has(k.id) || S.sel === k.id);
      kids.push({id:x.id+"+", label:`${fmt(rest)}개 더 보기`, plus:true, pick:() => { S.more.set(x.id, max + 200); drawMind(docs, x.id+"+"); }});
    }
    if (!kids.length) { me.y = y; y += H; }
    else { const c = kids.map(k => walk(k, depth+1, x)); me.y = (c[0].y + c[c.length-1].y)/2; c.forEach(k => links.push([me, k])); }
    return me;
  };
  walk(mindRoot(docs), 0, null);
  const was = anchor && canvas.querySelector(`[data-n="${CSS.escape(anchor)}"]`);
  const before = was ? was.offsetTop - canvas.scrollTop : null;
  const w = Math.max(...nodes.map(n => n.x)) + NW + 24, pad = Math.max(16, (canvas.clientHeight - y)/2);
  const path = ([a, b]) => { const x1 = a.x+NW, y1 = a.y+pad+15, x2 = b.x, y2 = b.y+pad+15, m = (x1+x2)/2; return `M${x1} ${y1}C${m} ${y1} ${m} ${y2} ${x2} ${y2}`; };
  canvas.innerHTML = `<div class="mind" style="width:${w}px;height:${y + pad*2}px">
    <svg width="${w}" height="${y + pad*2}" aria-hidden="true">${links.map(l => `<path d="${path(l)}"${l[1].node.off ? ' class="off"' : ""}/>`).join("")}</svg>
    ${nodes.map((n, i) => { const x = n.node, can = x.kids && x.n;
      return `<button type="button" data-i="${i}" data-n="${esc(x.id)}" class="mn${n.depth ? "" : " root"}${x.off ? " off" : ""}${x.plus ? " plus" : ""}${S.sel === x.id ? " sel" : ""}"
        style="left:${n.x}px;top:${n.y + pad}px;width:${NW}px" ${can && n.depth ? `aria-expanded="${n.open}"` : ""} title="${esc(x.title || x.label)}">
        ${x.tag ? `<i>${x.tag}</i>` : ""}<span>${esc(x.label)}</span>${x.bad ? `<b title="공개한 오류 ${x.bad}건">${fmt(x.bad)}</b>` : ""}${can && n.depth ? `<em>${n.open ? "−" : fmt(x.n)}</em>` : x.go ? "<em>→</em>" : ""}</button>`; }).join("")}
  </div>`;
  canvas.firstElementChild.onclick = e => {
    const b = e.target.closest("button"); if (!b) return;
    const {node:x, parent, depth} = nodes[b.dataset.i];
    if (x.plus || x.go) return x.pick();
    if (depth && x.kids && x.n) {
      const was = S.open.has(x.id);
      parent.kids().forEach(k => S.open.delete(k.id));
      if (!was) S.open.add(x.id);
    }
    S.sel = x.id;
    drawMind(docs, x.id);
    canvas.querySelector(`[data-n="${CSS.escape(x.id)}"]`)?.focus({preventScroll:true});
    x.pick && x.pick();
  };
  const now = anchor && nodes.find(n => n.node.id === anchor);
  if (now) {
    if (before !== null) canvas.scrollTop = now.y + pad - before; else canvas.scrollTop = now.y + pad - canvas.clientHeight/2;
    if (now.open) canvas.scrollLeft = Math.max(canvas.scrollLeft, now.x + W + NW + 24 - canvas.clientWidth);
    else if (before === null) canvas.scrollLeft = Math.max(0, now.x + NW + 24 - canvas.clientWidth);
  } else { const r = nodes[0]; canvas.scrollTop = Math.max(0, r.y + pad - canvas.clientHeight/2); canvas.scrollLeft = 0; }
}

/* ---------- relation graphs ---------- */
// Many nodes on a circle, a curve for every pair that cites each other.
function drawCircle(items, pairs, unit){
  const n = items.length, R = Math.max(205, n*15/(2*Math.PI)), C = R + 148, D = C*2;
  const top = pairs.sort((a,b) => b[2]-a[2]).slice(0, 160), max = top.length ? top[0][2] : 1;
  const at = i => { const t = i/n*2*Math.PI - Math.PI/2; return [C + R*Math.cos(t), C + R*Math.sin(t), t*180/Math.PI]; };
  canvas.innerHTML = `<svg class="ring" width="${D}" height="${D}" viewBox="0 0 ${D} ${D}" role="group" aria-label="인용 관계 그림">
    ${top.map(([a,b,c]) => { const [x1,y1] = at(a), [x2,y2] = at(b);
      return `<path data-a="${a}" data-b="${b}" d="M${x1} ${y1}Q${C} ${C} ${x2} ${y2}" style="stroke-width:${(0.7 + 5*Math.sqrt(c/max)).toFixed(1)}"/>`; }).join("")}
    ${items.map((it, i) => { const [x,y,t] = at(i), left = t > 90;
      return `<g data-i="${i}" tabindex="0" role="button" aria-label="${esc(it.title)}" transform="translate(${x} ${y}) rotate(${left ? t+180 : t})"><title>${esc(it.title)}</title>
        <rect x="${left ? -146 : -6}" y="-9" width="152" height="18"/><circle r="4"/><text x="${left ? -10 : 10}" dy=".35em" text-anchor="${left ? "end" : "start"}">${esc(cut(it.label, 11))}</text></g>`; }).join("")}
  </svg>`;
  const svg = canvas.firstElementChild;
  const heat = i => {
    svg.classList.toggle("hot", i !== null);
    const near = new Set([i]);
    svg.querySelectorAll("path").forEach(p => { const on = p.dataset.a === i || p.dataset.b === i; p.classList.toggle("on", on); if (on) near.add(p.dataset.a).add(p.dataset.b); });
    svg.querySelectorAll("g").forEach(g => g.classList.toggle("on", near.has(g.dataset.i)));
  };
  let kept = null;
  const of = e => e.target.closest("g")?.dataset.i ?? null;
  svg.onmouseover = e => heat(of(e) ?? kept);
  svg.onmouseleave = () => heat(kept);
  svg.addEventListener("focusin", e => heat(of(e)));
  svg.onclick = e => {
    const i = of(e); kept = i; heat(i); if (i === null) return;
    const near = pairs.filter(p => p[0] == i || p[1] == i).slice(0, 12).map(p => [items[p[0] == i ? p[1] : p[0]], p[2]]);
    detail.innerHTML = `<h3>${esc(items[i].title)}</h3><p class="small">${esc(items[i].sub)}</p>
      <button type="button" class="act" id="ringgo">${unit === "법률" ? "이 법률 열기" : "이 묶음 열기"}</button>
      <h4>서로 많이 인용하는 ${unit}</h4>${near.length ? `<ul class="pairs">${near.map(([x,c]) => `<li><span>${esc(x.title)}</span><span>${fmt(c)}회</span></li>`).join("")}</ul>` : `<p class="small">그림 안에서 조문 번호로 주고받은 인용이 없습니다.</p>`}`;
    $("#ringgo").onclick = items[i].open; detail.scrollTop = 0;
  };
  svg.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); svg.onclick(e); } };
  canvas.scrollTop = (D - canvas.clientHeight)/2; canvas.scrollLeft = (D - canvas.clientWidth)/2;
}

function ringAll(){
  const gs = groups(), pos = new Map(gs.map((g, i) => [g.k, i])), sum = new Map();
  M.edges.forEach(([a,b,c]) => {
    const x = M.nodes[a], y = M.nodes[b];
    if (x[TYPE] !== "법률" || y[TYPE] !== "법률") return;
    const i = pos.get(groupKeys(x)[0]), j = pos.get(groupKeys(y)[0]);
    if (i !== j) { const k = Math.min(i,j)+","+Math.max(i,j); sum.set(k, (sum.get(k)||0)+c); }
  });
  drawCircle(gs.map(g => ({label:groupName(g.k), title:groupName(g.k), sub:`법률 ${fmt(g.laws.length)}건, 공개한 오류 ${fmt(plural(g.laws, faultCount))}건`, open:() => go({key:g.k})})),
    [...sum].map(([k,c]) => [...k.split(",").map(Number), c]), S.group === "field" ? "분야" : "부처");
}
function ringGroup(){
  // a large group does not fit on one circle: keep the laws that cite and are cited most inside the group
  const all = groups().find(g => g.k === S.key).laws, inside = new Set(all), weight = new Map(all.map(n => [n, 0]));
  M.edges.forEach(([a,b,c]) => { const x = M.nodes[a], y = M.nodes[b]; if (inside.has(x) && inside.has(y)) { weight.set(x, weight.get(x)+c); weight.set(y, weight.get(y)+c); } });
  const kept = new Set([...all].sort((a,b) => weight.get(b)-weight.get(a)).slice(0, RING)), laws = all.filter(n => kept.has(n));
  const pos = new Map(laws.map((n, i) => [n, i])), sum = new Map();
  M.edges.forEach(([a,b,c]) => { const i = pos.get(M.nodes[a]), j = pos.get(M.nodes[b]);
    if (i !== undefined && j !== undefined) { const k = Math.min(i,j)+","+Math.max(i,j); sum.set(k, (sum.get(k)||0)+c); } });
  drawCircle(laws.map(n => ({label:short(n), title:n[NAME], sub:`${n[DEPT].join(", ")}, 공개한 오류 ${fmt(faultCount(n))}건`, open:() => go({doc:n[ID]})})),
    [...sum].map(([k,c]) => [...k.split(",").map(Number), c]), "법률");
}

// One document in the middle: 분야 and 소관 above, 하위 법령 below, citing laws left, cited laws right.
function drawStar(n, docs){
  const kin = new Set(family.get(act(n)[ID]).map(x => x[ID]));
  const side = m => (m.get(n[ID])||[]).map(([i,c]) => [M.nodes[i], c]).filter(([x]) => !kin.has(x[ID])).sort((a,b) => b[1]-a[1]);
  const L = side(into), R = side(out), maxL = S.more.get("L")||SIDE, maxR = S.more.get("R")||SIDE;
  const W = Math.max(720, canvas.clientWidth - 2), NW = 186, step = 40;
  const nl = Math.min(L.length, maxL) + (L.length > maxL), nr = Math.min(R.length, maxR) + (R.length > maxR);
  const H = Math.max(canvas.clientHeight - 2, Math.max(nl, nr)*step + 90), cx = W/2, cy = H/2;
  const nodes = [], lines = [];
  const place = (list, max, key, left) => {
    const count = Math.min(list.length, max) + (list.length > max), y0 = cy - (count-1)*step/2 + 12;
    const top = list.length ? list[0][1] : 1;
    for (let i = 0; i < count; i++) {
      const y = y0 + i*step, bend = count > 1 ? 34*Math.pow(Math.abs(2*i/(count-1)-1), 2) : 0;
      const x = left ? 10 + bend : W - NW - 10 - bend;
      if (i === max) { nodes.push({x, y, w:NW, cls:"plus", html:`<span>${fmt(list.length-max)}개 더 보기</span>`, pick:() => { S.more.set(key, max+30); drawStar(n, docs); }}); continue; }
      const [m, c] = list[i];
      nodes.push({x, y, w:NW, id:key+m[ID], title:m[NAME], html:`${m[TYPE] === "법률" ? "" : `<i>${m[TYPE]}</i>`}<span>${esc(short(m))}</span><em>${fmt(c)}</em>`, pick:() => pickEdge(n, m, left), dbl:() => go({doc:m[ID]})});
      const x1 = left ? x+NW : cx+88, x2 = left ? cx-88 : x, y1 = left ? y : cy, y2 = left ? cy : y, mid = (x1+x2)/2;
      lines.push(`<path marker-end="url(#ar)" d="M${x1} ${y1}C${mid} ${y1} ${mid} ${y2} ${x2} ${y2}" style="stroke-width:${(1 + 3*Math.sqrt(c/top)).toFixed(1)}"/>`);
    }
  };
  place(L, maxL, "L", true); place(R, maxR, "R", false);
  const fixed = (x, y, w, rel, html, title, pick, cls) => { nodes.push({x:x-w/2, y, w, html, title, pick, cls:"kin "+(cls||"")});
    const e = y < cy ? cy-22 : cy+22, s = y < cy ? y+16 : y-16;
    lines.push(`<path class="kin" d="M${x} ${s}L${cx + (x-cx)*.35} ${e}"/>`); lines.push(`<text x="${cx + (x-cx)*.68}" y="${(s+e)/2}">${rel}</text>`); };
  const f = act(n)[FIELD], dp = n[DEPT][0];
  fixed(cx-59, cy-130, 112, "분야", `<span>${esc(M.fields[f-1])}</span>`, M.fields[f-1], () => { S.group = "field"; go({key:String(f)}); });
  if (dp) fixed(cx+59, cy-130, 112, "소관", `<span>${esc(dp)}</span>`, dp, () => {
    S.group = "dept"; go(groups().some(g => g.k === dp) ? {key:dp} : {}); });
  const others = family.get(act(n)[ID]).filter(x => x !== n);
  others.forEach((x, i) => fixed(cx + (i - (others.length-1)/2)*118, cy+130, 112, x[TYPE] === "법률" ? "모법" : "하위 법령", `<span>${x[TYPE]}</span><em>→</em>`, x[NAME], () => go({doc:x[ID]})));
  nodes.push({x:cx-88, y:cy, w:176, cls:"root", title:n[NAME], html:`<span>${esc(short(n))}</span>`, pick:() => { S.sel = ""; mark(); pickDoc(); }});
  canvas.innerHTML = `<div class="mind star" style="width:${W}px;height:${H}px">
    <svg width="${W}" height="${H}" aria-hidden="true"><defs><marker id="ar" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="9" markerHeight="9" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L8 4L0 8z"/></marker></defs>${lines.join("")}</svg>
    <p class="cap l">이 ${n[TYPE] === "법률" ? "법" : "영·규칙"}을 인용하는 법령 <b>${fmt(L.length)}</b></p><p class="cap r">인용하는 다른 법령 <b>${fmt(R.length)}</b></p>
    ${nodes.map((x, i) => `<button type="button" class="mn ${x.cls||""}" data-i="${i}" data-n="${esc(x.id||"")}" title="${esc(x.title||"")}" style="left:${x.x}px;top:${x.y-15}px;width:${x.w}px">${x.html}</button>`).join("")}</div>`;
  const mark = () => canvas.querySelectorAll(".mn").forEach(b => b.classList.toggle("sel", !!S.sel && b.dataset.n === S.sel));
  const box = canvas.firstElementChild, hit = e => nodes[e.target.closest("button")?.dataset.i];
  box.onclick = e => { const x = hit(e); if (!x) return; if (x.id) { S.sel = x.id; mark(); } x.pick(); };
  box.ondblclick = e => hit(e)?.dbl?.();
  canvas.scrollTop = (H - canvas.clientHeight)/2; canvas.scrollLeft = (W - canvas.clientWidth)/2;
}

/* ---------- tables ---------- */
const normText = c => c ? c.map((v, i) => [v, NORM[M.kinds[i]]]).filter(x => x[0]).sort((a,b) => b[0]-a[0]).map(([v, k]) => `${k} ${v}`).join(", ") : "";

function drawDocs(){
  const list = M.nodes.filter(n => (!S.kind || n[TYPE] === S.kind) && (!S.key || groupKeys(n).includes(S.key)))
    .sort((a,b) => a[NAME].localeCompare(b[NAME], "ko"));
  const max = S.more.get("T")||100;
  canvas.innerHTML = `<table class="maplist"><thead><tr><th>법령</th><th>구분</th><th>소관</th><th class="n">조문</th><th class="n">오류</th></tr></thead><tbody>
    ${list.slice(0, max).map(n => `<tr><td><button type="button" data-id="${n[ID]}">${esc(n[NAME])}</button></td><td>${n[TYPE]}</td><td>${esc(n[DEPT].join(", "))}</td><td class="n">${fmt(n[COUNT])}</td><td class="n${faultCount(n) ? " c" : ""}">${n[TYPE] === "법률" ? fmt(faultCount(n)) : "-"}</td></tr>`).join("")}
    </tbody></table>${list.length > max ? `<button type="button" class="more" id="mapmore">${fmt(list.length-max)}건 더 보기</button>` : ""}`;
  canvas.onclick = e => { const b = e.target.closest("[data-id]"); if (b) go({doc:b.dataset.id}); };
  if ($("#mapmore")) $("#mapmore").onclick = () => { const t = canvas.scrollTop; S.more.set("T", max+300); drawDocs(); canvas.scrollTop = t; };
  canvas.scrollTop = canvas.scrollLeft = 0;
}
function drawArts(n, docs){
  const d = docs.find(x => x.id === n[ID]), links = new Map();
  decreeLinks(n, docs).forEach(u => { const k = u.here; if (!links.has(k)) links.set(k, new Map()); const m = links.get(k); m.set(u.doc[TYPE], (m.get(u.doc[TYPE])||0)+1); });
  let c = 0, html = "";
  d.arts.forEach((a, i) => {
    while (c < d.ch.length && d.ch[c][2] <= i) html += `<tr class="ch l${d.ch[c][1]}"><th colspan="4" scope="rowgroup">${esc(d.ch[c++][0])}</th></tr>`;
    const f = faultsOf(n, a[0]).length;
    html += `<tr data-art="${a[0]}"${S.art === a[0] ? ' class="sel"' : ""}><td><button type="button">${artName(a[0])} ${esc(a[2] ? "삭제" : a[1])}</button></td><td>${normText(a[3])}</td><td>${[...(links.get(a[0])||[])].map(([k,v]) => `${k} ${v}`).join(", ")}</td><td class="n${f ? " c" : ""}">${f || ""}</td></tr>`;
  });
  canvas.innerHTML = `<table class="maplist"><thead><tr><th>조문</th><th>담긴 규칙</th><th>${n[TYPE] === "법률" ? "이어지는 하위 조문" : "이어지는 조문"}</th><th class="n">오류</th></tr></thead><tbody>${html}</tbody></table>`;
  canvas.onclick = e => { const r = e.target.closest("[data-art]"); if (!r) return;
    canvas.querySelectorAll("tr.sel").forEach(x => x.classList.remove("sel")); r.classList.add("sel"); pickArt(+r.dataset.art); };
  canvas.scrollLeft = 0; canvas.scrollTop = 0;
  const s = canvas.querySelector("tr.sel"); if (s) canvas.scrollTop = s.offsetTop - 80;
}

/* ---------- detail panel ---------- */
const faultList = fs => fs.length ? `<ul class="faults">${fs.slice(0, 6).map(r => `<li><a href="explore.html#${esc(r.id)}"><span class="g ${r.grade}">${GRADE[r.grade]}</span> ${esc(r.citing_art)} ${KIND[r.kind] || FAMILY[r.family]}</a>${r.note ? `<p>${esc(cut(r.note, 90))}</p>` : ""}</li>`).join("")}</ul>` : "";
const bars = c => { const max = Math.max(...c, 1), sum = c.reduce((a,b) => a+b, 0);
  return `<dl class="bars">${c.map((v, i) => [v, i]).filter(x => x[0]).sort((a,b) => b[0]-a[0]).map(([v, i]) => `<dt>${NORM[M.kinds[i]]}</dt><dd><span style="width:${(v/max*100).toFixed(1)}%"></span><b>${fmt(v)}</b></dd>`).join("")}</dl>`; };
const jump = (n, a, text) => `<button type="button" class="ln" data-doc="${n[ID]}" data-art="${a||0}">${text}</button>`;
detail.addEventListener("click", e => { const b = e.target.closest("[data-doc]"); if (b) go({doc:b.dataset.doc, art:+b.dataset.art}); });

function pickAll(){
  const c = k => fmt(M.nodes.filter(n => n[TYPE] === k).length);
  detail.innerHTML = `<h3>대한민국 법률</h3>
    <p>${S.view === "graph" ? "선은 조문 번호를 적어 서로 인용한 관계이고, 굵을수록 많이 인용합니다. 이름을 누르면 그 묶음의 관계만 보여 줍니다." : S.view === "list" ? "위에서 법률, 시행령, 시행규칙을 골라 볼 수 있습니다. 이름을 누르면 조문이 열립니다." : `${S.group === "field" ? "분야" : "소관 부처"}를 누르면 법률이 펼쳐지고, 법률을 누르면 장, 조문, 시행령 조문까지 이어집니다.`}</p>
    <dl class="facts"><dt>법률</dt><dd>${c("법률")}건</dd><dt>시행령</dt><dd>${c("시행령")}건</dd><dt>시행규칙</dt><dd>${c("시행규칙")}건</dd></dl>
    <p class="small">빨간 숫자는 공개한 오류(확실·개연)의 수입니다. 오류 목록은 법률만 다룹니다.</p>`;
}
function pickGroup(g){
  detail.innerHTML = `<h3>${esc(groupName(g.k))}</h3><dl class="facts"><dt>법률</dt><dd>${fmt(g.laws.length)}건</dd><dt>오류</dt><dd>${fmt(plural(g.laws, faultCount))}건</dd></dl>
    ${S.key && S.view === "graph" ? `<p>${g.laws.length > RING ? `서로 인용이 많은 법률 ${RING}건만 그렸습니다. ` : ""}이름을 누르면 그 법률이 주고받는 인용이 표시됩니다.</p>` : ""}
    ${S.key ? "" : `<button type="button" class="act" id="ggo">이 묶음만 보기</button>`}
    <h4>오류가 많은 법률</h4><ul class="pairs">${[...g.laws].sort((a,b) => faultCount(b)-faultCount(a)).slice(0, 8).filter(faultCount).map(n => `<li>${jump(n, 0, esc(short(n)))}<span>${fmt(faultCount(n))}건</span></li>`).join("") || "<li>없습니다.</li>"}</ul>`;
  if ($("#ggo")) $("#ggo").onclick = () => go({key:g.k});
  detail.scrollTop = 0;
}
async function pickDoc(){
  const n = byId.get(S.doc), turn = S.turn, docs = await bundle(n), d = docs.find(x => x.id === n[ID]);
  if (turn !== S.turn) return;
  S.art = 0; sync();
  const sum = M.kinds.map((_, i) => d.arts.reduce((s, a) => s + (a[3] ? a[3][i] : 0), 0)), f = faultsOf(n);
  detail.innerHTML = `<h3>${esc(n[NAME])}</h3>
    <dl class="facts"><dt>구분</dt><dd>${n[TYPE]}</dd><dt>소관</dt><dd>${esc(n[DEPT].join(", ") || "-")}</dd><dt>시행일</dt><dd>${date(d.date)}</dd><dt>조문</dt><dd>${fmt(n[COUNT])}개</dd></dl>
    <p><a href="${url(n)}" target="_blank" rel="noopener">국가법령정보센터 원문</a></p>
    <h4>담긴 규칙</h4>${d.read ? bars(sum) : `<p class="small">규칙의 종류를 아직 분류하지 않은 ${n[TYPE]}입니다.</p>`}
    <h4>공개한 오류</h4>${n[TYPE] !== "법률" ? `<p class="small">${n[TYPE]} 안의 오류는 아직 공개 목록에 없습니다.</p>` : f.length ? `<p>${fmt(f.length)}건 <a class="act" href="explore.html?only=${encodeURIComponent(n[NAME])}">목록에서 모두 보기</a></p>${faultList(f)}` : `<p class="small">공개한 오류가 없습니다. 오류가 없다는 증명은 아닙니다.</p>`}`;
  detail.scrollTop = 0;
}
async function pickArt(a){
  const n = byId.get(S.doc), turn = S.turn, docs = await bundle(n), d = docs.find(x => x.id === n[ID]), art = d.arts.find(x => x[0] === a);
  if (turn !== S.turn) return;
  if (!art) return pickDoc();
  S.art = a; sync();
  const title = (id, x) => { const t = docs.find(y => y.id === id)?.arts.find(y => y[0] === x); return `${artName(x)}${t && t[1] ? ` <small>${esc(t[1])}</small>` : ""}`; };
  const block = (h, items) => items.length ? `<h4>${h}</h4><ul class="pairs">${items.map(x => `<li>${x}</li>`).join("")}</ul>` : "";
  const links = decreeLinks(n, docs).filter(u => u.here === a);
  detail.innerHTML = `<p class="small">${esc(short(n))}</p><h3>${artName(a)} ${esc(art[2] ? "삭제" : art[1])}</h3>
    <p><a href="${url(n, a)}" target="_blank" rel="noopener">국가법령정보센터 원문</a></p>
    ${art[3] ? `<h4>담긴 규칙</h4>${bars(art[3])}` : ""}
    ${faultsOf(n, a).length ? `<h4>공개한 오류</h4>${faultList(faultsOf(n, a))}` : ""}
    ${DOCKINDS.map(k => block(`이어지는 ${k} 조문`, links.filter(u => u.doc[TYPE] === k).map(u => jump(u.doc, u.there, title(u.doc[ID], u.there))))).join("")}
    ${block("같은 법령 안에서 가리키는 조문", d.in.filter(x => x[0] === a).map(x => jump(n, x[1], title(n[ID], x[1]))))}
    ${block("이 조문을 가리키는 조문", d.in.filter(x => x[1] === a).map(x => jump(n, x[0], title(n[ID], x[0]))))}
    ${block("인용하는 다른 법령", d.ext.filter(x => x[0] === a).map(x => { const t = byId.get(x[1]); return t ? jump(t, x[2], `${esc(short(t))} ${artName(x[2])}`) : `<span>${esc(x[1])} ${artName(x[2])}</span>`; }))}`;
  detail.scrollTop = 0;
}
async function pickEdge(n, m, incoming){
  const turn = S.turn, from = incoming ? m : n, to = incoming ? n : m;
  detail.innerHTML = `<h3>${esc(m[NAME])}</h3><p class="small">불러오고 있습니다.</p>`;
  const docs = await bundle(from).catch(() => null);
  if (turn !== S.turn) return;
  if (!docs) { detail.innerHTML = `<h3>${esc(m[NAME])}</h3><p class="small">인용 목록을 불러오지 못했습니다. 다시 눌러 주세요.</p>`; return; }
  const list = docs.find(x => x.id === from[ID]).ext.filter(x => x[1] === to[ID]);
  detail.innerHTML = `<h3>${esc(m[NAME])}</h3><p>${jump(m, 0, "이 법령 열기")}</p>
    <h4>${incoming ? "이 법령이 인용하는 조문" : "인용한 조문"}</h4>
    <ul class="pairs">${list.map(x => `<li><span>${jump(from, x[0], `${esc(cut(short(from), 14))} ${artName(x[0])}`)} → ${jump(to, x[2], `${esc(cut(short(to), 14))} ${artName(x[2])}`)}</span></li>`).join("")}</ul>`;
  detail.scrollTop = 0;
}

/* ---------- navigation ---------- */
function sync(push){
  const p = new URLSearchParams(location.search);
  p.delete("name"); p.delete("at");
  const set = (k, v) => v ? p.set(k, v) : p.delete(k);
  set("law", S.doc); set("art", S.doc && S.art ? String(S.art) : ""); set("view", S.view === "mind" ? "" : S.view);
  set("by", S.group === "field" ? "" : S.group); set("in", S.doc ? "" : S.key); set("type", S.kind);
  const q = p.toString(), next = location.pathname + (q ? "?"+q : "") + (push ? "" : location.hash);
  if (next !== location.pathname + location.search + location.hash) history[push ? "pushState" : "replaceState"](null, "", next);
}
function readMapURL(){
  const p = new URLSearchParams(location.search);
  S.doc = byId.has(p.get("law")) ? p.get("law") : ""; S.art = S.doc ? +p.get("art") || 0 : 0;
  // links from explore.html name the law and the article in words
  const named = p.get("name") && M.nodes.find(n => n[NAME] === p.get("name"));
  if (named) { S.doc = named[ID]; S.art = artNum(p.get("at")); }
  S.view = ["graph","list"].includes(p.get("view")) ? p.get("view") : "mind";
  S.group = p.get("by") === "dept" ? "dept" : "field"; S.kind = DOCKINDS.includes(p.get("type")) ? p.get("type") : "";
  S.key = groups().some(g => g.k === p.get("in")) ? p.get("in") : "";
}
// go({}) = everything, go({key}) = one 분야 / 부처, go({doc, art}) = one document
function go({key = "", doc = "", art = 0}){
  S.key = key; S.doc = doc; S.art = art; S.sel = ""; S.open.clear(); S.more.clear();
  sync(true); draw();
}
function header(){
  const n = S.doc && byId.get(S.doc), crumbs = [`<button type="button" data-c="all">전체</button>`];
  if (n) { const k = groupKeys(act(n))[0]; crumbs.push(`<button type="button" data-c="g" data-k="${esc(k)}">${esc(groupName(k))}</button>`, `<b>${esc(act(n)[NAME])}</b>`); }
  else if (S.key) crumbs.push(`<b>${esc(groupName(S.key))}</b>`);
  $("#mapcrumb").innerHTML = crumbs.join('<span aria-hidden="true">›</span>');
  $("#mapcrumb").onclick = e => { const b = e.target.closest("button"); if (b) go(b.dataset.c === "g" ? {key:b.dataset.k} : {}); };
  $("#mapdocs").innerHTML = n ? family.get(act(n)[ID]).map(x => `<button type="button" class="tog" data-id="${x[ID]}" aria-pressed="${x === n}">${x[TYPE]}</button>`).join("") : "";
  $("#mapdocs").onclick = e => { const b = e.target.closest("button"); if (b) go({doc:b.dataset.id}); };
  document.querySelectorAll("#mapview .tog").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === S.view));
  document.querySelectorAll("#mapgroup .tog").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === S.group));
  document.querySelectorAll("#mapkind .tog").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === S.kind));
  $("#mapgroup").hidden = $("#mapkind").hidden = !!n;
}
async function draw(){
  const turn = ++S.turn, n = S.doc && byId.get(S.doc);
  header(); canvas.onclick = null;
  if (!n) {
    if (S.view === "mind") drawMind(); else if (S.view === "list") drawDocs(); else S.key ? ringGroup() : ringAll();
    return S.key ? pickGroup(groups().find(g => g.k === S.key)) : pickAll();
  }
  let docs;
  try { docs = await bundle(n); } catch { if (turn === S.turn) { canvas.innerHTML = `<p class="empty">법령 자료를 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.</p>`; detail.innerHTML = ""; } return; }
  if (turn !== S.turn) return;
  const art = S.art;
  if (S.view === "graph") drawStar(n, docs);
  else if (S.view === "list") drawArts(n, docs);
  else {
    const path = art && docTree(n, docs).path("a"+art);
    if (path) { path.forEach(x => S.open.add(x)); S.open.add("a"+art); S.sel = "a"+art; }
    drawMind(docs, path ? "a"+art : null);
  }
  art ? pickArt(art) : pickDoc();
}

/* ---------- search ---------- */
const box = $("#mapq"), pop = $("#mapres");
let hits = [], cur = -1;
const flat = s => s.toLowerCase().replace(/[\sㆍ·]/g, "");
function suggest(){
  const q = flat(box.value), kind = S.doc ? "" : S.kind; cur = -1;
  hits = q ? M.nodes.map(n => { const a = flat(n[NAME]), b = flat(n[SHORT]);
      const s = a === q || b === q ? 0 : a.startsWith(q) || b.startsWith(q) ? 1 : a.includes(q) || (b && b.includes(q)) ? 2 : 9; return [s, a.length, n]; })
    .filter(x => x[0] < 9 && (!kind || x[2][TYPE] === kind)).sort((a,b) => a[0]-b[0] || a[1]-b[1]).slice(0, 12).map(x => x[2]) : [];
  pop.innerHTML = hits.map((n, i) => `<li role="option" id="mr${i}" data-i="${i}" aria-selected="false"><span>${esc(n[NAME])}</span><small>${n[TYPE]}</small></li>`).join("") || (q ? `<li class="none">맞는 ${kind || "법령"}이 없습니다.</li>` : "");
  pop.hidden = !q; box.setAttribute("aria-expanded", !!q); box.removeAttribute("aria-activedescendant");
}
const close = () => { pop.hidden = true; box.setAttribute("aria-expanded", false); };
const choose = i => { if (!hits[i]) return; box.value = ""; close(); go({doc:hits[i][ID]}); };
box.addEventListener("input", suggest);
box.addEventListener("focus", () => box.value && suggest());
box.addEventListener("blur", close);
box.addEventListener("keydown", e => {
  if (e.isComposing) return;            // Enter that only finishes a Hangul syllable
  if (e.key === "Escape") return close();
  if (e.key === "Enter") { e.preventDefault(); return choose(Math.max(cur, 0)); }
  if (e.key !== "ArrowDown" && e.key !== "ArrowUp" || !hits.length) return;
  e.preventDefault(); cur = (cur + (e.key === "ArrowDown" ? 1 : hits.length - (cur < 0 ? 0 : 1))) % hits.length;
  pop.querySelectorAll("li").forEach((l, i) => l.setAttribute("aria-selected", i === cur));
  box.setAttribute("aria-activedescendant", "mr"+cur); $("#mr"+cur).scrollIntoView({block:"nearest"});
});
pop.addEventListener("mousedown", e => { e.preventDefault(); const l = e.target.closest("[data-i]"); if (l) choose(+l.dataset.i); });

const toggles = (id, f) => $(id).addEventListener("click", e => { const b = e.target.closest(".tog"); if (b) f(b.dataset.v); });
toggles("#mapview", v => { S.view = v; S.sel = ""; S.more.clear(); sync(true); draw(); });
toggles("#mapgroup", v => { S.group = v; go({}); });
toggles("#mapkind", v => { S.kind = v; if (box.value) { suggest(); box.focus(); } S.view = "list"; S.more.clear(); sync(true); draw(); });
window.addEventListener("popstate", () => { if (!M) return; const was = JSON.stringify([S.doc, S.art, S.view, S.group, S.kind, S.key]); readMapURL();
  if (was !== JSON.stringify([S.doc, S.art, S.view, S.group, S.kind, S.key])) { S.sel = ""; S.open.clear(); S.more.clear(); draw(); } });
let wide = innerWidth;
window.addEventListener("resize", () => { if (M && S.doc && S.view === "graph" && innerWidth !== wide) { wide = innerWidth; draw(); } });

Promise.all([fetch("data/map.json").then(r => r.json()), fetch("data/errors.json").then(r => r.json())]).then(([m, rows]) => {
  M = m;
  const push = (map, k, v) => map.has(k) ? map.get(k).push(v) : map.set(k, [v]);
  M.nodes.forEach(n => { byId.set(n[ID], n); push(family, act(n)[ID], n); });
  M.edges.forEach(([a,b,c]) => { push(out, M.nodes[a][ID], [b,c]); push(into, M.nodes[b][ID], [a,c]); });
  rows.forEach(r => { if (r.grade === "candidate") return;
    r._art = artNum(r.citing_art); push(faults, r.citing, r); });
  readMapURL(); draw();
}).catch(() => { canvas.innerHTML = `<p class="empty">법령 지도를 불러오지 못했습니다. 페이지를 새로 고쳐 주세요.</p>`; });
})();

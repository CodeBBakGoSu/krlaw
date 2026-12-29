const VERDICT = {
  broken:"깨진 인용", stale_saved:"옛 번호, 간주 규정으로 유지", stale_inert:"무해한 옛 인용",
  renamed_deemed:"바뀐 법 이름, 간주 규정 있음", renamed_no_deeming:"바뀐 법 이름, 간주 규정 없음",
  repealed:"폐지된 법", typo_or_variant:"법 이름 오타", grammar:"문법", wrong_word:"잘못 쓴 단어",
  spacing:"띄어쓰기", typo:"오타", wrong_paragraph:"엉뚱한 항", wrong_target:"엉뚱한 대상",
  deleted_target:"삭제된 대상", missing_target:"없는 대상", scope_mismatch:"범위 불일치",
  missing_substitution:"바꿔 읽기 누락", omitted_reference:"인용 누락"
};
const ORDER_GRADE = ["certain","probable","candidate"];
const ORDER_FAMILY = ["reference","outdated","wording","logic","numbering"];
const ORDER_BASIS = ["proved","mechanical","reading"];
const PAGE = 40;
const GH = "https://github.com/CodeBBakGoSu/krlaw";


// by: "law" lists laws, "fault" lists faults; law: one law is open; shape: one Lean formula
const state = {q:"", law:"", by:"law", sort:"count", kind:"", shape:"", grade:new Set(["certain","probable"]), family:new Set(), basis:new Set(), shown:PAGE};
let rows = [], filtered = [], lean = null, allLaws = new Set();

function makeToggles(id, order, labels, name){
  const g = $(id);
  order.forEach(k => {
    const b = document.createElement("button");
    b.className = "tog"; b.type = "button"; b.dataset.k = k;
    b.setAttribute("aria-pressed", state[name].has(k));
    b.textContent = labels[k];
    b.onclick = () => { const set = state[name]; set.has(k) ? set.delete(k) : set.add(k); b.setAttribute("aria-pressed", set.has(k)); state.shown = PAGE; apply(); };
    g.appendChild(b);
  });
}
function syncToggles(){
  [["#fg-grade",state.grade],["#fg-family",state.family],["#fg-basis",state.basis]].forEach(([id,set]) =>
    document.querySelectorAll(id+" .tog").forEach(b => b.setAttribute("aria-pressed", set.has(b.dataset.k))));
}

function matches(r, terms){
  if (state.law && r.citing !== state.law) return false;
  if (state.kind && kindOf(r) !== state.kind) return false;
  if (state.shape && lean?.faults[r.id]?.shape !== state.shape) return false;
  if (state.grade.size && !state.grade.has(r.grade)) return false;
  if (state.family.size && !state.family.has(r.family)) return false;
  if (state.basis.size && !state.basis.has(r.basis)) return false;
  return terms.every(t => r._hay.includes(t));
}

function apply(push){
  const terms = state.q.toLowerCase().split(/\s+/).filter(Boolean);
  filtered = rows.filter(r => matches(r, terms));
  if (state.law) {
    const size = new Map(tally(filtered, kindOf)), art = r => { const m = /제(\d+)조(?:의(\d+))?/.exec(r.citing_art||""); return m ? +m[1]*100 + +(m[2]||0) : 0; };
    filtered.sort((a,b) => size.get(kindOf(b))-size.get(kindOf(a)) || kindOf(a).localeCompare(kindOf(b), "ko") || ORDER_GRADE.indexOf(a.grade)-ORDER_GRADE.indexOf(b.grade) || art(a)-art(b));
  }
  render();
  const p = new URLSearchParams();
  if (state.law) p.set("only", state.law);
  if (state.kind) p.set("kind", state.kind);
  if (state.shape) p.set("shape", state.shape);
  if (state.q) p.set("q", state.q);
  const gs = [...state.grade].sort().join(",");
  if (gs !== "certain,probable") p.set("grade", gs || "all");
  if (state.family.size) p.set("family", [...state.family].join(","));
  if (state.basis.size) p.set("basis", [...state.basis].join(","));
  // a search or a filter alone means the fault list (old links), so say which one is open
  const plain = !["q","grade","family","basis"].some(k => p.has(k));
  if (!state.law && plain === (state.by === "fault")) p.set("by", state.by);
  const qs = p.toString();
  const hash = location.hash.slice(1) === state.q ? location.hash : "";
  const next = location.pathname + (qs ? "?" + qs : "") + hash;
  history[push === true && next !== location.pathname + location.search + location.hash ? "pushState" : "replaceState"](null, "", next);
}

function itemHTML(r){
  const art = esc(r.citing_art||"");
  const where = `${esc(r.citing)} ` + (r.citing_url && art ? `<a href="${esc(r.citing_url)}" target="_blank" rel="noopener" title="국가법령정보센터에서 원문 보기">${art}</a>` : art);
  let cite = "";
  if (r.target) {
    const ta = esc(r.target_art||"");
    const tl = `「${esc(r.target)}」 ` + (r.target_url && ta ? `<a href="${esc(r.target_url)}" target="_blank" rel="noopener" title="국가법령정보센터에서 원문 보기">${ta}</a>` : ta);
    cite = `<p class="cite">인용한 곳: ${tl}${r.target_deleted_on ? `, <span class="del">${esc(r.target_deleted_on)}. 삭제</span>` : ""}</p>`;
  }
  const dl = [];
  if (r.fix_scheduled) dl.push(["개정 예정", esc(date(r.fix_scheduled))]);
  if (r.theorem && !lean?.faults[r.id]) {
    const m = r.theorem.match(/^KrLaw\.(Sound\.Faults\.\w+|Findings|LogicFindings|Numbering|Figures)\./);
    const file = m ? "KrLaw/" + m[1].replace(/\./g, "/") + ".lean" : "";
    dl.push(["Lean 정리", file ? `<a href="${GH}/blob/main/${file}" target="_blank" rel="noopener"><code>${esc(r.theorem)}</code></a>` : `<code>${esc(r.theorem)}</code>`]);
  }
  const v = VERDICT[r.verdict];
  const detail = r.quote || r.saving_clause || dl.length;
  return `<article class="item" id="${esc(r.id)}">
    <div class="main">
      <h3 class="where">${where}</h3>
      ${cite}
      ${r.note ? `<p class="note">${esc(r.note)}</p>` : ""}
      ${detail ? `<details><summary>원문과 근거</summary>
        ${r.quote ? `<p class="quote">…${esc(r.quote)}…</p>` : ""}
        ${r.saving_clause ? `<p class="dl" style="margin-top:14px">관련 부칙</p><p class="quote">${esc(r.saving_clause)}</p>` : ""}
        ${dl.length ? `<dl class="dl">${dl.map(([k,x]) => `<dt>${k}</dt><dd>${x}</dd>`).join("")}</dl>` : ""}
      </details>` : ""}
      ${leanHTML(r)}
    </div>
    <div class="side">
      <span class="g ${r.grade}">${GRADE[r.grade]}</span>
      <span>${FAMILY[r.family]}${KIND[r.kind] ? `, ${KIND[r.kind]}` : (v && v !== FAMILY[r.family] ? `, ${esc(v)}` : "")}</span>
      <span>근거: ${BASIS[r.basis]}</span>
      <a class="id" href="#${esc(r.id)}" title="이 항목 링크">${esc(r.id)}</a>
      <a class="id" href="map.html?name=${encodeURIComponent(r.citing)}&at=${encodeURIComponent(r.citing_art||"")}">법령 지도에서 보기</a>
    </div>
  </article>`;
}

// The wording shown for a fault's kind.
const kindOf = r => KIND[r.kind] || VERDICT[r.verdict] || FAMILY[r.family];
const tally = (rs, f) => [...rs.reduce((m, r) => m.set(f(r), (m.get(f(r))||0)+1), new Map())].sort((a,b) => b[1]-a[1]);

/* ---------- Lean ---------- */
// c: a case, i and j: rules, m: a meaning, L: the articles written as a model.
const SHAPE = {
  articleDeleted:["인용", "가리킨 조문이 삭제됐다."],
  paraDeleted:["인용", "가리킨 조문은 있지만 그 항이 삭제됐다."],
  articleMissing:["인용", "가리킨 조문이 그 법에 없다."],
  paraMissing:["인용", "가리킨 조문은 있지만 그 항이 없다."],
  penaltyOnDeleted:["벌칙", "벌칙이 삭제된 조항의 위반을 처벌한다."],
  penaltyWithoutRule:["벌칙", "벌칙이 가리킨 조항에 의무, 금지, 허용, 권한, 벌칙이 하나도 없다."],
  contradiction:["규칙", "한 사례 c에 규칙 i와 j가 함께 적용되는데 두 결과가 충돌한다."],
  gap:["규칙", "법이 다루기로 한 사례 c인데 적용되는 규칙이 하나도 없다."],
  deadRule:["규칙", "규칙 i가 적용되는 사례가 하나도 없다."],
  unmeetableDuty:["규칙", "규칙 i가 사례 c에 적용되지만, 요구하는 결과를 이행할 방법이 없다."],
  inverted:["규칙", "규칙 i를 적용한 결과가 그 규칙의 목적과 반대다."],
  circular:["정의", "정의를 만족하는 뜻이 없거나 둘 이상이라, 말뜻이 정해지지 않는다."],
  conflictingDefinition:["정의", "두 정의를 각각 만족하는 뜻은 있지만, 함께 만족하는 뜻은 없다."],
  duplicate:["번호", "같은 번호가 두 번 이상 나온다."]
};
const TOKEN = /(\/-[\s\S]*?-\/|--[^\n]*)|("(?:[^"\\]|\\.)*")|\b(theorem|def|abbrev|structure|inductive|instance|where|deriving|by|match|with|fun|let|have|if|then|else|exact|intro|rintro|obtain|refine|cases|simp|omega|decide|rfl)\b/g;
function leanCode(s){
  let out = "", at = 0;
  for (const m of s.matchAll(TOKEN)) {
    out += esc(s.slice(at, m.index)); at = m.index + m[0].length;
    out += m[1] ? `<span class="c">${esc(m[0])}</span>` : m[2] ? esc(m[0]) : `<span class="k">${m[0]}</span>`;
  }
  return `<pre class="code" tabindex="0">${out + esc(s.slice(at))}</pre>`;
}
function leanHTML(r){
  const f = lean && lean.faults[r.id];
  if (!f) return "";
  return `<details class="lean"><summary>Lean 증명 보기</summary>
    <p>${esc(f.says)}</p>
    <h4>증명한 공식</h4>${leanCode(lean.formulas[f.shape])}<p class="small">${SHAPE[f.shape][1]}</p>
    <h4>이 오류의 증명</h4>${leanCode(f.code)}
    <p class="small"><a href="${GH}/blob/main/${esc(f.file)}" target="_blank" rel="noopener">${esc(f.file)}</a>, 정리 이름 <code>${esc(r.theorem)}</code>. Lean은 옮겨 적은 모델이 이 공식을 만족하는지 확인합니다. 원문을 모델로 바르게 옮겼는지는 Lean이 확인하지 않습니다. <a href="lean.html">왜 Lean인가</a></p>
  </details>`;
}
function leanTable(){
  if (!lean) { $("#leanproofs").hidden = true; return; }
  const n = tally(Object.values(lean.faults), f => f.shape);
  const order = Object.keys(SHAPE), group = k => order.findIndex(x => SHAPE[x][0] === SHAPE[k][0]);
  $("#formulas").innerHTML = n.sort((a,b) => group(a[0])-group(b[0]) || b[1]-a[1]).map(([k, c]) => `<div>
    <p class="name"><b>${SHAPE[k][0]}</b>${SHAPE[k][1]}</p>${leanCode(lean.formulas[k])}
    <button type="button" class="act" data-shape="${k}">${fmt(c)}건 보기</button></div>`).join("");
  $("#formulas").onclick = e => { const b = e.target.closest("[data-shape]"); if (b) openView({shape:b.dataset.shape, by:"fault"}); };
  $("#leancount").textContent = fmt(Object.keys(lean.faults).length);
}

/* ---------- by law ---------- */
// Go to a fresh view of the explorer.
function openView(to){
  Object.assign(state, {q:"", law:"", kind:"", shape:"", by:"law", shown:PAGE}, to);
  state.grade = new Set(["certain","probable"]); state.family.clear(); state.basis.clear();
  $("#q").value = state.q; syncToggles(); apply(true);
  $("#explore").scrollIntoView({block:"start"});
}
const showLaw = name => openView({law:name});

function lawHead(){
  const box = $("#lawhead"), name = state.law;
  box.hidden = !name; if (!name) return;
  const rs = rows.filter(r => r.citing === name && r.grade !== "candidate"), kinds = tally(rs, kindOf);
  const g = k => rs.filter(r => r.grade === k).length, proofs = rs.filter(r => lean && lean.faults[r.id]).length;
  const a = lean && lean.acts[name];
  box.innerHTML = `<button type="button" class="ln" id="alllaws">← 법률 목록</button>
    <h2>${esc(name)}에는 어떤 오류가 있나요?</h2>
    ${rs.length ? `<p class="answer">공개한 오류는 <b>${fmt(rs.length)}건</b>입니다. ${[["certain","확실"],["probable","개연"]].filter(([k]) => g(k)).map(([k,t]) => `${t} ${fmt(g(k))}건`).join(", ")}이고, ${kinds.length > 1 ? `가장 많은 것은 ‘${esc(kinds[0][0])}’ ${fmt(kinds[0][1])}건입니다.` : `모두 ‘${esc(kinds[0][0])}’입니다.`}${proofs ? ` 이 가운데 ${fmt(proofs)}건은 Lean 증명이 있습니다.` : ""}</p>
    <div class="kinds"><button type="button" class="tog" data-k="" aria-pressed="${!state.kind}">모두 ${fmt(rs.length)}</button>${kinds.map(([k,c]) => `<button type="button" class="tog" data-k="${esc(k)}" aria-pressed="${state.kind === k}">${esc(k)} ${fmt(c)}</button>`).join("")}</div>`
    : `<p class="answer">공개한 오류가 없습니다. 오류가 없다고 증명한 것은 아닙니다.</p>`}
    ${a && a[1] ? `<details class="lean"><summary>정상으로 증명한 인용 ${fmt(a[2])}개 (전체 ${fmt(a[1])}개)</summary>
      <p>이 법이 조문을 가리키는 인용 ${fmt(a[1])}개 가운데 ${fmt(a[2])}개는 존재하고 삭제되지 않은 조문을 가리킨다고 Lean이 확인했습니다.${a[3] ? ` ${fmt(a[3])}개는 오류로 따로 다뤘습니다.` : ""}${a[4] ? ` ${fmt(a[4])}개는 확인하지 못했습니다.` : ""}</p>
      ${a[2] ? leanCode(lean.refs_ok) : ""}<p class="small"><a href="${GH}/blob/main/KrLaw/Refs/R${a[0]}.lean" target="_blank" rel="noopener">KrLaw/Refs/R${a[0]}.lean</a></p></details>` : ""}
    <p class="small"><a href="map.html?name=${encodeURIComponent(name)}">법령 지도에서 이 법 보기</a></p>`;
  $("#alllaws").onclick = () => openView({});
  box.querySelector(".kinds")?.addEventListener("click", e => { const b = e.target.closest("button"); if (b) { state.kind = b.dataset.k; state.shown = PAGE; apply(); } });
}

function renderLaws(terms){
  const by = new Map();
  filtered.forEach(r => by.has(r.citing) ? by.get(r.citing).push(r) : by.set(r.citing, [r]));
  const laws = [...by].sort((a,b) => state.sort === "name" ? a[0].localeCompare(b[0], "ko") : b[1].length - a[1].length || a[0].localeCompare(b[0], "ko"));
  // a search by name should also answer for laws without any published fault
  const clean = lean && terms.length && !state.family.size && !state.basis.size && !state.kind && !state.shape
    ? Object.entries(lean.acts).filter(([n, a]) => !allLaws.has(n) && terms.every(t => (n + " " + a[5]).toLowerCase().includes(t))).map(([n]) => [n, []]) : [];
  const all = [...laws, ...clean];
  $("#count").innerHTML = `오류가 있는 법률 <b>${fmt(laws.length)}개</b>, 오류 ${fmt(filtered.length)}건 <span class="sort">${[["count","오류 많은 순"],["name","가나다순"]].map(([k,t]) => `<button type="button" data-s="${k}" aria-pressed="${state.sort === k}">${t}</button>`).join("")}</span>`;
  $("#count .sort").onclick = e => { const b = e.target.closest("button"); if (b) { state.sort = b.dataset.s; state.shown = PAGE; apply(); } };
  const n = (rs, g) => rs.filter(r => r.grade === g).length;
  $("#list").innerHTML = all.length ? `<table class="laws"><thead><tr><th>법률</th><th>어떤 오류</th><th class="n">확실</th><th class="n">개연</th><th class="n">Lean 증명</th></tr></thead><tbody>${all.slice(0, state.shown).map(([name, rs]) => {
    const p = rs.filter(r => lean && lean.faults[r.id]).length, k = tally(rs, kindOf);
    return `<tr><td><button type="button" data-law="${esc(name)}">${esc(name)}</button></td><td>${rs.length ? k.slice(0, 3).map(([x,c]) => `${esc(x)} ${c}`).join(", ") + (k.length > 3 ? ` 외 ${k.length-3}종` : "") : "공개한 오류 없음"}</td><td class="n c" data-l="확실">${n(rs,"certain") || "-"}</td><td class="n" data-l="개연">${n(rs,"probable") || "-"}</td><td class="n" data-l="Lean">${p || "-"}</td></tr>`; }).join("")}</tbody></table>`
    : `<div class="empty">조건에 맞는 법률이 없습니다. 법률 이름을 줄여서 찾아 보세요.</div>`;
  $("#more").hidden = all.length <= state.shown;
  $("#more").textContent = `법률 ${fmt(Math.min(PAGE, all.length - state.shown))}개 더 보기`;
}

function render(){
  const terms = state.q.toLowerCase().split(/\s+/).filter(Boolean), list = $("#list");
  lawHead();
  $("#toplaws").hidden = state.by === "law";
  document.querySelectorAll("#fg-by .tog").forEach(b => b.setAttribute("aria-pressed", b.dataset.v === (state.law ? "law" : state.by)));
  if (state.by === "law" && !state.law) return renderLaws(terms);
  const only = state.shape ? `Lean 공식: ${SHAPE[state.shape][1]}` : "";
  $("#count").innerHTML = `<b>${fmt(filtered.length)}건</b>, ${state.law ? "이 법률의" : "전체"} ${fmt(state.law ? rows.filter(r => r.citing === state.law).length : rows.length)}건 중` +
    (only ? ` <button type="button" class="only" id="only" title="조건 지우기">${only} ×</button>` : "");
  if (only) $("#only").onclick = () => { state.shape = ""; state.shown = PAGE; apply(); };
  if (!filtered.length) {
    list.innerHTML = `<div class="empty">조건에 맞는 오류가 없습니다. 검색어를 줄이거나 등급 필터를 더 켜 보세요.</div>`;
    $("#more").hidden = true; return;
  }
  // inside one law, faults of the same kind stand together under their name
  let last = "";
  list.innerHTML = filtered.slice(0, state.shown).map(r => {
    const k = kindOf(r), head = state.law && k !== last ? `<h3 class="kindhead">${esc(k)}</h3>` : ""; last = k;
    return head + itemHTML(r); }).join("");
  $("#more").hidden = filtered.length <= state.shown;
  $("#more").textContent = `${fmt(Math.min(PAGE, filtered.length - state.shown))}건 더 보기`;
}

function typeCounts(){
  document.querySelectorAll("#typerows tr").forEach(tr => {
    const f = tr.dataset.f;
    const n = g => rows.filter(r => r.family === f && r.grade === g).length;
    tr.insertAdjacentHTML("beforeend", `<td class="n c">${fmt(n("certain"))}</td><td class="n">${fmt(n("probable"))}</td>`);
  });
}

function topLaws(){
  const c = new Map();
  rows.filter(r => r.grade === "certain").forEach(r => c.set(r.citing, (c.get(r.citing)||0)+1));
  const top = [...c].sort((a,b) => b[1]-a[1]).slice(0, 8);
  $("#toplaws").innerHTML = `확실한 오류가 많은 법률: ` +
    top.map(([law,n]) => `<button type="button" data-law="${esc(law)}" title="${esc(law)} ${n}건"><span class="law">${esc(law)}</span>${n}건</button>`).join("");
  $("#toplaws").onclick = e => {
    const b = e.target.closest("button"); if (!b) return;
    showLaw(b.dataset.law);
  };
}

function focusId(h){
  state.law = state.kind = state.shape = ""; state.by = "fault"; state.q = h; state.grade = new Set(); state.family.clear(); state.basis.clear(); state.shown = PAGE;
  $("#q").value = h; syncToggles(); apply();
  document.getElementById(h)?.scrollIntoView({block:"start"});
}

function readURL(){
  const p = new URLSearchParams(location.search);
  // the address says everything: start from the defaults
  state.q = p.get("q") || ""; state.law = p.get("only") || ""; state.kind = p.get("kind") || "";
  state.shape = lean && SHAPE[p.get("shape")] ? p.get("shape") : "";
  // old links with a search open the fault list, as they always did
  state.by = p.get("by") === "law" ? "law" : p.get("by") === "fault" || ["q","grade","family","basis"].some(k => p.has(k)) && !state.law ? "fault" : "law";
  state.grade = new Set(["certain","probable"]); state.family.clear(); state.basis.clear(); state.shown = PAGE;
  if (p.has("grade")) state.grade = new Set(p.get("grade").split(",").filter(k => GRADE[k]));
  if (p.has("family")) state.family = new Set(p.get("family").split(",").filter(k => FAMILY[k]));
  if (p.has("basis")) state.basis = new Set(p.get("basis").split(",").filter(k => BASIS[k]));
}

makeToggles("#fg-grade", ORDER_GRADE, GRADE, "grade");
makeToggles("#fg-family", ORDER_FAMILY, FAMILY, "family");
makeToggles("#fg-basis", ORDER_BASIS, BASIS, "basis");

$("#fg-by").onclick = e => { const b = e.target.closest(".tog"); if (b) { state.law = state.kind = ""; state.by = b.dataset.v; state.shown = PAGE; apply(true); } };
$("#list").addEventListener("click", e => { const b = e.target.closest("[data-law]"); if (b) showLaw(b.dataset.law); });
window.addEventListener("popstate", () => {
  if (!rows.length || /^#\w\d{5}$/.test(location.hash)) return;     // hashchange takes the reader to an item
  readURL(); syncToggles(); $("#q").value = state.q; apply();
});

let t;
$("#q").addEventListener("input", e => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value.trim(); if (state.law) { state.law = state.kind = ""; } state.shown = PAGE; apply(); }, 150); });
$("#more").onclick = () => { state.shown += PAGE; render(); };
window.addEventListener("hashchange", () => {
  const h = decodeURIComponent(location.hash.slice(1));
  if (/^[A-Z]\d{5}$/.test(h) && rows.length) focusId(h);
});

Promise.all([fetch("data/errors.json").then(r => r.json()), fetch("data/lean.json").then(r => r.ok ? r.json() : null).catch(() => null)]).then(([data, proofs]) => {
  lean = proofs;
  rows = data.map(r => ({...r, _hay: [r.id, r.citing, lean?.acts[r.citing]?.[5], r.citing_art, r.target, r.target_art, r.note, r.quote, KIND[r.kind], r.kind, VERDICT[r.verdict]||r.verdict].join(" ").toLowerCase()}));
  readURL(); syncToggles(); $("#q").value = state.q;
  allLaws = new Set(rows.filter(r => r.grade !== "candidate").map(r => r.citing));
  typeCounts(); topLaws(); leanTable();
  const h = decodeURIComponent(location.hash.slice(1));
  if (/^[A-Z]\d{5}$/.test(h)) focusId(h); else apply();
}).catch(() => { $("#count").textContent = "목록을 불러오지 못했습니다. 페이지를 새로 고치거나 data/errors.json 링크로 직접 받아 주세요."; });

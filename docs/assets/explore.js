const GRADE = {certain:"확실", probable:"개연", candidate:"후보"};
const FAMILY = {reference:"인용", outdated:"낡은 내용", wording:"문구", logic:"논리", numbering:"번호"};
const BASIS = {proved:"증명", mechanical:"기계 검사", reading:"독해"};
const KIND = {
  danglingRef:"없는 곳 인용", refToInactive:"효력 잃은 곳 인용", wrongReference:"잘못된 인용", staleSaved:"부칙으로 유지되는 옛 인용",
  duplicateDesignation:"번호 중복", designationGap:"번호 빠짐", malformedDesignation:"번호 표기 오류",
  wrongWord:"잘못 쓴 말", missingWord:"빠진 말", extraWord:"남는 말", punctuation:"문장부호·띄어쓰기", figureSlip:"숫자 오기",
  contradiction:"모순", gap:"빈틈", impossibleRule:"적용·이행 불가", circular:"순환 정의", conflictingDefinition:"정의 충돌",
  invertedRule:"반대 문언", penaltyWithoutDuty:"의무 없는 벌칙",
  expired:"지난 기한", staleName:"옛 명칭", heldUnconstitutional:"위헌 결정 후 남은 문언", staleAct:"옛 법 이름", staleProvision:"효력 끝난 조문 전제"
};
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

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = n => n.toLocaleString("ko-KR");
const date = s => s.replace(/^(\d{4})(\d\d)(\d\d)$/, "$1.$2.$3");

const state = {q:"", grade:new Set(["certain","probable"]), family:new Set(), basis:new Set(), shown:PAGE};
let rows = [], filtered = [];

function makeToggles(id, order, labels, set){
  const g = $(id);
  order.forEach(k => {
    const b = document.createElement("button");
    b.className = "tog"; b.type = "button"; b.dataset.k = k;
    b.setAttribute("aria-pressed", set.has(k));
    b.textContent = labels[k];
    b.onclick = () => { set.has(k) ? set.delete(k) : set.add(k); b.setAttribute("aria-pressed", set.has(k)); state.shown = PAGE; apply(); };
    g.appendChild(b);
  });
}
function syncToggles(){
  [["#fg-grade",state.grade],["#fg-family",state.family],["#fg-basis",state.basis]].forEach(([id,set]) =>
    document.querySelectorAll(id+" .tog").forEach(b => b.setAttribute("aria-pressed", set.has(b.dataset.k))));
}

function matches(r, terms){
  if (state.grade.size && !state.grade.has(r.grade)) return false;
  if (state.family.size && !state.family.has(r.family)) return false;
  if (state.basis.size && !state.basis.has(r.basis)) return false;
  return terms.every(t => r._hay.includes(t));
}

function apply(){
  const terms = state.q.toLowerCase().split(/\s+/).filter(Boolean);
  filtered = rows.filter(r => matches(r, terms));
  render();
  const p = new URLSearchParams();
  if (state.q) p.set("q", state.q);
  const gs = [...state.grade].sort().join(",");
  if (gs !== "certain,probable") p.set("grade", gs || "all");
  if (state.family.size) p.set("family", [...state.family].join(","));
  if (state.basis.size) p.set("basis", [...state.basis].join(","));
  const qs = p.toString();
  const hash = location.hash.slice(1) === state.q ? location.hash : "";
  history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + hash);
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
  if (r.theorem) {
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
    </div>
    <div class="side">
      <span class="g ${r.grade}">${GRADE[r.grade]}</span>
      <span>${FAMILY[r.family]}${KIND[r.kind] ? `, ${KIND[r.kind]}` : (v && v !== FAMILY[r.family] ? `, ${esc(v)}` : "")}</span>
      <span>근거: ${BASIS[r.basis]}</span>
      <a class="id" href="#${esc(r.id)}" title="이 항목 링크">${esc(r.id)}</a>
    </div>
  </article>`;
}

function render(){
  $("#count").innerHTML = `<b>${fmt(filtered.length)}건</b>, 전체 ${fmt(rows.length)}건 중`;
  const list = $("#list");
  if (!filtered.length) {
    list.innerHTML = `<div class="empty">조건에 맞는 오류가 없습니다. 검색어를 줄이거나 등급 필터를 더 켜 보세요.</div>`;
    $("#more").hidden = true; return;
  }
  list.innerHTML = filtered.slice(0, state.shown).map(itemHTML).join("");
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
    state.q = b.dataset.law; $("#q").value = state.q; state.shown = PAGE; apply();
  };
}

function focusId(h){
  state.q = h; state.grade = new Set(); state.family.clear(); state.basis.clear(); state.shown = PAGE;
  $("#q").value = h; syncToggles(); apply();
  document.getElementById(h)?.scrollIntoView({block:"start"});
}

function readURL(){
  const p = new URLSearchParams(location.search);
  if (p.has("q")) state.q = p.get("q");
  if (p.has("grade")) state.grade = new Set(p.get("grade").split(",").filter(k => GRADE[k]));
  if (p.has("family")) state.family = new Set(p.get("family").split(",").filter(k => FAMILY[k]));
  if (p.has("basis")) state.basis = new Set(p.get("basis").split(",").filter(k => BASIS[k]));
}

makeToggles("#fg-grade", ORDER_GRADE, GRADE, state.grade);
makeToggles("#fg-family", ORDER_FAMILY, FAMILY, state.family);
makeToggles("#fg-basis", ORDER_BASIS, BASIS, state.basis);

let t;
$("#q").addEventListener("input", e => { clearTimeout(t); t = setTimeout(() => { state.q = e.target.value.trim(); state.shown = PAGE; apply(); }, 150); });
$("#more").onclick = () => { state.shown += PAGE; render(); };
window.addEventListener("hashchange", () => {
  const h = decodeURIComponent(location.hash.slice(1));
  if (/^[A-Z]\d{5}$/.test(h) && rows.length) focusId(h);
});

fetch("data/errors.json").then(r => r.json()).then(data => {
  rows = data.map(r => ({...r, _hay: [r.id, r.citing, r.citing_art, r.target, r.target_art, r.note, r.quote, KIND[r.kind], r.kind, VERDICT[r.verdict]||r.verdict].join(" ").toLowerCase()}));
  readURL(); syncToggles(); $("#q").value = state.q;
  typeCounts(); topLaws();
  const h = decodeURIComponent(location.hash.slice(1));
  if (/^[A-Z]\d{5}$/.test(h)) focusId(h); else apply();
}).catch(() => { $("#count").textContent = "목록을 불러오지 못했습니다. 페이지를 새로 고치거나 data/errors.json 링크로 직접 받아 주세요."; });

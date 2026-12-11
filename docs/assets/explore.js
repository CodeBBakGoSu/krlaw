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
const ORDER_KIND_BY_FAMILY = {
  reference: ["danglingRef","refToInactive","wrongReference","staleSaved"],
  outdated: ["staleAct","staleName","heldUnconstitutional","staleProvision","expired"],
  wording: ["wrongWord","missingWord","extraWord","punctuation","figureSlip"],
  logic: ["contradiction","gap","impossibleRule","conflictingDefinition","circular","invertedRule","penaltyWithoutDuty"],
  numbering: ["duplicateDesignation","designationGap","malformedDesignation"]
};
const DEFAULT_GRADES = ["certain","probable"];
const PAGE = 40;
const GH = "https://github.com/CodeBBakGoSu/krlaw";

const $ = s => document.querySelector(s);
const hasOwn = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = n => n.toLocaleString("ko-KR");
const date = s => String(s || "").replace(/^(\d{4})(\d\d)(\d\d)$/, "$1.$2.$3");

const state = {q:"", grade:new Set(DEFAULT_GRADES), family:new Set(), basis:new Set(), kind:"", focusId:"", shown:PAGE};
let rows = [], filtered = [], byId = new Map();
let refDate = "";
let lastNavKey = "";
let loaded = false;
let interactedBeforeLoad = false;
const earlyTouched = new Set();
let searchTimer;

function navKey(){
  return location.href + "\0" + JSON.stringify(history.state ?? null);
}

function validYmd(s){
  const m = /^(\d{4})(\d\d)(\d\d)$/.exec(String(s || ""));
  if (!m) return false;
  const y = Number(m[1]), mo = Number(m[2]), d = Number(m[3]);
  const dt = new Date(Date.UTC(y, mo - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() + 1 === mo && dt.getUTCDate() === d;
}

function cancelSearchTimer(){
  clearTimeout(searchTimer);
  searchTimer = undefined;
}

function decodeHash(){
  const raw = location.hash.slice(1);
  if (!raw) return "";
  try { return decodeURIComponent(raw); } catch { return raw; }
}

function theoremUrl(th){
  const m = String(th || "").match(/^KrLaw\.((?:Sound\.Faults|Gen)\.\w+|Findings|LogicFindings|Numbering|Figures)\.[^.]+$/);
  return m ? `${GH}/blob/main/KrLaw/${m[1].replace(/\./g, "/")}.lean` : "";
}

function permalinkFor(id){
  const base = location.origin && location.origin !== "null"
    ? location.origin + location.pathname
    : location.href.split(/[?#]/)[0];
  return `${base}#${encodeURIComponent(id)}`;
}

function buildCitation(r){
  const loc = [r.citing, r.citing_art].filter(Boolean).join(" ");
  const parts = [`KrLaw ${r.id}`];
  if (refDate) parts.push(`기준일 ${date(refDate)}`);
  if (r.citing_url) parts.push(`원문 ${r.citing_url}`);
  parts.push(`항목 ${permalinkFor(r.id)}`);
  parts.push(`출처 KrLaw (${GH}, CC BY 4.0)`);
  return `${loc} (${parts.join(", ")})`;
}

function syncScrollOffset(){
  const nav = $("nav.top");
  const controls = $(".controls");
  let offset = nav ? nav.getBoundingClientRect().height : 0;
  if (controls && getComputedStyle(controls).position === "sticky") {
    offset += controls.getBoundingClientRect().height;
  }
  document.documentElement.style.setProperty("--item-scroll-top", `${Math.ceil(offset + 20)}px`);
}

let liveTimer;
function announce(msg){
  const el = $("#live");
  if (!el) return;
  clearTimeout(liveTimer);
  el.textContent = "";
  liveTimer = setTimeout(() => { el.textContent = msg; }, 20);
}

function isDefaultState(){
  return !state.q && !state.focusId && !state.family.size && !state.basis.size && !state.kind &&
    state.grade.size === DEFAULT_GRADES.length && DEFAULT_GRADES.every(g => state.grade.has(g));
}

function resetStateToDefault(){
  state.q = "";
  state.focusId = "";
  state.grade = new Set(DEFAULT_GRADES);
  state.family.clear();
  state.basis.clear();
  state.kind = "";
  state.shown = PAGE;
}

function leaveFocusForFilter(){
  cancelSearchTimer();
  const typed = $("#q").value.trim();
  if (state.focusId && typed === state.focusId) {
    state.q = "";
    $("#q").value = "";
  } else {
    state.q = typed;
  }
  state.focusId = "";
}

function makeToggles(id, order, labels, key){
  const g = $(id);
  order.forEach(k => {
    const b = document.createElement("button");
    b.className = "tog"; b.type = "button"; b.dataset.k = k;
    b.setAttribute("aria-pressed", state[key].has(k));
    b.textContent = labels[k];
    b.onclick = () => {
      leaveFocusForFilter();
      const set = state[key];
      set.has(k) ? set.delete(k) : set.add(k);
      b.setAttribute("aria-pressed", set.has(k));
      state.shown = PAGE;
      if (!loaded) {
        interactedBeforeLoad = true;
        earlyTouched.add(key);
        syncControls();
        return;
      }
      apply();
    };
    g.appendChild(b);
  });
}

function populateKindSelect(){
  const sel = $("#f-kind");
  if (!sel) return;
  const counts = new Map();
  rows.forEach(r => { if (r.kind) counts.set(r.kind, (counts.get(r.kind) || 0) + 1); });
  sel.innerHTML = `<option value="">전체 종류</option>`;
  ORDER_FAMILY.forEach(f => {
    const grp = document.createElement("optgroup");
    grp.label = FAMILY[f];
    ORDER_KIND_BY_FAMILY[f].forEach(k => {
      const opt = document.createElement("option");
      opt.value = k;
      opt.textContent = `${KIND[k]} (${fmt(counts.get(k) || 0)})`;
      grp.appendChild(opt);
    });
    sel.appendChild(grp);
  });
}

function syncToggles(){
  [["#fg-grade",state.grade],["#fg-family",state.family],["#fg-basis",state.basis]].forEach(([id,set]) =>
    document.querySelectorAll(id+" .tog").forEach(b => b.setAttribute("aria-pressed", set.has(b.dataset.k))));
}

function syncControls(){
  syncToggles();
  $("#q").value = state.q;
  const sel = $("#f-kind");
  if (sel) sel.value = state.kind;
  const rst = $("#reset");
  if (rst) rst.disabled = isDefaultState();
}

function matches(r, terms){
  if (state.focusId && byId.has(state.focusId)) return r.id === state.focusId;
  if (state.grade.size && !state.grade.has(r.grade)) return false;
  if (state.family.size && !state.family.has(r.family)) return false;
  if (state.basis.size && !state.basis.has(r.basis)) return false;
  if (state.kind && r.kind !== state.kind) return false;
  return terms.every(t => r._hay.includes(t));
}

function saveListHistoryState(extra = {}){
  const cur = history.state && typeof history.state === "object" ? history.state : {};
  const next = {...cur, shown: state.shown, ...extra};
  history.replaceState(next, "", location.pathname + location.search + location.hash);
  lastNavKey = navKey();
}

function apply({updateHistory = true} = {}){
  const terms = state.q.toLowerCase().split(/\s+/).filter(Boolean);
  filtered = rows.filter(r => matches(r, terms));
  render();
  const rst = $("#reset");
  if (rst) rst.disabled = isDefaultState();
  if (updateHistory) {
    let nextUrl;
    let histState;
    if (state.focusId && byId.has(state.focusId)) {
      nextUrl = location.pathname + "#" + encodeURIComponent(state.focusId);
      histState = {focusId: state.focusId};
    } else {
      const p = new URLSearchParams();
      if (state.q) p.set("q", state.q);
      const gs = [...state.grade].sort().join(",");
      if (gs !== "certain,probable") p.set("grade", gs || "all");
      if (state.family.size) p.set("family", [...state.family].join(","));
      if (state.basis.size) p.set("basis", [...state.basis].join(","));
      if (state.kind) p.set("kind", state.kind);
      const qs = p.toString();
      const h = decodeHash();
      const keepSectionHash = h && !byId.has(h) && document.getElementById(h) ? location.hash : "";
      nextUrl = location.pathname + (qs ? "?" + qs : "") + keepSectionHash;
      histState = {shown: state.shown};
    }
    history.replaceState(histState, "", nextUrl);
  }
  lastNavKey = navKey();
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
    const url = theoremUrl(r.theorem);
    dl.push(["Lean 정리", url ? `<a href="${esc(url)}" target="_blank" rel="noopener"><code>${esc(r.theorem)}</code></a>` : `<code>${esc(r.theorem)}</code>`]);
  }
  const v = hasOwn(VERDICT, r.verdict) ? VERDICT[r.verdict] : "";
  const kindLabel = hasOwn(KIND, r.kind) ? KIND[r.kind] : "";
  const detail = r.quote || r.decree_quote || r.saving_clause || dl.length;
  const isFocused = state.focusId === r.id;
  return `<article class="item${isFocused ? " focused" : ""}" id="${esc(r.id)}" tabindex="-1">
    <div class="main">
      <h3 class="where">${where}</h3>
      ${cite}
      ${r.note ? `<p class="note">${esc(r.note)}</p>` : ""}
      ${detail ? `<details${isFocused ? " open" : ""}><summary>원문과 근거</summary>
        ${r.quote ? `<p class="quote">…${esc(r.quote)}…</p>` : ""}
        ${r.decree_quote ? `<p class="dl-head">시행령·시행규칙 근거</p><p class="quote">${esc(r.decree_quote)}</p>` : ""}
        ${r.saving_clause ? `<p class="dl-head">관련 부칙</p><p class="quote">${esc(r.saving_clause)}</p>` : ""}
        ${dl.length ? `<dl class="dl">${dl.map(([k,x]) => `<dt>${k}</dt><dd>${x}</dd>`).join("")}</dl>` : ""}
      </details>` : ""}
      <div class="item-actions" role="group" aria-label="${esc(r.id)} 링크 및 인용">
        <button type="button" class="act-btn" data-copy="link" data-id="${esc(r.id)}" aria-label="${esc(r.id)} 고정 링크 복사">고정 링크 복사</button>
        <button type="button" class="act-btn" data-copy="cite" data-id="${esc(r.id)}" aria-label="${esc(r.id)} 인용문 복사">인용문 복사</button>
        <span class="copy-msg" aria-hidden="true"></span>
      </div>
    </div>
    <div class="side">
      <span class="g ${r.grade}">${GRADE[r.grade]}</span>
      <span>${FAMILY[r.family]}${kindLabel ? `, ${kindLabel}` : (v && v !== FAMILY[r.family] ? `, ${esc(v)}` : "")}</span>
      <span>근거: ${BASIS[r.basis]}</span>
      <a class="id" href="#${esc(r.id)}" title="이 항목 고정 링크" aria-label="${esc(r.id)} 항목 고정 링크">${esc(r.id)}</a>
    </div>
  </article>`;
}

function render(){
  if (state.focusId && byId.has(state.focusId) && filtered.length === 1) {
    $("#count").innerHTML = `<b>1건</b> (${esc(state.focusId)} 고정 링크, 전체 ${fmt(rows.length)}건 중)`;
  } else {
    $("#count").innerHTML = `<b>${fmt(filtered.length)}건</b>, 전체 ${fmt(rows.length)}건 중`;
  }
  const list = $("#list");
  if (!filtered.length) {
    list.innerHTML = `<div class="empty">조건에 맞는 오류가 없습니다. 검색어를 줄이거나 등급 필터를 더 켜 보세요.</div>`;
    $("#more").hidden = true; return;
  }
  list.innerHTML = filtered.slice(0, state.shown).map(itemHTML).join("");
  $("#more").hidden = filtered.length <= state.shown;
  $("#more").textContent = `${fmt(Math.min(PAGE, filtered.length - state.shown))}건 더 보기`;
}

function showFallbackBox(card, id, label, text, triggerBtn){
  const main = card.querySelector(".main");
  if (!main) return;
  let box = main.querySelector(".cite-fallback");
  if (!box) {
    box = document.createElement("div");
    box.className = "cite-fallback";
    const fid = `fb-${id}`;
    box.innerHTML = `<label for="${esc(fid)}"></label><textarea id="${esc(fid)}" class="cite-text" readonly rows="3"></textarea><button type="button" class="act-btn fb-close">닫기</button>`;
    main.appendChild(box);
  }
  box.dataset.trigger = triggerBtn.dataset.copy;
  box.querySelector("label").textContent = `클립보드에 복사할 수 없어 ${label}을 아래에 표시합니다. 직접 선택해 복사해 주세요.`;
  const ta = box.querySelector("textarea");
  ta.value = text;
  ta.focus();
  ta.select();
  announce(`${id} ${label}을 클립보드에 복사할 수 없어 선택 가능한 입력창을 열었습니다.`);
}

async function copyWithFallback(text, btn, card, id, label){
  const msgEl = card.querySelector(".copy-msg");
  try {
    if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
      throw new Error("clipboard unavailable");
    }
    await navigator.clipboard.writeText(text);
    const existing = card.querySelector(".cite-fallback");
    if (existing) existing.remove();
    if (msgEl) {
      msgEl.textContent = `${label} 복사됨`;
      clearTimeout(msgEl._t);
      msgEl._t = setTimeout(() => { msgEl.textContent = ""; }, 2200);
    }
    announce(`${id} ${label}을 복사했습니다.`);
  } catch {
    if (msgEl) msgEl.textContent = "";
    showFallbackBox(card, id, label, text, btn);
  }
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
    cancelSearchTimer();
    state.focusId = "";
    state.q = b.dataset.law;
    $("#q").value = state.q;
    state.shown = PAGE;
    apply();
  };
}

function focusId(h, {moveFocus = true} = {}){
  cancelSearchTimer();
  state.focusId = h;
  state.q = h;
  state.grade = new Set();
  state.family.clear();
  state.basis.clear();
  state.kind = "";
  state.shown = PAGE;
  syncControls();
  apply({updateHistory: true});
  syncScrollOffset();
  const el = document.getElementById(h);
  if (el) {
    el.scrollIntoView({block:"start"});
    if (moveFocus) el.focus({preventScroll:true});
  }
  const r = byId.get(h);
  if (r) announce(`${r.citing}${r.citing_art ? " " + r.citing_art : ""} (${r.id}) 항목으로 이동했습니다.`);
}

function readURL(){
  const p = new URLSearchParams(location.search);
  if (p.has("q")) state.q = p.get("q");
  if (p.has("grade")) {
    const raw = p.get("grade").trim();
    if (raw === "all") {
      state.grade = new Set();
    } else {
      const valid = raw.split(",").filter(k => hasOwn(GRADE, k));
      if (valid.length) state.grade = new Set(valid);
    }
  }
  if (p.has("family")) state.family = new Set(p.get("family").split(",").filter(k => hasOwn(FAMILY, k)));
  if (p.has("basis")) state.basis = new Set(p.get("basis").split(",").filter(k => hasOwn(BASIS, k)));
  if (p.has("kind")) {
    const k = p.get("kind");
    if (hasOwn(KIND, k)) state.kind = k;
  }
}

function syncFromLocation({force = false, moveFocus = true, fromHistory = false} = {}){
  cancelSearchTimer();
  if (!force && navKey() === lastNavKey) return;
  const h = decodeHash();
  if (h && byId.has(h)) {
    focusId(h, {moveFocus});
  } else {
    resetStateToDefault();
    readURL();
    const hs = history.state && typeof history.state === "object" ? history.state : null;
    if (hs && typeof hs.shown === "number" && hs.shown > PAGE) {
      state.shown = hs.shown;
    }
    syncControls();
    apply({updateHistory: false});
    if (fromHistory && hs && hs.returnId) {
      const card = document.getElementById(hs.returnId);
      const link = card?.querySelector("a.id");
      if (link) {
        syncScrollOffset();
        card.scrollIntoView({block:"center"});
        link.focus({preventScroll:true});
      }
    }
  }
}

// Parse URL parameters before enabling controls so early interactions preserve incoming filters.
readURL();
makeToggles("#fg-grade", ORDER_GRADE, GRADE, "grade");
makeToggles("#fg-family", ORDER_FAMILY, FAMILY, "family");
makeToggles("#fg-basis", ORDER_BASIS, BASIS, "basis");
syncControls();
syncScrollOffset();

$("#q").addEventListener("input", e => {
  cancelSearchTimer();
  const val = e.target.value.trim();
  if (!loaded) {
    state.focusId = "";
    state.q = val;
    state.shown = PAGE;
    interactedBeforeLoad = true;
    return;
  }
  searchTimer = setTimeout(() => {
    state.focusId = "";
    state.q = val;
    state.shown = PAGE;
    apply();
  }, 150);
});

const kindEl = $("#f-kind");
if (kindEl) {
  kindEl.addEventListener("change", e => {
    leaveFocusForFilter();
    state.kind = hasOwn(KIND, e.target.value) ? e.target.value : "";
    state.shown = PAGE;
    if (!loaded) { interactedBeforeLoad = true; earlyTouched.add("kind"); syncControls(); return; }
    apply();
  });
}

const resetEl = $("#reset");
if (resetEl) {
  resetEl.addEventListener("click", () => {
    cancelSearchTimer();
    resetStateToDefault();
    syncControls();
    if (!loaded) {
      interactedBeforeLoad = true;
      ["grade","family","basis","kind"].forEach(k => earlyTouched.add(k));
      return;
    }
    apply({updateHistory: true});
    announce(`검색과 필터를 초기화했습니다. ${fmt(filtered.length)}건이 표시됩니다.`);
    $("#q").focus();
  });
}

$("#list").addEventListener("click", e => {
  const idLink = e.target.closest("a.id");
  if (idLink) {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    cancelSearchTimer();
    const card = idLink.closest(".item");
    if (card && !state.focusId) {
      saveListHistoryState({returnId: card.id});
    }
    return;
  }
  const copyBtn = e.target.closest("[data-copy]");
  if (copyBtn) {
    const r = byId.get(copyBtn.dataset.id);
    const card = copyBtn.closest(".item");
    if (!r || !card) return;
    const isCite = copyBtn.dataset.copy === "cite";
    const text = isCite ? buildCitation(r) : permalinkFor(r.id);
    const label = isCite ? "인용문" : "고정 링크";
    copyWithFallback(text, copyBtn, card, r.id, label);
    return;
  }
  const closeBtn = e.target.closest(".fb-close");
  if (closeBtn) {
    const box = closeBtn.closest(".cite-fallback");
    const card = closeBtn.closest(".item");
    const trig = box?.dataset.trigger;
    box?.remove();
    const back = trig && card ? card.querySelector(`[data-copy="${trig}"]`) : null;
    back?.focus();
  }
});

$("#more").onclick = () => {
  state.shown += PAGE;
  render();
  saveListHistoryState();
};
window.addEventListener("resize", syncScrollOffset);
window.addEventListener("hashchange", () => { if (loaded) syncFromLocation({fromHistory: true}); });
window.addEventListener("popstate", () => { if (loaded) syncFromLocation({fromHistory: true}); });

Promise.all([
  fetch("data/errors.json").then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }),
  fetch("data/summary.json").then(r => r.ok ? r.json() : null).catch(() => null)
]).then(([data, summary]) => {
  if (summary && summary.refs && validYmd(summary.refs.ref_date)) {
    refDate = String(summary.refs.ref_date);
  }
  byId = new Map();
  rows = data.map(r => {
    const kindLabel = hasOwn(KIND, r.kind) ? KIND[r.kind] : "";
    const verdictLabel = hasOwn(VERDICT, r.verdict) ? VERDICT[r.verdict] : (r.verdict || "");
    const row = {
      ...r,
      _hay: [r.id, r.citing, r.citing_art, r.target, r.target_art, r.note, r.quote, r.decree_quote, r.saving_clause, kindLabel, r.kind, verdictLabel].join(" ").toLowerCase()
    };
    byId.set(row.id, row);
    return row;
  });
  loaded = true;
  populateKindSelect();
  typeCounts();
  topLaws();
  if (interactedBeforeLoad) {
    const h = decodeHash();
    if (h && byId.has(h)) {
      if (!earlyTouched.has("grade")) state.grade = new Set();
      if (!earlyTouched.has("family")) state.family.clear();
      if (!earlyTouched.has("basis")) state.basis.clear();
      if (!earlyTouched.has("kind")) state.kind = "";
    }
    syncControls();
    apply({updateHistory: true});
  } else {
    syncFromLocation({force: true, moveFocus: true, fromHistory: false});
  }
  syncScrollOffset();
}).catch(() => { $("#count").textContent = "목록을 불러오지 못했습니다. 페이지를 새로 고치거나 data/errors.json 링크로 직접 받아 주세요."; });

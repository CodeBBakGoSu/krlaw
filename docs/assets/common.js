// Labels and helpers shared by explore.js and lawmap.js.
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

const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const fmt = n => n.toLocaleString("ko-KR");
const date = s => s.replace(/^(\d{4})(\d\d)(\d\d)$/, "$1.$2.$3");

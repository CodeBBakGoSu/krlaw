// Fill numbers marked data-sum="path.to.value" from data/summary.json, so pages never drift from the data.
(function(){
  const els = document.querySelectorAll("[data-sum]");
  if (!els.length) return;
  fetch("data/summary.json").then(r => r.json()).then(s => {
    els.forEach(el => {
      const v = el.dataset.sum.split(".").reduce((o, k) => o == null ? o : o[k], s);
      if (typeof v === "number") el.textContent = v.toLocaleString("ko-KR") + (el.dataset.unit || "");
    });
  }).catch(() => {});
})();

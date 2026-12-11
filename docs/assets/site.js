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

// Show the current star count beside the Star link (public GitHub API, no key).
(function(){
  const el = document.querySelector("nav.top .stars");
  if (!el) return;
  fetch("https://api.github.com/repos/CodeBBakGoSu/krlaw").then(r => r.ok ? r.json() : null).then(d => {
    if (d && typeof d.stargazers_count === "number") { el.textContent = d.stargazers_count.toLocaleString("ko-KR"); el.hidden = false; }
  }).catch(() => {});
})();

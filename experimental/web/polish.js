/* Map is task-dependent: prominent while locating, compact while investigating, collapsible on request. */
(function () {
  "use strict"; if (typeof document === "undefined") return;
  const cv = document.getElementById("canvas"); if (!cv) return;
  const B = document.body, btn = document.createElement("button"); btn.id = "ux-map-toggle"; btn.type = "button";
  let hidden = false;
  const stage = () => B.dataset.stage || "explore";
  function paint() {
    B.classList.toggle("map-hidden", hidden); const st = stage();
    btn.textContent = hidden ? "Show map" : (st === "explore" ? "Hide map" : B.classList.contains("map-compact") ? "Enlarge map" : "Shrink map");
    btn.setAttribute("aria-pressed", String(hidden)); btn.hidden = false;
    setTimeout(() => window.dispatchEvent(new Event("resize")), 280);
  }
  btn.onclick = () => { if (hidden) hidden = false; else if (stage() === "explore") hidden = true; else B.classList.toggle("map-compact"); paint(); };
  cv.append(btn);
  const vb = document.createElement("button"); vb.id = "ux-view-toggle"; vb.type = "button"; vb.textContent = "Switch to 2D"; let two = false;
  vb.onclick = () => { const m = window.__MAP, sc = m && m.widget && m.widget.scene; if (!sc || !sc.morphTo2D) { vb.hidden = true; return; }
    try { sc.morphComplete.addEventListener(function f() { sc.morphComplete.removeEventListener(f); sc.requestRender && sc.requestRender(); }); two = !two; two ? sc.morphTo2D(0) : sc.morphTo3D(0); vb.textContent = two ? "Switch to 3D" : "Switch to 2D"; vb.setAttribute("aria-pressed", String(two)); } catch (e) { vb.hidden = true; } };
  cv.append(vb); setTimeout(() => { const m = window.__MAP; if (!m || !m.widget || !m.widget.scene || !m.widget.scene.morphTo2D) vb.hidden = true; }, 3000);
  let last = null;
  new MutationObserver(() => { const st = stage(); if (st !== last) { last = st; if (st === "explore") B.classList.remove("map-compact"); hidden = false; paint(); } }).observe(B, { attributes: true, attributeFilter: ["data-stage"] });
  window.addEventListener("aerocivic:investigated", () => { B.classList.add("map-compact"); paint(); });
  paint();
})();

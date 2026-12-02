/* Resizable workspace: draggable map/reading divider plus Split / Map only / Reading modes. Native (no dependency); uses the existing #canvas and aside. */
(function () {
  "use strict"; if (typeof document === "undefined") return;
  const cv = document.getElementById("canvas"), shell = document.querySelector(".shell"); if (!cv || !shell) return;
  const B = document.body, KEY = "aerocivic.view", MIN_MAP = 240, MIN_READ = 360;
  const get = () => { try { return JSON.parse(sessionStorage.getItem(KEY) || "{}"); } catch (e) { return {}; } };
  const put = o => { try { sessionStorage.setItem(KEY, JSON.stringify(o)); } catch (e) { /* storage unavailable: layout still works for this page */ } };
  let st = get(), mode = ["split", "map", "read"].includes(st.mode) ? st.mode : "split", mapw = Number.isFinite(st.mapw) ? st.mapw : null;
  const bar = document.createElement("div"); bar.id = "ux-view"; bar.setAttribute("role", "group"); bar.setAttribute("aria-label", "Workspace layout");
  const mk = (m, label, tip) => { const b = document.createElement("button"); b.type = "button"; b.dataset.mode = m; b.textContent = label; b.title = tip; b.onclick = () => set(m); return b; };
  bar.append(mk("split", "Split", "Map and reading panel side by side; drag the divider to resize"), mk("map", "Map only", "Hide the reading panel"), mk("read", "Reading", "Hide the map; full-width reading"));
  const dv = document.createElement("div"); dv.id = "ux-divider"; dv.setAttribute("role", "separator"); dv.setAttribute("aria-orientation", "vertical"); dv.setAttribute("aria-label", "Resize map and reading panel (arrow keys)"); dv.tabIndex = 0;
  document.body.append(bar, dv);
  const wide = () => window.matchMedia("(min-width:821px)").matches;
  const inMapStage = () => !["understand", "welcome"].includes(B.dataset.stage || "explore");
  function clamp(x) { const r = shell.getBoundingClientRect(); return Math.max(MIN_MAP, Math.min(r.width - MIN_READ, x)); }
  function apply() {
    B.classList.toggle("view-map", mode === "map" && inMapStage()); B.classList.toggle("view-read", mode === "read" && inMapStage());
    const custom = mode === "split" && mapw != null && wide() && inMapStage() && !B.classList.contains("map-hidden");
    B.classList.toggle("has-split", custom);
    if (custom) { const w = clamp(mapw); shell.style.setProperty("--mapw", w + "px"); const r = shell.getBoundingClientRect(); dv.style.left = (r.left + w - 5) + "px"; dv.style.top = r.top + "px"; dv.style.height = r.height + "px"; dv.setAttribute("aria-valuenow", String(Math.round(w))); }
    else shell.style.removeProperty("--mapw");
    dv.hidden = !custom && !(mode === "split" && wide() && inMapStage()); bar.hidden = !inMapStage();
    if (!custom && !dv.hidden) place();
    [...bar.children].forEach(b => b.setAttribute("aria-pressed", String(b.dataset.mode === mode)));
    clearTimeout(tm); tm = setTimeout(() => { if (!dv.hidden && !B.classList.contains("has-split")) place(); window.dispatchEvent(new Event("resize")); }, 320);
  }
  let tm = null;
  function place() { const c = cv.getBoundingClientRect(), r = shell.getBoundingClientRect(); dv.style.left = (c.right - 5) + "px"; dv.style.top = r.top + "px"; dv.style.height = r.height + "px"; }
  function set(m) { mode = m; put({ mode, mapw }); apply(); }
  function dragTo(clientX) { const r = shell.getBoundingClientRect(); mapw = clamp(clientX - r.left); put({ mode, mapw }); apply(); }
  dv.addEventListener("pointerdown", e => { e.preventDefault(); dv.setPointerCapture(e.pointerId); B.classList.add("dragging"); if (mapw == null) mapw = cv.getBoundingClientRect().width;
    const mv = ev => dragTo(ev.clientX), up = () => { dv.removeEventListener("pointermove", mv); dv.removeEventListener("pointerup", up); B.classList.remove("dragging"); }; dv.addEventListener("pointermove", mv); dv.addEventListener("pointerup", up); });
  dv.addEventListener("keydown", e => { const d = e.key === "ArrowLeft" ? -40 : e.key === "ArrowRight" ? 40 : 0; if (!d) return; e.preventDefault(); if (mapw == null) mapw = cv.getBoundingClientRect().width; mapw = clamp(mapw + d); put({ mode, mapw }); apply(); });
  dv.addEventListener("dblclick", () => { mapw = null; put({ mode, mapw }); apply(); });
  new MutationObserver(apply).observe(B, { attributes: true, attributeFilter: ["data-stage", "class"] });
  window.addEventListener("resize", () => { if (mapw != null || !dv.hidden) apply(); });
  apply(); window.AeroView = { set, mode: () => mode };
})();

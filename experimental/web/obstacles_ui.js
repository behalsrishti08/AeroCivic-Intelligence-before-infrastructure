/* FAA-recorded obstacles on the 3D map. Source: the FAA Digital Obstacle File read in place on the server (POST /api/lab/obstacles). Each marker sits at the RECORD'S OWN coordinates with a line to its recorded
   above-ground height. This is a map of what the FAA has recorded; it is not a survey, not an obstruction-clearance surface, not a Part 77 evaluation and not an approval. Absence of a marker is NOT clearance. */
(function () {
  if (typeof document === "undefined" || typeof h !== "function" || typeof post !== "function") return;
  const O = window.AeroObstacles = { data: null, sel: null, on: false, err: null, busy: false, key: null }; let seq = 0;
  const pos = () => (typeof S !== "undefined" && S.sel && S.sel.lat != null) ? { lat: S.sel.lat, lon: S.sel.lon } : null;
  const ft = v => v == null ? "not recorded" : Number(v).toLocaleString() + " ft";
  O.toggle = function (on) { O.on = !!on; if (!on) { seq++; O.sel = null; if (MAP && MAP.setObstacles) MAP.setObstacles(null); O.render(); return; } O.refresh(true); };
  O.refresh = async function (force) {
    if (!O.on) return; const p = pos(); if (!p) { O.data = null; O.err = null; O.key = null; if (MAP && MAP.setObstacles) MAP.setObstacles(null); O.render(); return; }
    const key = p.lat + "," + p.lon; if (!force && key === O.key && O.data) return; const my = ++seq; O.busy = true; O.err = null; O.sel = null; O.render();
    try { const d = await post("/api/lab/obstacles", { lat: p.lat, lon: p.lon, radius_m: 3000, limit: 100 }); if (my !== seq) return; O.data = d; O.key = key; }
    catch (e) { if (my !== seq) return; O.data = null; O.err = e.message || String(e); }
    O.busy = false; if (MAP && MAP.setObstacles) MAP.setObstacles(O.data && O.data.records && O.data.records.length ? O.data.records : null, null); O.render();
  };
  O.select = function (no) {
    const r = O.data && (O.data.records || []).find(x => String(x.number) === String(no)); if (!r) return; O.sel = r;
    if (MAP && MAP.setObstacles) MAP.setObstacles(O.data.records, r.number); if (MAP && MAP.flyView) MAP.flyView(r.lat, r.lon, 700, -40, 0, 1.1); O.render();
  };
  O.render = function () {
    const box = document.getElementById("obs-panel"); if (!box) return; box.replaceChildren(); if (!O.on) return;
    if (!pos()) { box.append(h("p", { class: "small mute" }, "Choose a conceptual site on the map first; obstacles are looked up around it.")); return; }
    if (O.busy) { box.append(h("p", { class: "small mute", role: "status" }, "Looking up recorded obstacles…")); return; }
    if (O.err) { box.append(h("p", { class: "small", role: "alert" }, "Obstacles could not be loaded: " + O.err)); return; }
    const d = O.data; if (!d) return;
    if (d.status === "not_loaded") { box.append(h("p", { class: "small", role: "status" }, d.message)); return; }
    if (d.status === "none_at_point") { box.append(h("p", { class: "small", role: "status" }, `No FAA-recorded obstacles within ${d.radius_m} m of this point in the file used. That is not clearance: the file lists only known obstacles of aviation interest.`), h("p", { class: "small mute" }, `File: ${d.vintage.data_currency || "currency not stated"} · fingerprint ${d.file_sha256}`)); return; }
    const recs = d.records || [], tall = recs.reduce((m, r) => Math.max(m, r.agl_ft || 0), 0);
    box.append(h("p", { class: "small", role: "status" }, `${d.count} FAA-recorded obstacle${d.count === 1 ? "" : "s"} within ${d.radius_m} m` + (d.truncated ? ` (showing the nearest ${d.shown})` : "") + `; tallest recorded ${ft(tall)} above ground. Filled red = verified record; hollow = unverified.`),
      h("div", { class: "obs-list", role: "listbox", "aria-label": "Recorded obstacles, nearest first", style: "max-height:150px;overflow:auto;border:1px solid #d8e0ea;border-radius:7px" },
        ...recs.map(r => h("button", { class: "pbtn", role: "option", "aria-selected": String(O.sel && O.sel.number === r.number), style: "display:block;width:100%;text-align:left;border-radius:0;" + (O.sel && O.sel.number === r.number ? "background:#e8f1fb" : ""), onclick: () => O.select(r.number) },
          `${r.type || "obstacle"} · ${r.agl_ft != null ? r.agl_ft + " ft AGL" : "height n/a"} · ${r.distance_m} m · ${r.status}`))));
    if (O.sel) { const r = O.sel;
      box.append(h("div", { class: "card small", style: "margin-top:6px" }, h("strong", {}, `${r.type || "Obstacle"} (record ${r.oas}-${r.number})`),
        h("ul", { style: "margin:4px 0 0 16px;padding:0" }, ...[["Height above ground", ft(r.agl_ft)], ["Height above sea level", ft(r.amsl_ft)], ["Record status", r.status === "verified" ? "verified (O)" : r.status === "unverified" ? "unverified (U)" : r.status], ["Position", r.lat + ", " + r.lon], ["Distance from your point", r.distance_m + " m"],
          ["Lighting", r.lighting || "not recorded"], ["Horizontal / vertical accuracy", `${r.horizontal_accuracy} / ${r.vertical_accuracy}`], ["FAA study", r.faa_study || "none listed"], ["Quantity", r.quantity || "1"]].map(([k, v]) => h("li", {}, h("b", {}, k + ": "), v)))));
    }
    box.append(h("p", { class: "small mute" }, `Source: FAA Digital Obstacle File, ${d.vintage.data_currency || "currency not stated"} (fingerprint ${d.file_sha256}). ${d.caveat}`));
  };
})();

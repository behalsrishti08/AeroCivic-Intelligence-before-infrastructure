/* Pure logic for the workbench (no DOM). Tested in Node (tests/test_wb_core.js). */
(function (root) {
  "use strict";
  const FL = { lonMin: -87.7, lonMax: -79.8, latMin: 24.3, latMax: 31.1 };
  const LABELS = {
    verified_geographic: "Verified location from a cited authoritative dataset.",
    derived_measurement: "Geometric measurement computed from verified locations. Not a standard or a finding.",
    reference_marker: "Reference marker from a cited source; location not independently verified here.",
    conceptual: "CONCEPTUAL. Not a real, proposed or approved site."
  };
  const STYLE = {
    verified_geographic: { shape: "circle", fill: "#1D6FB8", stroke: "#0B2545", dash: "", legend: "Verified location (cited dataset)" },
    reference_marker: { shape: "diamond", fill: "#FFFFFF", stroke: "#134074", dash: "", legend: "Reference marker (cited source, not verified here)" },
    derived_measurement: { shape: "line", fill: "none", stroke: "#B45F06", dash: "6 4", legend: "Derived geometric measurement" },
    conceptual: { shape: "hatched", fill: "url(#hatch)", stroke: "#7A1F5C", dash: "3 2", legend: "CONCEPTUAL location (not a real or proposed site)" }
  };
  function styleFor(f) { const st = f && f.properties && f.properties.feature_status; return STYLE[st] || null; }
  function labelFor(f) { const st = f && f.properties && f.properties.feature_status; return LABELS[st] || null; }
  function renderable(f) {                       /* a feature with no status or a wrong label is never drawn */
    const p = f && f.properties; if (!p || !LABELS[p.feature_status]) return false;
    return p.display_label === LABELS[p.feature_status];
  }
  function project(lon, lat, w, h) { return [ (lon - FL.lonMin) / (FL.lonMax - FL.lonMin) * w, (FL.latMax - lat) / (FL.latMax - FL.latMin) * h ]; }
  function unproject(x, y, w, h) { return [ FL.lonMin + x / w * (FL.lonMax - FL.lonMin), FL.latMax - y / h * (FL.latMax - FL.latMin) ]; }
  function inFlorida(lon, lat) { return lon >= FL.lonMin && lon <= FL.lonMax && lat >= FL.latMin && lat <= FL.latMax; }
  function investigateBody(sel) {
    const q = String(sel.question || "").replace(/\s+/g, " ").trim();
    if (q.length < 8 || q.length > 300) return { error: "Question must be 8 to 300 characters." };
    if (!sel.jurisdiction) return { error: "Choose a jurisdiction." };
    return { body: { question: q, jurisdiction: sel.jurisdiction, planner: "heuristic" } };
  }
  function whatifBody(sel) {
    if (!(sel.lat >= -90 && sel.lat <= 90 && sel.lon >= -180 && sel.lon <= 180)) return { error: "Place a conceptual location on the map first." };
    const j = sel.jurisdictions || [], t = sel.topics || [];
    if (j.length < 1 || j.length > 3) return { error: "Choose 1 to 3 jurisdictions." };
    if (t.length < 1 || t.length > 4) return { error: "Choose 1 to 4 topics." };
    return { body: { lat: sel.lat, lon: sel.lon, jurisdictions: j, topics: t } };
  }
  const COV = {
    not_captured: ["No documents captured", "bad"], captured_retrieval_only: ["Pages retrieved; no AI run", "mute"], captured_ai_run_unfinished: ["Saved AI run unfinished", "warn"],
    captured_ai_run_finished: ["Saved AI run finished (answered or abstained)", "ok"], captured_ai_structurally_valid: ["Saved AI run with structurally valid citations", "ok"], unknown_topic: ["No matrix row", "mute"]
  };
  function covLabel(s) { return COV[s] || ["Unknown state", "mute"]; }
  const STATUS = {
    evidence_found: "Pages found to read. This is a list of provisions, not a finding.", evidence_gap: "Evidence gap: nothing captured answers this. That is not proof that no rule exists.",
    planner_invalid: "Stopped: the planner gave invalid decisions."
  };
  function statusText(s) { return STATUS[s] || "Unknown status"; }

  /* ---- facility categories, clustering, search, camera presets, site layout (pure; tested in Node) ---- */
  const CATEGORY = {
    airport: { label: "Airport", color: "#1D6FB8" }, heliport: { label: "Heliport", color: "#C2410C" }, seaplane_base: { label: "Seaplane base", color: "#0E7490" },
    glider_ultralight: { label: "Glider / ultralight / balloon", color: "#6D28D9" }, other_or_unknown: { label: "Other / unknown", color: "#64748B" }
  };
  function categoryOf(f) { const k = f && f.properties && f.properties.facility_kind; if (k === "gliderport" || k === "ultralight" || k === "balloonport") return "glider_ultralight"; return CATEGORY[k] ? k : "other_or_unknown"; }
  function clusterCell(heightM) { return heightM > 1.5e6 ? 2.2 : heightM > 7e5 ? 1.2 : heightM > 3e5 ? 0.45 : heightM > 1.2e5 ? 0.1 : heightM > 5e4 ? 0.035 : heightM > 2e4 ? 0.012 : 0; }  /* degrees; 0 = no clustering */
  function cluster(items, cell) {                 /* items: [{lon,lat,...}] -> [{lon,lat,n,items}] ; singletons stay singletons */
    if (!cell) return items.map(i => ({ lon: i.lon, lat: i.lat, n: 1, items: [i] }));
    const g = new Map();
    for (const i of items) { const k = Math.floor(i.lon / cell) + ":" + Math.floor(i.lat / cell); const c = g.get(k); if (c) c.items.push(i); else g.set(k, { items: [i] }); }
    return [...g.values()].map(c => ({ lon: c.items.reduce((a, i) => a + i.lon, 0) / c.items.length, lat: c.items.reduce((a, i) => a + i.lat, 0) / c.items.length, n: c.items.length, items: c.items }));
  }
  function search(feats, places, q, limit) {       /* identifiers first, then names, then cities */
    const t = String(q || "").trim().toLowerCase(); if (t.length < 2) return []; const out = [];
    for (const f of feats) {
      const p = f.properties || {}, id = (p.ident || "").toLowerCase(), nm = (p.name || "").toLowerCase(), ct = (p.city || "").toLowerCase(); let r = 0;
      if (id === t) r = 100; else if (id.startsWith(t)) r = 80; else if (nm.startsWith(t)) r = 70; else if (nm.includes(t)) r = 50; else if (ct === t) r = 40; else if (ct.includes(t)) r = 30;
      if (r) out.push({ r, kind: "facility", f });
    }
    for (const c of places || []) { const n = c.name.toLowerCase(); const r = n === t ? 90 : n.startsWith(t) ? 60 : n.includes(t) ? 35 : 0; if (r) out.push({ r, kind: "city", c }); }
    out.sort((a, b) => b.r - a.r); return out.slice(0, limit || 8);
  }
  const PRESETS_CAM = [  /* statewide / regional / site. Regional centres are the app's schematic jurisdiction centres and the SunTrax reference marker, not boundaries. */
    { id: "statewide", label: "Statewide", level: "statewide", lat: 27.8, lon: -83.0, range: 1250000 },
    { id: "suntrax", label: "SunTrax / Lakeland", level: "regional", lat: 28.1188, lon: -81.8339, range: 30000 },
    { id: "orlando", label: "Orlando", level: "regional", lat: 28.54, lon: -81.38, range: 40000 },
    { id: "palm_beach", label: "Palm Beach", level: "regional", lat: 26.71, lon: -80.05, range: 40000 }
  ];
  const VIZ = { show: false, electrical: false, bess: false, solar: false };   /* conceptual energy components; client-side display state only, never sent to the server as assumptions */
  function setViz(v) { Object.assign(VIZ, v || {}); }
  function siteLayout(a, ex) {                     /* meters east/north of the placed point. ex = visual exaggeration factor (1 = true size). Positions are illustrative, not a design. */
    a = Object.assign({ pads: 1, charging_units: 2, terminal: true, aircraft_class: "generic eVTOL, small" }, a || {}); ex = ex || 1; const out = [];
    const padN = Math.max(1, Math.min(4, a.pads | 0)), pads = [[0, 0], [0, 45], [0, -45], [0, 90]], lowN = padN >= 3 ? -45 : 0, cls = /medium/.test(a.aircraft_class) ? 1.25 : 1;
    for (let i = 0; i < padN; i++) out.push({ key: "pad" + i, component: "pad", file: "vertiport_pad_illustrative", e: pads[i][0] * ex, n: pads[i][1] * ex, up: 0, heading: 0, scale: ex });
    out.push({ key: "evtol", component: "evtol", file: "evtol_illustrative", e: 0, n: 0, up: 0.5 * ex, heading: 0, scale: ex * cls });
    if (a.terminal) out.push({ key: "terminal", component: "terminal", file: "terminal_conceptual", e: 70 * ex, n: 0, up: 0, heading: 90, scale: ex });
    const bays = Math.max(0, Math.min(4, Math.ceil((a.charging_units | 0) / 2)));
    for (let i = 0; i < bays; i++) out.push({ key: "charging" + i, component: "charging", file: "charging_conceptual", e: 40 * ex, n: (-10 + i * 14) * ex, up: 0, heading: 0, scale: ex });
    if (VIZ.electrical) out.push({ key: "electrical", component: "electrical", file: "electrical_conceptual", e: 106 * ex, n: -20 * ex, up: 0, heading: 0, scale: ex });
    if (VIZ.bess) out.push({ key: "bess", component: "bess", file: "bess_conceptual", e: 106 * ex, n: 0, up: 0, heading: 0, scale: ex });
    if (VIZ.solar) out.push({ key: "solar", component: "solar", file: "solar_canopy_conceptual", e: 106 * ex, n: 28 * ex, up: 0, heading: 0, scale: ex });
    out.push({ key: "ground", component: "ground_access", file: "ground_access_conceptual", e: 45 * ex, n: (lowN - 45) * ex, up: 0, heading: 0, scale: ex });
    out.push({ key: "site", component: "site_context", file: "site_context_p" + padN, e: 0, n: 0, up: 0, heading: 0, scale: ex, context: true });   /* connected site surface: taxi spine, walkways, road, lights, landscaping. Illustrative; not a component with evidence. */
    out.push({ key: "surface", component: "site_surface", file: "site_surface_p" + padN, e: 0, n: 0, up: 0, heading: 0, scale: ex, context: true, archOnly: true });   /* illustrative ground (lawn + paving), shown only in architectural mode */
    return out;
  }
  const HALF = { pad: [17.5, 17.5], evtol: [7, 5], terminal: [9, 14], charging: [6, 4], ground_access: [45, 20], electrical: [6, 4.5], bess: [8, 4], solar: [9, 5.5] };   /* rough half-extents in metres (E, N) of each model, for camera framing only */
  function layoutBounds(layout) {
    let e0 = Infinity, e1 = -Infinity, n0 = Infinity, n1 = -Infinity;
    for (const o of layout) { if (o.context) continue; const h = HALF[o.component] || [10, 10], k = o.component === "evtol" ? 1 : (o.scale || 1); e0 = Math.min(e0, o.e - h[0] * k); e1 = Math.max(e1, o.e + h[0] * k); n0 = Math.min(n0, o.n - h[1] * k); n1 = Math.max(n1, o.n + h[1] * k); }
    return { cE: (e0 + e1) / 2, cN: (n0 + n1) / 2, radius: Math.hypot(e1 - e0, n1 - n0) / 2 };
  }
  function layoutSummary(a) { a = Object.assign({ pads: 1, charging_units: 2, terminal: true }, a || {}); return `${a.pads} pad${a.pads > 1 ? "s" : ""} · ${a.charging_units} charging unit${a.charging_units === 1 ? "" : "s"} · ${a.terminal ? "terminal" : "no terminal"}`; }
  function cityLabelCount(heightM) { return heightM > 1.2e6 ? 0 : heightM > 6e5 ? 8 : heightM > 3e5 ? 30 : heightM > 3e4 ? 60 : 0; }
  const api = { CATEGORY, categoryOf, clusterCell, cluster, search, PRESETS_CAM, siteLayout, setViz, layoutBounds, layoutSummary, cityLabelCount, FL, LABELS, STYLE, styleFor, labelFor, renderable, project, unproject, inFlorida, investigateBody, whatifBody, covLabel, statusText };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.WB_CORE = api;
})(typeof window !== "undefined" ? window : globalThis);

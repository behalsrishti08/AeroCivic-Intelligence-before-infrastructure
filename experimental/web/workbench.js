"use strict";
const C = window.WB_CORE;
const S = { inv: null, graph: null, cov: null, traces: null, frontier: null, status: null, sel: { lat: null, lon: null, jurisdiction: "Palm Beach" }, lastInv: null, lastWhat: null, tab: "place", layers: { aerial: true, cats: {}, ref: true, cities: true, site: true }, assume: { aircraft_class: "generic eVTOL, small", pads: 1, charging_units: 2, terminal: true }, exag: 1, selFac: null, selComp: null, compEv: null, inspect: false, places: { labels: [] } };
function h(tag, attrs, ...kids) { const e = document.createElement(tag); for (const [k, v] of Object.entries(attrs || {})) { if (k === "onclick" || k === "onchange" || k === "oninput") e[k] = v; else if (v !== false && v != null) e.setAttribute(k, v); } for (const c of kids.flat()) if (c != null && c !== false) e.append(c.nodeType ? c : document.createTextNode(String(c))); return e; }
const chip = (t, c) => h("span", { class: "chip " + (c || "mute") }, t);
const j = async (u, o) => { const r = await fetch(u, o); const d = await r.json(); if (!r.ok) { if (r.status === 404 && /^\/api\/lab\//.test(String(u))) throw new Error("The running server is older than this page and has no " + String(u).split("?")[0] + ". Restart it (bash experimental/scripts/restart_lab.command), then reload this page."); throw new Error(d.error || ("HTTP " + r.status)); } return d; };
const post = (u, b) => j(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });

/* ---------- map adapters: Cesium when vendored, otherwise a 2D schematic with the same interface ---------- */
const FL_OUTLINE = [[-87.6,30.3],[-87.6,31.0],[-85.0,31.0],[-84.86,30.71],[-82.2,30.57],[-81.45,30.71],[-81.4,30.3],[-81.3,29.9],[-81.0,29.2],[-80.55,28.45],[-80.4,27.6],[-80.03,26.7],[-80.12,25.8],[-80.4,25.2],[-81.1,25.15],[-81.8,26.15],[-82.0,26.6],[-82.5,27.3],[-82.7,27.8],[-82.8,28.2],[-82.7,28.9],[-83.05,29.15],[-83.6,29.9],[-84.2,30.05],[-85.35,29.7],[-85.7,30.1],[-86.5,30.4],[-87.3,30.3]];
function SvgMap(el) {
  const W = 700, H = 560, ns = "http://www.w3.org/2000/svg", mk = (t, a) => { const e = document.createElementNS(ns, t); for (const [k, v] of Object.entries(a || {})) e.setAttribute(k, v); return e; };
  const svg = mk("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", height: "100%", role: "img", "aria-label": "Schematic Florida map (2D fallback; CesiumJS not installed)" });
  const defs = mk("defs"), pat = mk("pattern", { id: "hatch", width: 6, height: 6, patternUnits: "userSpaceOnUse", patternTransform: "rotate(45)" }); pat.append(mk("rect", { width: 6, height: 6, fill: "#fff" }), mk("line", { x1: 0, y1: 0, x2: 0, y2: 6, stroke: "#7A1F5C", "stroke-width": 3 })); defs.append(pat); svg.append(defs);
  const P = ([lo, la]) => C.project(lo, la, W, H).map(v => v.toFixed(1)).join(" ");
  svg.append(mk("path", { d: "M" + FL_OUTLINE.map(P).join(" L") + " Z", fill: "#EAF1FB", stroke: "#134074", "stroke-width": 2 }));
  const layer = mk("g"); svg.append(layer); el.replaceChildren(svg); let cb = null;
  svg.addEventListener("click", ev => { const r = svg.getBoundingClientRect(); const [lo, la] = C.unproject((ev.clientX - r.left) / r.width * W, (ev.clientY - r.top) / r.height * H, W, H); if (cb) cb(la, lo); });
  return {
    kind: "2D schematic fallback", onClick(f) { cb = f; },
    draw(features) {
      layer.replaceChildren();
      for (const f of features) {
        if (!C.renderable(f)) continue; const st = C.styleFor(f), g = f.geometry, t = mk("title"); t.textContent = (f.properties.name || "") + " · " + f.properties.display_label;
        if (g.type === "LineString") { const l = mk("path", { d: "M" + g.coordinates.map(P).join(" L"), fill: "none", stroke: st.stroke, "stroke-width": 2, "stroke-dasharray": st.dash }); l.append(t); layer.append(l); continue; }
        const [x, y] = P(g.coordinates).split(" ").map(Number); let s;
        if (st.shape === "diamond") s = mk("path", { d: `M${x} ${y - 7} L${x + 7} ${y} L${x} ${y + 7} L${x - 7} ${y} Z`, fill: st.fill, stroke: st.stroke, "stroke-width": 2 });
        else if (st.shape === "hatched") s = mk("circle", { cx: x, cy: y, r: 10, fill: st.fill, stroke: st.stroke, "stroke-width": 2, "stroke-dasharray": st.dash });
        else s = mk("circle", { cx: x, cy: y, r: 4, fill: st.fill, stroke: st.stroke, "stroke-width": 1.5 });
        s.append(t); layer.append(s);
      }
    }
  };
}
function cesiumStatus() {
  const d = window.__diag || { cspViolations: [], errors: [], scriptErrors: [] };
  if (window.Cesium && window.Cesium.CesiumWidget) return { state: "ready", detail: "CesiumJS " + window.Cesium.VERSION };
  if (d.cspViolations.length || d.errors.some(e => /Content Security Policy|EvalError/i.test(e.message)))
    return { state: "blocked_execution", detail: "The browser's Content-Security-Policy blocked Cesium's code: " + (d.cspViolations[0] ? d.cspViolations[0].directive + " at " + d.cspViolations[0].source + ":" + d.cspViolations[0].line : (d.errors[0] || {}).message) };
  if (d.moduleError) return d.assetStatus && d.assetStatus !== 200 ? { state: "missing_asset", detail: "vendor/cesium/index.js returned HTTP " + d.assetStatus + ". Run scripts/vendor_cesium.sh." } : { state: "script_error", detail: "Cesium module failed to load: " + d.moduleError };
  if (d.scriptErrors.length) return { state: "missing_asset", detail: "Could not load " + d.scriptErrors[0] + ". Run scripts/vendor_cesium.sh." };
  if (d.errors.length) return { state: "script_error", detail: d.errors[0].message + " (" + d.errors[0].file + ":" + d.errors[0].line + ")" };
  return { state: "missing_asset", detail: "Cesium did not define window.Cesium and no error was recorded. Check that vendor/cesium/Cesium.js exists." };
}
const Q = (lat, lon, h) => [lon, lat, h || 0];

function CesiumMap(el) {
  const Cs = window.Cesium, NATURAL = Cs.ImageryLayer.fromProviderAsync(Cs.TileMapServiceImageryProvider.fromUrl(Cs.buildModuleUrl("Assets/Textures/NaturalEarthII")));
  const widget = new Cs.CesiumWidget(el, { baseLayer: NATURAL, scene3DOnly: false, skyBox: false, requestRenderMode: true, maximumRenderTimeChange: Number.POSITIVE_INFINITY });
  { const q = +new URLSearchParams(location.search).get("res"), r = q > 0 ? q : Math.min(window.devicePixelRatio || 1, 1.5); widget.useBrowserRecommendedResolution = false; widget.resolutionScale = r; }   /* P0 perf: 1.5x cap on Retina; ?res=2 restores full device resolution */
  const scene = widget.scene, rr = () => { scene.requestRender(); setTimeout(() => scene.requestRender(), 450); }, camera = widget.camera, ctl = scene.screenSpaceCameraController, CC = s => Cs.Color.fromCssColorString(s);
  /* Zoom: Cesium's own wheel handler ignores trackpad pinch (wheel + ctrlKey) and moves very little for small trackpad deltas, so wheel/pinch are handled here (zoom factor proportional to distance; to the cursor on the regional map, to the site centre in inspection). Touch pinch stays with Cesium. */
  ctl.zoomEventTypes = [Cs.CameraEventType.RIGHT_DRAG, Cs.CameraEventType.PINCH];
  widget.canvas.addEventListener("wheel", ev => {
    ev.preventDefault();
    const dy = ev.deltaMode === 1 ? ev.deltaY * 16 : ev.deltaMode === 2 ? ev.deltaY * 100 : ev.deltaY, f = Math.exp(Math.max(-400, Math.min(400, dy)) * (ev.ctrlKey ? 0.012 : 0.0018));
    if (inspecting) { const d = Cs.Cartesian3.magnitude(camera.position), nd = Math.min(ctl.maximumZoomDistance, Math.max(ctl.minimumZoomDistance, d * f)); if (nd < d) camera.zoomIn(d - nd); else if (nd > d) camera.zoomOut(nd - d); }
    else { const hh = Math.max(15, camera.positionCartographic.height), amt = hh * (1 - f), r = widget.canvas.getBoundingClientRect(), ray = camera.getPickRay(new Cs.Cartesian2(ev.clientX - r.left, ev.clientY - r.top)); if (ray) camera.move(ray.direction, Math.max(-5e6, Math.min(amt, hh - 10))); else if (amt > 0) camera.zoomIn(amt); else camera.zoomOut(-amt); }
    rr();
  }, { passive: false });
  try { widget.clock.shouldAnimate = false; widget.clock.currentTime = Cs.JulianDate.fromIso8601("2026-06-21T17:30:00Z"); } catch (e) { }   /* fixed early-afternoon sun so models are always evenly lit */
  camera.setView({ destination: Cs.Rectangle.fromDegrees(-87.9, 24.2, -79.7, 31.3), orientation: { heading: 0, pitch: -Cs.Math.PI_OVER_TWO, roll: 0 } }); setTimeout(() => onMove(), 800);
  let obsPts = null, obsLn = null, obsLab = null;
  const fpts = scene.primitives.add(new Cs.PointPrimitiveCollection()), flabs = scene.primitives.add(new Cs.LabelCollection()), rpts = scene.primitives.add(new Cs.PointPrimitiveCollection()),
    rlabs = scene.primitives.add(new Cs.LabelCollection()), cityLabs = scene.primitives.add(new Cs.LabelCollection()), spts = scene.primitives.add(new Cs.PointPrimitiveCollection()),
    slabs = scene.primitives.add(new Cs.LabelCollection()), lines = scene.primitives.add(new Cs.PolylineCollection());
  const stats = { models_requested: 0, models_ready: 0, models_failed: [] }; let mode = "geo", fs = { cE: 0, cN: 0, cU: 3, h: 0, p: -0.6, r: 150 }, fsSite = null, anim = 0, vec = null, vlabs = null, areaLn = null; const ovl = {}; let represented = 0, clusters = 0, aerialOn = false, models = [], gen = 0, items = [], refs = [], siteKey = "", inspecting = false, aerial = null, cb = {}, lastCell = -1, lastRegion = "", cityBuilt = false;
  const AERIAL_MAX_H = 350000, depth = Number.POSITIVE_INFINITY, height = () => camera.positionCartographic.height;
  function addAerial(credit) {
    if (aerial) return aerial;
    const prov = new Cs.UrlTemplateImageryProvider({ url: "/tiles/naip/{z}/{y}/{x}", tilingScheme: new Cs.WebMercatorTilingScheme(), maximumLevel: 18, rectangle: Cs.Rectangle.fromDegrees(C.FL.lonMin, C.FL.latMin, C.FL.lonMax, C.FL.latMax), credit: new Cs.Credit(credit || "USDA/USGS The National Map (public domain)") });
    prov.errorEvent.addEventListener(e => { e.retry = false; }); aerial = scene.imageryLayers.addImageryProvider(prov); return aerial;
  }
  function centreOfView() { const c = camera.pickEllipsoid(new Cs.Cartesian2(widget.canvas.clientWidth / 2, widget.canvas.clientHeight / 2), scene.globe.ellipsoid); if (!c) return null; const g = Cs.Cartographic.fromCartesian(c); return [Cs.Math.toDegrees(g.longitude), Cs.Math.toDegrees(g.latitude)]; }
  function rebuildFacilities() {
    fpts.removeAll(); flabs.removeAll(); const hgt = height(), cell = C.clusterCell(hgt), cl = inspecting ? [] : C.cluster(items, cell); lastCell = cell;
    const cen = hgt < 14000 ? centreOfView() : null; let nl = 0; represented = cl.reduce((a, c) => a + c.n, 0), clusters = cl.filter(c => c.n > 1).length;
    for (const c of cl) {
      if (c.n === 1) {
        const f = c.items[0].f, p = f.properties, sel = S.selFac && S.selFac.properties.ident === p.ident && S.selFac.properties.name === p.name;
        fpts.add({ id: { facility: f }, position: Cs.Cartesian3.fromDegrees(c.lon, c.lat, 2), pixelSize: sel ? 14 : 9, color: CC(C.CATEGORY[c.items[0].cat].color), outlineColor: sel ? Cs.Color.YELLOW : Cs.Color.WHITE, outlineWidth: sel ? 3 : 1.5, disableDepthTestDistance: depth });
        if (cen && nl < 70 && Math.abs(c.lon - cen[0]) < 0.12 && Math.abs(c.lat - cen[1]) < 0.12) { nl++; flabs.add({ id: { facility: f }, position: Cs.Cartesian3.fromDegrees(c.lon, c.lat, 2), text: p.ident || p.name || "", font: "12px sans-serif", fillColor: Cs.Color.WHITE, outlineColor: Cs.Color.BLACK, outlineWidth: 3, style: Cs.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new Cs.Cartesian2(0, -14), disableDepthTestDistance: depth }); }
      } else {
        fpts.add({ id: { cluster: c }, position: Cs.Cartesian3.fromDegrees(c.lon, c.lat, 2), pixelSize: Math.min(34, 18 + Math.log2(c.n) * 3.2), color: CC("#0B2545").withAlpha(0.96), outlineColor: Cs.Color.WHITE, outlineWidth: 2, disableDepthTestDistance: depth });
        flabs.add({ id: { cluster: c }, position: Cs.Cartesian3.fromDegrees(c.lon, c.lat, 2), text: String(c.n), font: "bold 16px sans-serif", fillColor: Cs.Color.WHITE, outlineColor: CC("#0B2545"), outlineWidth: 0, style: Cs.LabelStyle.FILL, horizontalOrigin: Cs.HorizontalOrigin.CENTER, verticalOrigin: Cs.VerticalOrigin.CENTER, disableDepthTestDistance: depth });
      }
    }
    lastRegion = cen ? cen.map(v => v.toFixed(1)).join(",") : ""; rr();
  }
  function rebuildRefs() {
    rpts.removeAll(); rlabs.removeAll(); if (inspecting) return;
    for (const f of refs) { const [lon, lat] = f.geometry.coordinates;
      rpts.add({ id: { facility: f }, position: Cs.Cartesian3.fromDegrees(lon, lat, 3), pixelSize: 11, color: Cs.Color.WHITE, outlineColor: CC("#134074"), outlineWidth: 3, disableDepthTestDistance: depth });
      rlabs.add({ show: height() < 300000, id: { facility: f }, position: Cs.Cartesian3.fromDegrees(lon, lat, 3), text: "◇ " + (f.properties.ident || f.properties.name.replace(" (schematic city-centre marker)", "")), font: "12px sans-serif", fillColor: Cs.Color.WHITE, showBackground: true, backgroundColor: CC("#134074").withAlpha(0.85), pixelOffset: new Cs.Cartesian2(0, -20), disableDepthTestDistance: depth }); }
  }
  function buildCities(places) {
    if (cityBuilt) return; cityBuilt = true;
    (places || []).forEach((p, i) => cityLabs.add({ id: { city: p }, position: Cs.Cartesian3.fromDegrees(p.lon, p.lat, 0), text: p.name, font: "600 14px Inter, sans-serif", fillColor: CC("#FFF7D6"), outlineColor: Cs.Color.BLACK, outlineWidth: 3, style: Cs.LabelStyle.FILL_AND_OUTLINE, horizontalOrigin: Cs.HorizontalOrigin.CENTER, show: false, eyeOffset: new Cs.Cartesian3(0, 0, -50) }));
  }
  function updateRefLabels() { const on = height() < 300000 && !inspecting; for (let i = 0; i < rlabs.length; i++) rlabs.get(i).show = on; }
  function updateCities() {
    updateRefLabels(); const n = S.layers.cities && !inspecting ? C.cityLabelCount(height()) : 0, taken = [], cv = scene.canvas, W = cv.clientWidth, H = cv.clientHeight;
    for (let k = 0; k < fpts.length; k++) { const q = fpts.get(k), w = Cs.SceneTransforms.worldToWindowCoordinates(scene, q.position), r = (q.pixelSize || 10) / 2 + 4; if (w) taken.push([w.x - r, w.y - r, w.x + r, w.y + r]); }   /* markers and clusters reserve their space first, so a city name never sits on a circle */
    for (let i = 0; i < cityLabs.length; i++) {   /* list order = priority (largest first); a label is shown only if its screen box does not overlap one already shown */
      const l = cityLabs.get(i); let ok = i < n;
      if (ok) { const w = Cs.SceneTransforms.worldToWindowCoordinates(scene, l.position); ok = !!w && w.x > 0 && w.y > 0 && w.x < W && w.y < H;
        if (ok) { const bw = l.text.length * 7.2 + 10, box = [w.x - bw / 2, w.y - 14, w.x + bw / 2, w.y + 6]; ok = !taken.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1]); if (ok) taken.push(box); } }
      l.show = ok; }
    rr(); }
  function applyAerial() { if (aerial) aerial.show = mode !== "arch" && aerialOn && height() < AERIAL_MAX_H; rr(); }   /* statewide: the imagery has a rectangular edge and is dark at low zoom, so Natural Earth alone is shown */
  function onMove() {
    const c = C.clusterCell(height()), cen = height() < 14000 ? centreOfView() : null, rg = cen ? cen.map(v => v.toFixed(1)).join(",") : "";
    applyAerial(); if (c !== lastCell || rg !== lastRegion) rebuildFacilities(); updateCities(); if (cb.camera) cb.camera(height());
  }
  camera.moveEnd.addEventListener(onMove);
  function enu(lon, lat, e, n, up, headingDeg) {
    const m = Cs.Transforms.eastNorthUpToFixedFrame(Cs.Cartesian3.fromDegrees(lon, lat, 0)); const t = Cs.Matrix4.multiplyByTranslation(m, new Cs.Cartesian3(e, n, up), new Cs.Matrix4());
    return Cs.Matrix4.multiply(t, Cs.Matrix4.fromRotationTranslation(Cs.Matrix3.fromRotationZ(Cs.Math.toRadians(-headingDeg || 0))), new Cs.Matrix4());
  }
  async function addModel(o, lon, lat, g) {
    stats.models_requested++;
    try {
      const m = await Cs.Model.fromGltfAsync({ url: `/assets/${o.file}.gltf?v=4`, modelMatrix: enu(lon, lat, o.e, o.n, o.up, o.heading), scale: o.scale, id: { component: o.component, key: o.key } });
      if (g !== gen) { m.destroy(); return; } m.silhouetteColor = Cs.Color.CYAN; m.lightColor = new Cs.Cartesian3(2.3, 2.3, 2.3); m.silhouetteSize = (S.selComp === o.key) ? 3 : 0; m._key = o.key; m._arch = !!o.archOnly; m._ctx = !!o.context; m.show = !(m._arch && mode !== "arch"); m.shadows = mode === "arch" ? Cs.ShadowMode.ENABLED : Cs.ShadowMode.DISABLED; scene.primitives.add(m); models.push(m); stats.models_ready++; rr();
    } catch (e) { stats.models_failed.push(o.file + ": " + (e && e.message || e)); }
  }
  function rebuildSite(site) {
    const key = site ? [site.lat, site.lon, JSON.stringify(S.assume), S.exag].join("|") : "";
    spts.removeAll(); slabs.removeAll();
    if (site) {
      spts.add({ position: Cs.Cartesian3.fromDegrees(site.lon, site.lat, 2), pixelSize: 11, color: CC("#7A1F5C"), outlineColor: Cs.Color.WHITE, outlineWidth: 2, disableDepthTestDistance: depth });
      slabs.add({ position: Cs.Cartesian3.fromDegrees(site.lon, site.lat, 2), text: (S.exag > 1 ? `CONCEPTUAL · VISUAL EXAGGERATION ×${S.exag}, NOT TO SCALE` : "CONCEPTUAL") + " · " + C.layoutSummary(S.assume), font: "13px sans-serif", fillColor: Cs.Color.WHITE, showBackground: true, backgroundColor: CC("#7A1F5C"), pixelOffset: new Cs.Cartesian2(0, -22), disableDepthTestDistance: depth });
    }
    if (key === siteKey) return; siteKey = key; for (const m of models) scene.primitives.remove(m); models = []; const g = ++gen;
    if (site) for (const o of C.siteLayout(S.assume, S.exag)) addModel(o, site.lon, site.lat, g); rr();
  }
  new Cs.ScreenSpaceEventHandler(widget.canvas).setInputAction(m => {
    const p = scene.pick(m.position), id = p && p.id;
    if (id && id.component && /^site_/.test(id.component)) return;   /* connected site surface: illustrative context, not a component with evidence */
    if (id && id.component) return cb.component && cb.component(id.component, id.key);
    if (id && id.obstacle) return window.AeroObstacles && window.AeroObstacles.select(id.obstacle.number);   /* an FAA-recorded obstacle (a record, not a survey) */
    if (id && id.facility) return cb.facility && cb.facility(id.facility);
    if (id && id.cluster) { const c = id.cluster; const pts = c.items; const lons = pts.map(i => i.lon), lats = pts.map(i => i.lat); const r = Cs.Rectangle.fromDegrees(Math.min(...lons) - 0.01, Math.min(...lats) - 0.01, Math.max(...lons) + 0.01, Math.max(...lats) + 0.01);
      return camera.flyTo({ destination: r, duration: 1.0 }); }
    if (id && id.city) return api.flyView(id.city.lat, id.city.lon, 30000, -60);
    if (inspecting) return; const c = camera.pickEllipsoid(m.position, scene.globe.ellipsoid); if (!c || !cb.place) return; const g = Cs.Cartographic.fromCartesian(c); cb.place(Cs.Math.toDegrees(g.latitude), Cs.Math.toDegrees(g.longitude));
  }, Cs.ScreenSpaceEventType.LEFT_CLICK);
  const api = {
    kind: "CesiumJS 3D (no ion, no Google tiles)", widget, stats, onClick(f) { cb.place = f; }, on(o) { Object.assign(cb, o); },
    setPlaces(p) { buildCities(p); setTimeout(updateCities, 300); },
    setAerial(on, credit) { aerialOn = on; if (on) addAerial(credit); applyAerial(); },
    setVector(gj, on) {   /* statewide vector basemap: county outlines + names from the local Census-derived file (same origin, drawn crisp at every zoom) */
      if (!vec) { vec = scene.primitives.add(new Cs.PolylineCollection()); vlabs = scene.primitives.add(new Cs.LabelCollection()); }
      if (gj && !vec.length) { for (const f of gj.features) { const g = f.geometry, polys = g.type === "Polygon" ? [g.coordinates] : g.coordinates; let best = null;
          for (const pg of polys) { for (const ring of pg) vec.add({ positions: Cs.Cartesian3.fromDegreesArray(ring.flat()), width: 1.2, material: Cs.Material.fromType("Color", { color: CC("#1e3a5f").withAlpha(0.75) }) }); if (!best || pg[0].length > best.length) best = pg[0]; }
          const xs = best.map(c => c[0]), ys = best.map(c => c[1]), nm = String((f.properties.NAME || f.properties.BASENAME || "")).replace(/ County$/, "");
          vlabs.add({ position: Cs.Cartesian3.fromDegrees((Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2, 0), text: nm, font: "12px sans-serif", fillColor: CC("#16324f"), outlineColor: Cs.Color.WHITE, outlineWidth: 3, style: Cs.LabelStyle.FILL_AND_OUTLINE, scale: 1, distanceDisplayCondition: new Cs.DistanceDisplayCondition(25000, 1400000), translucencyByDistance: new Cs.NearFarScalar(25000, 1, 1400000, 0.6) }); } }
      vec.show = vlabs.show = !!on; rr();
    },
    setOverlay(id, url, rect, alpha) {   /* server-drawn layer image (same origin) draped on the globe; one request per view, cached by the server */
      api.removeOverlay(id); const p = Cs.SingleTileImageryProvider.fromUrl(url, { rectangle: Cs.Rectangle.fromDegrees(rect[0], rect[1], rect[2], rect[3]) });
      return p.then(pr => { const l = scene.imageryLayers.addImageryProvider(pr); l.alpha = alpha == null ? 0.7 : alpha; ovl[id] = l; rr(); return true; });
    },
    setOverlayAlpha(id, a) { if (ovl[id]) { ovl[id].alpha = a; rr(); } }, removeOverlay(id) { if (ovl[id]) { scene.imageryLayers.remove(ovl[id]); delete ovl[id]; rr(); } },
    viewRect() { const r = camera.computeViewRectangle(scene.globe.ellipsoid); return r ? [Cs.Math.toDegrees(r.west), Cs.Math.toDegrees(r.south), Cs.Math.toDegrees(r.east), Cs.Math.toDegrees(r.north)] : null; },
    drawArea(lat, lon, r, env) {   /* the queried circle, so the user can see exactly what a result covers */
      if (!areaLn) areaLn = scene.primitives.add(new Cs.PolylineCollection()); areaLn.removeAll(); if (env) { const dl = m => m / (111320 * Math.cos(lat * Math.PI / 180)), dn = m => m / 110574, pts = [[env[0], env[1]], [env[2], env[1]], [env[2], env[3]], [env[0], env[3]], [env[0], env[1]]].flatMap(([e, n]) => [lon + dl(e), lat + dn(n)]); areaLn.add({ positions: Cs.Cartesian3.fromDegreesArray(pts), width: 3, material: Cs.Material.fromType("PolylineDash", { color: CC("#0e7490"), dashLength: 10 }) }); } else if (r > 0) { const pts = []; for (let a = 0; a <= 360; a += 10) { const t = a * Math.PI / 180, dl = (r * Math.sin(t)) / (111320 * Math.cos(lat * Math.PI / 180)), dn = (r * Math.cos(t)) / 110574; pts.push(lon + dl, lat + dn); }
        areaLn.add({ positions: Cs.Cartesian3.fromDegreesArray(pts), width: 3, material: Cs.Material.fromType("Color", { color: CC("#b45309") }) }); } rr();
    },
    flyView(lat, lon, range, pitch, heading, duration) { if (inspecting) api.inspect(false); camera.flyToBoundingSphere(new Cs.BoundingSphere(Cs.Cartesian3.fromDegrees(lon, lat, 0), 1), { offset: new Cs.HeadingPitchRange(Cs.Math.toRadians(heading || 0), Cs.Math.toRadians(pitch == null ? -45 : pitch), range), duration: duration == null ? 1.6 : duration }); },
    flyRect(w, s, e, n) { if (inspecting) api.inspect(false); camera.flyTo({ destination: Cs.Rectangle.fromDegrees(w, s, e, n), duration: 1.6 }); },
    flyTo(lat, lon, range) { api.flyView(lat, lon, range || 260, -35, 0, 1.4); },
    frame(lat, lon, b, quick) {   /* b = layout bounds {cE, cN, radius} in metres: look at the centre of the whole facility from far enough to see all of it */
      const t = Cs.Transforms.eastNorthUpToFixedFrame(Cs.Cartesian3.fromDegrees(lon, lat, 0)), c = Cs.Matrix4.multiplyByPoint(t, new Cs.Cartesian3(b.cE, b.cN, 3), new Cs.Cartesian3()), tr = Cs.Transforms.eastNorthUpToFixedFrame(c), range = Math.max(70, b.radius * 2.6);
      fsSite = { lat, lon }; fs = { cE: b.cE, cN: b.cN, cU: 3, h: Cs.Math.toRadians(-35), p: Cs.Math.toRadians(-32), r: range }; ctl.maximumZoomDistance = Math.max(600, range * 4); camera.lookAtTransform(tr, new Cs.HeadingPitchRange(Cs.Math.toRadians(-35), Cs.Math.toRadians(-32), range)); rr();
    },
    inspect(on, lat, lon, b) {
      if (on) { inspecting = true; ctl.minimumZoomDistance = 6; api.frame(lat, lon, b || { cE: 20, cN: 0, radius: 60 }); }
      else { inspecting = false; camera.lookAtTransform(Cs.Matrix4.IDENTITY); ctl.minimumZoomDistance = 1; ctl.maximumZoomDistance = Number.POSITIVE_INFINITY; if (fsSite) api.flyView(fsSite.lat, fsSite.lon, 1800, -50, 0, 1.0); }
      rebuildFacilities(); rebuildRefs(); updateCities();   /* facility dots are hidden while inspecting: at this camera height they only clutter the horizon */
    },
    orbit(cmd) { const a = 0.3, r = Cs.Cartesian3.magnitude(camera.position); if (cmd === "left") camera.rotateLeft(a); else if (cmd === "right") camera.rotateRight(a); else if (cmd === "up") camera.rotateUp(a * 0.6); else if (cmd === "down") camera.rotateDown(a * 0.6); else if (cmd === "in") camera.zoomIn(Math.max(2, r * 0.25)); else if (cmd === "out") camera.zoomOut(r * 0.3); },
    isInspecting() { return inspecting; },
    setMode(m) {   /* "geo": real aerial imagery and overlays. "arch": clean illustrative ground, soft shadows, no imagery. */
      mode = m; const arch = m === "arch"; for (let i = 0; i < scene.imageryLayers.length; i++) scene.imageryLayers.get(i).show = !arch && (scene.imageryLayers.get(i) !== aerial || (aerialOn && height() < AERIAL_MAX_H));
      scene.globe.baseColor = arch ? CC("#cfd8c6") : CC("#000000"); widget.shadows = arch; if (arch) { scene.shadowMap.softShadows = true; scene.shadowMap.size = 2048; scene.shadowMap.darkness = 0.55; widget.clock.currentTime = Cs.JulianDate.fromIso8601("2026-06-21T20:15:00Z"); } else widget.clock.currentTime = Cs.JulianDate.fromIso8601("2026-06-21T17:30:00Z");
      for (const md of models) { md.show = !(md._arch && !arch); md.shadows = arch ? Cs.ShadowMode.ENABLED : Cs.ShadowMode.DISABLED; } rr(); setTimeout(rr, 300);
    },
    getMode() { return mode; },
    focus(b, range, o) {   /* smooth transition of the orbit centre, range and angles; b = {cE, cN, cU} metres from the placed point */
      if (!inspecting || !fsSite) return; const cur = { cE: fs.cE, cN: fs.cN, cU: fs.cU, h: camera.heading, p: camera.pitch, r: Cs.Cartesian3.magnitude(camera.position) }, tgt = Object.assign({ cE: b.cE, cN: b.cN, cU: b.cU == null ? 3 : b.cU, h: Cs.Math.toRadians(-35), p: Cs.Math.toRadians(-32), r: range }, o || {}), my = ++anim, t0 = performance.now(), dur = 850;
      let dh = ((tgt.h - cur.h + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
      const step = () => { if (my !== anim) return; const k = Math.min(1, (performance.now() - t0) / dur), e = k < 0.5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2, L = (a, c) => a + (c - a) * e;
        fs = { cE: L(cur.cE, tgt.cE), cN: L(cur.cN, tgt.cN), cU: L(cur.cU, tgt.cU), h: cur.h + dh * e, p: L(cur.p, tgt.p), r: L(cur.r, tgt.r) };
        const c = Cs.Matrix4.multiplyByPoint(Cs.Transforms.eastNorthUpToFixedFrame(Cs.Cartesian3.fromDegrees(fsSite.lon, fsSite.lat, 0)), new Cs.Cartesian3(fs.cE, fs.cN, fs.cU), new Cs.Cartesian3());
        camera.lookAtTransform(Cs.Transforms.eastNorthUpToFixedFrame(c), new Cs.HeadingPitchRange(fs.h, fs.p, fs.r)); rr(); if (k < 1) requestAnimationFrame(step); }; step();
    },
    setObstacles(recs, selNo) {   /* FAA-recorded obstacles: each at the RECORD'S OWN coordinates, with a vertical line to its recorded above-ground height (true scale). No clearance surface, no approval geometry. recs=null removes them. */
      if (!obsPts) { obsPts = scene.primitives.add(new Cs.PointPrimitiveCollection()); obsLn = scene.primitives.add(new Cs.PolylineCollection()); obsLab = scene.primitives.add(new Cs.LabelCollection()); }
      obsPts.removeAll(); obsLn.removeAll(); obsLab.removeAll(); if (!recs) { rr(); return; }
      const top = recs.slice().sort((x, y) => (y.agl_ft || 0) - (x.agl_ft || 0)).slice(0, 5).map(r => r.number);
      for (const r of recs) { const sel = String(r.number) === String(selNo), ver = r.status === "verified", hm = (r.agl_ft || 0) * 0.3048;
        obsPts.add({ id: { obstacle: r }, position: Cs.Cartesian3.fromDegrees(r.lon, r.lat, 1), pixelSize: sel ? 13 : 8, color: ver ? CC("#b91c1c") : CC("#ffffff"), outlineColor: sel ? CC("#111827") : CC("#b91c1c"), outlineWidth: sel ? 3 : 2, disableDepthTestDistance: Number.POSITIVE_INFINITY });
        if (hm > 0) obsLn.add({ positions: Cs.Cartesian3.fromDegreesArrayHeights([r.lon, r.lat, 0, r.lon, r.lat, hm]), width: sel ? 3 : 1.5, material: Cs.Material.fromType("Color", { color: CC(ver ? "#b91c1c" : "#7a8797").withAlpha(sel ? 1 : 0.8) }) });
        if (sel || top.includes(r.number)) obsLab.add({ position: Cs.Cartesian3.fromDegrees(r.lon, r.lat, hm + 4), text: (r.agl_ft != null ? r.agl_ft + " ft AGL" : "height n/a") + (ver ? "" : " (unverified)"), font: "12px sans-serif", fillColor: CC("#7f1d1d"), outlineColor: Cs.Color.WHITE, outlineWidth: 3, style: Cs.LabelStyle.FILL_AND_OUTLINE, pixelOffset: new Cs.Cartesian2(10, -4), disableDepthTestDistance: Number.POSITIVE_INFINITY }); }
      rr();
    },
    highlight(key) { const ks = Array.isArray(key) ? key : [key]; for (const m of models) m.silhouetteSize = ks.includes(m._key) ? 3 : 0; rr(); },
    tilesLoading() { return !scene.globe.tilesLoaded; },
    snapshot() { return { primitives: scene.primitives.length, facility_points: fpts.length, facilities_represented: represented, clusters, cluster_cell_deg: lastCell, reference_markers: rpts.length, city_labels_shown: Array.from({ length: cityLabs.length }, (_, i) => cityLabs.get(i).show).filter(Boolean).length, polylines: lines.length, models_in_scene: models.length, model_keys: models.map(m => m._key), ...stats, imageryLayers: scene.imageryLayers.length, aerial_shown: !!(aerial && aerial.show), tilesLoaded: scene.globe.tilesLoaded, camera_height_m: Math.round(height()), inspecting, frame: scene.frameState.frameNumber, canvas: [widget.canvas.width, widget.canvas.height] }; },
    draw(features) {
      items = []; refs = []; let site = null; lines.removeAll();
      for (const f of features) {
        if (!C.renderable(f)) continue; const p = f.properties, g = f.geometry, st = C.styleFor(f);
        if (g.type === "LineString") { lines.add({ positions: Cs.Cartesian3.fromDegreesArray(g.coordinates.flat()), width: 3, material: Cs.Material.fromType("PolylineDash", { color: CC(st.stroke), dashLength: 12 }) }); continue; }
        const [lon, lat] = g.coordinates;
        if (p.feature_status === "conceptual") site = { lat, lon }; else if (p.feature_status === "reference_marker") refs.push(f); else items.push({ lon, lat, f, cat: C.categoryOf(f) });
      }
      rebuildFacilities(); rebuildRefs(); rebuildSite(site); updateCities();
    }
  };
  { const d0 = api.draw; api.draw = f => { d0(f); rr(); }; const o0 = api.orbit; api.orbit = c => { o0(c); rr(); }; } return api;
}

/* ---------- state helpers ---------- */
function allFeatures() {
  const L = S.layers, base = S.inspect ? [] : ((S.inv && S.inv.features) || []).filter(f => { const st = f.properties.feature_status; if (st === "reference_marker") return L.ref; return L.cats[C.categoryOf(f)] !== false; }); const extra = [];
  if (S.sel.lat != null && L.site) extra.push({ type: "Feature", geometry: { type: "Point", coordinates: [S.sel.lon, S.sel.lat] }, properties: { name: "Conceptual location", feature_status: "conceptual", display_label: C.LABELS.conceptual, is_real_site: false } });
  if (S.lastWhat && L.site && !S.inspect) extra.push(...S.lastWhat.measurement_features);
  return base.concat(extra);
}
let MAP = null;
function redraw() { MAP.draw(allFeatures()); if (S.inspect && MAP.frame && S.sel.lat != null) { const b = C.layoutBounds(C.siteLayout(S.assume, S.exag)), k = JSON.stringify(b); if (k !== S._frameKey) { S._frameKey = k; MAP.frame(S.sel.lat, S.sel.lon, b); } } }
function setPoint(lat, lon) { if (!C.inFlorida(lon, lat)) return; setTimeout(() => window.AeroObstacles && window.AeroObstacles.refresh(), 0); S.sel.lat = +lat.toFixed(5); S.sel.lon = +lon.toFixed(5); S.lastWhat = null; S.selComp = null; S.compEv = null; S.intel = null; S.base = null; S.selFac = null; S.geo = null; S.manual = null; S.brief = null; S.sel.jurisdiction = "Unresolved"; resolveGeo(); redraw(); renderCrumb(); show("place"); if (typeof renderTools === "function" && MAP.inspect) renderTools(); }
const knownJ = j => !!(S.status && (S.status.jurisdictions || []).includes(j));
async function resolveGeo() {
  const lat = S.sel.lat, lon = S.sel.lon;
  try { const r = await post("/api/lab/resolve", { lat, lon }); if (S.sel.lat !== lat || S.sel.lon !== lon) return; S.geo = r.resolution; S.layers_reg = r.layers;
    if (!S.manual) S.sel.jurisdiction = r.resolution.status === "resolved" ? r.resolution.applicable_local && (r.resolution.doc_jurisdiction || r.resolution.applicable_local) : "Unresolved"; }
  catch (e) { S.geo = { status: "unresolved", reason: "Resolver unavailable: " + e.message, limitations: [] }; if (!S.manual) S.sel.jurisdiction = "Unresolved"; }
  S.brief = null; if (S.tab === "place" || S.tab === "stake" || S.tab === "investigate") show(S.tab);
}
function geoCard() {
  const g = S.geo, c = h("div", { class: "card small", role: "region", "aria-label": "Geographic jurisdiction" });
  if (!g) { c.append("Resolving the jurisdiction from boundary data…"); return c; }
  c.append(h("strong", {}, "Jurisdiction from boundary data "));
  if (g.status === "resolved") c.append(chip(g.unincorporated === true ? "unincorporated" : g.municipality ? "inside a municipality" : "municipality status unknown", "ok"), h("div", {}, `County: ${g.county}. Municipality: ${g.municipality || (g.unincorporated ? "none (unincorporated)" : "unknown (place boundaries not loaded)")}. Local-code area: ${g.applicable_local}.`), h("div", { class: "mute" }, g.corpus_coverage), g.also_consider && g.also_consider.length ? h("div", { class: "mute" }, "Also consider: " + g.also_consider.join(", ") + " (not evaluated).") : "");
  else c.append(chip(g.status.replace(/_/g, " "), "bad"), h("div", {}, g.reason), h("div", { class: "mute" }, "No jurisdiction is assumed and no local code is retrieved until boundary data is loaded or you choose one below with a reason."));
  if (S.manual) c.append(h("div", { class: "card" }, chip("MANUAL OVERRIDE", "warn"), ` ${S.manual.jurisdiction} chosen${g.applicable_local ? " although the point resolves to " + g.applicable_local : " (point not resolved)"}. Reason: ${S.manual.reason} `, h("button", { class: "pbtn", onclick: () => { S.manual = null; S.brief = null; S.sel.jurisdiction = g.status === "resolved" ? (g.doc_jurisdiction || g.applicable_local) : "Unresolved"; S.compEv = null; show(S.tab); } }, "Clear override")));
  else { const sel = h("select", { "aria-label": "Override jurisdiction" }, ...((S.status && S.status.jurisdictions) || []).map(n => h("option", { value: n }, n))), why = h("input", { type: "text", maxlength: 200, placeholder: "Reason for overriding (required, audited)", "aria-label": "Override reason", style: "min-width:200px" });
    c.append(h("details", {}, h("summary", {}, "Override the jurisdiction (audited)"), sel, " ", why, " ", h("button", { class: "pbtn", onclick: () => { const r = why.value.trim(); if (r.length < 8) { why.setAttribute("aria-invalid", "true"); why.placeholder = "Explain the reason (8+ characters)"; return; } S.manual = { jurisdiction: sel.value, reason: r }; S.sel.jurisdiction = sel.value; S.brief = null; S.compEv = null; show(S.tab); } }, "Apply override"))); }
  if (g.limitations && g.limitations[0]) c.append(h("div", { class: "mute" }, g.limitations[0]));
  return c;
}
function factsCard(b) {
  const c = h("div", { class: "card small" }, h("strong", {}, "Map facts at this point "), chip("not findings", "mute"));
  const facts = [...new Map(b.matrix.flatMap(r => r.geographic_facts || []).map(f => [f.layer, f])).values()];
  if (facts.length) c.append(h("ul", {}, ...facts.map(f => h("li", {}, h("strong", {}, f.title), ": ", chip(f.status.replace(/_/g, " "), f.status === "ok" ? "ok" : "mute"), f.attributes && f.attributes[0] ? h("div", { class: "kvs" }, ...Object.entries(f.attributes[0]).slice(0, 6).map(([k, v]) => h("span", { class: "kv" }, h("b", {}, k), " ", String(v)))) : "", f.verification ? h("div", { class: "mute" }, "Returned by the publisher's service; not independently verified. Applies to the queried " + ((f.scope && f.scope.kind) === "layout_envelope" ? "layout envelope" : (f.scope && f.scope.kind) === "area" ? "circle" : "point") + " only.") : "", h("div", { class: "mute" }, f.message || f.limits)))));
  else c.append(h("div", { class: "mute" }, "No layer facts loaded yet. Layers are queried lazily, one request per layer for this point."));
  c.append(h("button", { class: "pbtn", onclick: async ev => { ev.target.disabled = true; ev.target.textContent = "Querying public layers…"; try { const r = await post("/api/lab/resolve", { lat: S.sel.lat, lon: S.sel.lon, facts: true }); S.factsRaw = r.facts; } catch (e) { S.factsErr = e.message; } S.brief = null; show("stake"); } }, "Query public layers for this point"), h("span", { class: "mute" }, " (needs the server started with --geo-live; results are cached with their retrieval date)"));
  if (S.factsRaw) { const bad = S.factsRaw.filter(f => ["unavailable", "not_loaded"].includes(f.status)).length; if (bad) c.append(h("div", { class: "mute" }, `${bad} layer(s) were not available; they are gaps, not negative results.`)); }
  return c;
}
function selectFacility(f) { S.selFac = f; S.selComp = null; redraw(); show("place"); }
async function selectComponent(comp, key) {
  S.selComp = key; S.intel = { loading: true, component: comp }; S.compEv = knownJ(S.sel.jurisdiction) ? { loading: true, component: comp } : null; if (MAP.highlight) MAP.highlight(key); show("place");
  S.base = S.base || JSON.parse(JSON.stringify({ a: S.assume, j: S.sel.jurisdiction, c: undefined }));
  const body = { component: comp, location: { lat: S.sel.lat, lon: S.sel.lon }, assumptions: S.assume, before: S.base.a };
  if (S.manual) { body.jurisdiction = S.manual.jurisdiction; body.override = { reason: S.manual.reason }; }
  const intel = post("/api/lab/component_intel", body).then(r => { if (S.selComp === key) S.intel = r; }).catch(e => { if (S.selComp === key) S.intel = { error: e.message, component: comp }; });
  const local = knownJ(S.sel.jurisdiction) ? post("/api/lab/component", { component: comp, jurisdiction: S.sel.jurisdiction, assumptions: S.assume }).then(ev => { if (S.selComp === key) S.compEv = ev; }).catch(e => { if (S.selComp === key) S.compEv = { error: e.message, component: comp }; }) : Promise.resolve();
  await Promise.all([intel, local]); show("place");   /* the sections are independent: a local-code gap never replaces the SunTrax, FAA and FDOT sections */
}
function intelCard(I) {
  if (!I) return h("p", { class: "small mute" }, "Click a component in the 3D view or a button above. You will see what SunTrax, the FAA, FDOT and local government each have, are missing and should do next for that component.");
  if (I.loading) return h("p", { role: "status" }, "Gathering the four stakeholder perspectives…"); if (I.error) return h("div", { class: "card", role: "alert" }, "Could not build the component view: " + I.error);
  const w = h("div", { class: "card sel" }); w.append(h("strong", {}, I.label), " ", chip("CONCEPTUAL", "warn"), h("div", { class: "small mute" }, `${I.dimensions_note}. Jurisdiction used: ${I.jurisdiction} (${(I.jurisdiction_basis || "").replace(/_/g, " ")}). Illustrative, not engineering-validated.`));
  if (I.impact && I.impact.changed.length) w.append(h("div", { class: "card small" }, h("strong", {}, "Scenario change touches: "), I.impact.changed.join(", "), h("div", {}, ...Object.entries(I.impact.stakeholders_affected).map(([k, n]) => h("span", { class: "chip", style: `border-left:4px solid ${SCOL[k]};margin-right:4px` }, `${STK[k]}: ${n} issue${n === 1 ? "" : "s"}`))), h("div", { class: "mute" }, I.impact.basis_note)));
  for (const k of ["suntrax", "faa", "fdot", "local"]) {
    const s = I.sections[k], st = { has_evidence: ["has evidence", "ok"], identified_sources_only: ["sources identified only", "warn"], gaps_only: ["gaps only", "bad"] }[s.state];
    const li = (items, f) => h("ul", { class: "small" }, ...items.slice(0, 8).map(x => h("li", {}, ...f(x))));
    w.append(h("details", { class: "card", open: "open", style: `border-left:5px solid ${SCOL[k]}` }, h("summary", {}, h("strong", {}, STK[k]), " ", chip(...st), h("span", { class: "small mute" }, ` ${s.official_sources.length} sources · ${s.unresolved_questions.length} questions · ${s.next_actions.length} actions`)),
      h("div", { class: "small" },
        ...s.evidence_gaps.map(g => h("div", {}, chip("gap", "warn"), " " + g)),
        s.local_code_evidence.length ? h("div", {}, h("strong", {}, "Local-code pages"), li(s.local_code_evidence, e => [chip("captured", "ok"), ` ${e.doc_id} p.${e.page} (${e.matched_terms.join(", ")}) `, h("button", { class: "pbtn", onclick: ev => showPage(ev.target.parentElement, e.doc_id, e.page) }, "Show text")])) : "",
        s.official_sources.length ? h("div", {}, h("strong", {}, "Official sources"), li(s.official_sources, x => [chip(x.ingested ? "captured" : "identified", x.ingested ? "ok" : "warn"), h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.title), ": " + x.fact])) : "",
        s.map_facts.length ? h("div", {}, h("strong", {}, "Map facts at this point"), li(s.map_facts, f => [chip(f.status.replace(/_/g, " "), f.status === "ok" ? "ok" : "mute"), ` ${f.title}`, f.attributes && f.attributes[0] ? " " + JSON.stringify(f.attributes[0]) : ""])) : "",
        s.missing.length ? h("div", {}, h("strong", {}, "Missing"), li(s.missing, m => [chip("missing", "bad"), ` ${m.what}`])) : "",
        h("div", {}, h("strong", {}, "Unresolved questions"), li(s.unresolved_questions, q => [q.question])),
        s.dependencies.length ? h("div", {}, h("strong", {}, "Dependencies on other stakeholders' steps"), li(s.dependencies, d => [chip(d.basis, d.basis === "documented" ? "ok" : "mute"), ` ${d.source_label} ${d.relation.replace(/_/g, " ")} ${d.target_label}`])) : "",
        s.potential_conflicts.length ? h("div", {}, h("strong", {}, "Potential conflicts (to reconcile, not findings)"), li(s.potential_conflicts, c => [c.text])) : "",
        h("div", {}, h("strong", {}, "Suggested next actions"), li(s.next_actions, a => [a.action])))));
  }
  w.append(h("div", { class: "small mute" }, I.determination)); return w;
}
function renderCrumb() {
  const el = document.getElementById("crumb"); if (!el) return; const hgt = S._h || 2e6, placed = S.sel.lat != null, lvl = S.inspect ? 3 : hgt < 4000 && placed ? 2 : hgt < 2e5 ? 1 : 0;
  const step = (i, label, fn, dis, tip) => h("button", { "aria-current": lvl === i ? "step" : "false", disabled: dis ? "disabled" : null, title: tip, onclick: fn }, label);
  el.replaceChildren(step(0, "Statewide", () => pickPreset(C.PRESETS_CAM[0]), false, "Whole state"), h("i", {}, "›"), step(1, "Region", () => { const p = C.PRESETS_CAM.find(x => /sun/i.test(x.label)); if (S.inspect) toggleInspect(); pickPreset(p); }, false, "Regional view (SunTrax / Lakeland)"), h("i", {}, "›"),
    step(2, "Site", () => { if (S.inspect) toggleInspect(); siteView(); }, !placed, placed ? "Conceptual site" : "Place a conceptual location first"), h("i", {}, "›"), step(3, "Inspect", () => { if (!S.inspect) toggleInspect(); }, !placed, placed ? "Detailed infrastructure inspection" : "Place a conceptual location first"));
}
function pickPreset(p) { if (!MAP.flyView) return; if (p.level === "statewide" && MAP.flyRect) return MAP.flyRect(-87.9, 24.2, -79.7, 31.3); MAP.flyView(p.lat, p.lon, p.range, p.level === "statewide" ? -90 : -50, 0, 1.8); }
function siteView() { if (S.sel.lat != null && MAP.flyView) MAP.flyView(S.sel.lat, S.sel.lon, 230 * Math.max(1, S.exag), -35, 0, 1.4); }
function toggleInspect() {
  if (!MAP.inspect || S.sel.lat == null) return; S.inspect = !S.inspect; S._frameKey = JSON.stringify(C.layoutBounds(C.siteLayout(S.assume, S.exag))); MAP.inspect(S.inspect, S.sel.lat, S.sel.lon, C.layoutBounds(C.siteLayout(S.assume, S.exag))); if (MAP.setMode) MAP.setMode(S.inspect ? (S.visMode || "arch") : "geo"); document.body.classList.toggle("inspecting", S.inspect); redraw(); renderTools(); renderCrumb();
}
const CAT_ORDER = ["airport", "heliport", "seaplane_base", "glider_ultralight", "other_or_unknown"];
function renderLayers() {
  const L = S.layers, box = (label, on, fn, extra, dis) => h("label", { class: "lyr" }, h("input", Object.assign({ type: "checkbox", onchange: ev => fn(ev.target.checked) }, on ? { checked: "checked" } : {}, dis ? { disabled: "disabled" } : {})), " ", extra || "", label);
  const nAvail = S.status && S.status.imagery ? S.status.imagery.cached_tiles : 0, live = S.status && S.status.imagery && /live/.test(S.status.imagery.naip);
  const aerialOk = !!MAP.setAerial && (live || nAvail > 0);
  const counts = {}; for (const f of (S.inv.features || [])) if (f.properties.feature_status === "verified_geographic") { const k = C.categoryOf(f); counts[k] = (counts[k] || 0) + 1; }
  document.getElementById("layers").replaceChildren(h("details", Object.assign({}, (window.innerWidth || 0) >= 1150 ? { open: "open" } : {}), h("summary", {}, h("strong", {}, "Layers")),
    box("Aerial imagery (USGS)", L.aerial && aerialOk, v => { L.aerial = v; MAP.setAerial && MAP.setAerial(v, S.status.imagery && S.status.imagery.attribution); }, null, !aerialOk),
    aerialOk ? "" : h("div", { class: "small mute" }, "Aerial: no cached tiles (offline). Run with --naip."),
    h("div", { class: "small mute" }, "Facilities (colour = FAA site type)"),
    ...CAT_ORDER.filter(k => counts[k]).map(k => box(`${C.CATEGORY[k].label} (${counts[k]})`, L.cats[k] !== false, v => { L.cats[k] = v; redraw(); }, h("span", { class: "dot", style: "background:" + C.CATEGORY[k].color }))),
    box("FAA-recorded obstacles (local file)", !!L.obst, v => { L.obst = v; window.AeroObstacles && window.AeroObstacles.toggle(v); }, h("span", { class: "dot", style: "background:#b91c1c" })), h("div", { id: "obs-panel", class: "small" }),
    box("Reference markers", L.ref, v => { L.ref = v; redraw(); }, h("span", { class: "dot dia" })), box("City labels (derived)", L.cities, v => { L.cities = v; redraw(); }), box("Conceptual site and measurements", L.site, v => { L.site = v; redraw(); })));
  if (window.AeroObstacles) window.AeroObstacles.render();
}
function renderTools() {
  const t = document.getElementById("maptools"), has = S.sel.lat != null && !!MAP.inspect;
  const btn = (l, f, dis, cls) => h("button", Object.assign({ class: cls || "pbtn", onclick: f }, dis ? { disabled: "disabled" } : {}), l);
  const lg = document.getElementById("legend"); if (lg) lg.style.display = S.inspect ? "none" : "";
  const rows = S.inspect ? [] : [h("span", { class: "grp" }, h("span", { class: "gl" }, "View"), ...C.PRESETS_CAM.map(p => btn(p.label, () => pickPreset(p), !MAP.flyView)), btn("Conceptual site", siteView, !has || !MAP.flyView))];
  rows.push(h("span", { class: "grp" }, btn(S.inspect ? "Exit 3D inspection" : "Inspect site in 3D", toggleInspect, !has, "act")));
  if (S.inspect) rows.push(h("span", { class: "grp" }, h("span", { class: "gl" }, "Orbit"), ...[["◀", "left"], ["▶", "right"], ["▲", "up"], ["▼", "down"], ["＋", "in"], ["－", "out"]].map(([l, c]) => btn(l, () => MAP.orbit(c)))));
  if (S.inspect && MAP.focus) {
    const fitSite = () => MAP.focus({ cE: C.layoutBounds(C.siteLayout(S.assume, S.exag)).cE, cN: C.layoutBounds(C.siteLayout(S.assume, S.exag)).cN, cU: 3 }, Math.max(70, C.layoutBounds(C.siteLayout(S.assume, S.exag)).radius * 2.6));
    const fitComp = () => { const o = C.siteLayout(S.assume, S.exag).find(x => x.key === S.selComp); if (o) MAP.focus({ cE: o.e, cN: o.n, cU: 2 }, Math.max(28, (({ pad: 20, evtol: 12, terminal: 26, charging: 14, ground_access: 40 })[o.component] || 20) * 1.9 * Math.max(1, S.exag))); };
    rows.push(h("span", { class: "grp" }, h("span", { class: "gl" }, "Camera"), btn("Fit site", fitSite), btn("Fit selected", fitComp, !S.selComp), btn("Reset", () => { fitSite(); })));
    rows.push(h("span", { class: "grp", role: "radiogroup", "aria-label": "Visualization mode" }, h("span", { class: "gl" }, "Mode"), btn("Architectural", () => { S.visMode = "arch"; MAP.setMode("arch"); renderTools(); }, (S.visMode || "arch") === "arch"), btn("Geographic (aerial)", () => { S.visMode = "geo"; MAP.setMode("geo"); renderTools(); }, S.visMode === "geo"),
      (S.visMode || "arch") === "arch" ? chip("ILLUSTRATIVE surface, not real terrain", "warn") : chip("USGS aerial; point is conceptual", "mute")));
  }
  if (S.sel.lat != null) rows.push(h("span", { class: "grp" }, h("span", { class: "gl" }, "Scale"), btn("True size", () => { S.exag = 1; redraw(); renderTools(); }, S.exag === 1), btn("×3", () => { S.exag = 3; redraw(); renderTools(); }, S.exag === 3), S.exag > 1 ? chip("EXAGGERATED ×3: not to scale", "warn") : chip("true size (illustrative class)", "mute")));
  t.replaceChildren(...rows);
}
function renderLegend() {
  document.getElementById("legend").replaceChildren(h("span", { class: "lg" }, "Verified (cited dataset)"), h("span", { class: "lg reference_marker" }, "Reference marker"), h("span", { class: "lg derived_measurement" }, "Derived measurement"), h("span", { class: "lg conceptual" }, "CONCEPTUAL (not real)"), h("span", { class: "mute" }, "· dot colour = FAA site type · numbers = facilities grouped at this zoom"));
}
function renderSearch() {
  const inp = document.getElementById("search"), res = document.getElementById("results");
  inp.oninput = ev => {
    const r = C.search(S.inv.features, S.places.labels || [], ev.target.value, 8);
    res.replaceChildren(...r.map(x => x.kind === "facility" ? h("button", { class: "res", onclick: () => { res.replaceChildren(); const [lo, la] = x.f.geometry.coordinates; selectFacility(x.f); MAP.flyView && MAP.flyView(la, lo, 2200, -45, 0, 1.4); } },
      h("strong", {}, x.f.properties.name || x.f.properties.ident), " ", chip(x.f.properties.ident || "no id", "mute"), h("span", { class: "small mute" }, " " + (C.CATEGORY[C.categoryOf(x.f)] || {}).label + (x.f.properties.city ? " · " + x.f.properties.city : ""))) :
      h("button", { class: "res", onclick: () => { res.replaceChildren(); MAP.flyView && MAP.flyView(x.c.lat, x.c.lon, 30000, -60, 0, 1.4); } }, h("strong", {}, x.c.name), " ", chip("city label (derived)", "warn"), h("span", { class: "small mute" }, ` ${x.c.facilities} facilities`))));
  };
}
function facilityCard(f) {
  const p = f.properties, src = p.source || {}, cat = (C.CATEGORY[C.categoryOf(f)] || {}).label || p.facility_kind, ver = p.feature_status === "verified_geographic";
  return h("div", { class: "card sel" }, h("strong", {}, p.name || "(unnamed)"), " ", chip(ver ? "VERIFIED location (cited dataset)" : "REFERENCE marker (not verified here)", ver ? "ok" : "warn"), h("br"),
    h("span", { class: "small" }, [p.ident && "Identifier " + p.ident, cat, p.city && p.city + (p.county ? ", " + p.county + " County" : ""), p.use && "use code " + p.use, p.elevation_ft != null && p.elevation_ft + " ft elevation"].filter(Boolean).join(" · ")), h("br"),
    h("span", { class: "small mute" }, p.display_label), h("br"), h("span", { class: "small mute" }, `Source: ${src.id || "n/a"}, ${src.dataset_version || ""}. Licence: ${src.licence || "n/a"}${src.licence_status ? " (" + src.licence_status + ")" : ""}.`), p.note ? h("div", { class: "small" }, p.note) : "",
    h("div", {}, h("button", { class: "pbtn", onclick: () => { const [lo, la] = f.geometry.coordinates; MAP.flyView && MAP.flyView(la, lo, 1500, -45, 0, 1.2); } }, "Fly to"), " ", h("button", { class: "pbtn", onclick: () => { S.selFac = null; redraw(); show("place"); } }, "Clear")));
}
const COMP_LABEL = { pad: "Vertiport pad", evtol: "eVTOL (generic)", terminal: "Terminal", charging: "Charging bay", ground_access: "Ground access", electrical: "Electrical yard", bess: "Battery storage", solar: "Solar canopy" };
function componentList() {
  const lay = C.siteLayout(S.assume, S.exag); return h("div", {}, ...lay.filter(o => !o.context).map(o => h("button", { class: "pbtn" + (S.selComp === o.key ? " on" : ""), onclick: () => { if (MAP.highlight) MAP.highlight(o.key); selectComponent(o.component, o.key); } }, COMP_LABEL[o.component] + (/\d$/.test(o.key) ? " " + (+o.key.slice(-1) + 1) : ""))));
}
function evidenceCard(ev) {
  if (!ev) return "";
  if (ev.loading) return h("p", {}, "Looking up evidence…"); if (ev.error) return h("div", { class: "card" }, "Could not look up evidence: " + ev.error);
  const w = h("div", { class: "card sel" });
  w.append(h("strong", {}, ev.label), " ", chip("CONCEPTUAL", "warn"), h("br"), h("span", { class: "small mute" }, ev.display_label, " Size note: ", ev.dimensions_note, ". ", ev.validation, "."));
  w.append(h("h4", {}, "Authority classes that may need a source (a prompt, not a finding)"), h("table", {}, h("tr", {}, ...["Class", "Keyword on retrieved pages?"].map(x => h("th", {}, x))),
    ...ev.authority_classes.map(c => h("tr", {}, h("td", {}, c.name), h("td", {}, c.mentioned_in_retrieved_pages ? chip("mentioned: " + c.matched.join(", "), "ok") : chip("no captured mention", "bad"))))));
  w.append(h("h4", {}, `Evidence pages for ${ev.jurisdiction}`), ev.evidence_pages.length ? h("div", {}, ...ev.evidence_pages.map(e => pageCard(e))) : h("div", { class: "small" }, chip("evidence gap", "warn"), " Nothing captured for this component in this jurisdiction (" + ev.search_state + "). That is not proof that no rule exists."));
  w.append(h("h4", {}, "Missing regulatory dependencies (cited but not captured)"), ev.missing_dependencies.length ? h("div", {}, Object.entries(ev.frontier_by_tier).map(([k, v]) => chip(`${k}: ${v}`, "warn")),
    h("table", {}, h("tr", {}, ...["Cited target", "Authority tier", "Pages citing it", "Status"].map(x => h("th", {}, x))), ...ev.missing_dependencies.map(r => h("tr", {}, h("td", {}, r.target), h("td", {}, r.tier), h("td", {}, r.depends_pages), h("td", {}, chip(r.availability, "warn")))))) : h("div", { class: "small mute" }, "None found among the retrieved pages' cross-references (index completeness not claimed)."));
  w.append(h("div", { class: "small mute" }, ev.reading), h("div", { class: "small" }, h("strong", {}, "Determination: "), ev.determination)); return w;
}
function assumptionsControls() {
  const A = S.assume, num = (k, lo, hi, lab) => h("label", { class: "small" }, lab + " ", h("select", { "aria-label": lab, onchange: ev => { A[k] = +ev.target.value; S.compEv = null; S.intel = null; S.selComp = null; redraw(); show("place"); } }, ...Array.from({ length: hi - lo + 1 }, (_, i) => h("option", Object.assign({ value: lo + i }, lo + i === A[k] ? { selected: "selected" } : {}), String(lo + i)))), " ");
  return h("div", { class: "card" }, h("strong", {}, "Scenario assumptions"), " ", chip("conceptual inputs", "warn"), h("br"), num("pads", 1, 4, "Pads"), num("charging_units", 0, 8, "Charging units"),
    h("label", { class: "small" }, h("input", Object.assign({ type: "checkbox", onchange: ev => { A.terminal = ev.target.checked; S.compEv = null; S.intel = null; S.selComp = null; redraw(); show("place"); } }, A.terminal ? { checked: "checked" } : {})), " Passenger terminal "),
    h("label", { class: "small" }, "Aircraft class ", h("select", { "aria-label": "Aircraft class", onchange: ev => { A.aircraft_class = ev.target.value; S.compEv = null; } }, ...["generic eVTOL, small", "generic eVTOL, medium"].map(v => h("option", Object.assign({ value: v }, v === A.aircraft_class ? { selected: "selected" } : {}), v)))),
    h("div", { class: "small mute" }, "Assumptions steer which evidence is looked up and what is drawn. They are not design inputs and nothing is validated."));
}
function placePanel() {
  const w = h("div"); w.append(h("p", { class: "small mute" }, "Click empty map to place a ", h("strong", {}, "conceptual"), " location; click a facility, cluster, city or 3D component to select it. A conceptual location is a thinking aid, not a real or proposed site."));
  if (S.selFac) w.append(facilityCard(S.selFac));
  if (S.sel.lat == null) { w.append(regionIntel()); return w; }
  const box = h("div", { class: "card" }, h("strong", {}, `Conceptual location ${S.sel.lat}, ${S.sel.lon}`), h("br"), chip("CONCEPTUAL", "warn"), h("span", { class: "small" }, C.LABELS.conceptual)); w.append(box);
  w.append(geoCard()); w.append(assumptionsControls());
  w.append(h("h4", {}, "Infrastructure components (selectable in 3D too)"), componentList(), intelCard(S.intel), evidenceCard(S.compEv));
  const out = h("div", { class: "small" }, "Measuring…"); w.append(out);
  post("/api/lab/whatif", { lat: S.sel.lat, lon: S.sel.lon, jurisdictions: knownJ(S.sel.jurisdiction) ? [S.sel.jurisdiction] : [], topics: ["Definitions"] }).then(r => {
    S.lastWhat = r; if (MAP.draw && !S._measDrawn) { S._measDrawn = true; redraw(); S._measDrawn = false; }
    out.replaceChildren(h("h4", {}, "Nearest facilities in the inventory (geometry only)"), r.measurements.length ? h("table", {}, h("tr", {}, ...["Facility", "Kind", "Distance"].map(x => h("th", {}, x))), ...r.measurements.map(m => h("tr", {}, h("td", {}, m.name + (m.ident ? ` (${m.ident})` : "")), h("td", {}, m.facility_kind), h("td", {}, `${m.distance_km} km · ${m.distance_nm} nm · ${m.distance_ft.toLocaleString("en-US")} ft`)))) : h("p", {}, "No facilities to measure."),
      h("p", { class: "small mute" }, r.measurements.length ? "Geometric distance only. It is not a standard, a setback or a finding." : ""),
      (S.geo && S.geo.status === "resolved") ? "" : h("p", { class: "small" }, "Nearest schematic jurisdiction centre: ", h("strong", {}, r.jurisdiction_hint.jurisdiction || "none within range"), ". ", r.jurisdiction_hint.method),
      S.inv && S.inv.status === "markers_only_ntad_not_fetched" ? h("div", { class: "card" }, chip("Inventory incomplete", "warn"), " The FAA/NTAD facility list has not been loaded, so only reference markers are measured. Run ", h("code", {}, "experimental/scripts/fetch_ntad.py"), ".") : "");
  }).catch(e => out.replaceChildren("Could not measure: " + e.message));
  w.append(h("p", {}, h("button", { class: "act", onclick: () => show("investigate") }, "Investigate evidence for this place →")));
  return w;
}

function jurisSelect(sel, onch) { return h("select", { "aria-label": "Jurisdiction", onchange: ev => { onch(ev.target.value); } }, ...((S.status && S.status.jurisdictions) || Object.keys(S.cov.cells)).map(n => h("option", Object.assign({ value: n }, n === sel ? { selected: "selected" } : {}), n))); }

/* ---- Cross-Stakeholder Planning Intelligence + regional intelligence (empty-state) ---- */
const TIER = { captured: ["captured", "ok"], identified: ["identified, not ingested", "warn"], missing: ["missing", "bad"], assumption: ["assumption", "mute"], proposed_capability: ["proposed, not built", "mute"] };
const STK = { suntrax: "SunTrax", faa: "FAA", fdot: "FDOT", local: "Local gov / industry" };
function download(name, text, type) { const a = h("a", { href: URL.createObjectURL(new Blob([text], { type })), download: name }); document.body.append(a); a.click(); a.remove(); }
function regionIntel() {
  const cnt = {}; (S.inv ? S.inv.features : []).forEach(f => { if (f.properties.feature_status === "verified_geographic") { const k = C.categoryOf(f); cnt[k] = (cnt[k] || 0) + 1; } });
  const top = (S.places.labels || []).slice(0, 5), js = (S.status && (S.status.jurisdictions_with_documents || S.status.jurisdictions)) || [];
  return h("div", {}, h("div", { class: "card" }, h("strong", {}, "One platform, four stakeholders, one shared planning picture"),
      h("p", { class: "small" }, "Place a conceptual project, then open ", h("strong", {}, "Stakeholders"), " to see what SunTrax, the FAA, FDOT and local government/industry would each need to know, what evidence is captured, and what is still missing.")),
    h("div", { class: "card small" }, h("strong", {}, "Florida inventory (verified FAA/NTAD records)"), h("div", { class: "tiles" }, ...Object.keys(C.CATEGORY).filter(k => cnt[k]).slice(0, 6).map(k => h("div", { class: "tile" }, h("b", {}, String(cnt[k])), h("span", {}, C.CATEGORY[k].label)))), h("br"),
      h("strong", {}, "Most facilities in a city area: "), top.map(t => `${t.name} ${t.facilities}`).join(" · ")),
    h("div", { class: "card small" }, h("strong", {}, "Local-code evidence captured for: "), js.join(", ") || "none", h("br"), "The other jurisdictions in the picker show an evidence gap rather than a guess."),
    h("div", { class: "card" }, h("button", { class: "act", onclick: () => { const sp = C.PRESETS_CAM.find(p => /sun/i.test(p.label)); setPoint(28.10376, -81.88522); if (MAP.flyView) MAP.flyView(28.10376, -81.88522, 3000, -60); } }, "Try a conceptual site near SunTrax"), h("span", { class: "small mute" }, " (a demonstration location; not a proposed site)")));
}
async function stakeholdersPanel() {
  const w = h("div"); if (S.sel.lat == null) { w.append(h("div", { class: "card" }, "Place a conceptual location first (click empty map, or use the SunTrax button on the Site tab). The four perspectives are generated for that conceptual project."), h("button", { class: "act", onclick: () => show("place") }, "Go to Site")); return w; }
  const out = h("div", { role: "status" }, "Building the four-perspective brief…"); w.append(out);
  const key = JSON.stringify([S.sel, S.assume, S.selComp, S.manual]);
  try { if (!S.brief || S.briefKey !== key) { S.brief = await post("/api/lab/brief", { jurisdiction: S.manual ? S.manual.jurisdiction : undefined, override: S.manual ? { reason: S.manual.reason } : undefined, assumptions: S.assume, component: S.selComp ? (S.selComp.replace(/\d+$/, "") === "ground" ? "ground_access" : S.selComp.replace(/\d+$/, "")) : undefined, location: { lat: S.sel.lat, lon: S.sel.lon } }); S.briefKey = key; } } catch (e) { out.textContent = "Could not build the brief: " + e.message; return w; }
  const R = S.brief, b = R.brief; S.stkFilter = S.stkFilter || null;
  const rows = b.matrix.filter(r => !S.stkFilter || r.stakeholders.includes(S.stkFilter));
  const sw = (items) => h("ul", { class: "small" }, ...items.map(x => h("li", {}, ...x)));
  out.replaceChildren(geoCard(), factsCard(b), layerManager(), h("div", { class: "card" }, chip("CONCEPTUAL", "warn"), h("span", { class: "small" }, ` Jurisdiction used: ${b.jurisdiction}. ${b.summary.issues} issues · ${b.summary.captured_pages} captured pages · ${b.summary.identified_sources} official sources identified (not ingested) · ${b.summary.missing_items} missing items · ${b.summary.potential_interactions} potential interactions to reconcile.`),
      h("p", { class: "small mute" }, b.determination)),
    h("div", { class: "grid4", role: "group", "aria-label": "Stakeholder perspectives" }, ...Object.entries(b.perspectives).map(([k, p]) => h("button", { class: "card pers" + (S.stkFilter === k ? " on" : ""), "aria-pressed": String(S.stkFilter === k), onclick: () => { S.stkFilter = S.stkFilter === k ? null : k; show("stake"); } },
        h("strong", {}, STK[k]), h("div", { class: "small" }, p.focus), h("div", { class: "small mute" }, `${p.issues.length} issues · ${p.captured_pages} captured · ${p.missing_items} missing · ${p.open_questions} questions`)))),
    h("div", { class: "card small" }, h("strong", {}, "Download: "), ...[["Brief (HTML)", "aerocivic_planning_brief.html", R.html, "text/html"], ["Brief (Markdown)", "aerocivic_planning_brief.md", R.markdown, "text/markdown"], ["Matrix (CSV)", "aerocivic_dependency_matrix.csv", R.csv, "text/csv"], ["GeoJSON (QGIS / ArcGIS)", "aerocivic_conceptual_export.geojson", JSON.stringify(R.geojson, null, 1), "application/geo+json"], ["Full JSON", "aerocivic_brief.json", JSON.stringify(b, null, 1), "application/json"]].map(([l, n, t, ty]) => h("button", { class: "pbtn", onclick: () => download(n, t, ty) }, l)), h("div", { class: "mute" }, "The HTML brief prints cleanly (browser Print → Save as PDF).")),
    h("h4", {}, S.stkFilter ? `Dependency matrix: ${STK[S.stkFilter]} (click the card again to clear)` : "Dependency matrix (all four perspectives)"),
    ...rows.map(r => h("details", { class: "card" }, h("summary", {}, h("strong", {}, r.issue), " ", ...r.stakeholders.map(s => chip(STK[s], "mute"))),
      h("div", { class: "small" }, h("div", {}, h("strong", {}, "Evidence")), sw([
        ...r.captured_evidence.map(e => [chip(e.relevance === "supporting" ? "supporting" : "contextual", e.relevance === "supporting" ? "ok" : "warn"), `${e.doc_id} p.${e.page} (${e.matched_terms.join(", ")}) `, h("button", { class: "pbtn", onclick: ev => showPage(ev.target.parentElement, e.doc_id, e.page) }, "Show captured text")]),
        ...r.identified_sources.map(s => [chip(...TIER.identified), h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, s.title), ": " + s.fact + (s.note ? " [" + s.note + "]" : "")]),
        ...r.missing_evidence.map(m => [chip(...TIER.missing), m.what]), ...r.assumptions.map(a => [chip(...TIER.assumption), a.what]), ...r.proposed_capabilities.map(p => [chip(...TIER.proposed_capability), p.what])]),
        h("div", {}, h("strong", {}, "Unresolved questions")), sw(r.unresolved_questions.map(q => [q])),
        h("div", {}, h("strong", {}, "Potential interactions to reconcile "), h("span", { class: "mute" }, "(prompts, not findings)")), sw(r.potential_interactions.filter(p => p.tier === "potential_interaction").map(p => [p.text])),
        h("div", {}, h("strong", {}, "Suggested next actions")), sw(r.next_actions.map(a => [a]))))));
  S.briefComp = S.selComp ? (S.selComp.replace(/\d+$/, "") === "ground" ? "ground_access" : S.selComp.replace(/\d+$/, "")) : undefined;
  const cs = h("div"); out.append(cs); coordinationSection(cs);
  return w;
}

const SCOL = { suntrax: "#c2410c", faa: "#1d4ed8", fdot: "#047857", local: "#7c3aed" }, BASISDASH = { documented: "", derived: "6 3", hypothesis: "2 3" };
function graphSvg(g) {
  const iss = g.nodes.filter(n => n.kind === "issue"), W = 700, cols = 4, rowH = 74, H = 60 + Math.ceil(iss.length / cols) * rowH + 10, pos = {};
  iss.forEach((n, i) => { pos[n.id] = [60 + (i % cols) * 190 + (Math.floor(i / cols) % 2 ? 40 : 0), 70 + Math.floor(i / cols) * rowH]; });
  const NS = "http://www.w3.org/2000/svg", el = (t, a, ...k) => { const e = document.createElementNS(NS, t); for (const [x, y] of Object.entries(a || {})) e.setAttribute(x, y); e.append(...k); return e; };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Cross-stakeholder dependency graph: issues, stakeholder involvement and sequence links", style: "width:100%;height:auto;background:#f8fafc;border-radius:8px" });
  svg.append(el("defs", {}, el("marker", { id: "ar", markerWidth: 8, markerHeight: 8, refX: 7, refY: 4, orient: "auto" }, el("path", { d: "M0,0 L8,4 L0,8 z", fill: "#334155" }))));
  Object.keys(SCOL).forEach((k, i) => { svg.append(el("circle", { cx: 40 + i * 150, cy: 18, r: 7, fill: SCOL[k] }), el("text", { x: 52 + i * 150, y: 22, "font-size": 12, fill: "#0f172a" }, STK[k])); });
  for (const e of g.edges) { if (e.relation === "involved_in") continue; const a = pos[e.source], b = pos[e.target]; if (!a || !b) continue;
    const l = el("line", { x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: "#334155", "stroke-width": e.basis === "documented" ? 2.4 : 1.4, "stroke-dasharray": BASISDASH[e.basis], "marker-end": "url(#ar)", opacity: .75 }); l.append(el("title", {}, `${e.source} ${e.relation} ${e.target} (${e.basis}): ${e.why || ""}`)); svg.append(l); }
  for (const n of iss) { const [x, y] = pos[n.id], st = Object.keys(SCOL).filter(k => (S.brief.brief.matrix.find(r => r.id === n.id) || { stakeholders: [] }).stakeholders.includes(k));
    const g2 = el("g", {}, el("rect", { x: x - 52, y: y - 17, width: 104, height: 34, rx: 8, fill: "#fff", stroke: n.unresolved ? "#b45309" : "#64748b", "stroke-width": 1.5 }), el("text", { x: x, y: y + 1, "text-anchor": "middle", "font-size": 10.5, fill: "#0f172a" }, n.label.length > 22 ? n.label.slice(0, 21) + "…" : n.label));
    st.forEach((k, i) => g2.append(el("circle", { cx: x - 30 + i * 20, cy: y + 11, r: 4.5, fill: SCOL[k] }))); g2.append(el("title", {}, `${n.label}: ${n.evidence_counts.captured} captured, ${n.evidence_counts.identified} identified, ${n.evidence_counts.missing} missing, ${n.unresolved} open questions`)); svg.append(g2); }
  return svg;
}
async function coordinationSection(host) {
  const sc = { jurisdiction: S.manual ? S.manual.jurisdiction : undefined, override: S.manual ? { reason: S.manual.reason } : undefined, assumptions: S.assume, component: S.briefComp, location: { lat: S.sel.lat, lon: S.sel.lon } };
  S.base = S.base || JSON.parse(JSON.stringify({ a: S.assume, j: S.sel.jurisdiction, c: S.briefComp }));
  let C; try { C = await post("/api/lab/coordination", Object.assign({}, sc, { before: S.base.a, jurisdiction_before: S.base.j, component_before: S.base.c })); } catch (e) { host.append(h("div", { class: "card" }, "Coordination view unavailable: " + e.message)); return; }
  const imp = C.impact, sec = [], say = m => host.append(h("div", { role: "alert", class: "card small" }, m));
  sec.push(h("h4", {}, "How one change ripples across stakeholders"), h("div", { class: "card small" }, imp && imp.changed.length ? [h("strong", {}, "Changed since baseline: "), imp.changed.join(", "), h("div", { class: "small mute" }, imp.basis_note), ...imp.issues_touched.map(i => h("div", {}, h("strong", {}, i.issue + " "), ...i.stakeholders.map(s => chip(STK[s], "mute")), h("div", { class: "mute" }, i.reasons.map(r => `${r.change}: ${r.from_} → ${r.to} (${r.basis}). ${r.why}`).join(" ")), h("div", { class: "mute" }, "New question: " + (i.new_questions[0] || "—"))))] : "Change an assumption (Investigate tab) or the jurisdiction, then return here to see which issues and stakeholders it touches. Baseline = the scenario when this tab was first opened.", h("div", {}, h("button", { class: "pbtn", onclick: () => { S.base = null; show("stake"); } }, "Use current scenario as baseline"))));
  sec.push(h("h4", {}, "Cross-stakeholder dependency graph"), h("div", { class: "card" }, graphSvg(C.graph), h("div", { class: "small mute" }, `${C.graph.counts.edges - C.graph.nodes.filter(n => n.kind === "issue").length * 0} links shown by relation. Solid = documented by an identified source; dashed = derived from evidence/gaps; dotted = our hypothesis (a prompt, not a finding). Dots show which stakeholders are involved. ${C.graph.reading}`)));
  sec.push(h("h4", {}, "Potential conflicts and gaps (to reconcile; not findings)"), ...C.conflicts.map(c => h("div", { class: "card small" }, chip(c.evidence_backed ? "evidence-backed" : "prompt", c.evidence_backed ? "ok" : "warn"), " ", chip(c.basis, "mute"), " ", h("span", {}, c.text), h("div", { class: "mute" }, "Limits: " + c.limits), c.next ? h("div", {}, "Next: " + c.next) : "", ...(c.sources || []).map(x => h("div", {}, h("a", { href: x.url, target: "_blank", rel: "noopener noreferrer" }, x.title))))));
  sec.push(h("h4", {}, "Shared action register"), h("div", { class: "card small" }, h("div", { class: "mute" }, "Suggested stakeholder categories only; nobody has been assigned or contacted. Save an investigation to track status, review and an audit trail."),
    h("ul", {}, ...C.actions.slice(0, 40).map(a => h("li", {}, a.action, " ", h("span", { class: "mute" }, "(" + a.suggested_categories.join(" · ") + ")")))),
    h("div", {}, h("input", { id: "invname", "aria-label": "Investigation name", placeholder: "Name this investigation", maxlength: 80, style: "padding:5px;margin-right:6px" }), h("button", { class: "act", onclick: async () => { const n = document.getElementById("invname").value.trim(); if (!n) return; try { const d = await post("/api/lab/investigations/save", Object.assign({ name: n }, sc)); S.msg = `Saved "${d.name}" (${d.id}) to this computer.`; show("stake"); } catch (e) { say(e.message); } } }, "Save investigation"), S.msg ? h("span", { class: "small", role: "status" }, " " + S.msg) : "")));
  const list = (await post("/api/lab/investigations/list", { })).investigations; const inv = h("div", { class: "card small" });
  if (!list.length) inv.append("No saved investigations yet."); else { inv.append(h("div", {}, h("strong", {}, "Saved investigations")), ...list.map(i => h("div", {}, `${i.name} · ${i.jurisdiction} · ${i.actions} actions · review: ${i.human_review} `, h("button", { class: "pbtn", onclick: async () => { const r = await post("/api/lab/investigations/open", { id: i.id }), d = r.investigation; const box = h("div", { class: "card" }, h("strong", {}, d.name), h("div", { class: "mute", id: "auditline-" + d.id }, `Audit chain ${r.audit_verified.ok ? "verified (" + r.audit_verified.events + " events)" : "BROKEN"}. ${d.note}`), ...d.actions.slice(0, 12).map(a => h("div", {}, a.action.slice(0, 90), " ", h("select", { "aria-label": "status", onchange: async e => { await post("/api/lab/investigations/review", { id: d.id, action_id: a.id, status: e.target.value, review: "reviewed", reviewer: "" }).then(rr => { const el = document.getElementById("auditline-" + d.id); if (el) el.textContent = `Audit chain ${rr.audit_verified.ok ? "verified (" + rr.audit_verified.events + " events)" : "BROKEN"}. ${rr.investigation.note}`; }); } }, ...["open", "in_discussion", "done", "not_applicable"].map(v => h("option", { value: v, selected: v === a.status }, v)))))); inv.append(box); } }, "Open"), h("label", { class: "mute" }, " compare ", h("input", { type: "checkbox", class: "cmp", value: i.id })))), h("button", { class: "pbtn", onclick: async () => { const ids = [...document.querySelectorAll(".cmp:checked")].map(x => x.value); if (ids.length !== 2) { say("Tick exactly two investigations."); return; } const c = await post("/api/lab/investigations/compare", { a: ids[0], b: ids[1] }); inv.append(h("pre", { class: "small", style: "white-space:pre-wrap" }, JSON.stringify({ scenario_changes: c.scenario_changes, issue_differences: c.issue_differences }, null, 1))); } }, "Compare ticked")); }
  sec.push(inv);
  const box = h("div", { class: "card small", "aria-live": "polite" }, h("strong", {}, "Decision impact brief"), h("div", { class: "mute" }, "Walks baseline → changed assumption → affected stakeholders → real evidence re-search → conflicts → action register. No model call; lists what moved and what a human must check."));
  box.append(h("button", { class: "act", onclick: async () => {
    const out = box.querySelector(".imp") || box.appendChild(h("div", { class: "imp" })); out.replaceChildren("Running…");
    try { const d = await post("/api/lab/impact", { jurisdiction: sc.jurisdiction, override: sc.override, location: sc.location, before: S.base.a, after: S.assume, jurisdiction_before: S.base.j }), r = d.impact;
      const A0 = r.baseline.assumptions, A1 = r.after.assumptions, cmp = h("table", { "aria-label": "Before and after scenario" }, h("tr", {}, ...["Assumption", "Before", "After"].map(x => h("th", {}, x))), ...Object.keys(A1).map(k => h("tr", { class: A0[k] !== A1[k] ? "chg" : "" }, h("td", {}, k), h("td", {}, String(A0[k])), h("td", {}, A0[k] !== A1[k] ? h("strong", {}, String(A1[k])) : String(A1[k])))));
      out.replaceChildren(cmp, h("div", {}, `Jurisdiction used: ${r.jurisdiction}. ${r.changed.length ? r.changed.map(c => `${c.key}: ${c.from_} → ${c.to}`).join("; ") : "No assumption changed yet: change pads, charging or terminal, then run again."}`),
        ...r.findings.map(f => h("div", { class: "card" }, h("strong", {}, f.issue + " "), ...f.stakeholders.map(x => chip(STK[x], "mute")), chip(f.basis, "mute"), h("div", {}, f.why_it_matters), h("div", { class: "mute" }, `Evidence before → after: ${f.evidence_before ? f.evidence_before.captured : "–"} → ${f.evidence_after.captured} captured pages; ${f.evidence_after.identified} identified sources`), h("div", { class: "warn" }, "Human review: " + f.review_flags.join("; ")))),
        ...Object.entries(r.reinvestigation).map(([k, v]) => h("div", { class: "mute" }, `Re-search for ${k}: ${v.status}, ${v.pages.length} page(s), ${v.steps} step(s), ${v.llm_calls} model call(s)` + (v.reason ? ". " + v.reason : ""))),
        h("div", {}, h("button", { class: "pbtn", onclick: () => download("decision_impact.md", d.markdown, "text/markdown") }, "Markdown"), " ", h("button", { class: "pbtn", onclick: () => download("decision_impact.html", d.html, "text/html") }, "HTML"), " ", h("button", { class: "pbtn", onclick: () => download("decision_impact_actions.csv", d.csv, "text/csv") }, "CSV"), " ", h("button", { class: "pbtn", onclick: () => download("decision_impact.json", JSON.stringify(r, null, 1), "application/json") }, "JSON")));
    } catch (e) { out.replaceChildren(h("div", { role: "alert" }, "Impact brief unavailable: " + e.message)); } } }, "Run decision impact brief"));
  const rb = h("div", { class: "card small", "aria-live": "polite" }, h("strong", {}, "Regulatory change: current vs proposed FAA guidance"), h("div", { class: "mute" }, "Shows which issues rely on guidance a DRAFT would replace. Draft is not a requirement; no provision-level comparison until both texts are ingested."));
  rb.append(h("button", { class: "act", onclick: async () => { const out = rb.querySelector(".reg") || rb.appendChild(h("div", { class: "reg" })); out.replaceChildren("Running…");
    try { const d = await post("/api/lab/regulatory_change", { jurisdiction: sc.jurisdiction, override: sc.override, location: sc.location }), r = d.regulatory;
      out.replaceChildren(...r.findings.map(f => h("div", { class: "card" }, h("strong", {}, f.issue + " "), chip("current: " + f.evidence.current.status, "ok"), chip("draft: not a requirement", "warn"), h("div", {}, f.what_changed), h("div", { class: "mute" }, "Investigate: " + f.investigate.map(i => i.stakeholder).join("; ")), h("div", { class: "mute" }, "Unresolved: " + f.unresolved_dependencies.slice(0, 3).join(" · ")), h("div", {}, "Next: " + f.next_actions[0]))), h("button", { class: "pbtn", onclick: () => download("regulatory_change.md", d.markdown, "text/markdown") }, "Markdown"), " ", h("button", { class: "pbtn", onclick: () => download("regulatory_change.json", JSON.stringify(r, null, 1), "application/json") }, "JSON"));
    } catch (e) { out.replaceChildren(h("div", { role: "alert" }, "Regulatory comparison unavailable: " + e.message)); } } }, "Compare current vs draft guidance"));
  sec.splice(1, 0, box, rb); host.append(...sec);
}

function renderStkBar() {
  const bar = document.getElementById("stkbar"); if (!bar) return;
  const R = { suntrax: "research & test", faa: "federal aviation", fdot: "state transport", local: "local gov & industry" };
  bar.replaceChildren(...["suntrax", "faa", "fdot", "local"].map(k => h("button", { style: "--c:" + SCOL[k], "aria-pressed": String(S.stkFilter === k && S.tab === "stake"), title: "Show what " + STK[k] + " needs to know", onclick: () => { S.stkFilter = S.stkFilter === k && S.tab === "stake" ? null : k; show("stake"); } }, h("strong", {}, k === "local" ? "Local" : STK[k]), h("small", {}, R[k]))));
}
function showPage(host, doc, page) { if (host.querySelector(".pg")) { host.querySelector(".pg").remove(); return; } const d = h("div", { class: "pg small card" }, "Loading…"); host.append(d); j(`/api/lab/page?doc=${encodeURIComponent(doc)}&page=${page}`).then(r => d.textContent = r.text + (r.truncated ? " …" : "")).catch(e => d.textContent = e.message); }

const WF = [["Explore", "Place a site, resolve its jurisdiction, query map layers", ["demo", "place", "stake", "whatif", "coverage"]], ["Design", "Compare conceptual layouts", ["scn"]], ["Investigate", "Run evidence-grounded investigations", ["investigate", "agent", "evid"]], ["Coordinate", "Stakeholder dependencies", ["igraph", "graph"]], ["Review & Export", "Overview, trace, brief export", ["dash", "trace"]]];
const TABS = [["demo", "Guided demo"], ["place", "Site"], ["dash", "Overview"], ["stake", "Stakeholders & layers"], ["scn", "Scenarios"], ["igraph", "Intel graph"], ["evid", "Evidence"], ["investigate", "Investigate"], ["agent", "Agent"], ["whatif", "What-if"], ["coverage", "Coverage"], ["graph", "Corpus graph"], ["trace", "Trace"]];
const LAZY = { cov: "/data/coverage.json", graph: "/data/graph.json", traces: "/data/traces.json", frontier: "/data/frontier.json" }, NEED = { whatif: ["cov"], coverage: ["cov", "frontier"], graph: ["graph"], trace: ["traces"] }, pend = {};
const lazy = k => S[k] ? Promise.resolve(S[k]) : (pend[k] = pend[k] || j(LAZY[k]).then(d => (S[k] = d)).catch(e => { delete pend[k]; throw e; }));
let showSeq = 0;
async function show(t) {
  const need = (NEED[t] || []).filter(k => !S[k]);
  if (need.length) { S.tab = t; document.getElementById("body").replaceChildren(h("div", { class: "card small", role: "status" }, "Loading " + t + " data…")); try { await Promise.all(need.map(lazy)); } catch (e) { document.getElementById("body").replaceChildren(h("div", { class: "card" }, "Could not load data: " + e.message)); return; } if (S.tab !== t) return; }
  S.tab = t; renderStkBar(); const tabs = document.getElementById("tabs"), wi = Math.max(0, WF.findIndex(w => w[2].includes(t))); S.wfLast = S.wfLast || {}; S.wfLast[wi] = t;
  tabs.replaceChildren(...WF.map(([l, d, ks], i) => h("button", { role: "tab", class: "navb", "aria-selected": String(i === wi), title: l + ": " + d, onclick: () => show(S.wfLast[i] || ks[0]) }, h("span", { class: "ni" }, String(i + 1)), h("span", {}, l))));
  const sub = h("div", { class: "subnav", role: "tablist", "aria-label": WF[wi][0] + " views" }, ...WF[wi][2].map(k => h("button", { role: "tab", class: "subb", "aria-selected": String(k === t), onclick: () => show(k) }, (TABS.find(x => x[0] === k) || [k, k])[1])));
  const body = document.getElementById("body"), p = PANELS[t](); if (p && p.then) { body.replaceChildren(sub, h("div", { class: "card small skel", role: "status" }, "Loading…")); const my = ++showSeq; p.then(el => { if (my === showSeq && S.tab === t) body.replaceChildren(sub, el); }); } else { showSeq++; body.replaceChildren(sub, p); }
}

const PRESETS = [["Definition of heliport or vertiport", "Explicit definition of heliport or vertiport"], ["Where allowed", "Zoning districts mentioning heliports or vertiports"], ["Permitted vs conditional", "Permitted versus conditional use of heliports"], ["Noise", "Noise standards for aviation facilities"], ["State and federal approvals", "FAA or state approval for heliports"]];
function investigatePanel() {
  const w = h("div"), q = h("input", { type: "text", maxlength: 300, "aria-label": "Question", value: PRESETS[0][1] }), res = h("div");
  w.append(h("p", { class: "small mute" }, "Jurisdiction: ", h("strong", {}, S.sel.jurisdiction), S.sel.lat != null ? ` (from boundary data or your audited override, for the placed location ${S.sel.lat}, ${S.sel.lon})` : ""), q,
    h("p", {}, ...PRESETS.map(([l, t]) => h("button", { class: "chip mute", style: "cursor:pointer;background:#fff", onclick: () => { q.value = t; } }, l))),
    h("p", {}, h("button", { class: "act", id: "runinv", onclick: run }, "Run investigation"), " ", chip("Planner: deterministic rules, no AI model", "mute"), " ", h("button", { class: "act", disabled: "disabled", title: "Needs an approved budget" }, "Model-driven planner (disabled: not approved)")), res);
  async function run() {
    const v = C.investigateBody({ question: q.value, jurisdiction: S.sel.jurisdiction }); if (v.error) { res.replaceChildren(h("div", { class: "card" }, v.error)); return; }
    if (S.sel.lat != null) { v.body.context = { location: { lat: S.sel.lat, lon: S.sel.lon } }; if (S.manual) { v.body.jurisdiction = S.manual.jurisdiction; v.body.override = { reason: S.manual.reason }; } else delete v.body.jurisdiction; }
    res.replaceChildren("Running…");
    try { const r = await post("/api/lab/investigate", v.body); S.lastInv = r; res.replaceChildren(renderInv(r)); } catch (e) { res.replaceChildren(h("div", { class: "card" }, "Could not run: " + e.message)); }
  }
  if (S.lastInv) res.append(renderInv(S.lastInv)); return w;
}
function renderInv(r) {
  const w = h("div"); w.append(h("div", { class: "card" }, chip(r.status === "evidence_found" ? "Pages found" : "Evidence gap", r.status === "evidence_found" ? "ok" : "warn"), chip(`${r.llm_calls} model calls · $${r.cost_usd_settled.toFixed(2)}`, "mute"), chip("engine: " + r.engine, "mute"), chip("not human reviewed", "warn"), h("div", { class: "small" }, C.statusText(r.status)), h("div", { class: "small mute" }, r.determination)));
  w.append(h("h4", {}, "What the investigator did (recorded events)"), traceTable(r.trace));
  if (r.gaps.length) w.append(h("h4", {}, "Evidence gaps"), ...r.gaps.map(g => h("div", { class: "card small" }, chip(g.code, "warn"), " ", typeof g.detail === "string" ? g.detail : JSON.stringify(g.detail))));
  if (r.frontier) w.append(frontierCard(r.frontier, "Evidence frontier: provisions these pages point to that we have NOT captured"));
  if (r.evidence_pages.length) w.append(h("h4", {}, "Pages to read"), ...r.evidence_pages.map(e => pageCard(e)));
  return w;
}
function frontierCard(f, title) {
  const rows = f.read_next || f.capture_next || [];
  return h("div", {}, h("h4", {}, title), h("div", {}, Object.entries(f.by_tier || {}).map(([k, v]) => chip(`${k}: ${v}`, "warn"))),
    h("table", {}, h("tr", {}, ...["Cited target", "Authority tier", "Pages citing it", "Status"].map(x => h("th", {}, x))), ...rows.map(r => h("tr", {}, h("td", {}, r.target), h("td", {}, r.tier), h("td", {}, r.depends_pages), h("td", {}, r.availability === "external_not_captured" ? "outside corpus (statute or regulation)" : "not captured")))),
    h("p", { class: "small mute" }, f.meaning, " Index completeness: ", f.completeness, "."), h("p", { class: "small mute" }, "Scope: computed from the frozen Palm Beach cross-reference index. Documents ingested later (Lakeland Ch. 14, FDOT Guidebook and Business Plan, FAA EB 105A, NASA vertiport paper) are not in this index, so their captures and gaps are not reflected here."));
}
function pageCard(e) {
  const card = h("div", { class: "card small" }, h("strong", {}, `${e.doc_id}, page ${e.page}`), " ", chip("terms: " + e.matched_terms.join(", "), "mute")), box = h("div");
  card.append(h("div", {}, h("a", { href: "#", onclick: async ev => { ev.preventDefault(); if (box.firstChild) { box.replaceChildren(); return; } try { const p = await j(`/api/lab/page?doc=${encodeURIComponent(e.doc_id)}&page=${e.page}`); box.replaceChildren(h("div", { style: "max-height:200px;overflow:auto;border:1px solid #C9D6E6;padding:6px;background:#fff" }, p.text)); } catch (x) { box.replaceChildren("Unavailable: " + x.message); } } }, "Show captured text")), box); return card;
}
function traceTable(ev) {
  return h("table", {}, h("tr", {}, ...["#", "Node", "Tool", "Input hash", "Output hash", "ms", "Error"].map(x => h("th", {}, x))), ...ev.map(e => h("tr", {}, h("td", {}, e.seq), h("td", {}, e.node), h("td", {}, e.tool), h("td", {}, h("code", {}, e.input_sha256.slice(0, 8))), h("td", {}, h("code", {}, e.output_sha256.slice(0, 8))), h("td", {}, e.duration_ms), h("td", {}, e.error || ""))));
}
function whatifPanel() {
  const w = h("div"), J = Object.keys(S.cov.cells), T = S.cov.topics, pj = new Set(["Palm Beach", "Orlando"]), pt = new Set(["Definitions", "Noise"]), res = h("div");
  const boxes = (names, set, lim) => h("div", {}, ...names.map(n => h("label", { style: "margin-right:12px;white-space:nowrap" }, h("input", Object.assign({ type: "checkbox", onchange: ev => { ev.target.checked ? set.add(n) : set.delete(n); } }, set.has(n) ? { checked: "checked" } : {})), " " + n)));
  w.append(h("p", { class: "small mute" }, "Compare what the corpus holds for a conceptual location across jurisdictions and topics. Output is geometry plus pages to read. There is no pass/fail, score or ranking."), h("strong", {}, "Jurisdictions (1 to 3)"), boxes(J, pj), h("strong", {}, "Topics (1 to 4)"), boxes(T, pt),
    h("p", {}, h("button", { class: "act", onclick: async () => { const v = C.whatifBody({ lat: S.sel.lat, lon: S.sel.lon, jurisdictions: [...pj], topics: [...pt] }); if (v.error) { res.replaceChildren(h("div", { class: "card" }, v.error)); return; } try { const r = await post("/api/lab/whatif", v.body); S.lastWhat = r; redraw(); res.replaceChildren(renderWhat(r)); } catch (e) { res.replaceChildren(h("div", { class: "card" }, e.message)); } } }, "Compare evidence")), res);
  return w;
}
function renderWhat(r) {
  return h("div", {}, h("div", { class: "card small" }, chip("CONCEPTUAL", "warn"), r.marker.properties.display_label), h("table", {}, h("tr", {}, ...["Jurisdiction", "Topic", "Coverage", "Pages to read"].map(x => h("th", {}, x))),
    ...r.comparison.map(c => { const [l, k] = C.covLabel(c.coverage_state); return h("tr", {}, h("td", {}, c.jurisdiction), h("td", {}, c.topic), h("td", {}, chip(l, k)), h("td", {}, c.pages.length ? c.pages.map(p => `${p.doc_id} p.${p.page}`).join("; ") : (c.search_state === "no_documents_captured" ? "None: no documents captured" : "None found"))); })), h("p", { class: "small mute" }, r.determination));
}
function coveragePanel() {
  const m = S.cov; return h("div", {}, h("p", { class: "small mute" }, "What our corpus and saved runs hold. Not a measure of whether a jurisdiction's rules are covered, and not a compliance finding."), h("table", {}, h("tr", {}, h("th", {}, "Topic"), ...Object.keys(m.cells).map(n => h("th", {}, n))),
    ...m.topics.map(t => h("tr", {}, h("td", {}, t), ...Object.keys(m.cells).map(n => { const c = m.cells[n][t], [l, k] = C.covLabel(c.state); return h("td", {}, chip(l, k)); })))), frontierCard(S.frontier, "Capture priority for Palm Beach: what to capture next to close the most dangling references"));
}
function graphPanel() {
  const g = S.graph, kinds = {}; g.nodes.forEach(n => kinds[n.kind] = (kinds[n.kind] || 0) + 1); const avail = {}; g.edges.filter(e => e.kind === "cross_references").forEach(e => avail[e.availability] = (avail[e.availability] || 0) + 1);
  const gaps = g.nodes.filter(n => n.kind === "known_gap"), docs = g.nodes.filter(n => n.kind === "document");
  return h("div", {}, h("p", { class: "small mute" }, g.derived, ". Cross-reference index X-v1 completeness: ", g.x1_completeness, ". Graph v0: structured lists; a visual layout is future work."),
    h("div", { class: "card small" }, h("strong", {}, `${g.nodes.length} nodes, ${g.edges.length} edges`), h("br"), Object.entries(kinds).map(([k, v]) => chip(`${k}: ${v}`, "mute"))),
    h("h4", {}, "Cross-reference targets by availability"), h("div", {}, Object.entries(avail).map(([k, v]) => chip(`${k}: ${v}`, k.startsWith("captured") ? "ok" : "warn"))),
    h("h4", {}, "Documents"), ...docs.map(d => h("div", { class: "card small" }, d.label, " ", chip(d.status, d.status === "ingested" ? "ok" : "bad"))), h("h4", {}, "Known gaps (referenced, not captured)"), ...gaps.map(x => h("div", { class: "card small" }, x.label, h("div", { class: "mute" }, x.why))));
}
function tracePanel() {
  const w = h("div"); w.append(h("p", { class: "small mute" }, "Recorded events only. Stored runs are replays of files, not live. No accuracy is reported: gold labels are pending, and no independent human evaluation exists."));
  if (S.lastInv) w.append(h("h4", {}, "Last investigation (recorded in this session)"), traceTable(S.lastInv.trace));
  w.append(h("h4", {}, "Stored evaluation runs"), ...S.traces.runs.map(r => h("div", { class: "card small" }, h("strong", {}, r.file.split("/").pop()), h("br"), chip(r.model || "n/a", "mute"), chip(r.run_status || "n/a", r.run_status === "complete" ? "ok" : "warn"), chip(r.evaluation_class || "", "mute"), h("div", {}, `${r.accounting.http_requests} request(s), ${r.accounting.http_ok} ok, ${r.accounting.http_failed} failed; tokens in/out ${r.accounting.prompt_tokens}/${r.accounting.completion_tokens}`),
    h("div", {}, r.questions.map(q => `${q.id}: ${q.exec_status}`).join("; ")), h("div", { class: "mute" }, "sha256 " + r.sha256.slice(0, 12)))));
  return w;
}
const PANELS = { demo: () => INTEL_UI.demo(), dash: () => INTEL_UI.dash(), scn: () => INTEL_UI.scn(), igraph: () => INTEL_UI.igraph(), evid: () => INTEL_UI.evid(), agent: () => INTEL_UI.agent(), place: placePanel, stake: stakeholdersPanel, investigate: investigatePanel, whatif: whatifPanel, coverage: coveragePanel, graph: graphPanel, trace: tracePanel };

async function boot() {
  try {
    [S.inv, S.status] = await Promise.all([j("/data/inventory.geojson"), j("/api/lab/status")]);
  } catch (e) { document.getElementById("body").replaceChildren(h("div", { class: "card" }, "Data not built. Run experimental/scripts/build_all.py. ", e.message)); return; }
  try { S.places = await j("/data/places.json"); } catch (e) { S.places = { labels: [] }; }
  if (window.__cesiumReady) { try { await window.__cesiumReady; } catch (e) {} }
  const el = document.getElementById("map"), cs = cesiumStatus(), dg = document.getElementById("diag"); window.__cesiumStatus = cs;
  if (cs.state === "ready") { try { MAP = CesiumMap(el); } catch (e) { window.__diag.initError = String(e && e.message || e); window.__cesiumStatus = { state: "viewer_init_error", detail: window.__diag.initError }; el.replaceChildren(); MAP = SvgMap(el); } } else MAP = SvgMap(el);
  const fin = window.__cesiumStatus; if (fin.state !== "ready") { dg.style.display = "block"; dg.textContent = "3D globe not active (" + fin.state + "): " + fin.detail + " Showing the 2D schematic map instead."; }
  MAP.onClick(setPoint); if (MAP.on) MAP.on({ facility: selectFacility, component: (c, k) => selectComponent(c, k), camera: hgt => { S._h = hgt; renderCrumb(); const e = document.getElementById("camh"); if (e) e.textContent = hgt > 1e5 ? Math.round(hgt / 1000) + " km" : Math.round(hgt) + " m"; } });
  if (MAP.setPlaces) MAP.setPlaces(S.places.labels); window.__MAP = MAP;
  const im = (S.status && S.status.imagery) || {}; if (MAP.setAerial && S.layers.aerial && (/live/.test(im.naip || "") || im.cached_tiles > 0)) MAP.setAerial(true, im.attribution);
  document.getElementById("engine").textContent = `Map: ${MAP.kind} · Agent engine: ${S.status.engine}${S.status.engine_info && S.status.engine_info.langgraph_version ? " " + S.status.engine_info.langgraph_version : ""} (Python ${S.status.engine_info ? S.status.engine_info.python : "?"})`;
  document.getElementById("imagery").textContent = im.cached_tiles > 0 || /live/.test(im.naip || "") ? "Aerial imagery: USGS (public domain), " + im.naip : "Imagery: Natural Earth (offline)";
  renderSearch(); renderLegend(); renderLayers(); renderTools(); if (window.INTEL_UI) INTEL_UI.boot();
  document.getElementById("foot").textContent = `Inventory: ${S.inv.status}${S.inv.fixture ? " (FIXTURE)" : ""} · ${S.inv.features.length} features. City labels are derived from the dataset, not a gazetteer.${(S.inv.reconciliation || []).map(r => ` Reconciled: ${r.ident} marker from ${r.marker_source} was ${r.offset_m} m from the dataset record; the dataset record is used.`).join("")} ${im.attribution || ""}`;
  redraw(); show(typeof location !== "undefined" && new URLSearchParams(location.search).has("demo") ? "demo" : "place"); performance.mark("aerocivic-interactive"); window.__perf = { interactive_ms: Math.round(performance.now()) };
  (window.requestIdleCallback || (f => setTimeout(f, 1500)))(() => Object.keys(LAZY).forEach(k => lazy(k).catch(() => {})));   /* warm the other tabs' data after first paint, never before */
}
if (typeof document.addEventListener === "function" && document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();

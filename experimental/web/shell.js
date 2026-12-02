/* AeroCivic product shell: Welcome -> Explore -> Plan -> Understand. A presentation layer over the existing workbench: every legacy panel, API and the Cesium map are reused unchanged.
   ?classic=1 restores the previous interface. No model is called here; the interpretation of the welcome sentence is plain keyword matching and is labelled as such. */
(function () {
  if (typeof document === "undefined" || typeof S === "undefined" || new URLSearchParams(location.search).has("classic")) return;
  document.body.classList.add("ux2");
  const U = S.ux = { stage: "welcome", facts: null, factsKey: "", adv: null, analysis: null, note: null, place: null, pend: null, seq: 0 };
  const $ = id => document.getElementById(id), sleep = ms => new Promise(r => setTimeout(r, ms));
  const KNOWN = { "palm beach": [26.62, -80.40, "Palm Beach County (unincorporated)"], suntrax: [28.10376, -81.88522, "the SunTrax area"], lakeland: [28.0395, -81.9498, "Lakeland"], orlando: [28.5383, -81.3792, "Orlando"] };
  const CORE = ["fema_nfhl", "nwi", "faa_class_airspace", "usgs_epqs", "fdot_aadt", "census_roads", "faa_dof"];
  const ADV = { demo: "Guided demonstration", dash: "Evidence and coverage overview", scn: "Scenario comparison", igraph: "Stakeholder dependency graph", evid: "Evidence viewer", agent: "Investigation trace", investigate: "Search the captured documents", graph: "Corpus graph", trace: "Execution traces", coverage: "Evidence coverage", whatif: "What-if measurements", stake: "Map facts, layers and full brief", place: "Site details and assumptions", about: "About this run" };
  const logo = () => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 32 32"); s.innerHTML = '<rect width="32" height="32" rx="8" fill="#0A1F44"/><path d="M6 21 L16 7 L26 21 L16 17 Z" fill="#fff"/><path d="M16 17 L16 25" stroke="#5BA3F0" stroke-width="2.5" stroke-linecap="round"/>'; return s; };
  const jt = () => { const g = S.geo; if (!g) return { head: "Resolving the jurisdiction…", note: "" }; if (g.status !== "resolved") return { head: "Jurisdiction not resolved", note: g.reason || "" }; return { head: (g.municipality ? "Inside " + g.municipality + ", " : g.unincorporated === true ? "Unincorporated " : "") + g.county + (g.municipality ? "" : g.unincorporated === true ? "" : " (municipal status unknown)"), note: (g.applicable_local ? "Local code area: " + g.applicable_local + ". " : "") + (g.corpus_coverage || "") }; };
  const placeName = () => U.place || (S.sel.lat != null ? "your conceptual location" : "");

  /* ---------- header ---------- */
  const head = h("div", { id: "ux-head" });
  const steps = [["explore", "Choose a location"], ["plan", "Configure your proposal"], ["understand", "Understand the impact"]];
  const stepBtns = steps.map(([k, l], i) => h("button", { class: "ux-step", onclick: () => go(k), "data-stage": k }, h("i", {}, String(i + 1)), h("span", {}, l)));
  const mWrap = (label, id, cls) => { const b = h("button", { class: "ux-btn " + (cls || ""), "aria-haspopup": "true", "aria-expanded": "false", onclick: ev => { ev.stopPropagation(); toggleMenu(id); } }, label), m = h("div", { class: "ux-menu", id, hidden: "hidden", role: "menu" }); return h("div", { class: "ux-menuwrap" }, b, m); };
  head.append(h("button", { class: "ux-brand", onclick: () => go("welcome"), "aria-label": "AeroCivic home" }, logo(), "AeroCivic"), h("div", { class: "ux-steps", role: "navigation", "aria-label": "Planning stages" }, stepBtns[0], h("span", { class: "ux-sep" }, "›"), stepBtns[1], h("span", { class: "ux-sep" }, "›"), stepBtns[2]));
  const hs = document.querySelector(".hs"); if (hs) head.append(hs);
  head.append(mWrap("Export ▾", "ux-exp"), mWrap("Advanced ▾", "ux-advm"));
  document.body.insertBefore(head, document.body.firstChild);
  function toggleMenu(id) { for (const m of document.querySelectorAll(".ux-menu")) { const on = m.id === id && m.hidden; m.hidden = !on; m.previousSibling.setAttribute("aria-expanded", String(on)); } if (id === "ux-exp") fillExport(); if (id === "ux-advm") fillAdv(); }
  document.addEventListener("click", () => { for (const m of document.querySelectorAll(".ux-menu")) m.hidden = true; });
  document.addEventListener("keydown", ev => { if (ev.key === "Escape") { for (const m of document.querySelectorAll(".ux-menu")) m.hidden = true; closeAdv(); } });
  const CATS = [["Research & Evidence", [["evid", "Evidence viewer", "Quotations, versions, review status"], ["investigate", "Search captured documents", "Find provisions by keyword"], ["coverage", "Evidence coverage by jurisdiction", "What is and is not captured"], ["dash", "Coverage overview", "Counts, no scores"], ["graph", "Document connections", "How captured documents cite each other"], ["demo", "Guided demonstration", "Nine real steps near SunTrax"]]],
    ["Compare Scenarios", [["scn", "Scenario comparison", "Layouts side by side"], ["whatif", "What-if measurements", "Distances and geometry only"], ["place", "Site details and assumptions", "What this proposal assumes"]]],
    ["Stakeholder Coordination", [["igraph", "Stakeholder dependency graph", "Who depends on what"], ["stake", "Map facts and full brief", "Layers, facts and the stakeholder brief"]]],
    ["Technical Details", [["agent", "Investigation trace", "Recorded steps of an investigation"], ["trace", "Saved runs", "Stored execution records"], ["about", "About this run", "Engine, imagery, build, limits"]]]];
  function fillAdv() {
    const m = $("ux-advm"), item = ([k, t, d]) => h("button", { role: "menuitem", onclick: () => advOpen(k) }, t, h("small", {}, d)); m.replaceChildren(...CATS.flatMap(([n, l]) => [h("h6", {}, n), ...l.map(item)]));
  }
  /* ---------- planning intelligence (deterministic backend: /api/lab/planning) ---------- */
  const uniqTouched = c => new Set(Object.values((c && c.touched) || {}).flatMap(a => a.map(x => x.id))).size;
  const altCh = () => (S.assume.charging_units === 2 ? 8 : 2);
  const beforeCfg = () => Object.assign({}, S.assume, { pads: (S.scn && S.scn.before ? S.scn.before.pads : (S.assume.pads > 1 ? 1 : 4)), charging_units: altCh() });
  const mapFacts = () => { const F = Array.isArray(U.facts) ? U.facts : [], o = {}, by = id => F.find(f => f.layer === id && f.status === "ok"), a = id => ((by(id) || {}).attributes || [])[0] || {};
    const fz = pick(a("fema_nfhl"), ["FLD_ZONE", "ZONE"]); if (fz) o.flood_zone = String(fz); const nw = by("nwi"); if (nw) o.wetlands_count = nw.feature_count || (nw.attributes || []).length;
    const asp = by("faa_class_airspace"); if (asp && window.AeroAirspace) { const r = window.AeroAirspace.interpret(asp.attributes); if (r.surface_class) { o.airspace_class = r.surface_class; if (r.surface_name) o.airspace_name = String(r.surface_name).slice(0, 60); } o.airspace_summary = r.summary.slice(0, 600); }   /* surface class only; Class A is never reported as the site's airspace (bug e5) */
    const el = a("usgs_epqs").elevation_m; if (el != null && !isNaN(+el)) o.elevation_m = +el; const ad = pick(a("fdot_aadt"), ["AADT"]); if (ad != null && !isNaN(+ad)) { o.aadt = Math.round(+ad); const yr = pick(a("fdot_aadt"), ["YEAR_"]); if (yr) o.aadt_year = String(yr); const rd = pick(a("fdot_aadt"), ["ROADWAY"]); if (rd) o.road = String(rd).slice(0, 80); }
    if (!o.road) { const r = pick(a("census_roads"), ["FULLNAME", "NAME", "BASENAME"]); if (r) o.road = String(r).slice(0, 80); } return o; };
  const planBody = before => { const b = { assumptions: S.assume, location: { lat: S.sel.lat, lon: S.sel.lon }, facts: mapFacts(), energy: energyBody() }; if (S.manual) { b.jurisdiction = S.manual.jurisdiction; b.override = { reason: S.manual.reason }; } if (before) b.before = before; return b; };
  const PC = new Map(); const getPlan = (before) => { const k = JSON.stringify([S.sel.lat, S.sel.lon, S.assume, S.manual, before || null, mapFacts(), S.energy]); if (!PC.has(k)) { if (PC.size > 24) PC.clear(); PC.set(k, post("/api/lab/planning", planBody(before)).catch(e => { PC.delete(k); throw e; })); } return PC.get(k); };
  const esc = t => String(t).replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
  const planMd = A => A && A.plan ? "\n\n---\n\n" + A.plan.markdown + "\n" : "";
  const briefHtml = A => { const R = A.R; if (!A.plan) return R.html; const sec = '<section style="max-width:900px;margin:24px auto;padding:0 16px;font:14px/1.5 system-ui"><h2>Planning dependencies and coordination</h2><pre style="white-space:pre-wrap;font:inherit">' + esc(A.plan.markdown) + "</pre></section>"; return /<\/body>/i.test(R.html) ? R.html.replace(/<\/body>/i, sec + "</body>") : R.html + sec; };
  function fillExport() {
    const m = $("ux-exp"), A = U.analysis, R = A && A.R, I = A && A.impact, ok = !!R, it = (l, d, f) => h("button", { role: "menuitem", disabled: ok ? null : "disabled", onclick: () => { if (ok) f(); m.hidden = true; } }, l, h("small", {}, d));
    const sv = h("button", { role: "menuitem", class: "ux-saveproj", onclick: async ev => { ev.stopPropagation(); const b = ev.currentTarget; b.querySelector("small").textContent = "Saving…"; b.querySelector("small").textContent = await saveProject(); } }, "Save project", h("small", {}, "Keeps the place, layout and energy inputs; reopen from My projects"));
    m.replaceChildren(h("h6", {}, "Project"), sv, h("h6", {}, "Shared planning brief"), it("Planning brief (HTML, printable)", "Four perspectives, evidence, open questions", () => download("aerocivic_planning_brief.html", briefHtml(A), "text/html")), it("Planning brief (Markdown)", "For documents and email", () => download("aerocivic_planning_brief.md", R.markdown + planMd(A), "text/markdown")),
      it("Planning packet: dependencies, who to contact (Markdown)", A && A.plan ? "What it touches, order, delays, contacts, questions" : "Not built yet", () => A.plan && download("aerocivic_planning_packet.md", A.plan.markdown, "text/markdown")), it("Planning packet (JSON)", "Dependency map data with basis labels", () => A.plan && download("aerocivic_planning_packet.json", JSON.stringify({ packet: A.plan.packet, consequences: A.plan.consequences || null }, null, 1), "application/json")),
      h("h6", {}, "Data"), it("Dependency matrix (CSV)", "One row per planning issue", () => download("aerocivic_dependency_matrix.csv", R.csv, "text/csv")), it("Layout change impact (Markdown)", "What changing the pad count touches", () => download("aerocivic_change_impact.md", I.markdown, "text/markdown")), it("Layout change impact (JSON)", "Machine-readable", () => download("aerocivic_change_impact.json", JSON.stringify(I.impact, null, 2), "application/json")),
      it("Map data (GeoJSON)", "For QGIS or ArcGIS", () => download("aerocivic_conceptual_export.geojson", JSON.stringify(R.geojson, null, 1), "application/geo+json")), it("Electricity estimate (JSON)", "Inputs, results, assumptions", () => download("aerocivic_energy_estimate.json", JSON.stringify(R.energy || null, null, 1), "application/json")), it("Full brief data (JSON)", "Everything in the brief", () => download("aerocivic_brief.json", JSON.stringify(R.brief, null, 1), "application/json")));
    if (!ok) m.append(h("div", { class: "ux-note", style: "padding:6px 12px" }, "Run “Analyze my plan” first: exports contain the analysis."));
  }

  /* ---------- map buttons, footer ---------- */
  const cv = $("canvas"); cv.append(h("div", { class: "ux-mapbtns" }, h("button", { class: "ux-btn", onclick: () => document.body.classList.toggle("layers-open") }, "Map layers"), h("button", { class: "ux-btn", onclick: () => document.body.classList.toggle("legend-open") }, "Legend")));
  const ft = document.querySelector("footer"); ft.prepend(h("p", { id: "ux-disc" }, "AeroCivic finds and cites planning provisions. It makes no approval, compliance, suitability, engineering or safety determination; a human planner decides. Locations and 3D models are conceptual, not real or proposed sites."), h("span", { class: "ux-note", id: "ux-mode" }, "Prototype · offline · no AI model calls"));
  const aside = document.querySelector("aside"), cta = h("div", { class: "ux-cta-bar", id: "ux-cta" }); aside.append(cta);

  /* ---------- imagery loading hint (the globe is flat until tiles arrive) ---------- */
  const lc = h("div", { class: "ux-loadchip", role: "status", hidden: "hidden" }, "Loading map imagery…"); $("canvas").append(lc);
  setInterval(() => { try { const busy = MAP && MAP.tilesLoading && MAP.tilesLoading() && U.stage !== "welcome" && !(S.inspect && (S.visMode || "arch") === "arch"); lc.hidden = !busy; } catch (e) { lc.hidden = true; } }, 500);
  /* ---------- routing ---------- */
  function updateSteps() { const placed = S.sel.lat != null; for (const b of stepBtns) { const k = b.dataset.stage; b.setAttribute("aria-current", U.stage === k ? "step" : "false"); b.disabled = k !== "explore" && !placed; b.classList.toggle("done", (k === "explore" && placed && U.stage !== "explore") || (k === "plan" && U.stage === "understand")); } }
  function go(st) {
    if (st !== "welcome" && st !== "explore" && S.sel.lat == null) return;
    closeAdv(); U.stage = st; $("ux-welcome") && ($("ux-welcome").hidden = st !== "welcome"); if (st === "welcome") buildWelcome();
    if (st === "plan" || st === "understand") { if (!S.inspect && typeof toggleInspect === "function") toggleInspect(); } else if (S.inspect) toggleInspect();
    if (st === "explore" && S.sel.lat != null && MAP.flyView && !U.noFly) MAP.flyView(S.sel.lat, S.sel.lon, 2600, -55, 0, 1.2);
    document.body.dataset.stage = st; updateSteps(); render(); setTimeout(() => { window.dispatchEvent(new Event("resize")); if (st === "plan" || st === "understand") setTimeout(() => { try { const b = C.layoutBounds(C.siteLayout(S.assume, S.exag)), cv = $("canvas"), asp = cv.clientWidth / Math.max(1, cv.clientHeight); MAP.focus({ cE: b.cE, cN: b.cN, cU: 3 }, Math.max(60, b.radius * (st === "understand" ? 1.9 : 2.6) * Math.max(1, 0.9 / asp))); } catch (e) { /* the Fit site button still works */ } }, 350); }, 60); if (window.__MAP && typeof renderTools === "function") renderTools();
  }
  async function render() {
    const my = ++U.seq, body = $("body"); updateSteps(); renderCta();
    const f = { explore, plan, understand }[U.stage]; if (!f) return; if (U.stage === "understand") body.replaceChildren(h("div", { class: "ux-card ux-note", role: "status" }, "Loading…")); const p = f();
    if (p && p.then) { const el = await p; if (my === U.seq) { body.replaceChildren(el); if (U.stage === "understand" && window.AeroInsights && !(window.AeroJourney && window.AeroJourney.focus() === "coordinate")) body.prepend(window.AeroInsights.page()); if (window.AeroMobility && window.AeroMobility.summaryCard && !(window.AeroJourney && window.AeroJourney.focus() === "coordinate")) body.children[0].after(window.AeroMobility.summaryCard()); if (U.stage === "understand" && window.AeroExperiment && window.AeroJourney && window.AeroJourney.focus() === "coordinate") body.prepend(experimentPlanner()); } } else body.replaceChildren(p);   /* Understand opens with the Stitch Decision Insights page */
  }
  function experimentPlanner() {
    const I = window.AeroInvest || {}, sm = I.res && I.res.engineering && I.res.engineering.stress && I.res.engineering.stress.summary, b = I.ranPayload || (typeof I.simInputs === "function" ? I.simInputs() : {}), a = b.assumptions || {}, e = b.energy || {}, st = b.stress || {};
    return window.AeroExperiment.render(h, sm, { pads: a.pads, grid_mw: st.grid_mw, kwh: e.kwh_per_charge, acceptable_delay_min: st.max_delay_min });
  }
  function renderCta() {
    const A = U.analysis, st = U.stage; cta.replaceChildren(); cta.hidden = st === "welcome";
    if (st === "explore") cta.append(h("button", { class: "ux-cta", disabled: S.sel.lat == null ? "disabled" : null, onclick: () => go("plan") }, S.sel.lat == null ? "Choose a location to continue" : "Plan a facility here  →"));
    else if (st === "plan") cta.append(h("button", { class: "ux-cta", onclick: () => go("understand") }, "Analyze my plan  →"));
    else if (st === "understand") { const ready = A && A.R, exp = () => A && A.R && download("aerocivic_planning_brief.html", briefHtml(A), "text/html"), inv = ready && !A.inv;
      cta.append(inv ? h("button", { class: "ux-cta", onclick: () => A.runInv && A.runInv() }, "Investigate this plan  →") : h("button", { class: "ux-cta", disabled: ready ? null : "disabled", onclick: exp }, ready ? "Export planning brief" : "Analyzing…"),
        inv ? h("button", { class: "ux-btn", onclick: exp }, "Export brief") : "", h("button", { class: "ux-btn", onclick: ev => { ev.stopPropagation(); toggleMenu("ux-exp"); } }, "More formats")); }
  }
  const _show = window.show, ADVSET = new Set(Object.keys(ADV));
  window.show = function (t) {
    S.tab = t; if (t === "demo" && U.stage === "welcome" && !U.demoBoot) { U.demoBoot = true; if (new URLSearchParams(location.search).has("demo")) { go("explore"); return advOpen("demo"); } }
    if (U.adv) { if (ADVSET.has(t)) return advOpen(t); }
    if (["place", "stake", "whatif", "coverage"].includes(t)) { if (U.stage === "welcome") return; return render(); }
    if (ADVSET.has(t)) return advOpen(t);
  };
  const _sp = window.setPoint;
  window.setPoint = function (lat, lon) {
    const prev = [S.sel.lat, S.sel.lon]; _sp(lat, lon); if (S.sel.lat === prev[0] && S.sel.lon === prev[1]) return;
    if (!U.pend) U.note = null; U.place = U.pend || null; U.pend = null; U.facts = null; U.factsKey = ""; U.analysis = null;
    if (U.stage === "welcome") { U.noFly = true; go("explore"); U.noFly = false; } else if (U.stage === "understand") go("explore"); else render();
    loadFacts(); if (U.onReady) { const st = U.onReady; U.onReady = null; go(st); }
  };
  const _rt = window.renderTools; window.renderTools = function () { _rt(); const t = $("maptools"); if (!t) return; for (const g of [...t.querySelectorAll(".grp")]) { const x = g.textContent; if ((U.stage === "explore" || U.stage === "understand" || U.stage === "welcome") && /Inspect site|Exit 3D|Scale/.test(x)) g.remove(); else if (U.stage === "plan" && /Exit 3D|Orbit/.test(x)) g.remove(); } };
  const _tl = window.toggleInspect;

  /* ---------- advanced drawer ---------- */
  const drawer = h("div", { id: "ux-adv", hidden: "hidden", role: "dialog", "aria-label": "Advanced view" }); document.body.append(drawer);
  async function advOpen(t) {
    U.adv = t; drawer.hidden = false; const title = ADV[t] || t, bd = h("div", { class: "bd" }, h("div", { class: "ux-note", role: "status" }, "Loading…")); drawer.replaceChildren(h("div", { class: "hd" }, h("strong", {}, title), h("button", { class: "ux-btn", onclick: closeAdv, "aria-label": "Close advanced view" }, "Close")), bd);
    try {
      if (t === "about") { bd.replaceChildren(about()); return; }
      await Promise.all((NEED[t] || []).map(lazy)); if (U.adv !== t) return; const p = await PANELS[t](); if (U.adv === t) bd.replaceChildren(p);
    } catch (e) { bd.replaceChildren(h("div", { class: "ux-card" }, "Could not open this view: " + e.message)); }
  }
  function closeAdv() { U.adv = null; drawer.hidden = true; }
  function about() {
    const st = S.status || {}, im = st.imagery || {}, b = st.build || {};
    return h("div", {}, h("div", { class: "ux-card" }, h("h5", {}, "Model use"), "This workspace makes no AI model calls. Briefs and investigations are built by deterministic retrieval and rules over recorded documents and public map services. A Gemini-driven run needs a separate approval and is not part of this interface yet."),
      h("div", { class: "ux-card" }, h("h5", {}, "Engine"), $("engine").textContent, h("br"), $("imagery").textContent, h("br"), "Build " + (b.files_hash || "(restart the server to see the build fingerprint)") + (b.started ? " · started " + b.started : "")),
      h("div", { class: "ux-card" }, h("h5", {}, "Data"), (S.inv ? `${S.inv.features.length} FAA/NTAD inventory features (${S.inv.status}). ` : "") + "Map layers are returned by publisher services and are not independently verified by AeroCivic."), h("div", { class: "ux-card ux-note" }, $("foot").textContent));
  }

  /* ---------- welcome ---------- */
  const wel = h("div", { id: "ux-welcome", hidden: "hidden" }); document.body.append(wel);
  function parse(t) {
    const s = t.toLowerCase(); let pl = null; for (const k of Object.keys(KNOWN)) if (s.includes(k)) { pl = KNOWN[k]; break; }
    if (!pl) for (const c of (S.places && S.places.labels) || []) if (s.includes(c.name.toLowerCase())) { pl = [c.lat, c.lon, c.name]; break; }
    const w = { one: 1, single: 1, two: 2, three: 3, four: 4 }, m = s.match(/(\d)\s*[- ]?\s*(?:landing\s+)?(?:pads?|fatos?)/) || s.match(/\b(one|single|two|three|four)\s*[- ]?\s*(?:landing\s+)?pads?/); let pads = m ? (w[m[1]] || +m[1]) : null; if (pads && (pads < 1 || pads > 4)) pads = null; const cm = s.match(/(\d)\s*[- ]?\s*(?:chargers?|charging (?:units?|bays?))/); let chg = cm ? +cm[1] : null; if (chg != null && (chg < 0 || chg > 8)) chg = null; if (chg != null) chg -= chg % 2; return { pl, pads, chg };
  }
  /* ---------- explicit scenario defaults: a new request or saved project never inherits assumptions from an earlier session ---------- */
  const DEF_ASSUME = { aircraft_class: "generic eVTOL, small", pads: 1, charging_units: 2, terminal: true };
  const DEF_ENERGY = { charger_kw: 350, reference_ancillary: false, ev_l2_kw: 0, ev_dcfc_kw: 0, solar: false, solar_kwp: 100, peak_sun_hours: 0, bess: false, bess_kw: 0, bess_kwh: 0, flights_per_day: 0, kwh_per_charge: 0, turnaround_min: 0, operating_hours: 0 };
  function resetScenario(assume, energy) {
    for (const k of Object.keys(S.assume)) delete S.assume[k]; Object.assign(S.assume, DEF_ASSUME, assume || {});
    S.energy = Object.assign({}, DEF_ENERGY, energy || {}); S.manual = null; S.scn = null; S.compEv = null; S.intel = null; S.selComp = null; S.brief = null; S.briefKey = null; U.analysis = null; U.pending = null; U.factsKey = U.factsKey; syncViz();
  }
  let wst = null; const wstatus = (msg, bad) => { if (wst) { wst.textContent = msg || ""; wst.className = "ux-wstatus" + (bad ? " bad" : ""); wst.hidden = !msg; } };
  /* Live mission interpretation (only when the server reports live AI): Gemini proposes fields, the server range-checks them, and they fill ONLY what the keyword reading left at its default. */
  function liveInterpret(q, r) {
    if (!(window.AeroLive && window.AeroLive.on)) return;
    post("/api/lab/interpret", { text: q }).then(x => {
      if (!x || x.source !== "gemini") { U.interp = { source: "keywords", note: x && x.notice }; return; }
      const f = x.fields || {}, a = {}, e = {}, used = [];
      if (f.pads && !r.pads) { a.pads = f.pads; used.push(f.pads + " pad" + (f.pads > 1 ? "s" : "")); }
      if (f.charging_units && r.chg == null) { a.charging_units = f.charging_units; used.push(f.charging_units + " chargers"); }
      if (f.charger_kw) { e.charger_kw = f.charger_kw; used.push(f.charger_kw + " kW chargers"); }
      if (f.kwh_per_charge) { e.kwh_per_charge = f.kwh_per_charge; used.push(f.kwh_per_charge + " kWh per charge"); }
      if (Object.keys(a).length || Object.keys(e).length) { try { window.AeroShell.setScenario({ assumptions: a, energy: e }); } catch (_) {} }
      if (window.AeroInvest) { if (f.grid_mw) { AeroInvest.in.grid_mw = String(f.grid_mw); used.push(f.grid_mw + " MW grid"); } if (f.arrival_interval_min) { AeroInvest.in.arrival_interval_min = String(f.arrival_interval_min); used.push("arrivals every " + f.arrival_interval_min + " min"); } }
      U.interp = { source: "gemini", used, rejected: x.rejected || [], note: x.notice };
      const n = document.querySelector(".ux-interp"); if (n) n.append(h("div", { class: "ux-note ux-live-read" }, "Gemini also read: " + (used.length ? used.join(" · ") : "nothing beyond the keyword reading") + ". " + (x.rejected && x.rejected.length ? x.rejected.length + " proposed value(s) failed the range check and were dropped. " : "") + "Checked by range rules; edit anything."));
    }).catch(() => { U.interp = { source: "keywords" }; });
  }
  /* Start can be pressed before the map has finished loading (cold start): wait for it instead of failing with "Could not start". */
  function ask(text, waited) {
    if (!window.__MAP && (waited || 0) < 60000 && String(text || "").trim()) { wstatus("Preparing the map…"); setTimeout(() => ask(text, (waited || 0) + 300), 300); return; }
    if (waited) { const keep = U.purpose; U.purpose = null; try { askNow(text); } finally { U.purpose = keep; } } else askNow(text);   /* a delayed start must see the same purpose state an immediate one would */
  }
  function askNow(text) {
    const q = String(text || "").trim(); if (!q) { wstatus("Type what you want to plan, or choose one of the starters below.", true); return; }
    try {
      const r = parse(q); wstatus("Reading your request…");
      resetScenario({ pads: r.pads || DEF_ASSUME.pads, charging_units: r.chg != null ? r.chg : DEF_ASSUME.charging_units });
      U.note = h("div", { class: "ux-interp" }, h("strong", {}, "How I read your request: "), r.pl ? "location " + r.pl[2] : "no Florida place recognised", " · " + S.assume.pads + " landing pad" + (S.assume.pads > 1 ? "s" : "") + (r.pads ? "" : " (default)") + " · " + S.assume.charging_units + " charging unit" + (S.assume.charging_units === 1 ? "" : "s") + (r.chg != null ? "" : " (default)") + " · passenger terminal yes (default)", h("div", { class: "ux-note" }, "Read by simple keyword matching, not an AI model. Check the location and change anything in the next steps."));
      if (!r.pl) { wstatus(""); go("explore"); if (U.openAsk) { U.openAsk = false; setTimeout(() => window.AeroAsk && AeroAsk.run(q), 400); } return; }
      if (S.sel.lat === r.pl[0] && S.sel.lon === r.pl[1]) { U.place = r.pl[2]; U.pend = null; syncViz(); redraw(); go("explore"); }   /* same point already selected: setPoint would return early, so leave the welcome screen explicitly */
      else { U.pend = r.pl[2]; setPoint(r.pl[0], r.pl[1]); if (S.sel.lat == null) throw new Error("that location is outside the supported Florida area"); }
      if (MAP.flyView) MAP.flyView(r.pl[0], r.pl[1], 2600, -55, 0, 1.4); wstatus(""); liveInterpret(q, r); if (U.openAsk) { U.openAsk = false; setTimeout(() => window.AeroAsk && AeroAsk.run(q), 700); }
    } catch (e) { console.error("AeroCivic start failed", e); wstatus("Could not start: " + (e && e.message || e) + ". Use “Skip to the map” and try again.", true); }
  }
  const INTERNAL = /state test|acceptance|verify|smoke|probe|\bstage[ -]?[sf]\b|\btest\b|\bqa\b|nondefault|fixture|demo \d{4}/i;
  function buildWelcome() {
    const inp = h("input", { type: "text", id: "ux-q", placeholder: "Plan or investigate, e.g. a vertiport near Lakeland", "aria-label": "Describe what you want to plan or investigate", autocomplete: "off" }); inp.onkeydown = ev => { if (ev.key === "Enter") { ev.preventDefault(); U.purpose = null; ask(inp.value); } };
    const run = (q, p) => { inp.value = q; U.purpose = null; U.openAsk = true; ask(q); U.purpose = p || null; };
    const chip = (t, q) => h("button", { class: "wl-chip", onclick: () => run(q) }, t);
    const card = (n, t, d, q, cta, p) => h("button", { class: "wl-card", onclick: () => run(q, p) }, h("span", { class: "wl-code" }, n), h("b", {}, t), h("span", { class: "wl-d" }, d), h("span", { class: "wl-go" }, cta + " \u2192"));
    const step = (n, t, d) => h("li", {}, h("span", { class: "wl-code" }, "0" + n), h("b", {}, t), h("span", {}, d));
    const trust = (t, d) => h("div", { class: "wl-trust" }, h("b", {}, t), h("span", {}, d));
    const saved = h("section", { class: "wl-saved" });
    /* Minimal landing: wordmark, My projects / About, one input, three examples. The starting-point cards, journey summary, privacy note and "skip to the map" are kept, relocated under About. */
    const LOCS = [["", "Anywhere in Florida"], ["Lakeland", "Lakeland"], ["Orlando", "Orlando"], ["SunTrax", "SunTrax (Lakeland)"]];
    const loc = h("select", { id: "wl-loc", "aria-label": "Location", class: "wl-loc" }, ...LOCS.map(([v, t]) => h("option", { value: v }, t)));
    const submit = () => { let q = inp.value.trim(); if (loc.value && q && !new RegExp(loc.value, "i").test(q)) q += " near " + loc.value; else if (loc.value && !q) q = "A single-pad vertiport near " + loc.value; U.purpose = null; U.openAsk = true; ask(q); };
    inp.onkeydown = ev => { if (ev.key === "Enter") { ev.preventDefault(); submit(); } }; inp.placeholder = "Describe your infrastructure or mobility challenge…"; inp.className = "wl-in";
    const panel = (id, ...kids) => h("section", { class: "wl-pop", id, hidden: "hidden" }, ...kids);
    const projects = panel("wl-projects", h("h2", {}, "My projects"), saved), about = panel("wl-about", h("h2", {}, "About AeroCivic"),
      h("p", {}, "Describe a place and a plan. AeroCivic gathers the official evidence, tests where the design could break, and shows what each agency will need to know."),
      h("h3", {}, "Other starting points"), h("div", { class: "wl-cards" },
        card("01", "Aviation & Airspace", "Controlled airspace, FAA-recorded obstacles and nearby airports around a conceptual site.", "A four-pad vertiport near Lakeland", "Start near Lakeland", "aviation"),
        card("02", "Transportation Planning", "FDOT traffic counts, nearby roads and the jurisdiction that applies.", "A two-pad vertiport in Orlando", "Start in Orlando", "transport"),
        card("03", "Research & Innovation", "Run the stress simulation, find where a design breaks and compare tested alternatives.", "A four-pad vertiport with 8 chargers near SunTrax", "Start at SunTrax", "research"),
        card("04", "Community & Development", "Flood, wetlands and local rules, and who to coordinate with before a project moves.", "A single-pad vertiport near SunTrax", "Start near SunTrax", "community")),
      h("h3", {}, "One journey, six steps"), h("p", { class: "wl-sub" }, "Explore, Design, Investigate, Improve, Understand, Coordinate. The same scenario follows you through every step."),
      trust("Traceable sources", "Findings cite the official page or dataset they came from."), trust("Transparent assumptions", "Your assumptions are labelled and kept apart from evidence."), trust("Reproducible simulations", "The same design and conditions give the same result."), trust("Human-controlled changes", "Suggestions are reviewed and confirmed by you."),
      h("p", { class: "ux-note wl-privacy", id: "wl-privacy" }, h("b", {}, "Privacy: "), "do not enter personal or confidential information. Saved projects are kept in a private space tied to a random cookie in this browser (30 days); other visitors cannot list or open them. Server logs omit questions and cookies."),
      h("p", { class: "ux-note" }, "No sign-in. Locations are conceptual thinking aids, not real or proposed sites. AeroCivic makes no approval or compliance determination.  ", h("button", { class: "ux-btn", onclick: () => go("explore") }, "Skip to the map")));
    const toggle = (el, other) => { other.hidden = true; el.hidden = !el.hidden; };
    wel.replaceChildren(h("div", { class: "wl2" },
      h("div", { class: "wl2-top" }, h("span", { class: "wl2-word" }, "AeroCivic"), h("div", { role: "navigation", "aria-label": "Landing", class: "wl2-nav" }, h("button", { class: "wl2-link", onclick: () => toggle(projects, about) }, "My projects"), h("button", { class: "wl2-link", onclick: () => toggle(about, projects) }, "About"))),
      projects, about,
      h("div", { class: "wl2-main" }, h("h1", {}, "Before problems take flight."), h("p", { class: "wl2-sub" }, "What would you like to investigate? From transportation questions to engineering decisions."),
        h("div", { class: "wl2-ask" }, inp, h("div", { class: "wl2-row" }, loc, h("button", { class: "wl2-go", onclick: submit, "aria-label": "Investigate mission" }, "Investigate mission \u2192"))),
        (wst = h("div", { class: "ux-wstatus", role: "status", hidden: "hidden" })),
        h("div", { class: "wl2-ex" }, h("button", { onclick: () => run("Do we need air taxis?") }, "Do we need air taxis?"), h("button", { class: "wl2-flag", onclick: () => run("We are planning an advanced air mobility research campaign at SunTrax. We want to support 12 flights per hour, with 60 kWh of energy replenishment per flight, 80% effective charging utilization and 900 kW of available power. What happens if power falls to 600 kW? Should we add landing pads, increase charging capacity or change aircraft scheduling? What experiments should we conduct before recommending infrastructure expansion?") }, "SunTrax: research campaign (flagship)"), h("button", { onclick: () => run("Students at Florida Poly in Lakeland have no buses and cabs cost $100-150 round trip. We want a charging station and landing site on campus. If an air taxi costs $30 one way, is it cheaper than a cab, and can students afford it?") }, "Florida Poly: affordable commute (flagship)"), h("button", { onclick: () => run("A two-pad vertiport in Orlando") }, "Design a vertiport"))),
      h("div", { class: "wl2-foot" }, "Evidence-driven planning intelligence \u00b7 sources cited \u00b7 assumptions labelled")));
    post("/api/lab/investigations/list", {}).then(r => {
      const all = r.investigations || [], pub = all.filter(i => !INTERNAL.test(i.name || "")), hid = all.length - pub.length;
      const draw = list => { saved.replaceChildren(); if (!list.length) return; saved.append(h("h5", {}, "Your saved projects"), ...list.map(i => h("button", { onclick: () => openSaved(i.id) }, h("span", {}, h("b", {}, i.name)), h("span", { class: "ux-note" }, i.jurisdiction || ""))));
        if (hid && list.length === pub.length) saved.append(h("button", { class: "ux-btn wl-more", onclick: () => draw(all.slice(0, 12)) }, "Show " + hid + " more saved item" + (hid > 1 ? "s" : "") + " (test or verification runs)")); };
      draw(pub.slice(0, 4));
      if (!pub.length && hid) saved.append(h("button", { class: "ux-btn wl-more", onclick: () => draw(all.slice(0, 12)) }, "Show " + hid + " saved item" + (hid > 1 ? "s" : "") + " (test or verification runs)"));
    }).catch(() => {});
    setTimeout(() => inp.focus(), 50);
  }
  async function openSaved(id) {
    wstatus("Opening the saved project…");
    try { const r = await post("/api/lab/investigations/open", { id }), sc = r.investigation.scenario || {}; resetScenario(sc.assumptions || {}, sc.ui_energy || {}); if (window.AeroInvest) AeroInvest.in = Object.assign({ grid_mw: "", arrival_interval_min: "", max_delay_min: "", policy: "fcfs", demand_mix: "uniform" }, sc.ui_stress || {}); if (sc.override && sc.jurisdiction) S.manual = { jurisdiction: sc.jurisdiction, reason: (sc.override || {}).reason }; if (sc.location) { if (S.sel.lat === +sc.location.lat.toFixed(5) && S.sel.lon === +sc.location.lon.toFixed(5)) { U.place = r.investigation.name; U.analysis = null; wstatus(""); go("understand"); } else { U.pend = r.investigation.name; U.onReady = "understand"; setPoint(sc.location.lat, sc.location.lon); } } else { wstatus("This saved project has no location.", true); } } catch (e) { U.note = h("div", { class: "ux-interp" }, "Could not open the saved project: " + e.message); wstatus("Could not open the saved project: " + e.message, true); go("explore"); }
  }

  /* ---------- Explore ---------- */
  const pick = (a, ks) => { for (const k of ks) { const kk = Object.keys(a || {}).find(x => x.toLowerCase() === k.toLowerCase()); if (kk && a[kk] != null && a[kk] !== "") return a[kk]; } return null; };
  function describe(f) {
    const a = (f.attributes || [])[0] || {}, id = f.layer, n = f.feature_count || (f.attributes || []).length;
    if (f.status === "ok") {
      if (id === "fema_nfhl") return ["Flood hazard", "Zone " + (pick(a, ["FLD_ZONE", "ZONE"]) || "mapped") + (pick(a, ["ZONE_SUBTY"]) ? " (" + pick(a, ["ZONE_SUBTY"]) + ")" : "")];
      if (id === "nwi") return ["Mapped wetlands", n + " wetland feature" + (n > 1 ? "s" : "") + " in range" + (pick(a, ["WETLAND_TYPE"]) ? ", e.g. " + pick(a, ["WETLAND_TYPE"]) : "")];
      if (id === "faa_class_airspace") { const r = window.AeroAirspace ? window.AeroAirspace.interpret(f.attributes) : null; return ["Charted airspace", r ? r.short : "see the FAA layer", r ? r.summary : ""]; }
      if (id === "usgs_epqs") return ["Ground elevation", "about " + (+a.elevation_m).toFixed(1) + " m (USGS 3DEP at this point)"];
      if (id === "fdot_aadt") return ["FDOT traffic count", (pick(a, ["ROADWAY"]) || "road") + " · AADT " + (pick(a, ["AADT"]) ?? "n/a") + (pick(a, ["YEAR_"]) ? " (" + pick(a, ["YEAR_"]) + ")" : "")];
      if (id === "census_roads") return ["Nearby road", pick(a, ["FULLNAME", "NAME", "BASENAME"]) || (n + " road feature" + (n > 1 ? "s" : ""))];
      if (id === "faa_dof") return ["FAA obstacles (local file)", n + " record" + (n > 1 ? "s" : "") + " " + (f.dof_scope || "within the search area") + (f.tallest_agl_ft ? "; tallest " + f.tallest_agl_ft + " ft above ground" : "") + (f.truncated ? " (first " + (f.listed || 10) + " listed in detail)" : "")];
      return [f.title, n + " feature" + (n > 1 ? "s" : "") + " returned"];
    }
    if (f.status === "none_at_point") return [f.title.split(" (")[0], "Nothing mapped at this point (a point result, not site clearance)"];
    return [f.title.split(" (")[0], "Not available: " + (f.status || "").replace(/_/g, " ") + ". A gap, not an all-clear."];
  }
  async function loadFacts() {
    if (S.sel.lat == null) return; const lat = S.sel.lat, lon = S.sel.lon, key = lat + "," + lon; if (U.factsKey === key && U.facts) return U.facts; U.factsKey = key; U.facts = null;
    for (let i = 0; i < 30 && !S.layers_reg; i++) await sleep(150); const ids = new Set((S.layers_reg || []).map(l => l.id)), layers = CORE.filter(x => ids.has(x));
    try { const r = await post("/api/lab/resolve", { lat, lon, facts: true, layers }); if (U.factsKey !== key) return null; U.facts = r.facts || []; S.factsRaw = U.facts; } catch (e) { if (U.factsKey === key) U.facts = { error: e.message }; }
    if (U.stage === "explore") render(); return U.facts;
  }
  /* live planning cards: they re-query the deterministic backend whenever location or configuration changes */
  function liveCard(title, mk) { const el = h("div", { class: "ux-card ux-pmcard", "aria-live": "polite" }, h("h5", {}, title), h("div", { class: "ux-note" }, "Checking the planning map…")); const my = ++U.seq2; mk().then(c => { if (my === U.seq2 || true) el.replaceChildren(h("h5", {}, title), ...c); }).catch(e => el.replaceChildren(h("h5", {}, title), h("div", { class: "ux-note" }, "Not available: " + human(e) + " (a gap, not an all-clear)."))); return el; }
  U.seq2 = 0;
  /* ---------- developer findings: found / why / affects / next / who / known ---------- */
  const KL = { dataset: ["data as returned", "ok"], document: ["documented", "ok"], calculation: ["calculation", "mute"], assumption: ["your assumption", "warn"], unknown: ["unknown", "bad"] }, BL = { documented: ["documented", "ok"], documented_secondary: ["secondary source", "warn"], hypothesis: ["potential implication", "warn"], unknown: ["unknown", "bad"] };
  function findingView(f, o) {
    o = o || {}; const sec = (t, ...k) => h("div", { class: "fd-sec" }, h("h6", {}, t), ...k), k = f.known;
    const rsn = f.priority_reasons.filter(r => /^(documented bottleneck|touched)/.test(r) || /obstacle|flood|wetland|no captured/.test(r)).slice(0, 2);
    const first = t => { const m = String(t || "").match(/^.*?[.!?](\s|$)/); return m ? m[0].trim() : String(t || ""); };   /* concise first, full detail on demand (bugs e4/e7) */
    const brief = h("div", { class: "fd-brief" }, h("p", {}, first(f.why)), f.next_steps[0] ? h("p", {}, h("b", {}, "Next: "), f.next_steps[0]) : "", f.coordinate[0] ? h("p", {}, h("b", {}, "Ask: "), f.coordinate.slice(0, 2).map(c => c.name).join(", ")) : "");
    const body = h("div", { class: "fd-body" }, brief, h("details", { class: "ux-more fd-full" }, h("summary", {}, "Full detail: data, effects, all steps, contacts, evidence"),
      sec("What we found", h("ul", { class: "ux-find" }, ...f.discovered.map(d => h("li", {}, h("b", {}, d.label + ": "), String(d.value), " ", chip(KL[d.kind][0], KL[d.kind][1]))))),
      sec("Why it matters", h("p", {}, f.why)),
      sec("What it could affect", h("ul", { class: "ux-find" }, ...f.affects.map(a => h("li", {}, h("b", {}, a.area + " "), chip(BL[a.basis] ? BL[a.basis][0] : a.basis, BL[a.basis] ? BL[a.basis][1] : "mute"), h("div", { class: "ux-note" }, a.text))))),
      sec("What to do next", h("ol", { class: "ux-find" }, ...f.next_steps.map(x => h("li", {}, x)))),
      sec("Who to coordinate with", h("ul", { class: "ux-find" }, ...f.coordinate.map(c => h("li", {}, h("b", {}, c.name), h("div", { class: "ux-note" }, c.contact_path)))), f.questions.length ? h("details", { class: "ux-more" }, h("summary", {}, `Questions to ask (${f.questions.length})`), h("ul", { class: "ux-note" }, ...f.questions.map(q => h("li", {}, h("b", {}, q.org_name + ": "), q.q)))) : "", h("div", { class: "ux-note" }, "Drafts for you to send; AeroCivic sends nothing.")),
      h("details", { class: "ux-more" }, h("summary", {}, "Known versus not known"), h("div", { class: "fd-kn" },
        ...[["Documented", k.documented, "ok"], ["Data as returned", k.data, "ok"], ["Calculated", k.calculated, "mute"], ["Assumed", k.assumed, "warn"], ["Potential implications (not established)", k.implications, "warn"], ["Missing", k.missing, "bad"]].filter(x => x[1].length).map(([t, l, c]) => h("div", {}, chip(t, c), h("ul", { class: "ux-note" }, ...l.slice(0, 6).map(x => h("li", {}, x))))))),
      f.evidence.length ? h("details", { class: "ux-more" }, h("summary", {}, `Evidence (${f.evidence.length})`), ...f.evidence.map(e => h("div", { class: "ux-note pm-ev" }, chip(String(e.tier).replace(/_/g, " "), /corpus|primary/.test(e.tier) ? "ok" : "mute"), " ", e.url ? h("a", { href: e.url, target: "_blank", rel: "noopener noreferrer" }, e.title) : e.title, e.where ? " · " + e.where : "", h("div", {}, e.says)))) : "",
      h("div", { class: "ux-note" }, "Ranked here because: " + (f.priority_reasons.join("; ") || "fixed domain order") + ".")),
      h("div", { class: "ux-quick" }, o.onAsk ? h("button", { class: "ux-btn", onclick: () => o.onAsk(`Why does "${f.title}" matter for this plan, what should the developer do next, and who should they ask?`) }, "Ask the investigator") : "", h("button", { class: "ux-btn", onclick: () => advOpen("pmap") }, "Open dependency map")));
    return h("details", { class: "ux-more fd" }, h("summary", {}, h("span", { class: "fd-n" }, String(f.rank)), h("span", { class: "fd-t" }, h("b", {}, f.title), h("span", { class: "fd-h" }, f.headline)), ...rsn.map(r => chip(r.replace(/^documented bottleneck:.*/, "linked to a documented bottleneck").replace(/^touched by your change:.*/, "touched by your change"), /bottleneck/.test(r) ? "bad" : /touched/.test(r) ? "warn" : "mute"))), body);
  }
  function devFindings(P, o) {
    o = o || {}; const F = P.packet.findings, n = o.limit || 5, w = h("div", { class: "ux-card ux-fds" }, h("h5", {}, o.title || "What we found, why it matters and what to do ", chip("evidence-labelled · no estimates", "mute")), h("div", { class: "ux-note" }, "Most consequential first. Open one for the data, why it matters, what it could affect, next steps, who to ask and what is not yet known."));
    if (F.bottleneck_scope) w.append(h("div", { class: "ux-note" }, F.bottleneck_scope.text));
    w.append(...F.findings.slice(0, n).map(f => findingView(f, o)));
    if (F.findings.length > n) w.append(h("details", { class: "ux-more" }, h("summary", {}, `All ${F.findings.length} findings`), ...F.findings.slice(n).map(f => findingView(f, o))));
    w.append(h("details", { class: "ux-more" }, h("summary", {}, "How findings are ordered"), h("ul", { class: "ux-note" }, ...F.rules.map(r => h("li", {}, r)))), h("div", { class: "ux-note" }, F.determination)); return w;
  }
  function planWatch() {
    const el = h("div", {}, h("div", { class: "ux-note", role: "status" }, "Checking what matters at this place…")); const my = ++U.seq2;
    getPlan(null).then(P => { const c = devFindings(P, { limit: 3, title: "What matters at this place " }); c.append(h("div", { class: "ux-quick" }, h("button", { class: "ux-btn", onclick: () => advOpen("pmap") }, "Open dependency map")), h("div", { class: "ux-note" }, `Jurisdiction used: ${P.jurisdiction_used}.`)); el.replaceChildren(c); })
      .catch(e => el.replaceChildren(h("div", { class: "ux-card ux-note" }, "What matters at this place could not be built: " + human(e) + " (a gap, not an all-clear).")));
    return el;
  }
  function planImpact(other) {
    return liveCard("What this configuration touches in the planning map", async () => { const P = await getPlan(Object.assign({}, S.assume, { pads: other, charging_units: altCh() })), c = P.consequences, pk = P.packet, n = uniqTouched(c);
      const t = Object.entries(c.touched || {}).flatMap(([k, arr]) => arr.map(x => [x, k])).slice(0, 5);
      return [h("div", { class: "ux-note" }, `Versus ${other} pad${other > 1 ? "s" : ""} and ${altCh()} charging units: ${n} distinct planning-map items touched (an item touched by both pads and chargers counts once), ${(c.downstream_documented || []).length} documented downstream gates, ${(c.organizations || []).length} organizations involved.`),
        h("ul", { class: "ux-find" }, ...t.map(([x, k]) => h("li", {}, h("b", {}, x.title), " ", chip(k.replace("_", " "), "mute"), " ", chip(x.basis.replace(/_/g, " "), x.basis === "documented" ? "ok" : "warn")))),
        h("div", { class: "ux-note" }, `Energy: ${pk.energy ? pk.energy.aircraft_charging_kw + " kW aircraft charging load (inference at " + pk.energy.charger_kw_assumed + " kW per charger); utility capacity unknown." : "no charging units, so no electrical load counted."}`),
        ...(pk.findings ? [h("div", { class: "ux-note" }, h("b", {}, "Findings that change with this configuration: ")), h("ul", { class: "ux-find" }, ...pk.findings.findings.filter(f => f.priority_inputs.touched).slice(0, 4).map(f => h("li", {}, h("b", {}, f.title + ": "), f.headline)))] : []),
        h("div", { class: "ux-quick" }, h("button", { class: "ux-btn", onclick: () => advOpen("pmap") }, "Open dependency map"))]; });
  }
  function explore() {
    const w = h("div"); w.append(h("div", { class: "ux-eyebrow" }, "Explore · choose a location"));
    if (U.note) { w.append(U.note); }
    if (S.sel.lat == null) {
      w.append(h("h2", { class: "ux-h" }, "Where do you want to build?"), h("p", { class: "ux-sub" }, "Search a city or facility in the bar above, click anywhere on the map to place a conceptual location, or start from a suggestion."),
        h("div", { class: "ux-quick" }, ...Object.entries(KNOWN).map(([k, v]) => h("button", { onclick: () => { U.pend = v[2]; setPoint(v[0], v[1]); if (MAP.flyView) MAP.flyView(v[0], v[1], 2600, -55, 0, 1.4); } }, v[2].replace("the ", "").replace(" (unincorporated)", "")))),
        h("div", { class: "ux-card", style: "margin-top:18px" }, h("h5", {}, "What you will get"), "For the place you choose: its jurisdiction, public map context (flood, wetlands, airspace, elevation, traffic), a 3D conceptual facility you can reshape, and a brief showing what each of four stakeholders needs, with evidence and gaps."));
      return w;
    }
    const J = jt(); w.append(h("h2", { class: "ux-h" }, U.place || "Conceptual location"), h("p", { class: "ux-sub" }, `${S.sel.lat}, ${S.sel.lon} `, chip("CONCEPTUAL", "warn"), h("span", { class: "ux-note" }, " a thinking aid, not a proposed site")));
    w.append(h("div", { class: "ux-card" }, h("h5", {}, "Jurisdiction"), h("div", { style: "font-weight:600;font-size:15px" }, J.head), h("div", { class: "ux-note" }, J.note), h("details", { class: "ux-more" }, h("summary", {}, "How this was determined · override"), geoCard())));
    const F = U.facts, card = h("div", { class: "ux-card" }, h("h5", {}, "Around this point"));
    if (!F) card.append(h("div", { class: "ux-note", role: "status" }, "Checking public map layers…")); else if (F.error) card.append(h("div", {}, "Map layers could not be checked: " + F.error), h("button", { class: "ux-btn", onclick: () => { U.factsKey = ""; loadFacts(); render(); } }, "Try again"));
    else { for (const f of F) { const [lab, val, tip] = describe(f); card.append(h("div", { class: "ux-fact" }, h("div", {}, h("b", {}, lab), h("span", { class: "src" }, f.publisher || "")), h("div", { class: "v", style: "text-align:right;max-width:58%", title: tip || "" }, val, tip ? h("span", { class: "src", style: "display:block;text-align:left;white-space:normal" }, tip) : "", h("span", { class: "src" }, f.status === "ok" ? (f.scope && f.scope.kind === "point" ? "at this point" : "within " + ((f.scope && f.scope.radius_m) || "") + " m") : ""))));
      }
      card.append(h("div", { class: "ux-note", style: "margin-top:8px" }, "Returned by each publisher's public service; not independently verified by AeroCivic. These describe the point, not a whole site."), h("details", { class: "ux-more" }, h("summary", {}, "Sources and raw values"), ...F.map(f => h("div", { class: "ux-note", style: "margin:6px 0" }, h("b", {}, f.title), " · " + f.status + (f.retrieved_at ? " · retrieved " + f.retrieved_at : ""), f.attributes && f.attributes[0] ? h("div", { class: "kvs" }, ...Object.entries(f.attributes[0]).slice(0, 6).map(([k, v]) => h("span", { class: "kv" }, h("b", {}, k), " ", String(v)))) : "", f.message ? h("div", {}, f.message) : "")))); }
    w.append(card, planWatch(), h("div", { class: "ux-card" }, h("h5", {}, "On the map"), h("div", { class: "ux-note" }, "Use “Map layers” (top left of the map) to turn on flood, wetlands, airspace and other overlays with their legends, and “Legend” for what the symbols mean.")));
    if (window.AeroMobility) w.append(window.AeroMobility.panel());   /* ground-first mobility comparison (server-computed; shared scenario S.mobility) */
    return w;
  }

  /* ---------- Plan ---------- */
  const scnBody = () => { const b = { before: S.scn.before, after: S.scn.after, location: { lat: S.sel.lat, lon: S.sel.lon } }; if (S.manual) { b.jurisdiction = S.manual.jurisdiction; b.override = { reason: S.manual.reason }; } return b; };
  /* ---------- energy (deterministic, server-side arithmetic in lab/energy.py; display state here) ---------- */
  S.energy = S.energy || { charger_kw: 350, reference_ancillary: false, ev_l2_kw: 0, ev_dcfc_kw: 0, solar: false, solar_kwp: 100, peak_sun_hours: 0, bess: false, bess_kw: 0, bess_kwh: 0, flights_per_day: 0, kwh_per_charge: 0, turnaround_min: 0, operating_hours: 0 };
  function energyBody(chargers) { const e = S.energy, o = { chargers: chargers == null ? S.assume.charging_units : chargers, charger_kw: e.charger_kw, terminal: !!S.assume.terminal };
    if (e.reference_ancillary) o.reference_ancillary = true; for (const k of ["ev_l2_kw", "ev_dcfc_kw", "flights_per_day", "kwh_per_charge", "turnaround_min", "operating_hours"]) if (e[k] > 0) o[k] = e[k];
    if (e.solar && e.peak_sun_hours > 0) { o.solar_kwp = e.solar_kwp; o.peak_sun_hours = e.peak_sun_hours; } if (e.bess && e.bess_kw > 0 && e.bess_kwh > 0) { o.bess_kw = e.bess_kw; o.bess_kwh = e.bess_kwh; } return o; }
  function syncViz() { const e = S.energy; C.setViz({ show: true, electrical: S.assume.charging_units > 0 || e.bess || e.solar, bess: e.bess, solar: e.solar }); }
  function setE(k, v) { S.energy[k] = v; U.analysis = null; syncViz(); S.selComp = null; redraw(); if (U.stage === "plan") paintEnergy(); renderCta && renderCta(); }
  let enEl = null, enSeq = 0;
  async function paintEnergy() { if (!enEl) return; const my = ++enSeq; const n = S.assume.charging_units, base = n === 2 ? 8 : 2; let d;
    try { d = await post("/api/lab/energy", { energy: energyBody(), before: energyBody(base) }); } catch (e) { if (my === enSeq) enEl.replaceChildren(h("div", { class: "ux-note" }, "Could not calculate: " + e.message)); return; } if (my !== enSeq) return;
    const r = d.energy, p = r.peak, c = d.compare; enEl.replaceChildren(demandBlock(p, "aria-live-wrap"),
      h("div", { class: "ux-note" }, `${r.inputs.chargers} charger${r.inputs.chargers === 1 ? "" : "s"} × ${r.inputs.charger_kw} kW, all charging at once` + (Object.keys(p.other_loads_kw).length ? " + other counted loads" : "")),
      c && c.delta_kw !== 0 ? h("div", { class: "ux-note" }, `${hasOther(p) ? "Total facility demand" : "Demand"} versus ${c.before_inputs.chargers} charger${c.before_inputs.chargers === 1 ? "" : "s"} at the same rating: ${c.before_kw.toLocaleString()} kW → ${c.after_kw.toLocaleString()} kW (${c.delta_kw > 0 ? "+" : ""}${c.percent == null ? "n/a" : c.percent + "%"})`) : "",
      r.fdot_planning_baseline.exceeds ? h("div", { class: "ux-note" }, "Above FDOT's planning figure of at least 1 MW per vertiport (a planning statement, not a requirement)." ) : "",
      h("div", { class: "ux-note" }, chip("estimate, not grid capacity", "warn"), " The serving utility decides what capacity exists. Nearby substations do not show available capacity."),
      r.missing.length ? h("details", { class: "ux-more" }, h("summary", {}, `Not calculated (${r.missing.length})`), h("ul", { class: "ux-note" }, ...r.missing.map(m => h("li", {}, m)))) : "", where(d, "energy_inputs", "energy_peak", "fdot_reference", "grid")); }
  function energyCard() {
    const e = S.energy, num = (k, lab, step) => h("label", { class: "ux-note ux-in" }, lab, " ", h("input", { type: "number", min: "0", step: String(step || 1), value: String(e[k]), "aria-label": lab, onchange: ev => setE(k, Math.max(0, +ev.target.value || 0)) })),
      chk = (k, lab) => h("label", { class: "ux-note" }, h("input", Object.assign({ type: "checkbox", onchange: ev => setE(k, ev.target.checked) }, e[k] ? { checked: "checked" } : {})), " ", lab);
    enEl = h("div", { class: "ux-energy" });
    const w = h("div", { class: "ux-card" }, h("h5", {}, "Electricity (estimated)"), h("div", { class: "ux-row" }, h("b", {}, "Power per charger"), h("div", { class: "ux-seg", role: "group", "aria-label": "Power per charger" }, ...[150, 350, 500, 1000].map(v => h("button", { "aria-pressed": String(e.charger_kw === v), onclick: () => setE("charger_kw", v) }, v === 1000 ? "1 MW" : v + " kW")))),
      h("div", { class: "ux-note" }, "Charger rating is an assumption; check which aircraft accept it with the manufacturer."), enEl,
      h("details", { class: "ux-more" }, h("summary", {}, "Energy options"), chk("reference_ancillary", "Add FDOT example lighting, HVAC and building loads (28 kW)"), num("ev_l2_kw", "Ground vehicle Level 2 chargers (kW)"), num("ev_dcfc_kw", "Ground vehicle DC fast chargers (kW)"),
        num("flights_per_day", "Flights per day"), num("kwh_per_charge", "kWh per aircraft charge"), num("turnaround_min", "Charging turnaround (min)"), num("operating_hours", "Operating hours per day"),
        chk("solar", "Show solar canopy"), e.solar ? h("div", {}, num("solar_kwp", "Solar size (kWp)"), num("peak_sun_hours", "Site peak sun hours (enter your own)", 0.1)) : "", chk("bess", "Show battery storage"), e.bess ? h("div", {}, num("bess_kw", "Storage power (kW)"), num("bess_kwh", "Storage energy (kWh)")) : "")); setTimeout(paintEnergy, 0); return w; }
  function setA(k, v) { S.assume[k] = v; S.compEv = null; S.intel = null; S.selComp = null; U.analysis = null; syncViz(); redraw(); render(); }

  /* Programmatic scenario update used by the design investigation card (after the user confirms). Same cache invalidation as setA; nothing is applied silently. */
  window.AeroShell = { interp: () => U.interp || null, saveProject, exportBrief: () => { const A = U.analysis; if (A && A.R) { download("aerocivic_planning_brief.html", briefHtml(A), "text/html"); return true; } return false; }, go, stage: () => U.stage, purpose: () => U.purpose || null, setPurpose: p => { U.purpose = p || null; }, setScenario(ch) { if (ch.assumptions) Object.assign(S.assume, ch.assumptions); if (ch.energy) { S.energy = S.energy || {}; Object.assign(S.energy, ch.energy); } S.compEv = null; S.intel = null; S.selComp = null; U.analysis = null; S.scn = null; syncViz(); redraw(); render(); } };
  function plan() {
    const A = S.assume, w = h("div"); w.append(h("div", { class: "ux-eyebrow" }, "Design · configure your proposal"), h("h2", { class: "ux-h" }, "Shape the conceptual facility"), h("p", { class: "ux-sub" }, "Illustrative layout for thinking, not a design. Nothing here is validated or approved."));
    const num = (k, lo, hi, lab) => h("div", { class: "ux-row" }, h("b", {}, lab), h("div", { class: "ux-seg", role: "group", "aria-label": lab }, ...Array.from({ length: hi - lo + 1 }, (_, i) => h("button", { "aria-pressed": String(A[k] === lo + i), onclick: () => setA(k, lo + i) }, String(lo + i)))));
    w.append(h("div", { class: "ux-card" }, num("pads", 1, 4, "Landing pads"), h("div", { class: "ux-row" }, h("b", {}, "Charging bays (units)"), h("div", { class: "ux-seg", role: "group", "aria-label": "Charging units" }, h("button", { onclick: () => setA("charging_units", Math.max(0, A.charging_units - 2)), "aria-label": "fewer charging units" }, "−"), h("button", { disabled: "disabled", style: "min-width:46px" }, String(A.charging_units)), h("button", { onclick: () => setA("charging_units", Math.min(8, A.charging_units + 2)), "aria-label": "more charging units" }, "+"))),
      h("div", { class: "ux-row" }, h("b", {}, "Passenger terminal"), h("div", { class: "ux-seg", role: "group", "aria-label": "Passenger terminal" }, h("button", { "aria-pressed": String(!!A.terminal), onclick: () => setA("terminal", true) }, "Yes"), h("button", { "aria-pressed": String(!A.terminal), onclick: () => setA("terminal", false) }, "No"))),
      h("details", { class: "ux-more" }, h("summary", {}, "More options"), h("label", { class: "ux-note" }, "Aircraft class ", h("select", { "aria-label": "Aircraft class", onchange: ev => { A.aircraft_class = ev.target.value; U.analysis = null; } }, ...["generic eVTOL, small", "generic eVTOL, medium"].map(v => h("option", Object.assign({ value: v }, v === A.aircraft_class ? { selected: "selected" } : {}), v)))), h("div", { class: "ux-note" }, "Scale: use the “True size / ×3” control on the map (×3 is labelled exaggerated)."))));
    w.append(energyCard()); syncViz();
    w.append(h("div", { class: "ux-card" }, h("h5", {}, "Inspect in 3D"), h("div", { class: "ux-note" }, "Drag to orbit, scroll or pinch to zoom. Click the pad, aircraft, terminal, charging or access road to see who cares about it. Use Fit site, Fit selected and the Architectural / Geographic switch at the bottom of the map."), S.selComp && S.intel ? h("div", { style: "margin-top:8px" }, intelCard(S.intel)) : ""));
    const cmp = h("div", { class: "ux-note" }, "Pick a layout to compare with."), other = A.pads > 1 ? 1 : 4;
    const sel = h("select", { "aria-label": "Compare with", onchange: ev => runCmp(+ev.target.value) }, ...[1, 2, 3, 4].filter(n => n !== A.pads).map(n => h("option", Object.assign({ value: n }, n === other ? { selected: "selected" } : {}), n + " pad" + (n > 1 ? "s" : ""))));
    async function runCmp(n) { S.scn = { before: { pads: n }, after: { pads: A.pads } }; cmp.textContent = "Comparing…"; try { const d = await post("/api/lab/intel", scnBody()), a = d.compare.affected_issues; cmp.replaceChildren(h("div", {}, `Going from ${n} to ${A.pads} pad${A.pads > 1 ? "s" : ""} touches ${a.length} planning question${a.length === 1 ? "" : "s"}:`), h("ul", { class: "ux-note" }, ...a.slice(0, 6).map(x => h("li", {}, x.issue, " ", chip(x.basis, x.basis === "hypothesis" ? "warn" : "mute")))), h("div", { class: "ux-note" }, "Assumption changes only; no engineering or environmental effect is calculated."), h("button", { class: "ux-btn", onclick: () => advOpen("scn") }, "Full comparison")); } catch (e) { cmp.textContent = "Could not compare: " + e.message; } }
w.append(h("div", { class: "ux-card" }, h("h5", {}, "Compare layouts (planning dependencies only; not simulated)"), h("div", { class: "ux-row" }, h("span", {}, "Compare ", A.pads + " pad" + (A.pads > 1 ? "s" : ""), " with"), sel), cmp), planImpact(other)); setTimeout(() => runCmp(other), 0);
    return w;
  }

  /* ---------- Understand ---------- */
  const akey = () => JSON.stringify([S.sel.lat, S.sel.lon, S.assume, S.manual, S.scn, S.energy]);
  async function analyze(force) {
    const k = akey(); if (!force && U.analysis && U.analysis.key === k && U.analysis.R) return U.analysis;
    const A = U.analysis = { key: k, steps: [], R: null }; const step = async (label, fn) => { const s = { label, st: "run", t: 0, msg: "" }; A.steps.push(s); paintProg(); const t0 = performance.now(); try { s.msg = await fn(); s.st = s.msg && /^\u0000gap/.test(s.msg) ? "gap" : "ok"; s.msg = (s.msg || "").replace(/^\u0000gap/, ""); } catch (e) { s.st = "gap"; s.msg = human(e); s.raw = e.message; s.err = true; s.raw = e.message; s.msg = human(e); } s.t = Math.round(performance.now() - t0); paintProg(); return s; };
    S.scn = S.scn || { before: { pads: 1 }, after: { pads: S.assume.pads } }; if (S.scn.after.pads !== S.assume.pads) S.scn = { before: { pads: S.assume.pads > 1 ? 1 : 4 }, after: { pads: S.assume.pads } }; A.key = akey();
    await step("Jurisdiction from boundary data", async () => { if (!S.geo) await resolveGeo(); return jt().head; });
    await step("Public map layers", async () => { const F = await loadFacts(); if (!F || F.error) return "\u0000gap" + (F && F.error || "not returned"); const ok = F.filter(f => f.status === "ok").length; return `${ok} of ${F.length} layers returned data; ${F.filter(f => ["unavailable", "not_loaded", "outdated", "not_supported_for_area"].includes(f.status)).length} unavailable (gaps)`; });
    const s3 = await step("Planning evidence and the four perspectives", async () => { const comp = undefined; A.R = await post("/api/lab/brief", { jurisdiction: S.manual ? S.manual.jurisdiction : undefined, override: S.manual ? { reason: S.manual.reason } : undefined, assumptions: S.assume, component: comp, location: { lat: S.sel.lat, lon: S.sel.lon }, energy: energyBody(), questions: true }); S.brief = A.R; S.briefKey = JSON.stringify([S.sel, S.assume, S.selComp, S.manual]); const b = A.R.brief.summary; return `${b.issues} planning questions · ${b.captured_pages} captured pages · ${b.identified_sources} sources identified · ${b.missing_items} missing`; });
    if (s3.err) { paintProg(); return A; }
    await step("Effect of your layout choices", async () => { A.ix = await post("/api/lab/intel", scnBody()); const a = A.ix.compare.affected_issues; return `${a.length} planning question${a.length === 1 ? "" : "s"} touched by ${A.ix.compare.before.pads} → ${A.ix.compare.after.pads} pads`; });
    await step("Planning dependencies, bottlenecks and who to coordinate with", async () => { A.plan = await getPlan(beforeCfg()); const pk = A.plan.packet, c = A.plan.consequences; return `${pk.touches.counts.considerations} things to check · ${pk.delays.documented_bottlenecks.length} documented bottlenecks · ${pk.contacts.length} organizations` + (c ? ` · ${uniqTouched(c)} distinct planning-map items touched by the change` : ""); });
    await step("Shared brief assembled", async () => { A.impact = await post("/api/lab/impact", Object.assign(scnBody(), { energy_before: energyBody(S.assume.charging_units === 2 ? 8 : 2), energy_after: energyBody() })); return "ready to export"; });
    fillExport(); renderCta(); return A;
  }
  let progEl = null;
  function paintProg() { if (!progEl || !U.analysis) return; progEl.replaceChildren(...U.analysis.steps.map(s => h("li", { class: s.st }, h("span", { class: "dot" }), h("div", {}, h("div", {}, s.label), s.msg ? h("div", { class: "t" }, s.msg) : "")))); }
  async function understand() {
    const w = h("div"); w.append(h("div", { class: "ux-eyebrow" }, "Understand · what it could affect and who to ask"));
    const k = akey(); let A = U.analysis;
    if (!A || A.key !== k || !A.R) {
      w.append(h("h2", { class: "ux-h" }, "Investigating your plan"), h("p", { class: "ux-sub" }, "Each step below is a real request. Nothing is simulated and no AI model is used."), h("div", { class: "ux-card" }, (progEl = h("ul", { class: "ux-prog", role: "status" }))));
      $("body").replaceChildren(w); paintProg(); U.pending = U.pending || analyze(true).finally(() => { U.pending = null; }); A = await U.pending; renderCta(); if (!A.R) return h("div", {}, w, h("div", { class: "ux-card" }, "The brief could not be built. See the step above; nothing was invented."), h("button", { class: "ux-btn", onclick: () => { U.analysis = null; render(); } }, "Try again"));
      return build(A);
    }
    return build(A);
  }
  function energyUnderstand(A) {
    const e = R_energy(A); if (!e) return "";
    const p = e.peak, ie = A.impact && A.impact.energy, c = ie && ie.compare;
    return h("div", { class: "ux-card" }, h("h5", {}, "Electricity and utility coordination ", chip("estimate, not grid capacity", "warn")),
      demandBlock(p),
      h("div", { class: "ux-note" }, `${e.inputs.chargers} × ${e.inputs.charger_kw} kW chargers, ${e.inputs.simultaneous} charging at once` + (c ? `. ${hasOther(e.peak) ? "Total facility demand" : "Charging-only demand"} versus ${c.before_kw.toLocaleString()} kW for the comparison layout (${c.delta_kw > 0 ? "+" : ""}${c.percent == null ? "n/a" : c.percent + "%"}).` : ".")),
      h("div", { class: "ux-note" }, "Contextual stakeholders to consult (investigation topics; no participation is implied):"),
      h("ul", { class: "ux-note" }, ...e.stakeholders.map(x => h("li", {}, h("b", {}, x.name), ": ", x.topics.join("; ")))),
      h("div", { class: "ux-note" }, e.grid.statement), e.missing.length ? h("details", { class: "ux-more" }, h("summary", {}, `Not calculated (${e.missing.length})`), h("ul", { class: "ux-note" }, ...e.missing.map(m => h("li", {}, m)))) : "",
      h("div", { class: "ux-note" }, `Reference: ${e.source.title}, ${e.source.date}, table “${e.source.table}”, ${e.source.printed_page}.`)); }
  function regCard() {
    const box = h("div", { class: "ux-note" }, "Loading guidance versions…"), w = h("div", { class: "ux-card" }, h("h5", {}, "FAA guidance: current and draft ", chip("draft is not a requirement", "warn")), box);
    post("/api/lab/regulatory_change", { jurisdiction: S.manual ? S.manual.jurisdiction : undefined, override: S.manual ? { reason: S.manual.reason } : undefined, assumptions: S.assume, location: { lat: S.sel.lat, lon: S.sel.lon } }).then(d => { const r = d.regulatory, f = r.findings[0];
      box.replaceChildren(h("ul", { class: "ux-note" }, h("li", {}, h("b", {}, "Current: "), "FAA Engineering Brief 105A (vertiport design), supplement to AC 150/5390-2D."), h("li", {}, h("b", {}, "Draft: "), "AC 150/5390-4, Vertical Flight Aircraft Infrastructure Design. Once finalized it would cancel EB 105A and AC 150/5390-2D. Comments are due 2027-01-11 per the FAA page (updated 2026-10-23).")),
        h("div", { class: "ux-note" }, r.findings.length ? `${r.findings.length} planning questions rely on guidance the draft would replace. Provision-level differences are not computed (texts not ingested). Treat EB 105A as current until a final circular is published.` : "No planning question in this brief relies on the guidance pair."),
        r.findings.length ? h("details", { class: "ux-more" }, h("summary", {}, "Which questions"), h("ul", { class: "ux-note" }, ...r.findings.map(x => h("li", {}, x.issue)))) : "", h("div", { class: "ux-note" }, "Source: FAA, airports/new_entrants/aam_infrastructure, read 2026-11-28. " + r.determination)); }).catch(e => { box.textContent = "Could not load: " + e.message; });
    return w; }
  function questionsCard(A) { const q = A.R.planning_questions; if (!q) return "";
    return h("div", { class: "ux-card" }, h("h5", {}, "Planning questions to consider ", chip("our wording", "mute")), h("ul", { class: "ux-note" }, ...q.questions.slice(0, 6).map(x => h("li", {}, x.q))),
      q.questions.length > 6 ? h("details", { class: "ux-more" }, h("summary", {}, `All ${q.questions.length} questions`), h("ul", { class: "ux-note" }, ...q.questions.slice(6).map(x => h("li", {}, x.q)))) : "",
      h("div", { class: "ux-note" }, `Seeded from topics in the ${q.source.title} (${q.source.date}), ${q.source.sections[0]}. Not checked against the PDF pages.`)); }
  function projectsCard(A) { const p = A.R.comparable_projects; if (!p || !p.length) return "";
    return h("div", { class: "ux-card" }, h("h5", {}, "Documented comparable projects ", chip("cited, no causes inferred", "mute")),
      h("ul", { class: "ux-note" }, ...p.slice(0, 4).map(x => h("li", {}, h("b", {}, x.name), " (", x.location, "): ", x.status.split(". ")[0] + "."))),
      p.length > 4 ? h("details", { class: "ux-more" }, h("summary", {}, `More (${p.length - 4})`), h("ul", { class: "ux-note" }, ...p.slice(4).map(x => h("li", {}, h("b", {}, x.name), " (", x.location, "): ", x.status.split(". ")[0] + ".")))) : "",
      h("div", { class: "ux-note" }, "Seed list from public sources read on 2026-11-28; not a complete record. No rejected or cancelled siting decision has been verified yet.")); }
  const R_energy = A => A && A.R && A.R.energy;
  const KIND_CLS = { official_data: "ok", user_assumption: "warn", deterministic_calculation: "mute", retrieved_evidence: "ok", ai_interpretation: "warn", unavailable: "bad" };
  const KIND_SHORT = { official_data: "official data", user_assumption: "your assumption", deterministic_calculation: "calculation", retrieved_evidence: "retrieved evidence", ai_interpretation: "AI interpretation", unavailable: "unavailable" };
  function where(R, ...ids) {   /* one consistent, collapsed "Where does this come from?" for any card; the records are the same ones the exports carry */
    const P = R && R.provenance || {}, rs = ids.map(i => P[i]).filter(Boolean); if (!rs.length) return "";
    return h("details", { class: "ux-where" }, h("summary", {}, "Where does this come from?"), ...rs.map(r => h("div", { class: "ux-wr" }, h("div", {}, chip(KIND_SHORT[r.kind], KIND_CLS[r.kind]), " ", h("b", {}, r.claim)),
      h("div", { class: "ux-note" }, h("b", {}, "Source: "), r.url ? h("a", { href: r.url, target: "_blank", rel: "noopener noreferrer" }, r.source) : r.source), r.verification ? h("div", { class: "ux-note" }, h("b", {}, "Verified: "), r.verification) : "", r.method ? h("div", { class: "ux-note" }, h("b", {}, "Method: "), r.method) : "", r.limits ? h("div", { class: "ux-note" }, h("b", {}, "Limits: "), r.limits) : "")));
  }
  /* The Investigate form keeps numbers as typed strings; the server accepts only numbers or blank, so convert before saving (the earlier Save button sent "2.5" and was rejected with HTTP 400). */
  function stressForSave() { const I = window.AeroInvest.in, n = v => { if (v === "" || v == null) return ""; const x = Number(v); return isFinite(x) ? x : ""; }; return { grid_mw: n(I.grid_mw), arrival_interval_min: n(I.arrival_interval_min), max_delay_min: n(I.max_delay_min), policy: String(I.policy || "fcfs"), demand_mix: String(I.demand_mix || "uniform") }; }
  async function saveProject(name) {
    const nm = name || `${S.assume.pads}-pad vertiport, ${U.place || "location"}`;
    try { await post("/api/lab/investigations/save", Object.assign({ name: nm }, { location: { lat: S.sel.lat, lon: S.sel.lon }, assumptions: S.assume, ui_energy: S.energy }, window.AeroInvest ? { ui_stress: stressForSave() } : {}, S.manual ? { jurisdiction: S.manual.jurisdiction, override: { reason: S.manual.reason } } : {})); return "Saved to your projects: " + nm; } catch (er) { try { console.error("save project failed:", er && er.message || er); } catch (_) {} return human(er); }
  }
  const human = e => { const m = String(e && e.message || e); return /Failed to fetch|NetworkError|Load failed/i.test(m) ? "The lab server is not reachable. Check that it is still running, then try again." : /404|not found/i.test(m) ? "This feature needs the latest server version. Restart the lab server and try again." : "Something went wrong. Nothing was changed; please try again."; };
  const GAPS = { no_documents_captured: j => `We do not have ${j}'s code text yet, so local rules are not covered.`, coverage_not_captured: () => "", unresolved_cross_reference: () => "Some provisions refer to sections we have not captured." };
  const hasOther = p => p && Object.keys(p.other_loads_kw || {}).length > 0;
  const demandBlock = (p, cls) => h("div", { class: cls || "" }, h("div", { class: "ux-big" }, kwTxt(p.aircraft_charging_kw), h("small", {}, " aircraft charging demand (charging only)")), hasOther(p) ? h("div", { class: "ux-note" }, h("b", {}, "Total facility demand: " + kwTxt(p.total_peak_kw)), " = charging plus other counted loads you added (" + Object.entries(p.other_loads_kw).map(([k, v]) => k.replace(/_/g, " ") + " " + kwTxt(v)).join(", ") + ").") : h("div", { class: "ux-note" }, "No other loads counted, so total facility demand equals charging only."));
  const kwTxt = k => k >= 1000 ? (Math.round(k / 100) / 10) + " MW" : Math.round(k) + " kW";
  function bar(v, max, cls) { return h("div", { class: "ux-bar " + cls }, h("i", { style: "width:" + Math.max(3, Math.round(100 * v / (max || 1))) + "%" })); }
  function cmpRow(label, a, p, fmt) { const m = Math.max(a, p, 1); return h("div", { class: "ux-cmprow" }, h("div", { class: "ux-cmplab" }, label), h("div", { class: "ux-cmpcell" }, h("b", {}, fmt(p)), bar(p, m, "cur")), h("div", { class: "ux-cmpcell" }, h("b", {}, fmt(a)), bar(a, m, "alt"))); }
  function keyChanges(A, aff) {
    const e = R_energy(A), ie = A.impact && A.impact.energy, c = ie && ie.compare, n = S.assume.pads, alt = S.scn.before.pads, ch = S.assume.charging_units, altCh = ch === 2 ? 8 : 2, w = h("div", { class: "ux-card ux-key" });
    const peak = c ? c.after_kw : e ? e.peak.total_peak_kw : null, peakAlt = c ? c.before_kw : null;
    w.append(h("h5", {}, "What changes"));
    if (peak != null) w.append(h("div", { class: "ux-big" }, kwTxt(peak), h("small", {}, e && hasOther(e.peak) ? " estimated peak, total facility demand (charging plus other counted loads)" : " estimated peak, aircraft charging only (no other loads counted)"), c && c.percent != null ? h("span", { class: "ux-delta " + (c.delta_kw > 0 ? "up" : "down") }, (c.delta_kw > 0 ? "+" : "") + c.percent + "% vs the alternative") : ""));
    w.append(h("ul", { class: "ux-find" }, h("li", {}, h("b", {}, "Current proposal: "), `${n} pad${n > 1 ? "s" : ""}, ${ch} charging unit${ch === 1 ? "" : "s"}. `, h("b", {}, "Alternative: "), `${alt} pad${alt > 1 ? "s" : ""}, ${altCh} unit${altCh === 1 ? "" : "s"}.`), aff.length ? h("li", {}, h("b", {}, aff.length + " planning questions"), " in the issue matrix are touched by the pad-count change (the planning map below counts its own items, including charger-driven ones).") : "", h("li", {}, "Electricity figures are estimates from your assumptions, ", h("b", {}, "not verified grid capacity"), ".")));
    w.append(h("div", { class: "ux-cmp", role: "table", "aria-label": "Alternative proposal versus your proposal" }, h("div", { class: "ux-cmprow ux-cmphead" }, h("div"), h("div", {}, "Current proposal"), h("div", {}, "Alternative")), cmpRow("Landing pads", alt, n, v => v), cmpRow("Charging units", altCh, ch, v => v), peakAlt != null ? cmpRow("Peak demand", peakAlt, peak, kwTxt) : "", aff.length ? h("div", { class: "ux-note" }, "Comparison changes assumptions only; no engineering or environmental effect is calculated.") : ""));
    w.append(where(A.R, "energy_peak", "energy_inputs", "fdot_reference", "grid", "scenario")); return w;
  }
  const short = s => (STK[s] || s).replace(/ \(.*/, "");
  function findingsCard(b, R) {
    const X = {}; for (const x of (R.evidence_excerpts || [])) (X[x.issue_id] = X[x.issue_id] || []).push(x);
    const rows = b.matrix.slice().sort((x, y) => (y.missing_evidence.length + y.unresolved_questions.length) - (x.missing_evidence.length + x.unresolved_questions.length)), top = rows.slice(0, 5);
    const item = r => h("details", { class: "ux-more ux-fi" }, h("summary", {}, h("span", {}, r.issue), " ", ...r.stakeholders.map(s => chip(short(s), "mute")), r.missing_evidence.length ? chip(r.missing_evidence.length + " missing", "warn") : ""),
      ...(X[r.id] || []).map(x => h("blockquote", { class: "ux-quote" }, "\u201c" + x.text + "\u201d", h("cite", {}, ` ${x.doc_id} p.${x.page}`))),
      r.next_actions[0] ? h("div", { class: "ux-next" }, h("b", {}, "Next: "), r.next_actions[0]) : "",
      h("div", { class: "small" }, ...r.captured_evidence.map(e => h("div", { title: e.relevance_note || "" }, chip(e.relevance === "supporting" ? "supporting" : "contextual: read to judge", e.relevance === "supporting" ? "ok" : "warn"), ` ${e.doc_id} p.${e.page} `, h("button", { class: "pbtn", onclick: ev => showPage(ev.target.parentElement, e.doc_id, e.page) }, "Show text"), e.relevance === "supporting" ? h("div", { class: "ux-note" }, "Supports: " + e.relevance_note) : "")), (r.keyword_matches || []).length ? h("details", { class: "ux-more" }, h("summary", {}, `Keyword matches only (${r.keyword_matches.length}): not evidence for this issue`), ...r.keyword_matches.map(e => h("div", {}, chip("keyword only", "mute"), ` ${e.doc_id} p.${e.page} (${(e.matched_terms || []).join(", ")}) `, h("button", { class: "pbtn", onclick: ev => showPage(ev.target.parentElement, e.doc_id, e.page) }, "Show text")))) : "", ...r.identified_sources.map(s => h("div", {}, chip("identified, not read", "warn"), " ", h("a", { href: s.url, target: "_blank", rel: "noopener noreferrer" }, s.title))), ...r.missing_evidence.map(m => h("div", {}, chip("missing", "bad"), " " + m.what)), r.unresolved_questions.length ? h("div", { style: "margin-top:6px" }, h("b", {}, "Open: "), r.unresolved_questions.join(" · ")) : ""));
    return h("div", { class: "ux-card" }, h("h5", {}, `Top findings to resolve (${rows.length})`), ...top.map(item), rows.length > 5 ? h("details", { class: "ux-more" }, h("summary", {}, `Show ${rows.length - 5} more`), ...rows.slice(5).map(item)) : "", where(R, "matrix", "local_evidence"));
  }
  function toolFindings(r) {
    const tf = r.tool_findings || [], by = {}; for (const x of tf) by[x.tool] = x.result; const li = [];
    if (by.energy_estimate) { const e = by.energy_estimate; li.push(h("li", {}, h("b", {}, "Electricity: "), `about ${kwTxt(e.peak_kw)} estimated peak demand` + (e.exceeds_fdot_1mw_planning_baseline ? ", above" : ", below") + " FDOT's 1 MW planning figure (a statement, not a requirement). " + e.grid)); }
    if (by.regulatory_status) { const g = by.regulatory_status; li.push(h("li", {}, h("b", {}, "FAA guidance: "), `current is ${g.current.title}; ${g.draft.title} is a ${g.draft.status}.`)); }
    if (by.obstacles_near) { const o = by.obstacles_near; li.push(h("li", {}, h("b", {}, "FAA obstacles: "), o.status === "ok" ? `${o.count} recorded within range; tallest ${o.tallest[0] ? o.tallest[0].agl_ft + " ft AGL at " + o.tallest[0].distance_m + " m" : "n/a"} (unverified entries possible; data currency ${String(o.vintage && o.vintage.data_currency || "").replace("CURRENCY DATE = ", "")}). Not a clearance finding.` : "none recorded in range, or data unavailable (not a clearance finding).")); }
    if (by.development_findings) { const g = by.development_findings; li.push(h("li", {}, h("b", {}, "Developer findings: "), g.findings.slice(0, 3).map(x => x.title + " (" + x.ranked_because.join("; ") + ")").join(" · ") + ". Why they matter, next steps and questions are in the findings above.")); }
    if (by.planning_considerations) { const g = by.planning_considerations; li.push(h("li", {}, h("b", {}, "Planning considerations: "), `${g.count} to check; documented bottlenecks: ` + g.documented_bottlenecks.map(x => x.title).join("; ") + ". Open the dependency map for order, owners and questions.")); }
    if (by.comparable_projects && by.comparable_projects.projects.length) li.push(h("li", {}, h("b", {}, "Documented projects: "), by.comparable_projects.projects.slice(0, 3).map(p => p.name + " (" + p.location + ")").join("; ") + ". " + by.comparable_projects.note));
    return li.length ? h("div", { class: "ux-found" }, h("h5", {}, "What the agent found ", chip("deterministic tools · cited seed data", "mute")), h("ul", {}, ...li)) : "";
  }
  function invResult(r, A, b) {   /* plain-language result; the recorded steps, hashes and tool names go to Technical Details */
    const w = h("div", { class: "ux-invout" }); w.append(toolFindings(r));
    const pages = r.evidence_pages || [];
    if (pages.length) w.append(h("div", { class: "ux-found" }, h("h5", {}, `${pages.length} page${pages.length === 1 ? "" : "s"} in captured documents may be relevant`), h("ul", {}, ...pages.slice(0, 5).map(e => h("li", {}, `${e.doc_id}, page ${e.page} `, h("button", { class: "pbtn", onclick: ev => showPage(ev.target.parentElement, e.doc_id, e.page) }, "Show text"))))));
    const seen = new Set(), notes = (r.gaps || []).map(g => (GAPS[g.code] || (() => ""))(r.jurisdiction || b.jurisdiction)).filter(x => x && !seen.has(x) && seen.add(x));
    if (r.status === "planner_invalid") w.append(h("div", { class: "ux-note" }, "The assistant could not decide what to check, so nothing was concluded."));
    else if (!pages.length && !r.tool_findings) w.append(h("div", { class: "ux-note" }, "No captured document answers this yet, which is not proof that no rule applies."));
    for (const n of notes.filter(n => !/do not have/.test(n))) w.append(h("div", { class: "ux-note" }, n));
    w.append(h("div", { class: "ux-note" }, "This lists what to read. It does not say whether anything is allowed, suitable or compliant."));
    if (A.invTech) A.invTech.replaceChildren(renderInv(r)); return w;
  }
  /* Contextual 3D highlight: a limiting resource from the simulation -> the conceptual component(s) that represent it IN THE CURRENT SCENARIO. Only components that exist in the layout are highlighted; nothing is added or invented. */
  const RES_KEYS = { "landing pads": k => /^pad\d/.test(k), pads: k => /^pad\d/.test(k), chargers: k => /^charging\d/.test(k), "grid supply": k => k === "electrical", grid: k => k === "electrical", storage: k => k === "bess", power: k => k === "electrical" || k === "bess" };
  window.AeroShell.highlight = function (resource) {
    const f = RES_KEYS[String(resource || "").toLowerCase()]; if (!f) return { keys: [], note: "No 3D component represents this resource." };
    const keys = C.siteLayout(S.assume, S.exag).filter(o => !o.context && f(o.key)).map(o => o.key);
    try { if (MAP && MAP.highlight) MAP.highlight(keys); } catch (e) { }
    if (keys.length) { S.selComp = keys[0]; }
    return { keys, note: keys.length ? "Highlighted on the conceptual 3D site: " + keys.length + " component(s). Positions are illustrative; this marks which part of the layout the limit concerns, not where anything must be built." : "Your scenario has no conceptual component for this resource (for example no storage was entered), so nothing is highlighted." };
  };
  function open3D(key) { closeAdv(); S.selComp = key; try { if (MAP.highlight) MAP.highlight(key); } catch (e) { } redraw(); }
  function planningCard(A) {
    const P = A.plan; if (!P) return h("div", { class: "ux-card ux-note" }, "The planning dependency map could not be built for this plan. Nothing was invented.");
    const pk = P.packet, c = P.consequences, bott = pk.delays.documented_bottlenecks, T = {}; if (c) for (const [k, arr] of Object.entries(c.touched || {})) for (const x of arr) (T[x.id] = T[x.id] || { x, by: [] }).by.push(k.replace("_", " "));
    const top = Object.values(T).slice(0, 4), order = pk.sequence.gates.map(g => g.items.map(i => (pk.investigate.find(x => x.id === i) || { title: ({ "m:construction": "Construction start", "m:operations": "Operations" })[i] || i }).title));
    const ob = pk.obstacles, obTxt = ob.status === "ok" ? `${ob.count} FAA-recorded obstacle${ob.count === 1 ? "" : "s"} within the search area (tallest ${ob.tallest[0] ? ob.tallest[0].agl_ft + " ft AGL, " + ob.tallest[0].distance_m + " m away" : "n/a"}); data currency ${ob.vintage.data_currency.replace("CURRENCY DATE = ", "")}. Not a clearance finding.` : ob.status === "none_at_point" ? "No FAA-recorded obstacles in the search area (a data result, not clearance)." : "FAA obstacle data not available for this point: a gap, not an all-clear.";
    return h("div", { class: "ux-card ux-pmcard" }, h("h5", {}, "What could delay this, and who to coordinate with ", chip("evidence-labelled · no estimates", "mute")), PLAN_UI.summary(P),
      h("ul", { class: "ux-find" },
        ...bott.map(b => h("li", {}, h("b", {}, b.title + ": "), b.note)),
        h("li", {}, h("b", {}, "Documented order: "), pk.sequence.gates.slice(0, 3).map((g, i) => `(${i + 1}) ` + g.items.slice(0, 3).map(id => (pk.investigate.find(x => x.id === id) || { title: id }).title).join(", ") + (g.items.length > 3 ? ` +${g.items.length - 3}` : "")).join(" → ") + " → construction → operations. Utility engagement should start early, in parallel (FAA, FDOT)."),
        h("li", {}, h("b", {}, "Obstacles: "), obTxt, ob.status === "ok" ? [" ", h("button", { class: "pbtn", onclick: () => { AeroShell.go("explore"); setTimeout(() => { try { S.layers.obst = true; renderLayers(); window.AeroObstacles && window.AeroObstacles.toggle(true); } catch (e) { } }, 600); } }, "Show these on the map")] : ""),
        top.length ? h("li", {}, h("b", {}, "Your change touches: "), top.map(t => t.x.title + " (" + t.by.join(", ") + ")").join("; ") + (Object.keys(T).length > 4 ? ` and ${Object.keys(T).length - 4} more` : "")) : ""),
      h("div", { class: "ux-quick" }, h("button", { class: "ux-btn primary", onclick: () => advOpen("pmap") }, "Open dependency map"), h("button", { class: "ux-btn", onclick: () => download("aerocivic_planning_packet.md", P.markdown, "text/markdown") }, "Export planning packet")),
      h("div", { class: "ux-note" }, "Seeded from FDOT, FAA, NASA and cited cases; gaps are shown, not filled. " + pk.determination));
  }
  async function pmapPanel() {
    const A = U.analysis; if (!A || !A.plan) { if (S.sel.lat == null) return h("div", { class: "ux-card" }, "Choose a location first."); A && (A.plan = await getPlan(beforeCfg())); }
    const P = (A && A.plan) || await getPlan(beforeCfg());
    return h("div", {}, h("p", { class: "ux-sub" }, `${S.assume.pads} pad${S.assume.pads > 1 ? "s" : ""}, ${S.assume.charging_units} charging unit${S.assume.charging_units === 1 ? "" : "s"}, ${P.jurisdiction_used}. Change the plan and this map updates.`),
      PLAN_UI.map(P, { onAsk: q => { closeAdv(); go("understand"); setTimeout(() => A && A.ask && A.ask(q), 400); }, on3D: open3D }));
  }
  PANELS.pmap = pmapPanel; ADV.pmap = "Planning dependency map"; ADVSET.add("pmap");
  function investigateCard(A, b) {
    const n = S.assume.pads, ch = S.assume.charging_units, out = h("div"), q = h("input", { type: "text", class: "ux-bigin", "aria-label": "Ask a question about this plan", placeholder: "Ask about this plan: charging power, FAA guidance, similar projects…", maxlength: 300 });
    async function run(text) { const t = (text || q.value || "").trim(); if (!t) return; out.replaceChildren(h("div", { class: "ux-note", role: "status" }, "Investigating…")); try { const r = await post("/api/lab/investigate", { question: t, jurisdiction: b.jurisdiction, context: { assumptions: S.assume, energy: { chargers: ch, charger_kw: S.energy.charger_kw } } }); out.replaceChildren(invResult(r, A, b)); A.inv = true; renderCta(); } catch (e) { out.replaceChildren(h("div", { class: "ux-note" }, human(e))); } }
    A.ask = run; A.runInv = () => { const el = document.getElementById("ux-inv"); if (el) el.scrollIntoView({ behavior: "smooth", block: "start" }); return run(`How do charging power and draft FAA guidance affect a ${n}-pad vertiport with ${ch} charging units, and what comparable projects exist?`); };
    q.onkeydown = ev => { if (ev.key === "Enter") run(); };
    return h("div", { class: "ux-card ux-inv", id: "ux-inv" }, h("h5", {}, "Investigate this plan ", chip("rule-based, no AI model yet", "mute")), h("div", { class: "ux-row ux-invrow" }, q, h("button", { class: "ux-btn primary", onclick: () => run() }, "Investigate")),
      h("div", { class: "ux-note" }, "Not sure what to ask? ", h("button", { class: "ux-link", onclick: () => A.runInv() }, "Run the standard check"), " (electricity, FAA current vs draft, similar projects). AI-written interpretation stays off until you approve it."), out, where(A.R, "ai"));
  }
  function acc(title, ...kids) { return h("details", { class: "ux-more ux-acc" }, h("summary", {}, title), ...kids); }
  function execSummary(A, b) {
    const sm = b.summary, F = A.plan && A.plan.packet && A.plan.packet.findings, top = F ? F.findings.slice(0, 3) : [], who = top[0] && (top[0].coordinate || [])[0];
    return h("section", { class: "ux-card ux-exec", "aria-label": "Summary" }, h("h5", {}, "In short"),
      h("ul", {}, top.length ? h("li", {}, h("b", {}, "Look at first: "), top.map(f => f.title).join("; "), ".") : "", F && F.bottleneck_scope ? h("li", {}, h("b", {}, "Documented delays: "), `${F.bottleneck_scope.documented_bottleneck_sources.length} documented bottleneck source${F.bottleneck_scope.documented_bottleneck_sources.length === 1 ? "" : "s"} touch ${F.bottleneck_scope.findings_linked} of ${F.bottleneck_scope.findings_total} findings.`) : "",
        h("li", {}, h("b", {}, "Evidence for " + b.jurisdiction + ": "), `${sm.supporting_pages || 0} page(s) directly support a stated claim, ${sm.contextual_pages || 0} contextual, ${sm.missing_items} item(s) missing, ${sm.identified_sources} official source(s) identified but not read.`), who ? h("li", {}, h("b", {}, "Ask first: "), who.name, ".") : ""),
      h("div", { class: "ux-note" }, "Open any finding below for its evidence, what it could affect and who to ask. This is not an approval, compliance, engineering or safety finding."));
  }
  function build(A) {
    const R = A.R, b = R.brief, sm = b.summary, w = h("div"), n = S.assume.pads, ch = S.assume.charging_units, e = R_energy(A);
    A.invTech = h("div", { class: "ux-note" }, "Run an investigation to see its recorded steps here.");
    w.append(h("div", { class: "ux-eyebrow" }, "Understand · what it could affect and who to ask"), h("h2", { class: "ux-h" }, `${n}-pad conceptual vertiport · ${U.place || "your location"}`),
      h("p", { class: "ux-sub" }, `${n} landing pad${n > 1 ? "s" : ""} and ${ch} charging unit${ch === 1 ? "" : "s"} in ${b.jurisdiction}` + (e ? `, about ${kwTxt(e.peak.aircraft_charging_kw)} aircraft charging demand (charging only)` + (hasOther(e.peak) ? `, ${kwTxt(e.peak.total_peak_kw)} total facility demand` : "") : "") + ". ", chip("CONCEPTUAL", "warn"), " ", chip("no approval or compliance finding", "mute")));
    w.append(execSummary(A, b));
    const open = [...new Set(b.matrix.flatMap(r => r.unresolved_questions))], acts = [...new Set(b.matrix.flatMap(r => r.next_actions))], aff = A.ix ? A.ix.compare.affected_issues : [];
    w.append(keyChanges(A, aff), A.plan ? devFindings(A.plan, { limit: 5, onAsk: q => A.ask && A.ask(q) }) : "", planningCard(A), investigateCard(A, b), findingsCard(b, R));
    w.append(h("div", { class: "ux-card ux-unc", role: "note" }, h("b", {}, "Limits: "), sm.captured_pages ? `${sm.supporting_pages || 0} ${b.jurisdiction} page(s) directly support a stated claim, ${sm.contextual_pages || 0} are contextual and need a person to read them, and ${sm.keyword_only_pages || 0} keyword matches are not treated as evidence (federal and FDOT documents are counted in the planning findings, not here); ` : `we do not have ${b.jurisdiction}'s code text yet, so local rules are not covered; `, `${sm.missing_items} items are missing and ${sm.identified_sources} official sources are listed but not yet read. This is not a suitability, approval, compliance, engineering or safety finding.`));
    const btn = (k, l) => h("button", { class: "ux-btn", onclick: () => advOpen(k) }, l), keys = Object.keys(b.perspectives);
    w.append(acc("Supporting Evidence", energyUnderstand(A), where(R, "energy_stakeholders", "grid"), regCard(), where(R, "faa_guidance"), questionsCard(A), where(R, "planning_questions"), projectsCard(A), where(R, "projects"),
      h("h5", {}, `Open questions (${open.length})`), h("ul", { style: "margin:0;padding-left:18px" }, ...open.slice(0, 8).map(q => h("li", {}, q))), open.length > 8 ? h("div", { class: "ux-note" }, `${open.length - 8} more in the exported brief.`) : "",
      h("h5", {}, "Recommended next actions"), h("ul", { style: "margin:0;padding-left:18px" }, ...acts.slice(0, 8).map(q => h("li", {}, q))), h("div", { class: "ux-note" }, "Prompts for human planners; not determinations."),
      h("div", { class: "ux-quick" }, btn("evid", "Evidence viewer"), btn("investigate", "Search captured documents"), btn("coverage", "Coverage by jurisdiction"))));
    w.append(acc("Stakeholder Responsibilities (" + keys.length + ")", ...keys.map(k => { const p = b.perspectives[k]; return h("div", { class: "ux-sh" }, h("b", {}, STK[k]), h("div", { class: "ux-note" }, p.focus), h("div", { class: "kvs" }, chip(p.captured_pages + " captured pages", p.captured_pages ? "ok" : "warn"), chip(p.missing_items + " missing", p.missing_items ? "warn" : "mute"), chip(p.open_questions + " open", "mute"))); }), h("div", { class: "ux-quick" }, btn("igraph", "Who depends on whom"), btn("scn", "Compare layouts in detail"))));
    w.append(acc("Technical Details", h("h5", {}, "What was checked"), h("ul", { class: "ux-prog" }, ...A.steps.map(s => h("li", { class: s.st }, h("span", { class: "dot" }), h("div", {}, h("div", {}, s.label), h("div", { class: "t" }, s.msg + " · " + s.t + " ms"))))), h("h5", {}, "Investigation record"), A.invTech,
      h("div", { class: "ux-quick" }, btn("agent", "Investigation trace"), btn("stake", "Map facts and provenance"), btn("about", "About this run"))));
    const nm = h("input", { type: "text", value: `${n}-pad vertiport, ${U.place || "location"}`, maxlength: 80, "aria-label": "Project name" }), sv = h("div", { class: "ux-note" });
    w.append(h("div", { class: "ux-row ux-save" }, nm, h("button", { class: "ux-btn", onclick: async () => { try { const d = await post("/api/lab/investigations/save", Object.assign({ name: nm.value }, { location: { lat: S.sel.lat, lon: S.sel.lon }, assumptions: S.assume, ui_energy: S.energy }, window.AeroInvest ? { ui_stress: stressForSave() } : {}, S.manual ? { jurisdiction: S.manual.jurisdiction, override: { reason: S.manual.reason } } : {})); sv.textContent = "Saved to your projects."; } catch (er) { sv.textContent = human(er); } } }, "Save project")), sv, h("div", { class: "ux-note" }, "Evidence-organising tool. Exports carry their limits, sources and review flags. A human planner decides."));
    return w;
  }

  window.UX = { go, ask, analyze, adv: advOpen, state: U, parse };
  /* start */

  /* Server/page compatibility: a page newer than the running server process is reported plainly (instead of "not found" later). */
  (function () {
    const NEED = ["answer", "stress", "investigate", "coordination", "planning", "impact", "investigations/save", "investigations/open"];
    window.addEventListener("DOMContentLoaded", () => fetch("/api/lab/status").then(r => r.json()).then(s => {
      const a = s.api || {}, miss = NEED.filter(x => !(a.routes || []).includes(x));
      if (!miss.length && !a.code_changed_since_start) return;
      const b = h("div", { id: "ux-stale", role: "alert" }, h("b", {}, !a.routes ? "This page is newer than the running server. " : miss.length ? "The running server is missing: " + miss.join(", ") + ". " : "Files changed after this server started. "), "Restart it with bash experimental/scripts/restart_lab.command, then reload. Until then some features will fail.", h("button", { class: "ux-btn", onclick: () => b.remove() }, "Dismiss"));
      document.body.prepend(b);
    }).catch(() => {}));
  })();
  window.addEventListener("DOMContentLoaded", () => { go("welcome"); });
})();

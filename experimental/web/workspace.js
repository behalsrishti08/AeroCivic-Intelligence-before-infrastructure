/* One authoritative workspace state for the six stages (Explore, Design, Investigate, Improve, Understand, Coordinate).
   It does not compute anything: it labels the sections the existing renderers already produce, shows only the selected workspace's sections,
   adds a persistent header (title, purpose, metrics from the shared scenario and latest result, tabs, one next action) and keeps the URL hash in step. */
(function () {
  "use strict"; if (typeof document === "undefined" || !window.AeroShell) return;
  const SH = window.AeroShell, $ = id => document.getElementById(id), I = () => window.AeroInvest || {};
  const ORDER = ["explore", "design", "investigate", "improve", "understand", "coordinate"];
  const COPY = {
    explore: ["Explore", "Does this region need advanced air mobility?", "Mobility needs, ground alternatives and what is known about this place."],
    design: ["Design", "What infrastructure should we build?", "Pads, chargers and electricity for a conceptual facility. Nothing is simulated until you investigate."],
    investigate: ["Investigate", "Will this design work under different conditions?", "Simulate busy periods and outages, then see where the design breaks."],
    improve: ["Improve", "Can we find a better solution?", "Alternatives tested on new conditions, including those that did not help."],
    understand: ["Understand", "What decision does the evidence support?", "Findings, eligibility gates, uncertainty and the Evidence Passport."],
    coordinate: ["Coordinate", "What needs to happen before implementation?", "Stakeholders, dependencies and proposed physical experiments. Proposed research only: nothing here has been tested."],
  };
  const TABS = { explore: [["mobility", "Mobility needs"], ["site", "Site intelligence"]], design: [["facility", "Facility and energy"], ["planning", "Planning dependencies"]], coordinate: [["experiments", "Proposed experiments"], ["stakeholders", "Stakeholders and dependencies"]] };
  let ws = null; const wtab = {}; let fromPop = false;
  const el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const jv = k => document.querySelector(`#ux-journey .jv[data-verb="${k}"]`);
  const sm = () => { const r = I().res; return r && r.engineering && r.engineering.stress && r.engineering.stress.summary || null; };
  const ranP = () => I().ranPayload || null;
  const fmt = (v, u) => v == null || v === "" || v === 0 || (typeof v === "number" && isNaN(v)) ? null : v + (u ? " " + u : "");
  function scen(p) { if (!p) return []; const a = p.assumptions || {}, e = p.energy || {}, s = p.stress || {};
    return [fmt(a.pads, a.pads === 1 ? "pad" : "pads"), fmt(a.charging_units, a.charging_units === 1 ? "charger" : "chargers"), fmt(e.charger_kw, "kW each"), (fmt(e.kwh_per_charge, "kWh per aircraft") || "energy per aircraft not set"), fmt(s.grid_mw, "MW grid"), fmt(s.arrival_interval_min, "min arrivals")].filter(Boolean); }
  const live = () => { try { return { assumptions: { pads: S.assume.pads, charging_units: S.assume.charging_units }, energy: { charger_kw: (S.energy || {}).charger_kw, kwh_per_charge: (S.energy || {}).kwh_per_charge }, stress: { grid_mw: I().in && I().in.grid_mw !== "" ? +I().in.grid_mw : null, arrival_interval_min: I().in && I().in.arrival_interval_min !== "" ? +I().in.arrival_interval_min : null } }; } catch (e) { return null; } };
  function metrics(k) {
    const m = [], s = sm(), place = (typeof S !== "undefined" && S.sel && S.sel.lat != null) ? (S.sel.jurisdiction && S.sel.jurisdiction !== "Unresolved" ? S.sel.jurisdiction : "Conceptual location") : "No place chosen";
    if (k === "explore") { m.push([place, "Selected place"]); const r = typeof S !== "undefined" && S.mobility && S.mobility.res; if (r) m.push([r.best_eligible || "none", "Lowest-cost eligible trip"]); }
    else if (k === "design") for (const t of scen(live())) m.push([t, ""]);
    else if (s) {
      const b = s.baseline || {}, bp = s.breaking_points || {}, dv = s.decision || {}, op = dv.mvi && dv.mvi.operational, f = dv.fragility || {};
      if (k === "investigate") { m.push([b.passed + "/" + b.runs, "simulated runs met the rule"]); if (bp.tested != null) m.push([bp.failing + "/" + bp.tested, "tested conditions failing"]); }
      if (k === "improve") { m.push([String((s.alternatives || []).length), "alternatives tested"]); m.push([op ? op.description : "Not established", op ? "lowest-cost option that met the rule on new conditions" : "no tested option met the rule on new conditions"]); }
      if (k === "understand") { m.push([op ? op.held_out[0] + "/" + op.held_out[1] : "not established", "new-condition runs met the rule"]); if (f.status === "ok") m.push([String(f.band || "").replace(/_/g, " "), "decision fragility"]); }
      if (k === "coordinate") m.push([String(document.querySelectorAll("#body .xp-card,#body .xp-ex").length || "—"), "proposed experiments"]);
    } else if (k !== "design") m.push(["Not run yet", "no investigation for this scenario"]);
    return m;
  }
  function primary(k) {
    const has = !!sm(), st = I().stale, go = v => () => { const b = jv(v); if (b && !b.disabled) b.click(); };
    if (k === "explore") return ["Design infrastructure  →", go("design"), SH.stage() === "welcome"];
    if (k === "design") return ["Investigate this design  →", go("investigate")];
    if (k === "investigate") return has && !st ? ["Compare alternatives  →", go("improve")] : [has ? "Investigate again" : "Run the investigation", () => { const g = document.querySelector("#qi-card .qi-go"); if (g && !g.disabled) g.click(); else { const c = $("qi-card"); if (c) c.scrollIntoView({ block: "center" }); } }];
    if (k === "improve") return ["Understand the decision  →", go("understand")];
    if (k === "understand") return ["Coordinate next steps  →", go("coordinate")];
    return ["Export planning brief", () => { if (!(SH.exportBrief && SH.exportBrief())) { const t = $("ws-note"); if (t) t.textContent = "The planning brief is still being prepared; try again in a moment."; } }];
  }
  let sig = "";
  /* "Reading this workspace": what it means, why it matters, what you can change, what happens next, plus the evidence basis. Plain language from the latest actual result; nothing is computed here. */
  function guide(k) {
    const s = sm(), G = (m, y, c, n) => [["What this means", m], ["Why it matters", y], ["What you can change", c], ["What next", n]];
    const jur = (typeof S !== "undefined" && S.sel && S.sel.jurisdiction) || "", docs = (window.AeroLive && window.AeroLive.docs) || null;
    const gap = docs && jur && jur !== "Unresolved" && !docs.some(d => jur.toLowerCase().includes(String(d).toLowerCase())) ? `No regulatory documents are captured for ${jur}; zoning and approval requirements there are an evidence gap, not a finding of "allowed".` : null;
    const basis = ["Evidence basis", "Real inputs: the chosen place, its jurisdiction, public map layers and the captured documents. Hypothetical inputs: pads, chargers, kW, kWh per aircraft, grid MW and arrival rate are your assumptions. Results are simulations, not measurements, approvals or validated operations."];
    let rows;
    if (k === "investigate") { const b = s && s.baseline;
      rows = s ? G(b.passed === 0 ? `0/${b.runs} means no tested simulation satisfied the rule (every aircraft finishing within the allowed delay). It does not mean the design is impossible, only that none of these ${b.runs} simulated runs passed.` : `${b.passed}/${b.runs} simulated runs satisfied the rule; the rest did not.`,
        "Breaking points show which limit (pads, chargers, grid, outage) fails first, so effort goes to the right resource.", "Pads, chargers, power per charger, energy per aircraft, grid, storage, charging order, arrival rate and outage timing.", "Open Where it breaks, then Compare alternatives.")
        : G("Nothing has been simulated for this scenario yet.", "Without a run there is no evidence about whether the design works.", "Set energy per aircraft and grid capacity (illustrative values are offered), then run.", "Run the investigation.");
    } else if (k === "improve") { const c = s && s.capacity, op = s && s.decision && s.decision.mvi && s.decision.mvi.operational;
      rows = s ? G(op ? "At least one tested option met the rule on new, held-out conditions." : "No tested alternative met the rule on new conditions. \"Not established\" is not \"impossible\": it covers only the options inside the bounded search.",
        c && !c.keeps_up && (c.beyond_search || []).length ? `At this arrival rate the demand needs about ${c.needed_for_demand.pads} pads, ${c.needed_for_demand.chargers} chargers and ${c.needed_for_demand.grid_mw} MW. The search was limited to ${c.search_limits.pads} pads, ${c.search_limits.chargers} chargers and ${c.search_limits.grid_mw} MW, so it could not reach what is needed for ${c.beyond_search.map(x => ({ pads: "pads", chargers: "chargers", grid_mw: "grid" }[x] || x)).join(" and ")}. Relieving all resources within those bounds was therefore not established as sufficient; it is not proof that nothing could work.` : "Rejected alternatives are listed with the reason each failed; none is hidden.",
        "Slower arrivals, more pads or chargers, grid or storage size, charging order. Widening the search is a research decision, not a default.", "Understand the decision, or change an input and re-run.")
        : G("Alternatives appear after an investigation.", "They show whether a better design exists inside the tested bounds.", "Run the investigation first.", "Go to Investigate.");
    } else if (k === "explore") rows = G("Whether ground options already serve trips within a passenger budget, and what is known about this place (hazards, airspace, documents).", "Air mobility is only worth designing where it serves a need that ground options do not meet at a cost people can pay.", "Place, passenger budget, value of time and journey options. The built-in examples are synthetic, not data.", "Pick a place, then Design infrastructure.");
    else if (k === "design") rows = G("A conceptual facility: pads, charging bays and electricity. The energy figures are arithmetic on your assumptions, not utility data. Nothing is simulated yet.", "Pads, chargers and grid power set how many aircraft the site can serve and how fast.", "Landing pads, charging bays, charger rating, energy per aircraft, grid capacity, storage.", "Investigate this design.");
    else if (k === "understand") rows = G("The evidence-gated reading of the results: what is established, what is not, and how fragile it is.", "A recommendation is allowed only where evidence and tests support it; gaps are shown, not filled.", "Assumptions and evidence reviews change the gates; the Evidence Passport records what was used.", "Download the Evidence Passport, then Coordinate.");
    else if (k === "coordinate") rows = G("Proposed experiments turn each bottleneck, evidence gap and model limitation into a physical or field test. They are plans, not results.", "The simulation cannot settle real charging stands, utility capacity or approvals; only these tests or the responsible parties can.", "Pick the perspective (developer, utility, airspace, local government, planning, research) and the experiment.", "Export the planning brief and take the open questions to the named parties.");
    else return null;
    if (gap && (k === "understand" || k === "coordinate" || k === "improve" || k === "explore")) rows.push(["Missing evidence", gap]);
    rows.push(basis);
    const d = el("details", "ws-guide"); d.open = k !== "explore" && k !== "design"; d.append(el("summary", "", "Reading this workspace"));
    for (const [a, b] of rows) { const r = el("div", "ws-g"); r.append(el("b", "", a + ": "), document.createTextNode(b)); d.append(r); }
    return d;
  }
  /* Explore: contextual map focus. Each focus only switches the map's existing layer checkboxes; nothing is fetched or invented. */
  const FOCUS = [["Aviation facilities", /airport|heliport|seaplane|glider|reference|conceptual/i, "Existing airports, heliports and your conceptual site"], ["Obstacles and airspace", /obstacle|conceptual/i, "FAA-recorded obstacles around the site (local file)"], ["Site only", /conceptual/i, "Only your conceptual site and its measurements"]];
  let focus = null;
  function applyFocus(re) { for (const l of document.querySelectorAll("#layers label.lyr")) { const i = l.querySelector("input[type=checkbox]"); if (!i || i.disabled || /aerial imagery|city labels/i.test(l.textContent)) continue; const want = re.test(l.textContent); if (i.checked !== want) i.click(); } }
  function layerLens() {
    const row = el("div", "ws-lens"); row.setAttribute("role", "group"); row.setAttribute("aria-label", "Map focus"); row.append(el("span", "ws-lens-l", "Map focus"));
    FOCUS.forEach(([n, re, d], k) => { const b = el("button", "ws-tab ws-lens-b", n); b.type = "button"; b.title = d; b.setAttribute("aria-pressed", String(focus === k)); b.onclick = () => { focus = focus === k ? null : k; applyFocus(focus === null ? /^(?!.*obstacle)/i : FOCUS[focus][1]); for (const x of row.querySelectorAll(".ws-lens-b")) x.setAttribute("aria-pressed", String(x === b && focus !== null)); }; row.append(b); });
    return row;
  }
  function paint() {
    const bd = $("body"); if (!bd || !ws) return; let head = $("ws-head");
    const s = sm(), stale = !!(I().stale && s), tab = wtab[ws] || (TABS[ws] || [[""]])[0][0], mt = metrics(ws), rp = scen(ranP()).join(" · "), sg = JSON.stringify([ws, tab, mt, stale, rp, !!s, SH.stage(), typeof S !== "undefined" && S.sel ? S.sel.jurisdiction : null, ((window.AeroLive && window.AeroLive.docs) || []).length, s && s.capacity ? s.capacity.keeps_up : null]);
    if (head && sg === sig && head.parentNode === bd) return; sig = sg;
    if (!head) { head = el("div", "ws-head"); head.id = "ws-head"; head.dataset.ws = ORDER.join(" "); head.setAttribute("role", "region"); }
    if (head.parentNode !== bd || bd.firstChild !== head) bd.insertBefore(head, bd.firstChild);
    const [nm, q, purpose] = COPY[ws], n = ORDER.indexOf(ws) + 1; head.replaceChildren(); head.setAttribute("aria-label", nm + " workspace");
    head.append(el("div", "ws-eyebrow", "Workspace " + n + " of 6 · " + nm), el("h1", "ws-title", q), el("p", "ws-purpose", purpose));
    if (mt.length) { const row = el("div", "ws-metrics"); for (const [v, l] of mt) { const c = el("div", "ws-m"); c.append(el("b", "", v)); if (l) c.append(el("span", "", l)); row.append(c); } head.append(row); }
    if (ws !== "design" && ws !== "explore" && s && rp) head.append(el("p", "ws-basis", "Result computed for: " + rp + "."));
    if (stale && ws !== "investigate") { const b = el("div", "ws-stale"); b.setAttribute("role", "status"); b.append(el("span", "", "Out of date: the configuration changed after this result. Figures below describe the earlier configuration. "), Object.assign(el("button", "", "Investigate again"), { type: "button", onclick: () => { const b2 = jv("investigate"); if (b2) b2.click(); } })); head.append(b); }
    if (TABS[ws]) { const tb = el("div", "ws-tabs"); tb.setAttribute("role", "tablist"); for (const [k, l] of TABS[ws]) { const b = el("button", "ws-tab", l); b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(k === tab)); b.onclick = () => { wtab[ws] = k; document.body.dataset.wt = k; sig = ""; paint(); const x = $("body"); if (x) x.scrollTop = 0; }; tb.append(b); } head.append(tb); }
    if (ws === "explore") head.append(layerLens()); { const gd = guide(ws); if (gd) head.append(gd); }
    const p = primary(ws); if (p) { const row = el("div", "ws-act"); const b = el("button", "ws-go", p[0]); b.type = "button"; b.onclick = p[1]; row.append(b, Object.assign(el("span", "ws-note"), { id: "ws-note" })); head.append(row); }
    document.body.dataset.wt = tab;
  }
  /* label the sections the existing renderers produced */
  const tx = e => (e.textContent || "").trim().slice(0, 90);
  function mark(e, w, t) { if (e.dataset.ws !== w) e.dataset.ws = w; if (t != null && e.dataset.wt !== t) e.dataset.wt = t; }
  function classify() {
    const bd = $("body"); if (!bd) return;
    for (const c of bd.children) {
      if (c.id === "ws-head") continue; const t = tx(c);
      if (c.id === "qi-card") mark(c, "investigate improve");
      else if (c.classList.contains("st-page")) mark(c, "understand");
      else if (/^Understand\s*·\s*civic need/i.test(t)) mark(c, "understand");
      else if (c.classList.contains("xp")) mark(c, "coordinate", "experiments");
      else if (/^Understand\s*·\s*what it could affect/i.test(t)) mark(c, "coordinate", "stakeholders");
      else if (/^Explore\s*·\s*choose/i.test(t)) { mark(c, "explore"); for (const x of c.children) { const xt = tx(x); if (x.classList.contains("ux-eyebrow") || x.tagName === "H2" || x.classList.contains("ux-h") || x.classList.contains("ux-sub")) mark(x, "explore", "none"); else if (/ground-first mobility/i.test(xt)) mark(x, "explore", "mobility"); else if (x.classList.contains("ux-interp")) mark(x, "explore", "mobility site"); else mark(x, "explore", "site"); } }
      else if (/^Design\s*·\s*configure/i.test(t)) { mark(c, "design"); for (const x of c.children) { const xt = tx(x); if (x.classList.contains("ux-eyebrow") || x.tagName === "H2" || x.classList.contains("ux-h") || x.classList.contains("ux-sub")) mark(x, "design", "none"); else if (x.classList.contains("ux-pmcard") || /^Compare layouts/i.test(xt)) mark(x, "design", "planning"); else mark(x, "design", "facility"); } }
    }
  }
  function setWs(k, push) {
    if (!ORDER.includes(k)) return; const was = ws; ws = k; document.body.dataset.ws = k; sig = "";
    if (push !== false && !fromPop && was !== k) try { history.pushState({ ws: k }, "", "#/" + k); } catch (e) { /* hash routing is a convenience */ }
    const b = $("body"); if (b && was !== k) b.scrollTop = 0; classify(); paint();
  }
  document.addEventListener("click", ev => { const b = ev.target.closest && ev.target.closest("#ux-journey .jv"); if (b && !b.disabled) setWs(b.dataset.verb); }, true);
  /* stage changes made elsewhere (for example the shell's own next-step buttons) are mapped onto a workspace */
  const mo = new MutationObserver(() => { const st = SH.stage(); if (st === "welcome") { ws = null; delete document.body.dataset.ws; delete document.body.dataset.wt; const h = $("ws-head"); if (h) h.remove(); return; }
    const ok = { explore: ["explore"], plan: ["design", "investigate", "improve"], understand: ["understand", "coordinate"] }[st]; if (ok && !ok.includes(ws)) setWs(ok[0]); });
  mo.observe(document.body, { attributes: true, attributeFilter: ["data-stage"] });
  let raf = 0; new MutationObserver(() => { if (raf) return; raf = requestAnimationFrame(() => { raf = 0; classify(); if (ws) paint(); }); }).observe($("body"), { childList: true, subtree: true });
  window.addEventListener("popstate", () => { const m = /^#\/(\w+)/.exec(location.hash); fromPop = true; try { if (!m) { if (SH.stage() !== "welcome") SH.go("welcome"); } else { const b = jv(m[1]); if (b && !b.disabled) b.click(); } } finally { fromPop = false; } });
  if (location.hash) try { history.replaceState(null, "", location.pathname + location.search); } catch (e) { /* ignore */ }   /* a refresh starts a new session: the hash cannot restore a place that was never saved */
  setInterval(paint, 600);
  window.AeroWorkspace = { current: () => ws, go: k => { const b = jv(k); if (b && !b.disabled) b.click(); }, order: ORDER };
})();

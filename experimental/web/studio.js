/* Studio layer: for the active workspace, a three-column view (left: shared-scenario controls, centre: native-SVG visualization, right: interpretation)
   placed under the workspace header. It computes nothing about the simulation: it reads the latest engine summary and the shared scenario state, and
   writes only through AeroShell.setScenario / AeroInvest.in (the same state every workspace reads). The existing detailed analytics stay below, collapsible.
   throughput() is a HYPOTHETICAL energy-limited fixture, separate from the operational simulator. Pure helpers are node-testable. */
(function (root) {
  "use strict";
  const FIX = { demand: 12, kwh: 60, util: 0.8 };
  const r1 = x => Math.round(x * 100) / 100;
  /* required kW = demand x kWh / utilization ; throughput = available x utilization / kWh */
  function throughput(availKw, o) {
    o = Object.assign({}, FIX, o || {}); const a = +availKw;
    if (!isFinite(a) || a < 0) throw new Error("available power must be a non-negative number");
    if (!(o.util > 0 && o.util <= 1)) throw new Error("utilization must be in (0, 1]"); if (!(o.kwh > 0)) throw new Error("energy per flight must be positive");
    const need = o.demand * o.kwh / o.util, thr = a * o.util / o.kwh;
    return { available_kw: a, required_kw: r1(need), shortfall_kw: r1(Math.max(0, need - a)), throughput_per_hour: r1(Math.min(thr, o.demand)), unconstrained_throughput: r1(thr), demand_per_hour: o.demand, meets_demand: a >= need - 1e-9, label: "HYPOTHETICAL fixture: not SunTrax data, not a utility statement" };
  }
  /* Evidence-driven enrichment of the experiments from experiment.js: adds what the Research Mission Studio must expose, derived only from the same summary. */
  function enrich(ex, sm, ctx) {
    ctx = ctx || {}; const out = ex.map(e => Object.assign({}, e)); const cap = (sm || {}).capacity || {};
    const q = { E1: "Does charging on the landing pad cause the pad shortfall?", E2: "Can the real service connection deliver the charging power the schedule needs?", E3: "Does storage or load management carry charging through an outage?", E4: "Does charging order change delay on the same equipment?", E5: "What do the local approvals require?" };
    const impact = { E1: "Decides whether to plan a separate stand (a model extension) or more pads", E2: "Replaces the assumed grid MW that every simulated result inherits", E3: "Decides whether storage is a requirement or an optional resilience upgrade", E4: "Decides whether an operating rule is tried before any equipment spend", E5: "Decides whether the project can proceed to equipment decisions at all" };
    const auth = { E1: "Site-owner permission; FAA review if any aircraft moves; ground-safety review", E2: "Utility written consent before drawing high load; electrical inspection", E3: "Utility agreement for islanding; storage safety approval", E4: "Operator agreement; no regulatory approval for a simulation replay", E5: "None for document capture; the planning office decides any approval" };
    const crit = { E1: "calculated from pads x 60 / arrival rate (a necessary condition, not a guarantee)", E2: "the charger's rated power must be delivered at the metered service point", E3: "the delay limit entered in Investigate (user input)", E4: "same arrival schedule replayed; the model's own pass count is the comparison", E5: "each planning topic has a quoted provision or a recorded statement that none applies" };
    for (const e of out) { e.question = q[e.id] || e.title; e.linked = e.observed; e.impact = impact[e.id]; e.auth = auth[e.id]; e.critBasis = crit[e.id]; e.status = "proposed: not run, not approved"; }
    if (ctx.power_kw != null) { const t = throughput(ctx.power_kw);
      if (!t.meets_demand) out.unshift({ id: "E6", title: "Is the available charging power enough for the demanded flights?", question: "Can the site's available power sustain the demanded flights per hour?",
        observed: `The hypothetical fixture (${FIX.demand} flights/h, ${FIX.kwh} kWh per flight, utilization ${FIX.util}) needs ${t.required_kw} kW; ${t.available_kw} kW is available, a shortfall of ${t.shortfall_kw} kW, so about ${t.throughput_per_hour} flights/h are supported.`, linked: "Energy-limited throughput fixture (hypothetical)",
        hypothesis: "Measured available power at the service point, with real energy per flight, supports the demanded flights per hour at the stated utilization.", independent: ["Available power at the service point (kW)"], dependent: ["Flights per hour completed", "Energy delivered per flight (kWh)"], controlled: ["Energy per flight", "Charger utilization", "Arrival schedule"],
        baseline: `${t.available_kw} kW available`, intervention: `Raise available power toward ${t.required_kw} kW (or reduce demand)`, measurements: ["Metered kW at the service point", "kWh delivered per flight", "Flights completed per hour"],
        success: [`Measured throughput at or above ${FIX.demand} flights/h with delivered power at or below the confirmed capacity (acceptance level taken from the fixture's calculation)`], critBasis: "required kW = demand x energy / utilization (fixture arithmetic)", gaps: ["The fixture values are hypothetical, not measured", "Available power is an input, not a utility statement"], limits: ["Energy-limited model only; it ignores pad occupancy and randomness"], who: ["utility", "oem"], physical: ["Metering and a charging test article", "Utility consent"], impact: "Decides the power request to the utility", auth: auth.E2,
        lens: { developer: "The shortfall sets the size of the power request.", utility: "State the capacity actually available and its conditions.", airspace: "No direct effect.", community: "A larger load may trigger review.", transport: "Throughput is capacity, not demand.", research: "Replace each hypothetical input with a measurement." }, status: "proposed: not run, not approved" }); }
    return out;
  }
  function packetMd(ex, ctx) {
    const L = ["# AeroCivic research planning packet", "", "PROPOSED research only. Nothing below has been run, approved or validated. Experiments come from this scenario's simulation findings, evidence gaps and model limitations.", "", `Scenario: ${ctx.scenario || "n/a"}`, ""];
    for (const e of ex) { L.push(`## ${e.id} ${e.title}`, `- Research question: ${e.question}`, `- Hypothesis: ${e.hypothesis}`, `- Linked finding: ${e.linked}`, `- Variables: independent ${e.independent.join("; ")} | dependent ${e.dependent.join("; ")} | controlled ${e.controlled.join("; ")}`, `- Measurements: ${e.measurements.join("; ")}`, `- Acceptance criteria: ${e.success.join("; ")} (basis: ${e.critBasis || "n/a"})`, `- Safety/authorization prerequisites: ${e.auth || "n/a"}`, `- Stakeholder categories: ${e.who.join(", ")}`, `- Expected decision impact: ${e.impact || "n/a"}`, `- Limitations: ${[].concat(e.gaps || [], e.limits || []).join("; ")}`, `- Status: ${e.status}`, ""); }
    return L.join("\n");
  }
  const api = { throughput, enrich, packetMd, FIX };
  if (typeof document === "undefined" || !root.AeroShell) { if (typeof module !== "undefined" && module.exports) module.exports = api; return; }

  const SH = root.AeroShell, I = () => root.AeroInvest || {}, $ = id => document.getElementById(id), NS = "http://www.w3.org/2000/svg";
  const sm = () => { const r = I().res; return r && r.engineering && r.engineering.stress && r.engineering.stress.summary || null; };
  const h = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const sv = (t, a, x) => { const e = document.createElementNS(NS, t); for (const k in a || {}) e.setAttribute(k, a[k]); if (x != null) e.textContent = x; return e; };
  const GS = () => (typeof S !== "undefined" ? S : {}), E = () => GS().energy || {}, A = () => GS().assume || {};
  const powerKw = () => { const g = parseFloat(I().in && I().in.grid_mw); return isFinite(g) && g > 0 ? g * 1000 : 900; };
  let wsName = null, prev = null, lastRes = null, sig = "", open = {};
  function snap(s) { const c = s.capacity || {}, b = s.baseline || {}; return { pass: b.passed + "/" + b.runs, binding: c.binding, grid: (c.capacity_per_hour || {}).grid, pads: (c.capacity_per_hour || {}).pads, chargers: (c.capacity_per_hour || {}).chargers, alts: (s.alternatives || []).length, power: powerKw() }; }
  function track() { const r = I().res; if (r && r !== lastRes) { const s = sm(); if (lastRes && root.__lastSnap) prev = root.__lastSnap; if (s) root.__lastSnap = snap(s); lastRes = r; } }

  function ctrl(label, val, set, o) { o = o || {}; const w = h("label", "st-ctl"); w.append(h("span", "", label)); const i = h("input"); i.type = "number"; i.value = val == null ? "" : val; i.min = o.min == null ? 0 : o.min; if (o.step) i.step = o.step; i.setAttribute("aria-label", label);
    i.onchange = () => { const v = parseFloat(i.value); if (isFinite(v)) { set(v); sig = ""; } }; w.append(i); return w; }
  function left(k) {
    const c = h("div", "st-left"); c.append(h("h3", "", "Scenario controls"), h("p", "st-sm", "One shared scenario: changes here are the same inputs every workspace reads. Re-run Investigate to refresh results."));
    const setA = (key, v) => SH.setScenario({ assumptions: { [key]: v } }), setE = (key, v) => SH.setScenario({ energy: { [key]: v } });
    if (k === "design" || k === "investigate" || k === "improve") c.append(ctrl("Pads", A().pads, v => setA("pads", v), { min: 1 }), ctrl("Chargers", A().charging_units, v => setA("charging_units", v), { min: 1 }), ctrl("Charger power (kW each)", E().charger_kw, v => setE("charger_kw", v), { min: 1 }), ctrl("Energy per aircraft (kWh)", E().kwh_per_charge, v => setE("kwh_per_charge", v), { min: 1 }));
    if (k === "design" || k === "investigate" || k === "improve") { c.append(ctrl("Available power (kW)", powerKw(), v => { I().in.grid_mw = String(v / 1000); }, { min: 1, step: 50 }), ctrl("Minutes between arrivals", I().in && I().in.arrival_interval_min, v => { I().in.arrival_interval_min = String(v); }, { min: 1, step: 0.5 }));
      const row = h("div", "st-presets"); row.append(h("span", "st-sm", "Fixture presets: ")); for (const kw of [900, 600]) { const b = h("button", "st-btn", kw + " kW"); b.type = "button"; b.onclick = () => { I().in.grid_mw = String(kw / 1000); sig = ""; }; row.append(b); } c.append(row); }
    if (k === "explore") { const L = h("div", "st-sm", "Layers are controlled with the Map focus buttons above and the layer list on the map; the inspector reads your selected place."); c.append(L); }
    if (k === "coordinate") c.append(h("p", "st-sm", "Experiments regenerate when the scenario or the latest result changes."));
    if (k === "understand") c.append(h("p", "st-sm", "Read the briefing; open any claim to inspect its evidence basis."));
    return c;
  }
  const bar = (x, y, w, hh, frac, col) => [sv("rect", { x, y, width: w, height: hh, rx: 4, fill: "#E7EAF0" }), sv("rect", { x, y, width: Math.max(2, w * Math.max(0, Math.min(1, frac))), height: hh, rx: 4, fill: col })];
  function svgBox(label, w, hh) { const s = sv("svg", { viewBox: `0 0 ${w} ${hh}`, role: "img", "aria-label": label, class: "st-svg" }); return s; }
  const hasRun = () => !!sm();
  function capBars(s) { const c = s.capacity, d = c.demand_per_hour, cp = c.capacity_per_hour, rows = [["Pads", cp.pads], ["Chargers", cp.chargers], ["Power", cp.grid]]; const mx = Math.max(d, ...rows.map(r => r[1] || 0)) * 1.1 || 1, g = svgBox("Capacity of each resource against arrivals per hour", 520, 150);
    rows.forEach(([n, v], i) => { const y = 14 + i * 38; g.append(sv("text", { x: 0, y: y + 14, class: "st-t" }, n), ...bar(70, y, 380, 20, v / mx, v >= d ? "#047857" : "#B42318"), sv("text", { x: 458, y: y + 15, class: "st-t" }, `${v}/h`)); });
    const xd = 70 + 380 * d / mx; g.append(sv("line", { x1: xd, x2: xd, y1: 6, y2: 128, stroke: "#0B132B", "stroke-dasharray": "4 3" }), sv("text", { x: Math.min(xd, 400), y: 144, class: "st-t" }, `Arrivals ${d}/h`)); return g; }
  function fixtureView() { const p = powerKw(), t = throughput(p), g = svgBox("Required against provided electrical power (hypothetical fixture)", 520, 96), mx = Math.max(t.required_kw, p) * 1.1;
    g.append(sv("text", { x: 0, y: 14, class: "st-t" }, "Required"), ...bar(70, 2, 380, 18, t.required_kw / mx, "#134074"), sv("text", { x: 458, y: 15, class: "st-t" }, t.required_kw + " kW"), sv("text", { x: 0, y: 44, class: "st-t" }, "Provided"), ...bar(70, 32, 380, 18, p / mx, t.meets_demand ? "#047857" : "#B42318"), sv("text", { x: 458, y: 45, class: "st-t" }, p + " kW"),
      sv("text", { x: 0, y: 82, class: "st-t" }, `Supports ${t.throughput_per_hour} of ${t.demand_per_hour} flights/h · shortfall ${t.shortfall_kw} kW`)); return { g, t }; }
  function canvas() { const a = A(), pads = a.pads || 1, ch = a.charging_units || 1, g = svgBox("Infrastructure canvas: pads, chargers and the grid feed", 520, 150);
    g.append(sv("rect", { x: 4, y: 52, width: 90, height: 46, rx: 8, fill: "#0B132B" }), sv("text", { x: 49, y: 80, class: "st-t w", "text-anchor": "middle" }, "Grid feed"));
    for (let i = 0; i < Math.min(ch, 8); i++) { const x = 130 + i * 44; g.append(sv("line", { x1: 94, y1: 75, x2: x + 16, y2: 40, stroke: "#94A3B8" }), sv("rect", { x, y: 24, width: 32, height: 32, rx: 6, fill: "#134074" }), sv("text", { x: x + 16, y: 44, class: "st-t w", "text-anchor": "middle" }, "C" + (i + 1))); }
    for (let i = 0; i < Math.min(pads, 8); i++) { const x = 130 + i * 44; g.append(sv("line", { x1: x + 16, y1: 56, x2: x + 16, y2: 96, stroke: "#94A3B8", "stroke-dasharray": "3 3" }), sv("circle", { cx: x + 16, cy: 112, r: 18, fill: "#EAF1FB", stroke: "#134074", "stroke-width": 2 }), sv("text", { x: x + 16, y: 116, class: "st-t", "text-anchor": "middle" }, "P" + (i + 1))); }
    g.append(sv("text", { x: 130, y: 12, class: "st-t" }, `${ch} charger(s) × ${E().charger_kw || "?"} kW`), sv("text", { x: 400, y: 146, class: "st-t" }, `${pads} pad(s)`)); return g; }
  function twoModels(s) { const t = throughput(powerKw()), d = h("div", "st-two"); d.append(h("b", "", "Two different models, two different numbers"));
    d.append(h("div", "", `Simplified energy-only fixture (HYPOTHETICAL): ${t.demand_per_hour} → ${t.throughput_per_hour} flights/h when power falls ${900} → ${powerKw()} kW. Uses only power, 60 kWh per flight and 0.80 utilization.`));
    d.append(h("div", "", s ? `Full simulator (pads, chargers, power, outages, arrivals): the power limit alone supports ${s.capacity.capacity_per_hour.grid} aircraft/h; pads support ${s.capacity.capacity_per_hour.pads}/h and bind first.` : "Full simulator: run Investigate to see its numbers. It is the operational model; the fixture is not a substitute for it.")); return d; }
  function e6Link() { const t = throughput(powerKw()); if (t.meets_demand) return null; const b = h("button", "st-btn st-e6", "Power shortfall: open experiment E6 in Coordinate"); b.type = "button"; b.onclick = () => { ctab = "studio"; open.E6 = true; sig = ""; root.AeroWorkspace.go("coordinate"); }; return b; }
  function aiLine() { const a = root.AeroAsk && AeroAsk.state && AeroAsk.state.ans, inv = a && a.investigation, d = h("div", "st-int"); d.append(h("b", "", "AI execution: "));
    d.append(document.createTextNode(inv ? `${provenance(inv, root.AeroLive)[1]} ` : "No AI mission run yet; use Ask about this site. ")); const b = h("button", "st-btn", "Open AI Mission Control"); b.type = "button"; b.onclick = () => { ctab = "control"; sig = ""; root.AeroWorkspace.go("coordinate"); }; d.append(b); return d; }
  function center(k) {
    const c = h("div", "st-center"), s = sm(), p = powerKw(); const cap = h("figure", "st-fig");
    if (k === "design") { c.append(h("h3", "", "Infrastructure canvas"), canvas(), h("h3", "", "Required and provided electrical power"), fixtureView().g, h("p", "st-sm", "HYPOTHETICAL fixture: 12 flights/h × 60 kWh ÷ 0.80 utilization. Not SunTrax data and not a utility statement."), twoModels(s));
      if (s) c.append(h("h3", "", "Operational capacity by resource (simulator)"), capBars(s)); }
    else if (k === "investigate") { c.append(h("h3", "", "Constraint register"), twoModels(s));
      if (!s) c.append(h("p", "st-note", "Run the investigation to fill the register. Until then there is no evidence about which limit binds.")); else {
        const cp = s.capacity, t = h("table", "st-tab"); t.append(h("caption", "st-sm", `Aircraft per hour each resource can support against ${cp.demand_per_hour} arriving (calculated; a necessary condition)`)); const hd = h("tr"); ["Resource", "Supports/h", "Needed for demand", "Status"].forEach(x => { const th = h("th", "", x); th.scope = "col"; hd.append(th); }); t.append(hd);
        [["Pads", cp.capacity_per_hour.pads, cp.needed_for_demand.pads, "pads"], ["Chargers", cp.capacity_per_hour.chargers, cp.needed_for_demand.chargers, "chargers"], ["Power (needs " + cp.needed_for_demand.grid_mw + " MW)", cp.capacity_per_hour.grid, "see label", "grid"]].forEach(([n, v, need, key]) => { const tr = h("tr", cp.binding === key || (key === "grid" && cp.binding === "grid") ? "bind" : ""); tr.append(h("td", "", n), h("td", "", String(v)), h("td", "", String(need)), h("td", "", v >= cp.demand_per_hour ? "keeps up" : "short" + (cp.binding === key ? " (binding)" : ""))); t.append(tr); }); c.append(t, capBars(s));
        c.append(h("h3", "", "Before and after"), baPanel(s)); } }
    else if (k === "improve") { c.append(h("h3", "", "Alternatives compared on training conditions"));
      if (!s) c.append(h("p", "st-note", "Alternatives appear after an investigation.")); else { const al = s.alternatives || [], g = svgBox("Pass rate of each alternative", 520, 22 * (al.length + 1) + 12);
        bar(0, 0, 0, 0, 0); g.append(sv("text", { x: 0, y: 14, class: "st-t" }, `Baseline ${s.baseline.passed}/${s.baseline.runs} runs met the rule`));
        al.forEach((a, i) => { const y = 22 + i * 22; g.append(sv("text", { x: 0, y: y + 12, class: "st-t" }, a.id), ...bar(40, y, 330, 14, a.retest_pass_rate || 0, a.retest_pass_rate > 0 ? "#047857" : "#B42318"), sv("text", { x: 378, y: y + 12, class: "st-t" }, `${Math.round((a.retest_pass_rate || 0) * 100)}% · ${a.description.slice(0, 22)}`)); }); c.append(g);
        const t = h("table", "st-tab"); t.append(h("caption", "st-sm", "Why each alternative was not accepted")); const hd = h("tr"); ["Option", "Result", "Reason"].forEach(x => { const th = h("th", "", x); th.scope = "col"; hd.append(th); }); t.append(hd);
        al.forEach(a => { const why = a.meets_rule_on_held_out ? "Met the rule on new conditions" : a.outcome === "no_improvement" ? "Did not improve the pass rate on training conditions, so it was not checked on new ones" : String(a.outcome || "").replace(/_/g, " "); const tr = h("tr"); tr.append(h("td", "", a.description), h("td", "", `${a.retest_pass_rate != null ? Math.round(a.retest_pass_rate * 100) + "%" : "n/a"}`), h("td", "", why)); t.append(tr); }); c.append(t, sensitivity(s), reversal(s)); } }
    else if (k === "understand") c.append(h("h3", "", "Decision briefing"), briefing(s));
    else if (k === "explore") c.append(h("h3", "", "Location inspector"), inspector());
    else if (k === "coordinate") c.append(coordinate());
    return c;
  }
  function baPanel(s) { const n = snap(s), w = h("div", "st-ba"); const row = (l, a, b) => { const r = h("div", "st-barow"); r.append(h("span", "", l), h("span", "", a), h("span", "", "→"), h("b", "", b)); return r; };
    if (!prev) { w.append(h("p", "st-sm", "Change available power or any control, then re-run: the previous result will appear here next to the new one.")); w.append(row("Runs met rule", "—", n.pass), row("Available power (kW)", "—", String(n.power))); return w; }
    w.append(row("Available power (kW)", String(prev.power), String(n.power)), row("Runs met rule", prev.pass, n.pass), row("Power supports (aircraft/h)", String(prev.grid), String(n.grid)), row("Binding resource", String(prev.binding), String(n.binding)), row("Alternatives tested", String(prev.alts), String(n.alts))); return w; }
  function sensitivity(s) { const w = h("div", "st-sec"); w.append(h("h3", "", "Sensitivity to tougher tests")); const r = (s.decision || {}).robustness;
    if (!r || r.status !== "ok") { w.append(h("p", "st-sm", "Not established: no option passed far enough to be stress-tested.")); return w; }
    const g = svgBox("Pass counts under each pre-declared tougher test", 520, 26 * r.rows.length * r.stressors.length + 10); let y = 6; for (const row of r.rows) for (const st of r.stressors) { const v = row.stressors[st]; g.append(sv("text", { x: 0, y: y + 14, class: "st-t" }, `${row.id} · ${st.replace(/_/g, " ")}`), ...bar(200, y, 220, 16, v[0] / v[1], "#134074"), sv("text", { x: 428, y: y + 13, class: "st-t" }, `${v[0]}/${v[1]}`)); y += 26; } w.append(g, h("p", "st-sm", r.basis)); return w; }
  function reversal(s) { const w = h("div", "st-sec"), c = s.capacity, cr = (s.decision || {}).cost_reversal || {}; w.append(h("h3", "", "Reversal thresholds and minimum infrastructure"));
    const ul = h("ul", "st-ul"); ul.append(h("li", "", `Arrival spacing at which today's equipment keeps up: about ${c.min_interval_with_current_min} min between arrivals (calculated; you entered ${c.arrival_interval_min}).`), h("li", "", `Calculated minimum for the current demand: ${c.needed_for_demand.pads} pads, ${c.needed_for_demand.chargers} chargers, ${c.needed_for_demand.grid_mw} MW${(c.beyond_search || []).length ? "; the search only went to " + c.search_limits.pads + " pads, " + c.search_limits.chargers + " chargers, " + c.search_limits.grid_mw + " MW, so " + c.beyond_search.map(x => x === "grid_mw" ? "power" : x).join(" and ") + " lie beyond it" : ""}.`),
      h("li", "", cr.status === "not_applicable" ? "Cost-ranking reversal: not applicable (" + cr.detail + ")" : "Cost-ranking reversal: " + (cr.detail || cr.status))); w.append(ul);
    const inf = s.infeasibility; if (inf) w.append(h("p", "st-note", `Bounded search, plain language: ${inf.count} of ${inf.of} tested outage conditions cannot be met by any schedule: even perfect scheduling is ${inf.shortfall_kwh_min} to ${inf.shortfall_kwh_max} kWh short. That is why the baseline met the rule in 0 of ${s.baseline.runs} runs, and why nothing tested fixed it.`));
    const su = s.sufficiency; if (su && su.next_step) w.append(h("p", "st-note", "Next investigation: " + su.next_step)); return w; }
  function claim(txt, basis, ev) { const d = h("details", "st-claim"); d.append(h("summary", "", txt)); d.append(h("p", "st-sm", "Evidence basis: " + basis + (ev ? " · " + ev : ""))); return d; }
  function briefing(s) { const d = h("article", "st-doc");
    if (!s) { d.append(h("p", "", "No simulation has been run for this scenario. The briefing assembles itself from the latest actual result."), h("p", "st-note", "Hypothetical inputs only: no recommendation is possible without a run and the evidence gates.")); return d; }
    d.append(h("h2", "", (s.verdict && s.verdict.headline) || "Result"), h("p", "", s.direct_answer));
    d.append(h("h3", "", "What the evidence supports"), claim(s.sufficiency.title + ". " + s.sufficiency.detail, "calculated by the engine", "tool: stress_test"));
    (s.passport_items || []).slice(0, 4).forEach(it => d.append(claim(it.text, it.basis, "tool: " + it.tool)));
    d.append(h("h3", "", "Assumptions (hypothetical, not measured)"), ul([`${A().pads} pad(s), ${A().charging_units} charger(s), ${E().charger_kw} kW each, ${E().kwh_per_charge} kWh per aircraft`, `Available power ${powerKw()} kW (your assumption)`, "Synthetic arrival wave and outages"]));
    d.append(h("h3", "", "Limitations"), ul(s.limitations || []), h("h3", "", "Must be verified outside this tool"), ul(s.external_verification_required || []));
    d.append(h("p", "st-note", "This briefing does not claim regulatory approval, operational readiness or completed experimental validation.")); return d; }
  const ul = a => { const u = h("ul", "st-ul"); a.forEach(x => u.append(h("li", "", x))); return u; };
  function inspector() { const w = h("div", "st-ins"), s = GS().sel; if (!s || s.lat == null) { w.append(h("p", "st-note", "Choose a place on the map first. The inspector then lists what is known about it.")); return w; }
    const near = Math.abs(s.lat - 28.1038) < 0.03 && Math.abs(s.lon + 81.8852) < 0.03, jur = s.jurisdiction || "Unresolved", docs = (root.AeroLive && AeroLive.docs) || [], have = docs.some(d => jur.toLowerCase().includes(String(d).toLowerCase()));
    w.append(h("h4", "", near ? "SunTrax (FDOT automated and connected vehicle test facility area)" : "Selected location"), ul([`Position ${(+s.lat).toFixed(4)}, ${(+s.lon).toFixed(4)}`, `Jurisdiction: ${jur}`,
      have ? "Local regulatory documents captured for this jurisdiction." : `Local regulatory documents NOT captured for ${jur}: zoning and approval requirements here are an evidence gap, not a finding of "allowed".`,
      "Public map layers (airspace, flood, obstacles, land use) are in the map's layer list; their sources are listed there.", `Current scenario: ${A().pads || 1} pad(s), ${A().charging_units || 1} charger(s), ${powerKw()} kW available (assumptions, not site data).`, near ? "Nothing here is a SunTrax statement, partnership or approval: the facility is only the place the scenario is anchored to." : "Scenario inputs are assumptions."]));
    const b = h("button", "st-btn", "Design infrastructure for this place"); b.type = "button"; b.onclick = () => root.AeroWorkspace.go("design"); w.append(b); return w; }
  function right(k) { const c = h("div", "st-right"), s = sm(); c.append(h("h3", "", "Interpretation")); const t = throughput(powerKw());
    const L = [];
    if (k === "design") L.push(["What it shows", `Available power ${powerKw()} kW against ${t.required_kw} kW required by the hypothetical fixture: ${t.meets_demand ? "no shortfall, 12 flights/h supported" : `a ${t.shortfall_kw} kW shortfall, about ${t.throughput_per_hour} flights/h supported`}.`], ["What you can change", "Pads, chargers, kW, kWh per aircraft and available power on the left."], ["What next", "Investigate this design to see where it breaks."]);
    else if (k === "investigate") L.push(["Bottleneck", s ? `The binding limit is ${s.capacity.binding}: it supports ${s.capacity.capacity_per_hour[s.capacity.binding] || s.capacity.capacity_per_hour.pads}/h against ${s.capacity.demand_per_hour}/h arriving. ${s.capacity.basis}` : "Not known until a run."], ["Power", `Available power ${powerKw()} kW${s ? ` supports ${s.capacity.capacity_per_hour.grid}/h in the simulator` : ""}; the fixture view says ${t.throughput_per_hour}/h at ${FIX.kwh} kWh per flight.`], ["What next", "Change a control, re-run, and compare before and after."]);
    else if (k === "improve") L.push(["What it shows", s ? `${(s.alternatives || []).length} alternatives were tested; ${s.verdict.alternatives_meeting_rule} met the rule.` : "Run an investigation first."], ["What 'not established' means", "No option tested inside the bounded search met the rule. This is not proof that nothing can."], ["What next", s && s.sufficiency ? s.sufficiency.next_step : "Investigate."]);
    else if (k === "understand") L.push(["How to read it", "Open a claim to see how it was derived. Calculated means the engine computed it; assumed means you entered it."], ["Not claimed", "Regulatory approval, operational readiness, completed validation."]);
    else if (k === "explore") L.push(["How to read it", "The map shows public layers; the inspector reports what is captured for the chosen place and what is missing."], ["What next", "Design the infrastructure for this place."]);
    else L.push(["Mission Control", "Shows what actually ran for the latest mission: interpretation, model steps, tools, errors and how the result was produced."], ["Research Mission Studio", "Experiments are proposals generated from bottlenecks, evidence gaps and model limitations."]);
    for (const [a, b] of L) { const d = h("div", "st-int"); d.append(h("b", "", a + ": "), document.createTextNode(b)); c.append(d); }
    if (k === "design" || k === "investigate" || k === "understand") { const e = e6Link(); if (e) c.append(e); c.append(aiLine()); } return c; }

  /* Coordinate: Research Mission Studio + AI Mission Control */
  let ctab = "studio";
  function provenance(inv, live) { const pm = inv && inv.planner_mode; if (!inv) return ["none", "No mission has been run yet."]; const kind = pm && pm.kind || "offline";
    if (/gemini/.test(kind)) { const v = live && live.status && live.status.verified === true; return v ? ["live", "Model steps came from Vertex AI; the numbers still come from the deterministic engine."] : ["double", "The server recorded model steps in live mode, but this page cannot tell a genuine Vertex call from a test double. Genuine inference is established only by the live smoke test, which has not passed for this release."]; }
    return ["offline", "Offline execution: deterministic planner and engine; no model call was made."]; }
  function mission() { const w = h("div", "st-mc"), a = root.AeroAsk && AeroAsk.state && AeroAsk.state.ans, inv = a && a.investigation, ip = SH.interp && SH.interp(), live = root.AeroLive || {};
    w.append(h("h3", "", "AI Mission Control"));
    const [kind, txt] = provenance(inv, live), chip = h("div", "st-chip st-" + kind, ({ live: "Genuine Vertex inference", double: "Model steps recorded (live mode): genuineness unverified", offline: "Offline execution", none: "No mission yet" })[kind]); w.append(chip, h("p", "st-sm", txt));
    w.append(h("p", "st-sm", "Server live mode: " + (live.on ? "on" : "off") + (live.status && live.status.model ? " · model " + live.status.model : "") + ". This page never claims genuine Vertex inference without a verified live smoke test."));
    w.append(h("h4", "", "Mission interpretation")); w.append(ip ? ul([`Source: ${ip.source}`, ...(ip.used && ip.used.length ? ["Model-read fields: " + ip.used.join(", ")] : []), ...((ip.rejected || []).length ? [(ip.rejected.length) + " proposed value(s) rejected by range checks"] : []), ...(ip.note ? [ip.note] : [])]) : h("p", "st-sm", "No interpretation recorded (offline or no mission text)."));
    if (!inv) { w.append(h("p", "st-note", "Ask a question (Ask panel) to execute a mission; its steps will be listed here.")); return w; }
    w.append(h("h4", "", "Execution")); w.append(ul([`Planner: ${(inv.planner_mode && inv.planner_mode.kind) || inv.planner} · steps used ${inv.steps_used} · model-chosen steps ${(inv.trace || []).filter(e => e.llm_call).length} · stop: ${inv.stop_reason}`, "Tools run: " + ((inv.tools_run || []).join(", ") || "none")]));
    const t = h("table", "st-tab"); const hd = h("tr"); ["#", "Step", "Tool", "ms", "Model", "Result"].forEach(x => { const th = h("th", "", x); th.scope = "col"; hd.append(th); }); t.append(hd);
    (inv.trace || []).forEach(e => { const tr = h("tr", e.error ? "bind" : ""); tr.append(h("td", "", String(e.seq)), h("td", "", e.node), h("td", "", e.tool || ""), h("td", "", String(e.duration_ms)), h("td", "", e.llm_call ? "model" : "deterministic"), h("td", "", e.error ? "error: " + e.error : "ok")); t.append(tr); }); w.append(t);
    const errs = (inv.trace || []).filter(e => e.error); w.append(h("p", "st-sm", errs.length ? errs.length + " step(s) failed; failures are shown, not hidden." : "No step errors recorded."));
    const s = sm(); if (s) w.append(h("h4", "", "Deterministic result and evidence"), ul([s.direct_answer, "Evidence references: " + ((s.passport_items || []).length) + " passport items, each labelled calculated / assumed."])); return w; }
  function studioTab() { const s = sm(), ctx = { pads: A().pads, grid_mw: parseFloat(I().in && I().in.grid_mw) || null, kwh: E().kwh_per_charge, jurisdiction: GS().sel && GS().sel.jurisdiction, live: root.AeroLive, power_kw: powerKw(), acceptable_delay_min: parseFloat(I().in && I().in.max_delay_min) || null };
    const w = h("div", "st-rs"); w.append(h("h3", "", "Research Mission Studio"), h("p", "st-note", "Proposed research only. Nothing here has been run, approved or validated. Every experiment is generated from this scenario's actual bottlenecks, evidence gaps and model limitations, and regenerates when they change."));
    const ex = enrich(root.AeroExperiment ? AeroExperiment.build(s, ctx) : [], s, ctx);
    if (!ex.length) { w.append(h("p", "st-note", "No experiment can be proposed yet: run Investigate so experiments come from actual findings.")); return w; }
    ex.forEach(e => { const d = h("details", "st-claim"); d.open = !!open[e.id]; d.ontoggle = () => { open[e.id] = d.open; }; d.append(h("summary", "", `${e.id} · ${e.title}`));
      const rows = [["Research question", e.question], ["Hypothesis", e.hypothesis], ["Linked finding", e.linked], ["Variables", `independent: ${e.independent.join("; ")} | dependent: ${e.dependent.join("; ")} | controlled: ${e.controlled.join("; ")}`], ["Measurements and data", e.measurements.join("; ")], ["Proposed acceptance criteria", e.success.join("; ")], ["Basis for criteria", e.critBasis || "n/a"], ["Safety and authorization", e.auth || "n/a"], ["Stakeholder categories", e.who.join(", ")], ["Expected decision impact", e.impact || "n/a"], ["Limitations", [].concat(e.gaps || [], e.limits || []).join("; ")], ["Status", e.status]];
      for (const [a, b] of rows) { const r = h("div", "st-int"); r.append(h("b", "", a + ": "), document.createTextNode(b)); d.append(r); } w.append(d); });
    const b = h("button", "st-btn", "Export research planning packet (Markdown)"); b.type = "button"; b.onclick = () => { const blob = new Blob([packetMd(ex, { scenario: `${A().pads} pad(s), ${A().charging_units} charger(s), ${powerKw()} kW available` })], { type: "text/markdown" }), a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "aerocivic_research_planning_packet.md"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 4000); };
    w.append(b); try { w.append(h("div", "st-sm", `${ex.length} proposed experiment(s)`)); } catch (_) {} return w; }
  function coordinate() { const c = h("div", "st-coord"), tb = h("div", "ws-tabs"); for (const [k, l] of [["studio", "Research Mission Studio"], ["control", "AI Mission Control"]]) { const b = h("button", "ws-tab", l); b.type = "button"; b.setAttribute("aria-pressed", String(ctab === k)); b.onclick = () => { ctab = k; sig = ""; paint(); }; tb.append(b); } c.append(tb, ctab === "studio" ? studioTab() : mission()); return c; }

  function paint() {
    const k = root.AeroWorkspace && AeroWorkspace.current(), body = $("body"); let st = $("ws-studio"); track();
    if (!k || !body) { if (st) st.remove(); return; }
    const s = sm(), key = JSON.stringify([k, ctab, !!s, s && s.reproducibility && s.reproducibility.result_digest, powerKw(), A().pads, A().charging_units, E().charger_kw, E().kwh_per_charge, I().in && I().in.arrival_interval_min, root.AeroAsk && AeroAsk.state && AeroAsk.state.ans && AeroAsk.state.ans.investigation && AeroAsk.state.ans.investigation.run_id, SH.interp && SH.interp(), prev && prev.pass, GS().sel && GS().sel.lat]);
    if (st && key === sig && st.dataset.ws === k) return; sig = key;
    if (st && root.document.activeElement && st.contains(document.activeElement) && document.activeElement.tagName === "INPUT") { sig = ""; return; }
    if (!st) { st = h("section", "st-studio"); st.id = "ws-studio"; st.setAttribute("aria-label", "Workspace studio"); }
    st.dataset.ws = k; { const hide = open.__hide ? "hidden" : "shown"; body.dataset.stDetail = hide; }
    { const g = h("div", "st-grid"); g.append(left(k), center(k), right(k)); const tg = h("button", "st-btn st-toggle", open.__hide ? "Show detailed analytics ▾" : "Hide detailed analytics ▴"); tg.type = "button"; tg.setAttribute("aria-expanded", String(!open.__hide)); tg.onclick = () => { open.__hide = !open.__hide; sig = ""; paint(); }; st.replaceChildren(g, tg); } const hd = $("ws-head"); if (hd && (st.parentNode !== body || hd.nextSibling !== st)) hd.after(st);
  }
  setInterval(paint, 500);
  function setPower(mw, e6) { try { root.AeroInvest.in.grid_mw = String(mw); } catch (e) {} if (e6) { ctab = "studio"; open.E6 = true; } sig = ""; }
  root.AeroStudio = Object.assign({}, api, { paint, powerKw, setPower });
})(typeof window !== "undefined" ? window : globalThis);

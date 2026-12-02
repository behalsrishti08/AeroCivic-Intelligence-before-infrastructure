/* Coordinate: proposed research planner. Every experiment is derived from numbers the simulation actually produced (summary.capacity, baseline_split, policy_comparison, your inputs).
   It is a PROPOSAL for physical or field testing, not a completed SunTrax experiment, partnership or approval. Pure function build() is tested under node. */
(function (root) {
  "use strict";
  const f = (x, d) => (x == null || !isFinite(+x)) ? "n/a" : (+x).toLocaleString("en-US", { maximumFractionDigits: d == null ? 1 : d });
  const rate = a => Array.isArray(a) ? `${a[0]} of ${a[1]}` : null;
  const LENSES = [["developer", "Developer / operator"], ["utility", "Utility / electrical engineer"], ["airspace", "Airspace and safety reviewer"], ["community", "Local government / community"], ["transport", "Transportation planning"], ["research", "Research validation"]];
  const WHO = { utility: "Serving electric utility (only it can state available capacity)", oem: "Aircraft manufacturer or operator (charge rate, battery limits, turnaround)", site: "Site owner / test-track operator (permission, access, safety rules)", faa: "FAA (if any aircraft movement is tested)", local: "Local fire/building authority (charging-equipment safety)" };
  const GAP_SIM = "Results are from a synthetic design-day model (24 aircraft, steady arrivals); no real traffic or site measurements were used.";
  function build(sm, ctx) {
    ctx = ctx || {}; sm = sm || {}; const cap = sm.capacity, split = (sm.baseline_split || {}).train || {}, pol = ((sm.policy_comparison || {}).rows) || [], out = [];
    if (!cap) return out;
    const demand = cap.demand_per_hour, c = cap.capacity_per_hour || {}, delayLim = ctx.acceptable_delay_min;
    if (c.pads != null && c.pads < demand) {
      const needOcc = cap.pad_occupancy_min && c.pads ? Math.round(cap.pad_occupancy_min * c.pads / demand * 10) / 10 : null;
      out.push({ id: "E1", title: "Does charging need to occupy the landing pad?",
        observed: `With the pads you entered, the model can turn around ${f(c.pads)} aircraft per hour against ${f(demand)} arriving; each aircraft holds a pad about ${f(cap.pad_occupancy_min)} min (${f(cap.charge_min)} min charging + turnaround). Adding chargers alone does not raise this limit (calculated from pad time).`,
        hypothesis: "If aircraft can charge at a separate stand instead of on the pad, pad time per aircraft falls to the turnaround time and the pad stops being the limit. (The model assumes charging on the pad; this is untested in the real world.)",
        independent: ["Where the aircraft charges: on the pad (baseline) or at a separate stand (intervention)"], dependent: ["Pad occupancy per aircraft (min)", "Queue length", "Aircraft completed per hour"],
        controlled: ["Aircraft type and energy per charge", "Charger rating", "Arrival schedule", "Number of pads and chargers"], baseline: "Charge on the landing pad (the model's assumption)", intervention: "Move the aircraft to a charging stand after landing, then back to the pad",
        measurements: ["Timestamped pad-in, charge-start, charge-end and pad-out for every aircraft", "Tow or taxi time between pad and stand", "Charger power over time"],
        success: [needOcc != null ? `Pad occupancy at or below about ${f(needOcc)} min per aircraft would let ${f(ctx.pads)} pad(s) keep up with the simulated arrivals (calculated: pads × 60 / arrival rate)` : "Pad occupancy low enough that pad capacity exceeds the arrival rate", "No aircraft or ground-safety incident during repositioning"],
        gaps: [GAP_SIM, "Whether the aircraft and site allow repositioning between pad and stand", "Real turnaround time (the model uses your input)"], limits: ["Model limitation: separate charging stands are not modelled (the engine keeps the aircraft on the pad while it charges). This experiment is the proposed research extension, not a built feature."], who: ["oem", "site", "faa"], physical: ["A real aircraft or representative ground-test article", "A second stand with its own charger and an approved ground-movement procedure", "Safety review before any movement test"],
        lens: { developer: "Whether to buy more pads or a charging stand is decided by this result; more chargers alone are not.", utility: "Charging on a stand does not change energy needed, but may change simultaneous load.", airspace: "Repositioning adds ground movements; pad count affects the approach and departure plan.", community: "Fewer pads may reduce the site footprint; stand placement affects noise and layout review.", transport: "If pad time is the limit, the number of aircraft per hour the site can serve is a planning input for any demand or accessibility case; it is a model result, not forecast demand.", research: "Tests the model's one structural assumption (charging occupies the pad). Needs timestamped real turnarounds before the simulation's pad result is trusted." } });
    }
    if (c.grid != null) {
      const g = ctx.grid_mw;
      out.push({ id: "E2", title: "Can the real connection supply the charging load?",
        observed: `You assumed ${f(g)} MW of grid capacity, which supports about ${f(c.grid)} aircraft per hour at ${f(ctx.kwh)} kWh each (against ${f(demand)} arriving). That MW figure is your assumption, not a utility statement.`,
        hypothesis: "The available service at the site can deliver at least the peak charging power the schedule needs without limiting charge rate.",
        independent: ["Connection capacity offered by the utility (kW)", "Number of chargers drawing at once"], dependent: ["Delivered charging power at the aircraft (kW)", "Voltage at the charger", "Charge duration"],
        controlled: ["Charger rating", "Energy per charge", "Ambient temperature (record it)"], baseline: "Charge one aircraft or load bank at a time", intervention: "Ramp to simultaneous charging up to the planned number of chargers",
        measurements: ["Metered demand (kW) at the service point at short intervals", "Delivered power per charger", "Any utility curtailment or protection trips"],
        success: ["Delivered power stays at the charger's rated value for the planned simultaneous load", "Metered demand stays within the capacity the utility confirms in writing"],
        gaps: ["Available capacity, upgrade needs and tariff are unknown until the utility answers", GAP_SIM], who: ["utility", "site", "local"], physical: ["Metering at the service point", "Load bank or charger test equipment", "Utility consent before drawing high load"],
        lens: { developer: "The assumed MW figure drives every result; confirm it before relying on any of them.", utility: "Ask for available capacity, interconnection process and demand-charge treatment at the site.", airspace: "No direct airspace effect; ensure charging equipment placement respects obstacle and safety setbacks.", community: "Large new loads may trigger permitting or utility review; flag early.", transport: "Charging capacity limits how many trips the site can serve; compare it with the ground options in the civic-need comparison before assuming new capacity is needed.", research: "The grid figure is a user assumption, so every simulated result inherits that uncertainty until a utility statement or metering replaces it." } });
    }
    const dis = split.disrupted, nor = split.normal;
    if (Array.isArray(dis) && dis[0] < dis[1]) {
      out.push({ id: "E3", title: "Does storage or load management carry charging through a grid outage?",
        observed: `On the tested conditions your design met the rule in ${rate(dis)} outage runs${Array.isArray(nor) ? ` and ${rate(nor)} normal-day runs` : ""}; the worst completion delay in outage runs was ${f(dis[2])} min${delayLim ? ` against a ${f(delayLim)} min limit` : ""}.`,
        hypothesis: "Adding on-site storage or a charging-priority rule reduces delay during a partial grid outage enough to meet the delay limit.",
        independent: ["Storage energy and power", "Charging order during the outage"], dependent: ["Completion delay per aircraft (min)", "Energy not delivered (kWh)", "Storage state of charge"],
        controlled: ["Outage depth and duration (simulated by limiting supply)", "Arrival schedule", "Energy per charge"], baseline: "Current equipment, first-come first-served", intervention: "Add the storage or ordering rule the Improve step proposes",
        measurements: ["Delivered power and storage state of charge over time", "Delay per aircraft", "Time to recover after supply returns"],
        success: [delayLim ? `Every aircraft completes within ${f(delayLim)} min of its ideal charge time during the staged limitation` : "Every aircraft completes within the delay limit you set", "Storage never goes below its reserve"],
        gaps: ["Storage efficiency and reserve are model values, not product data", "Outage events here are simulated stand-ins, not utility outage records", GAP_SIM], who: ["utility", "oem", "site"], physical: ["A controllable supply limit (or islanding test) approved by the utility", "Storage system with manufacturer test data"],
        lens: { developer: "Decide whether resilience is a requirement before paying for storage.", utility: "Outage behaviour and any islanding need utility agreement.", airspace: "If charging stops, aircraft may wait on pads; check the contingency plan for blocked pads.", community: "Backup equipment may carry fuel, noise or fire-code review.", transport: "Service reliability during outages matters for riders who depend on the trip; this result says how many tested outage runs stay within the delay limit, not how often outages occur.", research: "Outages here are simulated stand-ins. Validation needs real outage data or a staged supply-limit test, and storage test data from the manufacturer." } });
    }
    const ps = pol.filter(r => r.passed != null);
    if (ps.length > 1 && Math.max(...ps.map(r => r.passed)) !== Math.min(...ps.map(r => r.passed))) {
      const b = ps.find(r => r.is_baseline) || ps[0], best = ps.slice().sort((x, y) => y.passed - x.passed)[0];
      out.push({ id: "E4", title: "Does the charging order matter in practice?",
        observed: `In simulation, '${best.label || best.policy}' met the rule in ${best.passed} of ${best.runs} runs against ${b.passed} of ${b.runs} for '${b.label || b.policy}' on the same equipment.`,
        hypothesis: "On the same equipment, serving aircraft in the better order reduces worst-case delay.",
        independent: ["Charging order rule"], dependent: ["Worst and mean completion delay (min)", "Aircraft completed within the limit"], controlled: ["Equipment", "Arrival sequence (replay the same schedule)", "Energy per aircraft"],
        baseline: b.label || b.policy, intervention: best.label || best.policy, measurements: ["Arrival, start and finish time per aircraft", "Operator overrides of the order"],
        success: ["The better order lowers the worst completion delay on the same arrival schedule", "Operators can follow the rule without extra safety risk"], gaps: ["Real operators may override rules; the model assumes it follows them", GAP_SIM], who: ["site", "oem"], physical: ["A staged arrival schedule with real or surrogate aircraft", "Operator procedure for the ordering rule"],
        lens: { developer: "No equipment spend; an operating-rule change to try first.", utility: "A different order changes when load peaks, not total energy.", airspace: "Ordering affects who waits on a pad; check it does not conflict with priority operations.", community: "No physical change to the site.", transport: "An operating-order rule changes who waits, not how many can be served; check it against priority or accessibility obligations.", research: "A cheap first experiment: replay one arrival schedule under both orders. Confirms or refutes the model's ordering effect without new equipment." } });
    }
    { const L = ctx.live || (typeof window !== "undefined" ? window.AeroLive : null), jur = ctx.jurisdiction != null ? ctx.jurisdiction : (typeof S !== "undefined" && S.sel && S.sel.jurisdiction) || ""; 
      if (L && L.docs && jur && jur !== "Unresolved" && !L.docs.some(d => jur.toLowerCase().includes(String(d).toLowerCase()))) out.push({ id: "E5", title: `What do ${jur} approvals actually require?`,
        observed: `No regulatory documents are captured for ${jur}, so local zoning, land-use and approval requirements for this site are an evidence gap, not a finding. Nothing in this product states that the project is allowed.`,
        hypothesis: "The local code and the state/federal approvals that apply can be read from the primary documents and confirmed with the responsible office.",
        independent: ["Which primary documents are captured and reviewed"], dependent: ["Provisions found per topic (zoning, setbacks, approvals)", "Open questions answered by the office"], controlled: ["The same site and facility description"],
        baseline: "No local documents captured", intervention: "Capture the adopted code, record page-level quotations and review them; ask the local planning office",
        measurements: ["Document, edition and page for each provision", "Written answer from the planning office"], success: ["Each planning topic has a quoted provision or a recorded statement that none applies", "Open questions have a named owner and an answer"],
        gaps: ["Captured documents are evidence, not a determination; only the authority can decide"], limits: [], who: ["site", "local"], physical: ["No physical test: document capture and an office meeting"],
        lens: { developer: "Know the approval path before spending on equipment.", utility: "Local conditions can affect the service request.", airspace: "Local land-use rules sit alongside FAA notice requirements.", community: "This is where local rules and public concerns are recorded.", transport: "Local plans may set access and parking conditions.", research: "Closes an evidence gap; no model result changes." } }); }
    return out;
  }
  /* Dependency graph: nodes and edges come only from the experiments above (observed finding -> experiment; evidence gap -> experiment; experiment -> stakeholder to ask). */
  function graph(ex) {
    const nodes = [], edges = [], seen = new Set(), add = (id, label, kind, detail) => { if (!seen.has(id)) { seen.add(id); nodes.push({ data: { id, label, kind, detail } }); } };
    for (const e of ex) {
      add("x" + e.id, e.id + " " + e.title, "experiment", e.hypothesis); add("f" + e.id, "Finding " + e.id, "finding", e.observed); edges.push({ data: { id: "e-f" + e.id, source: "f" + e.id, target: "x" + e.id, label: "motivates" } });
      e.gaps.forEach((g, i) => { const gid = "g" + e.id + "-" + i; add(gid, g.length > 46 ? g.slice(0, 44) + "\u2026" : g, "gap", g); edges.push({ data: { id: "e-" + gid, source: gid, target: "x" + e.id, label: "limits" } }); });
      (e.limits || []).forEach((g, i) => { const gid = "m" + e.id + "-" + i; add(gid, "Model limitation", "limitation", g); edges.push({ data: { id: "e-" + gid, source: gid, target: "x" + e.id, label: "limits" } }); });
      e.who.forEach(k => { add("s" + k, (WHO[k] || k).split(" (")[0], "stakeholder", WHO[k] || k); edges.push({ data: { id: "e-" + e.id + k, source: "x" + e.id, target: "s" + k, label: "ask" } }); });
    }
    return { nodes, edges };
  }
  const COLOR = { finding: "#134074", experiment: "#0B132B", gap: "#B45309", limitation: "#7C3AED", stakeholder: "#047857" };
  function loadCy() { return new Promise((res, rej) => { if (root.cytoscape) return res(root.cytoscape); const sc = document.createElement("script"); sc.src = "vendor/cytoscape/cytoscape.min.js"; sc.onload = () => res(root.cytoscape); sc.onerror = () => rej(new Error("graph library not available")); document.head.append(sc); }); }
  function renderGraph(h, ex) {
    const g = graph(ex), box = h("details", { class: "xp-graph" }, h("summary", {}, `Dependency graph: ${g.nodes.length} items, ${g.edges.length} links`)), cv = h("div", { class: "xp-cy", role: "img", "aria-label": "Graph linking simulation findings, evidence gaps, experiments and stakeholders to ask. The same links are listed below as text." }), info = h("p", { class: "qi-sm", role: "status" }, "Select an item for its detail."),
      legend = h("p", { class: "qi-sm" }, ...Object.entries(COLOR).map(([k, c]) => h("span", { style: "margin-right:12px" }, h("span", { style: `display:inline-block;width:10px;height:10px;border-radius:50%;background:${c};margin-right:4px` }), k))),
      list = h("ul", { class: "qi-sm" }, ...g.edges.map(e => h("li", {}, `${g.nodes.find(n => n.data.id === e.data.source).data.label} \u2192 ${e.data.label} \u2192 ${g.nodes.find(n => n.data.id === e.data.target).data.label}`)));
    box.append(legend, cv, info, h("details", {}, h("summary", { class: "qi-sm" }, "Same links as text"), list));
    let done = false; box.addEventListener("toggle", () => { if (!box.open || done) return; done = true;
      loadCy().then(cy => { const c = cy({ container: cv, elements: [...g.nodes, ...g.edges], layout: { name: "breadthfirst", directed: true, padding: 10, spacingFactor: 1.1 }, wheelSensitivity: 0.2,
        style: [{ selector: "node", style: { label: "data(label)", "background-color": n => COLOR[n.data("kind")], color: "#0f172a", "font-size": 10, "text-wrap": "wrap", "text-max-width": 120, "text-valign": "bottom", "text-margin-y": 4, width: 18, height: 18 } }, { selector: "edge", style: { width: 1.5, "line-color": "#94a3b8", "target-arrow-shape": "triangle", "target-arrow-color": "#94a3b8", "curve-style": "bezier", label: "data(label)", "font-size": 8, color: "#475569" } }, { selector: "node:selected", style: { "border-width": 3, "border-color": "#134074" } }] });
        c.on("tap", "node", ev => { info.textContent = ev.target.data("kind") + ": " + ev.target.data("detail"); }); }).catch(e => { info.textContent = "The interactive graph could not load (" + e.message + "). The links are listed as text below."; }); });
    return box;
  }
  function render(h, sm, ctx, lens) {
    const ex = build(sm, ctx), box = h("section", { class: "xp", "aria-label": "Proposed research experiments" });
    box.append(h("h3", {}, "Proposed experiments"), h("p", { class: "qi-neutral" }, "Proposed research only. These are plans for physical or field testing derived from this simulation. They are not a completed SunTrax experiment, partnership or approval, and no organization named here has agreed to anything."));
    if (!ex.length) { box.append(h("p", { class: "qi-note" }, "No experiment can be proposed yet: run Investigate first so experiments come from the simulation's actual findings.")); return box; }
    const bar = h("div", { class: "xp-lens", role: "group", "aria-label": "Professional perspective" }); let cur = lens || "developer"; const list = h("div", {});
    const li = a => h("ul", {}, ...a.map(x => h("li", {}, x)));
    const paint = () => { [...bar.children].forEach(b => b.setAttribute("aria-pressed", String(b.dataset.l === cur))); list.replaceChildren(...ex.map(e => h("details", { class: "xp-card", open: e.id === "E1" || ex.length === 1 ? "open" : null },
      h("summary", {}, h("b", {}, e.id + " · " + e.title)), h("p", { class: "qi-answer" }, h("b", {}, "Observed in the simulation: "), e.observed),
      h("p", { class: "xp-lensline" }, h("b", {}, (LENSES.find(l => l[0] === cur) || [])[1] + ": "), e.lens[cur]),
      h("p", {}, h("b", {}, "Hypothesis: "), e.hypothesis),
      h("div", { class: "xp-cols" }, h("div", {}, h("h4", {}, "Independent variables"), li(e.independent), h("h4", {}, "Dependent variables"), li(e.dependent), h("h4", {}, "Controlled conditions"), li(e.controlled)),
        h("div", {}, h("h4", {}, "Baseline"), h("p", {}, e.baseline), h("h4", {}, "Intervention"), h("p", {}, e.intervention), h("h4", {}, "Required measurements"), li(e.measurements))),
      h("h4", {}, "Success criteria"), li(e.success), h("h4", {}, "Evidence gaps"), li(e.gaps), ...((e.limits || []).length ? [h("h4", {}, "Model limitations"), li(e.limits)] : []), h("h4", {}, "Proposed stakeholders to ask"), li(e.who.map(k => WHO[k])), h("h4", {}, "Physical validation required"), li(e.physical)))); };
    for (const [k, t] of LENSES) { const b = h("button", { type: "button", "data-l": k, class: "qi-btn", onclick: () => { cur = k; paint(); } }, t); bar.append(b); }
    box.append(h("p", { class: "qi-sm" }, "One set of simulation results, six professional perspectives (none implies endorsement by any organization):"), bar, list, renderGraph(h, ex)); paint(); return box;
  }
  const api = { build, render, graph, LENSES }; if (typeof module !== "undefined" && module.exports) module.exports = api; else root.AeroExperiment = api;
})(typeof window !== "undefined" ? window : globalThis);

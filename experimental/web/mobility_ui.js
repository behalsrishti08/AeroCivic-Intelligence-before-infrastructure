/* Explore: ground-first mobility comparison. Inputs live in the shared scenario (S.mobility) so they persist across stages; the result is computed on the server
   (POST /api/lab/mobility: generalized cost = fare + value of time x hours, passenger-budget eligibility, availability, crossover, lifecycle, break-even) and is marked
   out of date as soon as an input changes. Missing values are unknown, never zero. The example inputs are SYNTHETIC (R9.8 flagship), not data. */
(function () {
  if (typeof document === "undefined" || typeof h !== "function" || typeof post !== "function" || typeof S === "undefined") return;
  const M = window.AeroMobility = {};
  const F = ["access", "wait", "ride", "transfer", "egress", "fare"];
  const EX = { input_class: "synthetic", budget_usd: 30, value_of_time_usd_per_h: 20, journeys: [["Bus", "ground", 95, 2], ["Electric shuttle", "ground", 50, 8], ["Private ride", "ground", 35, 25], ["Air taxi + ground", "air", 30, 72]].map(([name, kind, ride, fare]) => ({ name, kind, access: 0, wait: 0, ride, transfer: 0, egress: 0, fare, available: true })) };
  const st = () => (S.mobility = S.mobility || { input_class: "user_assumption", budget_usd: "", value_of_time_usd_per_h: "", journeys: [], econ: {}, res: null, err: null, busy: false, stale: false });
  const money = x => x == null ? "—" : "$" + (Math.round(x * 100) / 100).toFixed(2);
  /* Understand: a read-only summary of the last comparison, so the civic-need result is visible where decisions are weighed. Shows nothing it was not given. */
  /* A crossover is a decision reversal only when the air option is eligible; otherwise it is a conditional generalized-cost comparison. */
  const crossLine = (r, c, short) => { const air = (r.rows || []).find(x => x.name === c.air), elig = !air || air.status === "eligible";
    if (c.equal_cost_value_of_time_usd_per_h == null) return `${c.air} is never cheaper than ${c.ground} in generalized cost at any value of time.`;
    const v = money(c.equal_cost_value_of_time_usd_per_h) + "/h";
    return elig ? (short ? `The choice between ${c.ground} and ${c.air} reverses at a value of time of ${v} (you assumed ${money(r.value_of_time_usd_per_h)}/h).` : `${c.air} and ${c.ground} have equal generalized cost at a value of time of ${v} (${c.note}).`)
      : `Conditional crossover, not a decision reversal: ${c.air} would equal ${c.ground} in generalized cost only at a value of time of ${v} (you assumed ${money(r.value_of_time_usd_per_h)}/h). ${c.air} is not eligible under the passenger fare budget, so it stays excluded at any value of time.`; };
  M.summaryCard = function () {
    const m = S.mobility, r = m && m.res; if (!r) return h("section", { class: "ux-card mb", "aria-label": "Civic need summary" }, h("div", { class: "ux-eyebrow" }, "Understand · civic need"), h("p", { class: "ux-note" }, "No ground-first comparison has been run. Open Explore, add the trip options people could use today and compare them: the result appears here with its reversal thresholds."));
    const cross = (r.crossovers || []).map(c => crossLine(r, c, true));
    const inel = r.rows.filter(x => x.status !== "eligible").map(x => `${x.name}: ${(x.reasons || []).join("; ")}`);
    return h("section", { class: "ux-card mb", "aria-label": "Civic need summary" }, h("div", { class: "ux-eyebrow" }, "Understand · civic need"), h("p", { class: "mb-ans" }, r.statement),
      r.no_build_option ? h("p", { class: "ux-note" }, "The best eligible option is a ground option: no new aviation infrastructure is needed to serve this trip under these inputs.") : "",
      ...cross.map(t => h("p", { class: "ux-note" }, h("b", {}, /^Conditional/.test(t) ? "Cost crossover: " : "Reversal threshold: "), t)), inel.length ? h("details", {}, h("summary", {}, `${inel.length} option(s) not eligible`), h("ul", {}, ...inel.map(t => h("li", {}, t)))) : "",
      r.lifecycle ? h("p", { class: "ux-note" }, `Lifecycle present cost: ${money(r.lifecycle.present_cost_usd)} over ${r.lifecycle.years} year(s).`) : "", r.break_even ? h("p", { class: "ux-note" }, r.break_even.statement) : "",
      h("p", { class: "ux-note" }, `Inputs: ${r.input_class === "synthetic" ? "SYNTHETIC EXAMPLE, not local transportation data" : "your assumptions, not verified local data"}. Server calculation; no demand forecast.`));
  };
  M.panel = function () {
    const m = st(), box = h("section", { class: "ux-card mb", "aria-label": "Ground-first mobility comparison" });
    /* the shell re-renders the Explore stage when map facts arrive; inputs live in S.mobility so nothing is lost, and focus returns to the same field */
    const act = document.activeElement, keep = M._box && act && M._box.contains(act) ? act.getAttribute("aria-label") : null; M._box = box;
    if (keep) setTimeout(() => { const e = [...box.querySelectorAll("[aria-label]")].find(x => x.getAttribute("aria-label") === keep); if (e) { e.focus(); try { e.setSelectionRange(e.value.length, e.value.length); } catch (_) { } } }, 0);
    const touch = () => {   /* typing: keep focus (no redraw); mark the result out of date and the example as edited */
      if (m.res && !m.stale) { m.stale = true; const r = box.querySelector(".mb-res"); if (r) { r.classList.add("stale"); r.prepend(h("p", { class: "ux-note", role: "status" }, "Out of date: an input changed. Compare again.")); } }
      if (m.input_class === "synthetic") { m.input_class = "user_assumption"; const t = box.querySelector(".mb-tag"); if (t) t.textContent = "EDITED EXAMPLE — these are now your assumptions"; } };
    const dirty = () => { touch(); draw(); };   /* structural change: redraw */
    const num = (v, set, label) => h("input", { type: "number", min: 0, step: "any", value: v == null ? "" : v, "aria-label": label, oninput: e => { set(e.target.value === "" ? null : +e.target.value); touch(); } });
    async function run() {
      m.busy = true; m.err = null; draw();
      const body = { input_class: m.input_class, budget_usd: m.budget_usd === "" ? null : +m.budget_usd, value_of_time_usd_per_h: m.value_of_time_usd_per_h === "" ? null : +m.value_of_time_usd_per_h,
        journeys: m.journeys.map(j => Object.assign({ connection_cost: 0 }, j)) };
      const ec = m.econ || {}, opex = String(ec.opex || "").split(/[,\s]+/).filter(x => x !== "").map(Number);
      if (ec.capex !== "" && ec.capex != null && opex.length && opex.every(isFinite)) body.lifecycle = { capex: +ec.capex, annual_opex: opex, discount_rate: ec.rate === "" || ec.rate == null ? 0 : +ec.rate / 100 };
      if ([ec.fixed, ec.price, ec.variable].every(v => v !== "" && v != null)) body.break_even = { fixed: +ec.fixed, price: +ec.price, variable: +ec.variable };
      try { m.res = await post("/api/lab/mobility", body); m.stale = false; } catch (e) { m.res = null; m.err = e.message || String(e); }
      m.busy = false; draw();
    }
    function draw() {
      box.replaceChildren(h("div", { class: "ux-eyebrow" }, "Explore · ground-first mobility"), h("h5", {}, "Compare ways to make this trip"),
        m.input_class === "synthetic" ? h("div", { class: "mb-tag", role: "note" }, "SYNTHETIC EXAMPLE — illustrative inputs from the R9.8 flagship, not data for this place") : "",
        h("p", { class: "ux-note" }, "Generalized cost = fare + value of time × door-to-door hours. A trip is eligible only if it is available and its cost is within the passenger budget. Leave a field empty if unknown: it stays unknown, never zero."));
      const LBL = { access: "Access min", wait: "Wait min", ride: "Ride min", transfer: "Transfer min", egress: "Egress min", fare: "Fare $" };
      const row = (j, i) => h("fieldset", { class: "mb-opt" }, h("legend", { class: "qi-sr" }, "Option " + (i + 1)),
        h("div", { class: "mb-oh" }, h("input", { value: j.name, "aria-label": "Option name", oninput: e => { j.name = e.target.value; touch(); } }),
          h("select", { "aria-label": "Kind", onchange: e => { j.kind = e.target.value; dirty(); } }, ...["ground", "air"].map(k => h("option", { value: k, selected: j.kind === k ? "" : null }, k))),
          h("select", { "aria-label": "Available", onchange: e => { j.available = e.target.value === "yes" ? true : e.target.value === "no" ? false : null; dirty(); } }, ...[["yes", "available"], ["no", "not available"], ["unknown", "availability unknown"]].map(([v, t]) => h("option", { value: v, selected: (j.available === true ? "yes" : j.available === false ? "no" : "unknown") === v ? "" : null }, t))),
          h("button", { class: "pbtn", "aria-label": "Remove " + j.name, onclick: () => { m.journeys.splice(i, 1); dirty(); } }, "×")),
        h("div", { class: "mb-og" }, ...F.map(k => h("label", {}, LBL[k], num(j[k], v => { j[k] = v; }, `${j.name} ${k}`)))));
      box.append(h("div", { class: "mb-row" }, h("label", {}, "Passenger budget ($)", num(m.budget_usd, v => { m.budget_usd = v; }, "Passenger budget in dollars")), h("label", {}, "Value of time ($/h)", num(m.value_of_time_usd_per_h, v => { m.value_of_time_usd_per_h = v; }, "Value of time in dollars per hour")),
        h("button", { class: "pbtn", onclick: () => { Object.assign(m, JSON.parse(JSON.stringify(EX)), { res: null, stale: false, err: null }); draw(); } }, "Load affordability example (synthetic: $30 budget, Florida Poly-style commute)")),
        m.journeys.length ? h("div", { class: "mb-opts" }, ...m.journeys.map(row))
          : h("p", { class: "ux-note", role: "status" }, "No options yet. Add one, or load the synthetic example."),
        h("div", { class: "mb-row" }, h("button", { class: "pbtn", onclick: () => { m.journeys.push({ name: "Option " + (m.journeys.length + 1), kind: "ground", access: null, wait: null, ride: null, transfer: null, egress: null, fare: null, available: null }); dirty(); } }, "Add option"),
          h("button", { class: "ux-btn", disabled: m.busy || !m.journeys.length ? "" : null, onclick: run }, m.busy ? "Comparing…" : "Compare")));
      const ec = m.econ = m.econ || {}, tx = (k, label, ph) => h("label", {}, label, h("input", { type: "text", inputmode: "decimal", placeholder: ph || "", value: ec[k] == null ? "" : ec[k], "aria-label": label, oninput: e => { ec[k] = e.target.value; touch(); } }));
      box.append(h("details", { class: "mb-econ" }, h("summary", {}, "Lifecycle cost and break-even (optional, your assumptions)"),
        h("p", { class: "ux-note" }, "These are inputs you supply; AeroCivic holds no cost, fare or ridership data. Present cost = capex + discounted annual operating costs (end-of-year, no residual value). Leave blank to skip."),
        h("div", { class: "mb-row" }, tx("capex", "Capital cost ($)", "e.g. 5000000"), tx("opex", "Annual operating cost by year ($, comma-separated)", "e.g. 400000, 400000, 400000"), tx("rate", "Discount rate (%)", "e.g. 5")),
        h("div", { class: "mb-row" }, tx("fixed", "Fixed cost to recover ($)", ""), tx("price", "Price per paying passenger ($)", ""), tx("variable", "Variable cost per passenger ($)", ""))));
      if (m.err) box.append(h("p", { class: "ux-note mb-err", role: "alert" }, "The comparison did not run: " + m.err));
      const r = m.res; if (!r) return;
      const pill = s => h("span", { class: "mb-pill " + s }, s);
      box.append(h("div", { class: "mb-res" + (m.stale ? " stale" : ""), "aria-live": "polite" }, m.stale ? h("p", { class: "ux-note", role: "status" }, "Out of date: an input changed. Compare again.") : "",
        h("p", { class: "mb-ans" }, r.statement), h("table", { class: "mb-t" }, h("caption", { class: "qi-sr" }, "Server result per option"), h("thead", {}, h("tr", {}, ...["Option", "Time", "Cost", "Gen. cost"].map(t => h("th", { scope: "col" }, t)))),
          h("tbody", {}, ...r.rows.map(x => h("tr", { class: x.name === r.best_eligible ? "best" : "" }, h("td", {}, h("div", {}, x.name + (x.name === r.best_eligible ? " · lowest eligible" : "")), pill(x.status), (x.reasons || []).length ? h("div", { class: "ux-note" }, x.reasons.join("; ")) : ""),
            h("td", { class: "mono" }, x.minutes == null ? "unknown" : x.minutes + " min"), h("td", { class: "mono" }, money(x.cost_usd)), h("td", { class: "mono" }, money(x.generalized_cost_usd)))))),
        ...r.crossovers.map(c => h("p", { class: "ux-note" }, crossLine(r, c, false))),
        r.lifecycle ? h("p", { class: "mb-ans" }, `Lifecycle present cost over ${r.lifecycle.years} year(s): ${money(r.lifecycle.present_cost_usd)} (${r.lifecycle.basis}).`) : "",
        r.break_even ? h("p", { class: "mb-ans" }, r.break_even.statement) : "",
        h("p", { class: "ux-note" }, `Inputs: ${r.input_class === "synthetic" ? "synthetic example" : "your assumptions"}. Server calculation; not a demand forecast, fare recommendation or service approval.`)));
    }
    draw(); return box;
  };
})();

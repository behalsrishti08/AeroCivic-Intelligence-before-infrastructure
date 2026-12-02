/* Decision intelligence and the operational what-if lab (Improve and Investigate). Everything shown comes from the server: summary.decision (decision_bridge: MVI, reversal,
   robustness, fragility, computed from held-out validation and the pre-declared tougher tests) and POST /api/lab/whatif_ops (paired runs on training conditions, never applied).
   No number here is computed or invented in the browser. */
(function () {
  if (typeof document === "undefined" || typeof h !== "function" || typeof post !== "function") return;
  const D = window.AeroDecision = {};
  const css = h("style", { id: "dec-css" }, `
/* Timeless Intelligence tokens (ti.css, from the approved DESIGN.md): ivory canvas, hairline warm dividers, navy ink, architectural blue for active data, JetBrains Mono for figures, restrained semantic colours. */
.dc,.mb{border:1px solid var(--line,#E2E0D8);border-radius:var(--r-lg,8px);padding:14px 16px;margin:12px 0;background:#fff;color:var(--ink,#1a1c1b)}
.dc h3{margin:0 0 8px;font:600 1.125rem/1.625rem Geist,Inter,system-ui,sans-serif;letter-spacing:-.01em;color:var(--navy,#0B132B)}
.dc .dc-k,.mb .mb-tag{font:500 .75rem/1rem Geist,Inter,system-ui,sans-serif;letter-spacing:.03em;text-transform:uppercase;color:var(--mute,#5b6070)}
.dc .dc-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:.75rem;margin:8px 0}.dc .dc-cell{border:1px solid var(--line,#E2E0D8);border-radius:var(--r-md,6px);padding:10px 12px;background:var(--surface,#faf9f7)}
.dc table,.mb table{border-collapse:collapse;font-size:.8125rem;width:100%}.dc td,.dc th,.mb td,.mb th{border-bottom:1px solid var(--line,#E2E0D8);padding:5px 6px;text-align:left;vertical-align:top}
.dc th,.mb th{font:500 .6875rem/1rem var(--mono,monospace);letter-spacing:.03em;text-transform:uppercase;color:var(--mute,#5b6070)}
.dc .dc-m,.mb .mono,.mb input[type=number]{font-family:var(--mono,monospace);font-variant-numeric:tabular-nums}
.dc .band,.mb .mb-pill{display:inline-block;border-radius:var(--r,4px);padding:1px 8px;font:500 .75rem/1.25rem var(--mono,monospace);letter-spacing:.02em;border:1px solid var(--line2,#D8D6CE);background:var(--surface-low,#f4f3f1)}
.dc .band.fragile,.mb .mb-pill.ineligible{border-color:var(--bad,#DC2626);color:var(--bad,#DC2626);background:#fff}.dc .band.moderate,.mb .mb-pill.unknown{border-color:var(--warn,#D97706);color:#92400e;background:#fff}
.dc .band.stable_in_tested_range,.mb .mb-pill.eligible{border-color:var(--ok,#059669);color:#065f46;background:#fff}
.dc .cellbar{height:6px;border-radius:var(--r-sm,2px);background:var(--surface-high,#e9e8e6);overflow:hidden;min-width:48px;margin-top:3px}.dc .cellbar i{display:block;height:100%;background:var(--blue,#2563EB)}
.dc .wf,.mb .mb-row{display:flex;gap:.5rem;flex-wrap:wrap;align-items:flex-end;margin:8px 0}.dc .wf label,.mb label{display:flex;flex-direction:column;font:500 .75rem/1rem Geist,Inter,system-ui,sans-serif;color:var(--mute,#5b6070);gap:3px}
.dc select,.dc input,.mb select,.mb input{font:inherit;font-size:.8125rem;padding:5px 7px;border:1px solid var(--line2,#D8D6CE);border-radius:var(--r-md,6px);background:#fff;max-width:100%}.mb .mb-t input{width:5.5em}.mb .mb-t td:first-child input{width:9em}
.dc input:focus-visible,.dc select:focus-visible,.mb input:focus-visible,.mb select:focus-visible{outline:2px solid var(--blue,#2563EB);outline-offset:1px}
.mb .mb-tag{display:inline-block;border:1px solid var(--warn,#D97706);color:#92400e;border-radius:var(--r,4px);padding:2px 8px;margin:4px 0}.mb .mb-ans{font:500 .9375rem/1.4 Geist,Inter,system-ui,sans-serif;color:var(--navy,#0B132B)}
.mb .mb-opt{border:1px solid var(--line,#E2E0D8);border-radius:var(--r-md,6px);padding:8px;margin:6px 0;background:var(--surface,#faf9f7)}.mb .mb-oh{display:flex;gap:4px;flex-wrap:wrap;margin-bottom:6px}.mb .mb-oh input{flex:1 1 8em;min-width:0}.mb .mb-og{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}.mb .mb-og input{width:100%;box-sizing:border-box}.mb .mb-pill{margin-top:2px}
.mb tr.best td{background:var(--sky,#EAF0FD)}.mb .mb-res.stale{opacity:.55}.mb .mb-err{color:var(--bad,#DC2626)}`);
  if (!document.getElementById("dec-css")) document.head.append(css);
  const n = x => (x == null ? "—" : (Math.round(x * 100) / 100).toLocaleString());

  /* Improve: Minimum Viable Infrastructure, decision reversal, robustness grid and Decision Fragility */
  D.card = function (sm) {
    const dv = sm && sm.decision; if (!dv) return h("p", { class: "qi-note" }, "Decision analysis was not returned for this result (the server may be older than this page).");
    const m = dv.mvi, f = dv.fragility || {}, rv = dv.cost_reversal || {}, rob = dv.robustness || {}, oe = dv.operations_vs_equipment || {};
    const desc = id => id === "baseline" ? "Your design" : ((sm.alternatives || []).find(a => a.id === id) || {}).description || id;
    const stx = Object.fromEntries((sm.stress || []).map(s => [s.name, s.description]));
    const op = m.operational;
    const mviCell = h("div", { class: "dc-cell" }, h("div", { class: "dc-k" }, "Minimum viable infrastructure"),
      op ? h("p", {}, h("b", {}, desc(op.id)), ` · ${n(op.cost)} ${m.units} · met the rule in ${op.held_out[0]} of ${op.held_out[1]} held-out runs`) : h("p", {}, "No option checked on new conditions met the rule in every run."),
      h("p", { class: "qi-sm" }, m.strict.status === "eligible_tested_candidates" ? `Strict answer: ${m.strict.winners.map(desc).join(", ")}.` : "Strict answer: none eligible yet — " + (op && op.pending ? op.pending : "no option passed every gate") + "."),
      h("details", {}, h("summary", { class: "qi-sm" }, `Why the others were not chosen (${Object.keys(m.rejected).length})`), h("ul", { class: "qi-sm" }, ...Object.entries(m.rejected).map(([k, why]) => h("li", {}, h("b", {}, desc(k) + ": "), why.join("; "))))),
      h("p", { class: "qi-sm" }, `Costs: ${m.cost_basis.basis}.`));
    const revCell = h("div", { class: "dc-cell" }, h("div", { class: "dc-k" }, "Decision reversal"),
      rv.status === "ok" && rv.thresholds.length ? h("ul", { class: "qi-sm" }, ...rv.thresholds.slice(0, 4).map(t => h("li", {}, `${desc(rv.challenger)} becomes cheaper than ${desc(rv.current)} if ${t.coefficient.replace("per_", "cost per ").replace("_", " ")} is ×${t.factor} its assumed value.`)))
        : h("p", { class: "qi-sm" }, rv.detail || "Not applicable."),
      oe.status === "conditional_on_tested_requirements" ? h("p", { class: "qi-sm" }, oe.detail) : "");
    const fragCell = h("div", { class: "dc-cell" }, h("div", { class: "dc-k" }, "Decision fragility"),
      f.status === "ok" ? [h("p", {}, h("span", { class: "band " + f.band }, f.band.replace(/_/g, " ")), ` tougher tests met ${f.tougher_tests_met}/${f.tougher_tests_total}` + (f.nearest_cost_reversal_factor ? `; nearest cost reversal ×${f.nearest_cost_reversal_factor}` : "")), h("p", { class: "qi-sm" }, f.bands)]
        : h("p", { class: "qi-sm" }, f.detail || "Not assessed."));
    const rows = rob.rows || [], cols = rob.stressors || [];
    const grid = rows.length && cols.length ? h("details", { open: true }, h("summary", { class: "qi-sm" }, h("b", {}, "Robustness under the tougher tests"), ` (training conditions only, ${rob.runs_per_cell || "?"} runs per cell)`),
      h("div", { class: "qi-scroll" }, h("table", {}, h("caption", { class: "qi-sr" }, "Runs that met the rule under each pre-declared tougher test"),
        h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Design"), ...cols.map(c => h("th", { scope: "col", title: stx[c] || c }, stx[c] || c)))),
        h("tbody", {}, ...rows.map(r => h("tr", {}, h("td", {}, desc(r.id) + (op && r.id === op.id ? " (choice)" : "")), ...cols.map(c => { const x = r.stressors[c]; return h("td", { class: "dc-m" }, x ? [`${x[0]}/${x[1]}`, h("div", { class: "cellbar", role: "img", "aria-label": `${x[0]} of ${x[1]} runs met the rule` }, h("i", { style: `width:${Math.round(100 * x[0] / Math.max(1, x[1]))}%` }))] : "—"); })))))),
      rob.status === "stopped_by_limit" ? h("p", { class: "qi-note" }, "Robustness stopped at the run limit; rows shown are complete, others were not run.") : "") : "";
    return h("section", { class: "dc", "aria-label": "Decision intelligence" }, h("h3", {}, "Decision intelligence"), h("div", { class: "dc-grid" }, mviCell, revCell, fragCell), grid,
      h("p", { class: "qi-note" }, "Computed from the simulation results above (held-out validation and the pre-declared tougher tests). Not a recommendation to build, not a cost estimate, not an approval."));
  };

  /* Investigate: operational what-if. Paired against your design on the same training conditions and seeds; never applied, never on held-out conditions. */
  D.whatif = function (payload, sm) {
    const st = { busy: false, res: null, err: null }; const box = h("section", { class: "dc", "aria-label": "Operational what-if" });
    const kind = h("select", { "aria-label": "What to change" }, ...[["pads", "Landing pads"], ["chargers", "Chargers"], ["grid_mw", "Grid capacity (MW)"], ["battery_mwh", "Storage energy (MWh)"], ["discharge_mw", "Storage power (MW)"], ["policy", "Charging order"]].map(([v, t]) => h("option", { value: v }, t)));
    const val = h("input", { type: "number", step: "any", "aria-label": "New value", style: "width:110px" });
    const pol = h("select", { "aria-label": "Charging order", hidden: "" }, ...((sm.policy_comparison || {}).rows || []).map(r => h("option", { value: r.policy }, r.label)));
    kind.onchange = () => { const p = kind.value === "policy"; pol.hidden = !p; val.hidden = p; };
    const out = h("div", { role: "status", "aria-live": "polite" });
    const go = h("button", { class: "qi-btn", onclick: async () => {
      const ch = {}; if (kind.value === "policy") ch.policy = pol.value; else { if (val.value === "") { st.err = "Enter a value."; render(); return; } ch[kind.value] = (kind.value === "pads" || kind.value === "chargers") ? parseInt(val.value, 10) : +val.value; }
      st.busy = true; st.err = null; render();
      try { st.res = await post("/api/lab/whatif_ops", Object.assign({}, payload, { changes: ch })); } catch (e) { st.res = null; st.err = e.message || String(e); }
      st.busy = false; render(); } }, "Run what-if");
    function render() {
      out.replaceChildren();
      if (st.busy) return out.append(h("p", { class: "qi-note" }, "Running your design and the change on the same conditions…"));
      if (st.err) return out.append(h("p", { class: "qi-note qi-limit", role: "alert" }, "The what-if did not run: " + st.err));
      const r = st.res; if (!r) return out.append(h("p", { class: "qi-sm" }, "Nothing is changed in your scenario. Choose one change and run it against your design."));
      const worse = r.conditions.filter(c => c.change[0] < c.yours[0]), better = r.conditions.filter(c => c.change[0] > c.yours[0]);
      out.append(h("p", { class: "qi-answer" }, `${r.description}: ${r.with_change.passed}/${r.with_change.runs} runs met the rule, against ${r.yours.passed}/${r.yours.runs} for your design.`),
        h("p", { class: "qi-sm" }, `Paired run by run: both met it ${r.paired.both}, only the change ${r.paired.only_change}, only yours ${r.paired.only_yours}, neither ${r.paired.neither}. Worst delay ${n(r.yours.worst_delay_min)} → ${n(r.with_change.worst_delay_min)} min. Capital change ${n(r.hypothetical_capital_delta)} (${r.cost_units}).`),
        (r.paired.only_change === 0 && r.paired.only_yours === 0 && /charger/i.test(r.description || "")) ? h("p", { class: "qi-neutral" }, "No run changed. In this model an aircraft occupies a landing pad while it charges, so when pads are the limit, extra chargers sit idle. Try changing landing pads too.") : "",
        h("details", {}, h("summary", { class: "qi-sm" }, `Conditions: ${better.length} better, ${worse.length} worse, ${r.conditions.length - better.length - worse.length} unchanged`),
          h("table", {}, h("thead", {}, h("tr", {}, ...["Condition", "Yours", "With change", "Worst delay (min)"].map(t => h("th", { scope: "col" }, t)))),
            h("tbody", {}, ...r.conditions.map(c => h("tr", {}, h("td", {}, c.label), h("td", { class: "dc-m" }, `${c.yours[0]}/${c.yours[1]}`), h("td", { class: "dc-m" }, `${c.change[0]}/${c.change[1]}`), h("td", { class: "dc-m" }, `${n(c.worst_delay_yours)} → ${n(c.worst_delay_change)}`)))))),
        h("p", { class: "qi-note" }, r.note + " " + r.basis + "."));
    }
    render();
    box.append(h("h3", {}, "Try a change (operational what-if)"), h("div", { class: "wf" }, h("label", {}, "Change", kind), h("label", {}, "To", val, pol), go), out);
    return box;
  };
})();

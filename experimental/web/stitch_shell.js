/* Approved Stitch shell (sidebar, header pills, companion) and the Decision Insights page. The sidebar DRIVES the existing six-stage journey buttons and mirrors
   their state (no second navigation logic). Every figure on the Insights page comes from the latest investigation (AeroInvest.res: simulation, held-out validation,
   decision_bridge); anything not available is shown as unavailable, never invented. */
(function () {
  if (typeof document === "undefined" || typeof h !== "function") return;
  const STAGES = [["explore", "Explore", "Spatial map & mobility"], ["design", "Design", "Vertiport design"], ["investigate", "Investigate", "Simulation"], ["improve", "Improve", "Alternatives"], ["understand", "Understand", "Decision insights"], ["coordinate", "Coordinate", "Proving trials & stakeholders"]];
  const jv = k => document.querySelector(`#ux-journey .jv[data-verb="${k}"]`);
  const side = h("aside", { id: "st-side", "aria-label": "AeroCivic navigation" });
  const nav = h("div", { class: "st-nav", role: "navigation", "aria-label": "Planning stages" }), items = {};
  for (const [k, t, s] of STAGES) { items[k] = h("button", { "data-stage": k, onclick: () => { const b = jv(k); if (b && !b.disabled) b.click(); } }, h("span", { class: "n" }, String(STAGES.findIndex(x => x[0] === k) + 1).padStart(2, "0")), h("span", {}, t, h("span", { class: "s" }, s))); nav.append(items[k]); }
  const comp = h("button", { class: "st-comp", onclick: () => { const a = document.querySelector("#ux-journey .ja"); if (a) a.click(); } }, h("span", {}, h("i", { class: "st-dot off" }), "Companion"), h("span", { class: "st-note", id: "st-comp-mode" }, "checking…"));
  side.append(h("button", { class: "st-brand", "aria-label": "AeroCivic home", onclick: () => window.AeroShell && window.AeroShell.go("welcome") }, h("span", { class: "st-word" }, "AeroCivic"), h("span", { class: "st-chip" }, "Decision Intelligence")), nav, comp);
  document.body.prepend(side);
  function sync() {   /* mirror the journey bar: current stage and which stages are available */
    for (const [k] of STAGES) { const b = jv(k), it = items[k]; if (!b) { it.disabled = true; continue; } it.disabled = b.disabled; it.setAttribute("aria-current", b.getAttribute("aria-current") === "step" ? "step" : "false"); }
    const st = window.AeroShell && window.AeroShell.stage && window.AeroShell.stage(); if (st === "welcome") for (const [k] of STAGES) items[k].setAttribute("aria-current", "false");
    const pill = document.getElementById("st-place"); if (pill && typeof S !== "undefined") pill.lastChild.textContent = S.sel && S.sel.lat != null ? (S.sel.jurisdiction && S.sel.jurisdiction !== "Unresolved" ? S.sel.jurisdiction : `${S.sel.lat.toFixed(3)}, ${S.sel.lon.toFixed(3)}`) : "No place chosen";
  }
  const wait = setInterval(() => { const j = document.getElementById("ux-journey"), hd = document.getElementById("ux-head"); if (!j || !hd) return; clearInterval(wait);
    new MutationObserver(sync).observe(j, { subtree: true, attributes: true, attributeFilter: ["aria-current", "disabled", "class"] }); new MutationObserver(sync).observe(document.body, { attributes: true, attributeFilter: ["data-stage"] });
    const stat = h("span", { class: "st-pill", id: "st-status" }, h("i", { class: "st-dot" }), "Checking server…");
    hd.append(h("span", { class: "st-pill", id: "st-place" }, "⌖ ", "No place chosen"), stat); sync(); setInterval(sync, 1500);
    fetch("/api/lab/status").then(r => r.json()).then(s => {
      const old = s.api && s.api.code_changed_since_start, live = !/none|offline/i.test(String(s.model_calls || "")); window.AeroLive = { on: live, status: s.live || null, docs: s.jurisdictions_with_documents || [] };
      stat.className = "st-pill" + (old ? " warn" : ""); stat.lastChild.textContent = old ? "Server older than this page" : (live ? "Server ready · live AI on" : "Server ready · offline engine");
      document.getElementById("st-comp-mode").textContent = live ? "live AI" : "offline engine"; comp.querySelector(".st-dot").classList.toggle("off", !live);
    }).catch(() => { stat.className = "st-pill warn"; stat.lastChild.textContent = "Server unreachable"; });
  }, 200);

  /* ---------------- Decision Insights (Understand) ---------------- */
  const I = () => window.AeroInvest || {};
  const n = (x, d = 1) => x == null ? "—" : (Math.round(x * 10 ** d) / 10 ** d).toLocaleString();
  const pct = x => x == null ? "—" : Math.round(x * 100) + "%";
  const W = window.AeroInsights = {};
  function chart(rob, choice, stx) {
    const rows = (rob && rob.rows) || [], base = rows.find(r => r.id === "baseline"), ch = rows.find(r => r.id === choice); if (!base) return null;
    const cols = rob.stressors || [], NS = "http://www.w3.org/2000/svg", w = 420, hgt = 210, L = 8, B = 46, bw = (w - L * 2) / Math.max(1, cols.length);
    const svg = document.createElementNS(NS, "svg"); svg.setAttribute("viewBox", `0 0 ${w} ${hgt}`); svg.setAttribute("class", "st-chart"); svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", "Share of runs meeting the rule under each tougher test: your design" + (ch ? " and the chosen option" : "") + ". Values in the table on the Improve stage.");
    const r = (x, y, ww, hh, f) => { const e = document.createElementNS(NS, "rect"); e.setAttribute("x", x); e.setAttribute("y", y); e.setAttribute("width", ww); e.setAttribute("height", Math.max(0, hh)); e.setAttribute("rx", 3); e.setAttribute("fill", f); svg.append(e); };
    const tx = (x, y, s, f, a) => { const e = document.createElementNS(NS, "text"); e.setAttribute("x", x); e.setAttribute("y", y); e.setAttribute("font-size", 9.5); e.setAttribute("fill", f || "#77767b"); e.setAttribute("text-anchor", a || "middle"); e.setAttribute("font-family", "Plus Jakarta Sans, system-ui, sans-serif"); e.textContent = s; svg.append(e); };
    const top = 10, H = hgt - B - top; for (const g of [0, .5, 1]) { const y = top + H * (1 - g); const l = document.createElementNS(NS, "line"); l.setAttribute("x1", L); l.setAttribute("x2", w - L); l.setAttribute("y1", y); l.setAttribute("y2", y); l.setAttribute("stroke", "#e9e8e5"); svg.append(l); }
    cols.forEach((c, i) => { const x0 = L + i * bw + bw * .18, bb = bw * .3, fb = base.stressors[c] ? base.stressors[c][0] / base.stressors[c][1] : 0; r(x0, top + H * (1 - fb) - (fb ? 0 : 2), bb, Math.max(H * fb, 2), "#c8c5cb"); if (base.stressors[c]) tx(x0 + bb / 2, top + H * (1 - fb) - 5, base.stressors[c][0] + "/" + base.stressors[c][1], "#47464b");
      if (ch && ch.stressors[c]) { const fc = ch.stressors[c][0] / ch.stressors[c][1]; r(x0 + bb + 3, top + H * (1 - fc) - (fc ? 0 : 2), bb, Math.max(H * fc, 2), "#0051d5"); tx(x0 + bb * 1.5 + 3, top + H * (1 - fc) - 5, ch.stressors[c][0] + "/" + ch.stressors[c][1], "#0051d5"); } else if (ch) tx(x0 + bb * 1.5 + 3, top + H - 5, "n/e", "#77767b");
      const SH = { soc50: ["Storage", "half full"], eff90: ["Discharge", "eff. 90%"], reserve20: ["20% storage", "reserve"], lost3_more: ["3 more", "chargers out"], surge: ["Arrivals", "40% closer"], severe_grid: ["Grid", "lost"] }[c] || [c, ""];
      tx(L + i * bw + bw / 2, hgt - B + 14, SH[0]); tx(L + i * bw + bw / 2, hgt - B + 26, SH[1]); const tt = document.createElementNS(NS, "title"); tt.textContent = stx[c] || c; svg.lastChild.append(tt); });
    return svg;
  }
  W.page = function () {
    const go = k => () => { const b = jv(k); if (b && !b.disabled) b.click(); }, res = I().res, sm = res && res.engineering && res.engineering.stress && res.engineering.stress.summary;
    const place = typeof S !== "undefined" && S.sel && S.sel.jurisdiction && S.sel.jurisdiction !== "Unresolved" ? S.sel.jurisdiction : "This site";
    const pg = h("div", { class: "st-page", "aria-label": "Decision insights" });
    if (!sm) { pg.append(h("div", { class: "st-eyebrow" }, "Decision intelligence · ", h("b", {}, "Executive summary")), h("h1", { class: "st-h1" }, "Decision insights appear after an investigation"),
      h("p", { class: "st-lead" }, "Investigate runs your design through the simulation, checks alternatives on new conditions, and then this page summarises what the evidence supports. Nothing is shown before that."),
      h("div", { style: "margin-top:24px" }, h("button", { class: "st-btn dark", onclick: go("investigate") }, "Go to Investigate →"))); return pg; }
    const dv = sm.decision || {}, m = dv.mvi || {}, op = m.operational, f = dv.fragility || {}, suf = sm.sufficiency || {}, b = sm.baseline || {}, rp = sm.reproducibility || {};
    const stx = Object.fromEntries((sm.stress || []).map(s => [s.name, s.description])), alt = id => id === "baseline" ? "Your design" : ((sm.alternatives || []).find(a => a.id === id) || {}).description || id;
    const pass = (passport => passport && passport.markdown)(res.passport);
    if (I().stale) pg.append(h("div", { class: "st-sec st-unavail", role: "status" }, h("b", {}, "Out of date. "), "Your scenario changed after this investigation. ", h("button", { class: "st-btn", onclick: go("investigate") }, "Investigate again")));
    pg.append(h("div", { class: "st-top" }, h("div", {}, h("div", { class: "st-eyebrow" }, "Decision intelligence · ", h("b", {}, "Executive summary")), h("h1", { class: "st-h1" }, `${place}: what the evidence supports`),
        h("p", { class: "st-lead" }, (suf.detail || sm.direct_answer || "") + " Synthetic simulation of your assumptions; not an approval or a cost estimate.")),
      h("div", { style: "display:flex;gap:10px;flex-wrap:wrap" }, pass ? h("button", { class: "st-btn", onclick: () => { const u = URL.createObjectURL(new Blob([pass], { type: "text/markdown" })), a = h("a", { href: u, download: "aerocivic_evidence_passport.md" }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 800); } }, "↓ Download Evidence Passport") : h("span", { class: "st-note" }, "Passport not available for this result"),
        h("button", { class: "st-btn", onclick: go("improve") }, "Compare alternatives"))));
    const cards = [];
    if (op) cards.push([`${op.held_out[0]}/${op.held_out[1]}`, "Held-out runs met the rule", `Lowest-cost option that did: ${op.description} (${n(op.cost)} ${m.units}).`, "✓ New conditions and new seeds, run once"]);
    else { const bh = sm.baseline_held_out; cards.push([bh ? `${bh.passed}/${bh.runs}` : "—", "Your design on new conditions", "No tested option met the rule in every held-out run.", "Held-out conditions are harsher than the training set"]); }
    cards.push([pct(b.pass_rate), "Your design, tested conditions", `${b.passed} of ${b.runs} simulated runs met the rule.`, `Worst completion delay ${n(b.worst_completion_delay_min, 0)} min`]);
    if (f.status === "ok") cards.push([`${f.tougher_tests_met}/${f.tougher_tests_total}`, "Tougher tests met by the choice", `Fragility: ${f.band.replace(/_/g, " ")}. ${f.nearest_cost_reversal_factor ? `A cost change of ×${f.nearest_cost_reversal_factor} would reverse it.` : "No single cost change reverses it."}`, "Pre-declared tests on training conditions"]);
    else cards.push([String((dv.robustness && dv.robustness.stressors || []).length || "—"), "Tougher tests prepared", f.detail || "Fragility needs a chosen option first.", "Shown on Improve"]);
    pg.append(h("section", { class: "st-sec" }, h("div", { class: "st-sech" }, h("div", { class: "st-hsm" }, "Key findings & validations", h("span", { class: "st-tag" }, `${(rp.total_runs || 0).toLocaleString()} simulated runs`)), h("span", { class: "st-note" }, `Reproducible: scenario ${String(rp.spec_digest || "").slice(0, 10)} · engine ${String(rp.engine_digest || "").slice(0, 10)}`)),
      h("div", { class: "st-cards" }, ...cards.map(([big, t, d, ft]) => h("div", { class: "st-card" }, h("div", { class: "st-big" }, big), h("div", { class: "st-ct" }, t), h("div", { class: "st-cb" }, d), h("div", { class: "st-foot" }, ft))))));
    const pc = (sm.policy_comparison || {}).rows || [], bp = pc.find(r => r.is_baseline), best = pc.filter(r => !r.is_baseline).sort((x, y) => y.passed - x.passed)[0];
    const rob = dv.robustness || {}, chRow = op && (rob.rows || []).find(r => r.id === op.id), weak = chRow ? Object.entries(chRow.stressors).sort((x, y) => x[1][0] / x[1][1] - y[1][0] / y[1][1])[0] : null;
    const steps = [];
    steps.push(["Charging order", best && bp ? (best.passed > bp.passed ? `${best.label} met the rule in ${best.passed}/${best.runs} runs against ${bp.passed} for ${bp.label}, with your equipment (paired: ${best.paired.only_this} runs better, ${best.paired.only_baseline} worse).` : `No other charging order did better than ${bp.label} on your equipment (${bp.passed}/${bp.runs}).`) : "Charging orders were not compared for this result."]);
    steps.push(["Equipment", op ? `${op.description} is the lowest-cost option that met the rule in every held-out run. The strict answer still needs engineering and evidence review.` : "No tested equipment change met the rule in every held-out run; see the alternatives tried on Improve."]);
    steps.push(["Where it is fragile", weak ? `Under “${stx[weak[0]] || weak[0]}” the choice met the rule in ${weak[1][0]} of ${weak[1][1]} runs.` : "Fragility is assessed once an option meets the rule on new conditions."]);
    const c = chart(rob, op && op.id, stx);
    pg.append(h("div", { class: "st-grid2" }, h("section", { class: "st-sec" }, h("div", { class: "st-eyebrow" }, "What the evidence supports"), h("h2", { class: "st-h1", style: "font-size:26px;line-height:34px" }, suf.title || "Summary"),
        h("p", { class: "st-cb" }, suf.next_step || ""), ...steps.map(([t, d], i) => h("div", { class: "st-num" }, h("span", { class: "i" }, String(i + 1).padStart(2, "0")), h("div", {}, h("h4", {}, t), h("div", { class: "st-cb" }, d))))),
      h("div", { style: "display:flex;flex-direction:column;gap:var(--st-gutter)" },
        h("section", { class: "st-sec" }, h("div", { class: "st-hsm" }, "Robustness under tougher tests"), h("p", { class: "st-note" }, "Grey: your design. Blue: " + (op ? op.description : "no chosen option") + ". Share of runs meeting the rule; each bar is labelled with its count. A thin bar means 0 runs met the rule; n/e means not evaluated."), c || h("p", { class: "st-note" }, "Not available for this result.")),
        h("section", { class: "st-sec" }, h("div", { class: "st-hsm" }, "AeroCivic Companion"), h("div", { class: "st-note" }, "Offline engine. Questions are answered from retrieved evidence and calculations, not from a model."),
          h("div", { class: "st-note" }, "Ask about this result"), h("div", { class: "st-prompts" }, ...["Why did the design fail on new conditions?", "Which stakeholders must review the equipment change?", "What would a physical test need to measure?"].map(q => h("button", { onclick: () => { if (window.AeroAsk && window.AeroAsk.prefill) window.AeroAsk.prefill(q); else { const a = document.querySelector("#ux-journey .ja"); if (a) a.click(); } } }, q + " →")))))));
    pg.append(h("section", { class: "st-sec" }, h("div", { class: "st-eyebrow" }, "Physical validation"), h("p", { class: "st-cb" }, "Proposed physical experiments built from the failing conditions are in Coordinate. They are research proposals; no physical validation has been performed."), h("button", { class: "st-btn", onclick: go("coordinate") }, "See proposed experiments →")));
    pg.append(h("section", { class: "st-sec st-mile" }, h("div", {}, h("h2", { class: "st-h1", style: "font-size:22px;line-height:30px;margin:0" }, "Next step"), h("div", { class: "st-cb" }, "Coordinate with the people responsible for the questions this result raises.")),
      h("div", { style: "display:flex;gap:10px;flex-wrap:wrap" }, h("button", { class: "st-btn", onclick: go("improve") }, "Review alternatives"), h("button", { class: "st-btn dark", onclick: go("coordinate") }, "Coordinate →"))));
    return pg;
  };
})();

/* Investigate my design (native, no library). One action: it posts the CURRENT shared scenario (S.sel, S.assume, S.energy) plus the few numbers a simulation needs to POST /api/lab/answer and renders exactly what
   comes back, in a fixed order: direct answer, main limiting resource, why it matters, alternatives and trade-offs, supporting evidence, uncertainty and limitations, recommended actions.
   Nothing is computed or invented in the browser. Progress shows elapsed time while the server works and, afterwards, the stage events the engine actually recorded.
   A scenario change marks the result out of date. Alternatives are applied only after an explicit confirmation that lists every change. */
(function () {
  if (typeof document === "undefined" || typeof S === "undefined" || typeof h !== "function" || typeof post !== "function" || !window.AeroShell) return;
  const I = window.AeroInvest = { res: null, key: null, busy: false, stale: false, t0: 0, tab: "answer", in: { grid_mw: "", arrival_interval_min: "", max_delay_min: "", policy: "fcfs", demand_mix: "uniform", protocol: "v1" }, seq: 0 };
  /* must equal REGISTRY["causal_policies"] (tests/test_adapt.py checks); the last two were added in the product and are not part of the Round 6-7 validation */
  const POLICIES = [["fcfs", "first come, first served"], ["least_laxity", "least slack first"], ["earliest_deadline", "earliest deadline first"], ["adaptive_share", "adaptive power sharing"], ["edf_fractional", "earliest deadline, shared power"], ["just_in_time", "just in time"], ["shortest_remaining", "shortest remaining charge first (added in the product)"], ["hybrid", "deadline-first when urgent, else shortest remaining (added in the product)"]];
  const pct = x => x == null ? "n/a" : Math.round(x * 1000) / 10 + "%";
  const E = () => S.energy || {};
  const inputs = () => ({ assumptions: { pads: S.assume.pads, charging_units: S.assume.charging_units }, energy: { charger_kw: E().charger_kw, kwh_per_charge: E().kwh_per_charge, bess_kw: E().bess_kw || 0, bess_kwh: E().bess_kwh || 0, flights_per_day: E().flights_per_day || 0, operating_hours: E().operating_hours || 0, turnaround_min: E().turnaround_min || 0 },
    stress: Object.fromEntries(Object.entries(I.in).filter(([, v]) => v !== "" && v != null).map(([k, v]) => [k, (k === "policy" || k === "demand_mix" || k === "protocol") ? v : +v])) });
  function clean(o) { for (const k of Object.keys(o)) { if (o[k] === 0 || o[k] === "" || o[k] == null) delete o[k]; } return o; }
  const body = () => { const i = inputs(); clean(i.energy); if (i.energy.bess_kw == null) delete i.energy.bess_kw; return i; };
  I.simInputs = body;   /* Ask AeroCivic reuses the same simulation inputs for baseline-versus-proposed questions */
  const keyNow = () => JSON.stringify([S.sel && S.sel.lat, S.sel && S.sel.lon, inputs()]);
  const answerBody = () => { const b = { question: "Investigate my design: how does it perform under stress and what limits it?", assumptions: Object.assign({}, S.assume), stress: body() };
    if (S.sel && S.sel.lat != null) b.location = { lat: +S.sel.lat, lon: +S.sel.lon }; else if (S.sel && S.sel.jurisdiction) b.jurisdiction = S.sel.jurisdiction;
    if (S.manual && S.manual.jurisdiction && b.location) { b.jurisdiction = S.manual.jurisdiction; b.override = { reason: S.manual.reason || "manual selection" }; }
    const e = {}; for (const k of ["charger_kw", "kwh_per_charge", "bess_kw", "bess_kwh", "flights_per_day", "turnaround_min", "operating_hours"]) if (E()[k] > 0) e[k] = E()[k]; e.chargers = S.assume.charging_units; if (Object.keys(e).length) b.energy = e; return b; };

  const css = h("style", {}, `
.qi-applied{background:#FFF8E5;border:1px solid #EBD79A;border-radius:10px;padding:8px 12px;margin:8px 0;font-size:13px}
.qi-implied{background:#F4F7FB;border:1px solid #d8e0ea;border-radius:10px;padding:8px 12px;margin:8px 0;font-size:13px}.qi-implied .qi-warn{color:#8a5a00;margin-top:3px}.qi-tag{font-size:11px;color:#556275}.qi-help{margin:6px 0;font-size:12.5px}.qi-help ul{margin:6px 0 0 18px;padding:0}
#qi-card{--qi-ink:#17212f;--qi-mute:#556275;--qi-line:#d8e0ea;--qi-accent:#1b5fa6;--qi-soft:#f4f7fb;--qi-warn:#8a5a00;--qi-ok:#17663f;border:1px solid var(--qi-line);border-radius:12px;background:#fff;margin:10px 0 14px;padding:16px 16px 12px;color:var(--qi-ink)}
#qi-card h2{font-size:18px;margin:0 0 2px;font-weight:650}#qi-card h3{font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--qi-mute);margin:18px 0 6px;font-weight:650}
#qi-card .qi-sub{color:var(--qi-mute);margin:0 0 12px}#qi-card .qi-row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin:6px 0}
#qi-card label{display:flex;flex-direction:column;font-size:12px;color:var(--qi-mute);gap:3px}#qi-card input,#qi-card select{font:inherit;padding:6px 8px;border:1px solid #9fb0c4;border-radius:6px;min-width:110px;color:var(--qi-ink);background:#fff}
#qi-card input:focus-visible,#qi-card select:focus-visible,#qi-card button:focus-visible,#qi-card summary:focus-visible{outline:3px solid #134074;outline-offset:2px}
#qi-card .qi-go{background:var(--qi-accent);color:#fff;border:0;border-radius:8px;padding:9px 18px;font:600 14px system-ui;cursor:pointer}#qi-card .qi-go:disabled{opacity:.55;cursor:default}
#qi-card .qi-btn{background:#fff;color:var(--qi-accent);border:1px solid var(--qi-accent);border-radius:7px;padding:5px 11px;font:inherit;font-weight:600;cursor:pointer}
#qi-card .qi-answer{font-size:17px;line-height:1.4;margin:4px 0 8px;font-weight:600}#qi-card .qi-chip{display:inline-block;border:1px solid var(--qi-line);border-radius:10px;padding:1px 8px;font-size:11.5px;color:var(--qi-mute);margin:0 4px 4px 0}
#qi-card .qi-stale{background:#fff7e0;border:1px solid #e3c878;border-radius:8px;padding:7px 10px;margin:8px 0;color:#5a4100}#qi-card .qi-err{background:#fdecec;border:1px solid #e0a2a2;border-radius:8px;padding:7px 10px;margin:8px 0}
#qi-card .qi-note{background:var(--qi-soft);border-radius:8px;padding:8px 10px;margin:8px 0;color:#2c3a4d}#qi-card table{border-collapse:collapse;width:100%;font-size:12.5px;margin:6px 0}#qi-card th,#qi-card td{border-bottom:1px solid var(--qi-line);padding:6px 6px;text-align:left;vertical-align:top;border-left:0;border-right:0;border-top:0}
#qi-card th{background:none;color:var(--qi-mute);font-weight:600}#qi-card details{margin:8px 0}#qi-card summary{cursor:pointer;color:var(--qi-accent);font-weight:600}#qi-card.qi-old .qi-result{opacity:.55}
#qi-card .qi-bar{display:grid;grid-template-columns:150px 1fr 54px;gap:8px;align-items:center;margin:4px 0;font-size:12.5px}#qi-card .qi-track{background:#e9eef5;border-radius:5px;height:14px;position:relative;overflow:hidden}#qi-card .qi-fill{background:var(--qi-accent);height:100%}#qi-card .qi-fill.base{background:#8e9bb0}
#qi-card .qi-cells{display:grid;grid-template-columns:repeat(auto-fill,minmax(26px,1fr));gap:3px;margin:6px 0}#qi-card .qi-cell{height:22px;border-radius:4px;border:1px solid #c3cedc;font-size:10px;display:flex;align-items:center;justify-content:center}
#qi-card .qi-tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:10px 0 10px}#qi-card .qi-tile{border:1px solid var(--qi-line);border-radius:10px;padding:10px 12px;background:#fff;border-left-width:5px}
#qi-card .qi-tile.ok{border-left-color:#17663f}#qi-card .qi-tile.mid{border-left-color:#b27a00}#qi-card .qi-tile.bad{border-left-color:#a33a3a}#qi-card .qi-k{font-size:12px;color:var(--qi-mute)}#qi-card .qi-v{font-size:26px;font-weight:700;line-height:1.15}#qi-card .qi-s{font-size:12px;color:var(--qi-mute)}
#qi-card h3.qi-verdict{font-size:20px;letter-spacing:0;text-transform:none;color:var(--qi-ink);margin:6px 0 4px}#qi-card .qi-limit{border-left:4px solid #b27a00}#qi-card .qi-steps{padding-left:20px;margin:4px 0}#qi-card .qi-steps li{margin:6px 0}
#qi-card .qi-neutral{background:var(--qi-soft);border-radius:8px;padding:9px 11px;margin:6px 0}#qi-card .qi-chip.ok{border-color:#17663f;color:#17663f}#qi-card .qi-failed{margin:10px 0}#qi-card .qi-failed summary{color:var(--qi-mute)}#qi-card .qi-sr{position:absolute;left:-9999px}
#qi-card .qi-tabs{display:flex;gap:4px;border-bottom:1px solid var(--qi-line);margin:6px 0 10px}#qi-card .qi-tab{background:none;border:0;border-bottom:3px solid transparent;padding:9px 14px;font:600 14px system-ui;color:var(--qi-mute);cursor:pointer}#qi-card .qi-tab[aria-selected=true]{color:var(--qi-ink);border-bottom-color:var(--qi-accent)}#qi-card .qi-tab:focus-visible{outline:3px solid #134074;outline-offset:-3px}
#qi-card .qi-pill{display:inline-block;border-radius:999px;padding:2px 10px;font-size:12px;font-weight:650;border:1px solid}#qi-card .qi-pill.ok{background:#e7f6ee;color:#0b5a37;border-color:#8fd1ae}#qi-card .qi-pill.mid{background:#fff4dc;color:#7a4b00;border-color:#e3c878}#qi-card .qi-pill.bad{background:#fdecec;color:#8c1d1d;border-color:#e0a2a2}#qi-card .qi-pill.neutral{background:#f1f3f7;color:#334155;border-color:#cbd5e1}
#qi-card .qi-scroll{overflow-x:auto}#qi-card .qi-trade td,#qi-card .qi-trade th{white-space:nowrap}#qi-card .qi-trade td:first-child{white-space:normal;min-width:150px}#qi-card .qi-alt.no_improvement td:not(:last-child){color:#5b6678}#qi-card .qi-me td{background:#f4f7fb}#qi-card .qi-sm{font-size:11.5px;color:var(--qi-mute)}
#qi-card .qi-cond{border:1px solid var(--qi-line);border-radius:9px;margin:6px 0;padding:0}#qi-card .qi-cond summary{display:flex;gap:10px;align-items:center;padding:9px 11px;list-style:none;color:var(--qi-ink);font-weight:500}#qi-card .qi-cond summary::-webkit-details-marker{display:none}#qi-card .qi-cl{flex:1}#qi-card .qi-cn{font-variant-numeric:tabular-nums;color:var(--qi-mute);font-weight:600}#qi-card .qi-cd{padding:0 11px 10px;color:#2c3a4d}#qi-card .qi-cond.failed{border-left:4px solid #a33a3a}#qi-card .qi-cond.partly{border-left:4px solid #b27a00}#qi-card .qi-cond.met{border-left:4px solid #17663f}
#qi-card .qi-axes{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin:6px 0}#qi-card .qi-bar2{display:grid;grid-template-columns:44px 1fr 46px;gap:6px;align-items:center;font-size:12.5px;margin:3px 0;font-variant-numeric:tabular-nums}#qi-card .qi-fill.g{background:#17663f}#qi-card .qi-fill.a{background:#b27a00}#qi-card .qi-fill.r{background:#a33a3a}#qi-card .qi-next{display:flex;flex-direction:column;gap:8px;align-items:flex-start}
#qi-dlg .qi-row{display:flex;gap:10px;flex-wrap:wrap;margin-top:12px}#qi-dlg .qi-go{background:#1b5fa6;color:#fff;border:0;border-radius:8px;padding:9px 16px;font:600 14px system-ui;cursor:pointer}#qi-dlg .qi-btn{background:#fff;color:#1b5fa6;border:1px solid #1b5fa6;border-radius:8px;padding:8px 16px;font:600 14px system-ui;cursor:pointer}#qi-dlg button:focus-visible{outline:3px solid #134074;outline-offset:2px}#qi-dlg .qi-note{background:#f4f7fb;border-radius:8px;padding:8px 10px;color:#2c3a4d;font-size:13px}#qi-dlg{border:1px solid var(--qi-line,#d8e0ea);border-radius:12px;padding:18px;max-width:520px;color:#17212f}#qi-dlg::backdrop{background:rgba(10,20,35,.45)}#qi-dlg ul{padding-left:18px}
@media(prefers-reduced-motion:no-preference){#qi-card .qi-fill{transition:width .3s}}`);
  const card = h("section", { id: "qi-card", "aria-labelledby": "qi-h" });
  const dlg = h("dialog", { id: "qi-dlg", "aria-labelledby": "qi-dh" });

  function field(label, key, attrs) { const inp = h("input", Object.assign({ type: "number", "aria-label": label, value: I.in[key], oninput: () => { I.in[key] = inp.value; mark(); updateReady(); } }, attrs || {})); return h("label", {}, label, inp); }
  function sharedField(label, get, set, attrs) { const inp = h("input", Object.assign({ type: "number", "aria-label": label, value: get() || "", oninput: () => { set(inp.value === "" ? 0 : +inp.value); mark(); updateReady(); } }, attrs || {})); return h("label", {}, label, inp); }
  const setE = (k) => v => { S.energy = S.energy || {}; S.energy[k] = v; if (k === "bess_kw" || k === "bess_kwh") S.energy.bess = (S.energy.bess_kw > 0 && S.energy.bess_kwh > 0); };

  function bars(res) {
    const b = (res.summary.bottlenecks || []).filter(x => x.resource !== "everything at once"), base = res.summary.baseline.pass_rate; if (!b.length) return null;
    const rows = [h("div", { class: "qi-bar" }, h("span", {}, "As designed"), h("div", { class: "qi-track", role: "img", "aria-label": `As designed: ${pct(base)}` }, h("div", { class: "qi-fill base", style: `width:${base * 100}%` })), h("span", {}, pct(base)))];
    for (const x of b) rows.push(h("div", { class: "qi-bar" }, h("span", {}, "More " + x.resource), h("div", { class: "qi-track", role: "img", "aria-label": `Relieving only ${x.resource}: ${pct(x.pass_rate_if_relaxed)}` }, h("div", { class: "qi-fill", style: `width:${x.pass_rate_if_relaxed * 100}%` })), h("span", {}, pct(x.pass_rate_if_relaxed))));
    const ev = (res.summary.bottlenecks || []).find(x => x.resource === "everything at once"); if (ev) rows.push(h("div", { class: "qi-bar" }, h("span", {}, "Everything relieved"), h("div", { class: "qi-track", role: "img", "aria-label": `Everything relieved: ${pct(ev.pass_rate_if_relaxed)}` }, h("div", { class: "qi-fill", style: `width:${ev.pass_rate_if_relaxed * 100}%` })), h("span", {}, pct(ev.pass_rate_if_relaxed))));
    return h("div", { role: "group", "aria-label": "Share of simulated runs meeting the rule if one resource is relieved" }, ...rows, h("div", { class: "qi-note" }, "Share of simulated runs that meet the rule. Relieving one resource moves the limit to another; the last bar relieves them all."));
  }
  function cells(res) {
    const c = res.summary.conditions || []; if (!c.length) return null;
    const g = h("div", { class: "qi-cells", role: "list", "aria-label": "Pass rate for each tested condition" });
    c.forEach((x, i) => { const v = x.pass_rate, bg = `rgba(27,95,166,${0.08 + 0.8 * v})`; g.append(h("div", { class: "qi-cell", role: "listitem", title: `${x.condition}: ${x.passed}/${x.runs}`, "aria-label": `Condition ${i + 1}: ${x.passed} of ${x.runs} runs met the rule`, style: `background:${bg};color:${v > .55 ? "#fff" : "#17212f"}` }, String(x.passed))); });
    return g;
  }
  const sp = (o, part) => o && o[part] ? `${o[part][0]}/${o[part][1]}` : "not tested";
  const wd = (o) => { const v = ["normal", "disrupted"].map(k => o && o[k] ? o[k][2] : null).filter(x => x != null); return v.length ? Math.round(Math.max(...v)) + " min" : "n/a"; };
  const OUT = { meets_rule: ["Confirmed better", "ok", "Met the rule in every run on new conditions"], improved: ["Confirmed better", "ok", "Better on new conditions, not every run met the rule"], not_verified: ["Unconfirmed", "mid", "Looked better in the first test; not checked on new conditions"], no_improvement: ["Did not help", "bad", "No better than your design"] };


  /* Decision delta / limit migration: the ORIGINAL investigation against the one re-run after you applied a change. Only measured results are compared; nothing is projected. */
  function migration() {
    const sumOf = x => x && x.engineering && x.engineering.stress && x.engineering.stress.summary, A0 = sumOf(I.origRes), A1 = sumOf(I.res); if (!I.orig || !A0 || !A1 || I.res === I.origRes || I.key !== keyNow()) return null;
    const pr = x => (x.baseline && x.baseline.pass_rate != null ? x.baseline.pass_rate : null), lim = (x, part) => (x.limiting_resource && x.limiting_resource[part] ? x.limiting_resource[part].resource : (pr(x) === 1 ? "none (met the rule)" : "not identified"));
    const rows = [["Share of runs that met the rule", pct(pr(A0)), pct(pr(A1))], ["What limits a normal day", lim(A0, "normal_day"), lim(A1, "normal_day")], ["What limits an outage", lim(A0, "outage"), lim(A1, "outage")]];
    const m0 = new Map((A0.conditions || []).map(c => [c.condition, c])), imp = [], wor = [], same = []; let only = 0;
    for (const c of A1.conditions || []) { const o = m0.get(c.condition); if (!o) { only++; continue; } (c.pass_rate > o.pass_rate + 1e-9 ? imp : c.pass_rate < o.pass_rate - 1e-9 ? wor : same).push(c); }
    const label = new Map(((A1.breaking_points || {}).rows || []).map(r => [r.condition, r.label]));
    const now = { pads: S.assume.pads, charging_units: S.assume.charging_units, bess_kwh: E().bess_kwh || 0, bess_kw: E().bess_kw || 0 }, ch = [];
    if (now.pads !== I.orig.pads) ch.push(["Landing pads " + I.orig.pads + " → " + now.pads, "Does the site area, airspace use or local site-plan rule change with a different number of pads?"]);
    if (now.charging_units !== I.orig.charging_units) ch.push(["Chargers " + I.orig.charging_units + " → " + now.charging_units, "Does the serving utility's available capacity and interconnection process still support the larger simultaneous load?"]);
    if (now.bess_kwh !== I.orig.bess_kwh || now.bess_kw !== I.orig.bess_kw) ch.push(["Storage " + I.orig.bess_kw + " kW / " + I.orig.bess_kwh + " kWh → " + now.bess_kw + " kW / " + now.bess_kwh + " kWh", "Which electrical-safety and fire reviews apply to the storage you now assume, and who performs them?"]);
    return h("div", { class: "qi-delta" }, h("h3", {}, "What changed since your original design"),
      h("table", { class: "qi-trade" }, h("caption", { class: "qi-sr" }, "Original design against the design with your applied change"), h("thead", {}, h("tr", {}, ...["Measure", "Original", "Now"].map(t => h("th", { scope: "col" }, t)))), h("tbody", {}, ...rows.map(r => h("tr", {}, ...r.map(c => h("td", {}, c)))))),
      h("p", { class: "qi-answer" }, `Tested conditions: ${imp.length} improved, ${wor.length} got worse, ${same.length} unchanged${only ? `, ${only} not comparable (not tested for the original)` : ""}.`),
      wor.length ? h("details", { open: true }, h("summary", {}, `Conditions that got worse (${wor.length})`), h("ul", {}, ...wor.slice(0, 8).map(c => h("li", {}, (label.get(c.condition) || c.condition) + `: ${c.passed}/${c.runs} now`)))) : "",
      h("p", { class: "qi-note" }, "A resource that stops limiting can expose the next one: compare the two limit rows. This compares two simulation runs of your own assumptions; it does not show real-world performance, cost or approval."),
      ch.length ? h("div", {}, h("strong", {}, "Questions to revisit with the people responsible"), h("ul", {}, ...ch.map(c => h("li", {}, h("b", {}, c[0] + ": "), c[1]))), h("p", { class: "qi-sm" }, "These are questions, not findings. "), h("button", { class: "qi-btn", onclick: () => window.AeroShell && window.AeroShell.go("understand") }, "Open Understand: who is affected")) : "");
  }
  /* Interactive trade-off chart: every point is a configuration the engine actually evaluated. Nothing is interpolated. */
  function paretoChart(res) {
    const sm = res.summary, alts = sm.alternatives || []; if (!alts.length) return null;
    const NS = "http://www.w3.org/2000/svg", mk = (t, a) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); return e; };
    const st = { y: "pass", sel: null };
    const bho = sm.baseline_held_out, bb = sm.baseline || {};
    const yv = { pass: a => (a.held_out ? a.held_out.pass_rate : a.retest_pass_rate), delay: a => (a.held_out ? a.held_out.worst_delay_min : a.retest_worst_delay_min) };
    const base = { pass: bho ? bho.passed / bho.runs : bb.pass_rate, delay: bb.worst_completion_delay_min };
    const KIND = a => a.outcome === "meets_rule" ? "valid" : a.outcome === "improved" ? "better" : a.outcome === "not_verified" ? "unconf" : "none";
    const LAB = { valid: "Met the rule on new conditions", better: "Better on new conditions", unconf: "Unconfirmed (not checked on new conditions)", none: "Did not help" };
    const box = h("div", { class: "qi-pareto" }), detail = h("div", { class: "qi-pdetail", role: "status", "aria-live": "polite" }, "Select a point to see what changed and how it was checked.");
    const sel = h("select", { "aria-label": "Measure on the vertical axis", onchange: e => { st.y = e.target.value; draw(); } }, h("option", { value: "pass" }, "Share of runs that met the rule"), h("option", { value: "delay" }, "Worst completion delay (min)"));
    const svgBox = h("div", {});
    function draw() {
      svgBox.replaceChildren(); const W = 640, H = 300, L = 54, R = 16, T = 14, B = 44, f = st.y === "pass";
      const pts = alts.map(a => ({ a, x: a.hypothetical_capital_delta, y: yv[st.y](a), k: KIND(a) })).filter(p => p.y != null); const all = pts.map(p => p.y).concat([base[st.y]]).filter(v => v != null);
      const xs = pts.map(p => p.x).concat([0]), x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1e-9), y0 = f ? 0 : 0, y1 = f ? 1 : Math.max(...all, 1) * 1.08;
      const X = v => L + (W - L - R) * (v - x0) / ((x1 - x0) || 1), Y = v => T + (H - T - B) * (1 - (v - y0) / ((y1 - y0) || 1));
      const svg = mk("svg", { viewBox: `0 0 ${W} ${H}`, role: "group", "aria-label": "Chart of tested alternatives: hypothetical capital against " + (f ? "share of runs that met the rule" : "worst completion delay") }); svgBox.append(svg);
      for (let i = 0; i <= 4; i++) { const v = y0 + (y1 - y0) * i / 4, yy = Y(v); svg.append(mk("line", { x1: L, x2: W - R, y1: yy, y2: yy, stroke: "#e4eaf1" })); const t = mk("text", { x: L - 6, y: yy + 4, "text-anchor": "end", "font-size": 11, fill: "#556275" }); t.textContent = f ? Math.round(v * 100) + "%" : Math.round(v); svg.append(t); }
      for (let i = 0; i <= 4; i++) { const v = x0 + (x1 - x0) * i / 4, t = mk("text", { x: X(v), y: H - B + 16, "text-anchor": "middle", "font-size": 11, fill: "#556275" }); t.textContent = (Math.round(v * 100) / 100).toString(); svg.append(t); }
      const xl = mk("text", { x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle", "font-size": 12, fill: "#17212f" }); xl.textContent = "Hypothetical capital change (not currency; 0 = your design)"; svg.append(xl);
      const yl = mk("text", { x: 12, y: (T + H - B) / 2, "text-anchor": "middle", "font-size": 12, fill: "#17212f", transform: `rotate(-90 12 ${(T + H - B) / 2})` }); yl.textContent = f ? "Runs that met the rule" : "Worst delay (min, lower is better)"; svg.append(yl);
      // frontier among the plotted points (not dominated, and not the unhelpful ones): joined by a line
      const front = pts.filter(p => !p.a.dominated && p.k !== "none").sort((p, q) => p.x - q.x); if (front.length > 1) svg.append(mk("polyline", { points: front.map(p => X(p.x) + "," + Y(p.y)).join(" "), fill: "none", stroke: "#1b5fa6", "stroke-width": 1.4, "stroke-dasharray": "5 4", opacity: .6 }));
      const fillOf = { valid: "#1b5fa6", better: "#5b93c9", unconf: "#fff", none: "#fff" }, strokeOf = { valid: "#134074", better: "#134074", unconf: "#b7791f", none: "#7a8797" };
      const bx = X(0), by = Y(base[st.y] == null ? y0 : base[st.y]); const bd = mk("path", { d: `M${bx} ${by - 8}L${bx + 8} ${by}L${bx} ${by + 8}L${bx - 8} ${by}Z`, fill: "#17212f" }); const bt = mk("title", {}); bt.textContent = "Your design as configured"; bd.append(bt); svg.append(bd);
      pts.forEach(p => { const cx = X(p.x), cy = Y(p.y), on = st.sel === p.a.id;
        const g = mk("g", { tabindex: 0, role: "button", "aria-label": `${p.a.description}: ${LAB[p.k]}${p.a.dominated ? ", another option does at least as well for less" : ""}`, style: "cursor:pointer;outline-offset:3px", opacity: p.a.dominated ? .55 : 1 });
        const r0 = on ? 9 : 7, kd = p.a.kind, sty = { fill: fillOf[p.k], stroke: strokeOf[p.k], "stroke-width": p.k === "unconf" ? 2 : 1.5, "stroke-dasharray": p.k === "unconf" ? "3 2" : "none" };
        const shp = p.k === "none" ? null : kd === "policy" ? mk("rect", Object.assign({ x: cx - r0, y: cy - r0, width: 2 * r0, height: 2 * r0 }, sty)) : kd === "joint" ? mk("path", Object.assign({ d: `M${cx} ${cy - r0 - 2}L${cx + r0 + 1} ${cy + r0}L${cx - r0 - 1} ${cy + r0}Z` }, sty)) : null;
        const sh = shp ? shp : p.k === "none" ? mk("path", { d: `M${cx - 5} ${cy - 5}L${cx + 5} ${cy + 5}M${cx + 5} ${cy - 5}L${cx - 5} ${cy + 5}`, stroke: strokeOf.none, "stroke-width": 2, fill: "none" }) : mk("circle", { cx, cy, r: on ? 9 : 7, fill: fillOf[p.k], stroke: strokeOf[p.k], "stroke-width": p.k === "unconf" ? 2 : 1.5, "stroke-dasharray": p.k === "unconf" ? "3 2" : "" });
        const hit = mk("circle", { cx, cy, r: 13, fill: "transparent" }); const tt = mk("title", {}); tt.textContent = p.a.description; g.append(hit, sh, tt);
        if (on) g.append(mk("circle", { cx, cy, r: 12, fill: "none", stroke: "#a33a3a", "stroke-width": 2 }));
        const pick = () => { st.sel = p.a.id; draw(); show(p); }; g.addEventListener("click", pick); g.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } }); svg.append(g); });
    }
    function show(p) {
      const a = p.a, ho = a.held_out, rows = tbl => [...tbl.querySelectorAll("tr.qi-alt")];
      detail.replaceChildren(h("strong", {}, a.description), h("div", {}, h("span", { class: "qi-pill " + ({ valid: "ok", better: "ok", unconf: "mid", none: "bad" }[p.k]) }, LAB[p.k]), p.k === "none" ? "" : a.dominated ? " · dominated: another option does at least as well for less" : " · not dominated by another tested option"),
        h("div", { class: "qi-sm" }, `First test: ${Math.round(a.retest_pass_rate * 100)}% of runs met the rule; worst delay ${Math.round(a.retest_worst_delay_min)} min. ` + (ho ? `New conditions: ${ho.passed}/${ho.runs} runs met the rule; worst delay ${Math.round(ho.worst_delay_min)} min.` : "Not checked on new conditions.") + ` Hypothetical capital change ${a.hypothetical_capital_delta >= 0 ? "+" : ""}${a.hypothetical_capital_delta}.`),
        a.origin ? h("div", { class: "qi-sm" }, a.origin.source + ". Status: " + a.origin.status + ".") : "", (p.k === "valid" || p.k === "better") ? h("button", { class: "qi-btn", onclick: e => confirmApply(a, e.target) }, "Review change") : "");
      const trs = document.querySelectorAll(".qi-trade tr.qi-alt"); trs.forEach(tr => tr.classList.toggle("qi-sel", tr.textContent.startsWith(a.description)));
    }
    box.append(h("div", { class: "pb-row", style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" }, h("label", { class: "qi-sm" }, "Vertical axis ", sel)), svgBox,
      h("div", { class: "qi-sm qi-pleg" }, "◆ your design · shape: ● equipment change, ■ charging order only, ▲ charging order plus equipment · ● blue: met the rule on new conditions · ● light blue: better on new conditions · ○ dashed: unconfirmed · ✕ did not help · faded: another option does at least as well for less · dashed line joins the options no other option beats."), detail,
      h("p", { class: "qi-note" }, "Each point is a configuration the engine tested; the line only joins tested points. Capital is a hypothetical cost model, not money. Showing a point is not a recommendation: only a person can apply a change."));
    draw(); return box;
  }
  /* Is a tested charging-order change enough, is equipment needed, or is the evidence not there? Computed on the server from held-out results only. */
  function suffCard(sm) {
    const s = sm.sufficiency; if (!s) return "";
    const tone = { baseline_meets: "ok", policy_meets: "ok", equipment_or_joint_meets: "mid", policy_improves_not_enough: "mid", none_tested_meets: "bad", not_enough_evidence: "mid" }[s.code] || "mid";
    return h("div", { class: "qi-suff", role: "region", "aria-label": "Sufficiency of what was tested", "data-code": s.code }, h("div", { class: "qi-k" }, "Is a charging-order change enough?"),
      h("p", { class: "qi-answer" }, h("span", { class: "qi-pill " + tone }, s.title)), h("p", {}, s.detail), h("p", { class: "qi-sm" }, h("b", {}, "Next: "), s.next_step), h("p", { class: "qi-sm" }, "Scope: " + s.scope + "."));
  }
  function policyTable(sm) {
    const pc = sm.policy_comparison; if (!pc || !pc.rows || !pc.rows.length) return "";
    const rows = pc.rows.slice().sort((a, b) => (b.is_baseline - a.is_baseline) || (b.passed - a.passed) || (a.worst_completion_delay_min - b.worst_completion_delay_min));
    return h("details", { class: "qi-pol", open: true }, h("summary", {}, h("strong", {}, `Charging order on your equipment (${pc.conditions} conditions × ${pc.seeds} seeds each)`)),
      h("div", { class: "qi-scroll" }, h("table", { class: "qi-trade qi-poltab" }, h("caption", { class: "qi-sr" }, "Every charging order run on your equipment with the same conditions and seeds"),
        h("thead", {}, h("tr", {}, ...["Charging order", "Runs that met the rule", "Only this met it", "Only yours met it", "Worst delay (min)", "Late aircraft per run", "Unfinished (max)"].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, ...rows.map(r => h("tr", { class: r.is_baseline ? "qi-me" : "" }, h("td", {}, r.label + (r.is_baseline ? " (yours)" : ""), r.product_only ? h("div", { class: "qi-sm" }, "added in the product; not part of the research validation") : ""),
          h("td", {}, `${r.passed}/${r.runs}`), h("td", {}, r.is_baseline ? "—" : String(r.paired.only_this)), h("td", {}, r.is_baseline ? "—" : String(r.paired.only_baseline)), h("td", {}, String(Math.round(r.worst_completion_delay_min))),
          h("td", {}, (Math.round(r.late_aircraft_mean * 10) / 10).toString()), h("td", {}, String(r.max_unfinished_aircraft))))))),
      h("p", { class: "qi-note" }, pc.note));
  }
  function protoBanner(sm) { return sm && sm.protocol === "v2" ? h("p", { class: "qi-neutral", role: "note" }, h("b", {}, "Amended acceptance protocol (v2). "), "Finish time is measured beyond the arrival schedule, so lighter demand is not rejected for arriving later. Pass rates here come from changed evaluation criteria, not from better infrastructure, and are not comparable with original (v1) results. Original rules and results are unchanged.") : ""; }
  function tradeoff(res) {
    const sm = res.summary, alts = sm.alternatives || [], base = sm.baseline_split || {};
    const t = h("table", { class: "qi-trade" }, h("caption", { class: "qi-sr" }, "Your design and the alternatives tested, side by side"),
      h("thead", {}, h("tr", {}, ...["Option", "Normal days", "Outages", "Worst delay", "New conditions", "Capital (hyp. units)", "Result", ""].map(x => h("th", { scope: "col" }, x)))));
    const tb = h("tbody"), bho = sm.baseline_held_out;
    tb.append(h("tr", { class: "qi-me" }, h("td", {}, h("strong", {}, "Your design"), h("div", { class: "qi-sm" }, "as configured")), h("td", {}, sp(base.train, "normal")), h("td", {}, sp(base.train, "disrupted")), h("td", {}, wd(base.train)), h("td", {}, bho ? `${bho.passed}/${bho.runs}` : "not tested"), h("td", {}, "0"), h("td", {}, h("span", { class: "qi-pill neutral" }, "Starting point")), h("td", {})));
    const rank = { meets_rule: 0, improved: 1, not_verified: 2, no_improvement: 3 };
    const GROUPS = [["policy", "Policy-only alternatives", "Change the charging order only; no new equipment."], ["equipment", "Equipment-only alternatives", "Change pads, chargers, grid or storage; keep the charging order."], ["joint", "Joint equipment and policy alternatives", "Change both together; tested as a combination, never assumed to help."]];
    const grp = a => { const ks = Object.keys(a.changes || {}), pol = ks.includes("policy"); return pol && ks.length === 1 ? "policy" : pol ? "joint" : "equipment"; };
    const sorted = alts.slice().sort((x, y) => rank[x.outcome] - rank[y.outcome]), seen = new Set();
    for (const a of sorted.map(x => ({ x, g: grp(x) })).sort((p, q) => GROUPS.findIndex(g => g[0] === p.g) - GROUPS.findIndex(g => g[0] === q.g)).map(o => o.x)) {
      const gk = grp(a);
      if (!seen.has(gk)) { seen.add(gk); const G = GROUPS.find(g => g[0] === gk), n = alts.filter(z => grp(z) === gk), ok = n.filter(z => z.outcome === "meets_rule" || z.outcome === "improved").length; tb.append(h("tr", { class: "qi-grp" }, h("th", { scope: "colgroup", colspan: 8 }, G[1], h("span", { class: "qi-sm" }, ` ${G[2]} ${n.length} tested, ${ok} improved.`)))); }
      const o = OUT[a.outcome] || OUT.no_improvement, can = a.outcome === "meets_rule" || a.outcome === "improved", tr = a.split || {};
      tb.append(h("tr", { class: "qi-alt " + a.outcome }, h("td", {}, a.description, a.origin ? h("div", { class: "qi-sm" }, a.origin.source + ". Status: " + a.origin.status + ".") : "", a.dominated && can ? h("div", { class: "qi-sm" }, "another option does at least as well for less") : ""), h("td", {}, sp(tr.train, "normal")), h("td", {}, sp(tr.train, "disrupted")), h("td", {}, wd(tr.train)),
        h("td", {}, a.held_out ? `${a.held_out.passed}/${a.held_out.runs}` : "not tested"), h("td", {}, (a.hypothetical_capital_delta >= 0 ? "+" : "") + a.hypothetical_capital_delta),
        h("td", {}, h("span", { class: "qi-pill " + o[1], title: o[2] }, o[0])), h("td", {}, can ? h("button", { class: "qi-btn", onclick: e => confirmApply(a, e.target) }, "Review change") : "")));
    }
    for (const g of GROUPS) if (!seen.has(g[0])) tb.append(h("tr", { class: "qi-grp" }, h("th", { scope: "colgroup", colspan: 8 }, g[1], h("span", { class: "qi-sm" }, " None generated for this scenario: the search found no change of this kind that its rules allowed. That is not evidence that none would help."))));
    t.append(tb);
    const best = alts.filter(a => (a.outcome === "meets_rule" || a.outcome === "improved") && !a.dominated);
    return h("div", {}, protoBanner(sm), suffCard(sm), window.AeroDecision ? window.AeroDecision.card(sm) : "", best.length ? h("p", { class: "qi-neutral" }, `${best.length} alternative${best.length > 1 ? "s" : ""} improved on your design and ${best.length > 1 ? "are" : "is"} not beaten by another option on capital. Compare them below, then review the change before applying.`)
        : h("p", { class: "qi-neutral" }, alts.length ? "None of the alternatives tried improved on your design. They are listed so you can see what was tried." : "No alternative could be generated within the allowed ranges."),
      paretoChart(res) || "",
      policyTable(sm),
      h("div", { class: "qi-scroll" }, t),
      h("p", { class: "qi-note" }, "Green marks only a better pass rate on new conditions against your rule. Lower or higher electricity demand or capital is never scored as good or bad here. Normal days and outages show runs that met the rule on the conditions used to find the alternatives. New conditions are fresh test conditions and random seeds (outages only), so a normal-day result there is not tested. Capital is in hypothetical units, not prices. Single changes were tried, plus a few combinations of changes that each helped alone; a combination is tested, never assumed to help. Nothing changes until you review and confirm."));
  }
  /* Why it breaks, from the closed-form capacity of each resource (lab/counterfactual.throughput_bounds), and what each kind of alternative would need (P2, bugs e1/e2).
     Necessary conditions only: meeting them does not guarantee the rule is met; the simulation decides that. */
  function capacityCard(s) {
    const c = s && s.capacity; if (!c) return null; const NAME = { pads: "Landing pads", chargers: "Chargers", grid: "Grid capacity" }, f1 = x => (Math.round(x * 10) / 10).toLocaleString("en-US");
    const nd = c.needed_for_demand || {}, lim = c.search_limits || {}, beyond = c.beyond_search || [];
    const rows = Object.entries(c.capacity_per_hour).map(([k, v]) => h("tr", { class: k === c.binding ? "bind" : "" }, h("th", { scope: "row" }, NAME[k] + (k === c.binding ? " (binding)" : "")), h("td", {}, f1(v)), h("td", {}, v >= c.demand_per_hour ? "keeps up" : "below demand")));
    const alt = [];
    if (!c.keeps_up) {
      const eq = []; if (c.capacity_per_hour.pads < c.demand_per_hour) eq.push(`at least ${nd.pads} pads`); if (c.capacity_per_hour.chargers < c.demand_per_hour) eq.push(`at least ${nd.chargers} chargers`); if (c.capacity_per_hour.grid < c.demand_per_hour) eq.push(`at least ${f1(nd.grid_mw)} MW of grid capacity (or storage to cover the shortfall)`);
      alt.push(h("li", {}, h("b", {}, "Equipment only: "), "needs " + eq.join(", ") + "." + (beyond.length ? ` That is beyond what this investigation may test (${beyond.map(k => (k === "grid_mw" ? "grid " : k + " ") + "up to " + lim[k] + (k === "grid_mw" ? " MW" : "")).join(", ")}), which is why no tested option met the rule.` : "")));
      alt.push(h("li", {}, h("b", {}, "Scheduling policy only: "), "cannot fix this. A charging order can only share capacity that exists; here a resource is below the arrival rate on a normal day."));
      alt.push(h("li", {}, h("b", {}, "Demand: "), `the current equipment keeps up with about ${f1(c.capacity_per_hour[c.binding])} arrivals per hour, i.e. one aircraft every ${c.min_interval_with_current_min} min or more (now every ${c.arrival_interval_min} min).`));
      alt.push(h("li", {}, h("b", {}, "Joint: "), "combine more of the binding resource with a deadline-aware charging policy; the policy helps only once every capacity above is at or over the arrival rate."));
    } else alt.push(h("li", {}, "Every resource keeps up with the arrival rate on average, so failures come from bunching, outages or the order of charging. Scheduling policy and storage are the levers to test first."));
    return h("div", { class: "qi-cap" }, h("h3", {}, "Why it breaks: capacity against demand"),
      h("p", { class: "qi-answer" }, c.keeps_up ? "On average every resource can keep up with the arrivals." : `${NAME[c.binding]} limit throughput: ${f1(c.capacity_per_hour[c.binding])} aircraft per hour can be served against ${f1(c.demand_per_hour)} arriving, so queues grow through the day whatever the charging order.`),
      h("table", { class: "qi-captab" }, h("thead", {}, h("tr", {}, h("th", { scope: "col" }, "Resource"), h("th", { scope: "col" }, "Aircraft per hour"), h("th", { scope: "col" }, `vs ${f1(c.demand_per_hour)} arriving`))), h("tbody", {}, ...rows)),
      h("p", { class: "qi-sm" }, `Each aircraft occupies a pad for about ${f1(c.pad_occupancy_min)} min: ${f1(c.charge_min)} min charging plus turnaround. In this simulation an aircraft charges while it occupies a pad, so no more aircraft charge at once than there are pads (off-pad charging positions are not modelled).`),
      h("h4", {}, "What each kind of alternative would need"), h("ul", { class: "qi-sm" }, ...alt), h("p", { class: "qi-note" }, c.basis));
  }
  /* MVI, cost reversal and fragility need at least one option that met the rule; say why they are absent instead of only "unavailable" */
  function whyNoDecision(s) {
    const m = (s.decision || {}).mvi, c = s.capacity; if (!m || (m.strict && m.strict.status === "eligible_tested_candidates")) return null;
    const rej = Object.entries(m.rejected || {}), cap = c && !c.keeps_up && (c.beyond_search || []).length;
    const items = rej.slice(0, 4).map(([id, rs]) => h("li", {}, h("b", {}, (id === "baseline" ? "Your design" : "Option " + id) + ": "), rs.join("; ") + "."));
    if (rej.length > 4) items.push(h("li", {}, `${rej.length - 4} more option(s) rejected for the same kinds of reason.`));
    return h("div", { class: "qi-note qi-limit" }, h("strong", {}, "Why minimum viable infrastructure, cost reversal and fragility are not shown"),
      h("p", {}, (cap ? "No configuration this investigation may test can keep up with the arrivals (see \u201cWhy it breaks\u201d). " : "") + "Every option must meet the frozen rule in every held-out run and pass the engineering and evidence gates; none did. Cost reversal needs two such options and fragility needs one, so there is nothing to rank, reverse or stress. This is a result, not a missing feature; rejected options are kept below."),
      items.length ? h("ul", { class: "qi-sm" }, ...items) : "",
      h("p", { class: "qi-sm" }, "The engineering screen and evidence review need a reviewed design criterion, which is not yet established in this build, so the strict answer stays empty even when the simulation passes."));
  }

  function breaking(res) {
    const bp = res.summary.breaking_points; if (!bp) return h("p", { class: "qi-note" }, "No per-condition results were returned.");
    const failing = bp.rows.filter(r => r.severity !== "met"), show = h("div", { class: "qi-conds" });
    const SEV = { failed: ["Did not meet", "bad"], partly: ["Partly met", "mid"], met: ["Met", "ok"] };
    const row = r => h("details", { class: "qi-cond " + r.severity }, h("summary", {}, h("span", { class: "qi-pill " + SEV[r.severity][1] }, SEV[r.severity][0]), h("span", { class: "qi-cl" }, r.label), h("span", { class: "qi-cn" }, `${r.passed}/${r.runs} runs`)),
      h("div", { class: "qi-cd" }, h("div", {}, `Worst completion delay in the tested runs: ${Math.round(r.worst_delay_min)} min.`), r.limiting && r.kind !== "passes" ? h("div", {}, h("strong", {}, "What limited it: "), r.limiting + (r.proven_infeasible ? " (no schedule can fix this)" : "")) : "", r.mechanism && r.kind !== "passes" ? h("div", { class: "qi-sm" }, r.mechanism) : ""));
    /* consolidate: one summary line per cause (severity + what limited it), conditions listed inside (bug e1: 18 near-identical rows) */
    const groups = new Map(); for (const r of bp.rows) { const k = r.severity + "|" + (r.kind === "passes" ? "" : (r.limiting || "")); if (!groups.has(k)) groups.set(k, []); groups.get(k).push(r); }
    const grp = rs => { const r0 = rs[0], pass = rs.reduce((a, r) => a + r.passed, 0), runs = rs.reduce((a, r) => a + r.runs, 0), d = rs.map(r => r.worst_delay_min).filter(x => x != null), lo = Math.round(Math.min(...d)), hi = Math.round(Math.max(...d));
      return h("details", { class: "qi-cond " + r0.severity }, h("summary", {}, h("span", { class: "qi-pill " + SEV[r0.severity][1] }, SEV[r0.severity][0]), h("span", { class: "qi-cl" }, `${rs.length} condition${rs.length > 1 ? "s" : ""}` + (r0.limiting && r0.kind !== "passes" ? ` · limited by ${r0.limiting}` : "")), h("span", { class: "qi-cn" }, `${pass}/${runs} runs`)),
        h("div", { class: "qi-cd" }, d.length ? h("div", {}, `Worst completion delay: ${lo === hi ? lo : lo + " to " + hi} min.`) : "", r0.mechanism && r0.kind !== "passes" ? h("div", { class: "qi-sm" }, r0.mechanism) : "", h("details", {}, h("summary", { class: "qi-sm" }, "Conditions"), ...rs.map(row)))); };
    const draw = all => { const gs = [...groups.values()]; show.replaceChildren(...(all ? gs : gs.slice(0, 6)).map(grp)); if (!all && gs.length > 6) show.append(h("button", { class: "qi-btn", onclick: () => draw(true) }, `Show all ${gs.length} groups`)); }; draw(false);
    const axes = h("div", { class: "qi-axes", role: "group", "aria-label": "Share of runs that met the rule, grouped by each tested setting" });
    for (const ax of Object.keys(bp.by_axis)) { const a = bp.by_axis[ax]; if (a.values.length < 2) continue;
      axes.append(h("div", { class: "qi-axis" }, h("div", { class: "qi-k" }, a.name), ...a.values.map(v => { const f = v.passed / v.runs; return h("div", { class: "qi-bar2" }, h("span", {}, ax === "grid_remaining" ? Math.round(v.value * 100) + "%" : String(v.value)), h("div", { class: "qi-track", role: "img", "aria-label": `${a.name} ${v.value}: ${v.passed} of ${v.runs} runs met the rule` }, h("div", { class: "qi-fill " + (f === 1 ? "g" : f === 0 ? "r" : "a"), style: `width:${f * 100}%` })), h("span", {}, `${v.passed}/${v.runs}`)); }))); }
    const nx = h("div", { class: "qi-next" }, ...bp.next.map(n => h("button", { class: "qi-btn", onclick: () => window.AeroAsk && window.AeroAsk.prefill && window.AeroAsk.prefill(n.ask) }, n.label, h("span", { class: "qi-sm" }, ` · ${n.count} condition${n.count > 1 ? "s" : ""}`))));
    return h("div", {}, h("p", { class: "qi-answer" }, failing.length ? `${failing.length} of ${bp.tested} tested conditions did not fully meet the rule.` : `Your design met the rule in all ${bp.tested} tested conditions.`),
      capacityCard(res.summary) || "",
      failing.length ? h("p", { class: "qi-note" }, "Where it breaks, worst first, grouped by cause. Open a group to see each condition that was actually simulated.") : "", show,
      h("h3", {}, "Pattern across the tested settings"), axes, h("p", { class: "qi-note" }, bp.note),
      bp.next.length ? h("h3", {}, "What you can investigate next") : "", bp.next.length ? nx : "",
      I.ranPayload && window.AeroDecision ? window.AeroDecision.whatif(I.ranPayload, res.summary) : "");
  }
  function confirmApply(a, opener) {
    const sc = a.scenario_changes, rows = [];
    const cur = { pads: S.assume.pads, charging_units: S.assume.charging_units, bess_kw: E().bess_kw || 0, bess_kwh: E().bess_kwh || 0, grid_mw: I.in.grid_mw, policy: I.in.policy };
    const A = sc.assumptions || {}, En = sc.energy || {}, St = sc.stress || {};
    if (A.pads != null) rows.push(`Landing pads: ${cur.pads} → ${A.pads}`); if (A.charging_units != null) rows.push(`Chargers: ${cur.charging_units} → ${A.charging_units}`);
    if (En.bess_kwh != null) rows.push(`Storage energy: ${cur.bess_kwh} kWh → ${En.bess_kwh} kWh`); if (En.bess_kw != null) rows.push(`Storage power: ${cur.bess_kw} kW → ${En.bess_kw} kW`);
    if (St.grid_mw != null) rows.push(`Assumed grid capacity: ${cur.grid_mw} MW → ${St.grid_mw} MW`); if (St.policy != null) rows.push(`Charging order: ${cur.policy} → ${St.policy}`);
    dlg.replaceChildren(h("h2", { id: "qi-dh", style: "font-size:17px;margin:0 0 6px" }, "Apply this change to your scenario?"), h("p", {}, a.description + "."), h("ul", {}, ...rows.map(r => h("li", {}, r))),
      h("p", { class: "qi-note" }, "This updates your shared scenario: the map layout, energy figures, stakeholder findings and the passport. Earlier results will be marked out of date and nothing is re-run until you ask. Simulation only; not an engineering or approval finding."),
      h("div", { class: "qi-row" }, h("button", { class: "qi-go", onclick: () => { if (!I.orig) I.orig = { pads: S.assume.pads, charging_units: S.assume.charging_units, bess_kw: E().bess_kw || 0, bess_kwh: E().bess_kwh || 0, grid_mw: I.in.grid_mw, policy: I.in.policy }; if (!I.origRes) I.origRes = I.res; I.applied = a.id + ": " + a.description; window.AeroShell.setScenario({ assumptions: A, energy: En }); if (St.grid_mw != null) I.in.grid_mw = St.grid_mw; if (St.policy != null) I.in.policy = St.policy; dlg.close(); mark(); draw(); } }, "Apply to my scenario"), h("button", { class: "qi-btn", onclick: () => dlg.close() }, "Keep my scenario")));
    dlg.showModal(); dlg.addEventListener("close", () => opener && opener.isConnected && opener.focus(), { once: true });
  }
  function toResults() { const bd = document.getElementById("body"), tg = card.querySelector(".qi-tabs") || card; if (bd && card.isConnected) bd.scrollTo({ top: Math.max(0, bd.scrollTop + tg.getBoundingClientRect().top - bd.getBoundingClientRect().top - 8), behavior: "smooth" }); }
  function download(name, text) { const u = URL.createObjectURL(new Blob([text], { type: "text/markdown" })); const a = h("a", { href: u, download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000); }

  function results() {
    const r = I.res, st = r.engineering && r.engineering.stress_state || { status: "not_requested" }, w = h("div", { class: "qi-result", "aria-live": "polite" });
    if (st.status === "needs_input") return h("div", { class: "qi-note", role: "status" }, "To investigate I still need: " + (st.missing || []).map(m => ({ grid_mw: "the grid capacity you want to assume (MW)", kwh_per_charge: "the energy per aircraft charge (kWh)" }[m] || m)).join(" and ") + ". Nothing was assumed.");
    if (st.status === "interrupted") return h("div", { class: "qi-err", role: "alert" }, st.message, h("div", {}, "No partial numbers are shown because the validation did not finish."));
    if (st.status !== "completed") return h("div", { class: "qi-err", role: "alert" }, st.message || ("The simulation did not run" + ((r.errors || []).length ? ": " + r.errors.map(e => e.error).join("; ") : ".")));
    const s = r.engineering.stress.summary, syn = r.synthesis || {}, det = r.decision || {}, acts = ((det.coordination || {}).next_actions || []).slice(0, 6), vd = s.verdict || {}, sp = s.split || {}, steps = s.next_steps || [];
    const tile = (k, v, sub, tone) => h("div", { class: "qi-tile " + (tone || "") }, h("div", { class: "qi-k" }, k), h("div", { class: "qi-v" }, v), h("div", { class: "qi-s" }, sub));
    const nm = sp.normal || { passed: 0, runs: 0 }, ou = sp.outage || { passed: 0, runs: 0 }, tone = x => x.runs && x.passed === x.runs ? "ok" : x.passed === 0 ? "bad" : "mid";
    w.append(h("h3", { class: "qi-verdict " + (vd.status || "") }, vd.status === "meets_rule" ? "Your design held up in these tests." : vd.status === "partly" ? "Your design needs further investigation." : "Your design needs further investigation."),
      h("p", { class: "qi-answer" }, s.direct_answer),
      h("div", { class: "qi-tiles" }, tile("Normal conditions", `${nm.passed}/${nm.runs}`, "runs met the rule", tone(nm)), tile("Disrupted conditions", `${ou.passed}/${ou.runs}`, "runs met the rule", tone(ou)),
        tile("Alternatives that helped", `${vd.alternatives_better || 0}/${vd.alternatives_tried || 0}`, "tested on new conditions", vd.alternatives_better ? "ok" : "bad")),
      h("span", { class: "qi-chip" }, "Simulation, not measured operations"), h("span", { class: "qi-chip" }, "No approval or compliance finding"), r.engineering.stress.cached ? h("span", { class: "qi-chip" }, "Same inputs as before: shown from memory") : "");
    if (s.infeasibility) w.append(h("div", { class: "qi-note qi-limit" }, h("strong", {}, "What is limiting your design? "), s.infeasibility.statement));
    { const cc = capacityCard(s); if (cc && s.capacity && !s.capacity.keeps_up) w.append(cc); const wn = whyNoDecision(s); if (wn) w.append(wn); }
    if (steps.length) w.append(h("h3", {}, "What to do next"), h("ol", { class: "qi-steps" }, ...steps.map(x => h("li", {}, x.text))));
    w.append(h("h3", {}, "Main limiting resource"));
    if (s.limiting_resource) { w.append(h("p", {}, s.limiting_resource.statement)); const b = bars(r.engineering.stress); if (b) w.append(b);
      const lr = s.limiting_resource, seen = new Set(), hl = h("div", { class: "qi-row", role: "group", "aria-label": "Show the limiting resource on the 3D site" }), hn = h("div", { class: "qi-sm", role: "status" });
      for (const part of ["normal_day", "outage"]) { const x = lr[part]; if (!x || seen.has(x.resource) || !window.AeroShell || !window.AeroShell.highlight) continue; seen.add(x.resource);
        hl.append(h("button", { class: "qi-btn", onclick: () => { const o = window.AeroShell.highlight(x.resource); hn.textContent = o.note; } }, "Show " + x.resource + " on the 3D site")); }
      if (hl.children.length) w.append(hl, hn); } else w.append(h("p", {}, "The design met the rule in every simulated run, so no resource limited it in these tests."));
    w.append(h("h3", {}, "Why it matters")); for (const t of s.why_it_matters || []) w.append(h("p", {}, t));
    if (!(s.why_it_matters || []).length) w.append(h("p", {}, "No further consequence beyond the answer above."));
    w.append(h("h3", {}, "Supporting evidence"));
    const ev = h("details", {}, h("summary", {}, `Results by tested condition (${(s.conditions || []).length})`), cells(r.engineering.stress) || "", h("p", { class: "qi-note" }, "Each cell is the number of runs (of five) that met the rule for one arrival pattern and outage."));
    const sx = h("details", {}, h("summary", {}, "Tougher tests"), h("table", {}, h("tbody", {}, ...(s.stress || []).map(x => h("tr", {}, h("td", {}, x.description), h("td", {}, `${x.passed}/${x.runs} runs`))))));
    const rp = s.reproducibility, rep = h("details", {}, h("summary", {}, "Reproducibility"), h("p", { class: "qi-note" }, `Inputs ${rp.spec_digest.slice(0, 12)} · engine ${rp.engine_digest.slice(0, 12)} · result ${rp.result_digest.slice(0, 12)} · ${rp.total_runs} simulation runs · ${rp.wall_seconds}s.`), h("p", {}, "Stages the engine recorded: " + (r.engineering.stress.progress || []).map(e => `${e.stage} (${e.runs} runs so far)`).join(", ") + "."));
    const off = (r.investigation && r.investigation.official_pages || []).slice(0, 4), og = off.length ? h("details", {}, h("summary", {}, "Federal and state guidance found (not local requirements)"), ...off.map(o => h("p", {}, `${o.doc_id}, page ${o.page}${o.scope ? " · " + o.scope : ""}: `, (o.text || "").slice(0, 220) + "…"))) : "";
    w.append(ev, sx, rep, og);
    if (syn.status === "live_generated" && (syn.valid_points || []).length) w.append(h("details", { open: "" }, h("summary", {}, "Model-written explanation (quotations and numbers checked; meaning not checked)"), ...syn.valid_points.map(p => h("p", {}, h("span", { class: "qi-chip" }, p.stakeholder || "note"), p.text))));
    else w.append(h("p", { class: "qi-note" }, syn.notice || "Model explanation is off; everything above is deterministic."));
    w.append(h("h3", {}, "Uncertainty and limitations"), h("ul", {}, ...(s.limitations || []).map(t => h("li", {}, t))), h("details", {}, h("summary", {}, "What earlier research showed, including negative results"), h("ul", {}, ...(s.research_notes || []).map(t => h("li", {}, t)))), h("p", { class: "qi-note" }, s.determination));
    w.append(h("h3", {}, "Recommended investigation and coordination actions"));
    if (acts.length) w.append(h("ul", {}, ...acts.map(a => h("li", {}, a.action || a.issue || "", a.suggested_categories ? h("span", { class: "qi-chip" }, [].concat(a.suggested_categories).join(", ")) : "")))); else w.append(h("p", {}, "Ask the serving utility to confirm available capacity and interconnection, and have a qualified engineer review any alternative before it is used."));
    w.append(h("div", { class: "qi-row" }, h("button", { class: "qi-btn", onclick: () => download("aerocivic_decision_passport.md", r.passport.markdown) }, "Export Decision Passport")));
    const replayPanel = () => { if (!window.AeroPlayback || !I.ranPayload) return h("p", { class: "qi-note" }, "Replay is not available for this result."); const sm = r.engineering.stress.summary; return window.AeroPlayback.panel({ payload: I.ranPayload, rows: (sm.breaking_points || {}).rows || [], alts: sm.alternatives || [] }); };
    if (I.tab !== "replay") I.replayEl = null; else if (!I.replayEl || I.replayFor !== I.res) { I.replayEl = replayPanel(); I.replayFor = I.res; }
    const panels = { answer: w, breaking: breaking(r.engineering.stress), improve: tradeoff(r.engineering.stress), replay: I.replayEl }, labs = { answer: "Answer", breaking: "Where it breaks", improve: "Improve", replay: "Replay" };
    const body = h("div", { class: "qi-panel", id: "qi-panel", role: "tabpanel", tabindex: "0" }, panels[I.tab] || w);
    const tabs = h("div", { class: "qi-tabs", role: "tablist", "aria-label": "Investigation results" }, ...Object.keys(labs).map(k => h("button", { role: "tab", id: "qi-tab-" + k, "aria-selected": String(I.tab === k), "aria-controls": "qi-panel", class: "qi-tab", onclick: () => { I.tab = k; draw(); } }, labs[k])));
    return h("div", { class: "qi-result", "aria-live": "polite" }, tabs, body);
  }
  const mark = () => { I.stale = !!I.res && I.key !== keyNow(); card.classList.toggle("qi-old", I.stale); const b = card.querySelector(".qi-stale"); if (b) b.hidden = !I.stale; };
  function isReady() { return I.in.grid_mw !== "" && E().kwh_per_charge > 0 && S.sel && S.sel.lat != null; }
  /* What the entered numbers imply (plain arithmetic, shown as calculation) and sanity warnings. Every value is the person's assumption, never site data. */
  function impliedBox() {
    const e = E(), kw = +e.charger_kw || 350, kwh = +e.kwh_per_charge || 0, bkw = +e.bess_kw || 0, bkwh = +e.bess_kwh || 0, g = I.in.grid_mw === "" ? null : +I.in.grid_mw, n = +S.assume.charging_units || 0, md = I.in.max_delay_min === "" ? 45 : +I.in.max_delay_min;
    const lines = [], warn = [];
    if (kwh > 0) { const mins = kwh / kw * 60; lines.push(`One charge of ${kwh} kWh at ${kw} kW takes about ${Math.round(mins)} minutes of charging.`); if (mins > md) warn.push(`That is longer than the ${md}-minute acceptable delay, so expect the rule to fail even before any outage. Raise the delay allowance, lower the energy per charge or use faster chargers.`); }
    if (n > 0) lines.push(`${n} charger${n > 1 ? "s" : ""} at ${kw} kW can draw up to ${(n * kw / 1000).toFixed(2)} MW at once.`);
    if (g != null && n > 0) { const sup = g * 1000 + bkw, dem = n * kw, del = Math.min(dem, sup); if (dem > sup + 1e-9) { const per = del / n; lines.push(`Energy balance: demand ${Math.round(dem).toLocaleString()} kW against ${Math.round(sup).toLocaleString()} kW available, so ${Math.round(del).toLocaleString()} kW is delivered (${Math.round((dem - del) / dem * 100)}% short; each charger limited to ${Math.round(per)} kW).` + (kwh > 0 ? ` A ${kwh} kWh charge then takes about ${Math.round(kwh / per * 60)} min instead of ${Math.round(kwh / kw * 60)} min.` : "")); } else lines.push(`Energy balance: demand ${Math.round(dem).toLocaleString()} kW is within the ${Math.round(sup).toLocaleString()} kW assumed available, so the grid does not limit charging.`); }
    if (g != null && n > 0 && g * 1000 < n * kw) warn.push(`Your assumed grid capacity (${g} MW) is below the chargers' combined peak (${(n * kw / 1000).toFixed(2)} MW), so charging will be limited by the grid.`);
    if (g != null && g * 1000 < kw) warn.push(`The assumed grid capacity is smaller than one charger (${kw} kW).`);
    if (bkw > 0 && !(bkwh > 0)) warn.push("Storage power is set but storage energy is empty, so storage is ignored. Enter both or neither.");
    if (bkwh > 0 && !(bkw > 0)) warn.push("Storage energy is set but storage power is empty, so storage is ignored. Enter both or neither.");
    if (bkw > 0 && bkwh > 0) { lines.push(`Storage can deliver ${bkw} kW for about ${(bkwh / bkw).toFixed(1)} hours if full (${bkwh} kWh).`); if (kwh > 0 && bkwh < kwh) warn.push("Storage holds less energy than one aircraft charge."); }
    return h("div", { class: "qi-implied", id: "qi-implied", "aria-live": "polite" }, h("b", {}, "What your numbers imply "), h("span", { class: "qi-tag" }, "calculation from your assumptions"), ...lines.map(x => h("div", {}, x)), ...warn.map(x => h("div", { class: "qi-warn", role: "note" }, "\u26a0 " + x)));
  }
  function refreshImplied() { const o = card.querySelector("#qi-implied"); if (o) o.replaceWith(impliedBox()); }
  const ILLUSTRATIVE = { kwh_per_charge: 250, bess_kw: 1000, bess_kwh: 1500, grid_mw: 2.5 };
  function fillIllustrative() { setE("kwh_per_charge")(ILLUSTRATIVE.kwh_per_charge); setE("bess_kw")(ILLUSTRATIVE.bess_kw); setE("bess_kwh")(ILLUSTRATIVE.bess_kwh); I.in.grid_mw = ILLUSTRATIVE.grid_mw; mark(); draw(); }
  function updateReady() {
    refreshImplied();                               // cheap in-place update so typing in a field (sharedField writes straight into S.energy) re-enables the button without a full redraw (which would drop focus)
    const go = card.querySelector(".qi-go"), prog = card.querySelector("#qi-prog"); if (!go) return;
    const ready = isReady(); go.disabled = I.busy || !ready;
    if (prog && !I.busy) prog.textContent = ready ? "" : (S.sel && S.sel.lat != null ? "Enter the grid capacity and energy per charge to begin." : "Place your site on the map first.");
  }

  async function run() {
    const my = ++I.seq; I.busy = true; I.t0 = Date.now(); draw();
    const tick = setInterval(() => { const el = card.querySelector("#qi-prog"); if (el) el.textContent = `Running the simulation on the server… ${Math.round((Date.now() - I.t0) / 1000)} s`; }, 500);
    try { const r = await post("/api/lab/answer", answerBody()); if (my !== I.seq) return; I.res = r; I.key = keyNow(); I.ranPayload = JSON.parse(JSON.stringify(body())); I.err = null; I.tab = "answer"; } catch (e) { if (my === I.seq) { I.err = e.message || String(e); } }
    finally { clearInterval(tick); if (my === I.seq) { I.busy = false; draw(); if (I.res) window.dispatchEvent(new Event("aerocivic:investigated")); const hd = card.querySelector("#qi-h"); if (hd) { hd.focus({ preventScroll: true }); toResults(); window.scrollTo(0, 0); } } }
  }
  function draw() {
    const ready = isReady();
    const adv = h("details", {}, h("summary", {}, "Advanced simulation settings"), h("div", { class: "qi-row" },
      field("Aircraft arrive every (min)", "arrival_interval_min", { min: 2, max: 20, step: 0.5, placeholder: "default 6" }), field("Acceptable delay (min)", "max_delay_min", { min: 10, max: 120, placeholder: "default 45" }),
      h("label", {}, "Acceptance protocol", (() => { const sel = h("select", { "aria-label": "Acceptance protocol", title: "v1 is the original frozen finish-time rule. v2 measures finish beyond the arrival schedule, so lighter demand is not rejected for arriving later. Results under the two are not comparable.", onchange: () => { I.in.protocol = sel.value; mark(); } }, h("option", { value: "v1", selected: I.in.protocol !== "v2" ? "" : null }, "Original (v1, default)"), h("option", { value: "v2", selected: I.in.protocol === "v2" ? "" : null }, "Amended (v2, schedule-aware finish)")); return sel; })()),
      h("label", {}, "Charging order", (() => { const sel = h("select", { "aria-label": "Charging order", onchange: () => { I.in.policy = sel.value; mark(); } }, ...POLICIES.map(([v, t]) => h("option", { value: v, selected: v === I.in.policy ? "" : null }, t))); return sel; })()),
      h("label", {}, "Aircraft energy needs", (() => { const sel = h("select", { "aria-label": "Aircraft energy needs", onchange: () => { I.in.demand_mix = sel.value; mark(); } }, h("option", { value: "uniform", selected: I.in.demand_mix !== "mixed" ? "" : null }, "Every aircraft needs the same energy"), h("option", { value: "mixed", selected: I.in.demand_mix === "mixed" ? "" : null }, "Mixed fleet: 80%, 100% or 120% of it")); return sel; })())));
    const form = h("div", {}, h("div", { class: "qi-row" }, sharedField("Energy per aircraft charge (kWh)", () => E().kwh_per_charge, setE("kwh_per_charge"), { min: 10, max: 2000 }), field("Grid capacity you assume (MW)", "grid_mw", { min: 0.1, max: 50, step: 0.1, placeholder: "required" }),
      sharedField("Storage power (kW)", () => E().bess_kw, setE("bess_kw"), { min: 0 }), sharedField("Storage energy (kWh)", () => E().bess_kwh, setE("bess_kwh"), { min: 0 })),
      h("div", { class: "qi-row" }, h("button", { class: "qi-btn", type: "button", onclick: fillIllustrative }, "Use illustrative example values"), h("span", { class: "qi-tag" }, "250 kWh per charge, 2.5 MW grid, 1000 kW / 1500 kWh storage: invented for illustration, not site, vendor or utility data. Edit any value.")),
      impliedBox(),
      h("details", { class: "qi-help" }, h("summary", {}, "What do these units mean?"), h("ul", {}, h("li", {}, h("b", {}, "kWh "), "is energy: how much electricity one aircraft charge takes in."), h("li", {}, h("b", {}, "kW and MW "), "are power, the rate: 1 MW = 1000 kW. Chargers, storage output and the grid connection are all rates."), h("li", {}, h("b", {}, "Storage power (kW) "), "is how fast storage can deliver; ", h("b", {}, "storage energy (kWh) "), "is how much it holds. Both are needed."), h("li", {}, h("b", {}, "Grid capacity "), "is what you assume the utility could serve. Only the serving utility can confirm it."))),
      h("p", { class: "qi-note" }, "Every number on this form is your assumption, not verified site data. Results describe a simulation of those assumptions."),
      h("p", { class: "qi-note" }, `Using your scenario: ${S.assume.pads} landing pad(s), ${S.assume.charging_units} charger(s) at ${E().charger_kw || 350} kW. Grid capacity is an assumption only the serving utility can confirm.`), adv);
    const go = h("button", { class: "qi-go", disabled: I.busy || !ready ? "" : null, onclick: run }, I.busy ? "Investigating…" : "Investigate my design");
    const parts = [h("h2", { id: "qi-h", tabindex: "-1" }, "Investigate my design"), h("p", { class: "qi-sub" }, "See how your configuration holds up under outages and busy periods, what limits it, and what could improve it."), form, h("div", { class: "qi-row" }, go, h("span", { id: "qi-prog", role: "status" }, I.busy ? "Running the simulation on the server…" : ready ? "" : (S.sel && S.sel.lat != null ? "Enter the grid capacity and energy per charge to begin." : "Place your site on the map first.")))];
    if (I.orig) parts.splice(2, 0, h("div", { class: "qi-applied", role: "status" }, h("b", {}, "You applied alternative " + I.applied + ". "), "Your original design was ", `${I.orig.pads} pad(s), ${I.orig.charging_units} charger(s)`, I.orig.bess_kwh ? `, storage ${I.orig.bess_kw} kW / ${I.orig.bess_kwh} kWh` : "", ". ", h("button", { class: "qi-btn", onclick: () => { const o = I.orig; window.AeroShell.setScenario({ assumptions: { pads: o.pads, charging_units: o.charging_units } }); setE("bess_kw")(o.bess_kw); setE("bess_kwh")(o.bess_kwh); I.in.grid_mw = o.grid_mw; I.in.policy = o.policy; I.orig = null; I.origRes = null; I.applied = null; mark(); draw(); } }, "Return to my original design")), ...(m => m ? [m] : [])(migration()));
    if (I.err) parts.push(h("div", { class: "qi-err", role: "alert" }, "The investigation could not be completed: " + I.err));
    if (I.res) { parts.push(h("div", { class: "qi-stale", role: "status", hidden: "" }, "Your scenario changed after this investigation. These results describe the earlier scenario. ", h("button", { class: "qi-btn", onclick: run }, "Investigate again"))); parts.push(results()); }
    card.replaceChildren(...parts); mark();
  }
  function mount() {
    const b = document.getElementById("body"); if (!b || !(document.body.dataset.stage === "plan" || document.body.dataset.stage === "understand")) return;
    if (card.isConnected && b.contains(card)) return; if (!card.firstChild) draw();
    b.append(card);                                                                        // configuration first, then investigation, then results
  }
  I.show = function (tab) { if (tab && I.res) I.tab = tab; draw(); toResults(); const t = card.querySelector(".qi-tab[aria-selected=true]") || card.querySelector("#qi-h"); if (t) t.focus({ preventScroll: true }); };
  document.body.append(css, dlg);
  new MutationObserver(mount).observe(document.getElementById("body"), { childList: true });
  setInterval(() => { if (card.isConnected) { const k = keyNow(); if (I.res && ((I.key !== k) !== I.stale)) mark(); } }, 600); mount();
})();

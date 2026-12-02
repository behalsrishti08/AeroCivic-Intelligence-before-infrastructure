/* Ask AeroCivic: one panel over the existing workbench. It posts the CURRENT shared scenario (S.sel, S.assume, S.base, S.manual) to POST /api/lab/answer and renders exactly what comes back.
   Nothing here is generated in the browser: no invented steps, evidence or numbers. Each item is labelled by how it was produced. A scenario change marks the shown answer as out of date. */
(function () {
  if (typeof document === "undefined" || typeof S === "undefined" || typeof h !== "function" || typeof post !== "function") return;
  const BASIS = { calculated: ["CALCULATED", "#1D6FB8", "deterministic tool or formula, no model"], retrieved: ["RETRIEVED", "#1B7F4B", "text found in a captured document"], model_synthesized: ["MODEL-WRITTEN", "#6B4BB8", "written by Gemini; quotations and numbers checked, meaning not checked"], external_verification: ["VERIFY EXTERNALLY", "#9A6700", "needs a responsible professional or agency"], gap: ["MISSING", "#A12D2D", "evidence or input not available"], hypothesis: ["HYPOTHESIS", "#9A6700", "a question to ask, not a finding"], suggested: ["SUGGESTED", "#456", "a suggestion; nobody is assigned"], stated: ["STATED", "#456", "what the scenario says"] };
  const A = { open: false, busy: false, ans: null, key: null, ansKey: null, err: null, seq: 0, q: "", stale: false, sub: null };
  const chipb = b => { const [t, c, tip] = BASIS[b] || [String(b).toUpperCase(), "#456", ""]; const e = h("span", { class: "ask-chip", title: tip, style: `background:${c}` }, t); return e; };
  function scenario() {
    const body = { question: A.q.trim(), assumptions: Object.assign({}, S.assume) };
    if (S.sel && S.sel.lat != null && S.sel.lon != null) { body.location = { lat: +S.sel.lat, lon: +S.sel.lon }; if (S.manual && S.manual.jurisdiction) { body.jurisdiction = S.manual.jurisdiction; body.override = { reason: S.manual.reason || "manual selection" }; } }
    else if (S.sel && S.sel.jurisdiction) body.jurisdiction = S.sel.jurisdiction;
    if (S.base && S.base.a) body.before = Object.assign({}, S.base.a);
    const E = S.energy || {}, e = { chargers: S.assume.charging_units };   /* the values entered in the form are used, never reported as missing (bug e9) */
    for (const k of ["charger_kw", "kwh_per_charge", "flights_per_day", "turnaround_min", "operating_hours", "bess_kw", "bess_kwh"]) if (+E[k] > 0) e[k] = +E[k];
    if (e.chargers >= 1 && e.chargers <= 24) body.energy = e; else delete e.chargers;
    const IV = window.AeroInvest; if (IV && IV.simInputs) body.simulation_inputs = IV.simInputs();
    return body;
  }
  const keyOf = () => { const b = scenario(); delete b.question; return JSON.stringify(b); };
  const describe = b => { const a = b.assumptions || {}; return `${a.pads} pad(s), ${a.charging_units} charging unit(s)` + (b.location ? `, at ${(+b.location.lat).toFixed(4)}, ${(+b.location.lon).toFixed(4)}` : b.jurisdiction ? `, ${b.jurisdiction}` : ""); };
  const root = h("div", { id: "ask-root" }), btn = h("button", { id: "ask-open", class: "ask-fab", "aria-expanded": "false", "aria-controls": "ask-panel", onclick: () => toggle() }, "Ask AeroCivic");
  const panel = h("section", { id: "ask-panel", class: "ask-panel", role: "region", "aria-label": "Ask AeroCivic", hidden: "" });
  const css = h("style", {}, `.ask-tag{font:600 10.5px system-ui;border-radius:10px;padding:1px 7px;margin-left:4px;background:#EEF2F7;color:#334155}.ask-tag-live{background:#DCFCE7;color:#166534}.ask-tag-det{background:#E0ECFF;color:#1E3A8A}.ask-tag-off{background:#FEF3C7;color:#92400E}.ask-chain{font-size:12px;color:#475569;margin:4px 0}.ask-tags{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:6px}.ask-topic{font:600 10.5px system-ui;border-radius:10px;padding:2px 8px;background:#EEF2F7;color:#334155}.ask-h1{font-size:17px;line-height:1.3;margin:4px 0 6px;color:#0B2545}.ask-tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin:8px 0}.ask-tile{background:#F4F8FD;border:1px solid #D6E2F0;border-radius:10px;padding:8px}.ask-tile b{display:block;font-size:20px;color:#0B2545}.ask-tile span{font-size:11.5px;color:#475569}.ask-viz{width:100%;max-width:520px;margin:4px 0}.ask-links{margin-top:8px;display:flex;flex-wrap:wrap;gap:4px;align-items:center}.ask-report{border:2px solid #0B2545;border-radius:10px;padding:8px 10px;margin:8px 0;background:#F8FBFF}.ask-report>summary{cursor:pointer;display:flex;flex-direction:column;gap:4px;font-size:14px}.ask-steps{padding-left:18px}.ask-fab{position:fixed;right:14px;bottom:14px;z-index:60;background:#0B2545;color:#fff;border:2px solid #FFD166;border-radius:22px;padding:9px 16px;font:600 14px system-ui;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.35)}
.ask-panel{position:fixed;right:14px;top:64px;bottom:90px;width:min(var(--ask-w,470px),calc(100vw - 28px));z-index:61;background:#fff;color:#142033;border:1px solid #C9D6E6;border-radius:10px;box-shadow:0 10px 34px rgba(0,0,0,.4);display:flex;flex-direction:column;font:13px/1.45 system-ui}
.ask-panel[hidden]{display:none}.ask-h{background:#0B2545;color:#fff;padding:8px 12px;display:flex;align-items:center;gap:8px;border-radius:9px 9px 0 0}.ask-h b{font-size:15px}.ask-x{margin-left:auto;background:none;border:0;color:#fff;font-size:18px;cursor:pointer}
.ask-sc{background:#EEF2F8;padding:6px 12px;border-bottom:1px solid #C9D6E6;font-size:12px}.ask-in{padding:8px 12px;display:flex;gap:6px;flex-wrap:wrap}.ask-in textarea{flex:1 1 100%;min-height:54px;font:inherit;padding:6px;border:1px solid #9bb;border-radius:6px;resize:vertical}
.ask-btn{background:#1D6FB8;color:#fff;border:0;border-radius:6px;padding:6px 12px;font:inherit;font-weight:600;cursor:pointer}.ask-btn.alt{background:#fff;color:#0B2545;border:1px solid #0B2545}.ask-btn:disabled{opacity:.5;cursor:default}
.ask-grip{position:absolute;left:-5px;top:0;bottom:0;width:10px;cursor:ew-resize;z-index:2}.ask-grip:hover,.ask-grip.on{background:rgba(201,146,46,.35)}.ask-panel.has-ans .ask-in textarea{height:46px}.ask-body{overflow:auto;padding:4px 12px 12px;flex:1}.ask-body.stale>.ask-sec{opacity:.5}.ask-sec{border-top:1px solid #DDE6F0;margin-top:8px;padding-top:6px}.ask-sec h4{margin:0 0 4px;font-size:13px}
.ask-chip{display:inline-block;color:#fff;border-radius:3px;padding:0 6px;font-size:10.5px;font-weight:700;letter-spacing:.3px;margin-right:6px;white-space:nowrap}.ask-it{margin:4px 0}.ask-note{color:#456;font-size:12px}
.ask-warn{background:#FFF4D6;border:1px solid #E9D28A;border-radius:6px;padding:6px 8px;margin:6px 0}.ask-bad{background:#FBE9E9;border:1px solid #E2A5A5;border-radius:6px;padding:6px 8px;margin:6px 0}.ask-pg{white-space:pre-wrap;background:#F6F8FB;border:1px solid #DDE6F0;border-radius:4px;padding:6px;margin-top:4px;max-height:220px;overflow:auto;font-size:12px}
.ask-ans{border-top:0}.ask-head{font-size:14px;line-height:1.5;margin:4px 0 8px}.ask-cmp{border-collapse:collapse;width:100%;font-size:12px;margin:4px 0 8px}.ask-cmp th,.ask-cmp td{border-bottom:1px solid #E3EAF2;padding:3px 4px;text-align:right}.ask-cmp th[scope=row]{text-align:left;font-weight:500}.ask-cmp td.chg{font-weight:700}
.ask-basis{font-size:10px;color:#567;border:1px solid #C9D6E6;border-radius:3px;padding:0 3px}.ask-ul{margin:4px 0 8px;padding-left:18px}.ask-sts{display:grid;gap:4px;margin:8px 0}.ask-st{border-left:3px solid #2E7D32;padding:2px 8px;font-size:12px;background:#F4F8F4}.ask-st.warn{border-color:#B7791F;background:#FFF8E6}.ask-st.bad{border-color:#B3261E;background:#FBE9E9}
.ask-more{border-top:1px solid #DDE6F0;margin-top:8px;padding-top:6px}.ask-more>summary{cursor:pointer;font-weight:600}
.ask-mini{border:1px solid #134074;background:#fff;color:#134074;border-radius:8px;padding:5px 10px;margin:6px 6px 0 0;font:600 12px inherit;cursor:pointer}.ask-brief .ask-head{font-weight:600}.ask-link{background:none;border:0;color:#1D6FB8;text-decoration:underline;cursor:pointer;font:inherit;padding:0}.ask-pg mark{background:#FFE08A}`);
  function toggle(on) { A.open = on == null ? !A.open : on; panel.hidden = !A.open; btn.setAttribute("aria-expanded", String(A.open)); if (A.open) { render(); const t = panel.querySelector("textarea"); if (t) t.focus(); } }
  async function openPage(host, doc, page, quote) {
    const old = host.querySelector(".ask-pg"); if (old) { old.remove(); return; }
    const d = h("div", { class: "ask-pg", role: "region", "aria-label": `Source page ${doc} ${page}` }, "Loading source page…"); host.append(d);
    try { const r = await j(`/api/lab/page?doc=${encodeURIComponent(doc)}&page=${encodeURIComponent(page)}` + (quote ? `&q=${encodeURIComponent(String(quote).slice(0, 200))}` : "")); const norm = x => String(x).replace(/\s+/g, " "), t = norm(r.text || ""), qn = quote ? norm(quote).trim() : "", i = qn ? t.indexOf(qn) : -1;
      d.replaceChildren(h("div", { class: "ask-note" }, `${doc}, page ${page}` + (qn ? (i >= 0 ? " (quoted passage highlighted)" : " (quoted passage not located in this view)") : "")), h("div", { class: "ask-note" }, `Excerpt of at most ${r.excerpt_limit_chars} characters. Rights status: ${r.rights_status}.`, r.official_source ? [" Official source: ", h("a", { href: r.official_source, target: "_blank", rel: "noopener noreferrer" }, r.publisher || r.official_source)] : " Official source link not recorded."), ...(i >= 0 ? [t.slice(0, i), h("mark", {}, t.slice(i, i + qn.length)), t.slice(i + qn.length) + (r.truncated ? " …" : "")] : [t + (r.truncated ? " …" : "")])); }
    catch (e) { d.textContent = "Could not load the source page: " + e.message; }
  }
  const pageLink = (doc, page, quote) => { const w = h("span", {}); w.append(h("button", { class: "ask-link", "aria-label": `Open source page ${doc} ${page}`, onclick: () => openPage(w.parentNode, doc, page, quote) }, `${doc} p.${page}`)); return w; };
  const item = (basis, ...kids) => h("div", { class: "ask-it" }, chipb(basis), ...kids);
  function section(title, kids, empty) { return h("div", { class: "ask-sec" }, h("h4", {}, title), ...(kids.length ? kids : [h("div", { class: "ask-note" }, empty || "none")])); }
  function download(name, text, type) { const u = URL.createObjectURL(new Blob([text], { type })); const a = h("a", { href: u, download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 1000); }
  function synthState(s) {   /* every state is shown, including a live answer, so a reader always knows whether a model was involved (web/synth_state.js) */
    const m = window.AeroSynthState ? window.AeroSynthState(s) : { cls: "ask-warn", text: "Model state unknown." };
    return h("div", { class: m.cls + " ask-synth", "data-kind": m.kind || "unknown" }, m.text);
  }
  function answerFirst(x) {   /* answer first: result, comparison, implications, then the four separate states (inputs, local text, model), then next actions (bug e4/e7/e8) */
    if (!x) return null; const cmp = x.comparison || [];
    const st = (label, cls, text) => h("div", { class: "ask-st " + cls }, h("b", {}, label + ": "), text);
    return h("div", { class: "ask-sec ask-ans", "data-kind": x.kind },
      h("h4", {}, x.kind === "counterfactual" ? "Answer: current versus proposed" : "Answer"), h("p", { class: "ask-head" }, x.headline),
      cmp.length ? h("table", { class: "ask-cmp" }, h("thead", {}, h("tr", {}, ...["", "Now", "Proposed", ""].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, ...cmp.map(r => h("tr", {}, h("th", { scope: "row" }, r.metric.trim(), " ", h("span", { class: "ask-basis" }, r.basis)), h("td", {}, r.current), h("td", { class: r.current !== r.proposed ? "chg" : "" }, r.proposed), h("td", { class: "ask-note" }, r.unit))))) : "",
      (x.implications || []).length ? h("div", {}, h("b", {}, "What it means"), h("ul", { class: "ask-ul" }, ...x.implications.map(t => h("li", {}, t)))) : "",
      x.model_note ? h("div", { class: "ask-note" }, "Model assumption: " + x.model_note) : "",
      h("div", { class: "ask-sts" },
        st("Inputs", (x.missing_inputs || []).length ? "warn" : "ok", (x.missing_inputs || []).length ? "not calculated until you enter: " + x.missing_inputs.join("; ") : "everything this answer needs was entered"),
        st(x.regulatory.state === "found" ? "Local regulatory text" : "Local regulatory text: evidence gap (abstaining)", x.regulatory.state === "found" ? "ok" : "warn", x.regulatory.text),
        st("AI model", x.provider.state === "unavailable" ? "bad" : "ok", x.provider.text)),
      (x.next_actions || []).length ? h("div", {}, h("b", {}, "Next actions"), h("ol", { class: "ask-ul" }, ...x.next_actions.map(t => h("li", {}, t)))) : "",
      h("div", { class: "ask-note" }, x.basis));
  }
  function suntrax(sx) {
    const go = (t, k, mw, e6) => h("button", { type: "button", class: "ask-mini", onclick: () => { if (window.AeroStudio && mw != null) AeroStudio.setPower(mw, e6); if (window.AeroWorkspace) AeroWorkspace.go(k); } }, t);
    const ul = (a) => h("ul", { class: "ask-ul" }, ...a.map(t => h("li", {}, t)));
    const eb = sx.energy_balance, sc = sx.scenario;
    return h("div", { class: "ask-aff ask-stx" }, h("p", { class: "ask-head" }, sx.headline),
      eb ? h("table", { class: "ask-cmp" }, h("thead", {}, h("tr", {}, ...["Available power", "Required", "Shortfall", "Supports"].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, ...[eb.at_available, eb.at_reduced].map(r => h("tr", {}, h("th", { scope: "row" }, r.available_kw + " kW"), h("td", {}, r.required_kw + " kW"), h("td", {}, r.shortfall_kw + " kW"), h("td", {}, r.throughput_flights_per_hour + " flights/h"))))) : "",
      sx.alternatives ? h("div", {}, h("b", {}, "Pads, charging capacity or scheduling?"), ul(sx.alternatives.map(a => a.option + ": " + a.effect))) : "",
      sx.next_investigation ? h("p", {}, h("b", {}, "Before recommending expansion: "), sx.next_investigation) : "",
      h("div", {}, ...(sc ? [go("Design: pads and chargers", "design", sc.available_kw / 1000), go("Investigate at " + sc.reduced_kw + " kW", "investigate", sc.reduced_kw / 1000), (() => { const j = document.querySelector('#ux-journey .jv[data-verb="improve"]'), ok = j && !j.disabled; return go(ok ? "Improve: options" : "Improve (after Investigate runs)", ok ? "improve" : "investigate", sc.reduced_kw / 1000); })(), go("Understand: sensitivity", "understand", sc.reduced_kw / 1000), go("Coordinate: experiment E6", "coordinate", sc.reduced_kw / 1000, true)] : [go("Open Explore", "explore")])),
      h("details", { class: "ask-more" }, h("summary", {}, "What SunTrax states publicly, and what it does not"),
        h("b", {}, "Verified (SunTrax public pages)"), h("ul", { class: "ask-ul" }, ...sx.verified.map(v => h("li", {}, v.text + " ", h("a", { href: v.source, target: "_blank", rel: "noopener" }, "source")))),
        h("b", {}, "Not stated publicly"), ul(sx.not_stated), h("b", {}, "Not modelled by AeroCivic"), ul(sx.not_modelled)),
      h("div", { class: "ask-note" }, sx.determination || "Supplied inputs are not verified SunTrax data."));
  }
  function afford(af) {
    if (af.status !== "calculated") return h("div", { class: "ask-warn" }, h("b", {}, "Affordability: "), af.headline);
    const rows = ((af.comparison || {}).rows || []).filter(r => r.minutes != null), go = (t, k) => h("button", { type: "button", class: "ask-mini", onclick: () => { if (window.AeroWorkspace) AeroWorkspace.go(k); } }, t);
    return h("div", { class: "ask-aff" }, h("p", { class: "ask-head" }, af.headline),
      h("table", { class: "ask-cmp" }, h("thead", {}, h("tr", {}, ...["Round trip", "Fare", "Door-to-door (assumed)"].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, h("tr", {}, h("th", { scope: "row" }, "Air taxi"), h("td", {}, "$" + af.air_round_trip[0] + (af.air_round_trip[1] !== af.air_round_trip[0] ? "-" + af.air_round_trip[1] : "")), h("td", {}, (rows.find(r => r.kind === "air") || {}).minutes + " min each way")),
          h("tr", {}, h("th", { scope: "row" }, "Cab"), h("td", {}, "$" + af.cab_round_trip[0] + (af.cab_round_trip[1] !== af.cab_round_trip[0] ? "-" + af.cab_round_trip[1] : "")), h("td", {}, (rows.find(r => r.kind === "ground") || {}).minutes + " min each way")))),
      h("div", { class: "ask-note" }, "Calculated from the fares in your question. Assumed: " + (af.assumed || []).join("; ") + "."), go("Edit in Mobility needs", "explore"));
  }
  function mission(a) {
    const inv = a.investigation, ip = window.AeroShell && AeroShell.interp && AeroShell.interp(), pm = inv && inv.planner_mode, syn = a.synthesis || {}, tr = (inv && inv.trace) || [];
    const tag = (t, c) => h("span", { class: "ask-tag ask-tag-" + c }, t), row = (n, t, tg, d) => h("li", {}, h("b", {}, n + ". " + t + " "), tg, h("div", { class: "ask-note" }, d));
    const tools = tr.filter(x => x.tool !== "planner" && x.tool !== "rules"), llm = tr.filter(x => x.llm_call).length;
    const live = Array.isArray(syn.valid_points);
    const rows = [
      row(1, "Understanding your question", ip && ip.source === "gemini" ? tag("Gemini", "live") : tag("keyword reading", "off"), ip && ip.source === "gemini" ? "Model-read fields: " + ((ip.used || []).join(", ") || "none accepted") : "Location and numbers were read by keyword matching" + (ip && ip.note ? " (" + ip.note + ")" : "") + (window.AeroLive && AeroLive.on ? "." : "; the model is off in this session.")),
      row(2, "Selecting analytical tools", pm ? tag(pm.kind === "offline_heuristic" ? "offline fallback" : "Gemini + LangGraph", pm.kind === "offline_heuristic" ? "off" : "live") : tag("none", "off"), pm ? pm.label + (llm ? " (" + llm + " model call" + (llm > 1 ? "s" : "") + ")" : "") : "No investigation ran for this question."),
      row(3, "Running engineering calculations", tag("deterministic", "det"), (tools.length ? tools.map(x => x.tool + (x.error ? " (error)" : "")).join(", ") : "no tool ran") + (a.suntrax && a.suntrax.energy_balance ? " · energy balance (900/600 kW fixture)" : "") + (a.affordability && a.affordability.status === "calculated" ? " · fare comparison" : "")),
      row(4, "Checking evidence", tag("deterministic", "det"), inv ? (inv.evidence_pages || []).length + " local page(s), " + (inv.official_pages || []).length + " official source(s), " + (inv.gaps || []).length + " gap(s) recorded" : "no retrieval ran"),
      row(5, "Preparing your decision brief", live ? tag("Gemini", "live") : tag("no model used", "off"), live ? "Wording written by the model from the tool results; numbers stay deterministic." : (syn.notice || syn.reason || "Template answer from tool results; no model wrote it."))];
    return h("details", { class: "ask-more ask-mission" }, h("summary", {}, "How AeroCivic reached this answer"), h("div", { class: "ask-chain" }, "Your question \u2192 Gemini interpretation \u2192 LangGraph orchestration \u2192 deterministic tools \u2192 evidence and decision intelligence \u2192 your expert review"), h("ol", { class: "ask-ul ask-steps" }, ...rows), h("div", { class: "ask-note" }, "Built from this run's recorded events; steps that did not run say so."));
  }
  function topicsOf(a) {
    const q = String(a.question || ""), inv = a.investigation || {}, t = [], add = x => { if (!t.includes(x)) t.push(x); };
    if (a.affordability) { add("Affordability"); add("Public mobility"); }
    if (a.suntrax || /kW|charging|energy|power/i.test(q)) { add("Engineering"); add("Infrastructure"); }
    if (a.suntrax || /research|experiment/i.test(q)) add("Research");
    if ((inv.official_pages || []).length || /regulat|zoning|FAA|FDOT|code|permit|approv/i.test(q)) { add("Regulation"); add("Government"); }
    if (/hospital|health|medical/i.test(q)) add("Healthcare");
    if (/flood|storm|outage|resilien|falls?|drops?/i.test(q)) add("Resilience");
    return t.length ? t : ["Infrastructure"];
  }
  function bars(rows, unit) {   /* tiny inline SVG bars: a visual of the numbers shown, nothing more */
    const mx = Math.max(...rows.map(r => r[1]), 1), W = 520, H = 28 * rows.length + 8, ns = "http://www.w3.org/2000/svg", e = (n, at) => { const x = document.createElementNS(ns, n); for (const k in at) x.setAttribute(k, at[k]); return x; }, svg = e("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": rows.map(r => r[0] + " " + r[1] + unit).join("; "), class: "ask-viz" });
    rows.forEach((r, i) => { const y = 4 + i * 28, w = Math.max(2, (W - 190) * r[1] / mx); svg.append(Object.assign(e("text", { x: 0, y: y + 16, "font-size": 12, fill: "#334155" }), { textContent: r[0] }), e("rect", { x: 150, y, width: w, height: 20, rx: 4, fill: r[2] || "#2F5D8C" }), Object.assign(e("text", { x: 156 + w, y: y + 15, "font-size": 12, fill: "#142033" }), { textContent: r[3] || (r[1] + unit) })); });
    return svg;
  }
  function plain(a) {
    const sx = a.suntrax, af = a.affordability, x = a.answer || {}, tile = (v, l) => h("div", { class: "ask-tile" }, h("b", {}, v), h("span", {}, l));
    if (sx && sx.status === "calculated") { const e0 = sx.energy_balance.at_available, e1 = sx.energy_balance.at_reduced, sc = sx.scenario;
      return dict("Infrastructure planning", sx.shortfall ? "You may need more power, not more landing pads." : `${sc.reduced_kw} kW still covers ${sc.flights_per_hour} flights per hour.`,
        sx.shortfall ? `Under your hypothetical conditions, ${sc.reduced_kw} kW would not support ${sc.flights_per_hour} flights per hour. The simplified energy model suggests about ${e1.throughput_flights_per_hour} flights per hour, ${e1.shortfall_kw} kW short.` : "On energy alone the reduced power is enough for the target.",
        [tile(e0.throughput_flights_per_hour, `flights/hour at ${e0.available_kw} kW`), tile(e1.throughput_flights_per_hour, `flights/hour at ${e1.available_kw} kW`), tile(e1.shortfall_kw + " kW", "power shortfall")],
        bars([["Target", sc.flights_per_hour, "#94A3B8"], [`At ${e0.available_kw} kW`, e0.throughput_flights_per_hour, "#2F7D5B"], [`At ${e1.available_kw} kW`, e1.throughput_flights_per_hour, sx.shortfall ? "#B7791F" : "#2F7D5B"]], " /h"),
        sx.shortfall ? "Building more landing pads would not fix a power deficit. The levers are more available power, fewer flights per hour, or a different schedule. Whether pads or chargers also limit capacity needs the full simulation." : "Energy is not the limit at this power; check pads and chargers in the full simulation.",
        [sx.next_investigation, "Run the full simulation at the reduced power to see whether pads or chargers limit capacity first.", "Plan experiment E6 to measure the real available power."],
        [sx.determination, "Inputs are hypothetical, taken from your question; SunTrax has not published its electrical supply."]); }
    if (af && af.status === "calculated") { const sv = af.savings_round_trip_usd || [];
      return dict("Affordability", sv.length ? `An air taxi round trip would cost about $${sv[0]} to $${sv[1]} less than a cab.` : af.headline, af.headline,
        [tile("$" + af.air_round_trip[0], "air taxi, round trip"), tile("$" + af.cab_round_trip[0] + (af.cab_round_trip[1] !== af.cab_round_trip[0] ? "-" + af.cab_round_trip[1] : ""), "cab, round trip"), tile(sv.length ? "$" + sv[0] + "-" + sv[1] : "n/a", "saved per round trip")],
        bars([["Air taxi", af.air_round_trip[1], "#2F7D5B", "$" + af.air_round_trip[1]], ["Cab (low)", af.cab_round_trip[0], "#94A3B8", "$" + af.cab_round_trip[0]], ["Cab (high)", af.cab_round_trip[1], "#64748B", "$" + af.cab_round_trip[1]]], ""),
        "On the fares you gave the air taxi is cheaper. Whether students can afford it depends on a budget you have not stated, and on a landing site being possible near campus.",
        ["Look for a conceptual landing site near campus in Explore.", "Change the fares or add a student budget in Mobility needs.", "Ask the local authority and the FAA whether such a site could be permitted (Coordinate)."],
        (af.assumed || []).slice(0, 3).concat([af.determination || "Not a fare recommendation."])); }
    const first = String(x.headline || "").split(/(?<=\.)\s/);
    return dict("Answer", first[0] || "No calculation was possible from this question.", first.slice(1).join(" "), [], null, (x.implications || []).slice(0, 2).map(i => i.text || String(i)).join(" "), (x.next_actions || []).slice(0, 3), [x.basis || "Offline tools only; nothing here is an approval."].concat((x.missing_inputs || []).length ? ["Not calculated: missing " + x.missing_inputs.join("; ")] : []));
    function dict(tag, headline, found, tiles, viz, means, next, limits) { return { tag, headline, found, tiles, viz, means, next: next.filter(Boolean), limits: limits.filter(Boolean) }; }
  }
  function plainCard(a) {
    const p = plain(a), go = (t, k) => h("button", { type: "button", class: "ask-mini", onclick: () => { if (window.AeroWorkspace) AeroWorkspace.go(k); } }, t), ul = l => h("ul", { class: "ask-ul" }, ...l.map(t => h("li", {}, t)));
    const live = Array.isArray((a.synthesis || {}).valid_points), pmk = ((a.investigation || {}).planner_mode || {}), ntr = (((a.investigation || {}).trace) || []).length, steps = ntr ? " \u00b7 " + ntr + " recorded steps (see Advanced)" : "", plan = pmk.llm_steps ? "Gemini chose " + pmk.llm_steps + " tool step" + (pmk.llm_steps > 1 ? "s" : "") + " (LangGraph)" : "deterministic planner (LangGraph)", nh = window.AeroNova ? h("div", { class: "nova-card-h" }, h("div", { class: "nova-big" }, AeroNova.avatar("done")), h("div", {}, h("b", {}, "NOVA"), h("div", { class: "ask-note" }, "Your AI research companion"), h("div", { class: "nova-ok" }, "\u2713 " + (live ? "Analysis complete \u00b7 " + plan + " \u00b7 model-written summary" + steps : "Offline analysis complete \u00b7 no live model used" + steps)))) : "";
    return h("div", { class: "ask-sec ask-ans ask-plain" }, nh, h("div", { class: "ask-tags" }, ...topicsOf(a).map(t => h("span", { class: "ask-topic" }, t))),
      h("h3", { class: "ask-h1" }, p.headline), p.found ? h("p", {}, p.found) : "", p.tiles.length ? h("div", { class: "ask-tiles" }, ...p.tiles) : "", p.viz || "",
      p.means ? h("div", {}, h("h4", {}, "What this means for you"), h("p", {}, p.means)) : "", p.next.length ? h("div", {}, h("h4", {}, "What to do next"), ul(p.next)) : "",
      h("div", { class: "ask-note" }, h("b", {}, "Assumptions and limits: "), p.limits.join(" ")),
      h("details", { class: "ask-links" }, h("summary", { class: "ask-note" }, "Go deeper in a workspace"), ...[["Explore", "explore"], ["Design", "design"], ["Investigate", "investigate"], ["Improve", "improve"], ["Understand", "understand"], ["Coordinate", "coordinate"]].map(([t, k]) => go(t, k))));
  }
  function reportDetails(a, extra) {
    const inv = a.investigation || {}, sx = a.suntrax, geo = inv.geography || {}, sec = (t, ...k) => h("div", { class: "ask-sec" }, h("h4", {}, t), ...k), ul = l => h("ul", { class: "ask-ul" }, ...l.map(t => h("li", {}, t)));
    const go = (t, k) => h("button", { type: "button", class: "ask-mini", onclick: () => { if (window.AeroWorkspace) AeroWorkspace.go(k); } }, t), pp = a.passport;
    const dl = (t, f, c, m) => h("button", { type: "button", class: "ask-mini", disabled: A.stale ? "" : null, onclick: () => download(f, c, m) }, t);
    const official = [...(sx ? sx.verified.map(v => h("li", {}, v.text + " ", h("a", { href: v.source, target: "_blank", rel: "noopener" }, "SunTrax page"))) : []), ...(inv.official_pages || []).map(e => h("li", {}, pageLink(e.doc_id, e.page), ` ${e.scope || ""} guidance · ${e.version || ""}`))];
    return h("details", { class: "ask-report" }, h("summary", {}, h("b", {}, "Read detailed report"), h("span", { class: "ask-tags" }, ...topicsOf(a).map(t => h("span", { class: "ask-topic" }, t)))),
      h("div", { class: "ask-note" }, "Official source statements, AeroCivic calculations, hypothetical assumptions and proposed next steps are labelled separately. Nothing here is a government endorsement or a regulatory approval."),
      sec("Technical calculations and methodology", sx ? suntrax(sx) : "", a.affordability ? afford(a.affordability) : "", h("div", { class: "ask-note" }, "Calculated by AeroCivic with deterministic code from the inputs shown; see the full answer below.")),
      sec("Official sources (statements by their publishers)", official.length ? ul(official) : h("div", { class: "ask-note" }, "No official source page matched this question.")),
      sec("Jurisdiction and responsible authorities", h("div", {}, geo.applicable_local ? "Applicable local jurisdiction: " + geo.applicable_local : "Jurisdiction not resolved", h("div", { class: "ask-note" }, geo.corpus_coverage || "")), h("div", { class: "ask-note" }, "Also consult the FAA (airspace, heliport and vertiport guidance) and FDOT Aviation; see Coordinate for named actions.")),
      sec("Alternatives and decision thresholds", sx && sx.alternatives ? ul(sx.alternatives.map(x => x.option + ": " + x.effect).concat(["Energy-balance threshold: " + sx.energy_balance.at_available.required_kw + " kW for " + sx.scenario.flights_per_hour + " flights/h (hypothetical)."])) : h("div", { class: "ask-note" }, "No threshold was calculated for this question.")),
      sec("Missing evidence and uncertainty", ul([...(sx ? sx.not_stated.concat(sx.not_modelled) : []), ...((inv.gaps || []).map(g => g.detail || g.code))].slice(0, 14).concat(!sx && !(inv.gaps || []).length ? ["See the full answer below."] : []))),
      sec("Proposed experiments and validation", h("div", { class: "ask-note" }, "Experiments are proposals generated from this scenario's bottlenecks. Nothing here has been run or approved."), go("Open experiments (Coordinate)", "coordinate")),
      sec("Stakeholder coordination", h("div", {}, a.decision && a.decision.coordination ? `${a.decision.coordination.action_count} coordination actions, ${a.decision.coordination.conflict_count} conflicts noted.` : "Not generated for this question."), go("Open Coordinate", "coordinate")),
      sec("Evidence Passport and export", pp ? h("div", {}, dl("Download evidence passport (Markdown)", "aerocivic_evidence_readiness_passport.md", pp.markdown, "text/markdown"), dl("Download evidence passport (JSON)", "aerocivic_evidence_readiness_passport.json", JSON.stringify(pp, null, 1), "application/json"), h("button", { type: "button", class: "ask-mini", disabled: A.stale ? "" : null, onclick: () => { if (window.AeroShell && AeroShell.exportBrief) AeroShell.exportBrief(); } }, "Export decision briefing")) : h("div", { class: "ask-note" }, "No passport for this answer.")),
      sec("Full answer, evidence pages and trace", ...extra));
  }
  function renderAnswer(a) {
    const out = [], inv = a.investigation || {}, sc = a.scenario || {}, en = (a.engineering || {}).energy, dec = a.decision || {}, syn = a.synthesis || {};
    if (a.status === "investigation_failed") return [h("div", { class: "ask-bad" }, h("b", {}, "The investigation could not run. "), (a.errors || []).map(e => `${e.part}: ${e.error}`).join("; ") || "No detail was returned.", h("div", { class: "ask-note" }, "Nothing was retrieved or calculated. Try selecting a site on the map or a covered jurisdiction."))];
    if (a.status === "invalid_request") return [h("div", { class: "ask-bad" }, "The server rejected the request: " + a.error)];
    if (!a.investigation) return [plainCard(a), reportDetails(a, [answerFirst(a.answer) || "", h("div", { class: "ask-warn" }, h("b", {}, "Evidence gap (local regulatory text): "), ...(a.gaps || []).map(g => g.detail)), h("div", { class: "ask-note" }, "Covered jurisdictions: " + (a.covered_jurisdictions || []).join(", "))]), mission(a)];
    if (!a.answer) out.push(h("div", { class: "ask-sec" }, h("h4", {}, a.status === "evidence_found" ? "Result: regulatory evidence found" : "Result: evidence gap (abstaining)"),
      a.status === "evidence_found" ? h("div", { class: "ask-note" }, "Pages below were retrieved from captured documents. Nothing here says a project is allowed, suitable, safe or approved.") : h("div", { class: "ask-warn" }, "No local code text was captured for this place, so no local requirement is reported. Federal or state guidance listed below is guidance, not the local requirement. The calculations and tool results still apply to your scenario.")));
    const ran = section("Advanced: what actually ran (tools, steps, trace)", [h("div", { class: "ask-it" }, `Engine: ${inv.engine || "?"} · planner: ${(inv.planner_mode && inv.planner_mode.kind) || inv.planner || "?"} · steps used: ${inv.steps_used} · model calls in the investigation: ${inv.llm_calls} · stop reason: ${inv.stop_reason}` + (inv.run_id ? ` · run ${String(inv.run_id).slice(0, 8)}` : "")),
      h("div", { class: "ask-it" }, "Tools: " + ((inv.tools_run || []).join(", ") || "none")), h("div", { class: "ask-note" }, `Jurisdiction used: ${sc.jurisdiction} (${sc.location_basis}).`),
      (inv.trace || []).length ? h("details", { class: "ask-trace" }, h("summary", {}, `Recorded steps (${inv.trace.length})`), h("table", { class: "ask-tt" }, h("thead", {}, h("tr", {}, ...["#", "Step", "Tool", "Time (ms)", "Model call", "Result"].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, ...inv.trace.map(e => h("tr", {}, h("td", {}, String(e.seq)), h("td", {}, e.node), h("td", {}, e.tool || ""), h("td", {}, String(e.duration_ms)), h("td", {}, e.llm_call ? "yes" : "no"), h("td", {}, e.error ? "error: " + e.error : "ok"))))), h("div", { class: "ask-note" }, inv.trace_origin + ". Input and output fingerprints are in the exported trace.")) : "",
      (() => { const rp = (((a.engineering || {}).stress || {}).summary || {}).reproducibility; return rp ? h("details", { class: "ask-trace" }, h("summary", {}, "Reproducibility of the simulation"), h("div", { class: "ask-note" }, `Scenario fingerprint ${String(rp.spec_digest || "").slice(0, 12)} · engine ${String(rp.engine_digest || "").slice(0, 12)} · result ${String(rp.result_digest || "").slice(0, 12)} · ${rp.total_runs != null ? rp.total_runs + " runs" : ""} · seeds ${(rp.seeds || []).join(", ")} + held-out ${(rp.heldout_seeds || []).join(", ")} · Python ${rp.python || "?"}. The same inputs on the same engine reproduce the same result.`)) : ""; })()]);
    const calc = [];
    if (en) { const pk = en.peak || {}; calc.push(item("calculated", h("b", {}, `${pk.total_peak_kw} kW`), ` estimated peak charging demand (${(en.inputs || {}).chargers} chargers × ${(en.inputs || {}).charger_kw} kW, all at once). Illustrative maximum, not site capacity.`)); if (en.fdot_planning_baseline) calc.push(item("calculated", `FDOT planning figure: at least ${en.fdot_planning_baseline.kw} kW per vertiport; this scenario ${en.fdot_planning_baseline.exceeds ? "is above" : "is below"} it. A planning statement, not a requirement.`)); }
    for (const f of ((dec.impact || {}).findings || [])) calc.push(item("calculated", h("b", {}, f.issue + ": "), (f.changes || []).map(c => `${c.change} ${c.from_} → ${c.to}`).join(", ") + ". " + (f.why_it_matters || ""), h("span", { class: "ask-note" }, " Stakeholders: " + (f.stakeholders || []).join(", "))));
    if (!dec.impact) calc.push(h("div", { class: "ask-note" }, "No before/after comparison yet. Change a setting on the map after setting a baseline to see decision impacts."));
    for (const t of inv.tool_findings || []) calc.push(item("calculated", `Tool result: ${t.tool}`, h("span", { class: "ask-note" }, ` (${t.origin || "tool"})`)));
    out.push(section("Engineering and decision findings", calc));
    out.push(section("Regulatory evidence (click to open the source page)", (inv.evidence_pages || []).map(e => { const row = h("div", { class: "ask-it" }, chipb("retrieved"), pageLink(e.doc_id, e.page), h("div", { class: "ask-note" }, e.text.slice(0, 240) + (e.text.length > 240 ? " …" : ""))); return row; }), "No regulatory pages retrieved."));
    out.push(section("Federal and state guidance (FAA, FDOT, NASA; not local code)", (inv.official_pages || []).map(e => h("div", { class: "ask-it" }, chipb("retrieved"), pageLink(e.doc_id, e.page), h("span", { class: "ask-note" }, ` ${e.scope || ""} guidance · ${e.version || ""}`), h("div", { class: "ask-note" }, e.text.slice(0, 240) + (e.text.length > 240 ? " …" : "")))), "No federal or state guidance pages matched this question."));
    const sy = [], st = synthState(syn); if (st) sy.push(st);
    for (const p of syn.valid_points || []) sy.push(item("model_synthesized", h("b", {}, `[${p.stakeholder}] `), p.text, (p.review_flags || []).length ? h("div", { class: "ask-warn" }, "Review flag: ", (p.review_flags || []).map(f => f.flag.replace(/_/g, " ") + " (" + f.detail + ")").join("; ")) : "", h("div", { class: "ask-note" }, "Cites: ", ...(p.cites || []).flatMap(c => c.kind === "page" ? [pageLink(c.doc_id, c.page, c.quote), " "] : [h("span", {}, c.kind === "tool" ? `tool ${c.tool}=${c.value} ` : `source ${c.id} `)]))));
    if ((syn.dropped || []).length) sy.push(h("div", { class: "ask-note" }, `${syn.dropped.length} model point(s) were removed by the checks (${[...new Set(syn.dropped.map(d => d.reason))].slice(0, 3).join("; ")}).`));
    if (syn.status === "live_generated") sy.push(h("div", { class: "ask-note" }, `Provider: ${syn.provider}, model ${syn.model}. Cost upper bound $${(+syn.cost_upper_bound_usd || 0).toFixed(4)}. ${syn.notice}`));
    if ((syn.valid_points || []).length) sy.push(h("div", { class: "ask-warn" }, "Model-written points: quotations and numbers were checked against the results above; whether the wording means the same as the source (meaning) is not checked, and no person has reviewed them."));
    out.push(section("Model-written points", sy));
    const miss = []; for (const g of inv.gaps || []) miss.push(item("gap", `${g.code}: ${typeof g.detail === "string" ? g.detail : JSON.stringify(g.detail)}`)); if (en) for (const m of en.missing || []) miss.push(item("gap", m));
    out.push(section("Missing evidence and inputs", miss));
    const ext = [item("external_verification", ((en || {}).grid || {}).statement || "Utility capacity, engineering design and regulatory determinations require the responsible professionals."), item("external_verification", "A human planner must review every item here before it is relied on.")];
    out.push(section("Needs external verification", ext));
    const nx = ((dec.coordination || {}).next_actions || []).slice(0, 8).map(x => item("suggested", x.action + " ", h("span", { class: "ask-note" }, `(${x.issue}; ask: ${(x.suggested_categories || []).join(", ") || "n/a"})`)));
    out.push(section(`Next actions${(dec.coordination || {}).action_count ? ` (${(dec.coordination || {}).action_count} total in the coordination plan)` : ""}`, nx));
    if (a.errors && a.errors.length) out.push(section("Parts that could not be computed", a.errors.map(e => item("gap", `${e.part}: ${e.error}`))));
    if (!a.answer) { out.push(ran); return out; }
    const regFound = (a.answer.regulatory || {}).state === "found";
    const pm = inv.planner_mode, how = pm ? h("div", { class: "ask-note ask-how", role: "status" }, h("b", {}, "How this was produced: "), pm.label + (pm.llm_steps ? ` (${pm.llm_steps} model step${pm.llm_steps > 1 ? "s" : ""})` : "") + (pm.degraded ? ` · fallback reason: ${pm.degraded.reason}` : "") + ". Numbers come from deterministic tools.") : "";
    const x = a.answer, first = String(x.headline || "").split(/(?<=\.)\s/)[0], pts = ((a.synthesis || {}).valid_points || []).slice(0, 2), go = (t, k) => h("button", { type: "button", class: "ask-go ask-mini", onclick: () => { if (window.AeroWorkspace) AeroWorkspace.go(k); } }, t);
    const af = a.affordability, sxc = a.suntrax ? suntrax(a.suntrax) : null, afc = sxc || (af ? afford(af) : null);
    const brief = h("div", { class: "ask-sec ask-ans ask-brief" }, afc || "", afc ? "" : h("p", { class: "ask-head" }, first), ...pts.map(p => h("p", {}, h("b", {}, `[${p.stakeholder}] `), p.text)),
      h("div", { class: "ask-note" }, [(x.missing_inputs || []).length ? "Some inputs are missing" : "Inputs complete", x.regulatory.state === "found" ? "local text found" : "no local regulatory text captured", Array.isArray((a.synthesis || {}).valid_points) ? "Gemini points checked" : "no model used"].join(" · ")),
      h("div", {}, go("See where it breaks", "investigate"), go("Open AI Mission Control", "coordinate")));
    return [plainCard(a), reportDetails(a, [answerFirst(a.answer), ...out, h("details", { class: "ask-more" }, h("summary", {}, "Advanced"), ran)]), mission(a)];
  }
  async function ask() {
    A.q = (panel.querySelector("textarea") || { value: A.q }).value; if (!A.q.trim() || A.busy) return;
    const body = scenario(), key = keyOf(), my = ++A.seq; A.busy = true; A.err = null; render();
    try { const a = await post("/api/lab/answer", body); if (my !== A.seq) return; A.ans = a; A.ansKey = key; A.ansBody = body; }
    catch (e) { if (my !== A.seq) return; A.err = e && e.name === "TypeError" ? { kind: "offline", msg: "Cannot reach the AeroCivic server. Check the connection; nothing was sent to a model." } : /429|too many|rate/i.test(e.message) ? { kind: "rate", msg: "Too many requests right now. Wait a moment and try again." } : { kind: "error", msg: e.message }; }
    finally { if (my === A.seq) { A.busy = false; render(); } }
  }
  function novaView() {   /* NOVA and PIP only mirror real state: request in flight, answer present, evidence gap, error */
    const a = A.ans, calc = a && ((a.suntrax && a.suntrax.status === "calculated") || (a.affordability && a.affordability.status === "calculated"));
    let st = "idle", say = "What would you like to investigate today?";
    if (A.busy) { st = "working"; say = "I'm investigating: running the analytical tools and checking the numbers."; }
    else if (A.err) { st = "missing"; say = "I couldn't finish that one. " + A.err.msg; }
    else if (a && a.status === "invalid_request") { st = "missing"; say = "I couldn't read that question: " + (a.error || "invalid request") + "."; }
    else if (a && !calc && (a.status === "evidence_gap" || ((a.answer || {}).missing_inputs || []).length)) { st = "missing"; say = "We need more information before drawing a conclusion."; }
    else if (a) { st = "done"; const gov = topicsOf(a).some(t => t === "Government" || t === "Regulation"), live = Array.isArray((a.synthesis || {}).valid_points);
      say = "Here's what I discovered and what it means for you." + (gov ? " I've included a detailed planning and evidence report." : "") + (live ? "" : " I used our offline analytical tools for this investigation; no live AI model wrote it."); }
    return { av: AeroNova.avatar(st), st, say };
  }
  function render() {
    if (!A.open) return; const cur = keyOf(); A.stale = !!(A.ans && A.ansKey !== cur);
    const ta = panel.querySelector("textarea"); if (ta) A.q = ta.value;
    const sc = scenario(); const nv = window.AeroNova ? novaView() : null, head = h("div", { class: "ask-h" }, nv ? h("div", { class: "nova-wrap" }, h("div", { class: "nova-av" }, nv.av), h("div", { class: "nova-t" }, h("b", {}, "NOVA \u00b7 Your AI Research Companion"), h("span", {}, "evidence-grounded, no approvals. Do not enter personal information."))) : h("b", {}, "Ask AeroCivic"), nv ? "" : h("span", { class: "ask-note", style: "color:#cfe0f5" }, "evidence-grounded, no approvals. Do not enter personal information."), h("button", { class: "ask-x", "aria-label": "Close", onclick: () => toggle(false) }, "×"));
    const scl = h("div", { class: "ask-sc", "aria-live": "polite" }, h("b", {}, "Current scenario: "), describe(sc), S.base && S.base.a ? ` · baseline: ${S.base.a.pads} pad(s), ${S.base.a.charging_units} unit(s)` : " · no baseline set");
    const input = h("div", { class: "ask-in" }, h("textarea", { "aria-label": "Your planning question", placeholder: "e.g. What changes if we install eight chargers? Who do we need to coordinate with first?" }, A.q), h("button", { class: "ask-btn", disabled: A.busy ? "" : null, onclick: ask }, A.busy ? "Working…" : A.ans ? "Ask with current scenario" : "Ask"));
    if (A.ans && A.ans.passport) input.append(h("button", { class: "ask-btn alt", disabled: A.stale ? "" : null, title: A.stale ? "Ask again first: this answer is for an earlier scenario" : "", onclick: () => download("aerocivic_evidence_readiness_passport.md", A.ans.passport.markdown, "text/markdown") }, "Passport (Markdown)"), h("button", { class: "ask-btn alt", disabled: A.stale ? "" : null, onclick: () => download("aerocivic_evidence_readiness_passport.json", JSON.stringify(A.ans.passport, null, 1), "application/json") }, "Passport (JSON)"));
    const body = h("div", { class: "ask-body" + (A.stale ? " stale" : ""), "aria-live": "polite", "aria-busy": String(A.busy) });
    if (A.busy) body.append(h("div", { class: "ask-note" }, "Running the deterministic investigation and calculations on the server. A model is used only if the server has it switched on, and the result will say so."));
    if (A.err) body.append(h("div", { class: "ask-bad" }, h("b", {}, { offline: "Offline. ", rate: "Rate limited. ", error: "Error. " }[A.err.kind]), A.err.msg));
    if (A.ans && A.stale) body.prepend(h("div", { class: "ask-warn", role: "alert" }, h("b", {}, "Out of date. "), `This answer was for: ${describe(A.ansBody)}. The scenario is now: ${describe(sc)}. The figures below do not describe the current scenario.`, h("div", {}, h("button", { class: "ask-btn", onclick: ask }, "Re-ask with the current scenario"))));
    if (A.ans) { const secs = renderAnswer(A.ans); if (A.stale) secs.forEach(x => { if (x.classList.contains("ask-sec")) x.setAttribute("aria-hidden", "true"); }); body.append(...secs); } else if (!A.busy && !A.err) body.append(h("div", { class: "ask-note" }, "Pick a site on the map, set pads and charging units, then ask. If a place has no captured regulations, the answer says so instead of guessing."));
    const say = nv ? h("div", { class: "nova-say", role: "status", "aria-live": "polite" }, AeroNova.pip(nv.st === "working" ? "working" : nv.st === "done" ? "done" : "idle"), h("span", {}, nv.say), h("button", { type: "button", class: "nova-opt", "aria-pressed": String(!!A.still), title: "Turn the small animations on or off", onclick: () => { A.still = !A.still; render(); } }, A.still ? "Motion off" : "Motion on")) : "";
    if (nv && panel.classList && panel.classList.toggle) { panel.classList.toggle("nova-m", !A.still); panel.classList.toggle("nova-still", !!A.still); }
    if (panel.classList && panel.classList.toggle) panel.classList.toggle("has-ans", !!A.ans);
    const grip = h("div", { class: "ask-grip", role: "separator", "aria-orientation": "vertical", "aria-label": "Resize companion panel", title: "Drag to resize", tabindex: "0" });
    if (grip.addEventListener) { grip.addEventListener("pointerdown", e => { e.preventDefault(); grip.classList.add("on"); const mv = ev => { const w = Math.max(340, Math.min(900, window.innerWidth - 28, window.innerWidth - 14 - ev.clientX)); if (panel.style && panel.style.setProperty) panel.style.setProperty("--ask-w", w + "px"); A.w = w; }, up = () => { grip.classList.remove("on"); document.removeEventListener("pointermove", mv); document.removeEventListener("pointerup", up); }; document.addEventListener("pointermove", mv); document.addEventListener("pointerup", up); });
    grip.addEventListener("keydown", e => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { const w = Math.max(340, Math.min(900, (A.w || 470) + (e.key === "ArrowLeft" ? 30 : -30))); A.w = w; panel.style.setProperty("--ask-w", w + "px"); } }); }
    panel.replaceChildren(head, say, scl, input, body, grip);
  }
  let last = ""; setInterval(() => { if (!A.open) return; const k = keyOf() + A.busy + (A.ans ? 1 : 0); if (k !== last) { last = k; const ta = panel.querySelector("textarea"), pos = ta ? ta.selectionStart : 0, had = document.activeElement === ta; render(); if (had) { const t = panel.querySelector("textarea"); t.focus(); try { t.setSelectionRange(pos, pos); } catch (e) { } } } }, 400);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && A.open) toggle(false); });
  root.append(css, btn, panel); document.body.append(root); window.AeroAsk = { run: q => { toggle(true); A.q = String(q || ""); const ta = panel.querySelector("textarea"); if (ta) ta.value = A.q; ask(); }, state: A, scenario, keyOf, render, ask, open: () => toggle(true), prefill: q => { toggle(true); A.q = String(q || ""); const ta = panel.querySelector("textarea"); if (ta) { ta.value = A.q; ta.focus(); } } };
})();

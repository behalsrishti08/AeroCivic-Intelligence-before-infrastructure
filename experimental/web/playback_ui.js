/* Operational replay (native, no library). Replays ONE simulated run recorded by the engine (POST /api/lab/playback). Nothing is animated from invented data: every frame and event comes from the simulation,
   and the totals are reconciled against the run's own summary and shown. Synthetic simulation, not measured operations. */
(function () {
  if (typeof document === "undefined" || typeof h !== "function" || typeof post !== "function") return;
  const P = window.AeroPlayback = {};
  const css = h("style", {}, `
.pb{--pb-ink:#17212f;--pb-mute:#556275;--pb-line:#d8e0ea}.pb .pb-row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end;margin:6px 0}.pb label{display:flex;flex-direction:column;font-size:12px;color:var(--pb-mute);gap:3px}
.pb select{font:inherit;padding:6px 8px;border:1px solid #9fb0c4;border-radius:6px;max-width:100%}.pb .pb-bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:10px 0}
.pb button{font:600 13px system-ui;border:1px solid #1b5fa6;background:#fff;color:#1b5fa6;border-radius:7px;padding:6px 12px;cursor:pointer}.pb button.pb-primary{background:#1b5fa6;color:#fff}.pb button:focus-visible,.pb select:focus-visible,.pb input:focus-visible{outline:3px solid #134074;outline-offset:2px}
.pb input[type=range]{flex:1;min-width:160px}.pb .pb-clock{font:650 20px system-ui;font-variant-numeric:tabular-nums;min-width:96px}
.pb .pb-count{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:8px;margin:8px 0}.pb .pb-count div{border:1px solid var(--pb-line);border-radius:9px;padding:6px 10px}.pb .pb-count b{display:block;font:650 22px system-ui;font-variant-numeric:tabular-nums}.pb .pb-count span{font-size:12px;color:var(--pb-mute)}
.pb .pb-phase{margin:4px 0;padding:6px 10px;border-radius:8px;background:#f4f7fb;font-size:13px}.pb .pb-phase.out{background:#fff3e0}.pb .pb-phase.lim{background:#fdeaea}
.pb svg{width:100%;height:auto;display:block;background:#fff;border:1px solid var(--pb-line);border-radius:9px}.pb .pb-leg{display:flex;gap:12px;flex-wrap:wrap;font-size:12px;color:var(--pb-mute);margin:6px 0}.pb .pb-leg i{display:inline-block;width:12px;height:12px;border-radius:2px;margin-right:4px;vertical-align:-2px}
.pb .pb-read{font-size:12px;color:#17212f;min-height:16px;margin:2px 0 8px;font-variant-numeric:tabular-nums}.pb .pb-sum{border:1px solid var(--pb-line);border-radius:9px;padding:8px 12px;margin:6px 0;background:#f8fafc}.pb details.pb-tech{margin:8px 0}.pb details.pb-tech>summary{cursor:pointer;font-weight:600;font-size:13px}
.pb .pb-log{max-height:200px;overflow:auto;border:1px solid var(--pb-line);border-radius:9px;font-size:12.5px;margin:6px 0}.pb .pb-log div{padding:3px 9px;border-bottom:1px solid #eef2f6;cursor:pointer;display:flex;gap:10px}.pb .pb-log div.now{background:#e8f1fb;font-weight:600}.pb .pb-log div.fut{color:#98a4b3}.pb .pb-log b{min-width:52px;font-variant-numeric:tabular-nums}
.pb table{border-collapse:collapse;font-size:12.5px;width:100%}.pb td,.pb th{border-bottom:1px solid var(--pb-line);padding:4px 6px;text-align:left}.pb .ok{color:#17663f}.pb .bad{color:#a33a3a;font-weight:600}.pb .pb-note{font-size:12px;color:var(--pb-mute);margin:6px 0}
@media (prefers-reduced-motion:reduce){.pb *{transition:none!important}}`);
  if (!document.getElementById("pb-css")) { css.id = "pb-css"; document.head.append(css); }
  const COL = { wait_pad: "#c8d0da", wait_chg: "#e0a526", charge: "#1b5fa6", done: "#e7f2ea" };
  const KIND = { arrive: "arrives", pad_in: "takes a pad", start: "starts charging", pause: "charging paused", resume: "charging resumes", finish: "finishes charging", disruption_start: "Grid outage begins", disruption_end: "Grid outage ends" };
  const f1 = x => (Math.round(x * 10) / 10).toLocaleString();

  /* Time-series chart with labelled axes, units, gridlines, outage band, legend and a hover/keyboard readout (bug e3/e11: the power strip had no axes or units). */
  const NS = "http://www.w3.org/2000/svg";
  const el = (n, a) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); return e; };
  const nice = m => { const p = Math.pow(10, Math.floor(Math.log10(Math.max(m, 1e-9)))), r = m / p; return (r <= 1 ? 1 : r <= 2 ? 2 : r <= 5 ? 5 : 10) * p; };
  function chart(o) {   /* o: {F, T, W, H, title, xlab, left:{label,unit,max,series:[{fn,col,dash,label}]}, right?:{...}, band:[t0,t1], readout(f)->text} */
    const W = o.W, H = o.H, L = 52, R = o.right ? 52 : 12, TP = 8, B = 30, pw = W - L - R, ph = H - TP - B, x = t => L + pw * t / o.T;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": o.title }), g = el("g", { "font-size": 10, fill: "#556275" });
    if (o.band) svg.append(el("rect", { x: x(o.band[0]), y: TP, width: Math.max(0, x(Math.min(o.T, o.band[1])) - x(o.band[0])), height: ph, fill: "#fff3e0" }));
    const axis = (side, ax) => { const mx = nice(ax.max), y = v => TP + ph - ph * v / mx;
      for (let i = 0; i <= 4; i++) { const v = mx * i / 4, yy = y(v); if (side === "l") svg.append(el("line", { x1: L, x2: L + pw, y1: yy, y2: yy, stroke: "#eef2f6" }));
        const t = el("text", { x: side === "l" ? L - 4 : L + pw + 4, y: yy + 3, "text-anchor": side === "l" ? "end" : "start" }); t.textContent = Math.round(v).toLocaleString("en-US"); g.append(t); }
      const lt = el("text", { x: 0, y: 0, "text-anchor": "middle", transform: `translate(${side === "l" ? 11 : W - 6},${TP + ph / 2}) rotate(-90)` }); lt.textContent = `${ax.label} (${ax.unit})`; g.append(lt);
      for (const s of ax.series) { let d = ""; o.F.forEach((f, k) => { d += (k ? "L" : "M") + x(f.t).toFixed(1) + " " + y(Math.max(0, s.fn(f))).toFixed(1); }); svg.append(el("path", { d, fill: "none", stroke: s.col, "stroke-width": 1.7, ...(s.dash ? { "stroke-dasharray": s.dash } : {}) })); } };
    axis("l", o.left); if (o.right) axis("r", o.right);
    const xm = nice(o.T / 6); for (let t = 0; t <= o.T + 1e-9; t += xm) { const tx = el("text", { x: x(t), y: TP + ph + 13, "text-anchor": "middle" }); tx.textContent = Math.round(t); g.append(tx); g.append(el("line", { x1: x(t), x2: x(t), y1: TP + ph, y2: TP + ph + 3, stroke: "#9fb0c4" })); }
    const xl = el("text", { x: L + pw / 2, y: H - 3, "text-anchor": "middle" }); xl.textContent = o.xlab; g.append(xl);
    svg.append(el("line", { x1: L, x2: L + pw, y1: TP + ph, y2: TP + ph, stroke: "#9fb0c4" }), el("line", { x1: L, x2: L, y1: TP, y2: TP + ph, stroke: "#9fb0c4" }), g);
    const head = el("rect", { y: TP, width: 1.5, height: ph, fill: "#a33a3a" }); svg.append(head);
    const read = h("div", { class: "pb-read", role: "status", "aria-live": "off" });
    const at = vx => { let lo = 0, hi = o.F.length - 1; const t = (vx - L) / pw * o.T; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (o.F[m].t <= t) lo = m; else hi = m - 1; } return lo; };
    svg.addEventListener("mousemove", ev => { const b = svg.getBoundingClientRect(), vx = (ev.clientX - b.left) * W / b.width; if (vx < L || vx > L + pw) return; const f = o.F[at(vx)]; read.textContent = `Minute ${f1(f.t)}: ` + o.readout(f); });
    svg.addEventListener("mouseleave", () => { read.textContent = ""; });
    const legend = h("div", { class: "pb-leg" }, ...[...o.left.series, ...(o.right ? o.right.series : [])].map(s => h("span", {}, h("i", { style: `background:${s.col}` + (s.dash ? ";background:repeating-linear-gradient(90deg," + s.col + " 0 4px,transparent 4px 7px)" : "") }), s.label)), o.band ? h("span", {}, h("i", { style: "background:#fff3e0;border:1px solid #e8c88a" }), "Grid outage") : "");
    return { svg, head, x, legend, read, set: f => { read.textContent = `Minute ${f1(f.t)}: ` + o.readout(f); } };
  }

  /* panel({ payload, rows, alts, scenarioChanged }) -> element. rows: breaking-point rows ({condition,label,severity}); alts: alternatives ({id,description,changes,outcome}). */
  P.panel = function (o) {
    const root = h("div", { class: "pb" }), st = { data: null, i: 0, playing: false, speed: 20, busy: false, err: null }; let timer = null, last = 0, seq = 0;
    const rows = (o.rows || []).slice(); const pick = rows.find(r => r.severity !== "met") || rows[0];
    if (!pick) return h("p", { class: "qi-note" }, "No tested conditions to replay.");
    const cond = h("select", { id: "pb-cond", "aria-label": "Condition to replay" }, ...rows.map(r => h("option", { value: r.condition, selected: r === pick }, `${r.label}${r.severity === "met" ? " (met the rule)" : ""}`)));
    const alts = (o.alts || []).filter(a => a.changes && Object.keys(a.changes).length);
    const des = h("select", { id: "pb-design", "aria-label": "Design to replay" }, h("option", { value: "-1" }, "My design as configured"), ...alts.map((a, k) => h("option", { value: String(k) }, "Alternative: " + a.description)));
    const info = h("div", { class: "pb-note", role: "status" });
    const view = h("div", {});
    root.append(h("p", { class: "qi-sub" }, "Watch one simulated run: arrivals, waiting, charging, outage and recovery. Every frame is recorded by the simulation; nothing is drawn from made-up data."),
      h("div", { class: "pb-row" }, h("label", {}, "Condition", cond), h("label", {}, "Design", des)), info, view);

    function stop() { st.playing = false; st.tm = null; if (timer) { cancelAnimationFrame(timer); timer = null; } }
    function frameAt(tm) { const F = st.data.frames; let lo = 0, hi = F.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (F[m].t <= tm + 1e-9) lo = m; else hi = m - 1; } return lo; }
    async function load() {
      const my = ++seq; stop(); st.busy = true; st.err = null; info.textContent = "Replaying the simulation on the server…";
      const body = Object.assign({}, o.payload, { condition: cond.value, seed: 0 }), k = +des.value; if (k >= 0) body.changes = alts[k].changes;
      try { const d = await post("/api/lab/playback", body); if (my !== seq) return; st.data = d; st.i = 0; info.textContent = ""; }
      catch (e) { if (my !== seq) return; st.err = e.message || String(e); st.data = null; info.textContent = ""; }
      st.busy = false; build();
    }
    function tick(ts) {
      if (!st.playing) return; if (!root.isConnected) return stop();
      const F = st.data.frames, dt = Math.min(0.25, (ts - last) / 1000); last = ts; st.tm = Math.max(st.tm == null ? F[st.i].t : st.tm, F[st.i].t) + dt * st.speed;    /* continuous simulated clock: a frame is several minutes long, so time must accumulate between frames */
      if (st.tm >= F[F.length - 1].t) { st.i = F.length - 1; st.tm = null; stop(); update(); return; }
      st.i = Math.max(st.i, frameAt(st.tm)); update(); timer = requestAnimationFrame(tick);
    }
    const play = () => { if (!st.data) return; if (st.i >= st.data.frames.length - 1) st.i = 0; st.tm = st.data.frames[st.i].t; st.playing = true; last = performance.now(); timer = requestAnimationFrame(tick); update(); };

    let ui = {};
    function build() {
      view.replaceChildren();
      if (st.err) { view.append(h("p", { class: "qi-note qi-limit", role: "alert" }, "The replay could not be produced: " + st.err)); return; }
      const d = st.data, F = d.frames, n = d.fleet.length, T = F[F.length - 1].t + d.dt_min;
      const L = 38, W = 760, rowH = 13, top = 6, H = top + n * rowH + 6, x = t => L + (W - L - 6) * t / T, state = {};
      for (const a of d.fleet) state[a.aircraft] = F.map(() => "");
      F.forEach((f, k) => { for (const i of f.waiting_for_pad) state[i][k] = "wait_pad"; for (const i of f.on_pad_waiting) state[i][k] = "wait_chg"; for (const i of Object.keys(f.charging)) state[i][k] = "charge"; });
      const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg"); svg.setAttribute("viewBox", `0 0 ${W} ${H}`); svg.setAttribute("role", "img");
      svg.setAttribute("aria-label", `Timeline of ${n} simulated aircraft: waiting for a pad, waiting for a charger or power, and charging, with the grid outage shaded. The event log below gives the same information as text.`);
      const rect = (X, Y, w, hh, fill, op) => { const r = document.createElementNS(svg.namespaceURI, "rect"); r.setAttribute("x", X); r.setAttribute("y", Y); r.setAttribute("width", Math.max(0.6, w)); r.setAttribute("height", hh); r.setAttribute("fill", fill); if (op) r.setAttribute("opacity", op); svg.append(r); return r; };
      rect(x(d.disruption.start_min), 0, x(Math.min(T, d.disruption.end_min)) - x(d.disruption.start_min), H, "#fff3e0");
      d.fleet.forEach((a, r) => {
        const y = top + r * rowH, tx = document.createElementNS(svg.namespaceURI, "text"); tx.setAttribute("x", 2); tx.setAttribute("y", y + 9); tx.setAttribute("font-size", 9); tx.setAttribute("fill", "#556275"); tx.textContent = "AC-" + String(a.aircraft + 1).padStart(2, "0"); svg.append(tx);
        let k = 0; const s = state[a.aircraft]; while (k < F.length) { let e = k; while (e + 1 < F.length && s[e + 1] === s[k]) e++; if (s[k]) rect(x(F[k].t), y + 1, x(F[e].t + d.dt_min) - x(F[k].t), rowH - 3, COL[s[k]]); k = e + 1; }
        if (a.finish_min != null) rect(x(a.finish_min), y + 1, 2, rowH - 3, "#17663f");
      });
      ui.head = rect(x(0), 0, 1.5, H, "#a33a3a"); ui.x = x; ui.T = T; ui.L = L; ui.W = W;
      svg.addEventListener("click", ev => { const b = svg.getBoundingClientRect(), vx = (ev.clientX - b.left) * W / b.width; if (vx < L) return; stop(); st.i = frameAt((vx - L) / (W - L - 6) * T); update(); });
      // aircraft flow (what the planner asks first: how many wait, charge, finish, and when the queue clears) and power/storage, both with axes and units
      const waitN = f => f.waiting_for_pad.length + f.on_pad_waiting.length, chgN = f => Object.keys(f.charging).length;
      const flow = chart({ F, T, W, H: 170, title: "Aircraft waiting, charging and completed over simulated time", xlab: "Simulated time (minutes)", band: [d.disruption.start_min, d.disruption.end_min],
        left: { label: "Aircraft", unit: "count", max: Math.max(n, 1), series: [{ fn: waitN, col: "#e0a526", label: "Waiting (for a pad, a charger or power)" }, { fn: chgN, col: "#1b5fa6", label: "Charging" }, { fn: f => f.completed, col: "#17663f", dash: "5 3", label: "Completed (cumulative)" }] },
        readout: f => `${waitN(f)} waiting, ${chgN(f)} charging, ${f.completed} completed` + (d.design.pads != null ? `, pads in use ${f.pads_used} of ${d.design.pads}` : "") });
      const maxkw = Math.max(1, ...F.map(f => Math.max(f.grid_cap_kw, f.grid_kw + f.storage_kw))), maxe = Math.max(...F.map(f => f.storage_kwh)), hasStore = maxe > 0;
      const pw = chart({ F, T, W, H: 160, title: "Grid power available and power delivered to aircraft (kW), and storage energy (kWh), over simulated time", xlab: "Simulated time (minutes)", band: [d.disruption.start_min, d.disruption.end_min],
        left: { label: "Power", unit: "kW", max: maxkw, series: [{ fn: f => f.grid_cap_kw, col: "#7a8797", dash: "4 3", label: "Grid power available (kW)" }, { fn: f => f.grid_kw + f.storage_kw, col: "#1b5fa6", label: "Power delivered, grid + storage (kW)" }] },
        right: hasStore ? { label: "Storage", unit: "kWh", max: maxe, series: [{ fn: f => f.storage_kwh, col: "#17663f", dash: "1 2", label: "Storage energy left (kWh, right axis)" }] } : null,
        readout: f => `grid available ${Math.round(f.grid_cap_kw).toLocaleString()} kW, delivered ${Math.round(f.grid_kw + f.storage_kw).toLocaleString()} kW` + (hasStore ? `, storage ${Math.round(f.storage_kwh).toLocaleString()} kWh left` : "") });
      ui.head2 = pw.head; ui.head3 = flow.head; ui.x2 = pw.x; ui.x3 = flow.x; ui.charts = [flow, pw];
      // flow summary: peak queue, utilisation, recovery after the outage (all derived from the recorded frames)
      const peakQ = Math.max(...F.map(waitN)), tPeak = F[F.findIndex(f => waitN(f) === peakQ)].t, ch = d.design.chargers, busyCh = F.reduce((q, f) => q + chgN(f), 0) / (F.length * Math.max(1, ch)),
        busyPad = d.design.pads == null ? null : F.reduce((q, f) => q + f.pads_used, 0) / (F.length * Math.max(1, d.design.pads)), rk = F.findIndex(f => f.t >= d.disruption.end_min && waitN(f) === 0),
        recov = rk < 0 ? "the queue never cleared before the end of the run" : `the queue cleared at minute ${f1(F[rk].t)} (${f1(Math.max(0, F[rk].t - d.disruption.end_min))} min after the outage ended)`;
      const bind = busyPad != null && busyPad >= busyCh ? "pads" : "chargers or power";
      const flowSum = h("div", { class: "pb-sum" }, h("p", { class: "qi-answer" }, `${d.summary.completed} of ${d.summary.of} aircraft completed. Up to ${peakQ} aircraft were waiting at once (minute ${f1(tPeak)}); ${recov}.`),
        h("p", { class: "pb-note" }, `Utilisation: pads occupied ${busyPad == null ? "n/a (unlimited)" : Math.round(100 * busyPad) + "%"} of the time, chargers charging ${Math.round(100 * busyCh)}%. ` + (busyPad != null && busyPad > 0.85 && busyCh < 0.6 ? `Pads are close to fully used while chargers sit idle: in this model an aircraft charges on its pad, so ${bind} set the pace, not the number of chargers.` : "")));
      ui.rng = h("input", { type: "range", min: 0, max: F.length - 1, value: 0, "aria-label": "Simulation time", oninput: e => { stop(); st.i = +e.target.value; update(); } });
      ui.clock = h("span", { class: "pb-clock", "aria-live": "off" }); ui.playb = h("button", { class: "pb-primary", onclick: () => st.playing ? (stop(), update()) : play() }, "Play");
      const sp = h("select", { "aria-label": "Speed", onchange: e => { st.speed = +e.target.value; } }, ...[[10, "10 min of simulated time per second"], [20, "20 min per second"], [40, "40 min per second"], [80, "80 min per second"]].map(([v, t]) => h("option", { value: v, selected: v === st.speed }, t)));
      ui.cnt = {}; const cnt = h("div", { class: "pb-count", role: "group", "aria-label": "Counts at the selected time" }, ...[["arrived", "Arrived"], ["waiting", "Waiting"], ["charging", "Charging"], ["completed", "Completed"], ["pads", "Pads in use"], ["avail", "Grid power available (kW)"], ["grid", "Grid power used (kW)"], ["store", "Storage energy left (kWh)"]].map(([k, t]) => { const b = h("b", {}, "0"); ui.cnt[k] = b; return h("div", {}, b, h("span", {}, t)); }));
      ui.phase = h("div", { class: "pb-phase", role: "status" });
      ui.hl = h("div", { class: "pb-note", role: "status" }); const lim = Object.entries(d.first_limit || {}).sort((a, b) => a[1] - b[1]);
      const limBox = h("div", { class: "pb-row" }, lim.length ? h("span", { class: "pb-note" }, "Where a limit first appears in this run:") : h("span", { class: "pb-note" }, "No aircraft waited for a pad, a charger or power in this run."),
        ...lim.map(([k, t]) => h("button", { title: d.limit_text[k], onclick: () => { stop(); st.i = frameAt(t); update(); ui.rng.focus({ preventScroll: true }); if (window.AeroShell && window.AeroShell.highlight) { const o = window.AeroShell.highlight(k === "pads" ? "pads" : k === "chargers" ? "chargers" : "power"); ui.hl.textContent = o.note; } } }, `${k === "pads" ? "Pads" : k === "chargers" ? "Chargers" : "Power"} · minute ${f1(t)}`)));
      ui.log = h("div", { class: "pb-log", role: "log", "aria-label": "Event log" });
      const evs = d.events.filter(e => e.kind !== "pad_in" || d.design.pads != null); ui.evs = evs;
      evs.forEach((e, k) => ui.log.append(h("div", { "data-k": k, onclick: () => { stop(); st.i = frameAt(e.t); update(); } }, h("b", {}, f1(e.t) + " min"), h("span", {}, e.aircraft != null ? `AC-${String(e.aircraft + 1).padStart(2, "0")} ${KIND[e.kind]}${e.kind === "arrive" && e.arrival_min != null ? ` (scheduled ${f1(e.arrival_min)})` : ""}` : KIND[e.kind]))));
      const sm = d.summary, rec = d.reconciliation;
      const recT = h("details", {}, h("summary", {}, rec.all_match ? "Check: replay totals match the simulation summary" : "Check: replay totals DO NOT match the simulation summary"), h("table", {}, h("thead", {}, h("tr", {}, ...["Measure", "From the replay", "Simulation summary", ""].map(t => h("th", { scope: "col" }, t)))),
        h("tbody", {}, ...rec.rows.map(r => h("tr", {}, h("td", {}, r.name), h("td", {}, String(r.replay)), h("td", {}, String(r.simulation_summary)), h("td", { class: r.match ? "ok" : "bad" }, r.match ? "match" : "differs"))))), h("p", { class: "pb-note" }, "Totals are re-added from the recorded frames and compared with the values the simulation itself reported."));
      view.append(flowSum, h("div", { class: "pb-bar" }, ui.playb, h("button", { onclick: () => { stop(); st.i = 0; update(); } }, "Restart"), sp, ui.clock, ui.rng), cnt, ui.phase, limBox, ui.hl,
        h("h3", {}, "Aircraft flow"), flow.svg, flow.legend, flow.read,
        h("h3", {}, "Power and storage"), pw.svg, pw.legend, pw.read,
        h("details", { class: "pb-tech" }, h("summary", {}, "Technical view: per-aircraft timeline (Gantt)"), svg,
          h("div", { class: "pb-leg" }, h("span", {}, h("i", { style: `background:${COL.wait_pad}` }), "Waiting for a pad"), h("span", {}, h("i", { style: `background:${COL.wait_chg}` }), "On a pad, not charging"), h("span", {}, h("i", { style: `background:${COL.charge}` }), "Charging"), h("span", {}, h("i", { style: "background:#17663f" }), "Finished"), h("span", {}, h("i", { style: "background:#fff3e0;border:1px solid #e8c88a" }), "Grid outage"))),
        h("details", { class: "pb-tech" }, h("summary", {}, `Technical view: event log (${evs.length} events)`), ui.log),
        h("p", { class: "pb-note", id: "pb-util" }, `Derived from the recorded frames. Most pads in use at once: ${d.design.pads == null ? "n/a" : Math.max(...F.map(f => f.pads_used)) + " of " + d.design.pads}; most aircraft charging at once: ${Math.max(...F.map(chgN))} of ${ch}.`),
        h("p", { class: "qi-answer" }, `${sm.completed} of ${sm.of} aircraft completed; longest initial wait ${sm.max_initial_wait_min} min; last completion at minute ${sm.finish_min}. ${sm.passed ? "This run met your rule." : "This run did not meet your rule."}`),
        recT, h("ul", { class: "pb-note" }, ...d.limitations.map(t => h("li", {}, t)), h("li", {}, "An aircraft charges while it occupies a pad; the pad stays occupied for the charge plus turnaround. Off-pad charging positions are not modelled.")));
      update();
    }
    function update() {
      const d = st.data; if (!d) return; const F = d.frames, f = F[st.i], t = f.t, n = d.fleet.length;
      ui.head.setAttribute("x", ui.x(t)); ui.head2.setAttribute("x", ui.x2(t)); ui.head3.setAttribute("x", ui.x3(t)); for (const c of ui.charts) c.set(f); ui.rng.value = st.i; ui.clock.textContent = f1(t) + " min"; ui.playb.textContent = st.playing ? "Pause" : "Play";
      const arrived = d.fleet.filter(a => a.arrival_min <= t + 1e-9).length; ui.cnt.arrived.textContent = arrived; ui.cnt.waiting.textContent = f.waiting_for_pad.length + f.on_pad_waiting.length; ui.cnt.charging.textContent = Object.keys(f.charging).length; ui.cnt.completed.textContent = f.completed; ui.cnt.pads.textContent = d.design.pads == null ? "n/a" : f.pads_used + " of " + d.design.pads;
      ui.cnt.avail.textContent = Math.round(f.grid_cap_kw).toLocaleString(); ui.cnt.grid.textContent = Math.round(f.grid_kw).toLocaleString(); ui.cnt.store.textContent = Math.round(f.storage_kwh).toLocaleString();
      const out = f.disrupted, lm = f.limit, ph = out ? `Grid outage: ${Math.round(d.disruption.grid_remaining * 100)}% of grid capacity, ${d.disruption.chargers_lost} charger(s) out. ` : (t >= d.disruption.end_min ? "Recovery: grid back to normal. " : "Normal operation. ");
      ui.phase.className = "pb-phase" + (lm ? " lim" : out ? " out" : ""); ui.phase.textContent = ph + (lm ? "Limit now: " + d.limit_text[lm] + "." : "No aircraft are held up by a resource at this moment.");
      let cur = -1; ui.evs.forEach((e, k) => { if (e.t <= t + 1e-9) cur = k; });
      for (const el of ui.log.children) { const k = +el.dataset.k; el.className = k === cur ? "now" : k > cur ? "fut" : ""; if (k === cur && st.playing === false) el.scrollIntoView({ block: "nearest" }); else if (k === cur) { const lg = ui.log; lg.scrollTop = Math.max(0, el.offsetTop - lg.clientHeight + 30); } }
    }
    cond.onchange = load; des.onchange = load; load();
    return root;
  };
})();

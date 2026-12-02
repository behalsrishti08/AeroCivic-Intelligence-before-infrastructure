/* Planning dependency map (presentation only). Data comes from POST /api/lab/planning (deterministic, basis-labelled, no estimates).
   Solid arrows = ordering a source documents. Dashed = documented "start early" guidance. Dotted = documented "may run in parallel". Absence of an arrow is NOT proof of independence. */
(function () {
  if (typeof document === "undefined") return;
  const NS = "http://www.w3.org/2000/svg";
  const sv = (t, a, ...k) => { const e = document.createElementNS(NS, t); for (const [x, v] of Object.entries(a || {})) e.setAttribute(x, v); for (const c of k) e.append(c); return e; };
  const BAS = { documented: ["documented", "ok", "#1560BD"], documented_research: ["research", "ok", "#0E7490"], documented_secondary: ["secondary source", "warn", "#B45309"], hypothesis: ["hypothesis", "warn", "#B45309"], unknown: ["unknown", "bad", "#B91C1C"] };
  const MS = { "m:construction": "Construction start", "m:operations": "Licensing or registration, then operations" };
  const COMP = { charging_units: "charging", pads: "pad", terminal: "terminal" };
  const wrap = (s, n, max) => { const w = String(s).split(/\s+/), L = []; let c = ""; for (const x of w) { if ((c + " " + x).trim().length > n) { if (c) L.push(c); c = x; } else c = (c + " " + x).trim(); } if (c) L.push(c); if (L.length > max) { L.length = max; L[max - 1] = L[max - 1].replace(/.{0,2}$/, "…"); } return L; };
  function index(P) {
    const pk = P.packet, M = {};
    for (const [dom, arr] of Object.entries(pk.touches.by_domain)) for (const x of arr) M[x.id] = Object.assign({ domain: dom }, x);
    for (const x of pk.investigate) M[x.id] = Object.assign(M[x.id] || {}, x);
    for (const [k, v] of Object.entries(MS)) M[k] = { id: k, title: v, basis: "documented", milestone: true, domain: "Milestone", owners: [] };
    const touched = {}; const cq = P.consequences; if (cq) for (const [k, arr] of Object.entries(cq.touched || {})) for (const x of arr) (touched[x.id] = touched[x.id] || []).push(k);
    const bott = {}; for (const b of pk.delays.documented_bottlenecks) bott[b.id] = b;
    const org = {}; for (const c of pk.contacts) org[c.id] = c;
    return { pk, M, touched, bott, org, down: new Set(((cq && cq.downstream_documented) || []).map(x => x.id)) };
  }
  function summary(P) {
    const { pk, M, touched, bott } = index(P), all = Object.values(M).filter(x => !x.milestone), b = pk.touches.counts.by_basis || {};
    const gaps = pk.missing_information.length, nt = Object.keys(touched).length;
    return h("div", { class: "pm-sum" },
      h("div", {}, h("b", {}, String(all.length)), h("span", {}, "things to check")), h("div", {}, h("b", {}, String(Object.keys(bott).length)), h("span", {}, "documented bottlenecks")),
      h("div", {}, h("b", {}, String(gaps)), h("span", {}, "evidence gaps")), h("div", {}, h("b", {}, String(pk.contacts.length)), h("span", {}, "organizations to coordinate with")),
      nt ? h("div", { class: "hot" }, h("b", {}, String(nt)), h("span", {}, "touched by your change")) : "");
  }
  function mapPanel(P, o) {
    o = o || {}; const X = index(P), { pk, M, touched, bott, org, down } = X, root = h("div", { class: "pm" }), det = h("div", { class: "pm-det", "aria-live": "polite" });
    let sel = null, only = false; const nodes = {}, edgeEls = [];
    const gates = pk.sequence.gates.map(g => ({ layer: g.layer, items: g.items.slice() })), lay = {}; gates.forEach((g, i) => g.items.forEach(id => lay[id] = i));
    for (const e of [...pk.sequence.start_early, ...pk.sequence.may_overlap]) for (const [id, other] of [[e.source, e.target], [e.target, e.source]]) if (lay[id] == null) { const i = lay[other] == null ? 0 : (id === e.source && e.relation === "start_early_guidance" ? Math.max(0, lay[other] - 1) : lay[other]); gates[i].items.push(id); lay[id] = i; }
    for (const id of Object.keys(bott)) if (lay[id] == null) { gates[0].items.push(id); lay[id] = 0; }
    const inGate = new Set(gates.flatMap(g => g.items)), W = 118, H = 52, GX = 24, GY = 10, maxN = Math.max(...gates.map(g => g.items.length));
    const pos = {}; gates.forEach((g, ci) => g.items.forEach((id, ri) => { const off = (maxN - g.items.length) * (H + GY) / 2; pos[id] = { x: 8 + ci * (W + GX), y: 8 + off + ri * (H + GY) }; }));
    const SW = 16 + gates.length * (W + GX) - GX, SH = 16 + maxN * (H + GY) - GY;
    const svg = sv("svg", { viewBox: `0 0 ${SW} ${SH}`, role: "group", "aria-label": "Planning dependency map", class: "pm-svg" });
    svg.append(sv("defs", {}, ...[["a", "#475569"], ["g", "#15803D"]].map(([i, c]) => sv("marker", { id: "pm-" + i, viewBox: "0 0 8 8", refX: 7, refY: 4, markerWidth: 7, markerHeight: 7, orient: "auto" }, sv("path", { d: "M0 0 L8 4 L0 8 z", fill: c })))));
    const label = ["Gate 1", "Gate 2", "Gate 3", "Gate 4", "Gate 5"];
    const edges = [...pk.sequence.edges.map(e => Object.assign({ kind: "order" }, e)), ...pk.sequence.start_early.map(e => Object.assign({ kind: "early" }, e)), ...pk.sequence.may_overlap.map(e => Object.assign({ kind: "par" }, e))];
    for (const e of edges) { const a = pos[e.source], b = pos[e.target]; if (!a || !b || a === b) continue; const left = b.x > a.x, x1 = left ? a.x + W : a.x, y1 = a.y + H / 2, x2 = left ? b.x : b.x + W, y2 = b.y + H / 2, dx = Math.max(24, Math.abs(x2 - x1) / 2) * (left ? 1 : -1);
      const p = sv("path", { d: `M${x1} ${y1} C${x1 + dx} ${y1} ${x2 - dx} ${y2} ${x2} ${y2}`, fill: "none", stroke: e.kind === "early" ? "#15803D" : "#475569", "stroke-width": 1.6, "stroke-dasharray": e.kind === "early" ? "6 4" : e.kind === "par" ? "2 4" : "", "marker-end": e.kind === "par" ? "" : `url(#pm-${e.kind === "early" ? "g" : "a"})`, class: "pm-edge", tabindex: 0, "data-s": e.source, "data-t": e.target }, sv("title", {}, `${(M[e.source] || {}).title || e.source} → ${(M[e.target] || {}).title || e.target}: ${e.note}`));
      const pick = () => { sel = { edge: e }; paint(); }; p.addEventListener("click", pick); p.addEventListener("keydown", ev => { if (ev.key === "Enter") pick(); }); svg.append(p); edgeEls.push([e, p]); }
    gates.forEach((g, ci) => svg.append(sv("text", { x: 8 + ci * (W + GX) + W / 2, y: 6, "text-anchor": "middle", class: "pm-gl" }, "")));
    for (const [id, p] of Object.entries(pos)) { const x = M[id] || { id, title: id, basis: "unknown" }, bc = (BAS[x.basis] || BAS.unknown)[2], g = sv("g", { class: "pm-node" + (x.milestone ? " ms" : ""), tabindex: 0, role: "button", "aria-label": x.title + ", " + (BAS[x.basis] || ["", ""])[0], "data-id": id, transform: `translate(${p.x},${p.y})` });
      g.append(sv("rect", { width: W, height: H, rx: 9, class: "pm-r" }), sv("rect", { width: 5, height: H - 10, x: 0, y: 5, rx: 2, fill: bc }));
      wrap(x.title, 19, 3).forEach((t, i) => g.append(sv("text", { x: 12, y: 16 + i * 13, class: "pm-t" }, t)));
      if (bott[id]) g.append(sv("circle", { cx: W - 4, cy: 4, r: 9, fill: "#DC2626" }), sv("text", { x: W - 4, y: 8, "text-anchor": "middle", class: "pm-b" }, "!"));
      const pad = ["is-ring"]; g.addEventListener("click", () => { sel = { id }; paint(); }); g.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); sel = { id }; paint(); } }); svg.append(g); nodes[id] = g; }
    const rest = Object.values(M).filter(x => !x.milestone && !inGate.has(x.id)), doms = [...new Set(rest.map(x => x.domain))];
    const chipsEl = h("div", { class: "pm-rest" }), flt = h("label", { class: "ux-note" }, h("input", { type: "checkbox", onchange: ev => { only = ev.target.checked; paint(); } }), Object.keys(touched).length ? " Show only what my change touches" : " (change pads or chargers to see what it touches)");
    const legend = h("div", { class: "pm-leg ux-note" }, h("span", {}, "→ documented order"), h("span", { class: "d" }, "⇢ start early (documented)"), h("span", { class: "p" }, "··· may run in parallel (documented)"), h("span", {}, h("i", { class: "dot b" }), "documented bottleneck"), h("span", {}, h("i", { class: "dot t" }), "touched by your change"));
    function paint() {
      for (const [id, g] of Object.entries(nodes)) { const t = touched[id], on = sel && sel.id === id; g.classList.toggle("sel", !!on); g.classList.toggle("hot", !!t || (down.has(id) && !!Object.keys(touched).length)); g.classList.toggle("dim", only && !t && !down.has(id)); }
      for (const [e, p] of edgeEls) p.classList.toggle("sel", !!(sel && sel.edge === e));
      chipsEl.replaceChildren(h("div", { class: "ux-note" }, "No source we read states an order for these; they still need an owner and an answer."), ...doms.map(d => h("div", { class: "pm-dom" }, h("b", {}, d), ...rest.filter(x => x.domain === d && (!only || touched[x.id])).map(x => { const b = BAS[x.basis] || BAS.unknown; return h("button", { class: "pm-chip" + (touched[x.id] ? " hot" : "") + (sel && sel.id === x.id ? " sel" : ""), style: "border-left:4px solid " + b[2], onclick: () => { sel = { id: x.id }; paint(); } }, x.title); }))));
      det.replaceChildren(sel && sel.edge ? edgeDetail(sel.edge) : sel ? nodeDetail(sel.id) : h("div", { class: "ux-note" }, "Select a box or an arrow to see the question, the evidence, what is unknown, who owns it and what to ask them."));
    }
    function edgeDetail(e) { const rel = { required_input: "is a documented input to", must_precede: "must precede", triggers: "triggers", requires_review: "requires review by", start_early_guidance: "should start early relative to", may_run_in_parallel: "may run in parallel with" }[e.relation] || e.relation.replace(/_/g, " ");
      return h("div", { class: "ux-card" }, h("h5", {}, "Documented relationship"), h("b", {}, (M[e.source] || {}).title || e.source), " " + rel + " ", h("b", {}, (M[e.target] || {}).title || e.target), h("div", { class: "ux-note" }, e.note), h("div", { class: "ux-note" }, "Sources: " + (e.evidence || []).join(", "))); }
    function nodeDetail(id) { const x = M[id]; if (!x) return ""; const b = BAS[x.basis] || BAS.unknown, w = h("div", { class: "ux-card" });
      w.append(h("h5", {}, x.domain || ""), h("div", { style: "font-weight:700;font-size:15px" }, x.title, " ", chip(b[0], b[1]), bott[id] ? chip("documented bottleneck", "bad") : "", touched[id] ? chip("touched by your change", "warn") : ""));
      if (x.milestone) { w.append(h("div", { class: "ux-note" }, "Milestone gate: what must be done before it is documented in the sources above. Not a duration.")); return w; }
      if (x.question) w.append(h("p", { style: "margin:8px 0" }, x.question));
      if (bott[id]) w.append(h("div", { class: "ux-unc", style: "padding:8px 10px;border-radius:8px" }, h("b", {}, "Documented delay risk: "), bott[id].note));
      if (touched[id]) w.append(h("div", { class: "ux-note" }, "Touched because you changed: " + touched[id].map(k => k.replace("_", " ")).join(", ") + "."));
      if (x.triggers && x.triggers.length) w.append(h("div", { class: "ux-note" }, "Responds to: " + x.triggers.map(k => ({ pads: "pad count", charging_units: "charging units", terminal: "terminal", aircraft_class: "aircraft class", jurisdiction: "location" }[k] || k)).join(", ")));
      if ((x.unknowns || []).length) w.append(h("h5", { style: "margin-top:10px" }, "Unknown / not yet found"), h("ul", { class: "ux-note" }, ...x.unknowns.map(u => h("li", {}, u))));
      if ((x.evidence || []).length) w.append(h("h5", { style: "margin-top:10px" }, "Evidence"), ...x.evidence.map(e => h("div", { class: "ux-note pm-ev" }, chip(e.tier.replace(/_/g, " "), /corpus|primary/.test(e.tier) ? "ok" : "mute"), " ", e.url ? h("a", { href: e.url, target: "_blank", rel: "noopener noreferrer" }, e.title) : e.title, e.where ? " · " + e.where : "", h("div", {}, e.says), h("div", { class: "src" }, e.read))));
      const owners = (x.owners || []).map(k => org[k]).filter(Boolean);
      if (owners.length) { w.append(h("h5", { style: "margin-top:10px" }, "Who to coordinate with"));
        for (const c of owners) { const qs = ((pk.prepared_questions || {})[c.id] || []).filter(q => (q.considerations || []).includes(id)); w.append(h("div", { class: "pm-org" }, h("b", {}, c.name), h("div", { class: "ux-note" }, c.role), h("div", { class: "ux-note" }, "Contact path: " + c.contact_path), qs.length ? h("ul", { class: "ux-note" }, ...qs.map(q => h("li", {}, q.q))) : h("div", { class: "ux-note" }, "No prepared question for this item yet."))); } }
      const bar = h("div", { class: "ux-quick", style: "margin-top:8px" });
      if (o.onAsk) bar.append(h("button", { class: "ux-btn", onclick: () => o.onAsk(`What does the evidence say about "${x.title}" for this plan, and what is still unknown?`) }, "Ask the investigator"));
      const tr = (x.triggers || []).find(k => COMP[k]); if (o.on3D && tr) bar.append(h("button", { class: "ux-btn", onclick: () => o.on3D(COMP[tr]) }, "Show related part in 3D"));
      if (bar.childNodes.length) w.append(bar); w.append(h("div", { class: "ux-note" }, "Prompts for a human planner. No determination of approval, compliance or suitability.")); return w; }
    root.append(summary(P), flt, h("div", { class: "pm-scroll" }, svg), legend, h("h5", { class: "pm-h" }, "Also to investigate"), chipsEl, det, h("div", { class: "ux-note" }, pk.sequence.reading));
    paint(); return root;
  }
  window.PLAN_UI = { map: mapPanel, summary };
})();

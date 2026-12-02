// Node DOM stand-in check of web/ask_ui.js against a REAL lab server (argv[2]). NOT a real browser: verifies rendering text, provenance labels, stale-answer guard, source-page opening and failure states.
const fs = require("fs"), vm = require("vm"), path = require("path"), base = process.argv[2];
class El { constructor(t) { this.tag = t; this.children = []; this.attrs = {}; this.nodeType = 1; this.ls = {}; this.hidden = false; this.classList = { contains: c => String(this.attrs.class || "").split(/\s+/).includes(c) }; this.parentNode = null; }
  append(...k) { for (const c of k) if (c != null && c !== "") { const n = typeof c === "string" ? Object.assign(new El("#text"), { nodeType: 3, _t: c }) : c; n.parentNode = this; this.children.push(n); } }
  prepend(...k) { const old = this.children; this.children = []; this.append(...k); this.children.push(...old); }
  replaceChildren(...k) { this.children = []; this.append(...k); } remove() { if (this.parentNode) this.parentNode.children = this.parentNode.children.filter(c => c !== this); }
  setAttribute(n, v) { this.attrs[n] = String(v); } getAttribute(n) { return this.attrs[n]; } focus() { } click() { if (this.onclick) return this.onclick(); }
  get value() { return this._v !== undefined ? this._v : all(this, e => e.nodeType === 3).map(e => e._t).join(""); } set value(v) { this._v = v; }
  querySelector(sel) { const t = sel[0] === "." ? e => String(e.attrs.class || "").split(/\s+/).includes(sel.slice(1)) : e => e.tag === sel; return all(this, t)[0] || null; } }
const text = e => e.nodeType === 3 ? e._t : e.children.map(text).join(" "); const all = (e, f, o = []) => { if (f(e)) o.push(e); e.children.forEach(c => all(c, f, o)); return o; };
const body = new El("body"); const doc = { createElement: t => new El(t), createElementNS: (n, t) => new El(t), body, activeElement: null, addEventListener() { } };
function h(tag, attrs, ...kids) { const e = new El(tag); for (const [k, v] of Object.entries(attrs || {})) { if (k === "onclick" || k === "onchange") e[k] = v; else if (v !== false && v != null) e.attrs[k] = v; } e.append(...kids.flat()); return e; }
let offline = false; const j = async (u, o) => { if (offline) throw new TypeError("fetch failed"); const r = await fetch(base + u, o); const d = await r.json(); if (!r.ok) throw new Error(d.error || ("HTTP " + r.status)); return d; };
const post = (u, b) => j(u, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) });
const S = { sel: { lat: null, lon: null, jurisdiction: "Palm Beach" }, assume: { aircraft_class: "generic eVTOL, small", pads: 4, charging_units: 8, terminal: true }, base: { a: { pads: 2, charging_units: 4, terminal: true } }, manual: null };
const timers = []; const ctx = vm.createContext({ document: doc, window: {}, S, h, post, j, URL: { createObjectURL: () => "blob:x", revokeObjectURL() { } }, Blob: function () { }, setInterval: f => timers.push(f), setTimeout, JSON, Object, String, Number, Set, Math, encodeURIComponent });
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "synth_state.js"), "utf8"), ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "ask_ui.js"), "utf8"), ctx);
const A = vm.runInContext("window.AeroAsk", ctx), panel = () => all(body, e => e.attrs.id === "ask-panel")[0], T = () => text(panel()), out = {};
(async () => {
  out.hiddenAtStart = panel().hidden; A.open(); out.openFab = all(body, e => e.attrs.id === "ask-open")[0].attrs["aria-expanded"];
  panel().querySelector("textarea").value = "What setback and FAA or FDOT requirements apply to a heliport?"; await A.ask(); out.pb = T();
  out.pbChips = all(panel(), e => String(e.attrs.class || "") === "ask-chip").map(e => text(e)); out.pbPassBtn = all(panel(), e => e.tag === "button" && /Passport/.test(text(e))).map(e => e.attrs.disabled);
  const link = all(panel(), e => e.tag === "button" && /pbc_article4 p\.135/.test(text(e)))[0]; out.hasP135 = !!link; if (link) { await link.onclick(); await new Promise(r => setTimeout(r, 400)); const pgEl = panel().querySelector(".ask-pg"); out.pg = pgEl ? text(pgEl) : ""; out.mark = !!(pgEl && all(pgEl, e => e.tag === "mark").length); out.pgText = T().slice(T().indexOf("Source page")); }
  S.assume.charging_units = 2; A.render(); out.stale = T(); out.staleBtns = all(panel(), e => e.tag === "button" && /Passport/.test(text(e))).map(e => e.attrs.disabled); out.staleHidden = all(panel(), e => e.attrs && e.attrs["aria-hidden"] === "true").length;
  await A.ask(); out.fresh = T(); out.freshStale = /Out of date/.test(out.fresh);
  A.state.ans = Object.assign({}, A.state.ans, { synthesis: { status: "live_generated", provider: "Vertex AI (Gemini)", model: "m", cost_upper_bound_usd: 0.001, notice: "SYNTHETIC test notice", valid_points: [{ stakeholder: "local", text: "SYNTHETIC test point", cites: [{ kind: "page", doc_id: "pbc_article4", page: 135, quote: "within 50 feet of any property line" }, { kind: "tool", tool: "energy_plan", value: 700 }] }], dropped: [{ reason: "number not traceable" }] } }); A.render(); out.syn = T();
  { const l2 = all(panel(), e => e.tag === "button" && /pbc_article4 p\.135/.test(text(e))); const cite = l2[l2.length - 1]; await cite.onclick(); await new Promise(r => setTimeout(r, 400)); const pe = panel().querySelector(".ask-pg"); out.markText = pe ? all(pe, e => e.tag === "mark").map(text).join("|") : null; }
  A.state.ans = Object.assign({}, A.state.ans, { synthesis: { status: "unavailable", reason: "provider_paused", notice: "Model synthesis is paused." } }); A.render(); out.unavail = T();
  S.sel = { lat: 28.10376, lon: -81.88522, jurisdiction: "Palm Beach" }; panel().querySelector("textarea").value = "What could delay a vertiport near SunTrax?"; await A.ask(); out.sun = T();
  offline = true; await A.ask(); out.offline = T(); offline = false;
  const S2 = S.sel; S.sel = { lat: null, lon: null, jurisdiction: "Atlantis" }; await A.ask(); out.unknownJ = T(); S.sel = S2;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e.stack); process.exit(1); });

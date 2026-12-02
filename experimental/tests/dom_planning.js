// Node DOM stand-in render check of web/planning_ui.js against a packet JSON file (argv[2]). NOT a real browser: checks that the map builds, nodes/edges are interactive, detail text carries basis labels and no determinations.
const fs = require("fs"), vm = require("vm"), path = require("path");
class El { constructor(t) { this.tag = t; this.children = []; this.attrs = {}; this.style = {}; this.nodeType = 1; this.ls = {}; this.classList = { _s: new Set(), toggle(c, on) { on ? this._s.add(c) : this._s.delete(c); }, add(c) { this._s.add(c); } }; }
  append(...k) { for (const c of k) if (c != null && c !== "") this.children.push(typeof c === "string" ? Object.assign(new El("#text"), { nodeType: 3, _t: c }) : c); }
  replaceChildren(...k) { this.children = []; this.append(...k); } setAttribute(n, v) { this.attrs[n] = String(v); } addEventListener(n, f) { this.ls[n] = f; } get childNodes() { return this.children; } }
const text = e => e.nodeType === 3 ? e._t : e.children.map(text).join(" "); const all = (e, f, o = []) => { if (f(e)) o.push(e); e.children.forEach(c => all(c, f, o)); return o; };
const doc = { createElement: t => new El(t), createElementNS: (n, t) => new El(t) };
function h(tag, attrs, ...kids) { const e = new El(tag); for (const [k, v] of Object.entries(attrs || {})) { if (k === "onclick" || k === "onchange") e[k] = v; else e.attrs[k] = v; } e.append(...kids); return e; }
const chip = (t, c) => h("span", { class: "chip " + (c || "") }, t);
const win = {}; const ctx = vm.createContext({ document: doc, window: win, h, chip }); vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "web", "planning_ui.js"), "utf8"), ctx);
const P = JSON.parse(fs.readFileSync(process.argv[2], "utf8")); const asked = [], shown = [];
const root = win.PLAN_UI.map(P, { onAsk: q => asked.push(q), on3D: k => shown.push(k) }), out = {};
out.nodes = all(root, e => e.attrs && e.attrs.class && /pm-node/.test(e.attrs.class)).length; out.edges = all(root, e => e.attrs && /pm-edge/.test(e.attrs.class || "")).length; out.summary = text(win.PLAN_UI.summary(P));
const node = id => all(root, e => e.attrs && e.attrs["data-id"] === id)[0]; node("zoning-land-use").ls.click(); out.detail = text(all(root, e => e.attrs && e.attrs.class === "pm-det")[0]);
const buttons = all(root, e => e.tag === "button" && /investigator|3D/.test(text(e))); for (const b of buttons) b.onclick(); out.asked = asked; out.shown = shown;
all(root, e => e.attrs && /pm-edge/.test(e.attrs.class || ""))[0].ls.click(); out.edgeDetail = text(all(root, e => e.attrs && e.attrs.class === "pm-det")[0]);
node("m:construction").ls.click(); out.milestone = text(all(root, e => e.attrs && e.attrs.class === "pm-det")[0]); out.chipsBefore = all(root, e => e.attrs && /pm-chip/.test(e.attrs.class || "")).length; all(root, e => e.attrs && /pm-chip/.test(e.attrs.class || "") && /Hurricane|Insurance/.test(text(e)))[0].onclick(); out.chipDetail = text(all(root, e => e.attrs && e.attrs.class === "pm-det")[0]); out.chips = all(root, e => e.attrs && /pm-chip/.test(e.attrs.class || "")).length;
process.stdout.write(JSON.stringify(out));

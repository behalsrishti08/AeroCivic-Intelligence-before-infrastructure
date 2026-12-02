// Node end-to-end check of the page's live panel against a REAL local AeroCivic server (the Python test supplies a mocked Vertex endpoint behind it).
// NOT a real browser: it checks request/response wiring and what text the panel shows. Usage: node dom_live.js index.html http://127.0.0.1:PORT '{"jurisdiction":"Palm Beach","preset_id":"PBC-01"}'
const fs = require("fs"), vm = require("vm");
const [html, base, scen] = process.argv.slice(2); const sc = JSON.parse(scen);
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.nodeType = 1; this.className = ""; this.listeners = {}; }
  append(...k) { for (const c of k) this.children.push(typeof c === "string" ? Object.assign(new El("#text"), { nodeType: 3, _t: c }) : c); }
  replaceChildren(...k) { this.children = []; this.append(...k); }
  setAttribute(n, v) { this.attrs[n] = String(v); } removeAttribute(n) { delete this.attrs[n]; }
  addEventListener(n, f) { this.listeners[n] = f; }
  set textContent(v) { this.children = []; this.append(String(v)); }
  querySelector() { return null; } closest() { return null; } remove() {} focus() {} scrollIntoView() {}
}
const text = e => e.nodeType === 3 ? e._t : e.children.map(text).join(" ");
const find = (e, f) => f(e) ? e : e.children.map(c => find(c, f)).find(Boolean);
const ids = {}; const doc = { getElementById: id => ids[id] || (ids[id] = new El("#" + id)), createElement: t => new El(t), createElementNS: (n, t) => new El(t), createTextNode: s => Object.assign(new El("#text"), { nodeType: 3, _t: String(s) }) };
const sent = [];
const realFetch = (u, o) => { if (o && o.body) sent.push({ url: String(u), headers: o.headers, body: o.body }); return fetch(base + u, o); };
const ctx = vm.createContext({ document: doc, fetch: realFetch, location: { hash: "" }, console, setTimeout });
vm.runInContext(fs.readFileSync(html, "utf8").match(/<script>([\s\S]*)<\/script>/)[1], ctx);
(async () => {
  await new Promise(r => setTimeout(r, 400));
  vm.runInContext("S.view='workspace';S.j=" + JSON.stringify(sc.jurisdiction) + ";S.qid=" + JSON.stringify(sc.preset_id || null) + ";S.live.draft=" + JSON.stringify(sc.question || "") + ";S.live.code=" + JSON.stringify(sc.code || "") + ";draw()", ctx);
  const before = text(ids.app), btn = find(ids.app, e => e.attrs && e.attrs.id === "runlive");
  const disabledBefore = btn && "disabled" in btn.attrs;
  let busyText = null;
  if (btn && !disabledBefore) { const p = btn.listeners.click(); busyText = text(ids.app); await p; }
  const out = { modes: text(ids.modes), before, disabledBefore, busyText, after: text(ids.app), sent, res: vm.runInContext("S.live.res", ctx), err: vm.runInContext("S.live.err", ctx) };
  out.brief = out.res && /live_generated|cached_live_result/.test(out.res.kind) ? vm.runInContext("liveBrief(S.live.res)", ctx) : null;
  out.guidedStillThere = vm.runInContext("makeBrief('PBC-01')", ctx).length > 50;
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error("RENDER ERROR", e && e.stack || e); process.exit(1); });

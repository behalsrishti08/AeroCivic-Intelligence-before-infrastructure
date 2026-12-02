// Node-only smoke test of the AeroCivic page script against a tiny DOM stand-in. It is NOT a real browser: it checks that every view renders from the
// saved bundle without an exception and without "[object ...]" coercions, and returns each view's text. Usage: node dom_smoke.js index.html bundle.json
const fs = require("fs"), vm = require("vm");
const [html, bundlePath] = process.argv.slice(2);
const bundle = JSON.parse(fs.readFileSync(bundlePath, "utf8"));
class El {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.style = {}; this.nodeType = 1; this.className = ""; this.listeners = {}; }
  append(...k) { for (const c of k) this.children.push(typeof c === "string" ? Object.assign(new El("#text"), { nodeType: 3, text: c }) : c); }
  replaceChildren(...k) { this.children = []; this.append(...k); }
  setAttribute(n, v) { this.attrs[n] = String(v); }
  addEventListener(n, f) { this.listeners[n] = f; }
  set textContent(v) { this.children = []; this.append(String(v)); }
  querySelector() { return null; } closest() { return null; } remove() {} focus() {}
  get text() { return this.nodeType === 3 ? this._t : null; }
  set text(v) { this._t = v; }
}
const text = e => e.nodeType === 3 ? e._t : e.children.map(text).join(" ");
const ids = {}; const doc = {
  getElementById: id => ids[id] || (ids[id] = new El("#" + id)),
  createElement: t => new El(t), createElementNS: (n, t) => new El(t), createTextNode: s => Object.assign(new El("#text"), { nodeType: 3, _t: String(s) }),
};
const fakeFetch = async url => {
  const u = String(url);
  const body = u.startsWith("/api/bundle") ? bundle : u.startsWith("/api/verify") ? { checked: 1, verified: 1, problems: [], items: [] }
    : u.startsWith("/api/search") ? { kind: "live_keyword_search_no_ai", state: "ok", message: "m", results: [{ doc_id: "pbc_article4", page: 135, snippet: "s", matched_terms: ["heliport"] }] }
    : u.startsWith("/api/page") ? { text: "Heliport text" } : {};
  return { json: async () => body };
};
const ctx = vm.createContext({ document: doc, fetch: fakeFetch, location: { hash: "" }, console, setTimeout });
const script = fs.readFileSync(html, "utf8").match(/<script>([\s\S]*)<\/script>/)[1];
vm.runInContext(script, ctx);
(async () => {
  await new Promise(r => setTimeout(r, 50));
  const out = {};
  for (const [name, setup] of [["workspace_none", "S.view='workspace';S.j='Palm Beach';S.qid=null;S.found=null"], ["workspace_q_truncated", "S.view='workspace';S.qid='PBC-03'"], ["workspace_q_answered", "S.qid='PBC-01'"],
    ["workspace_lakeland", "S.j='Lakeland';S.qid=null"], ["workspace_search", "S.j='Palm Beach';S.found={kind:'live_keyword_search_no_ai',state:'ok',message:'m',results:[{doc_id:'pbc_article4',page:135,snippet:'s',matched_terms:['heliport']}]}"],
    ["review_answered", "S.view='review';S.found=null;S.qid='PBC-01'"], ["review_truncated", "S.qid='PBC-03'"], ["review_none", "S.qid=null"], ["kb", "S.view='kb'"], ["lab", "S.view='lab'"]]) {
    vm.runInContext(setup + ";draw()", ctx); out[name] = text(ids.app) + " || NAV " + text(ids.nav) + " || MODES " + text(ids.modes);
  }
  out.brief_PBC01 = vm.runInContext("makeBrief('PBC-01')", ctx); out.brief_PBC03 = vm.runInContext("makeBrief('PBC-03')", ctx);
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error("RENDER ERROR", e && e.stack || e); process.exit(1); });

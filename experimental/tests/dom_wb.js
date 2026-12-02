// Node DOM stand-in check of the workbench page script against a REAL local lab server. NOT a real browser: verifies wiring, rendered text and labels.
// Usage: node dom_wb.js http://127.0.0.1:PORT
const fs = require("fs"), vm = require("vm"), path = require("path"); const base = process.argv[2]; const W = path.join(__dirname, "..", "web");
class El { constructor(t) { this.tag = t; this.children = []; this.attrs = {}; this.style = {}; this.nodeType = 1; this.listeners = {}; }
  append(...k) { for (const c of k) this.children.push(typeof c === "string" ? Object.assign(new El("#text"), { nodeType: 3, _t: c }) : c); }
  replaceChildren(...k) { this.children = []; this.append(...k); }
  setAttribute(n, v) { this.attrs[n] = String(v); if (n === "value") this.value = String(v); } addEventListener(n, f) { this.listeners[n] = f; }
  set textContent(v) { this.children = []; this.append(String(v)); } get textContent() { return text(this); } getBoundingClientRect() { return { left: 0, top: 0, width: 700, height: 560 }; } }
const text = e => e.nodeType === 3 ? e._t : e.children.map(text).join(" "); const all = (e, f, o = []) => { if (f(e)) o.push(e); e.children.forEach(c => all(c, f, o)); return o; };
const ids = {}; const doc = { getElementById: id => ids[id] || (ids[id] = new El("#" + id)), createElement: t => new El(t), createElementNS: (n, t) => new El(t), createTextNode: s => Object.assign(new El("#text"), { nodeType: 3, _t: String(s) }) };
let PENDING = 0; const win = {}; const ctx = vm.createContext({ document: doc, window: win, fetch: (u, o) => { PENDING++; return fetch(base + u, Object.assign({}, o, { headers: Object.assign({ "Accept-Encoding": "identity" }, (o && o.headers) || {}) })).then(r => { const j = r.json.bind(r), t = r.text.bind(r); r.json = () => j().finally(() => PENDING--); r.text = () => t().finally(() => PENDING--); return r; }, e => { PENDING--; throw e; }); }, console, setTimeout, performance, globalThis: undefined }); ctx.window = ctx; ctx.module = undefined;
vm.runInContext(fs.readFileSync(path.join(W, "wb_core.js"), "utf8"), ctx); vm.runInContext(fs.readFileSync(path.join(W, "workbench.js"), "utf8"), ctx); vm.runInContext(fs.readFileSync(path.join(W, "intel.js"), "utf8"), ctx);
const rawSleep = ms => new Promise(r => setTimeout(r, ms)); const sleep = async ms => { await rawSleep(ms); const t0 = Date.now(); let quiet = 0; while (quiet < 2 && Date.now() - t0 < 20000) { await rawSleep(25); quiet = PENDING === 0 ? quiet + 1 : 0; } await rawSleep(30); }; const run = s => vm.runInContext(s, ctx); const out = {}; const body = () => text(ids.body);
(async () => {
  for (let i = 0; i < 60 && run("MAP") === null; i++) await sleep(100); out.mapKind = run("MAP.kind"); out.foot = text(ids.foot); out.engineText = text(ids.engine); out.place0 = body();
  run("setPoint(28.11,-81.83)"); await sleep(500); out.place1 = body(); out.features = JSON.parse(run("JSON.stringify(allFeatures().map(f=>f.properties.feature_status))")); out.jBefore = run("S.sel.jurisdiction"); run("show('stake')"); await sleep(400); out.stakeUnresolved = body(); run("selectComponent('pad','pad0')"); await sleep(700); out.intelUnresolved = body(); run("S.manual={jurisdiction:'Palm Beach',reason:'test stand-in override'}; S.sel.jurisdiction='Palm Beach'; S.brief=null"); run("show('place')"); await sleep(200); out.placeOverride = body();
  run("show('investigate')"); await sleep(200); const btn = all(ids.body, e => e.attrs && e.attrs.id === "runinv")[0]; await btn.onclick(); await sleep(100); out.inv = body();
  run("show('whatif')"); await sleep(200); const b2 = all(ids.body, e => e.tag === "button" && /Compare evidence/.test(text(e)))[0]; await b2.onclick(); await sleep(100); out.what = body();
  run("show('coverage')"); await sleep(200); out.cov = body(); run("show('graph')"); await sleep(200); out.graph = body(); run("show('trace')"); await sleep(200); out.trace = body(); run("show('stake')"); await sleep(400); out.stake = body();
  run("setPoint(33.6,-84.4)"); out.outsideIgnored = run("S.sel.lat") === 28.11;
  run("S.manual=null; S.sel.jurisdiction='Palm Beach'; S.sel.lat=null; S.sel.lon=null; S.ix=null");
  for (const k of ["dash", "scn", "igraph", "evid", "agent"]) { run(`show('${k}')`); await sleep(1800); out["i_" + k] = body(); if (k === "igraph") out.i_graph_nodes = all(ids.body, e => e.tag === "g").length; }
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error("RENDER ERROR", e && e.stack || e); process.exit(1); });

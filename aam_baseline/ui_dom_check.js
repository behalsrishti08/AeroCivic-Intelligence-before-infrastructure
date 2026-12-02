// Minimal DOM stand-in to run the review pages' scripts without a browser. Usage: node ui_dom_check.js MODE HTML [JSON]
// MODE review: select a question by id and print the text of the document-versions table
// MODE app: load /api/meta from JSON, choose a jurisdiction, print the text of #docs
const fs = require('fs'), vm = require('vm');
class El {
  constructor(tag) { this.tag = tag; this.children = []; this._text = ''; this.style = {}; this.value = ''; this.className = ''; this.nodeType = 1; this.attrs = {};
    const self = this; this.classList = { add: c => { self.className += ' ' + c }, remove: c => { self.className = self.className.split(' ').filter(x => x !== c).join(' ') } }; }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
  set textContent(v) { this._text = String(v); this.children = []; }
  append(...k) { k.flat().forEach(c => { if (c == null) return; if (this.tag === 'select' && !this.value && c.value) this.value = c.value; this.children.push(typeof c === 'string' ? Object.assign(new El('#text'), { _text: c, nodeType: 3 }) : c) }); }
  appendChild(c) { this.append(c); return c; }
  setAttribute(k, v) { this.attrs[k] = v; } addEventListener() {}
  find(pred, out = []) { if (pred(this)) out.push(this); this.children.forEach(c => c.find && c.find(pred, out)); return out; }
}
const byId = {};
const document = { createElement: t => new El(t), createTextNode: t => Object.assign(new El('#text'), { _text: String(t), nodeType: 3 }),
  getElementById: id => byId[id] || (byId[id] = new El('div')), addEventListener() {}, body: new El('body') };
byId['j'] = new El('select');
const [mode, htmlPath, jsonPath] = process.argv.slice(2);
const html = fs.readFileSync(htmlPath, 'utf8');
const m = html.match(/<script>([\s\S]*)<\/script>/); const code = m[1];
const ctx = { document, window: {}, console, setTimeout, JSON, Object, Array, RegExp, encodeURIComponent, String, Number, Math, Date };
ctx.window = ctx; vm.createContext(ctx);
if (mode === 'review') {
  const data = html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
  byId['data'] = Object.assign(new El('script'), { _text: data });
  vm.runInContext(code, ctx);
  const out = {};
  for (const qid of process.argv.slice(5)) {
    vm.runInContext(`cur=${JSON.stringify(qid)}; show();`, ctx);
    const content = document.getElementById('content');
    const tables = content.find(e => e.tag === 'div' && /docs/.test(e.className));
    out[qid] = tables.map(t => t.textContent).join(' | ');
  }
  console.log(JSON.stringify(out));
} else {
  const meta = JSON.parse(fs.readFileSync(jsonPath, 'utf8'));
  ctx.fetch = (u) => Promise.resolve({ json: () => Promise.resolve(u.startsWith('/api/meta') ? meta : {}) });
  vm.runInContext(code, ctx);
  setTimeout(() => {
    const out = {}, sel = document.getElementById('j');
    for (const j of process.argv.slice(5)) {
      sel.value = j; sel.onchange();
      out[j] = document.getElementById('docs').textContent;
    }
    console.log(JSON.stringify(out));
  }, 50);
}

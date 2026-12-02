// DOM stand-in (no browser) for review v4. Usage: node ui_v4_dom_check.js PAGE.html   -> JSON facts. NOT a real-browser test.
const fs = require('fs'), vm = require('vm');
class El {
  constructor(tag) { this.tag = tag; this.children = []; this._text = ''; this.style = {}; this.value = ''; this.className = ''; this.nodeType = 1;
    const self = this; this.classList = { add: c => { self.className += ' ' + c }, remove: c => { self.className = self.className.split(' ').filter(x => x !== c).join(' ') } }; }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
  set textContent(v) { this._text = String(v); this.children = []; }
  append(...k) { k.forEach(c => { if (c == null) return;   // D8D: faithful to Element.append: only strings and Nodes; anything else (an Array!) is coerced with String(), as Chrome does
      if (this.tag === 'select' && !this.value && c && c.value) this.value = c.value;
      this.children.push(c instanceof El ? c : Object.assign(new El('#text'), { _text: String(c), nodeType: 3 })) }); }
  find(pred, out = []) { if (pred(this)) out.push(this); this.children.forEach(c => c.find && c.find(pred, out)); return out; }
}
const byId = {};
const document = { createElement: t => new El(t), createTextNode: t => Object.assign(new El('#text'), { _text: String(t), nodeType: 3 }), getElementById: id => byId[id] || (byId[id] = new El('div')) };
const html = fs.readFileSync(process.argv[2], 'utf8');
byId['data'] = Object.assign(new El('script'), { _text: html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1].replace(/<\\\//g, '</') });
const ctx = { document, console, JSON, Object, Array, RegExp, String, Number, Math };
vm.createContext(ctx); vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>\s*<\/body>/)[1], ctx);
const T = e => e.textContent.replace(/\s+/g, ' ');
const out = { banner: { cls: document.getElementById('cfgbanner').className, text: T(document.getElementById('cfgbanner')) }, questions: {}, html_has_gold_warning: /No human gold labels exist yet/.test(html) };
const content = document.getElementById('content');
for (const qid of vm.runInContext('ids', ctx)) {
  vm.runInContext(`cur=${JSON.stringify(qid)};show();`, ctx);
  const by = n => content.find(e => e.id === n); const txt = n => by(n).map(T).join(' ');
  const q = { cols: content.find(e => e.className === 'col').map(e => T(e.children[0])), text: T(content) };
  for (const n of ['c2chip', 'needsbox', 'c2status', 'c2primary', 'c2audit', 'c2rejected', 'c2xref', 'mockbox', 'needsdetails', 'doctable']) q[n] = by(n).length ? txt(n) : null;
  q.cmp = content.find(e => /^cmpq/.test(e.id || '')).map(e => e.className + ' ' + T(e));
  q.claims = content.find(e => /^claim-/.test(e.id || '')).map(e => ({ id: e.id, cls: e.className, text: T(e) }));
  q.live = content.find(e => e.tag === 'a').map(e => ({ href: e.href, text: T(e) }));
  q.captured_buttons = content.find(e => e.tag === 'button' && /\bvc\b/.test(e.className)).map(b => { b.onclick(); return { label: T(b), marks: document.getElementById('vbody').find(e => e.tag === 'mark').map(e => e.className + '|' + e.textContent.replace(/\s+/g, ' ')), legend: T(document.getElementById('vleg')) }; });
  q.header = T(content.find(e => e.tag === 'h2')[0]); q.sub = content.find(e => e.className === 'sub').map(T)[0] || '';
  out.questions[qid] = q;
}
vm.runInContext('cfg()', ctx);
const cfgc = document.getElementById('content');
out.cfg = { table: T(cfgc.find(e => e.id === 'cfgtable')[0]), bad_cells: cfgc.find(e => e.tag === 'td' && e.className === 'bad').map(T), checks: cfgc.find(e => e.id === 'cfgchecks')[0].children.map(li => li.className + ':' + T(li)) };
vm.runInContext('cur=null;list()', ctx);
out.sidebar = document.getElementById('qs').children.map(b => T(b));                       // D8D: sidebar buttons: 'ID' + 'jurisdiction - question text'
out.coercions = [].concat(Object.entries(out.questions).filter(([id, q]) => /\[object |\bundefined\b/.test(q.text + q.header + q.sub)).map(([id]) => id), out.sidebar.filter(t => /\[object /.test(t)));
console.log(JSON.stringify(out));

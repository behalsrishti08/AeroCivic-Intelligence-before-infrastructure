// DOM stand-in (no browser) that runs the real review_v3 page script and prints facts as JSON. Usage: node ui_v3_dom_check.js PAGE.html
// This is NOT a real-browser test: it checks logic and generated structure only (no layout, no CSS, no real PDF navigation).
const fs = require('fs'), vm = require('vm');
class El {
  constructor(tag) { this.tag = tag; this.children = []; this._text = ''; this.style = {}; this.value = ''; this.className = ''; this.nodeType = 1;
    const self = this; this.classList = { add: c => { self.className += ' ' + c }, remove: c => { self.className = self.className.split(' ').filter(x => x !== c).join(' ') } }; }
  get textContent() { return this._text + this.children.map(c => c.textContent).join(''); }
  set textContent(v) { this._text = String(v); this.children = []; }
  append(...k) { k.flat().forEach(c => { if (c == null) return; if (this.tag === 'select' && !this.value && c.value) this.value = c.value; this.children.push(typeof c === 'string' ? Object.assign(new El('#text'), { _text: c, nodeType: 3 }) : c) }); }
  find(pred, out = []) { if (pred(this)) out.push(this); this.children.forEach(c => c.find && c.find(pred, out)); return out; }
}
const byId = {};
const document = { createElement: t => new El(t), createTextNode: t => Object.assign(new El('#text'), { _text: String(t), nodeType: 3 }),
  getElementById: id => byId[id] || (byId[id] = new El('div')) };
const html = fs.readFileSync(process.argv[2], 'utf8');
const data = html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1].replace(/<\\\//g, '</');
byId['data'] = Object.assign(new El('script'), { _text: data });
const code = html.match(/<script>([\s\S]*?)<\/script>\s*<\/body>/)[1];
const ctx = { document, console, JSON, Object, Array, RegExp, String, Number, Math };
vm.createContext(ctx); vm.runInContext(code, ctx);
const T = e => e.textContent.replace(/\s+/g, ' ');
const out = { banner: { cls: document.getElementById('cfgbanner').className, text: T(document.getElementById('cfgbanner')) },
  goldwarn: T(document.getElementById('goldwarn')) || 'static', questions: {} };
out.has_gold_warning_in_html = /No human gold labels exist yet/.test(html);
const content = document.getElementById('content');
for (const qid of vm.runInContext('ids', ctx)) {
  vm.runInContext(`cur=${JSON.stringify(qid)};show();`, ctx);
  const q = { text: T(content) };
  const ids = n => content.find(e => e.id === n);
  q.needsbox = ids('needsbox').length > 0; q.unvbox = ids('unvbox').length > 0; q.rejected = ids('rejected').length > 0;
  q.rejected_text = ids('rejected').map(T).join(' '); q.modelunc = ids('modelunc').map(T).join(' '); q.evstat = ids('evstat').map(T).join(' ');
  q.details = ids('needsdetails').length > 0; q.cmpq = ids('cmpq').map(e => e.className + ' ' + T(e)).join(' ');
  q.hrefs = content.find(e => e.tag === 'a').map(e => e.href);
  const docs = content.find(e => e.className === 'docs'); q.docs = docs.map(T).join(' ');
  q.cols = content.find(e => e.className === 'col').map(e => T(e.children[0]));
  // click handlers
  q.cite_marks = [];
  for (const b of content.find(e => e.tag === 'button' && /\bvc\b/.test(e.className))) { b.onclick(); q.cite_marks.push(document.getElementById('vbody').find(e => e.tag === 'mark').map(e => e.className + '|' + e.textContent)); }
  q.rej_marks = [];
  for (const b of content.find(e => e.tag === 'button' && /\bvr\b/.test(e.className))) { b.onclick(); q.rej_marks.push(document.getElementById('vbody').find(e => e.tag === 'mark').map(e => e.className + '|' + e.textContent)); }
  q.viewer_title = T(document.getElementById('vt'));
  out.questions[qid] = q;
}
vm.runInContext('cfg()', ctx);
out.cfg = { checks: document.getElementById('content').find(e => e.id === 'cfgchecks').map(e => e.children.map(c => c.className + ':' + T(c))), table: T(document.getElementById('content').find(e => e.id === 'cfgtable')[0]) };
console.log(JSON.stringify(out));

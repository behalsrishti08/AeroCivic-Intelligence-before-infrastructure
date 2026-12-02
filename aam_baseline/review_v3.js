const D=JSON.parse(document.getElementById('data').textContent);
const $=(t,a,...k)=>{const e=document.createElement(t);for(const[x,y]of Object.entries(a||{}))x==='class'?e.className=y:e[x]=y;for(const c of k.flat())if(c!=null)e.append(c.nodeType?c:document.createTextNode(String(c)));return e};
if(D.fixture){document.getElementById('fix').style.display='block'}
const S=D.systems;const runs={};for(const s of S)runs[s.key]=Object.fromEntries(s.run.results.map(r=>[r.id,r]));
const ids=S[0].run.results.map(r=>r.id);const jur=[...new Set(S[0].run.results.map(r=>r.jurisdiction))];
const jf=document.getElementById('jf');jf.append($('option',{value:''},'All jurisdictions'));jur.forEach(j=>jf.append($('option',{value:j},j)));
let cur=null;
function chip(l){if(!l)return $('span',{class:'chip l-none'},'not run');const k=l.startsWith('Found')?'Found':l.startsWith('Ambig')?'Ambiguous':l.startsWith('Needs')?'Needs':l.startsWith('Not')?'Not':'none';return $('span',{class:'chip l-'+k},l)}
function pdfLink(doc,page){const m=D.docs[doc];if(!m||!m.source_url)return null;return $('a',{class:'pdf',href:m.source_url+'#page='+page,target:'_blank',rel:'noopener noreferrer'},'open PDF p.'+page)}
function viewer(doc,page,ranges,legend){const p=D.pages[doc+':'+page];document.getElementById('vt').textContent=doc+' - PDF page '+page;document.getElementById('vleg').textContent=legend||'';const body=document.getElementById('vbody');body.textContent='';
 if(p==null){body.textContent='Page text not embedded.';document.getElementById('viewer').classList.add('open');return}
 const rs=ranges.slice().sort((a,b)=>a[0]-b[0]);let pos=0;for(const[s,e,c]of rs){if(s==null||e==null||s<pos||e<=s)continue;body.append(p.slice(pos,s));body.append($('mark',{class:c},p.slice(s,e)));pos=e}body.append(p.slice(pos));document.getElementById('viewer').classList.add('open')}
function viewTerms(h){const p=D.pages[h.doc_id+':'+h.page]||'';const low=p.toLowerCase();const r=[];[].concat(h.exact||[],h.related||[]).forEach(w=>{const x=w.replace(/\*$/,'').toLowerCase();if(!x)return;let i=0;while((i=low.indexOf(x,i))>=0){r.push([i,i+x.length,'']);i+=x.length}});viewer(h.doc_id,h.page,r,'Yellow = query terms matched on this page.')}
function hitList(r){const c=$('div');if(!r.hits||!r.hits.length)c.append($('div',{class:'note'},'No pages retrieved.'));
 r.hits.forEach((h,n)=>{const tags=[];const et=h.evidence_type||'';if(et.startsWith('no spec term'))tags.push($('span',{class:'tag'},'no keyword on page'));else if(et)tags.push($('span',{class:'tag g'},et));
  if(h.needs_original_pdf_check)tags.push($('span',{class:'tag t'},'table-like: check original PDF'));if(h.superseded_document)tags.push($('span',{class:'tag r'},'superseded'));
  c.append($('div',{class:'hit'},$('span',{class:'tag'},'#'+(n+1)),$('button',{class:'vp',onclick:()=>viewTerms(h)},'p.'+h.page),pdfLink(h.doc_id,h.page),tags,
   (h.bm25_rank!=null||h.dense_rank!=null)?$('div',{class:'note'},'keyword rank '+(h.bm25_rank??'-')+', semantic rank '+(h.dense_rank??'-')):null,$('div',{class:'snip'},(h.snippet||'').slice(0,150)+'...')))});return c}
function metaBlock(s){const m=s.meta;return $('div',{class:'meta'},[m.spec_version,m.model?('model '+m.model):null,m.embedder?('embedder '+m.embedder):null,m.query_set?('queries '+m.query_set+' '+(m.query_set_hash||'')):('question set '+(m.question_set_hash||'')),'file '+s.file+' sha '+(s.file_sha||'').slice(0,10)].filter(Boolean).join(' | '))}
function colC(r,s){const col=$('div',{class:'col'},$('h3',{},s.label),metaBlock(s));
 const cc=r.c_view;const nv=cc.valid.length,nr=cc.rejected.length;const needs=r.label.startsWith('Needs');
 col.append($('div',{},'Final label (validator output, not a verified conclusion): ',chip(r.label)));
 if(needs)col.append($('div',{class:'box nr',id:'needsbox'},'NEEDS REVIEW: this is not a verified regulatory conclusion. Evidence validation did not support a confident answer; read the cited pages in the original PDF.'));
 col.append($('div',{class:'box',id:'evstat'},$('h4',{},'Evidence-validation status (observable)'),
   nv+' validated citation(s); '+nr+' rejected citation(s); coverage human-verified: '+(r.coverage_verified?'yes':'no')+(cc.table_like?'; table-like cited page(s): '+cc.table_like:'')+(cc.superseded?'; superseded source cited':'')+(cc.no_keyword?'; '+cc.no_keyword+' citation(s) on pages with no query keyword':'')+'.'));
 const mu=r.uncertainty?(r.uncertainty.level+' - '+(r.uncertainty.reasons||'no reason given')):'not reported';
 col.append($('div',{class:'box',id:'modelunc'},$('h4',{},'Model-reported uncertainty (self-assessed, not validated)'),mu));
 const txt=$('div',{});if(r.summary)txt.append($('p',{},r.summary));
 if(r.applicability)txt.append($('div',{class:'note'},'Applies to: '+r.applicability.applies_to+' | Conditions: '+r.applicability.conditions+' | Limits: '+r.applicability.limits));
 const unv=$('div',{class:'box unv',id:'unvbox'},$('h4',{},'UNVERIFIED model text'),'Summary, applicability and limits have NOT undergone claim-level validation. Only the quoted citations below were checked, and only that each quote appears on the cited page.'+(nr?' '+nr+' citation(s) were rejected; any statement that relied on them has no validated support.':''));
 if(!r.summary&&!r.applicability){}else if(needs){col.append(unv,$('details',{id:'needsdetails'},$('summary',{},'Show unverified model text anyway'),txt))}else col.append(unv,txt);
 const cw=$('div',{id:'cites'});cc.valid.forEach(c=>cw.append($('div',{class:'cite'},$('button',{class:'vc',onclick:()=>viewer(c.doc_id,c.page,[[c.start,c.end,'c']],'Green = validated quotation located by Q-v1 span on the original page text.')},c.doc_id+' p.'+c.page),pdfLink(c.doc_id,c.page),
   $('span',{class:'tag g'},'validated'),c.q_mode&&c.q_mode!=='plain'?$('span',{class:'tag'},'matched via '+c.q_mode):null,c.evidence_without_keyword?$('span',{class:'tag t'},'no keyword on page'):null,$('div',{class:'snip'},'"'+c.quote+'"'))));col.append(cw);
 if(nr){const rw=$('div',{id:'rejected'},$('h4',{},'Rejected citations (not evidence)'));cc.rejected.forEach(c=>rw.append($('div',{class:'cite rej'},$('div',{},'p.'+c.page+' - recorded reason: '+c.why),$('div',{class:'snip'},c.quote?('"'+c.quote+'"'):'(quotation text not stored)'),pdfLink(c.doc_id,c.page),
   c.q_status==='valid'?$('div',{class:'note'},'Q-v1 offline re-check: this quote does match the page ('+c.q_mode+'). The historical run is unchanged and still records it as rejected. ',$('button',{class:'vr',onclick:()=>viewer(c.doc_id,c.page,[[c.start,c.end,'r']],'Red = where the rejected quotation sits on the page (Q-v1 re-check).')},'show on page')):$('div',{class:'note'},'Q-v1 offline re-check: still rejected ('+(c.q_why||'')+').'))));col.append(rw)}
 col.append($('div',{class:'note'},'Retrieved pages:'),hitList(r));return col}
function colFor(s,i){const r=runs[s.key]&&runs[s.key][i];if(!r){return $('div',{class:'col'},$('h3',{},s.label),metaBlock(s),chip(null))}
 if(s.key==='C'&&r.c_view)return colC(r,s);
 const col=$('div',{class:'col'},$('h3',{},s.label),metaBlock(s));col.append(chip(r.label));
 if(r.coverage_verified===false)col.append($('div',{class:'note'},'Corpus coverage not human-verified: absence is never concluded.'));if(r.note)col.append($('div',{class:'note'},r.note));
 col.append($('div',{class:'note'},'Top '+(r.hits||[]).length+' retrieved pages:'),hitList(r));return col}
function cmpNote(i){const c=D.cmp.per_question[i];if(!c)return null;if(c.identical&&!c.pages.length)return $('div',{class:'banner okb',id:'cmpq'},'No pages retrieved by B2 or C (no captured documents for this jurisdiction); no model call was made.');return c.identical?$('div',{class:'banner okb',id:'cmpq'},'B2 and C retrieved identical ordered pages for this question: '+c.pages.join(', ')):$('div',{class:'banner mis',id:'cmpq'},'RETRIEVAL MISMATCH: B2 pages '+c.b2.join(', ')+' vs C pages '+c.c.join(', '))}
function show(){const c=document.getElementById('content');c.textContent='';if(!cur){c.append($('p',{},'Select a question.'));return}
 const r=runs[S[0].key][cur];c.append($('h2',{},cur+' - '+r.jurisdiction),$('div',{class:'sub'},r.question||D.questions[cur]||''),cmpNote(cur),$('div',{class:'cols'},S.map(s=>colFor(s,cur))));
 const dt=$('table',{},$('tr',{},['Document','Version / date on document','Retrieved','SHA-256 (first 12)','Pages','Coverage human-verified'].map(h=>$('th',{},h))));
 const own=Object.entries(D.docs).filter(([d,m])=>m.jurisdiction===r.jurisdiction);
 if(!own.length){dt.append($('tr',{},$('td',{colspan:'6'},'No documents captured for '+r.jurisdiction+'.')))}
 for(const[d,m]of own){dt.append($('tr',{},$('td',{},d),$('td',{},m.stated_version||'unknown'),$('td',{},m.retrieved||'unknown'),$('td',{},(m.sha256||'').slice(0,12)),$('td',{},m.pages||''),$('td',{},m.coverage_verified?'yes':'no')))}
 c.append($('div',{class:'docs'},$('h2',{},'Document versions'),dt))}
function cfg(){const c=document.getElementById('content');c.textContent='';cur=null;list();
 c.append($('h2',{},'Run configuration and fingerprints'),$('p',{class:'note'},'Read from the stored run files. Cells flagged red differ between B2 and C; B2 is the only system that should match C.'));
 const keys=[['spec_version','spec'],['spec_hash','spec hash'],['embedder','embedder'],['model','LLM model'],['query_set_hash','query-set hash'],['question_set_hash','question-set hash'],['k','top-k'],['rrf_k','RRF k'],['passages_sha256','passages sha256'],['juris_sha256','juris sha256'],['generated','generated']];
 const cs=S.find(s=>s.key==='C');const t=$('table',{id:'cfgtable'},$('tr',{},$('th',{},'field'),S.map(s=>$('th',{},s.label))));
 for(const[k,l]of keys){const cv=cs?cs.meta[k]:null;t.append($('tr',{},$('td',{},l),S.map(s=>{const v=s.meta[k];const bad=s.key==='B2'&&v!=null&&cv!=null&&String(v)!==String(cv)&&k!=='generated'&&k!=='spec_version'&&k!=='query_set_hash';return $('td',{class:bad?'bad':''},v==null?'-':String(v).slice(0,70))})))}
 t.append($('tr',{},$('td',{},'run file sha256'),S.map(s=>$('td',{},(s.file_sha||'').slice(0,16)))));c.append(t);
 c.append($('h2',{},'Checks'),$('ul',{id:'cfgchecks'},D.cmp.checks.map(x=>$('li',{class:x.ok?'':'bad'},(x.ok?'OK: ':'MISMATCH: ')+x.text))))}
document.getElementById('cfgbtn').onclick=cfg;
function banner(){const b=document.getElementById('cfgbanner');const bad=D.cmp.checks.filter(x=>!x.ok);
 if(!D.cmp.has_b2){b.className='banner mis';b.textContent='B2 (BM25 + BGE) or C run file is missing: C cannot be compared with its own retrieval baseline.';return}
 if(bad.length){b.className='banner mis';b.textContent='CONFIGURATION MISMATCH between B2 and C: '+bad.map(x=>x.text).join(' ; ')}else{b.className='banner okb';b.textContent='B2 and C use the same retrieval configuration and identical ordered retrieved pages on every question (see Run configuration).'}}
function list(){const q=document.getElementById('qs');q.textContent='';ids.filter(i=>!jf.value||runs[S[0].key][i].jurisdiction===jf.value).forEach(i=>{q.append($('button',{class:'q'+(i===cur?' sel':''),onclick:()=>{cur=i;list();show()}},i,$('small',{},runs[S[0].key][i].jurisdiction+' - '+(runs[S[0].key][i].question||D.questions[i]||''))))})}
jf.onchange=()=>{list()};document.getElementById('vc').onclick=()=>document.getElementById('viewer').classList.remove('open');
banner();list();show();

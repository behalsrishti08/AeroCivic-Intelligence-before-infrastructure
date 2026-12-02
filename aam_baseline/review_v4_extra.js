/* ---- v4 additions: C-v0.1 vs C-v0.2 comparison, captured vs live links, document hash verification. Later function declarations override v3's. ---- */
function pdfLink(doc,page){const m=D.docs[doc];if(!m||!m.source_url)return null;return $('a',{class:'pdf live',href:m.source_url+'#page='+page,target:'_blank',rel:'noopener noreferrer',title:'Live official PDF: not the captured copy; it may have been updated since capture'},'live official PDF p.'+page)}
function capBadge(doc){const m=D.docs[doc]||{};const v=m.verification||{};const ok=v.manifest_match&&v.runs_passages_match;return $('span',{class:'tag '+(ok?'g':'r'),title:'Captured text pages are what every run used'},ok?'captured copy hash verified':'captured copy NOT verified')}
function sevTag(f){return $('span',{class:'tag '+(f.severity==='high'?'r':f.severity==='review'?'t':'')},f.severity+': '+f.code)}
function citeBtn(c){return $('button',{class:'vc',onclick:()=>viewer(c.doc_id,c.page,[[c.start,c.end,'c']],'Green = quotation located by Q-v1 on the CAPTURED page text (not the live PDF).')},'captured '+c.doc_id+' p.'+c.page)}
function claimBox(c,cm){const st=c.structurally_validated?$('span',{class:'tag g'},'structurally validated'):c.own_status==='partial'?$('span',{class:'tag r'},'NOT validated: partially supported'):c.effective_status==='dependent_flagged'?$('span',{class:'tag r'},'NOT validated: dependency failed or unresolved'):$('span',{class:'tag'},c.own_status);
 const box=$('div',{class:'cite'+(c.structurally_validated?'':' rej'),id:'claim-'+c.id},$('b',{},c.id+' '),$('span',{class:'tag'},c.kind),st,$('span',{class:'tag'},'semantic entailment: not checked'),$('div',{},c.text));
 if(c.failed_dependencies.length)box.append($('div',{class:'note'},'Failed dependencies: '+c.failed_dependencies.join(', ')));if(c.unresolved_dependencies.length)box.append($('div',{class:'note'},'Unresolved dependencies: '+c.unresolved_dependencies.join(', ')));
 c.flags.forEach(f=>box.append($('div',{class:'note wf'},sevTag(f),' '+f.detail)));
 c.citation_ids.slice(0,3).forEach(id=>{const q=cm[id];if(!q)return box.append($('div',{class:'note'},'citation '+id+': unknown id'));
  if(q.status==='valid'){const rel=q.relevance;box.append($('div',{class:'snip'},citeBtn(q),pdfLink(q.doc_id,q.page),capBadge(q.doc_id),q.q_mode!=='plain'?$('span',{class:'tag'},'matched via '+q.q_mode):null,' "'+q.quote+'"',
   rel?$('div',{class:'note'},'Relevance (diagnostic, not verified): signal '+rel.signal+(rel.explanation?'; model says: '+rel.explanation:'; no explanation'),rel.flags.flatMap(f=>[' ',sevTag(f)])):null))}
  else box.append($('div',{class:'note'},'citation '+id+' REJECTED: '+q.why))});return box}
function colC2(r,s){const col=$('div',{class:'col'},$('h3',{},s.label),metaBlock(s));if(s.run.mock)col.append($('div',{class:'box nr',id:'mockbox'},'MOCK / SYNTHETIC OUTPUT: produced by a test script, not a model. Not a result.'));
 const rs=r.review_status;if(!rs){col.append(chip(r.label),$('div',{class:'note'},r.note||''));if(String(r.label).startsWith('Needs'))col.append($('div',{class:'box nr',id:'needsbox'},'NEEDS REVIEW: '+(r.note||'no analysis was run')+'. Not a verified regulatory conclusion.'));return col}
 const needs=rs.status==='Needs review';
 col.append($('div',{},'Evidence-review status: ',$('span',{class:'chip '+(needs?'l-Needs':rs.status==='Partially supported'?'l-Ambiguous':'l-Not'),id:'c2chip'},rs.status)),$('div',{},'Label after validation: ',chip(r.label)));
 if(needs)col.append($('div',{class:'box nr',id:'needsbox'},'NEEDS REVIEW: not a verified regulatory conclusion. Read the cited pages in the original PDF.'));
 const rb=$('div',{class:'box',id:'c2status'},$('h4',{},'Why (observable reasons only; no confidence value)'));rs.reasons.forEach(x=>rb.append($('div',{},x.code+(x.detail?': '+x.detail:''))));
 rb.append($('div',{class:'note'},'Counts: '+Object.entries(rs.counts).map(([k,v])=>k+' '+v).join(', ')+'. '+rs.scope));col.append(rb);
 const cm=Object.fromEntries((r.citations||[]).map(c=>[c.id,c]));const prim=(r.claims||[]).filter(c=>c.in_primary_view);
 const pw=$('div',{id:'c2primary'},$('h4',{},'Primary evidence view ('+prim.length+' claim(s))'));prim.forEach(c=>pw.append(claimBox(c,cm)));
 if(!prim.length)pw.append($('div',{class:'note'},'No claim has a validated citation.'));
 col.append(needs&&prim.length?$('details',{id:'needsdetails'},$('summary',{},'Show unverified claims anyway'),pw):pw);
 const aud=(r.claims||[]).filter(c=>!c.in_primary_view);
 if(aud.length){const d=$('details',{id:'c2audit'},$('summary',{},'Audit: '+aud.length+' unsupported claim(s) excluded from the primary view'));aud.forEach(c=>d.append($('div',{class:'cite rej'},$('b',{},c.id+' '),$('span',{class:'tag'},c.kind),$('div',{},c.text),c.flags.map(f=>$('div',{class:'note'},sevTag(f),' '+f.detail)))));col.append(d)}
 const rj=(r.citations||[]).filter(c=>c.status==='rejected');
 if(rj.length){const w=$('div',{id:'c2rejected'},$('h4',{},'Rejected citations (not evidence)'));rj.forEach(c=>w.append($('div',{class:'cite rej'},$('div',{},c.id+' p.'+c.page+': '+c.why),$('div',{class:'snip'},'"'+c.quote+'"'))));col.append(w)}
 const xr=r.cross_references||{};const xl=(a)=>a.map(x=>$('div',{class:'note'},'p.'+x.page+' '+x.exact+' -> '+x.target+' ['+x.availability+']'));
 const xw=$('div',{class:'box',id:'c2xref'},$('h4',{},'Cross-references (index X-v1; completeness not claimed)'),$('div',{class:'note'},'On cited pages: '+(xr.on_cited_pages||[]).length+'; unresolved or external: '+(xr.unresolved_on_cited_pages||[]).length),xl(xr.unresolved_on_cited_pages||[]),
  $('div',{class:'note'},'On other retrieved pages (not cited): '+(xr.on_retrieved_pages_not_cited||[]).length),$('div',{class:'note'},'Corpus-wide index: '+s.run.cross_reference_index.summary.total+' references found by regex; not a complete list.'));col.append(xw);
 col.append($('div',{class:'note'},'Retrieved pages:'),hitList(r));return col}
function colFor(s,i){const r=runs[s.key]&&runs[s.key][i];if(!r){return $('div',{class:'col'},$('h3',{},s.label),metaBlock(s),chip(null))}
 if(s.key==='C'&&r.c_view)return colC(r,s);if(s.key==='C2')return colC2(r,s);
 const col=$('div',{class:'col'},$('h3',{},s.label),metaBlock(s));col.append(chip(r.label));
 if(r.coverage_verified===false)col.append($('div',{class:'note'},'Corpus coverage not human-verified: absence is never concluded.'));if(r.note)col.append($('div',{class:'note'},r.note));
 col.append($('div',{class:'note'},'Top '+(r.hits||[]).length+' retrieved pages:'),hitList(r));return col}
function cmpNote(i){const out=[];for(const[k,lab]of[['per_question','B2 and C (C-v0.1)'],['per_question_c2','B2 and C-v0.2']]){const c=(D.cmp[k]||{})[i];if(!c)continue;
 out.push(c.identical&&!c.pages.length?$('div',{class:'banner okb',id:'cmpq-'+k},'No pages retrieved by '+lab+' (no captured documents for this jurisdiction); no model call was made.'):c.identical?$('div',{class:'banner okb',id:'cmpq-'+k},lab+' retrieved identical ordered pages: '+c.pages.join(', ')):$('div',{class:'banner mis',id:'cmpq-'+k},'RETRIEVAL MISMATCH '+lab+': B2 pages '+c.b2.join(', ')+' vs '+c.c.join(', ')))}return $('div',{id:'cmpwrap'},out)}
function show(){const c=document.getElementById('content');c.textContent='';if(!cur){c.append($('p',{},'Select a question.'));return}
 const r=runs[S[0].key][cur];const top=S.filter(s=>['A','B1','B2'].includes(s.key)),ans=S.filter(s=>['C','C2'].includes(s.key));
 c.append($('h2',{},cur+' - '+r.jurisdiction),$('div',{class:'sub'},r.question||D.questions[cur]||''),cmpNote(cur),$('h4',{},'Retrieval systems'),$('div',{class:'cols3'},top.map(s=>colFor(s,cur))),
  $('h4',{},'Answer systems: C-v0.1 (historical, unchanged) vs C-v0.2'),$('div',{class:'cols2'},ans.map(s=>colFor(s,cur))));
 const dt=$('table',{id:'doctable'},$('tr',{},['Document','Version / date on document','Retrieved','SHA-256 (first 12)','Pages','Coverage human-verified','Captured-copy verification'].map(h=>$('th',{},h))));
 const own=Object.entries(D.docs).filter(([d,m])=>m.jurisdiction===r.jurisdiction);
 if(!own.length){dt.append($('tr',{},$('td',{colspan:'7'},'No documents captured for '+r.jurisdiction+'.')))}
 for(const[d,m]of own){const v=m.verification||{};dt.append($('tr',{},$('td',{},d),$('td',{},m.stated_version||'unknown'),$('td',{},m.retrieved||'unknown'),$('td',{},(m.sha256||'').slice(0,12)),$('td',{},m.pages||''),$('td',{},m.coverage_verified?'yes':'no'),
  $('td',{id:'ver-'+d},'manifest hash match: '+(v.manifest_match?'yes':'NO')+'; all runs used these exact captured pages: '+(v.runs_passages_match?'yes':'NO')+'; original PDF file '+(v.pdf_file?('found, hash match: '+(v.pdf_match?'yes':'NO')):'not in this folder, so it cannot be re-hashed here')+'. Live link below is separate and is never substituted.')))}
 c.append($('div',{class:'docs'},$('h2',{},'Document versions'),dt))}
function cfg(){const c=document.getElementById('content');c.textContent='';cur=null;list();
 c.append($('h2',{},'Run configuration and fingerprints'),$('p',{class:'note'},'Read from the stored run files. Red cells differ from the C-v0.1 run where they should be identical (B2 and C-v0.2 retrieval, and the model).'));
 const keys=[['spec_version','spec'],['spec_hash','spec hash (C: retrieval spec; C-v0.2: prompt hash in row below)'],['prompt_hash','prompt hash'],['embedder','embedder'],['model','LLM model'],['quote_matcher','quote matcher'],['checks_version','wording-checks version'],['query_set_hash','query-set hash'],['question_set_hash','question-set hash'],['k','top-k'],['rrf_k','RRF k'],['passages_sha256','passages sha256'],['juris_sha256','juris sha256'],['generated','generated']];
 const cs=S.find(s=>s.key==='C');const skip=['generated','spec_version','query_set_hash','prompt_hash','quote_matcher','checks_version'];
 const t=$('table',{id:'cfgtable'},$('tr',{},$('th',{},'field'),S.map(s=>$('th',{},s.label))));
 for(const[k,l]of keys){const cv=cs?cs.meta[k]:null;t.append($('tr',{},$('td',{},l),S.map(s=>{const v=s.meta[k];const bad=(s.key==='B2'||s.key==='C2')&&v!=null&&cv!=null&&String(v)!==String(cv)&&!skip.includes(k);return $('td',{class:bad?'bad':''},v==null?'-':String(v).slice(0,70))})))}
 t.append($('tr',{},$('td',{},'run file sha256'),S.map(s=>$('td',{},(s.file_sha||'').slice(0,16)))));c.append(t);
 c.append($('h2',{},'Checks'),$('ul',{id:'cfgchecks'},D.cmp.checks.map(x=>$('li',{class:x.ok?'':'bad'},(x.ok?'OK: ':'MISMATCH: ')+x.text))))}
document.getElementById('cfgbtn').onclick=cfg;
function banner(){const b=document.getElementById('cfgbanner');const bad=D.cmp.checks.filter(x=>!x.ok);const mock=S.some(s=>s.run.mock);
 if(!D.cmp.has_b2){b.className='banner mis';b.textContent='B2 (BM25 + BGE) or C run file is missing: C cannot be compared with its own retrieval baseline.';return}
 if(bad.length){b.className='banner mis';b.textContent='CONFIGURATION MISMATCH: '+bad.map(x=>x.text).join(' ; ');return}
 b.className='banner okb';b.textContent='B2, C-v0.1'+(D.cmp.has_c2?' and C-v0.2':'')+' use the same retrieval configuration and identical ordered retrieved pages on every question.'+(mock?' NOTE: the C-v0.2 column shown is a MOCK run (synthetic, not a model result).':'')}
function syntheticMarks(){if(!S.some(s=>s.run.mock||s.run.synthetic))return;const msg='SYNTHETIC / MOCK DATA - produced by a test script, not a language model. Nothing on this page is an experimental result. Do not cite, screenshot or share as evidence.';
 const cb=document.getElementById('cfgbanner');cb.textContent='SYNTHETIC / MOCK DATA. '+cb.textContent;
 try{document.title='SYNTHETIC - MOCK DATA - '+document.title}catch(e){}
 try{const t=$('div',{id:'synthbanner',style:'position:sticky;top:0;z-index:99;background:#b00020;color:#fff;font:700 15px sans-serif;padding:8px 12px;text-align:center'},msg);
  if(document.body&&document.body.insertBefore){document.body.insertBefore(t,document.body.firstChild);document.body.style.backgroundImage="repeating-linear-gradient(135deg,rgba(176,0,32,.05) 0 40px,transparent 40px 80px)"}}catch(e){}}
banner();list();show();syntheticMarks();

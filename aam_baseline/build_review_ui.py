#!/usr/bin/env python3
"""Build a self-contained evidence-review page (review.html) from run outputs. No server, no network, no keys.
Usage: python3 build_review_ui.py RESULTS_DIR OUT.html [--title TEXT] [--fixture]
RESULTS_DIR needs run_A.json, run_B.json, passages.jsonl, juris.json; run_C.json is optional (shown as 'not run' if absent).
--fixture marks the page 'SYNTHETIC FIXTURE - NOT RESULTS' (for interface tests only).
The page shows system outputs side by side, source pages, uncertainty and document versions. It makes no legal determinations
and every label is unverified until human gold labels exist.
"""
import argparse, json, sys
from pathlib import Path

HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AAM Planning Evidence Review</title>
<style>
:root{--bg:#f7f8fa;--card:#fff;--ink:#16202a;--mut:#5b6773;--line:#d9dee4;--ok:#1b7f4b;--warn:#a15c00;--bad:#b3261e;--info:#1f5fa8;--acc:#17324d}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--ink)}
header{background:var(--acc);color:#fff;padding:12px 18px}header h1{margin:0;font-size:17px}header p{margin:2px 0 0;font-size:12px;opacity:.85}
.banner{padding:8px 18px;font-size:12.5px;border-bottom:1px solid var(--line)}.banner.warn{background:#fff4e0;color:#6b3f00}.banner.fix{background:#fde7e7;color:#7a1710;font-weight:600}
main{display:grid;grid-template-columns:260px 1fr;min-height:70vh}aside{border-right:1px solid var(--line);background:#fff;padding:10px;overflow:auto;max-height:calc(100vh - 110px)}
aside select{width:100%;margin-bottom:8px;padding:5px}.q{display:block;width:100%;text-align:left;border:1px solid var(--line);background:#fff;border-radius:6px;padding:6px 8px;margin:0 0 5px;cursor:pointer;font:inherit}
.q.sel{border-color:var(--info);background:#eaf2fb}.q small{color:var(--mut);display:block}
section.content{padding:14px 18px;overflow:auto}h2{font-size:15px;margin:0 0 4px}.sub{color:var(--mut);margin-bottom:10px}
.cols{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.col{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px}
.col h3{margin:0 0 6px;font-size:13px}.chip{display:inline-block;border-radius:10px;padding:1px 8px;font-size:12px;font-weight:600;border:1px solid}
.l-Found{color:var(--ok);border-color:var(--ok)}.l-Ambiguous{color:var(--warn);border-color:var(--warn)}.l-Needs{color:var(--bad);border-color:var(--bad)}.l-Not{color:var(--info);border-color:var(--info)}.l-none{color:var(--mut);border-color:var(--line)}
.hit{border-top:1px solid var(--line);padding:6px 0}.hit button{background:none;border:0;color:var(--info);cursor:pointer;font:inherit;font-weight:600;padding:0;text-decoration:underline}
.tag{font-size:11px;border-radius:4px;padding:0 5px;margin-left:4px;background:#eef1f4;color:var(--mut)}.tag.t{background:#fff0d9;color:#7a4a00}.tag.g{background:#e3f4ea;color:#14633a}.tag.r{background:#fde7e7;color:#8a1a14}
.note{font-size:12px;color:var(--mut);margin:4px 0}.snip{font-size:12px;color:#33414d}.cite{border-left:3px solid var(--ok);padding:2px 8px;margin:6px 0;background:#f2faf5}.cite.rej{border-color:var(--bad);background:#fdf3f2}
table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{border:1px solid var(--line);padding:4px 6px;text-align:left;vertical-align:top}th{background:#eef1f4}
#viewer{position:fixed;right:0;top:0;bottom:0;width:min(560px,92vw);background:#fff;border-left:2px solid var(--acc);box-shadow:-4px 0 14px rgba(0,0,0,.15);display:none;flex-direction:column}
#viewer.open{display:flex}#viewer header{display:flex;justify-content:space-between;align-items:center}#viewer button{background:#fff;border:0;border-radius:4px;padding:2px 8px;cursor:pointer}
#vbody{padding:12px 16px;overflow:auto;white-space:pre-wrap;font:12.5px/1.5 ui-monospace,Menlo,Consolas,monospace}mark{background:#ffe58a}mark.c{background:#b8ebc9}
.docs{margin-top:16px}@media(max-width:900px){main{grid-template-columns:1fr}.cols{grid-template-columns:1fr}aside{max-height:none}}
</style></head><body>
<header><h1 id="ttl">AAM Planning Evidence Review</h1><p>Locate and cite zoning provisions. Shows evidence and uncertainty; makes no legal compliance determination. A human planner decides.</p></header>
<div id="fix" class="banner fix" style="display:none">SYNTHETIC FIXTURE - NOT RESULTS. This page was built from made-up data to test the interface.</div>
<div class="banner warn">No human gold labels exist yet. Every label below is an unverified system output, not a verified answer. Table pages must be read in the original PDF.</div>
<main><aside><select id="jf"></select><div id="qs"></div></aside><section class="content" id="content"></section></main>
<div id="viewer"><header><span id="vt"></span><button id="vc">Close</button></header><div id="vbody"></div></div>
<script id="data" type="application/json">__DATA__</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent);
const $=(t,a,...k)=>{const e=document.createElement(t);for(const[x,y]of Object.entries(a||{}))x==='class'?e.className=y:e[x]=y;for(const c of k.flat())if(c!=null)e.append(c.nodeType?c:document.createTextNode(String(c)));return e};
if(D.fixture){document.getElementById('fix').style.display='block';document.getElementById('ttl').textContent+=' (fixture)'}
const sysIds=['A','B','C'];const runs={};for(const s of sysIds)if(D.runs[s])runs[s]=Object.fromEntries(D.runs[s].results.map(r=>[r.id,r]));
const ids=D.runs.A.results.map(r=>r.id);const jur=[...new Set(D.runs.A.results.map(r=>r.jurisdiction))];
const jf=document.getElementById('jf');jf.append($('option',{value:''},'All jurisdictions'));jur.forEach(j=>jf.append($('option',{value:j},j)));
let cur=null;
function chip(l){if(!l)return $('span',{class:'chip l-none'},'not run');const k=l.startsWith('Found')?'Found':l.startsWith('Ambig')?'Ambiguous':l.startsWith('Needs')?'Needs':l.startsWith('Not')?'Not':'none';return $('span',{class:'chip l-'+k},l)}
function list(){const q=document.getElementById('qs');q.textContent='';ids.filter(i=>!jf.value||runs.A[i].jurisdiction===jf.value).forEach(i=>{const r=runs.A[i];const b=$('button',{class:'q'+(i===cur?' sel':''),onclick:()=>{cur=i;list();show()}},i,$('small',{},r.jurisdiction+' - '+(r.question||D.questions[i]||'')));q.append(b)})}
jf.onchange=()=>{list()};
function view(doc,page,hl,quote){const p=D.pages[doc+':'+page];document.getElementById('vt').textContent=doc+' - page '+page;const body=document.getElementById('vbody');body.textContent='';
 if(!p){body.textContent='Page text not embedded.';document.getElementById('viewer').classList.add('open');return}
 let t=p,ranges=[];const low=t.toLowerCase();
 (hl||[]).forEach(w=>{let i=0;const x=w.replace(/\*$/,'').toLowerCase();while((i=low.indexOf(x,i))>=0){ranges.push([i,i+x.length,'']);i+=x.length}});
 if(quote){const flat=t.replace(/\s+/g,' ');const nq=quote.replace(/\s+/g,' ').toLowerCase();const j=flat.toLowerCase().indexOf(nq);if(j>=0&&flat.length===t.length){ranges.push([j,j+nq.length,'c'])}}
 ranges.sort((a,b)=>a[0]-b[0]);let pos=0;for(const[s,e,c]of ranges){if(s<pos)continue;body.append(t.slice(pos,s));body.append($('mark',{class:c},t.slice(s,e)));pos=e}body.append(t.slice(pos));
 document.getElementById('viewer').classList.add('open')}
document.getElementById('vc').onclick=()=>document.getElementById('viewer').classList.remove('open');
function hitList(r,sys){const c=$('div');if(!r.hits||!r.hits.length)c.append($('div',{class:'note'},'No pages retrieved.'));
 r.hits.forEach(h=>{const tags=[];const et=h.evidence_type||'';if(et.startsWith('no spec term'))tags.push($('span',{class:'tag'},'no keyword on page'));else if(et)tags.push($('span',{class:'tag g'},et));
  if(h.needs_original_pdf_check)tags.push($('span',{class:'tag t'},'table-like: check original PDF'));if(h.superseded_document)tags.push($('span',{class:'tag r'},'superseded'));if(h.cited)tags.push($('span',{class:'tag g'},'cited by C'));
  const terms=[].concat(h.exact||[],h.related||[]);
  c.append($('div',{class:'hit'},$('button',{onclick:()=>view(h.doc_id,h.page,terms,null)},'p.'+h.page),$('span',{class:'tag'},h.doc_id),tags,
   (h.bm25_rank!=null||h.dense_rank!=null)?$('div',{class:'note'},'keyword rank '+(h.bm25_rank??'-')+', semantic rank '+(h.dense_rank??'-')):null,$('div',{class:'snip'},(h.snippet||'').slice(0,170)+'...')))});return c}
function colFor(s,i){const r=(runs[s]||{})[i];const name={A:'A: keyword (frozen A-v0.2)',B:'B: hybrid retrieval',C:'C: hybrid + LLM analysis'}[s];const col=$('div',{class:'col'},$('h3',{},name));
 if(!r){col.append(chip(null),$('div',{class:'note'},s==='C'?'System C has not been run on real documents yet.':'No run file.'));return col}
 col.append(chip(r.label));if(r.coverage_verified===false)col.append($('div',{class:'note'},'Corpus coverage not human-verified: absence is never concluded.'));
 if(r.note)col.append($('div',{class:'note'},r.note));
 if(s==='C'){if(r.summary)col.append($('p',{},r.summary));
  if(r.applicability)col.append($('div',{class:'note'},'Applies to: '+r.applicability.applies_to+' | Conditions: '+r.applicability.conditions+' | Limits: '+r.applicability.limits));
  if(r.uncertainty)col.append($('div',{class:'note'},'Model uncertainty: '+r.uncertainty.level+' - '+r.uncertainty.reasons));
  (r.citations||[]).forEach(c=>col.append($('div',{class:'cite'},$('button',{onclick:()=>view(c.doc_id,c.page,[],c.quote),style:'background:none;border:0;color:#1f5fa8;cursor:pointer;font-weight:600;text-decoration:underline;padding:0'},c.doc_id+' p.'+c.page),(c.evidence_without_keyword?$('span',{class:'tag t'},'no keyword on page'):null),$('div',{class:'snip'},'"'+c.quote+'"'))));
  (r.rejected_citations||[]).forEach(c=>col.append($('div',{class:'cite rej'},'Rejected citation: '+(c.doc_id||'')+' p.'+(c.page||'')+' - '+c.why)))}
 col.append($('div',{class:'note'},'Top '+(r.hits||[]).length+' retrieved pages:'),hitList(r,s));return col}
function show(){const c=document.getElementById('content');c.textContent='';if(!cur){c.append($('p',{},'Select a question.'));return}
 const r=runs.A[cur];c.append($('h2',{},cur+' - '+r.jurisdiction),$('div',{class:'sub'},r.question||D.questions[cur]||''),$('div',{class:'cols'},sysIds.map(s=>colFor(s,cur))));
 const dt=$('table',{},$('tr',{},['Document','Version / date on document','Retrieved','SHA-256 (first 12)','Pages','Coverage human-verified'].map(h=>$('th',{},h))));
 const own=Object.entries(D.docs).filter(([d,m])=>m.jurisdiction===r.jurisdiction);
 if(!own.length){dt.append($('tr',{},$('td',{colspan:'6'},'No documents captured for '+r.jurisdiction+'.')))}
 for(const[d,m]of own){dt.append($('tr',{},$('td',{},d),$('td',{},m.stated_version||'unknown'),$('td',{},m.retrieved||'unknown'),$('td',{},(m.sha256||'').slice(0,12)),$('td',{},m.pages||''),$('td',{},m.coverage_verified?'yes':'no')))}
 c.append($('div',{class:'docs'},$('h2',{},'Document versions'),dt))}
list();show();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--title", default=""); ap.add_argument("--fixture", action="store_true"); ap.add_argument("--annotations", help="workbook to read question text from")
    a = ap.parse_args(); R = Path(a.results)
    runs = {s: json.load(open(R / f"run_{s}.json")) for s in "ABC" if (R / f"run_{s}.json").exists()}
    if "A" not in runs:
        sys.exit("run_A.json is required")
    juris = json.load(open(R / "juris.json"))
    pages = {}
    for l in (R / "passages.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            p = json.loads(l); pages[(p["doc_id"], p["page"])] = p
    need, sha, count = set(), {}, {}
    for (d, pg), p in pages.items():
        sha[d] = p["sha256"]; count[d] = count.get(d, 0) + 1
    for r in runs.values():
        for q in r["results"]:
            for h in q["hits"]:
                need.add((h["doc_id"], h["page"]))
    meta, cov = {}, {}
    for j, v in juris.items():
        if isinstance(v, dict):
            for d in v.get("documents", []):
                meta[d] = dict(v.get("document_meta", {}).get(d, {}), jurisdiction=j); cov[d] = bool(v.get("coverage_verified"))
    docs = {d: dict(m, sha256=sha.get(d, ""), pages=count.get(d), coverage_verified=cov.get(d, False)) for d, m in meta.items()}
    qtext = {}
    if a.annotations:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import system_a_keyword as A
        qtext = {str(r["ID"]): str(r.get("Question") or "") for r in A.read_sheet(a.annotations) if r.get("ID")}
    for q in runs["A"]["results"]:
        qtext.setdefault(q["id"], q.get("question") or "")
    data = dict(runs=runs, docs=docs, fixture=a.fixture, questions=qtext,
                pages={f"{d}:{p}": pages[(d, p)]["text"] for (d, p) in sorted(need) if (d, p) in pages})
    blob = json.dumps(data).replace("</", "<\\/")
    html = HTML.replace("__DATA__", blob)
    if a.title:
        html = html.replace("AAM Planning Evidence Review</h1>", a.title + "</h1>")
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"wrote {a.out} ({len(html)//1024} KB; {len(data['pages'])} embedded pages; systems {''.join(runs)})")


if __name__ == "__main__":
    main()

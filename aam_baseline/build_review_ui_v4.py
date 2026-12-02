#!/usr/bin/env python3
"""Review interface v4 (Sprint D8B): v3 plus C-v0.2 and captured-document verification. Static page; no server, network or key.
Usage: python3 -I build_review_ui_v4.py RESULTS_DIR OUT.html --c2 RUN_C2.json [--fixture]     (refuses to overwrite OUT; modifies no input)
Captured evidence (page text embedded from passages.jsonl, hash-checked) and live official PDF links are shown separately; the live PDF is never fetched or substituted."""
import argparse, hashlib, json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_review_ui_v3 as V3


def sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def verify_docs(R, systems, docs, pages_by_doc):
    pas = sha_file(R / "passages.jsonl")
    manifest = (next((s for s in systems if s["key"] == "A"), systems[0])["run"].get("inputs", {}).get("corpus_manifest") or {})
    for d, m in docs.items():
        pdfs = list(R.parent.glob(f"**/{Path(m.get('source_url', 'x/none.pdf')).name}")) if m.get("source_url") else []
        pdfs = [p for p in pdfs if ".cache" not in p.parts]
        m["verification"] = dict(manifest_match=bool(manifest.get(d)) and manifest[d].get("sha256") == m.get("sha256") and bool(m.get("sha256")),
                                 runs_passages_match=all(s["run"].get("inputs", {}).get("passages_sha256") == pas for s in systems),
                                 pdf_file=bool(pdfs), pdf_match=bool(pdfs) and sha_file(pdfs[0]) == m.get("sha256"))


def workbook_questions(path):
    """ID -> Question text read (read-only) from the annotation workbook; {} if unreadable."""
    try:
        import system_a_keyword as A
        return {str(r["ID"]).strip(): str(r["Question"]).strip() for r in A.read_sheet(str(path)) if r.get("ID") and r.get("Question")}
    except Exception:
        return {}


def build(R, out, c2_path=None, fixture=False, annotations=None):
    R = Path(R)
    if Path(out).exists():
        raise SystemExit(f"{out} exists; refusing to overwrite")
    juris = json.load(open(R / "juris.json")); pages = {}
    for l in (R / "passages.jsonl").read_text(encoding="utf-8").splitlines():
        if l.strip():
            p = json.loads(l); pages[(p["doc_id"], p["page"])] = p
    systems = V3.load_systems(R); byk = {s["key"]: s for s in systems}
    if "C" in byk:
        V3.c_views(R, byk["C"], pages)
    cmp = V3.compare(byk); cmp["per_question_c2"] = {}; cmp["has_c2"] = False
    if c2_path:
        run = json.load(open(c2_path)); ret = run.get("retrieval", {}); inp = run.get("inputs", {})
        meta = dict(spec_version=run["spec_version"], spec_hash=ret.get("spec", "").split("/")[-1], prompt_hash=run.get("spec_hash"), embedder=ret.get("embedder"), model=run.get("llm_model"),
                    quote_matcher=run.get("quote_matcher"), checks_version=run.get("checks_version"), question_set_hash=inp.get("question_set_hash"), k=run.get("k"), rrf_k=ret.get("rrf_k"),
                    passages_sha256=inp.get("passages_sha256"), juris_sha256=inp.get("juris_sha256"), generated=run.get("generated"))
        systems.append(dict(key="C2", label="C-v0.2: BGE retrieval + claim-level LLM" + (" (MOCK)" if run.get("mock") else ""), file=Path(c2_path).name, file_sha=sha_file(c2_path), meta=meta, run=run))
        byk["C2"] = systems[-1]; cmp["has_c2"] = True
        if "B2" in byk:
            b2 = byk["B2"]; bq = {r["id"]: r for r in b2["run"]["results"]}
            for fld, lab in (("embedder", "embedder"), ("rrf_k", "RRF constant"), ("k", "top-k"), ("passages_sha256", "passages fingerprint"), ("question_set_hash", "question-set hash"), ("juris_sha256", "jurisdiction-metadata fingerprint")):
                x, y = b2["meta"].get(fld), meta.get(fld)
                cmp["checks"].append(dict(ok=str(x) == str(y), text=f"C-v0.2 {lab}: B2={str(x)[:24]} C-v0.2={str(y)[:24]}"))
            if "C" in byk:
                cmp["checks"].append(dict(ok=run.get("llm_model") == byk["C"]["meta"].get("model") or bool(run.get("mock")), text=f"C-v0.2 model {run.get('llm_model')} vs C-v0.1 model {byk['C']['meta'].get('model')}" + (" (mock run)" if run.get("mock") else "")))
            for r in run["results"]:
                bp = [(h["doc_id"], h["page"]) for h in bq.get(r["id"], {}).get("hits", [])]; cp = [(h["doc_id"], h["page"]) for h in r["hits"]]
                cmp["per_question_c2"][r["id"]] = dict(identical=bp == cp and r["id"] in bq, b2=[p for _, p in bp], c=[p for _, p in cp], pages=[p for _, p in cp])
            n = sum(v["identical"] for v in cmp["per_question_c2"].values())
            cmp["checks"].append(dict(ok=n == len(cmp["per_question_c2"]), text=f"identical ordered retrieved pages for B2 and C-v0.2 on {n}/{len(cmp['per_question_c2'])} questions"))
    cnt, shas = {}, {}
    for (d, pg), p in pages.items():
        shas[d] = p["sha256"]; cnt[d] = cnt.get(d, 0) + 1
    docs = {}
    for j, v in juris.items():
        if isinstance(v, dict):
            for d in v.get("documents", []):
                docs[d] = dict(v.get("document_meta", {}).get(d, {}), jurisdiction=j, sha256=shas.get(d, ""), pages=cnt.get(d), coverage_verified=bool(v.get("coverage_verified")))
    verify_docs(R, systems, docs, None)
    need = {(h["doc_id"], h["page"]) for s in systems for q in s["run"]["results"] for h in q["hits"]}
    for s in systems:
        if s["key"] == "C":
            for r in s["run"]["results"]:
                need |= {(c["doc_id"], int(c["page"])) for c in r["c_view"]["valid"] + r["c_view"]["rejected"] if c.get("page") is not None}
        if s["key"] == "C2":
            for r in s["run"]["results"]:
                need |= {(c["doc_id"], int(c["page"])) for c in r.get("citations", [])}
    # D8D: question text comes from the original workbook (the A run carries no text; the old setdefault("") let that empty value win)
    wb = workbook_questions(annotations or (Path(R) / "annotations_run1.xlsx"))
    qtext, qmismatch = {}, []
    for s in systems:
        for q in s["run"]["results"]:
            if q.get("question") and wb.get(q["id"]) and q["question"].strip() != wb[q["id"]]:
                qmismatch.append(dict(id=q["id"], system=s["key"]))
            if not qtext.get(q["id"]):
                qtext[q["id"]] = wb.get(q["id"]) or q.get("question") or ""
    for s in systems:                                        # retrieval query strings are only a last resort (they are not the question)
        for q in s["run"]["results"]:
            if not qtext.get(q["id"]):
                qtext[q["id"]] = q.get("query") or ""
    qsource = "annotation workbook (read-only), fallback to run text" if wb else "run files only (workbook unreadable)"
    data = dict(systems=[dict(key=s["key"], label=s["label"], file=s["file"], file_sha=s["file_sha"], meta=s["meta"], run=s["run"]) for s in systems], docs=docs, cmp=cmp, fixture=fixture, questions=qtext, questions_source=qsource, question_text_mismatches=qmismatch,
                pages={f"{d}:{p}": pages[(d, p)]["text"] for (d, p) in sorted(need) if (d, p) in pages})
    js = (HERE / "review_v3.js").read_text(encoding="utf-8")
    tail = "banner();list();show();"
    assert js.rstrip().endswith(tail)
    js = js.rstrip()[:-len(tail)] + (HERE / "review_v4_extra.js").read_text(encoding="utf-8")
    html = (HERE / "review_v3_template.html").read_text(encoding="utf-8").replace("Review v3", "Review v4.1").replace("</style>", ".cols3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.cols2{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}a.live{color:#7a4a00}.wf{margin-left:6px}@media(max-width:1100px){.cols3,.cols2{grid-template-columns:1fr}}</style>")
    html = html.replace("__SCRIPT__", js).replace("__DATA__", json.dumps(data).replace("</", "<\\/"))
    Path(out).write_text(html, encoding="utf-8")
    print(f"wrote {out} ({len(html)//1024} KB; systems {[s['key'] for s in systems]})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--c2"); ap.add_argument("--fixture", action="store_true"); ap.add_argument("--annotations")
    a = ap.parse_args(); build(a.results, a.out, a.c2, a.fixture, a.annotations)

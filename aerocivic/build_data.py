#!/usr/bin/env python3
"""AeroCivic data bundle builder. Reads ONLY existing verified artifacts (never writes to them, never calls a model or the network) and writes
aerocivic/data/bundle.json for the offline app. Needs openpyxl (the workbook is read with the project's own reader); the app itself needs only the stdlib.

Result kinds recorded in the bundle:  saved_real_run (a model run that was really made and stored) | deterministic_saved (no AI) | not_available.
Synthetic or mock runs are refused. Nothing is invented: a field the artifacts do not hold is null or listed as unavailable.
Usage (repo root):  python3 aerocivic/build_data.py [--e2 results/c2/run_C2_E2_stage1_....json] [--out aerocivic/data/bundle.json] [--force]"""
import argparse, hashlib, json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "aam_baseline"))
import system_a_keyword as A
import compare_exec_v2 as CMP

SRC = dict(workbook="results/annotations_run1.xlsx", passages="results/passages.jsonl", juris="results/juris.json", sources="aam_baseline/SOURCES.json",
           run_A="results/run_A.json", run_B1="results/run_B.json", run_B2="results/run_B2_bge.json", run_C1="results/run_C.json",
           run_C2="results/c2/run_C2_dev10_google_gemini-2.5-flash.json", trace_C2="results/c2/trace_C2_dev10_google_gemini-2.5-flash.jsonl",
           audit="results/audit_runs.json", comparison="results/comparison.json", pdf="captured/pbc_article4/Article4.pdf",
           repro1="results/run_B2_bge_repro1.json", repro2="results/run_B2_bge_repro2.json")
TOPIC = {1: "Definitions", 2: "Definitions", 3: "Where facilities are allowed", 4: "Permitted vs conditional use", 5: "Approval process", 6: "Airport compatibility",
         7: "Noise", 8: "State and federal approvals", 9: "Dimensions and setbacks", 10: "References to other code sections"}
KNOWN_GAPS = [dict(item="Article 16, Airport Regulations (Palm Beach ULDC)", why="referenced from captured pages; not captured", where="docs/C_V0_2_DEV10_AUDIT.md"),
              dict(item="Article 2.B (Palm Beach ULDC)", why="referenced from captured pages; not captured", where="docs/C_V0_2_DEV10_AUDIT.md"),
              dict(item="Article 5.E, Performance Standards (noise)", why="referenced from the excavation noise provision on p.193; not captured", where="docs/C_V0_2_DEV10_AUDIT.md"),
              dict(item="Tables 4.A.9.A-B", why="referenced; not captured", where="docs/C_V0_2_DEV10_AUDIT.md"),
              dict(item="F.S. 125.022(4), Development Permits", why="state statute cited on p.135; not captured", where="docs/C_V0_2_DEV10_AUDIT.md"),
              dict(item="p.133 use-matrix image", why="needs a human read of the original PDF (table-like page)", where="docs/hb1093_verification.md and the D8D audit")]
PLANNED = [
    dict(doc_id="lakeland_ldc", title="Lakeland land development code (document to be selected)", jurisdiction="Lakeland", authority_type="binding_regulation", status="not_ingested",
         note="Manual capture pending (docs/MANUAL_CAPTURE.md). No text, version, URL or hash exists in this project."),
    dict(doc_id="orlando_ldc", title="Orlando land development code (document to be selected)", jurisdiction="Orlando", authority_type="binding_regulation", status="not_ingested",
         note="Manual capture pending (docs/MANUAL_CAPTURE.md). No text, version, URL or hash exists in this project."),
    dict(doc_id="fdot_guidance", title="FDOT guidance (documents to be selected by the team)", jurisdiction="Florida (state)", authority_type="technical_guidance", status="not_ingested",
         note="Placeholder category only. No document has been chosen or captured."),
    dict(doc_id="faa_guidance", title="FAA guidance (documents to be selected by the team)", jurisdiction="United States (federal)", authority_type="technical_guidance", status="not_ingested",
         note="Placeholder category only. No document has been chosen or captured."),
    dict(doc_id="research_literature", title="Research literature (none selected)", jurisdiction="n/a", authority_type="research_literature", status="not_ingested",
         note="Kept separate from binding regulations and technical guidance. Nothing ingested."),
]

DEMO_SCENARIOS = [
    dict(id="S1", title="1. Successful evidence retrieval", shows="Retrieval with checked quotation", jurisdiction="Palm Beach", qid="PBC-01",
         what="Ask for the explicit definition of a vertiport. The saved analysis returns the definition with the exact quotation and its page, and both AI versions agree.",
         caveat="Quote check is structural. The review flag about F.S. 125.022(4) is a page-level reference that this definition does not depend on."),
    dict(id="S2", title="2. Conditional regulatory reasoning", shows="Conditions, thresholds, approval type", jurisdiction="Palm Beach", qid="PBC-04",
         what="Ask whether a heliport is permitted by right or needs conditional use approval. The saved answer separates the cases by accessory use, district, parcel size and distance (for example 1,000 feet from residential use) and quotes each rule.",
         caveat="This is the earlier AI version (C-v0.1). The claim-level analysis did not finish for this question (answer cut off), and the app says so. The planner must read page 135."),
    dict(id="S3", title="3. Responsible abstention", shows="Missing evidence, no guessing", jurisdiction="Palm Beach", qid="PBC-07",
         what="Ask about noise rules for aviation facilities. The only noise provisions on the captured pages concern excavation, so both AI versions decline to answer. Then switch to Lakeland: no documents are captured, so the app shows a clear no-evidence state.",
         caveat="Abstaining is not proof that no rule exists. Article 5.E (performance standards) is referenced but not captured."),
]
ROADMAP = [
    dict(id="R1", title="Florida-wide document ingestion", status="proposed",
         exists_today="Capture, hashing and page-level ingestion work for PDFs; the knowledge base records authority type, version, URL, capture date and hash; Palm Beach Article 4 is ingested.",
         next_steps="Capture Lakeland and Orlando (docs/MANUAL_CAPTURE.md); add HTML/code-platform capture; add FDOT and FAA guidance as technical guidance; expand county by county with a coverage checklist for each."),
    dict(id="R2", title="Regulatory versioning", status="proposed",
         exists_today="Each document stores its stated version and capture date, and the schema has a superseded-documents field.",
         next_steps="Keep dated snapshots, add an 'as of' date selector, show differences between supplements, and flag answers that rest on superseded text."),
    dict(id="R3", title="Geospatial integration", status="proposed",
         exists_today="Only a schematic Florida outline with city-centre markers. No parcel, zoning or airspace data.",
         next_steps="Link parcels to zoning districts so the right district rules are retrieved; add airspace and airport-proximity layers. Output would still be evidence, never a suitability or approval finding."),
    dict(id="R4", title="Professional human review", status="proposed",
         exists_today="Every result is labelled 'not reviewed by a human'. An annotation workbook for 30 gold labels exists; all labels are pending.",
         next_steps="Reviewer sign-in, accept/reject per claim, comments, reviewer name and date, audit trail, and measured accuracy once independent labels exist."),
    dict(id="R5", title="Complete claim-level analysis runs", status="proposed",
         exists_today="Execution layer E-v2 is built and tested offline; Stage 1 (one question) is prepared for approval.",
         next_steps="Run the staged reruns, then the full question set, then unseen jurisdictions under the unseen protocol."),
]


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(rel): return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def hits_of(rec, n=5):
    return [dict(doc_id=h.get("doc_id"), page=h.get("page"), evidence_type=h.get("evidence_type"), cited=h.get("cited"), snippet=(h.get("snippet") or "")[:200]) for h in (rec.get("hits") or [])[:n]]


def refuse_synthetic(run, name):
    if run.get("synthetic") or run.get("mock"):
        raise SystemExit(f"{name} is a synthetic/mock run; refusing to put it in the app bundle.")


def c2_block(rec, legacy, trace):
    status, detail = CMP.derive_legacy(rec, trace, 1600) if legacy else (rec["exec"]["status"], rec["exec"].get("reason") or "")
    rs = rec.get("review_status") or {}
    xr = rec.get("cross_references") or {}
    return dict(exec_status=status, exec_detail=detail, derived_from_legacy_fields=legacy, review_status=rs.get("status"),
                review_reasons=[dict(code=x.get("code"), detail=x.get("detail")) for x in rs.get("reasons", [])], counts=rs.get("counts"),
                claims=rec.get("claims") or [], citations=[{k: c.get(k) for k in ("id", "doc_id", "page", "quote", "why_relevant", "status", "why")} for c in rec.get("citations") or []],
                cross_references=dict(on_cited_pages=xr.get("on_cited_pages", []), unresolved_on_cited_pages=xr.get("unresolved_on_cited_pages", [])),
                model_abstained=rec.get("model_abstained"), latency_s=rec.get("latency_s"), semantic_entailment=rec.get("semantic_entailment", "not_checked"))


def build(a):
    for k, rel in SRC.items():
        if not (ROOT / rel).exists() and k not in ("repro1", "repro2"):
            raise SystemExit(f"missing source artifact: {rel}")
    juris = load(SRC["juris"]); passages = [json.loads(l) for l in (ROOT / SRC["passages"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    rows = [r for r in A.read_sheet(str(ROOT / SRC["workbook"])) if r.get("ID")]
    runs = {k: load(SRC[k]) for k in ("run_A", "run_B1", "run_B2", "run_C1", "run_C2")}
    for k in ("run_C1", "run_C2"): refuse_synthetic(runs[k], k)
    by = {k: {r["id"]: r for r in v["results"]} for k, v in runs.items()}
    trace = {t["id"]: t for t in (json.loads(l) for l in (ROOT / SRC["trace_C2"]).read_text().splitlines() if l.strip())}
    e2 = None
    if a.e2:
        e2 = json.load(open(a.e2)); refuse_synthetic(e2, "--e2")
        if "exec" not in e2: raise SystemExit("--e2 must be an E-v2 run (it has no exec block).")
    questions, results = [], {}
    for r in rows:
        qid, j = str(r["ID"]).strip(), r["Jurisdiction"]
        has = j in juris and bool(juris[j]["documents"])
        n = int(qid.split("-")[1])
        questions.append(dict(id=qid, jurisdiction=j, text=str(r["Question"]).strip(), topic=TOPIC.get(n) if qid.startswith("PBC") else None, has_captured_documents=has))
        if not has: continue
        c1, c2 = by["run_C1"][qid], by["run_C2"][qid]
        res = dict(
            A=dict(kind="deterministic_saved", label=by["run_A"][qid].get("label"), hits=hits_of(by["run_A"][qid])),
            B1=dict(kind="deterministic_saved", label=by["run_B1"][qid].get("label"), hits=hits_of(by["run_B1"][qid])),
            B2=dict(kind="deterministic_saved", label=by["run_B2"][qid].get("label"), hits=hits_of(by["run_B2"][qid])),
            C1=dict(kind="saved_real_run", label=c1.get("label"), summary=c1.get("summary"), applicability=c1.get("applicability"), uncertainty=c1.get("uncertainty"),
                    citations=[dict(doc_id=c.get("doc_id"), page=c.get("page"), quote=c.get("quote")) for c in c1.get("citations") or []],
                    rejected_citations=len(c1.get("rejected_citations") or []), model_abstained=c1.get("model_abstained"), llm_error=c1.get("llm_error"), hits=hits_of(c1)),
            C2=dict(kind="saved_real_run", **c2_block(c2, True, trace.get(qid))))
        if e2:
            rec = next((x for x in e2["results"] if x["id"] == qid), None)
            if rec and rec["exec"]["status"] not in ("not_selected", "no_corpus"):
                res["C2E"] = dict(kind="saved_real_run", **c2_block(rec, False, None))
        results[qid] = res
    cmp_rep = CMP.build(runs["run_C1"], runs["run_C2"], trace)
    def acct(run): return run.get("accounting")
    def counts(run):
        out = {}
        for r in run["results"]:
            if r.get("hits"): out[r["label"]] = out.get(r["label"], 0) + 1
        return out
    repro = None
    if (ROOT / SRC["repro1"]).exists() and (ROOT / SRC["repro2"]).exists():
        pages = lambda run: {r["id"]: [(h["doc_id"], h["page"]) for h in r["hits"]] for r in run["results"] if r.get("hits")}
        base = pages(runs["run_B2"]); same = lambda f: sum(1 for q, v in pages(load(SRC[f])).items() if base.get(q) == v)
        repro = dict(what="top-5 ordered pages of B2 (BGE) rerun twice vs the stored B2 run", questions=len(base), identical_repro1=same("repro1"), identical_repro2=same("repro2"))
    audit = load(SRC["audit"]); comp = load(SRC["comparison"])["summary"]
    evaluation = dict(
        systems=[
            dict(id="A", name="Keyword rules (A-v0.2)", kind="deterministic_saved", spec=f"{runs['run_A']['spec_version']}/{runs['run_A']['spec_hash']}", generated=runs["run_A"]["generated"], labels=counts(runs["run_A"]), cost_usd=0.0, ai_used=False, latency=comp.get("latency", {}).get("A_end_to_end_s_median_of_3")),
            dict(id="B1", name="Hybrid search, LSA (B-v0.1)", kind="deterministic_saved", spec=f"{runs['run_B1']['spec_version']}/{runs['run_B1']['spec_hash']}", generated=runs["run_B1"]["generated"], labels=counts(runs["run_B1"]), cost_usd=0.0, ai_used=False, timings=runs["run_B1"].get("timings"), embedder=runs["run_B1"].get("embedder")),
            dict(id="B2", name="Hybrid search, BGE (B-v0.2)", kind="deterministic_saved", spec=f"{runs['run_B2']['spec_version']}/{runs['run_B2']['spec_hash']}", generated=runs["run_B2"]["generated"], labels=counts(runs["run_B2"]), cost_usd=0.0, ai_used=False, timings=runs["run_B2"].get("timings"), embedder=runs["run_B2"].get("embedder")),
            dict(id="C1", name="AI analysis with checked quotes (C-v0.1)", kind="saved_real_run", spec=f"{runs['run_C1']['spec_version']}/{runs['run_C1']['spec_hash']}", generated=runs["run_C1"]["generated"], labels=counts(runs["run_C1"]), model=runs["run_C1"].get("llm_model"), accounting=acct(runs["run_C1"]), cost_usd=(acct(runs["run_C1"]) or {}).get("provider_cost_usd_reported"), ai_used=True),
            dict(id="C2", name="Claim-level AI analysis (C-v0.2), Dev-10 run", kind="saved_real_run", spec=f"{runs['run_C2']['spec_version']}/{runs['run_C2']['spec_hash']}", generated=runs["run_C2"]["generated"], labels=counts(runs["run_C2"]), model=runs["run_C2"].get("llm_model"), accounting=acct(runs["run_C2"]), cost_usd=(acct(runs["run_C2"]) or {}).get("provider_cost_usd_reported"), ai_used=True,
                 completion=dict(banner=cmp_rep["incompleteness_banner"], denominator=cmp_rep["denominator"], status_counts=cmp_rep["status_counts"], run_status=cmp_rep["run_status"], derived_from_legacy_fields=True,
                                 note="The D8D run used the earlier execution layer, which recorded no run status and exited 0. Statuses are derived; truncation is inferred from tokens near the cap.")),
        ],
        e2_stage1=(dict(run_status=e2.get("run_status"), exec=e2["exec"], accounting=e2.get("accounting"), generated=e2.get("generated")) if e2 else None),
        reproducibility=dict(b2_rerun=repro, retrieval_agreement_between_systems=audit.get("label_agreement"), mean_top5_overlap=audit.get("jaccard_top5_mean"),
                             note="Overlap and agreement are descriptive. There are no gold labels, so none of this measures accuracy."),
        limitations=["All 30 gold labels are pending independent human annotation: no accuracy, precision or recall is reported.",
                     "Only Palm Beach County ULDC Article 4 is captured; coverage is not verified as complete.",
                     "Lakeland, Orlando, FDOT and FAA documents are not ingested.",
                     "Quote checks are structural (the quoted words appear on the cited page). They do not prove the quote supports the claim.",
                     "The C-v0.2 Dev-10 run is incomplete (see banner). It is a historical development experiment.",
                     "Nothing in this application is a compliance determination, legal advice or a statement that any location is approved or suitable."])
    cls = json.loads((ROOT / "aerocivic/data/document_classification.json").read_text(encoding="utf-8"))
    kb_docs, extra_sources = [], {}
    for jname, jv in juris.items():
        for doc_id in jv["documents"]:
            c = cls.get(doc_id)
            if not c or c.get("authority_type") not in ("binding_regulation", "technical_guidance", "research_literature"):
                raise SystemExit(f"{doc_id} needs an entry with a valid authority_type in aerocivic/data/document_classification.json (a person classifies each document).")
            meta = jv.get("document_meta", {}).get(doc_id, {}); pdfs = sorted((ROOT / "captured" / doc_id).glob("*.pdf")) if (ROOT / "captured" / doc_id).is_dir() else []
            rel = str(pdfs[0].relative_to(ROOT)) if pdfs else None
            if rel and doc_id != "pbc_article4": extra_sources["pdf_" + doc_id] = dict(path=rel, sha256=sha(ROOT / rel))
            kb_docs.append(dict(doc_id=doc_id, title=c["title"], jurisdiction=jname, authority_type=c["authority_type"], authority_note=c.get("authority_note"), status="ingested",
                                version=meta.get("stated_version"), source_url=meta.get("source_url"), capture_date=meta.get("retrieved"), pages=sum(1 for p in passages if p["doc_id"] == doc_id),
                                coverage=dict(verified=bool(jv["coverage_verified"]), required_documents=jv.get("required_documents", []), statement=c.get("coverage_statement", "Coverage is NOT verified."),
                                              known_gaps=(KNOWN_GAPS if doc_id == "pbc_article4" else [])),
                                pdf_path=rel, pdf_sha256=(sha(ROOT / rel) if rel else None), superseded=jv.get("superseded_documents", [])))
    have = {d["doc_id"] for d in kb_docs}; juris_with_docs = {j for j, v in juris.items() if v["documents"]}
    planned = [p for p in PLANNED if p["doc_id"] not in have and not (p["authority_type"] == "binding_regulation" and p["jurisdiction"] in juris_with_docs)]
    CITY = [("Palm Beach", "Palm Beach County", 26.71, -80.05), ("Orlando", "Orlando", 28.54, -81.38), ("Lakeland", "Lakeland", 28.04, -81.95)]
    names = [c[0] for c in CITY] + [j for j in dict.fromkeys(str(r["Jurisdiction"]) for r in rows) if j not in [c[0] for c in CITY]]
    jur = []
    for n in names:
        c = next((x for x in CITY if x[0] == n), (n, n, None, None)); has = n in juris_with_docs
        jur.append(dict(name=n, display=c[1], status="partial" if has else "none", status_text=("Documents captured; coverage not verified" if has else "No documents captured"), lat=c[2], lon=c[3]))
    bundle = dict(app="AeroCivic", bundle_version=1, built_at=time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
                  notice="Offline bundle built from saved project artifacts. No live model call is made by this application.",
                  sources=dict({k: dict(path=rel, sha256=sha(ROOT / rel)) for k, rel in SRC.items() if (ROOT / rel).exists()}, **extra_sources),
                  jurisdictions=jur,
                  knowledge_base=dict(documents=kb_docs, planned=planned, authority_types=dict(binding_regulation="Binding regulations", technical_guidance="Technical guidance", research_literature="Research literature")),
                  questions=questions, results=results, evaluation=evaluation, demo_scenarios=DEMO_SCENARIOS, roadmap=ROADMAP)
    return bundle


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "aerocivic/data/bundle.json")); ap.add_argument("--e2"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(); out = Path(a.out)
    if out.exists() and not a.force: raise SystemExit(f"{out} exists; use --force to rebuild the app bundle (it is derived data, not an experiment output).")
    b = build(a); out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps(b, indent=1), encoding="utf-8")
    print(f"wrote {out} ({out.stat().st_size // 1024} KB): {len(b['questions'])} questions, {len(b['results'])} with saved results, {len(b['knowledge_base']['documents'])} ingested document(s)")


if __name__ == "__main__":
    main()

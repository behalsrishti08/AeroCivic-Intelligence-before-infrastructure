"""Evidence coverage matrix: what our corpus and saved runs contain per jurisdiction and topic. NOT a compliance, readiness or sufficiency score."""
from .provenance import sha256_obj
STATES = ("not_captured", "captured_retrieval_only", "captured_ai_run_unfinished", "captured_ai_run_finished", "captured_ai_structurally_valid")
def build(bundle):
    topics = sorted({q["topic"] for q in bundle["questions"] if q.get("topic")}); cells = {}
    for j in bundle["jurisdictions"]:
        row = {}
        for t in topics:
            qs = [q for q in bundle["questions"] if q["jurisdiction"] == j["name"] and q.get("topic") == t]
            if not any(q["has_captured_documents"] for q in qs): row[t] = dict(state="not_captured", detail="no captured documents for this jurisdiction" if not qs or not qs[0]["has_captured_documents"] else "", questions=[q["id"] for q in qs]); continue
            pages, ai, state = set(), [], "captured_retrieval_only"
            for q in qs:
                r = bundle["results"].get(q["id"], {})
                for sid in ("A", "B2"):
                    for h in (r.get(sid) or {}).get("hits", []): pages.add((h["doc_id"], h["page"]))
                for sid in ("C1", "C2"):
                    if sid in r: ai.append(dict(question=q["id"], run=sid, exec_status=r[sid].get("exec_status", "completed" if r[sid].get("label") else None), review_status=r[sid].get("review_status"), structurally_valid=(r[sid].get("counts") or {}).get("structurally_validated")))
            c2 = [a for a in ai if a["run"] == "C2"]
            if any(a["exec_status"] in ("answered", "abstained") for a in c2): state = "captured_ai_run_finished"
            elif c2: state = "captured_ai_run_unfinished"
            if any((a["structurally_valid"] or 0) > 0 for a in c2): state = "captured_ai_structurally_valid"
            row[t] = dict(state=state, questions=[q["id"] for q in qs], retrieved_pages=sorted(pages)[:10], ai_runs=ai,
                          caveat="Describes what we hold and ran. Not a measure of whether the jurisdiction's rules are covered, and not a compliance finding.")
        cells[j["name"]] = row
    m = dict(matrix_version="cov-0.1", topics=topics, jurisdictions=[j["name"] for j in bundle["jurisdictions"]], states=list(STATES), cells=cells)
    m["sha256"] = sha256_obj(cells); return m

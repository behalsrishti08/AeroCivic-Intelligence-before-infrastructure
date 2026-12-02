#!/usr/bin/env python3
"""Independent descriptive audit of existing run_*.json files. Stdlib only. Reads, never modifies, run files.
Usage: python3 audit_runs.py RESULTS_DIR OUT.json
NOT accuracy: there are no gold labels. 'ref page' = Palm Beach p.135 (the Heliport/Vertiport definition page),
a retrievability check, not ground truth for every question (e.g. noise questions do not expect p.135).
'no-term hit' = retrieved page without any of A's pre-registered spec terms (a proxy for off-topic, not a relevance judgement)."""
import json, sys, hashlib, statistics as st
from pathlib import Path
RUNS = {"A": "run_A.json", "B_lsa": "run_B.json", "B_lsa_para": "run_B_paraphrase.json",
        "B_bge": "run_B2_bge.json", "B_bge_para": "run_B2_bge_paraphrase.json"}
REF = 135

def load(d):
    return {k: json.load(open(Path(d) / v)) for k, v in RUNS.items() if (Path(d) / v).exists()}

def pb(run):
    return [r for r in run["results"] if r["jurisdiction"] == "Palm Beach"]

def pages(r, k=5):
    return [h["page"] for h in r["hits"][:k]]

def jac(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 1.0

def main(d, out):
    runs = load(d); rep = {"runs_found": list(runs)}
    ids = [r["id"] for r in pb(runs["A"])]
    per = {}
    for q in ids:
        row = {}
        for name, run in runs.items():
            r = next(x for x in pb(run) if x["id"] == q)
            hits = r["hits"][:5]
            row[name] = {"label": r["label"], "pages": pages(r), "ref_in_top5": REF in pages(r),
                         "ref_rank": (pages(r).index(REF) + 1) if REF in pages(r) else None,
                         "n_no_term": sum(1 for h in hits if not h.get("exact") and not h.get("related")),
                         "n_table_like": sum(1 for h in hits if h.get("needs_original_pdf_check")),
                         "n_hits": len(hits), "evidence_types": [h.get("evidence_type") for h in hits]}
        per[q] = row
    rep["per_question"] = per
    summ = {}
    for name in runs:
        rows = [per[q][name] for q in ids]
        summ[name] = {"ref_in_top5": f"{sum(r['ref_in_top5'] for r in rows)}/{len(rows)}",
                      "hits": sum(r["n_hits"] for r in rows), "no_term_hits": sum(r["n_no_term"] for r in rows),
                      "table_like_hits": sum(r["n_table_like"] for r in rows),
                      "labels": {l: sum(1 for r in rows if r["label"] == l) for l in sorted({r["label"] for r in rows})}}
        t = runs[name].get("timings")
        if t: summ[name]["timings"] = t
    rep["summary"] = summ
    pairs = [("A", "B_lsa"), ("B_lsa", "B_bge"), ("B_lsa_para", "B_bge_para"), ("B_bge", "B_bge_para"), ("B_lsa", "B_lsa_para"), ("A", "B_bge")]
    rep["jaccard_top5_mean"] = {f"{a}~{b}": round(st.mean(jac(per[q][a]["pages"], per[q][b]["pages"]) for q in ids), 3)
                                 for a, b in pairs if a in runs and b in runs}
    rep["label_agreement"] = {f"{a}~{b}": f"{sum(per[q][a]['label'] == per[q][b]['label'] for q in ids)}/{len(ids)}"
                              for a, b in pairs if a in runs and b in runs}
    rep["label_changes_bge_vs_lsa"] = [{"id": q, "lsa": per[q]["B_lsa"]["label"], "bge": per[q]["B_bge"]["label"]}
                                        for q in ids if "B_lsa" in runs and "B_bge" in runs and per[q]["B_lsa"]["label"] != per[q]["B_bge"]["label"]]
    rep["ref_lost_under_paraphrase"] = {n: [q for q in ids if per[q][n.replace('_para', '')]["ref_in_top5"] and not per[q][n]["ref_in_top5"]]
                                         for n in runs if n.endswith("_para")}
    # missing-jurisdiction rows
    miss = {}
    for name, run in runs.items():
        rows = [r for r in run["results"] if r["jurisdiction"] != "Palm Beach"]
        miss[name] = {"n": len(rows), "all_needs_review": all(r["label"] == "Needs review" for r in rows), "any_hits": any(r["hits"] for r in rows)}
    rep["missing_jurisdiction_rows"] = miss
    # fingerprint audit
    fp = {}
    for name, run in runs.items():
        i = run.get("inputs", {})
        fp[name] = {"system": run.get("system"), "spec_version": run.get("spec_version"), "spec_hash": run.get("spec_hash"),
                    "query_set_hash": run.get("query_set_hash"), "question_set_hash": i.get("question_set_hash"),
                    "passages_sha256": (i.get("passages_sha256") or "")[:12], "juris_sha256": (i.get("juris_sha256") or "")[:12],
                    "annotations_sha256": (i.get("annotations_sha256_at_run") or "")[:12],
                    "embedder": run.get("embedder"), "manifest_keys": sorted(next(iter((i.get("corpus_manifest") or {"": {}}).values())).keys()),
                    "has_model_revision": "model_revision" in json.dumps(run)}
    rep["fingerprints"] = fp
    juris = Path(d) / "juris.json"
    rep["current_juris_sha256"] = hashlib.sha256(juris.read_bytes()).hexdigest()[:12]
    json.dump(rep, open(out, "w"), indent=1)
    print(json.dumps({k: rep[k] for k in ["summary", "jaccard_top5_mean", "label_agreement", "label_changes_bge_vs_lsa", "ref_lost_under_paraphrase", "missing_jurisdiction_rows", "current_juris_sha256"]}, indent=1))
    print(json.dumps(fp, indent=1))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

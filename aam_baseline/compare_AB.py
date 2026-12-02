#!/usr/bin/env python3
"""Descriptive A-vs-B comparison on identical passages and questions. NOT an accuracy measurement:
no gold labels exist yet, so nothing here says which system is right.

Usage: python3 compare_AB.py PASSAGES JURIS ANNOTATIONS OUT_DIR [--jurisdiction-prefix PBC]
Writes OUT_DIR/run_A.json, run_B.json, run_B_paraphrase.json, comparison.json and prints a summary.
"""
import argparse, json, statistics, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import system_a_keyword as A
import system_b_hybrid as B


def timed(fn, n=3):
    ts = []
    for _ in range(n):
        t = time.perf_counter(); out = fn(); ts.append(time.perf_counter() - t)
    return out, statistics.median(ts), ts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("passages"); ap.add_argument("juris"); ap.add_argument("annotations"); ap.add_argument("out")
    ap.add_argument("--prefix", default="PBC")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    ns = lambda f, **kw: argparse.Namespace(passages=a.passages, juris=a.juris, annotations=a.annotations,
                                            out=str(out / f), k=5, embedder="lsa", queries="original", **kw)
    _, a_med, a_all = timed(lambda: A.cmd_run(ns("run_A.json")))
    _, b_med, b_all = timed(lambda: B.cmd_run(ns("run_B.json")))
    B.cmd_run(argparse.Namespace(**{**vars(ns("run_B_paraphrase.json")), "queries": "paraphrase"}))
    RA, RB, RP = (json.load(open(out / f)) for f in ("run_A.json", "run_B.json", "run_B_paraphrase.json"))
    pages = {(p["doc_id"], p["page"]): p for p in (json.loads(l) for l in Path(a.passages).read_text().splitlines() if l.strip())}
    ia, ib, ip = ({r["id"]: r for r in R["results"]} for R in (RA, RB, RP))
    per, tot = [], dict(a_hits=0, b_hits=0, b_no_term=0, b_only=0, a_only=0)
    for qid in sorted(i for i in ia if i.startswith(a.prefix)):
        pa = [(h["doc_id"], h["page"]) for h in ia[qid]["hits"]]
        pb = [(h["doc_id"], h["page"]) for h in ib[qid]["hits"]]
        pp = [(h["doc_id"], h["page"]) for h in ip[qid]["hits"]]
        b_no_term = sum(1 for h in ib[qid]["hits"] if h["evidence_type"].startswith("no spec term"))
        b_tbl = sum(1 for h in ib[qid]["hits"] if h["needs_original_pdf_check"])
        jac = lambda x, y: (len(set(x) & set(y)) / len(set(x) | set(y))) if (set(x) | set(y)) else None
        pp_no_term = sum(1 for h in ip[qid]["hits"] if h["evidence_type"].startswith("no spec term"))
        per.append(dict(id=qid, A_pages=[p for _, p in pa], B_pages=[p for _, p in pb], B_paraphrase_pages=[p for _, p in pp],
                        A_label=ia[qid]["label"], B_label=ib[qid]["label"], B_paraphrase_label=ip[qid]["label"],
                        overlap_A_B_jaccard=jac(pa, pb), only_in_B=[p for d, p in pb if (d, p) not in pa],
                        only_in_A=[p for d, p in pa if (d, p) not in pb],
                        B_hits_without_spec_term=b_no_term, B_hits_table_like=b_tbl,
                        B_orig_vs_paraphrase_jaccard=jac(pb, pp), B_paraphrase_hits_without_spec_term=pp_no_term,
                        p135_in_A=("pbc_article4", 135) in pa, p135_in_B=("pbc_article4", 135) in pb,
                        p135_in_B_paraphrase=("pbc_article4", 135) in pp))
        tot["a_hits"] += len(pa); tot["b_hits"] += len(pb); tot["b_no_term"] += b_no_term
    # traceability: every hit carries doc_id, page, snippet, and its document hash is in the run manifest
    def trace(R):
        hs = [h for r in R["results"] for h in r["hits"]]
        man = R["inputs"]["corpus_manifest"]
        ok = [h for h in hs if h.get("doc_id") in man and h.get("page") and h.get("snippet") and man[h["doc_id"]].get("sha256")]
        return dict(hits=len(hs), fully_traceable=len(ok))
    table_pages = sum(1 for p in pages.values() if B.table_like(p["text"]))
    summary = dict(
        spec=dict(A=f"{RA['spec_version']}/{RA['spec_hash']}", B=f"{RB['spec_version']}/{RB['spec_hash']}", embedder=RB["embedder"]),
        scope=f"{a.prefix}* questions only; identical passages, questions, k=5",
        latency=dict(A_end_to_end_s_median_of_3=round(a_med, 3), B_end_to_end_s_median_of_3=round(b_med, 3),
                     B_index_build_s=RB["timings"]["index_build_s"], B_query_ms_mean=RB["timings"]["query_ms_mean"],
                     note="end-to-end includes workbook read and all 30 rows; A has no index build; laptop-class sandbox CPU"),
        totals=dict(questions=len(per), A_hits=tot["a_hits"], B_hits=tot["b_hits"], B_hits_without_spec_term=tot["b_no_term"]),
        labels_agree=sum(1 for r in per if r["A_label"] == r["B_label"]),
        B_stable_labels_under_paraphrase=sum(1 for r in per if r["B_label"] == r["B_paraphrase_label"]),
        p135_in_top5=dict(A=sum(r["p135_in_A"] for r in per), B=sum(r["p135_in_B"] for r in per),
                          B_paraphrase=sum(r["p135_in_B_paraphrase"] for r in per)),
        mean_jaccard_A_vs_B=round(statistics.mean(r["overlap_A_B_jaccard"] for r in per if r["overlap_A_B_jaccard"] is not None), 3),
        mean_jaccard_B_orig_vs_paraphrase=round(statistics.mean(r["B_orig_vs_paraphrase_jaccard"] for r in per if r["B_orig_vs_paraphrase_jaccard"] is not None), 3),
        traceability=dict(A=trace(RA), B=trace(RB)),
        table_like_pages_in_corpus=table_pages, corpus_pages=len(pages),
        caveats=["No gold labels: nothing here measures correctness.",
                 "Embedder is LSA (no network/weights in the build sandbox), not a neural model.",
                 "Palm Beach contains the exact term; it is the easy positive control."])
    json.dump(dict(summary=summary, per_question=per), open(out / "comparison.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))
    print("\nid  | A pages | B pages | B-paraphrase | A/B label | no-term hits in B | J(A,B) | J(B,para)")
    for r in per:
        print(f"{r['id']} | {r['A_pages']} | {r['B_pages']} | {r['B_paraphrase_pages']} | {r['A_label'][:5]}/{r['B_label'][:5]} | "
              f"{r['B_hits_without_spec_term']} | {r['overlap_A_B_jaccard']:.2f} | {r['B_orig_vs_paraphrase_jaccard']:.2f}")


if __name__ == "__main__":
    main()

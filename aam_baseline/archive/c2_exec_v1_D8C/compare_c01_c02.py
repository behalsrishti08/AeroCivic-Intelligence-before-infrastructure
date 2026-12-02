#!/usr/bin/env python3
"""Controlled development comparison C-v0.1 vs C-v0.2 on the SAME stored retrieval (Dev-10 questions). Offline; reads stored runs only.
It COUNTS observable validation outcomes. It does not measure correctness: a valid quotation means 'the words are on the cited page',
not 'the claim follows from them'; wording flags are heuristic; `semantic_entailment` is not_checked in both systems. The 10 development
questions were used to design C-v0.2, so this is a before/after development comparison, NOT an evaluation and NOT a performance claim.
Metrics (per question and in total; denominators are printed):
  claim coverage        C-v0.2: claims with >=1 valid citation / claims listed.  C-v0.1: not defined (summary-level answer, no claims)
  citation acceptance   valid / total citations. C-v0.1 is shown under its recorded matcher AND re-checked with Q-v1 (results/revalidation_Qv1_C.json), C-v0.2 uses Q-v1
  wording flags         C-v0.2 only: high / review counts on claims and citations
  unsupported claims    C-v0.2 only: claims with own_status unsupported (kept in the audit view)
  dependency failures   C-v0.2 only: claims flagged because a dependency is unsupported
  review status         C-v0.1: final label (no review status exists); C-v0.2: review status
  cost / latency        provider-reported cost (both); latency is recorded for C-v0.2 only (C-v0.1 did not record it)
Usage: compare_c01_c02.py --c1 results/run_C.json --c2 RUN_C2.json [--c1-trace results/trace_C.jsonl --c2-trace TRACE] [--revalidation results/revalidation_Qv1_C.json] --out FILE
A synthetic (mock) C-v0.2 run is accepted only with an --out name containing MOCK, and the report is marked synthetic. Existing --out is never overwritten."""
import argparse, json, sys
from pathlib import Path

def trace_costs(path):
    out = {}
    if path and Path(path).exists():
        for l in Path(path).read_text().splitlines():
            if l.strip():
                t = json.loads(l); u = t.get("usage") or {}
                out[t["id"]] = dict(cost=u.get("cost"), prompt_tokens=u.get("prompt_tokens"), completion_tokens=u.get("completion_tokens"))
    return out

def flags(rec):
    hi = rv = 0
    for c in rec.get("claims", []):
        for f in c["flags"]: hi += f["severity"] == "high"; rv += f["severity"] == "review"
    for c in rec.get("citations", []):
        for f in (c.get("relevance") or {}).get("flags", []): hi += f["severity"] == "high"; rv += f["severity"] == "review"
    return hi, rv

def build(c1, c2, reval, t1, t2):
    rv = {}
    for r in (reval or {}).get("rows", []): rv.setdefault(r["id"], []).append(r["q_v1"])
    rows = []
    c2m = {r["id"]: r for r in c2["results"]}
    lat = dict(zip([r["id"] for r in c2["results"] if r.get("hits")], c2.get("timing", {}).get("per_question_latency_s", [])))
    for r1 in c1["results"]:
        if not r1.get("hits"): continue
        r2 = c2m[r1["id"]]; cl = r2.get("claims", []); cit2 = r2.get("citations", [])
        with_cite = sum(1 for c in cl if c["own_status"] in ("supported", "partial"))
        hi, rev = flags(r2)
        cit1 = r1.get("citations", []); rej1 = r1.get("rejected_citations", [])
        rows.append(dict(id=r1["id"],
            c1=dict(label=r1["label"], citations_valid_recorded=len(cit1), citations_rejected_recorded=len(rej1),
                    citations_valid_qv1=(sum(v == "valid" for v in rv[r1["id"]]) if r1["id"] in rv else None), cost_usd=(t1.get(r1["id"]) or {}).get("cost"), latency_s=None),
            c2=dict(label=r2["label"], model_label=r2.get("model_label"), review_status=(r2.get("review_status") or {}).get("status"), claims=len(cl),
                    claims_with_valid_citation=with_cite, claims_supported=sum(c["own_status"] == "supported" for c in cl), claims_partial=sum(c["own_status"] == "partial" for c in cl),
                    claims_unsupported=sum(c["own_status"] == "unsupported" for c in cl), dependency_failures=sum(c["effective_status"] == "dependent_flagged" for c in cl),
                    claims_structurally_validated=sum(bool(c["structurally_validated"]) for c in cl),
                    citations_valid=sum(c["status"] == "valid" for c in cit2), citations_rejected=sum(c["status"] != "valid" for c in cit2),
                    wording_flags_high=hi, wording_flags_review=rev, unresolved_cross_refs_on_cited_pages=len(r2.get("cross_references", {}).get("unresolved_on_cited_pages", [])),
                    cost_usd=(t2.get(r1["id"]) or {}).get("cost"), latency_s=lat.get(r1["id"]))))
    s = lambda f: sum((r["c2"][f] or 0) for r in rows)
    agg = dict(questions=len(rows),
        c1=dict(citations_recorded_valid=sum(r["c1"]["citations_valid_recorded"] for r in rows), citations_recorded_rejected=sum(r["c1"]["citations_rejected_recorded"] for r in rows),
                citations_valid_qv1=(sum(r["c1"]["citations_valid_qv1"] or 0 for r in rows) if reval else None), total_cost_usd=(c1.get("accounting") or {}).get("provider_cost_usd_reported"),
                labels={l: sum(r["c1"]["label"] == l for r in rows) for l in sorted({r["c1"]["label"] for r in rows})}),
        c2=dict(claims=s("claims"), claims_with_valid_citation=s("claims_with_valid_citation"), claims_supported=s("claims_supported"), claims_partial=s("claims_partial"),
                claims_unsupported=s("claims_unsupported"), dependency_failures=s("dependency_failures"), claims_structurally_validated=s("claims_structurally_validated"),
                citations_valid=s("citations_valid"), citations_rejected=s("citations_rejected"), wording_flags_high=s("wording_flags_high"), wording_flags_review=s("wording_flags_review"),
                review_status={l: sum(r["c2"]["review_status"] == l for r in rows) for l in sorted({str(r["c2"]["review_status"]) for r in rows})},
                labels={l: sum(r["c2"]["label"] == l for r in rows) for l in sorted({r["c2"]["label"] for r in rows})},
                total_cost_usd=(c2.get("accounting") or {}).get("provider_cost_usd_reported"), total_latency_s=(c2.get("timing") or {}).get("total_s"),
                accounting=c2.get("accounting")))
    tot = agg["c2"]["claims"]; agg["c2"]["claim_coverage"] = dict(numerator=agg["c2"]["claims_with_valid_citation"], denominator=tot, fraction=(round(agg["c2"]["claims_with_valid_citation"] / tot, 3) if tot else None))
    for k, (n, d_) in dict(c1_acceptance_recorded=(agg["c1"]["citations_recorded_valid"], agg["c1"]["citations_recorded_valid"] + agg["c1"]["citations_recorded_rejected"]),
                           c2_acceptance=(agg["c2"]["citations_valid"], agg["c2"]["citations_valid"] + agg["c2"]["citations_rejected"])).items():
        agg[k] = dict(numerator=n, denominator=d_, fraction=(round(n / d_, 3) if d_ else None))
    return rows, agg

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--c1", required=True); ap.add_argument("--c2", required=True); ap.add_argument("--c1-trace"); ap.add_argument("--c2-trace"); ap.add_argument("--revalidation"); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    c1, c2 = json.load(open(a.c1)), json.load(open(a.c2)); synth = bool(c2.get("synthetic") or c2.get("mock"))
    name = Path(a.out).name
    if synth and "MOCK" not in name: sys.exit("a synthetic C-v0.2 run needs an --out name containing MOCK. Nothing written.")
    if not synth and "MOCK" in name.upper(): sys.exit("--out has MOCK in its name but the C-v0.2 run is not synthetic. Nothing written.")
    if Path(a.out).exists(): sys.exit(f"{a.out} exists; not overwriting.")
    if c2.get("status") == "aborted": sys.exit("the C-v0.2 run is an aborted marker, nothing to compare.")
    rows, agg = build(c1, c2, json.load(open(a.revalidation)) if a.revalidation else None, trace_costs(a.c1_trace), trace_costs(a.c2_trace))
    rep = dict(report="C-v0.1 vs C-v0.2 development comparison (Dev-10, same stored retrieval)", synthetic=synth, synthetic_notice=(c2.get("synthetic_notice") if synth else None),
               inputs=dict(c1=a.c1, c2=a.c2, c2_spec=f"{c2.get('spec_version')}/{c2.get('spec_hash')}", c2_model=c2.get("llm_model"), c1_spec=f"{c1.get('spec_version')}/{c1.get('spec_hash')}", c1_model=c1.get("llm_model")),
               caveats=["development questions were used to design C-v0.2: before/after only, not an evaluation", "valid quotation != correct claim; semantic_entailment is not_checked in both systems",
                        "wording flags are heuristic (false positives and negatives expected)", "claim coverage is undefined for C-v0.1 (no claims)", "C-v0.1 latency was not recorded",
                        "no human gold labels exist yet: nothing here is accuracy"], aggregate=agg, per_question=rows)
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(("*** SYNTHETIC (mock) comparison - not a result ***\n" if synth else "") + f"{agg['questions']} questions -> {a.out}")
    print(f"C-v0.1 citations valid {agg['c1_acceptance_recorded']['numerator']}/{agg['c1_acceptance_recorded']['denominator']} (recorded matcher), Q-v1 valid {agg['c1']['citations_valid_qv1']}")
    print(f"C-v0.2 claims {agg['c2']['claims']}, with valid citation {agg['c2']['claim_coverage']['numerator']}, unsupported {agg['c2']['claims_unsupported']}, dependency failures {agg['c2']['dependency_failures']}, "
          f"citations valid {agg['c2_acceptance']['numerator']}/{agg['c2_acceptance']['denominator']}, flags high/review {agg['c2']['wording_flags_high']}/{agg['c2']['wording_flags_review']}")
    print("review status:", agg["c2"]["review_status"], "| C-v0.1 labels:", agg["c1"]["labels"])

if __name__ == "__main__":
    main()

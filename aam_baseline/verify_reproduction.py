#!/usr/bin/env python3
"""Compare two run files for reproduction. Ignores generated/timings/fingerprint. Stdlib only. Read-only.
Usage: python3 verify_reproduction.py ORIGINAL.json REPRO.json
Reports: identical page lists/labels per question, max |score| difference, and input-hash differences. Exit 0 iff
every question has identical top-k pages and labels."""
import json, sys

def load(p):
    return json.load(open(p))

def main(a, b):
    A, Bn = load(a), load(b)
    ra, rb = {r["id"]: r for r in A["results"]}, {r["id"]: r for r in Bn["results"]}
    bad, maxd, same_order = [], 0.0, 0
    for q in ra:
        x, y = ra[q], rb.get(q)
        if y is None:
            bad.append((q, "missing")); continue
        px, py = [h["page"] for h in x["hits"]], [h["page"] for h in y["hits"]]
        if px != py or x["label"] != y["label"]:
            bad.append((q, f"pages {px} vs {py}; labels {x['label']} vs {y['label']}"))
        else:
            same_order += 1
        for hx, hy in zip(x["hits"], y["hits"]):
            for f in ("score", "bm25", "dense_sim"):
                if f in hx and f in hy:
                    maxd = max(maxd, abs(hx[f] - hy[f]))
    ia, ib = A.get("inputs", {}), Bn.get("inputs", {})
    diffs = {k: (ia.get(k), ib.get(k)) for k in set(ia) | set(ib) if k != "corpus_manifest" and ia.get(k) != ib.get(k)}
    out = dict(questions=len(ra), identical_pages_and_labels=same_order, mismatches=bad, max_abs_score_diff=maxd,
               input_differences=diffs, spec_version=(A.get("spec_version"), Bn.get("spec_version")),
               embedder=(A.get("embedder"), Bn.get("embedder")))
    print(json.dumps(out, indent=1))
    sys.exit(0 if not bad else 1)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

#!/usr/bin/env python3
"""Evaluate retrieval/citation of SEMANTIC evidence independently of keyword presence. Needs human gold labels.

For each reviewed gold row (label Found, gold pages written as doc_id:page), every gold page is classified with System A's
spec for that question as keyword-bearing (a spec term + gate present) or keyword-free. Recall@k is then computed separately
for the two kinds. A returns only keyword pages by design, so it cannot retrieve keyword-free gold pages; B and C can.
For System C it also reports citation recall/precision against gold pages (validated citations only).
Usage: python3 eval_semantic.py PASSAGES ANNOTATIONS RUN [RUN ...]
Refuses to print metrics when there are no reviewed gold rows.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import system_a_keyword as A


def gold_pages(r):
    import re
    return set((d, int(n)) for d, n in re.findall(r"([A-Za-z0-9_\-]+):(\d+)", str(r.get("Section/page") or "")))


def main(passages, ann, *runs):
    P = {}
    for l in Path(passages).read_text(encoding="utf-8").splitlines():
        if l.strip():
            p = json.loads(l); P[(p["doc_id"], p["page"])] = p["text"]
    rows = [r for r in A.read_sheet(ann) if str(r.get("Review status") or "").strip().lower() in ("reviewed", "second-reviewed", "verified")
            and r.get("Gold label") == "Found" and gold_pages(r)]
    if not rows:
        print("0 reviewed gold rows with gold pages: no semantic-evidence metrics computed."); return
    for path in runs:
        run = json.load(open(path)); idx = {r["id"]: r for r in run["results"]}
        stat = {"keyword-bearing": [0, 0], "keyword-free": [0, 0]}; cit = [0, 0, 0]
        for r in rows:
            spec = A.SPEC.get(A.qnum(r["ID"]))
            if r["ID"] not in idx or spec is None:
                continue
            got = {(h["doc_id"], h["page"]) for h in idx[r["ID"]]["hits"]}
            cited = {(c["doc_id"], c["page"]) for c in idx[r["ID"]].get("citations", [])}
            for pg in gold_pages(r):
                ex, rel, gate_ok, _ = A.assess(P.get(pg, ""), spec)
                kind = "keyword-bearing" if (ex or rel) and gate_ok else "keyword-free"
                stat[kind][1] += 1; stat[kind][0] += pg in got
                if run["system"] == "C":
                    cit[1] += 1; cit[0] += pg in cited
            if run["system"] == "C":
                cit[2] += len(cited)
        print(f"System {run['system']} {run['spec_version']}  recall@k of gold pages:")
        for k, (h, n) in stat.items():
            print(f"  {k:<16} {h}/{n}" + ("  (n<5: no conclusions)" if 0 < n < 5 else "") if n else f"  {k:<16} no gold pages of this kind")
        if run["system"] == "C":
            print(f"  validated-citation recall {cit[0]}/{cit[1]}; citations returned {cit[2]}")


if __name__ == "__main__":
    main(*sys.argv[1:])

#!/usr/bin/env python3
"""Verify that a C-v0.2 run used EXACTLY the stored BGE retrieval (offline, stdlib only, no model, no network). Records every difference.
Compared, per question ID: the ordered list of (doc_id, page); score, bm25_rank, dense_rank; needs_original_pdf_check; snippet; and, against
passages.jsonl, the SHA-256 of each page's text (C-v0.2 hits carry text_sha256) and the snippet re-derived from the page text.
Compared across files: question IDs and order, passages_sha256, juris_sha256 (known historical difference between A/B1 and B2/C is NOT an error here),
question_set_hash, embedder, retrieval spec. Differences are listed, never silently ignored. A mock run may be checked (its report is then marked synthetic).
  python3 verify_retrieval_reuse.py --c2 RUN_C2.json --source results/run_C.json --b2 results/run_B2_bge.json --passages results/passages.jsonl --out results/c2/retrieval_reuse_<tag>.json
Exit 0 = no retrieval difference; 1 = differences recorded; 2 = usage / missing file. Existing --out is never overwritten."""
import argparse, hashlib, json, re, sys
from pathlib import Path

def sha_file(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def key(h): return (h["doc_id"], h["page"])
def snip(t): return re.sub(r"\s+", " ", t)[:200].strip()

def compare(c2, src, b2, passages):
    diffs, notes = [], []
    byk = {(p["doc_id"], p["page"]): p for p in passages}
    def d(kind, qid, detail): diffs.append(dict(kind=kind, id=qid, detail=detail))
    ids = [r["id"] for r in c2["results"]]
    for name, other in (("source C run", src), ("B2 run", b2)):
        oi = [r["id"] for r in other["results"]]
        if ids != oi: d("question_ids_or_order", None, f"C2 {ids[:3]}.. vs {name} {oi[:3]}.. (lengths {len(ids)} / {len(oi)})")
    for k in ("passages_sha256", "question_set_hash"):
        for name, other in (("source C run", src), ("B2 run", b2)):
            if c2["inputs"].get(k) != other["inputs"].get(k): d(f"{k}_mismatch", None, f"C2 {c2['inputs'].get(k)} vs {name} {other['inputs'].get(k)}")
    if c2["inputs"]["juris_sha256"] != src["inputs"]["juris_sha256"]: d("juris_sha256_vs_source_C", None, f"{c2['inputs']['juris_sha256'][:16]} vs {src['inputs']['juris_sha256'][:16]}")
    if c2["inputs"]["juris_sha256"] != b2["inputs"]["juris_sha256"]: d("juris_sha256_vs_B2", None, f"{c2['inputs']['juris_sha256'][:16]} vs {b2['inputs']['juris_sha256'][:16]}")
    if src["inputs"]["juris_sha256"] == b2["inputs"]["juris_sha256"]: notes.append("source C run and B2 run share the same juris hash")
    emb_c2, emb_src = c2["retrieval"].get("embedder"), src["retrieval"].get("embedder")
    if emb_c2 != emb_src: d("embedder", None, f"{emb_c2} vs {emb_src}")
    if b2.get("embedder") and str(b2["embedder"]) not in (str(emb_c2), ) and str(emb_c2) not in str(b2["embedder"]): d("embedder_vs_B2", None, f"{emb_c2} vs {b2['embedder']}")
    sm = {r["id"]: r for r in src["results"]}; bm = {r["id"]: r for r in b2["results"]}
    notes.append("B2 snippets are evidence-centred windows and C snippets are page starts by design; snippets are compared with the source C run only")
    n_hits = n_q = 0
    for r in c2["results"]:
        qid = r["id"]; s, b = sm.get(qid), bm.get(qid)
        if s is None or b is None: d("question_missing_in_reference", qid, f"source={s is not None}, B2={b is not None}"); continue
        hc, hs, hb = r["hits"], s["hits"], b["hits"]
        if not hc and not hs and not hb: continue
        n_q += 1
        for name, ref in (("source C", hs), ("B2", hb)):
            if [key(x) for x in hc] != [key(x) for x in ref]:
                d("ordered_pages", qid, f"C2 {[key(x)[1] for x in hc]} vs {name} {[key(x)[1] for x in ref]}")
        for i, h in enumerate(hc):
            n_hits += 1
            for ref_name, ref in (("source C", hs), ("B2", hb)):
                if i < len(ref):
                    for f in ("score", "bm25_rank", "dense_rank", "needs_original_pdf_check") + (("snippet",) if ref_name == "source C" else ()):
                        if f in h and f in ref[i] and h[f] != ref[i][f]: d(f"hit_field_{f}", qid, f"rank {i + 1}: {h[f]!r:.60} vs {ref_name} {ref[i][f]!r:.60}")
            p = byk.get(key(h))
            if p is None: d("page_not_in_passages", qid, str(key(h))); continue
            if "text_sha256" in h:
                if h["text_sha256"] != hashlib.sha256(p["text"].encode("utf-8")).hexdigest(): d("page_text_hash", qid, f"{key(h)} text differs from passages.jsonl")
            else: notes.append(f"{qid} rank {i + 1}: C2 hit has no text_sha256 (run predates D8C)")
            if h.get("snippet") != snip(p["text"]) and not (len(snip(p["text"])) >= len(h.get("snippet", "")) and snip(p["text"]).startswith(h.get("snippet", "")[:60])):
                d("snippet_vs_passages", qid, f"{key(h)}: stored snippet does not start the page text")
    return diffs, sorted(set(notes))[:20], n_q, n_hits

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("c2", "source", "b2", "passages", "out"): ap.add_argument("--" + k, required=True)
    a = ap.parse_args()
    for k in ("c2", "source", "b2", "passages"):
        if not Path(getattr(a, k)).exists(): print(f"missing --{k} file", file=sys.stderr); sys.exit(2)
    if Path(a.out).exists(): print(f"{a.out} exists; not overwriting.", file=sys.stderr); sys.exit(2)
    c2, src, b2 = (json.load(open(getattr(a, k))) for k in ("c2", "source", "b2")); passages = [json.loads(l) for l in open(a.passages) if l.strip()]
    diffs, notes, nq, nh = compare(c2, src, b2, passages)
    rep = dict(report="retrieval-reuse verification", synthetic=bool(c2.get("synthetic") or c2.get("mock")),
               synthetic_notice=(c2.get("synthetic_notice") if c2.get("synthetic") else None),
               files={k: dict(path=getattr(a, k), sha256=sha_file(getattr(a, k))) for k in ("c2", "source", "b2", "passages")},
               questions_with_hits_compared=nq, hits_compared=nh, differences=diffs, notes=notes, identical=not diffs,
               scope="retrieval inputs only (ordered pages, scores/ranks, snippet, page-text hash); says nothing about answer quality")
    Path(a.out).write_text(json.dumps(rep, indent=1))
    print(f"{nq} questions with hits, {nh} hits compared; {len(diffs)} difference(s) -> {a.out}")
    for x in diffs[:15]: print(f"  {x['kind']} {x['id']}: {x['detail']}")
    sys.exit(0 if not diffs else 1)

if __name__ == "__main__":
    main()

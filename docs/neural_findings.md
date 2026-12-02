# Neural B (BGE-small) vs LSA B vs A: what the Palm Beach files show (2026-11-23)

Source: `results/run_*.json`, summarized by `aam_baseline/audit_runs.py` into `results/audit_runs.json`. Every number below is read from those files. **There are no gold labels, so none of this is accuracy, recall or precision.**
"Ref page 135" = the Heliport/Vertiport definition page. Finding it shows retrievability of one known page, not correctness of any label.

## Reproduction of your numbers (all match)
| Run | Ref page 135 in top 5 | Hits | Hits with no A spec term | Table-like hits | Labels |
|---|---|---|---|---|---|
| A-v0.2 | 9/10 | 39 | 0 (by construction) | 0 | 9 Found, 1 Needs review |
| B-v0.1 LSA | 10/10 | 50 | 22 | 7 | 9 / 1 |
| B-v0.1 LSA, paraphrase | 8/10 | 50 | 30 | 5 | 7 / 3 |
| B-v0.2 BGE | 10/10 | 50 | 28 | 7 | 9 / 1 |
| B-v0.2 BGE, paraphrase | 10/10 | 50 | 28 | 4 | 9 / 1 |

Timings recorded in the files: BGE index 289.4 s and 283.9 s (815 windows, one-time; now cached), mean query 33.7 ms and 27.0 ms. LSA index 0.5-0.6 s, query 3.2-3.4 ms. The 20 Lakeland/Orlando rows are `Needs review` with zero hits in all five runs.
Neural recovered ref page 135 for PBC-02 and PBC-03 under paraphrase (LSA lost it on both and those labels fell to Needs review).

## What the numbers do not say
- **Page 135 in the top 5 is a weak check.** Mean top-5 page overlap (Jaccard): LSA vs BGE 0.63; BGE original vs BGE paraphrase **0.29**; A vs BGE 0.30. Across a paraphrase the neural top-5 set changes a lot even though page 135 stays. Stability of the other four slots is not shown.
- **BGE retrieved more pages without any A spec term than LSA (28 vs 22).** That is a proxy for off-topic hits, not a relevance judgement; some may be useful (that is the point of semantic retrieval). Only human gold pages can tell.
- **A label of Found can rest on page 135 alone while other hits are off-topic.** Example PBC-05 (public hearing / special approval): BGE top 5 = p.135 (term), then p.75 (Indoor Entertainment definition), p.172, p.190 (excavation/performance guarantees), p.5 (table of contents). All five runs say Found for PBC-05, because B's label rule (inherited from A) only asks that a top-5 page has a spec term and passes the gate. **Whether page 135 actually answers "is a hearing required" is unverified**: this is the kind of possible unsupported Found that gold annotation and System C's quote check are meant to catch.
- **PBC-07 (noise)**: A retrieved nothing; both B variants retrieved 5 pages with no spec term (p.135, 193, 136, 128, 195) and the label stays Needs review. Page 135 here is not expected evidence for noise.
- **Table-like pages** (needs original PDF check) appear in 7 of 50 BGE hits. Page 133 recurs for PBC-01/02/03/04/08/09/10. Its table cells must be read in the original PDF.
- Labels are identical for A, LSA and BGE on all 10 original questions (10/10 agreement), because the label rule is shared. Retrieval changes did not change a single original label; the paraphrase run is where labels differ (LSA 8/10 agreement with its original).
- One embedder, one corpus (one document, 207 pages), one sample per query set, one machine. No confidence intervals.

## Per-question table (top-5 pages; r = rank of p.135; nt = hits with no spec term; tb = table-like)
| Q | A | LSA | BGE | BGE paraphrase |
|---|---|---|---|---|
| PBC-01 | 135,5,136,130,133 | 135,136,5,133,175 r1 nt1 | 135,136,133,122,128 r1 nt2 | 136,135,57,154,133 r2 nt2 |
| PBC-02 | 135,5,133 | 135,136,133,5,123 | 135,133,136,123,94 r1 nt3 | 135,58,33,75,57 r1 nt4 |
| PBC-03 | 135,5,136,133,130 | 135,136,5,133,55 | 135,136,133,63,88 r1 nt2 | 135,136,111,73,124 r1 nt3 |
| PBC-04 | 135,136,133,130 | 135,75,5,133,105 | 135,60,133,75,154 r1 nt3 | 135,136,26,133,9 r1 nt2 |
| PBC-05 | 135,136,133 | 75,135,172,190,5 r2 nt4 | 135,75,172,190,5 r1 nt4 | 136,135,125,75,88 r2 nt3 |
| PBC-06 | 122,88,135,5,9 | 122,9,88,149,135 r5 | 135,9,63,88,149 r1 nt1 | 9,135,88,157,115 r2 nt2 |
| PBC-07 | none | 195,193,136,135,122 nt5 | 135,193,136,128,195 nt5 | 136,193,135,174,175 nt5 |
| PBC-08 | 135,5,128,88,149 | 135,133,5,136,128 | 135,136,133,128,155 r1 nt3 | 135,136,149,88,125 r1 nt2 |
| PBC-09 | 135,5,136,130 | 135,133,136,5,161 | 135,133,136,161,59 r1 nt3 | 136,135,122,104,111 r2 nt3 |
| PBC-10 | 135,5,136,133,130 | 135,133,5,10,1 | 135,133,1,141,5 r1 nt2 | 136,135,133,162,137 r2 nt2 |
Full detail incl. evidence types: `results/audit_runs.json`.

## Metadata and hash audit
- `juris.json` hash differs between runs: LSA runs `bd75092b9b77`, BGE runs `b37314ca6020`. **Benign and verified**: `bd75...` is the `juris.json` inside `_incoming/AAM_sprint_B_bundle.zip`; the current file only adds `document_meta` and `superseded_documents`. Retrieval does not read those two fields except superseded handling (empty list).
- Identical across all five runs: passages hash `a13a147fed40`, annotations hash `99ab92b4df3b`, question-set hash `aa8a512bb79f`. Query-set hash `c5f31fbc736c` (original) / `446ec9b7190d` (paraphrase) as expected.
- **Gaps found in fingerprints (fixed going forward, old files unchanged):** A's manifest lists page count but B's do not; no run recorded the model weights hash, library versions (fastembed 0.9.1, onnxruntime 1.32.0 appear only in the smoke test), Python version, platform, or the hashes of the code that produced it. `spec_hash` is a hash of the query set, not of the code. Also the B-v0.2 files record the same `spec_hash` as B-v0.1 for the same queries: only `spec_version` and `embedder` distinguish them.
- New: `system_b_cached.py` adds a `fingerprint` block (python, platform, libs, ONNX file sha256, code sha256 for A/B/neural/cached/cache modules, input hashes, cache hits/misses) and `results_canonical_sha256`.

## Smoke test (your Mac)
fastembed 0.9.1, onnxruntime 1.32.0, Python 3.14.7, macOS arm64: dim 384, finite, heliport-air taxi similarity 0.69 vs heliport-parking 0.487; model load 4.1 s. `pass: true`.

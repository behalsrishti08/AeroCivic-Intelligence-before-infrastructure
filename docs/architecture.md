# Architecture (as built on 2026-11-23)

## Data flow

```
official PDFs/text  -> capture_sources.py (SHA-256, URL, retrieval time, manifest.json, juris.json)
                    -> system_a_keyword.py ingest  -> passages.jsonl (one record per page, file hash)
juris.json (documents, required parts, coverage_verified [human], superseded_documents)
annotations.xlsx (question rows; gold labels blank until humans fill them)
                    -> System A  run  -> run_A.json   (frozen spec A-v0.2 / bacf6bb739a3)
                    -> System B  run  -> run_B.json   (B-v0.1)
                    -> system_a_keyword.py eval  (refuses to score without human gold labels)
                    -> compare_AB.py  (descriptive comparison; not accuracy)
System C (LLM evidence analysis): not built.
```

All systems cite at document + page level, so A, B and later C are scored on the same citations.

## System A (frozen, A-v0.2)
Keyword and synonym matching with BM25 ranking; per-question term lists and gates fixed in code. Label rule: exact-term page = Found; related-term only = Ambiguous; none = "Not found in reviewed scope" only if a person verified corpus coverage, otherwise "Needs review". A guard test asserts the spec hash.

## System B (B-v0.1)
- BM25 over whole pages (k1 1.5, b 0.75).
- Dense retrieval over ~180-word windows (30-word overlap); a page's score is its best window, because encoders truncate (MiniLM 256 tokens, bge-small 512).
- Reciprocal rank fusion, constant 60, over the two full rankings.
- Query text per question is frozen in the code (hash recorded in each run). A second, paraphrased query set exists only for a robustness test.
- Label rule identical to A, applied to B's top 5: a page supports a label only if it contains a spec term and passes the spec gate. Pages retrieved without any term are shown and flagged, never used as evidence.
- No score thresholds (a threshold would be tuning). Index is built per jurisdiction. Superseded documents are flagged and cannot support a label. Table-like pages carry `needs_original_pdf_check`.
- Embedders: `lsa` (default here; scikit-learn TF-IDF + SVD, offline, not neural), `fastembed` and `st` (bge-small-en-v1.5; written, **not run** in the build sandbox).

## Embedding model selection (documented facts, no measurements)

| | BAAI/bge-small-en-v1.5 | sentence-transformers/all-MiniLM-L6-v2 |
|---|---|---|
| License | MIT (Hugging Face model page) | Apache 2.0 (Hugging Face model page) |
| Size / dims | 33.4M parameters, 384-d (SourceForge listing of the model) | ~22.7M parameters, 384-d (vendor summaries) |
| Input limit | 512 tokens (Cloudflare and Xinference docs) | 256 word pieces, longer input truncated (vendor summaries) |
| ONNX available | `onnx/` folder in the model repo (HF file listing) | ONNX exports in the repo (HF file listing) |
| Cost | $0 to run locally. A hosted option exists at $0.02 per M input tokens (Cloudflare), not needed | $0 locally |
| Age/quality note | v1.5 line, MTEB-listed | released 2021; one vendor benchmark shows it behind newer models on a finance retrieval task |

Recommendation: **bge-small-en-v1.5**, run through ONNX Runtime (`fastembed`) so no PyTorch install is needed on a MacBook (arm64) or a small GCP container. Reasons: permissive MIT license, small enough for CPU, 512-token limit comfortably holds our windows. Our corpus is roughly 200 pages per jurisdiction, a few hundred windows, so CPU embedding cost should be small (not measured). **Before relying on it:** run a 5-minute smoke test of `fastembed` on the Mac and in the target GCP image; I could not run either here. Choose the model once, now, and do not swap models after seeing results on the questions.

## Responsible-AI controls in the pipeline
Abstention via "Needs review" (coverage not verified, no captured text, unknown question); jurisdiction isolation by per-jurisdiction index; superseded-document exclusion; table flag; no score thresholds; hash and version metadata on every run; evaluation refuses to score without human gold labels; no API keys in code (keys come from environment variables when System C is built).

## Known gaps
No section-level identifiers (page-level only); no freshness date beyond `stated_version` in the manifest; no conflicting-version detection beyond the superseded flag; neural embedder untested; Lakeland and Orlando not captured; System C and the interface not built; no GCP deployment yet.


---
## Sprint C additions
```
retrieval (B-v0.1 LSA  |  B-v0.2 bge-small, explicit choice, no fallback)
   -> top-5 pages per question
   -> System C: prompt (fixed, hash C-v0.1/26ee... see run file) -> OpenRouter model (explicit --model)
   -> validation (deterministic) -> label + validated citations + applicability + uncertainty
   -> run_C.json + trace.jsonl (prompt hash, retrieved pages, raw model output, token usage; no key)
build_review_ui.py: run_A/B/C + passages + juris -> review.html (single file, no network)
eval_semantic.py: gold pages split into keyword-bearing / keyword-free; recall per system; citation recall for C
```
**System C label rules (all deterministic, applied after the model answers):** a Found or Ambiguous label needs at least one citation whose quote appears verbatim on a retrieved page; NoEvidence becomes "Not found in reviewed scope" only when a person has verified corpus coverage, otherwise "Needs review"; abstention, bad JSON, API failure, superseded-only evidence and table-only evidence all become "Needs review". Keyword presence is not required for evidence; each citation is tagged `evidence_without_keyword` so semantic evidence can be evaluated separately.

**Source applicability:** the model must state what each rule applies to (facility type, district, owner type, size), its conditions and limits; document version, retrieval date and hash travel with every page in the prompt and in the interface.

**Limits of validation:** it proves a quote exists on a retrieved page, not that the model's reading of it is right, and it cannot fully stop a prompt-injection sentence that is itself on a page. A person reviews every label.

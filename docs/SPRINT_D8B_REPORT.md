# Sprint D8B report: C-v0.2 offline implementation

No network call, paid call, git command, gold label or overwrite was made. C-v0.1 code, prompt, run files, traces, probe results, annotation workbook and the six frozen files are byte-identical (checked by hash before and after, and by tests).

## Delivered
| Item | File |
|---|---|
| C-v0.2 module, schema, prompt hash `88607d9a79a4`, output namespace `run_C2_*` | `aam_baseline/system_c2_llm.py` |
| Wording-consistency and relevance diagnostics (K-v1) | `aam_baseline/c2_checks.py` |
| Cross-reference index (X-v1) | `aam_baseline/xref_index.py` |
| Review interface v4 (A, B1, B2, C-v0.1, C-v0.2) | `aam_baseline/build_review_ui_v4.py`, `review_v4_extra.js` (reuses v3 template/script), `ui_v4_dom_check.js` |
| Tests | `aam_baseline/test_c2.py` (41 tests) |
| Mock execution (synthetic, labelled MOCK) | `results/c2/run_C2_MOCK_replay.json`, `trace_C2_MOCK_replay.jsonl`, page `docs/review_v4_MOCK_c2.html` |
| Spec, protocol | `docs/C_V0_2_SPEC.md`, `docs/C_V0_2_EVALUATION_PROTOCOL.md` |

## Approved decisions, as implemented
Gemini 2.5 Flash and BGE retrieval retained (`--retrieval-from` replays the exact ordered pages of the C-v0.1 run; a different passages hash is refused). 40 words per quote, up to 3 quotes per claim. Unsupported claims are excluded from the primary view and kept in the run file and a collapsed audit list. Budget: a live run needs `--max-cost-usd` (no default) and `--confirm-live-spend`; the USD 0.20 is not used anywhere as a default and is not authorized. Matrix pages: no matrix-derived classification exists; table-like cited pages raise `table_like_cited_page` and table-only evidence is "Needs review".

## Requirement checklist
1. Separate module, schema, prompt hash and namespace; historical files untouched: done (tests `historical_artifacts_and_c_v01_preserved`, `output_namespace_and_overwrite_guards`).
2. Claim IDs, kinds, citation IDs, parent/dependency links, Q-v1 validation; failed condition or exception flags the dependent rule; partial support never shown as validated: done.
3. Deterministic checks for modality, negation, numbers, units, boundary operators, entity-number association (plus unrepresented exceptions); flags only, no rewriting; structural validation kept distinct from entailment (`semantic_entailment: not_checked` everywhere): done. Heuristic; see limits.
4. Relevance diagnostics from quote, surrounding text and model explanation; keyword overlap is not a gate; indirect terminology kept: done.
5. Review status from observable reasons, no confidence values: done.
6. Cross-reference index with document, page, exact text, target, availability; question-relevant vs corpus-wide separated; no completeness claim: done.
7. Interface compares C-v0.1 and C-v0.2; captured evidence (hash-checked embedded page text) separate from live official PDF links; manifest and run-input hashes verified; the live PDF is never fetched or substituted: done (DOM stand-in only). The original PDF file is not in the project folder, so its hash cannot be recomputed here; the interface says so.
8. Offline positive and negative tests for every listed case: done (below).
9. Pre-registered protocol separating Dev-10, probes and an unseen set: done; metrics and denominators defined; nothing measured.

## Test results (sandbox VM, no network)
- `test_c2.py`: **41/41**. Covers missing citations; compound and partially supported claims; unsupported exception/condition flagging the parent (parent_id and depends_on, unresolved and circular dependencies); the 3-quote limit; may/shall in both directions, dropped "may"; negation dropped and added; swapped values, changed values, changed units (feet vs acres), number words and commas; boundary operators changed, dropped, added (including "within" vs "<"); unrepresented exception wording; relevant evidence without keywords kept; irrelevant evidence with keyword overlap not treated as verified; missing explanation; cross-reference availability, question-relevant vs corpus-wide, cross-reference claims; table-only evidence; empty, wholly unsupported, abstaining, malformed and superseded-only answers; NoEvidence with and without verified coverage; no confidence numbers; cost cap; live run refused without confirmation; mock end-to-end replay; interface v4 (column comparison, mismatch banners, primary/audit split, captured vs live links, hash-verification failures, Needs review, missing jurisdiction, C-v0.1 column intact).
- `test_d8a.py` 21/21, `test_preflight.py` 34/34, `test_cache.py` 13/13, `test_c_cache.py` 15/15, A selftest OK, 6 frozen hashes OK, the four C-v0.1 artifact hashes OK.
- Not run here (no scikit-learn in this VM): `test_system_b.py` (7) and `test_system_c.py` (13). Run on the Mac.

## Mock execution (synthetic; NOT a result)
A test script (not a model) answered the 10 Palm Beach questions on the stored ordered pages: 10 mock requests, 30 result rows (20 missing-jurisdiction rows made no request). Statuses: 6 "Supported with review flags", 3 "Partially supported" (a deliberately unsupported exception made the parent rule dependency-flagged), 1 "Needs review" (NoEvidence). The cross-reference index found 821 references corpus-wide (424 in the captured article, 95 with a heading in captured text, 223 not captured, 79 external statute/CFR), none verified as complete. This only demonstrates the plumbing. It says nothing about how Gemini will behave.

## Limitations and unresolved semantic checks
- Wording checks are word-window and regex heuristics. Expect false positives (a negation elsewhere in a quote, noisy "no relevance signal" flags) and false negatives (paraphrased exceptions, scope changes such as "hospital" vs "hospital helipad", implicit negation).
- No entailment check: a validated claim can still misread its quote. This is flagged in every view and needs a human, or an entailment evaluation against gold labels.
- Relevance is never verified automatically.
- Cross-reference index is regex-based, misses table and line-split references, and resolves "Article 4" only at document level.
- The 40-word cap and the 3-quote rule remain; long table-like clauses may still fail.
- Replay mode guarantees identical pages to C-v0.1; retrieval from a fresh index is implemented but was not run (needs the BGE model on the Mac).
- The interface was checked only with a Node DOM stand-in, not a real browser. The original PDF cannot be re-hashed (file not in the folder).
- No live C-v0.2 probe runner exists yet; the protocol lists the probes.

## Proposed live-run commands (NOT run; need your approval and a funded key)
Estimated spend is well below USD 0.20 (planning estimate from C-v0.1 usage, not a guarantee). The run stops itself on the cap.
```
cd ~/Desktop/AAM-Planning-Evidence
export OPENROUTER_API_KEY=...        # environment only
python3 aam_baseline/system_c2_llm.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx \
  results/c2/run_C2_gemini25flash_dev10.json --retrieval-from results/run_C.json --model google/gemini-2.5-flash \
  --max-cost-usd 0.20 --max-requests 12 --max-total-tokens 120000 --max-output-tokens 1600 \
  --trace results/c2/trace_C2_gemini25flash_dev10.jsonl --confirm-live-spend
unset OPENROUTER_API_KEY
python3 aam_baseline/build_review_ui_v4.py results docs/review_v4_dev10.html --c2 results/c2/run_C2_gemini25flash_dev10.json
```
This would be a development run on Dev-10 (contaminated by design), shown as before/after, not an evaluation.

## Mac verification commands
```
cd ~/Desktop/AAM-Planning-Evidence
shasum -a 256 -c FROZEN_HASHES.txt
python3 aam_baseline/test_c2.py && python3 aam_baseline/test_d8a.py
python3 aam_baseline/test_system_b.py && python3 aam_baseline/test_system_c.py
python3 aam_baseline/test_preflight.py && python3 aam_baseline/test_cache.py && python3 aam_baseline/test_c_cache.py
open docs/review_v4_MOCK_c2.html
```
Browser checks: green banner mentions the MOCK column; PBC-03 C-v0.2 shows "Partially supported", its unsupported exception only under "Audit", the rule marked "NOT validated: dependency failed"; "captured" buttons highlight text, "live official PDF" links are separate and labelled; the document table shows hash verification; a Lakeland question shows no Palm Beach document and "Needs review".

## Housekeeping and decisions needed
Superseded earlier builds of the mock outputs and page were moved to `_to_delete/` (deletion is not permitted; you can delete that folder). Decisions for you: approve the Dev-10 live run and its cap; fix N and documents for Unseen-N; choose annotators; approve writing the C-v0.2 live probe runner; decide whether a human reads the p.133 matrix first.

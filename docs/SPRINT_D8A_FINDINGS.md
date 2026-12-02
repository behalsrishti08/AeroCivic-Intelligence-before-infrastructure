# Sprint D8A findings: evidence integrity and review interface repair

No paid or network call was made. No frozen file, C-v0.1 code or prompt, run file, trace, probe result, annotation workbook or gold label was changed. Human gold labels remain pending (30/30).

## What was built (all new files)
| File | Purpose |
|---|---|
| `aam_baseline/quote_match.py` | Q-v1 quote matcher: offset-preserving, hyphen-aware, guarded |
| `aam_baseline/revalidate_quotes.py` | Offline re-check of stored C citations; writes one new file, refuses to overwrite |
| `results/revalidation_Qv1_C.json` | Output of that re-check (derived, not an experiment, labels not recomputed) |
| `aam_baseline/build_review_ui_v3.py`, `review_v3_template.html`, `review_v3.js` | Review interface v3 builder |
| `docs/review_v3.html` | Built page |
| `aam_baseline/ui_v3_dom_check.js`, `aam_baseline/test_d8a.py` | DOM stand-in and 21 new tests |
| `docs/C_V0_2_PLAN.md` | C-v0.2 plan, not implemented |

## Quote normalization (Q-v1)
- Line-break hyphen between two alphanumerics: hyphen kept, only the break and indentation dropped (`2017-\n025` -> `2017-025`, so ordinance numbers and `1,000-foot` stay intact).
- Soft hyphenation: hyphen removed only between two lower-case letters.
- Hyphens inside a line, digits, commas, decimals, brackets, section signs are never changed. Matches must sit on word boundaries. Numbers and modal/boundary words (shall, may, within, more than, ...) in the quote must equal those in the matched page span.
- Every match returns start/end in the ORIGINAL page text, which the interface uses for highlighting. No fuzzy matching and no truncation; the 40-word cap rejects, it never shortens.
- Effect on the stored run (offline): 31 citations, 26 valid as recorded, 27 under Q-v1. Only PBC-02 changes. The four over-cap quotes (PBC-03, 05, 06, 09) stay rejected. C-v0.1 labels in `run_C.json` are unchanged and the interface says so.

## Review interface v3
- Four labelled columns: A keyword, B1 BM25+LSA, B2 BM25+BGE-small, C BGE retrieval + Gemini. Each shows spec version, embedder, model, query-set or question-set hash, run-file hash. A "Run configuration" table lists fingerprints and marks B2/C differences in red.
- B2 and C retrieved identical ordered pages on 30/30 questions (all 10 Palm Beach questions plus 20 empty missing-jurisdiction questions). Tests confirm a swapped page order, a different embedder or a missing B2 file produces a red mismatch banner.
- Fingerprint note (observed, not a defect): A and B1 recorded `juris_sha256` bd75092b..., B2 and C recorded b37314ca.... The passages and question-set hashes match across all runs. The difference is the jurisdiction metadata file, which changed between runs; it is displayed, not hidden.
- Highlighting: validated citations now highlight 26 of 26 (v2: 0 of 26) using precomputed original-text spans. Each page link also offers "open PDF p.N" to the source URL with `#page=N` (PDF page index; opens the live source, so it needs network and the current online file may differ from the captured version).
- Rejected citations are in a separate red block with the recorded reason, the quotation text and the Q-v1 re-check result; PBC-02 shows "does match (hyphen_keep)" with a red highlight, and states that the historical run still records it as rejected.
- Claims: every C answer carries an "UNVERIFIED model text" box saying summary/applicability have no claim-level validation. For "Needs review" answers the summary is hidden behind "Show unverified model text anyway" and a red "not a verified regulatory conclusion" box is shown.
- Model-reported uncertainty is its own labelled box ("self-assessed, not validated"), separate from the observable Evidence-validation status (validated/rejected counts, coverage, table-like, superseded).
- The "no human gold labels" banner is kept. Missing jurisdictions show "Needs review", "No documents captured for X" and "no model call was made". Document metadata is per jurisdiction.

## Tests (run in the sandbox VM, no network)
- New `test_d8a.py`: 21/21 passed (matcher positive/negative incl. PBC-02, altered numbers, may/shall, more/less/within, partial numbers and words, soft vs in-line hyphens, original-span mapping, offline re-check, builder overwrite guard, four-system display, B2/C identity and mismatch flags, rejected-citation display, highlight and page links, Needs-review presentation, uncertainty separation, missing-jurisdiction and metadata).
- Existing: `test_preflight.py` 34/34, `test_cache.py` 13/13, `test_c_cache.py` 15/15, A selftest OK, 6 frozen hashes OK, C-v0.1 prompt hash 26ee306a69d6, and the four historical artefact hashes unchanged.
- NOT run here (no scikit-learn in this VM): `test_system_b.py` (7) and `test_system_c.py` (13). Run on the Mac.

## Limitations
- Interface checks used a DOM stand-in under Node. No real browser was available, so layout, CSS, clicks in a real page and real PDF navigation are unverified.
- Q-v1 proves that quote text is on the page. It does not prove a summary is faithful (still no claim-level validation in C-v0.1); that is C-v0.2 work.
- An earlier build of `docs/review_v3.html` (before a small wording fix for empty-retrieval questions) was moved to `_to_delete/review_v3_superseded_build.html` because deletion is not permitted; you can delete that folder.
- Counts are descriptive of 10 answers, not evaluation metrics.

## Mac commands
```
cd ~/Desktop/AAM-Planning-Evidence
shasum -a 256 -c FROZEN_HASHES.txt
python3 aam_baseline/test_d8a.py
python3 aam_baseline/test_system_b.py && python3 aam_baseline/test_system_c.py
python3 aam_baseline/test_preflight.py && python3 aam_baseline/test_cache.py && python3 aam_baseline/test_c_cache.py
open docs/review_v3.html
```
Browser checklist: banner is green ("B2 and C use the same retrieval configuration"); PBC-01 click the green citation, the definition highlights; PBC-02 shows a red rejected block and its "show on page" highlights the quote across the line break; a Lakeland question shows no Palm Beach document; click "open PDF p.135" and confirm the browser lands on page 135 of the live PDF; confirm "Needs review" answers hide their summary by default.

## Blockers (unchanged, yours)
Human annotation of 30 gold labels; real-browser check; Lakeland/Orlando capture; Art. 16, 2.B, 5.E, tables 4.A.9.A-B not captured; human read of HB 1093 and of the p.133 matrix image; C-v0.2 decisions listed in `docs/C_V0_2_PLAN.md`.

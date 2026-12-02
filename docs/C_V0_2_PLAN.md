# C-v0.2 plan (prepared in Sprint D8A; NOT implemented, no prompt written, no API call made)

Note: the Sprint D8A request ended at "5. Prepare, but do not implement, C-v0"; I read it as C-v0.2. Correct me if you meant something else.

## Goal
Fix what D7 found without touching C-v0.1: unvalidated claims shown beside rejected citations, uninformative self-rated uncertainty, off-topic evidence, modality/boundary drift, and cross-reference completeness. Every change is a new spec version with its own prompt hash and its own output files.

## Preconditions already delivered in D8A
- `quote_match.py` (Q-v1): hyphen-aware, offset-preserving, guarded quote matching. Offline re-check of stored C-v0.1 output: 27 of 31 citations pass (PBC-02 recovered); the other 4 are over the 40-word cap, which Q-v1 deliberately does not change.
- Review interface v3 that can show B1, B2 and C side by side and flag configuration drift.

## Proposed C-v0.2 changes (each is a separate, individually testable item)
1. **Module and versioning.** New file `system_c_v02_llm.py`, `SPEC_VERSION = "C-v0.2"`, new prompt hash recorded in every run and trace. `system_c_llm.py` is not edited. Retrieval stays B-v0.2 BGE (same cache) unless you decide otherwise; the run must record the retrieval spec hash so v3 can check it against B2.
2. **Claim-level output schema.** Replace free `summary`/`applicability` with `claims: [{id, text, kind: rule|condition|exception|limit|definition|cross_reference, citation_ids: [..]}]`; `citations: [{id, doc_id, page, quote}]`. A claim with no valid citation id is dropped from the displayed answer and listed as "unsupported claim (not shown as evidence)". This is structural support only: it proves a quote exists and is linked, not that the claim is a faithful reading.
3. **Quote handling.** Use Q-v1. Allow up to N quotes per claim, each at most 40 words (no truncation, no silent splitting by the validator); the prompt asks for several short quotes instead of one long one. The cap stays 40 unless you approve a change; PBC-03/05/06/09 show why one long quote per claim fails.
4. **Modality and boundary check (deterministic, post-model).** For each claim, extract numbers and modal/boundary terms (shall, may, must, within, more than, at least, minimum...) and compare with its cited quotes. Mismatch flags the claim "wording differs from quote" (PBC-04 would flag "may be Permitted" to "Permitted", and "within 1,000 ft" to "<1000 ft"). Flag, not auto-fix.
5. **Relevance gate.** The model must state, per citation, why it answers the question; the validator additionally flags citations whose page has no overlap with the question's specification terms (excavation, wind turbines). Flag and demote, never delete, so the reviewer can see it.
6. **Uncertainty from observables.** Do not display model-rated "low/medium/high". Derive status from: rejected citations, unsupported claims, coverage not verified, table-like pages, superseded sources, references to articles not in the corpus (Art. 16, 2.B, 5.E, tables 4.A.9.A-B), wording flags from item 4. The interface already separates these two things.
7. **Cross-reference questions.** A deterministic scan of all captured pages for "Article/Sec./F.S./CFR" references runs outside the model and is shown as a list labelled "may be incomplete: corpus partial". The model only explains items from that list.
8. **Principal-use matrix (p.133).** No claim from the matrix until a human reads the page image and records the column mapping, or table-aware extraction is added and verified by a human. Until then, matrix pages stay "table-like: check original PDF".

## Pre-registration before any paid run (to be written, not yet written)
- Fixed inputs: question set hash aa8a512bb79f, B2 retrieval, model `google/gemini-2.5-flash` (changing the model is a different experiment), caps (requests, tokens, output tokens) set in advance.
- New synthetic probes P11+ to add (offline, expectations written before the run): claim without citation is dropped; quote across a hyphenated line break is accepted; same quote with a changed number is rejected; "may" turned into "shall" is flagged; off-topic page is flagged; cross-reference list incomplete is labelled.
- Outputs: new file names only; refuse-overwrite stays on.
- Reporting rule: descriptive counts only. No accuracy, precision or recall claims without independent human gold labels.

## Tests before spending money (all offline)
Unit tests for each validator rule with positive and negative cases; mock-model tests for claim dropping and labels; a regression test that C-v0.1 hashes and prompt hash are unchanged; interface test that v3 renders a C-v0.2 run next to C-v0.1 and flags spec differences.

## Needs your decision
(a) keep 40-word cap per quote or raise it; (b) drop vs flag unsupported claims in the default view; (c) same model or a second model for comparison; (d) budget cap; (e) whether the p.133 matrix is read by a person first.

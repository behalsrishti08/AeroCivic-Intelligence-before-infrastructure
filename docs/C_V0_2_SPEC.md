# C-v0.2 specification

Status: implemented and tested OFFLINE (mock model, stored retrieval). No live run has been made. No accuracy is claimed. C-v0.1 and every historical artifact are unchanged.

## 1. Identity and namespace
| Item | Value |
|---|---|
| Code | `aam_baseline/system_c2_llm.py` (imports C-v0.1 only for accounting, budget and output-reservation helpers) |
| Spec version | `C-v0.2`; prompt/schema hash `88607d9a79a4` (C-v0.1: `26ee306a69d6`) |
| Quote matcher | `quote_match.py`, Q-v1 |
| Wording checks | `c2_checks.py`, K-v1 |
| Cross-reference index | `xref_index.py`, X-v1 |
| Output names | `run_C2_*.json`, `trace_C2_*.jsonl` only; `run_C.json` and other names are refused; existing files are never overwritten; mock outputs must contain `MOCK` |
| Model / retrieval | `google/gemini-2.5-flash` via OpenRouter; BGE-small hybrid retrieval (B-v0.2), 5 pages |
| Quotation limits | 40 words per quote, at most 3 quotes per claim |

## 2. Model output schema (strict JSON)
`label` (Found | Ambiguous | NoEvidence); `claims[]` = {`id`, `kind`, `text`, `citation_ids[]` (max 3 counted), `depends_on[]`, `parent_id`}; `citations[]` = {`id`, `doc_id`, `page`, `quote`, `why_relevant`}; `abstain`; `abstain_reason`.
Claim kinds: rule, condition, exception, limit, scope, definition, cross_reference. No self-rated uncertainty is requested or displayed. The prompt tells the model to keep modal words, negations, numbers, units and boundary words exactly and to make each material condition or exception its own claim linked to its rule.

## 3. Deterministic processing (no model involved)
1. **Structure.** Missing fields, bad kinds, duplicate ids or non-integer pages make the whole answer "Needs review" (reason `no_usable_model_output`).
2. **Citations (Q-v1).** A citation is valid only if its page was retrieved, the quote is at most 40 words (never truncated), and the quote is found on the page (plain, line-break hyphen kept, or soft hyphen removed between lower-case letters; word-boundary and number/modal guards apply). Valid citations keep their span in the original page text. Otherwise rejected with a reason.
3. **Claim support.** `supported` = at least one citation id counted and all counted ids valid; `partial` = some valid, some not; `unsupported` = none valid or none listed. Only the first 3 ids count (extras flagged as a note).
4. **Dependencies.** A claim's dependencies are its `depends_on` plus every claim whose `parent_id` is this claim and whose kind is condition, exception, limit or scope. A supported claim is `validated_structural` only if all dependencies (recursively) are `validated_structural`; otherwise `dependent_flagged` (with `failed_dependencies` and `unresolved_dependencies`, including unknown ids, unknown parents and cycles). Partial claims are never validated.
5. **Views.** Primary evidence view = supported and partial claims (each labelled validated / NOT validated with the reason). Audit view = unsupported claims; they are kept in the run file and shown only in a collapsed audit list.
6. **Wording flags (K-v1; flags, never rewrites).** Compared against the claim's valid quotes:
   - modality: may/can vs shall/must/required changed (high), "may" dropped (review), modal added (review), mandatory word dropped (note);
   - negation added or dropped (high);
   - numbers: value not in quote (high), unit changed (high), number words and commas normalized (`ten` = 10, `1,000` = 1000);
   - boundary operators (within, more than, less than, at least, at most, not within, "or more/less"): changed (high), added (high), dropped (review);
   - entity-number association: unconfirmed (review), possible swapped values for a pair of numbers (high);
   - strong exception wording (except, unless, provided that, only if, other than, excluding, exempt) in a quote with no linked condition/exception claim (review).
7. **Relevance diagnostics (never a gate).** For each valid citation: keyword signal in the quote, in the surrounding 300 characters, or explanation only, plus whether the model's `why_relevant` shares content words with the question or its terms. `relevance_verified` is always false. Relevant evidence with no keyword is kept (note); a missing or unconnected explanation is flagged for review; keyword overlap is never treated as proof.
8. **Cross-references.** X-v1 regex index over all captured pages: document, page, exact text, offsets, target, availability (`captured_document`, `captured_heading_found`, `not_captured`, `external_not_captured`). Per answer: references on cited pages (and which are unresolved), references on other retrieved pages, and the corpus-wide summary, kept apart. Cross-reference claims must name a reference the index found on their cited pages. Completeness is never claimed.
9. **Review status** (observable reasons only; no confidence value):
   - `Needs review`: unusable output, abstention, NoEvidence with claims, NoEvidence without verified coverage, no claim with a valid citation, superseded-only evidence, table-only evidence.
   - `Not found in reviewed scope`: NoEvidence, no claims, coverage human-verified.
   - `Partially supported`: unsupported, partial or dependency-flagged claims present.
   - `Supported with review flags`: all else, with any review/high flags, unresolved cross-references on cited pages, unverified coverage, table-like cited pages or a model "Ambiguous" label.
   - `Structurally supported`: none of the above (unreachable while coverage is unverified).
   Every status carries the list of reasons and counts, and `semantic_entailment: "not_checked"`.

## 4. Structural validation versus semantic entailment
A validated claim means: its quotation(s) exist on the captured page, and its dependencies have quotations too. It does NOT mean the claim says what the quotation means. Wording flags catch listed kinds of drift only; they use heuristics (word windows, regex) and will produce false positives and false negatives. Unresolved semantic checks: omitted exceptions phrased in other words, scope changes ("hospital" vs "hospital helipad"), implicit negation, claim-to-quote entailment, whether a quote answers the question, cross-page conditions, table cells. These need a human reader (or an entailment evaluation with gold labels, see the protocol).

## 5. Live-run controls
`run` needs `--model`, `--max-cost-usd` (no default), `--confirm-live-spend`, and either `--retrieval-from` (replays the ordered pages from a stored run; refused if the passages hash differs) or an explicit `--embedder`. Request, token, output-token and provider-cost caps are checked before every HTTP attempt, retries included. Outputs are reserved before the first request and marked aborted if the run stops.

## 6. Not implemented
Matrix-derived zoning classification (blocked until human visual check of p.133); live probe runner for C-v0.2; any entailment model; completeness of cross-references; automatic correction of claims.

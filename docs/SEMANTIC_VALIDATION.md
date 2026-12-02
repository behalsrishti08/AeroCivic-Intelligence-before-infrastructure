# Semantic validation of model-written points

Status: heuristic REVIEW FLAGS only. No claim that interpretations are verified. `semantic_entailment` stays `"not_checked"` and `human_reviewed` stays `false` in every answer.

Layers, in order (code: `experimental/lab/answer.py::validate_points`, `experimental/lab/semantic.py`):
1. Structural: quotations must exist on the cited page (frozen matcher); tool cites must match tool values; determination language is dropped.
2. Numeric traceability: every number must appear in a cited result, quotation, the scenario or the question; otherwise dropped. Note it accepts x1000, /1000 and /100 scalings, so unit errors can pass here.
3. Semantic review flags (new): the point is kept but marked, and the Ask panel shows "Review flag: ...".

| Failure shape | Flag | Tested |
|---|---|---|
| Quote says "may", point says "must/required" | modal_escalation | yes |
| Right number, wrong unit (ft vs m, kW vs MW) | unit_mismatch | yes, also through validate_points with a real page-135 quote |
| Right number attached to a different entity (listed entity words only) | possible_wrong_entity | yes |
| Recommendation backed only by a quotation | unsupported_recommendation | yes |
| "Exempt", "does not apply", "meets" not in the quote | interpretation_not_in_quote | yes |

## Second pass (same day): the six gaps listed after the first review
| Failure shape | Flag | Basis |
|---|---|---|
| Negation reversed (point negative, quote not, or the reverse); disclaimers like "is not a determination" are ignored | negation_mismatch | negation cues in point vs quotations |
| Year not in the quotation or the cited document's recorded version | year_not_in_source | 4-digit years |
| "final"/"draft"/"proposed" status not matching the quotation or recorded version | edition_status_mismatch | status words |
| Attribution to FAA/state/local that the cited document's scope (from the corpus manifest) does not support | scope_mismatch | manifest scope vs wording |
| Names a different county than the cited document | jurisdiction_mismatch | Palm Beach vs Lakeland/Polk |
| Quotation is conditional (if/unless/where/exceeds...) but the point is not | dropped_condition | condition cues |
| Obligation given to a party the quotation does not name | obligation_attribution | actor list + must/shall |
| "is allowed/permitted/approved/compliant/safe" style wording | determination_like | determination phrases |
| Guidance ("should") stated as a requirement | modal_escalation | (first pass) |

Tests: 31 in `experimental/tests/test_semantic_adversarial.py` (synthetic fixtures; 5 named KNOWN_GAP).

## Residual limits (not caught)
Wrong entity when no listed entity word is present (north vs south boundary); scope reversals by paraphrase ("all" to "only"); double negation and the scope of a negation; a correct year attached to the wrong edition or document; pronoun actors; any subtle meaning change in a sentence that shares the quotation's cue words. Flags are lexical heuristics, so they also fire on harmless wording (false positives) and are review prompts, not verdicts. An unflagged point is not verified. Only a person reading the cited page can verify meaning.

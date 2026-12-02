# Sprint D8E report: execution reliability and controlled rerun preparation

Offline only. No network call, no paid request, no gold label, no commit or push. The D8D Dev-10 run is preserved unchanged as a historical development experiment.

Evidence classes: (a) automated structural validation (frozen code) and offline tests; (b) AI reviewer observations (Claude, not independent); (c) independent human evaluation (none; all 30 gold labels pending). This sprint changes how runs execute and are reported. It makes no accuracy claim.

## 1. Execution version E-v2

| Item | Detail |
|---|---|
| New runner | `aam_baseline/c2_exec_v2.py` (`EXEC_VERSION = "E-v2"`) |
| New report tool | `aam_baseline/compare_exec_v2.py` |
| Archive of the D8C execution layer | `aam_baseline/archive/c2_exec_v1_D8C/` (verbatim copies of `system_c2_llm.py`, `c2_stage_test.py`, `compare_c01_c02.py`, with `MANIFEST.sha256`). The originals were NOT moved or edited: they are in `FROZEN_C2_PREREG.txt` and the new runner imports them. |
| Execution freeze | `FROZEN_C2E_EXEC.txt` (runner, report tool, archive manifest). A live run verifies it and `FROZEN_C2_PREREG.txt` before any request. |
| Unchanged research layer | C-v0.2 prompt and JSON schema (hash `88607d9a79a4`), message builder, `validate_answer`, `derive_status`, Q-v1, K-v2, X-v1, probe criteria CRIT-v1. |

## 2. Changes against the D8C execution layer, and the D8D failure each one answers

| D8D observation | E-v2 change | Tests |
|---|---|---|
| Exit status 0 although 7 of 10 questions had no usable output | Run status `complete`, `incomplete`, `budget_exhausted`, `aborted`; exit status 0, 2, 3, 4. Only a run where every selected question is answered or abstained exits 0. A run with nothing selected is `incomplete`. | `incomplete_run_has_status_incomplete...`, `only_a_run_where_every_selected_question_finished_is_complete...`, `abstention_counts_as_finished...`, `main_returns_the_run_exit_status...` |
| Four truncated responses were each retried with identical settings (8 requests, same result, about USD 0.0169 of retries by derived arithmetic) | Truncation (finish_reason `length`, or no finish_reason and completion tokens >= 95% of the cap) is never retried with identical settings. Default: no retry. Optional `--on-truncation escalate-once --escalate-to N`: one retry, only with N greater than the cap just used. | `truncated_response_is_not_retried...`, `truncation_is_detected_from_completion_tokens...`, `escalation_retry_uses_a_strictly_larger_cap...` |
| The request cap (12) was consumed by retries; PBC-09 and PBC-10 were never sent | Bounded policy below; per-attempt log; pre-run planned worst case checked against `--max-cost-usd`. | `request_cap_exhaustion_is_budget_exhausted...`, `planned_worst_case_above_the_cost_limit_refuses...` |
| PBC-08 got HTTP 402; the loop would have continued to the next question had the cap not stopped it | HTTP 402 raises `HaltRun`; no further request is sent; later questions are `unsent` with the reason. 401 and 403 also halt and mark the run `aborted`. The first 200 characters of the provider error body (key redacted) are recorded for diagnosis. | `http_402_stops_the_run...`, `an_already_halted_client_refuses_further_requests`, `authorisation_failure_aborts...`, `real_client_stops_on_402...`, `provider_error_text_is_recorded...` |
| The comparison JSON had no incomplete marker and PBC-09/10 showed as ordinary rows | Every question has one status: answered, abstained, truncated, invalid_output, http_failed, unsent, not_selected, no_corpus. The comparison prints a banner such as "INCOMPLETE: 3 of 10 ... 4 truncated, 1 http_failed, 2 unsent" and the denominator (10) includes every failure. | `every_question_has_exactly_one_status...`, `comparison_never_shrinks_the_denominator...`, `legacy_d8d_run_is_classified...` |
| First-attempt usage and finish reason were not stored per question (only the last attempt, and aggregate finish counts) | Every HTTP attempt is logged: question, max_tokens, HTTP status, finish_reason, prompt/completion/reasoning/cached tokens, cost, error detail. Unreported fields are `null`. | `per_attempt_log_marks_unavailable_fields_as_none...`, `real_client_charges_the_escalated_cap...` |
| Reruns of single questions were impossible without editing the question file | `--only PBC-03,...` for staged runs; unselected questions are listed as `not_selected`. | `only_selects_questions_and_lists_the_rest...` |

## 3. Bounded retry policy (defined and tested before any live run)

| Situation | Behaviour |
|---|---|
| Truncated response | No retry by default. Optional single retry at a strictly larger cap. Never identical settings. |
| Invalid JSON, not truncated | One identical retry (default), because that case is not provably deterministic. `--invalid-json-retries 0` disables it. |
| 429, 5xx, timeout | One retry per logical call inside the client, with back-off. |
| HTTP 400 on `response_format` | Structured-output parameter dropped once and remembered. |
| HTTP 402, 401, 403 | No retry. The run stops. |
| Ceiling | At most 2 logical model calls per question (`--max-logical-calls`). Every HTTP attempt passes the request cap, token cap and conservative cost gate first. |

## 4. Provider usage and trace records from D8D (what exists and what does not)

Read-only inspection of `trace_C2_dev10_...jsonl` and the run's `accounting` block (class a).

| Field | Status |
|---|---|
| prompt, completion and total tokens, cost, cached tokens | Available for the 7 successful final attempts |
| `completion_tokens_details.reasoning_tokens` | Reported, and equal to 0 in all 7 responses |
| `finish_reason` per response | UNAVAILABLE. Only aggregate counts were kept (stop 3, length 8). |
| Raw output, usage and cost of the four FIRST (retried) attempts | UNAVAILABLE. Only the last attempt per question was stored. |
| Body of the HTTP 402 response, and whether the failed request was billed | UNAVAILABLE |
| Per-attempt latency | UNAVAILABLE |

Truncation cause, as far as the records show: the four truncated final attempts reported 1,578 to 1,582 completion tokens against a 1,600 cap, with 0 reasoning tokens. So the visible output reached the cap; hidden reasoning did not consume it. The 18 to 22 token gap below the cap is unexplained (a difference between the provider's token count and the enforced limit is a hypothesis I could not verify). The totals fit four first attempts of about the same size: total completion tokens 13,160 minus the 6,847 in the seven stored final attempts is 6,313, which is 4 x about 1,578 (inferred, not recorded). Cached prompt tokens: the retries read 4,518 to 5,496 cached tokens, so the retry cost less than the first attempt (derived: the four first attempts cost about USD 0.0221 together, the four retries USD 0.0169).

## 5. Staged rerun plan (not run; needs your approval)

Prices USD 0.30 and 2.50 per million tokens, margin 1.3. The planner's prompt-token estimate is about 1.7x the real prompt size (for example 9,665 estimated against 5,576 actual for PBC-01), so the input part of every worst case is overstated. It is a bound, not a forecast.

| Cap | Scope | One attempt, worst case | Planned worst case (2 logical calls) |
|---|---|---|---|
| 1,600 (D8D) | 10 questions | USD 0.0900 | USD 0.1799 |
| 4,096 | PBC-03 (Stage 1) | USD 0.0171 | USD 0.0343 |
| 4,096 | PBC-04 to 06 (Stage 2) | USD 0.0511 | USD 0.1022 |
| 4,096 | all 10 (Stage 3) | USD 0.1711 | USD 0.3422 |
| 1,600 then 4,096 (escalate-once) | PBC-03 | n/a | USD 0.0262 |

Raising the cap from 1,600 to 4,096 roughly doubles the per-question worst case (USD 0.0090 to USD 0.0171 per attempt). Stage 1 at about USD 0.012 for a full-cap output (no margin, real prompt size) is the cheapest informative test. Stages 1 to 3 sum to a USD 0.4787 planned upper bound; realistic spend is much lower. Whether 4,096 is enough is unknown: the truncated outputs stopped at 15 or 16 claims and I cannot tell how many more were coming. Stage 1 answers that for PBC-03 before more money is committed. If PBC-03 truncates again at 4,096, stop; the prompt cannot be changed.
I recommend 4,096 with the default no-retry policy, and Stage 1 first. Exact commands: `docs/RUNBOOK_C2_E2.md`. I ran the three stage commands offline with the API key unset: each passed the freeze check and the planned-worst-case check and stopped at "OPENROUTER_API_KEY is not set. Nothing was run." No output file was created.

## 6. Comparison of the D8D run under the new report

`docs/C_V0_2_DEV10_COMPARISON_E2VIEW.md` and `results/c2/comparison_dev10_E2view.json` (new files; `comparison_dev10.json` untouched): INCOMPLETE, 3 of 10 finished (2 answered, 1 abstained), 4 truncated (inferred from usage near the cap, labelled as such), 1 http_failed (402), 2 unsent, 20 rows without a captured corpus listed outside the denominator. C-v0.1 shows 1 to 6 validated citations on eight questions and 0 on PBC-02 and PBC-07; no accuracy comparison is made.

## 7. Tests

`aam_baseline/test_d8e.py`: 37 tests, all pass, using a scripted test double and a faked HTTP transport (no network). They cover each D8D failure above, the real client's 402 / 429 / 5xx / timeout / 400-fallback / missing-field handling, the cost bound at an escalated cap, run and exit status, denominators, `--only`, freeze checks, archive integrity, historical files and the annotation workbook. I also built a review page from an E-v2 mock run: no DOM-to-string coercion, 30 questions (the review page does not yet display the new execution statuses).

## 8. Limitations

- E-v2 has never made a live request. The faked transport mirrors what I know of the provider's responses; a real response could still surprise it.
- The cost bound is a client-side estimate, not a provider-side cap. A failed request has no usage record and may still be billed.
- The 402 cause is unknown. It may be an insufficient balance or a per-key limit; check the dashboard before Stage 1.
- `abstained` counts as a finished outcome; the report keeps it separate, but a run where every question abstains would still be `complete`.
- Legacy D8D statuses are derived, and truncation there is inferred from tokens.
- The page-level cross-reference over-flagging (PBC-01 and PBC-02) and the missing Art. 16, 2.B, 5.E and Tables 4.A.9.A-B remain; neither is an execution matter.
- No gold labels exist. A clean rerun would show that the pipeline can finish, nothing about correctness.

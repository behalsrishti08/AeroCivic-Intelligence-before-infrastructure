# C-v0.1 vs C-v0.2: execution-aware comparison

**INCOMPLETE: 3 of 10 selected questions have a finished C-v0.2 outcome (2 answered, 1 abstained); 4 truncated, 1 http_failed, 2 unsent; 0 not selected, 20 without a captured corpus (outside the denominator)**

No gold labels exist. Nothing here measures accuracy, correctness or improvement. Statuses describe execution and structural validation only.

Run status: `not recorded by the D8C execution layer (it exited 0)`. Exec version: legacy (D8C execution layer, no run status recorded). Denominator = 10 (selected questions with a captured corpus; failures and unsent questions are INCLUDED).

| Status | Count | Of denominator |
|---|---|---|
| answered | 2 | yes |
| abstained | 1 | yes |
| truncated | 4 | yes |
| invalid_output | 0 | yes |
| http_failed | 1 | yes |
| unsent | 2 | yes |
| not_selected | 0 | no (outside) |
| no_corpus | 20 | no (outside) |

| ID | C-v0.1 | C-v0.2 exec status | C-v0.2 claims / valid cites | C-v0.2 review status | Detail |
|---|---|---|---|---|---|
| PBC-01 | Found (1 valid cites) | **answered** | 1 / 1 | Supported with review flags |  |
| PBC-02 | Needs review (0 valid cites) | **answered** | 1 / 1 | Supported with review flags |  |
| PBC-03 | Found (4 valid cites) | **truncated** | 0 / 0 | Needs review | INFERRED: last-attempt completion_tokens 1580 >= 95% of the 1600-token cap; per-question finish_reason was not recorded |
| PBC-04 | Found (5 valid cites) | **truncated** | 0 / 0 | Needs review | INFERRED: last-attempt completion_tokens 1579 >= 95% of the 1600-token cap; per-question finish_reason was not recorded |
| PBC-05 | Found (5 valid cites) | **truncated** | 0 / 0 | Needs review | INFERRED: last-attempt completion_tokens 1578 >= 95% of the 1600-token cap; per-question finish_reason was not recorded |
| PBC-06 | Found (1 valid cites) | **truncated** | 0 / 0 | Needs review | INFERRED: last-attempt completion_tokens 1582 >= 95% of the 1600-token cap; per-question finish_reason was not recorded |
| PBC-07 | Needs review (0 valid cites) | **abstained** | 0 / 0 | Needs review | model returned no claims |
| PBC-08 | Found (3 valid cites) | **http_failed** | 0 / 0 | Needs review | LLM call failed (HTTP 402) |
| PBC-09 | Found (6 valid cites) | **unsent** | 0 / 0 | Needs review | budget: HTTP request cap reached (12/12, retries included) |
| PBC-10 | Found (1 valid cites) | **unsent** | 0 / 0 | Needs review | not sent: HTTP request cap reached (12/12, retries included) |

Statuses above were DERIVED from the D8C run's llm_error text, review reasons and trace because that execution layer recorded no per-question status. 'truncated' is inferred from completion tokens near the cap, not from a recorded finish_reason.

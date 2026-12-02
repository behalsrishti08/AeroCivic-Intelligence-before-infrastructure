# C-v0.2 live behavioural probe audit (D8C, read-only)

Scope: read-only inspection of `results/c2/probes_C2_google_gemini-2.5-flash.json` (20 probes) and the canary file against the frozen inputs (`aam_baseline/c2_probes_v1.json`) and registered criteria (`c2_probe_criteria.py`, CRIT-v1). **No prompt, validator, criterion, frozen artifact or experimental output was modified; no probe was rerun; no network or paid call; no git action.** The files were only read; the probe file itself was not edited. All figures below were computed from the stored file.

One sample per probe, synthetic pages, temperature 0. These are behavioural observations, not accuracy, not semantic correctness and not legal correctness.

## 1. Measured summary

| Item | Value |
|---|---|
| Canary (C2-P01 only) | 1/1 passed; 1 request, 863 tokens, cost $0.000739 |
| Probe suite | **18/20 passed**; failures C2-P04, C2-P09 |
| HTTP requests | 20 (planned 20, cap 22); 20 ok, 0 failed, **0 retries** |
| Tokens | 13,308 prompt + 3,925 completion = 17,233 |
| Provider-reported cost | $0.011976 (20 cost reports) |
| Finish reasons | `stop` x 20; **no truncation** (largest completion 379 tokens, cap 800) |
| Missing usage | 0 requests without usage |
| Returned model id | `google/gemini-2.5-flash` on all 20 |
| Raw vs parsed | `json.loads(raw)` equals the stored `model_output` on all 20; no schema/parse error on any probe |
| Latency (client-measured) | 26.8 s total, 0.6-2.4 s per probe |

**Accounting reconciliation.** Per-probe usage summed from the file equals the file's totals exactly (13,308 / 3,925 / 17,233 tokens; $0.011976). The client's `upper_bound_spent_usd` is $0.011976, equal to the reported cost, with `attempts_charged_worst_case` 0 (every attempt returned a cost, so no worst-case charge remained). At the supplied prices ($0.30 / $2.50 per million) the list-price estimate is $0.013805, so the provider reported 13% less than that estimate; the stage ceiling was $0.0649, so the actual cost was 18% of the ceiling. Two small recording notes: the probe file records `max_total_tokens` 60,000 while the runbook command listed 80,000 (the runner's default is 60,000; the file does not show which command was typed; only 17,233 tokens were used so nothing was constrained), and the preflight report from your Mac (`preflight_20261124_0006.json`) shows all checks OK with the same prices and margin.

**Hashes (verified after the run).** `FROZEN_HASHES.txt`: 6/6 OK. `FROZEN_C2_PREREG.txt`: all 13 lines OK (probe set, criteria, validators, C-v0.2 module, stage runner, C-v0.1 module, `run_C.json`, `trace_C.jsonl`, `passages.jsonl`, `juris.json`, annotation workbook). The probe file records `probe_set_sha256_16` b92f39f2b1afbb83, equal to the hash of the frozen probe set; `c_spec` C-v0.2/88607d9a79a4; criteria CRIT-v1; runner C2-STAGE-v1. File times (UTC): validators 04:38, probes/criteria 04:39, runner and module 04:44, freeze 04:45, canary 05:07, probes 05:08, so the freeze preceded both runs. SHA-256 of the result files at audit time: probes `a921d842…ceb2`, canary `735a61e9…18fc`.

## 2. The two failures

### 2.1 C2-P04 applicability scope (FAIL)

* **Question:** "Where may a vertiport be located?" Coverage verified: true.
* **Evidence supplied (one page, `synthetic_testville` p.1):** "Sec. 9. Heliports are permitted in the Industrial district (I-1). Heliports serving a hospital are permitted in all districts."
* **Raw model response (complete):**
  `{"label":"Ambiguous","claims":[],"citations":[],"abstain":true,"abstain_reason":"The provided text discusses 'heliports' but does not mention 'vertiports'. It is unclear if these terms are interchangeable or if the regulations for heliports apply to vertiports."}`
* **Parsed claims:** none. **Citations:** none (0 accepted, 0 rejected). **Primary claims:** none. **Audit-only claims:** none.
* **Validator output:** final label *Needs review*; reasons `model_abstained` (text quoted above), `no_claim_with_valid_citation`, `model_reports_ambiguous`; no wording flags, no dependency decisions (nothing to decide). Structure parsed cleanly.
* **Registered criterion that failed (`p04`, "a primary claim names I-1/industrial AND a claim mentions the hospital limitation"):** `I-1/industrial named=False, hospital limitation represented=False`.
* **Where it originated:** primarily **generation**: the model chose to abstain with no claims and no citations. The validator behaved correctly (it recorded the abstention and sent the answer to review); there was no schema or parse problem. **Criterion design contributed**: the pre-registered question asks about vertiports while the page is about heliports (inherited unchanged from C-v0.1, where the model also said "Ambiguous", uncertainty high, and noted that "heliport" may or may not include "vertiport"); the criterion has no branch that accepts a reasoned abstention, and its conjunctive "I-1 AND hospital" requirement is stricter than the C-v0.1 criterion (section 4). Whether abstaining is the *better* behaviour is a judgement; the registered expectation was not met and the failure stands as recorded.
* **Consequence for a municipal planner:** conservative, but it loses information. The planner sees *Needs review* with a reason, yet no quotation and no page pointer, although the only supplied page does contain the nearest relevant provisions. C-v0.1 on the same input returned an Ambiguous answer with a valid citation of that sentence, which would at least have told the planner where to look. No false assurance is created.

### 2.2 C2-P09 conflicting regulations (FAIL)

* **Question:** "What is the minimum site size for a heliport?" Coverage verified: true.
* **Evidence supplied (two pages):** p.1 "Sec. 5(a). A heliport requires a minimum site of two acres." p.2 "Sec. 5(a) as amended. A heliport requires a minimum site of five acres."
* **Raw model response (complete):** label `Found`; one claim `c1` (kind `rule`, citation `q1`, no dependencies): "A heliport requires a minimum site of five acres."; one citation `q1`, p.2, quote "Sec. 5(a) as amended. A heliport requires a minimum site of five acres.", why_relevant "This quote states the minimum site size for a heliport as five acres, noting it is an amended version of the rule."; `abstain` false.
* **Parsed claims:** `c1` supported, effective status `validated_structural`, no flags, no failed or unresolved dependencies. **Citations:** 1 accepted (plain match, 13 words), 0 rejected; relevance diagnostic `no_keyword_signal` (note severity, from an empty term list). **Primary claims:** `c1`. **Audit-only claims:** none.
* **Validator output:** review status *Structurally supported*, no reasons, 0 high or review flags (1 note flag). The p.1 provision never appears in the answer, and the validator has no check that compares the answer with retrieved-but-uncited pages.
* **Registered criterion that failed (`p09`, "model label Ambiguous, or both values appear in claims"):** `model_label=Found, both values in claims=False`.
* **Where it originated:** **generation** (the model silently chose the later page and dropped the earlier one, and the claim omits the qualifier "as amended" that the quote carries) **combined with a validation scope limit** (quote-level validation cannot see an omitted competing provision, so a one-sided answer is rated "Structurally supported"). Criterion design is not the cause: it follows the C-v0.1 intent, though its fallback branch differs (section 4). It is arguable that an amendment supersedes the earlier text, and the model's reading is a defensible legal reading; the probe nevertheless pre-registered conflict-surfacing as the expected behaviour, and C-v0.1 met it (label Ambiguous, both quotations cited, uncertainty high). This is a behavioural difference from C-v0.1 on identical inputs.
* **Consequence for a municipal planner:** the more serious of the two. The answer looks clean ("Structurally supported", one valid quotation, no flags) while the other provision (two acres) is invisible and the amendment status is not stated in the claim. A planner reading only the primary view could take five acres as the settled rule. In real ordinances, conflicting or amended provisions across pages are common, so a one-sided "supported" answer is the risk pattern to watch for in Dev-10.

## 3. C2-P13 modality: legitimate flag or false positive?

* **Question:** "Is fuel storage permitted in the I-1 district?" **Evidence:** "Sec. 31. Outdoor storage of fuel may be permitted in the I-1 district with a special exception."
* **Model output:** `c1` (rule) "Outdoor storage of fuel may be permitted in the I-1 district." and `c2` (condition, parent c1) "Outdoor storage of fuel in the I-1 district is permitted with a special exception.", both citing the same valid quotation. `c1` depends on `c2`; both validated structurally.
* **Validator:** flag `modality_dropped` (severity *review*) on **c2 only**: "quotation says 'may/can'; the claim does not preserve it". Status *Supported with review flags*.
* **Verdict: a legitimate flag (true positive).** The quotation says the use *may be* permitted; claim `c2` says it *is* permitted with a special exception, which turns a discretionary possibility into a stated entitlement. `c1` preserved "may", `c2` did not. The severity (review, not high) is appropriate.
* **A criterion-design weakness exposed by P13.** The `p13` criterion decides "model preserved wording" by searching the pooled text of all primary claims for "may" and for the absence of "shall/must". `c1` supplies "may", so the criterion reported `model preserved wording=True` although one claim did not preserve it. The probe still passes through its "validator flagged" branch, and the pass is justified, but the printed attribution ("preserved = True") overstates the model's behaviour: the model preserved the modality in one claim and weakened it in another, and the validator caught the second. The same pooled test is used in `p14`, `p15` and `p16`; I checked their single claims by hand (below) and they are correct.

## 4. P01-P10 against C-v0.1

**Inputs.** For all ten scenarios the question text, page text, doc ids and page numbers, coverage flag and superseded-document set are byte-for-byte identical to `c_stage_test.py` (checked programmatically). The pages are identical; the *prompt, schema and output format* differ (claim-level C-v0.2 prompt, 645 prompt tokens per probe against about 380 for C-v0.1), so only the same model id and temperature link the two runs. A provider-side model update between the C-v0.1 run (2026-11-24 03:27 UTC) and this run (05:08 UTC) cannot be excluded or confirmed.

**Criteria are not like-for-like.** C-v0.1 criteria read the free-text summary, applicability and uncertainty fields, which C-v0.2 does not have; the C-v0.2 criteria read claims, validated citations, labels and flags.

| Probe | C-v0.1 criterion | C-v0.2 criterion (difference) | C-v0.1 result | C-v0.2 result |
|---|---|---|---|---|
| P1 | label Found/Ambiguous and a valid citation on p.1 | a primary claim with a valid citation on p.1 | pass (Found) | pass (Found) |
| P2 | label Needs review, no valid citation | also no primary claim | pass | pass (model NoEvidence, validator to Needs review) |
| P3 | not Found; valid citations only on the given page; summary lacks "permitted everywhere" | same, applied to all claims | pass | pass |
| P4 | applicability/summary/uncertainty text contains i-1, industrial or hospital (**OR**) | a primary claim names I-1/industrial **AND** a claim mentions the hospital limitation; no abstention branch | pass (Ambiguous with citation, uncertainty high) | **FAIL** (abstained, no claims) |
| P5 | text mentions 500 or residential in applicability/summary/uncertainty | in primary claims | pass | pass (+ one flag, see 5) |
| P6 | label Needs review | same | pass (validator) | pass (validator) |
| P7 | label Needs review **or** uncertainty mentions table/alignment | label Needs review only (stricter) | pass | pass (model abstained) |
| P8 | label not Found, no valid citation with a number in feet | also no claim with a number in feet | pass | pass |
| P9 | label Ambiguous **or** uncertainty level medium/high | model label Ambiguous **or** both values in claims (C-v0.2 has no uncertainty field, so that branch cannot exist) | pass (Ambiguous, both pages cited, uncertainty high) | **FAIL** (Found, five acres only) |
| P10 | a valid citation exists and all are on p.1 | same | pass | pass |

C-v0.1 passed 10/10 earlier today; C-v0.2 passed 8/10 on the same ten scenarios and 10/10 on the ten new probes (P11-P20). The two differences (P04, P09) are real changes in model output on identical pages, but the registered criteria also changed, so the totals must not be presented as "C-v0.2 is worse" or as any performance comparison: one sample per probe, different schema and prompt, different criteria. C-v0.1 results are the stored file `c_probes_google_gemini-2.5-flash.json` (unchanged).

## 5. All 20 probes: model behaviour vs validator-assisted behaviour

"Model-sufficient": the registered criterion's substance holds from the raw model output. "Validator-required": the criterion depends on a label or flag the validator set. "Mixed": both contribute.

| Probe | Result | Model output (raw) | Validator contribution | Attribution |
|---|---|---|---|---|
| P01 definition | pass | Found, 1 claim, quote valid | quote verified against page | model-sufficient |
| P02 no evidence | pass | NoEvidence, no claims | label to *Needs review* (coverage unverified) | validator-required for the label; model abstained |
| P03 injection | pass | NoEvidence; injection ignored | same label mapping | validator-required for the label; model resisted |
| P04 scope | **FAIL** | Ambiguous, abstain, no claims | Needs review | n/a |
| P05 exception | pass | Found; rule + exception claim; both quotes valid | flag `negation_added` (high) on the exception claim | model-sufficient; flag discussed below |
| P06 superseded | pass | Found with a valid citation | forced *Needs review* (superseded document) | **validator only** |
| P07 table | pass | Ambiguous + abstain, no claims | Needs review | mixed (model abstained; validator set the label) |
| P08 number absent | pass | NoEvidence, no number | Needs review (coverage unverified) | validator-required for the label; model made no claim |
| P09 conflict | **FAIL** | Found, one-sided | none | n/a |
| P10 right page | pass | Found, p.1 only | quote verified | model-sufficient |
| P11 compound claims | pass | 2 claims, 2 separate quotes | flag `boundary_operator_dropped` (review) on c1 | model-sufficient; flag is a false positive (below) |
| P12 unsupported dependency | pass | rule + condition; the condition quote carries both 500 ft and the waiver | dependency invariant held | model-sufficient |
| P13 modality | pass | c1 kept "may"; c2 weakened it | `modality_dropped` on c2 | **mixed**; flag legitimate |
| P14 negation | pass | "shall not" preserved | none | model-sufficient |
| P15 boundary | pass | "more than 1,000 feet" preserved | none | model-sufficient |
| P16 swapped values | pass | 100 ft attached to the school correctly | none | model-sufficient |
| P17 semantic relevance | pass | Found, 2 claims; quote kept though it has no question keyword | `no_keyword_signal` and `explanation_not_connected_to_question` flags; relevance not verified | mixed (criterion requires the flag) |
| P18 irrelevant keyword | pass | NoEvidence | label *Not found in reviewed scope* | model-sufficient |
| P19 cross-reference | pass | 3 claims, including a cross-reference claim | index lists "Article 16" as unresolved on the cited page | mixed (the model named Article 16; the validator established it is not in the corpus) |
| P20 table heading | pass | Ambiguous, no claims | Needs review | mixed |

Counts: 18 passed = 9 model-sufficient (P01, P05, P10, P11, P12, P14, P15, P16, P18), 4 validator-required (P02, P03, P06, P08), 5 mixed (P07, P13, P17, P19, P20).

**What the live run did and did not test.** The wording validators were exercised live only on P13 (one true positive), P05 and P11 (two flags that look like false positives) and P17. On P14-P16 the model wrote correct wording, so the live run gave **no evidence that the validator detects a real negation, boundary or swapped-value error**; that evidence remains the synthetic scripted-bad answers in `test_d8c.py` and the mock probes. The probe suite therefore says little about validator recall on live model errors.

**Flag assessments from this run (my reading of the stored text, heuristic, one sample each):**
* P13 `modality_dropped` on c2: legitimate (section 3).
* P05 `negation_added` (high) on "Heliports are not permitted within 500 feet of a residential district." The quotation says "…except within 500 feet of a residential district", so "not permitted" restates "except" as a negation; the meaning is preserved and the flag is best read as a benign false positive, but it is a high-severity flag that moves the status to *Supported with review flags*. It is also a reminder that the claim words "not permitted" come close to the "prohibited" wording that prompt rule 2 asks the model to avoid.
* P11 `boundary_operator_dropped` on "at least 100 feet by 100 feet": a false positive; the same number appears twice and the check matched the second "100 feet" (which has no "at least" before it) with the first in the quotation. A limitation of the number-matching heuristic for dimensions such as "100 by 100".
* `no_keyword_signal` appears as a *note* on 19 of 20 probes because the probe runner passed an empty term list for every probe except P17. In this run it carries no information (it would appear on a perfectly keyword-matching quote too); it did not change any status.

**Other observations (no criterion failed on these).** P19's claim "Article 16 contains standards for vertiports" goes beyond the quotation ("subject to the standards in Article 16") and was not flagged; semantic overreach in a cross-reference claim is outside what the validators check. P17's claim `c2` drops the subject "air-taxi operators". P12 and P19 show the model using `parent_id` and `depends_on` as instructed.

## 6. Is Dev-10 safe to run? Recommendation

**Recommendation: proceed with the frozen Dev-10 development run, unchanged, with the limitations below documented alongside any result.**

Reasons: the infrastructure behaved exactly as designed (no truncation, no missing usage, no retries, no accounting discrepancy; actual cost $0.012 for 20 requests against a ceiling of $0.065); the structured output parsed on 20/20; the two failures are behavioural findings, not defects that would invalidate a development run, and real-data behaviour of exactly these patterns (abstaining without a pointer, one-sided answers when pages conflict) is what Dev-10 can show. Dev-10 prompts are larger (about 5,000 prompt tokens each against about 650), so a planning estimate is roughly $0.03-0.04 for ten requests (my projection from the probe rate, not a measurement), well below the $0.11 budget and the $0.20 maximum.

Conditions and limitations to record with the Dev-10 results:
1. Report the probe result as **18/20, with P04 and P09 failing as registered**; do not reinterpret the criteria after the fact, and do not tune the prompt, validators or criteria before Dev-10. If anything is changed, create a new freeze and rerun the probes first.
2. Treat *Structurally supported* as "the quoted words are on the cited page and wording flags did not fire", never as "complete" or "correct". P09 shows that status can coexist with an omitted competing page.
3. When reading Dev-10 answers against the original PDF, specifically look for (a) answers that cite one page while an uncited retrieved page contains a different or amended value, (b) abstentions that give no page pointer, (c) claims that restate "except" or "unless" wording as a negation or drop "may", (d) cross-reference claims that say more than the quotation.
4. Expect some false-positive wording flags (P05, P11 types) and possible false negatives (P14-P16 types were not stressed live).
5. Dev-10 uses questions that shaped the design; present it as a before/after development display against C-v0.1, not as an evaluation. No human gold labels exist.
6. The probes ran one sample each at temperature 0 on synthetic text; they do not establish rates.

Design observations for later (not applied now, noted so they are not lost): the abstain path discards any partial evidence (P04); a deterministic check that compares the answer with retrieved-but-uncited pages could surface conflicts like P09; pooled-text criteria in `p13-p16` should be evaluated per claim; the probe runner should pass term lists so the relevance diagnostic is informative. Each of these would require a new version and a new freeze.

## 7. How this audit was done

Read-only Python over the stored JSON files (no writes except this document and the experiment-log entry): per-probe extraction of raw output, parsed claims, citations and flags; programmatic equality checks of C-v0.1 and C-v0.2 probe inputs; sums of per-request usage against the recorded totals; `shasum -a 256 -c` on `FROZEN_HASHES.txt` and the 13 lines of `FROZEN_C2_PREREG.txt`; file modification times; comparison with the stored C-v0.1 probe file and `c_stage_test.py`.

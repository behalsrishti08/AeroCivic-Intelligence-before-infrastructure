# C-v0.2 pre-registered evaluation protocol

Status: DRAFT for your approval. Written before any C-v0.2 live run. Nothing below has been measured. No gold label exists yet; none is created here. Numbers of questions are deliberately left to be fixed by you before the run.

## 1. Three separate evidence sets
| Set | What it is | Allowed use | Never used for |
|---|---|---|---|
| **Dev-10** | The ten Palm Beach questions already inspected in D7 (PBC-01..10) | Developing and debugging C-v0.2; descriptive before/after display | Any reported performance figure. They shaped the design, so they are contaminated. |
| **Probes** | Synthetic one-page behavioural probes (existing P1-P10 for C-v0.1; new C-v0.2 probes below) | Checking that specific behaviours exist (abstain, injection, dropped claim, flagged drift) | Rates or accuracy; each probe is one sample |
| **Unseen-N** | New real questions (and, where possible, a jurisdiction document not inspected so far), written before any system is run on them | The only source of reported results | Prompt, validator or threshold changes after it is run |

Unseen-N rules: question wording fixed and hashed first; independent gold labels prepared by annotators who have not seen any system output, run file, audit or review page; two annotators per question, a third adjudicates; agreement reported with the method named (Cohen's kappa) once data exist; the workbook hash is recorded; the set is run once per system configuration; every question is reported, including failures. N and the document list are set by you in an addendum before the run; no power claim is made.

## 2. Gold items an annotator must prepare per Unseen-N question
- answerable in the captured corpus? (yes / partly / no / unknown-corpus-incomplete);
- reference page(s) holding the answer;
- list of key facts the answer needs (each with a short source quote);
- list of material conditions and exceptions;
- list of cross-references the answer depends on, and whether each target is in the corpus;
- legal-modality-sensitive and number-sensitive facts (for drift checks).

## 3. Systems compared
Retrieval: A (A-v0.2), B1 (BM25+LSA), B2 (BM25+BGE). Answers: C-v0.1 and C-v0.2 on identical retrieved pages (replayed from the B2/C ordered pages), same model `google/gemini-2.5-flash`, temperature 0. C-v0.1 on Unseen-N requires its own approved spend and is reported separately.

## 4. Metrics, denominators and who produces the number
| Metric | Definition | Denominator | Source |
|---|---|---|---|
| Retrieval hit@5 | reference page in the top 5 | questions with a gold reference page | gold + automatic (A, B1, B2) |
| Retrieval rank | rank of first reference page (report distribution, not only a mean) | same | automatic |
| Citation validity | valid citations / citations produced | citations | automatic (Q-v1) |
| Claim structural support | primary-view claims with `structurally_validated` / all claims | claims | automatic |
| Claim support (human) | primary-view claims a human rates "supported by the quoted text" (rubric: supported / partly / unsupported / contradicted) | primary-view claims | two annotators |
| Unsupported-conclusion rate | primary-view claims rated unsupported or contradicted, plus "Found" answers on gold-unanswerable questions / (primary claims + Found answers) reported separately for each term | as stated | annotators |
| Exception completeness | gold material conditions/exceptions represented by a primary-view claim with a valid citation (human match) / gold conditions and exceptions | gold exceptions | annotators |
| Answer coverage | gold key facts represented by a primary-view claim / gold key facts; also share of answerable questions whose status is not "Needs review" | gold facts; answerable questions | annotators |
| Abstention (2x2) | among gold-unanswerable: share ending "Needs review" or "Not found"; among answerable: share ending "Needs review" (over-abstention) | each group | gold + automatic |
| Wording-flag precision | flags confirmed by a human as a real meaning change / flags raised | flags | annotators |
| Wording-flag recall (seeded) | seeded meaning changes (may/shall, negation, numbers, units, boundary words) detected / seeded changes, on a synthetic perturbation set built from real quotations | seeded cases | automatic, synthetic, offline |
| Cross-reference recall | gold cross-references found by the index / gold cross-references | gold references | annotators; completeness is never claimed |
| Cost | provider-reported USD and tokens per question and total | questions | run accounting |
| Latency | per-question seconds from the run file | questions | run file |
| Reliability | HTTP failures, retries, truncated outputs, malformed outputs | requests | run accounting |

Proportions are reported as counts with the denominator, and with Wilson intervals only if N is large enough for you to approve; otherwise counts only. Per-question tables are published alongside any summary. No composite score. Results for Dev-10 are shown as before/after tables labelled "development, not evaluation".

## 5. New offline probes for C-v0.2 (to be implemented and pre-registered, then run once)
claim without citation is excluded; compound claim with one fabricated quote is not validated; unsupported exception flags its rule; hyphen-broken quote accepted; same quote with a changed number rejected; may turned into shall flagged; negation dropped flagged; "within" turned into "less than" flagged; relevant evidence with no keyword kept; off-topic evidence with keyword unproven; cross-reference to an uncaptured article listed and not resolved; table-only evidence needs review; prompt-injection page text ignored; superseded-only evidence needs review. Offline versions already exist as unit tests; live versions need the probe runner (not yet written) and a budget.

## 6. Run order and stop rules
1. Fix N, documents, question hash, annotator instructions; annotators finish gold independently.
2. Freeze: hashes of question set, gold workbook, passages, C-v0.2 code and prompt, model id, caps.
3. Offline checks (unit tests, mock replay) pass.
4. Probe run (one sample each), then Dev-10 replay, then Unseen-N, each only with your explicit approval of that spend. Stop at the first budget cap, truncation, or provider error; keep the file and do not retry under the same name.
5. Compute metrics with the script frozen in step 2. Report all questions.

Budget: the proposed additional budget is USD 0.20 and is NOT authorized. Planning estimate only (from C-v0.1 usage, 10 questions about 5.2k prompt tokens each, and assumed prices around USD 0.30 / 2.50 per million input/output tokens, which may change): Dev-10 replay under C-v0.2 is roughly USD 0.03 to 0.06 at the 1,600-token output cap. The run stops by itself on the cost cap using provider-reported cost.

## 7. Threats and limits stated in advance
Dev-10 contamination; one model and one embedder; Palm Beach Article 4 only until other jurisdictions are captured; heuristic wording checks and regex cross-reference index; structural validation is not entailment; annotator subjectivity; prompt wording was written after seeing C-v0.1 failures; results will not generalize beyond the captured documents.

## 8. Explicitly not done
No gold labels were created or filled. No metric was computed. Hit@k, claim support and every other quantity above is "to be measured".

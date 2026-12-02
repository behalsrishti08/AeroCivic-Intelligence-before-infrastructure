# C-v0.2 live runbook (canary, behavioural probes, Dev-10)

Status: prepared in Sprint D8C. **Nothing in this file has been executed.** You run every live command yourself, after reading the preflight report.
Total of the three stage ceilings is below your $0.20 planned maximum; the ceilings are *client-side conservative bounds*, not forecasts and not provider-side caps.

## 0. Before anything (no cost)

```bash
cd ~/Desktop/AAM-Planning-Evidence
python3 -I aam_baseline/test_d8c.py          # expect 30/30
python3 -I aam_baseline/test_c2.py           # expect 40/40
python3 -I aam_baseline/test_d8a.py          # expect 21/21
shasum -a 256 -c FROZEN_HASHES.txt           # expect 6 x OK
shasum -a 256 -c <(grep -v '^#' FROZEN_C2_PREREG.txt)   # every line OK
```

1. **Set a spending limit on the OpenRouter key itself** (dashboard: credit limit of about $0.25 for this key, or load only that much credit). The client-side bound below is not a hard cap, and this is the only provider-side protection.
2. **Verify the model's prices** on the OpenRouter page for `google/gemini-2.5-flash` and put them in the variables. The planning values ($0.30 per million input tokens, $2.50 per million output tokens) come from D7 notes and may be out of date. If the real prices are higher, the ceilings in the preflight report grow; re-read them.
3. Enter the key without echoing it or saving it in history:

```bash
read -s OPENROUTER_API_KEY; export OPENROUTER_API_KEY
export MODEL=google/gemini-2.5-flash P_IN=0.30 P_OUT=2.50     # replace with the verified prices
```

## 1. Preflight (no cost): review this report before running anything live

```bash
python3 aam_baseline/c2_preflight.py --model $MODEL --price-in-per-m $P_IN --price-out-per-m $P_OUT --price-margin 1.3 \
  --out results/c2_preflight/preflight_$(date +%Y%m%d_%H%M).json
```

Every line must say `OK`, including "OPENROUTER_API_KEY is set". Read the three stage ceilings; their sum must not exceed what you are willing to risk. Do not continue if any check fails. If the preflight says the freeze changed, nothing live will run until the freeze is re-created and you have re-read the change.

## 2. Canary (1 planned request, ceiling about $0.009, budget $0.01)

```bash
python3 aam_baseline/c2_stage_test.py canary --model $MODEL --confirm-live-spend \
  --max-cost-usd 0.01 --price-in-per-m $P_IN --price-out-per-m $P_OUT --price-margin 1.3 \
  --max-requests 3 --max-output-tokens 800 --max-total-tokens 20000
echo "exit status: $?"
```

Output: `results/c2/probes_C2_CANARY_google_gemini-2.5-flash.json`. It runs probe C2-P01 only.

| Exit | Meaning | What to do |
|---|---|---|
| 0 | the strict C-v0.2 JSON came back, usage was reported, probe C2-P01 behaved as pre-registered | go on |
| 1 | the call worked but P01 did not behave | stop; read the file; do not run the probes until you understand it |
| 2 | HTTP error, cap reached, truncated output, missing key, or freeze mismatch | stop; no retry under the same name; to try again use `--tag r2` (and raise `--max-output-tokens` if the output was truncated) |

Stop conditions inside the stage: the first infrastructure error, a request or cost bound reached, or `finish_reason=length`. Look in the file at `accounting.cost_control` (client upper bound) and `provider_cost_usd_reported`.

## 3. Behavioural probes (20 planned requests, ceiling about $0.065, budget $0.07)

Only after the canary exits 0.

```bash
python3 aam_baseline/c2_stage_test.py probes --model $MODEL --confirm-live-spend \
  --max-cost-usd 0.07 --price-in-per-m $P_IN --price-out-per-m $P_OUT --price-margin 1.3 \
  --max-requests 22 --max-output-tokens 800 --max-total-tokens 80000
echo "exit status: $?"
```

Output: `results/c2/probes_C2_google_gemini-2.5-flash.json` (all 20 probes, full analysis and raw model output per probe).

| Exit | Meaning | What to do |
|---|---|---|
| 0 | all 20 probes behaved as pre-registered on this one sample | not a performance claim; go on |
| 1 | at least one probe did not behave | **not** a reason to change criteria or prompts and rerun. Read each failed probe's `detail` and raw output; decide with the team whether Dev-10 is still worth running. Record the failure as is |
| 2 | infrastructure failure or incomplete (a probe was not sent, cap reached, truncation) | stop; keep the file; rerun only with `--tag r2` after fixing the cause |

The run stops at the first infrastructure error. A behaviour failure (exit 1) does not stop the remaining probes.

## 4. Dev-10 (10 planned requests on the stored BGE retrieval, ceiling about $0.11, budget $0.11)

Only after the canary exits 0 and you have read the probe results. This is a *development* run on questions that shaped the design; it is a before/after display, not an evaluation.

```bash
python3 aam_baseline/system_c2_llm.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx \
  results/c2/run_C2_dev10_google_gemini-2.5-flash.json \
  --retrieval-from results/run_C.json --trace results/c2/trace_C2_dev10_google_gemini-2.5-flash.jsonl \
  --model $MODEL --confirm-live-spend --max-cost-usd 0.11 --price-in-per-m $P_IN --price-out-per-m $P_OUT --price-margin 1.3 \
  --max-requests 12 --max-total-tokens 150000 --max-output-tokens 1600
echo "exit status: $?"
```

No embedder runs: the ordered pages are replayed from `results/run_C.json` (refused if the passages hash differs). Questions with no captured corpus (Lakeland, Orlando) send no request.

Stop conditions: any request, token or cost bound stops further requests; the remaining questions are written as "not sent" with the reason and `accounting.budget_exhausted` records it. If the process is interrupted, the output file holds an `aborted` marker, never partial results. An aborted or incomplete run is not a result: do not reuse the output name (give a new output path and trace path if you must repeat).

## 5. After the Dev-10 run (no cost)

```bash
RUN=results/c2/run_C2_dev10_google_gemini-2.5-flash.json
TRACE=results/c2/trace_C2_dev10_google_gemini-2.5-flash.jsonl
python3 aam_baseline/verify_retrieval_reuse.py --c2 $RUN --source results/run_C.json --b2 results/run_B2_bge.json \
  --passages results/passages.jsonl --out results/c2/retrieval_reuse_dev10.json
python3 aam_baseline/compare_c01_c02.py --c1 results/run_C.json --c2 $RUN --c1-trace results/trace_C.jsonl --c2-trace $TRACE \
  --revalidation results/revalidation_Qv1_C.json --out results/c2/comparison_dev10.json
python3 aam_baseline/build_review_ui_v4.py results docs/review_v4_c2_dev10.html --c2 $RUN
```

Any retrieval difference is recorded in the first report and must be understood before the comparison is read. Open the review page and read the claims against the original PDF (`captured/pbc_article4/Article4.pdf`). Validation counts are not semantic correctness.

## What a stage cannot protect you from

* The cost bound uses your prices, a characters-per-token estimate (scaled up automatically if the provider ever reports more prompt tokens than estimated) and a margin. If the provider's price changes or bills something the response does not show, the real bill can differ. The provider-side credit limit from step 0 is the only hard cap.
* A failed or timed-out request may still be billed; the bound charges each such attempt at its worst case.
* The probes and Dev-10 call the same model once per probe or question at temperature 0; they show behaviour on one sample.

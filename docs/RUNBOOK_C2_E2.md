# Runbook: C-v0.2 staged rerun under execution layer E-v2

Status: PREPARED, NOT RUN. Nothing here has been executed live. Every step that spends money needs your explicit go-ahead.
This runbook supersedes the Dev-10 section of `RUNBOOK_C2_LIVE.md` for any rerun. The D8D Dev-10 run stays as a historical development experiment.

Evidence labels used below: structural validation = frozen code; AI reviewer observation = Claude, not independent; independent human evaluation = none (gold labels pending). A successful rerun says nothing about accuracy.

## 0. Preconditions you must settle first

1. **HTTP 402 in D8D has an unknown cause.** The old client did not record the error body. E-v2 records the first 200 characters of any provider error body (key redacted) in the run's `attempts` list. Before Stage 1, check the OpenRouter dashboard: credit balance and any per-key credit limit. Make sure the limit is at least the Stage ceiling you are about to run. The client-side cost bound is not a provider-side cap; set a credit limit on the key as well.
2. **Verify prices on the provider model page.** The numbers below (USD 0.30 per M input, 2.50 per M output, margin 1.3) are the ones used in D8C/D8D. D8D's provider-reported cost for PBC-01 equals 5,576 x 0.30/M + 245 x 2.50/M exactly (USD 0.0022853), so the input and output rates match the provider's own accounting for uncached requests. That is evidence from the records, not a published price.
3. Run from the repo root on the Mac, with the API key set only in your shell.

```bash
cd ~/Desktop/AAM-Planning-Evidence
python3 -I aam_baseline/test_d8e.py      # expect 37/37
python3 -I aam_baseline/test_c2.py       # expect 40/40
python3 -I aam_baseline/test_d8c.py      # expect 30/30
read -s OPENROUTER_API_KEY; export OPENROUTER_API_KEY
export MODEL=google/gemini-2.5-flash P_IN=0.30 P_OUT=2.50
# the runner itself also verifies FROZEN_C2_PREREG.txt, FROZEN_C2E_EXEC.txt and the C-v0.2 prompt hash 88607d9a79a4 before any request
```

## 1. Offline cost plan (free)

```bash
python3 -I aam_baseline/c2_exec_v2.py plan results/passages.jsonl results/juris.json results/annotations_run1.xlsx \
  --retrieval-from results/c2/run_C2_dev10_google_gemini-2.5-flash.json \
  --price-in-per-m $P_IN --price-out-per-m $P_OUT --max-output-tokens 4096 --only PBC-03
```

## 2. Stage 1: ONE previously truncated question (PBC-03), cap 4096

Planned worst case USD 0.0343 (2 logical calls x USD 0.0171 each). One attempt at the full cap, no margin, is about USD 0.012 (actual prompt about 5.5K tokens; the planner's prompt estimate is about 1.7x too high and is deliberately conservative).

```bash
python3 aam_baseline/c2_exec_v2.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx \
  results/c2/run_C2_E2_stage1_PBC03_google_gemini-2.5-flash.json \
  --retrieval-from results/run_C.json --trace results/c2/trace_C2_E2_stage1_PBC03_google_gemini-2.5-flash.jsonl \
  --model $MODEL --confirm-live-spend --only PBC-03 \
  --max-output-tokens 4096 --max-requests 3 --max-total-tokens 60000 --max-cost-usd 0.04 \
  --price-in-per-m $P_IN --price-out-per-m $P_OUT --price-margin 1.3
echo "exit status: $?"
```

Exit status: 0 complete, 2 incomplete, 3 budget exhausted, 4 aborted. Anything but 0 means the run is not finished.
Default retry policy: a truncated response is NOT retried. Do not add `--on-truncation escalate-once` for Stage 1.

**Proceed to Stage 2 only if** the exit status is 0, PBC-03 is `answered`, its `finish_reason` is `stop`, and its completion tokens are well below 4096. If PBC-03 truncated again at 4096, STOP and report; do not raise the cap on your own, because the frozen prompt cannot be changed to shorten the output.

## 3. Stage 2: the other three truncated questions (PBC-04, 05, 06), cap 4096

Planned worst case USD 0.1022. Use `--max-requests 8 --max-total-tokens 150000 --max-cost-usd 0.11 --only PBC-04,PBC-05,PBC-06` and output names `run_C2_E2_stage2_PBC04-06_...json` / `trace_C2_E2_stage2_PBC04-06_...jsonl`. Same other flags as Stage 1. Same gate: exit 0 and all three `answered` or `abstained`.

## 4. Stage 3: full Dev-10 in one run (a single coherent record at identical settings)

Planned worst case USD 0.3422 (10 questions x 2 logical calls at 4096). One attempt each is USD 0.1711. Use `--max-requests 20 --max-total-tokens 300000 --max-cost-usd 0.35`, no `--only`, output names `run_C2_E2_dev10_...json` / `trace_C2_E2_dev10_...jsonl`.

Total planned worst case across Stages 1 to 3: USD 0.4787. Realistic spend is far lower: D8D answered questions cost about USD 0.0023 each and a truncated 1,580-token attempt about USD 0.004 to 0.0055. The three stages together are your upper bound only if every call is retried at the full cap.
If you decide stages 1 and 2 are enough evidence and want to skip Stage 3, say so; Stage 3 is what gives one complete run record.

## 5. After each run (no cost)

```bash
RUN=results/c2/run_C2_E2_stage1_PBC03_google_gemini-2.5-flash.json
TRACE=results/c2/trace_C2_E2_stage1_PBC03_google_gemini-2.5-flash.jsonl
python3 aam_baseline/compare_exec_v2.py --c01 results/run_C.json --c02 $RUN --trace $TRACE \
  --out results/c2/comparison_E2_stage1.json --md docs/C_V0_2_E2_STAGE1_COMPARISON.md
python3 aam_baseline/verify_retrieval_reuse.py --c2 $RUN --source results/run_C.json --b2 results/run_B2_bge.json \
  --passages results/passages.jsonl --out results/c2/retrieval_reuse_E2_stage1.json
```

Open the JSON: `run_status`, `exec.status_counts`, `exec.unsent`, `exec.halt`, and `exec.attempts` (per-attempt max_tokens, finish_reason, reasoning_tokens, cached_tokens, cost, error_detail). A field the provider did not report is `null`, meaning unavailable, never zero.

## 6. Stop conditions

- HTTP 402, 401 or 403: the run stops at once; every remaining selected question is written as `unsent` with the reason. 401/403 mark the run `aborted`.
- Request cap, token cap or cost bound reached: the run stops; remaining questions are `unsent`; status `budget_exhausted`.
- A selected question that is truncated or invalid is a failure, never dropped from the denominator; the run is `incomplete` (exit 2).
- Do not reuse an output name. An existing file is refused.

# Runbook for Sprint C (commands for your Mac)

Everything below runs on your own machine; the build sandbox could not run the neural model or call an LLM. Nothing here has been run with a real LLM or the neural embedder yet.

## 0. Setup (once)
```
cd ~/Desktop/AAM-Planning-Evidence
python3 -m venv .venv && source .venv/bin/activate
pip install fastembed numpy scikit-learn openpyxl pdfplumber pypdf
```
(`pdftotext` from poppler is used if present: `brew install poppler`.)

## 1. Smoke-test the neural embedder (needs network once, to download the model)
```
python3 aam_baseline/smoke_test_fastembed.py --out results/smoke_fastembed.json
```
Expect `"pass": true`. If it fails, send me `results/smoke_fastembed.json`. Do not continue to step 2 with another model quietly; tell me and we version the change.

## 2. B-v0.2 (bge-small) on Palm Beach, separate from B-v0.1 (LSA)
```
python3 aam_baseline/system_b_neural.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx results/run_B2_bge.json --embedder fastembed
python3 aam_baseline/system_b_neural.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx results/run_B2_bge_paraphrase.json --embedder fastembed --queries paraphrase
```
Both write new files; the LSA results (`run_B.json`) are never overwritten.

## 3. System C (needs your OpenRouter key in the environment only)
```
export OPENROUTER_API_KEY=...     # type it in the terminal; never save it in a file or the repo
python3 aam_baseline/system_c_llm.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx results/run_C.json --embedder fastembed --model <OpenRouter model id> --trace results/trace_C.jsonl
```
You choose the model id; there is no default. Cost is the number of questions times about five pages of text, so ten Palm Beach questions is small. The professor's shared credits may run out: check balance first. Only run C on questions whose labels you have NOT yet used to change any prompt.

## 4. Review interface
```
python3 aam_baseline/build_review_ui.py results docs/review.html --annotations results/annotations_run1.xlsx
open docs/review.html
```
Shows A/B/C results, retrieved pages (click a page number to read it with matches highlighted), C's validated citations and rejected ones, uncertainty, and document versions.

## 5. Tests
```
python3 -I aam_baseline/test_system_b.py && python3 -I aam_baseline/test_system_c.py && python3 -I aam_baseline/system_a_keyword.py selftest
```

## 6. Annotation (parallel, independent)
Two people label from the PDF only. Do not open run_*.json or review.html before labeling. Gold pages as `pbc_article4:135`. After both finish and disagreements are recorded, run:
```
python3 aam_baseline/system_a_keyword.py eval results/run_B.json results/annotations_run1.xlsx
python3 aam_baseline/eval_semantic.py results/passages.jsonl results/annotations_run1.xlsx results/run_A.json results/run_B.json results/run_C.json
```


---
# Sprint D additions (all commands run in Mac Terminal from ~/Desktop/AAM-Planning-Evidence)

## D1. Reproduce neural B with the cache (cold, then warm) and compare to your original run
```
source .venv/bin/activate
R=results; A=$R/annotations_run1.xlsx
python3 aam_baseline/test_cache.py                                   # 13 plumbing tests; expect 13/13
python3 aam_baseline/system_b_cached.py run $R/passages.jsonl $R/juris.json $A $R/run_B2_bge_repro1.json --embedder fastembed
python3 aam_baseline/system_b_cached.py run $R/passages.jsonl $R/juris.json $A $R/run_B2_bge_repro2.json --embedder fastembed
python3 aam_baseline/verify_reproduction.py $R/run_B2_bge.json $R/run_B2_bge_repro1.json    # exit 0 = same pages and labels
python3 aam_baseline/verify_reproduction.py $R/run_B2_bge_repro1.json $R/run_B2_bge_repro2.json
python3 aam_baseline/system_b_cached.py run $R/passages.jsonl $R/juris.json $A $R/run_B2_bge_para_repro.json --embedder fastembed --queries paraphrase
python3 aam_baseline/verify_reproduction.py $R/run_B2_bge_paraphrase.json $R/run_B2_bge_para_repro.json
```
First run is cold (~5 min, fills `.cache/embeddings/`), the second takes seconds. Write down what `verify_reproduction.py` prints, including any mismatch: tiny score differences from batch order are expected; a changed page list is a finding, not an error to hide. The files never overwrite (the script refuses an existing name). The `.cache/` folder is in `.gitignore`.

## D2. Interactive app (new planner questions)
```
python3 aam_baseline/serve_app.py --passages results/passages.jsonl --juris results/juris.json --annotations results/annotations_run1.xlsx --embedder fastembed --session-log results/app_sessions.jsonl
open http://127.0.0.1:8765/
```
Retrieval-only works without a key. With analysis enabled (key stays in this Terminal only):
```
read -s OPENROUTER_API_KEY; export OPENROUTER_API_KEY      # type the key, press Enter; nothing is echoed or saved
python3 aam_baseline/serve_app.py --passages results/passages.jsonl --juris results/juris.json --annotations results/annotations_run1.xlsx --embedder fastembed --model <OPENROUTER_MODEL_ID> --max-llm-calls 40 --session-log results/app_sessions.jsonl
```
Browser checks (write pass/fail in the log): Lakeland shows "no captured text" and returns Needs review without a model call; a Palm Beach question lists 5 pages; click a page number to read it with your words highlighted; table-like pages show a banner; with the checkbox on, every quote is a "cite" box and any bad quote is a red "Rejected citation" box.

## D3. Staged live System C test (OpenRouter), cheapest first
```
python3 aam_baseline/c_stage_test.py plan                               # no network: lists 10 pre-registered probes
python3 aam_baseline/c_stage_test.py dry                                # no network: prints exact messages for probe P1
read -s OPENROUTER_API_KEY; export OPENROUTER_API_KEY
python3 aam_baseline/c_stage_test.py canary --model <OPENROUTER_MODEL_ID>      # 1 call: key, model, JSON structure, tokens
python3 aam_baseline/c_stage_test.py probes --model <OPENROUTER_MODEL_ID>      # 10 calls, writes results/c_probes_<model>.json
# only if canary and probes look sane, Palm Beach (10 questions, uses the cache so no re-embedding):
python3 aam_baseline/system_c_llm.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx results/run_C.json --embedder fastembed --model <OPENROUTER_MODEL_ID> --trace results/trace_C.jsonl
grep -c "sk-or" results/run_C.json results/trace_C.jsonl results/c_probes_*.json     # expect 0 for each
unset OPENROUTER_API_KEY
```
Probe note: P2, P6, P7 and P8 are largely guaranteed by the deterministic validator even with a bad model (checked with a scripted bad mock), so a pass there says the validator works; P3, P4, P5, P9 and P10 are the ones that test the model. Read `model_output` and `raw` in the JSON for every FAIL before judging it: a brittle keyword check can fail a correct answer.
Choose the model yourself; do not change prompts after seeing probe results without versioning C (C-v0.2) and logging why.

## D4. Capture and annotation in parallel
Lakeland and Orlando steps: `docs/MANUAL_CAPTURE.md`. After capture, add the files, run `capture_sources.py` as described there, then re-run A (frozen), B-cached and C on the new jurisdictions. Annotators must not open `run_*.json`, `audit_runs.json`, `neural_findings.md` or the app before labeling.


## D5. System C now reuses the same embedding cache (added after review)
Finding: before this change `system_c_llm.py` called `B.make_embedder(...)` directly, so it did NOT use the cache and would have re-embedded all 815 windows (~5 min) on every run. Now `fastembed` runs go through the same sqlite cache and model identity as `system_b_cached.py` (default folder `.cache/embeddings`); the run file gets a `fingerprint` block and `retrieval.cache` with hits/misses. `lsa` and `st` are not cached (LSA is fitted per corpus; `st` has no weights hash in the cache key). `--no-cache` forces uncached. C-v0.1 prompt hash is unchanged (26ee306a69d6).
Full regression on the Mac (now includes the C cache tests):
```
cd ~/Desktop/AAM-Planning-Evidence && source .venv/bin/activate
shasum -a 256 -c FROZEN_HASHES.txt \
&& python3 -I aam_baseline/system_a_keyword.py selftest \
&& python3 -I aam_baseline/test_system_b.py \
&& python3 -I aam_baseline/test_system_c.py \
&& python3 -I aam_baseline/test_cache.py \
&& python3 -I aam_baseline/test_c_cache.py
```
Expect: six OK lines, SELFTEST OK, 7/7, 13/13, 13/13, 15/15. After the D1 cold run has filled the cache, a C run should print `misses=0` in its fingerprint (check `retrieval.cache` in `run_C.json`).


## D6. Live System C, Gemini 2.5 Flash via OpenRouter (hard-capped; run in this order, stop at the first problem)
Model id (as listed on OpenRouter): `google/gemini-2.5-flash`. At the time I looked, OpenRouter listed it at about $0.30 per million input tokens and $2.50 per million output tokens and as supporting JSON-schema structured output; check the model page and your balance yourself. These are upper bounds from the caps, not predictions: canary <= 3 requests and 60k tokens; probes <= 30 requests and 60k tokens; Palm Beach <= 25 requests and 150k tokens.

Regression first (also needs `node` for the UI checks; `node --version`):
```
cd ~/Desktop/AAM-Planning-Evidence && source .venv/bin/activate
shasum -a 256 -c FROZEN_HASHES.txt \
&& python3 -I aam_baseline/system_a_keyword.py selftest \
&& python3 -I aam_baseline/test_system_b.py \
&& python3 -I aam_baseline/test_system_c.py \
&& python3 -I aam_baseline/test_cache.py \
&& python3 -I aam_baseline/test_c_cache.py \
&& python3 -I aam_baseline/test_preflight.py
```
Expect 6 OK, SELFTEST OK, 7/7, 13/13, 13/13, 15/15, 34/34. `test_preflight.py` exits 1 if `node` is missing (it prints SKIP; skipped checks are not counted as passed).

Key (typed, hidden, never written to disk) and model:
```
read -s OPENROUTER_API_KEY; export OPENROUTER_API_KEY
M=google/gemini-2.5-flash
```
Step 1, canary (1 request, 3 at most). Exit 0 means it behaved as pre-registered, not just that JSON came back:
```
python3 aam_baseline/c_stage_test.py canary --model $M; echo "canary exit=$?"
```
Exit 1 = valid output but wrong behaviour; exit 2 = infrastructure problem. If stderr says the output hit the token limit, re-run with `--max-output-tokens 4000` (and use the same flag in steps 2 and 3, so the setting is the same everywhere). Do not continue unless the exit is 0.

Step 2, 10 behavioural probes (writes a new `results/c_probes_google_gemini-2.5-flash.json`; refuses if it exists):
```
python3 aam_baseline/c_stage_test.py probes --model $M --max-requests 30; echo "probes exit=$?"
```
Read every FAIL in that file (`model_output`, `raw`) before judging it. P2, P6, P7, P8 are largely guaranteed by the validator; P3, P4, P5, P9, P10 test the model. Do not edit prompts after seeing results unless you create C-v0.2 and log why.

Step 3, real Palm Beach run (10 model calls; embeddings come from the cache; refuses existing output names):
```
python3 aam_baseline/system_c_llm.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx results/run_C.json --embedder fastembed --model $M --max-requests 25 --max-total-tokens 150000 --trace results/trace_C.jsonl
python3 -c "import json;d=json.load(open('results/run_C.json'));print(json.dumps(d['accounting'],indent=1));print(d['retrieval']['cache'])"
grep -c "sk-or" results/run_C.json results/trace_C.jsonl results/c_probes_*.json     # each must be 0
unset OPENROUTER_API_KEY
```
If a run stops (`status: aborted` or `budget_exhausted` is set) keep that file as a record and re-run with a new name, e.g. `results/run_C_try2.json` and `results/trace_C_try2.jsonl`. Compare `accounting.provider_cost_usd_reported` (if present) and token counts with the OpenRouter activity page, and send me the accounting block.

Then build the corrected review page:
```
python3 aam_baseline/build_review_ui.py results docs/review_with_C.html --annotations results/annotations_run1.xlsx && open docs/review_with_C.html
```
Browser checks: Lakeland and Orlando rows show "No documents captured"; Palm Beach rows show Article 4; C's citations open the cited page; any rejected citation is listed in red. Annotators must not open this page or `run_C.json` before labeling.

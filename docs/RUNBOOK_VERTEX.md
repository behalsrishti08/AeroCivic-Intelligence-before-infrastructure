# Runbook: Vertex AI Gemini, D8E Stage 1, and Cloud Run (Sprint D9)

Nothing in this file has been executed. Every command below is for you to run after you have read it. Claude made no paid call, deployed nothing and committed nothing.

## 1. What changed

- `aerocivic/live.py` (L-v1): live analysis. Sends retrieved pages to the **frozen C-v0.2 prompt and schema** and runs the **frozen validators** (Q-v1, K-v2, X-v1). No C-v0.3.
- `aerocivic/server.py`: new `POST /api/analyze`. Live is **off unless `AEROCIVIC_LIVE=1`**. Off or failing, the endpoint returns a clearly labelled saved result.
- `aam_baseline/c2_run_vertex.py`: runs the unchanged E-v2 runner through Vertex for staged evaluation (Stage 1). E-v2 and its freeze hashes are untouched.
- `deploy/` + `aerocivic/Dockerfile`: Cloud Run files (dry run by default).

Result kinds the app and API always keep apart: `live_generated`, `cached_live_result` (earlier model output, **not newly generated**), `saved_fallback` (2026-11-24 development run, **not newly generated**), `unavailable`, `no_evidence` (no model call).

## 2. Model, price and compatibility check (27 Nov 2026)

Verified on Google's pages (fetched today):
- Model ID `gemini-2.5-flash` on Vertex AI; GA; 1,048,576 input tokens. Source: Vertex AI model page for Gemini 2.5 Flash.
- Standard price, up to 200K input tokens: **USD 0.30 per 1M input tokens, USD 2.50 per 1M output tokens** (output includes reasoning tokens). Source: Vertex AI generative pricing page. Requests that return 4xx/5xx are not charged. Batch/Flex is half price (not used).
- Vertex has an OpenAI-compatible Chat Completions endpoint `.../projects/P/locations/L/endpoints/openapi/chat/completions` with model `google/gemini-2.5-flash`, `response_format` (`json_schema` without full recursion), `max_tokens`, and `reasoning_effort` (low 1024 / medium 8192 / high 24576 thinking tokens).
- Newer Flash models exist (3.5 Flash-Lite at USD 0.30/2.50, 3.6 to 3.8 Flash at 0.75/3.75). **We stay on 2.5 Flash** because C-v0.1 and the C-v0.2 development run used it; changing the model would be a new experiment.

NOT verified (do not claim):
1. Whether the sponsor's GCP credits cover Vertex LLM calls. The rules say teams pay LLM costs. **Ask in Discord/office hours and check Billing.**
2. The retirement date of `gemini-2.5-flash`. Check Google's model versions page before relying on it through 3 Dec.
3. That the compatibility endpoint accepts our schema (`"strict": true`). If it answers 400, E-v2 drops `response_format` once and retries (a non-200 is not billed). The prompt still demands JSON. Stage 1 will show which happened (see the attempt log).
4. Token accounting for reasoning: we count reasoning tokens **in addition** to completion tokens, which may double count (conservative).
5. Reasoning default. Left at the provider default and recorded in every result. A `--reasoning-effort` option exists, but changing it changes the experiment; use it only knowingly. Truncation in D8D may have been caused by reasoning tokens eating the output cap (not established).

## 3. Money controls (what is and is not a cap)

| Control | Hard cap? | Where |
|---|---|---|
| Per-run planned worst case vs `--max-cost-usd`, checked before any request | client-side | E-v2 (Stage runs) |
| Per-request cost bound inside the client (worst case charged before each attempt, settled to tokens x price x 1.3 after) | client-side, conservative | `live.VertexClient` |
| **Persistent daily ledger** (USD 1.00/day default, 150 requests/day, 10/day and 4/hour per visitor, reservation before each call, survives restarts on GCS with atomic compare-and-swap) | **server-side, enforced before the call** | `live.Ledger` |
| Circuit breaker after 401/402/403 from the provider (10 minutes) | server-side | `live.Ledger` |
| Max 2 Cloud Run instances; max 2 concurrent live calls per instance | server-side | deploy script, `LIVE_MAX_CONCURRENT` |
| Vertex AI quota (requests per minute) lowered in the console | provider-side | manual step |
| Google Cloud billing budget alerts | **NO, alerts only** | do not rely on them |

Residual risk: the ledger is our own bound. Token prices could change, and failed calls are charged at worst case in the ledger but not by Google, so the ledger tends to over-count. A provider-side hard stop does not exist for this project except by disabling the API or billing.

## 4. D8E Stage 1 on Vertex (PBC-03, your approval already given for Stage 1 only)

Planned worst case, computed offline with the frozen planner: **USD 0.0343** (one attempt 0.0171; max 2 logical calls; margin 1.3; 4,096 output tokens). Cap used: 0.04. Typical actual: about USD 0.004 to 0.013.

Terminal, one window, from the repo root:
```bash
cd ~/Desktop/AAM-Planning-Evidence
source .venv/bin/activate
shasum -a 256 -c FROZEN_HASHES.txt
python3 -c "import sys; sys.path.insert(0,'aam_baseline'); import c2_exec_v2 as E; print('freeze problems:', E.verify_freeze())"   # expect []
python3 -I aam_baseline/test_d8e.py | tail -1 ; python3 -I aerocivic/test_live.py | tail -1 ; python3 -I aerocivic/test_d9.py | tail -1

# one-time Google Cloud setup (your project; enables the API only)
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
gcloud services enable aiplatform.googleapis.com
export VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"      # lasts about 1 hour; never written to a file

# offline plan (no token needed)
python3 aam_baseline/c2_run_vertex.py plan results/passages.jsonl results/juris.json results/annotations_run1.xlsx \
  --retrieval-from results/run_C.json --only PBC-03 --max-output-tokens 4096 --price-in-per-m 0.30 --price-out-per-m 2.50

# LIVE. Only after you have verified billing and read section 2.
python3 aam_baseline/c2_run_vertex.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx \
  results/c2/run_C2_E2V_stage1_PBC03_vertex_gemini-2.5-flash.json \
  --retrieval-from results/run_C.json --trace results/c2/trace_C2_E2V_stage1_PBC03_vertex_gemini-2.5-flash.jsonl \
  --only PBC-03 --project YOUR_PROJECT_ID --location us-central1 --model gemini-2.5-flash \
  --max-output-tokens 4096 --max-requests 3 --max-total-tokens 60000 --max-cost-usd 0.04 \
  --price-in-per-m 0.30 --price-out-per-m 2.50 --confirm-live-spend
echo "exit status: $?"
unset VERTEX_ACCESS_TOKEN
```
Exit codes (E-v2): 0 complete, 2 incomplete, 3 budget exhausted, 4 aborted. Paste the output including `exit status:`. Claude then audits against the captured PDF (citations, applicability, exceptions, modality, relevance, completion status, actual cost). **No Stage 2 until you approve.**

Provenance: the output JSON carries `evaluation_class: "new_vertex_gemini_evaluation"`, a `provider` block and a note that the **historical 2026-11-24 runs** (OpenRouter route, E-v1/D8C execution, incomplete Dev-10) are different and not directly comparable. Historical files are never modified.

Budget view (initial evaluation budget USD 0.10): Stage 1 worst case 0.034 leaves 0.066. One more question is about 0.034 worst case (cumulative 0.069). The three-question Stage 2 plan is 0.102 worst case, which does **not** fit in what remains; raise the budget or split it. All ten questions: planned worst case 0.342, typical 0.04 to 0.13.

## 5. Cloud Run deployment (dry run by default)

```bash
cd ~/Desktop/AAM-Planning-Evidence
mkdir -p deploy      # files are already there if Claude's copy step ran
PROJECT_ID=YOUR_PROJECT_ID bash deploy/cloudrun_deploy.sh              # prints the commands; runs nothing
EXECUTE=yes PROJECT_ID=YOUR_PROJECT_ID bash deploy/cloudrun_deploy.sh  # real deployment (creates billable resources)
```
It creates: Artifact Registry repo, runtime service account (roles `aiplatform.user`; `storage.objectUser` on one private bucket only), a private bucket with 8-day lifecycle for quota/cache objects, a Secret Manager salt, the Cloud Build image, and the Cloud Run service with public access, `--max-instances 2`, `LIVE_DAILY_USD=1.00`. **Authentication to Vertex uses the service account; no API key exists.** An organisation policy may forbid `allUsers`; if so, ask the organisers or use a personal project.

After deployment:
```bash
URL=$(gcloud run services describe aerocivic --region us-central1 --format='value(status.url)')
curl -s $URL/api/health ; echo; curl -s $URL/api/live ; echo
curl -s -X POST $URL/api/analyze -H 'Content-Type: application/json' -d '{"jurisdiction":"Palm Beach","preset_id":"PBC-01"}' | head -c 600
```
Kill switch: `gcloud run services update aerocivic --region us-central1 --update-env-vars AEROCIVIC_LIVE=0` (the app keeps serving labelled saved results).

Event day (judges share one network address): set the VIP code secret and give it to judges, or temporarily raise `LIVE_CLIENT_HOURLY`/`LIVE_CLIENT_DAILY`. Global caps stay.

## 6. Local live test (optional, spends money)
```bash
export VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"
AEROCIVIC_LIVE=1 VERTEX_PROJECT=YOUR_PROJECT_ID python3 aerocivic/server.py
```
Quota state is kept in `.aerocivic_state/` (git-ignored).

## 7. Known gaps
- The web page does not call `/api/analyze` yet (UI deliberately not redesigned). Until the UI step, live analysis is exercised through the API only.
- Free-text questions use the app's keyword retrieval (lower recall than the evaluated hybrid retrieval). The result says so.
- Questions typed by visitors are cached on the server (up to 8 days) and counted by salted hashes of the visitor address. Tell visitors not to type personal data (UI notice needed).
- Quote checks remain structural; semantic entailment is "not_checked"; nothing is human reviewed.

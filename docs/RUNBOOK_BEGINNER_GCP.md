# AeroCivic on Google Cloud: beginner runbook (project `aerocivic`)

Run every command from the repository root (`cd ~/Desktop/AAM-Planning-Evidence`). Do one step at a time and paste any error back. Nothing here is run by Claude.
Steps marked FREE cost nothing. Steps marked PAID make billable calls (tiny). Keep the order.

## What each Google piece is, in plain words
| Piece | What it is | Why AeroCivic needs it |
|---|---|---|
| Project `aerocivic` | A folder in Google Cloud that holds everything and receives the bill | Keeps this app separate from anything else |
| Vertex AI (Gemini 2.5 Flash) | Google's hosted AI model | The LLM the competition requires |
| Service account `aerocivic-run` | A robot identity for the running app | Lets the app call Vertex AI without any password or key file |
| Cloud Run | Runs the app at a public web address; sleeps when idle | The "hosted on GCP, publicly accessible" requirement |
| Cloud Build + Artifact Registry | Builds the app into a container and stores it | Cloud Run starts from that container |
| Cloud Storage bucket | A small file store | Keeps the daily spending counter and cached answers so the $1/day cap survives restarts |
| Secret Manager | A locked box for secrets | Holds the random salt that scrambles visitor addresses |

## Facts checked against Google documentation (27 Nov 2026) and facts NOT verified
Verified: the Free Trial gives $300 credit for 90 days; it cannot be used for the Gemini API in AI Studio or for partner (third-party) models; quota-increase requests are limited during the trial. Public Cloud Run access works with `--no-invoker-iam-check` even when an organisation policy blocks `allUsers`.
NOT verified:
1. Whether trial credit pays for Vertex AI Gemini (the trial page does not say; check the billing console after the first call).
2. (Resolved 2026-11-27) `gemini-2.5-flash` is retired (20 Oct 2026); use gemini-3.8-flash or gemini-3.5-flash-lite. The preflight model check is NOT proof a model is callable: 2.5 Flash still listed but returned 404.
3. Whether Vertex's OpenAI-compatible endpoint accepts `strict` JSON schemas (the first paid call will show it).
4. Whether the sponsor's cloud credits cover LLM calls (the rules say teams pay LLM costs, so assume you pay).
5. Prices: MODEL_PRESETS in aerocivic/live.py holds conservative regional bounds (3.8 Flash $1.65/$8.25, 3.5 Flash-Lite $0.33/$2.75 per 1M tokens), checked against Google\'s pricing page on 2026-11-27; recheck before relying on them.

## Part A. One-time setup (FREE)
1. `gcloud auth login`  (opens a browser; sign in as the account that owns the project)
2. `gcloud config set project aerocivic`  (tells gcloud which project to use)
3. `gcloud services enable aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com storage.googleapis.com secretmanager.googleapis.com`  (turns the services on; enabling is free)
4. `PROJECT_ID=aerocivic bash deploy/preflight_vertex.sh`  (read-only checks; asks Google whether the model exists; prints OK / NOTE / FAIL; spends nothing)

If the preflight says the model is not found, stop. A different model is a new experiment and needs your approval.

## Part B. Billing safety (FREE, before any paid step)
5. In the Cloud console open Billing > Budgets & alerts and create a $5 budget with alerts. Alerts are not caps; they only email you. The real caps are the app's ledger ($1/day) and the per-run limit in Part C.
6. Open Billing > Credits and note whether the $300 credit is listed; after Stage 1, check whether Vertex AI usage was charged to it.

## Part C. Stage 1 evaluation (PAID; pick ONE model; `gemini-2.5-flash` is RETIRED, it returned 404 on 2026-11-27 and cost nothing)
Facts (Google docs, 2026-11-27): 2.5 Flash retired 20 Oct 2026; replacements listed by Google: gemini-3.8-flash, gemini-3.5-flash-lite, gemini-3.1-flash-lite. Errors (4xx/5xx) are not charged. Prices below are my conservative regional bounds, not a bill.
Before either option: `cd ~/Desktop/AAM-Planning-Evidence && source .venv/bin/activate && export VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"`

### Option 1: gemini-3.5-flash-lite (fits your $0.10 budget; planned worst case $0.038, cap $0.04)
Plan (free): `python3 aam_baseline/c2_run_vertex.py plan results/passages.jsonl results/juris.json results/annotations_run1.xlsx --retrieval-from results/run_C.json --only PBC-03 --model gemini-3.5-flash-lite --max-output-tokens 4096 --price-in-per-m 0.33 --price-out-per-m 2.75`
Live (PAID):
`python3 aam_baseline/c2_run_vertex.py run results/passages.jsonl results/juris.json results/annotations_run1.xlsx results/c2/run_C2_E2V_stage1_PBC03_vertex_gemini-3.5-flash-lite.json --retrieval-from results/run_C.json --trace results/c2/trace_C2_E2V_stage1_PBC03_vertex_gemini-3.5-flash-lite.jsonl --only PBC-03 --project aerocivic --location global --model gemini-3.5-flash-lite --max-output-tokens 4096 --max-requests 3 --max-total-tokens 60000 --max-cost-usd 0.04 --price-in-per-m 0.33 --price-out-per-m 2.75 --confirm-live-spend; echo "exit status: $?"`

### Option 2: gemini-3.8-flash (stronger; needs YOUR approval of a $0.13 cap, above the $0.10 initial budget)
The runner refuses to start unless the planned worst case (two attempts) is within the cap: it is $0.130 here. Expected real cost is about $0.01 to $0.02. Only run this after you have approved a $0.13 cap.
Plan (free): same as Option 1 with `--model gemini-3.8-flash --price-in-per-m 1.65 --price-out-per-m 8.25`
Live (PAID, after approval): same as Option 1 with the file names ending `gemini-3.8-flash`, `--model gemini-3.8-flash`, `--max-cost-usd 0.13`, `--price-in-per-m 1.65 --price-out-per-m 8.25`.

After either run: `unset VERTEX_ACCESS_TOKEN`, paste the whole output to Claude. If it fails with a 400 about the response format or reasoning, paste it; do not retry repeatedly. No Stage 2 without your approval.

## Part D. Deploy to Cloud Run (PAID, small; needs your approval)
11. Dry run (prints commands, runs none): `PROJECT_ID=aerocivic bash deploy/cloudrun_deploy.sh`
12. Real run: `EXECUTE=yes PROJECT_ID=aerocivic bash deploy/cloudrun_deploy.sh`  (creates the service account, bucket and secret, builds the container and deploys; defaults: $1/day cap, 2 instances max)
13. If gcloud rejects `--no-invoker-iam-check`, run `gcloud components update`, or retry with `PUBLIC_FLAG=--allow-unauthenticated` (that one fails under Domain Restricted Sharing).
14. Smoke tests (FREE): `curl <URL>/api/health` and `curl <URL>/api/live` must show live analysis enabled and the daily budget. Then press "Run live analysis" once in the page (a few tenths of a cent).
15. Event day: set an access code or VIP code (see comments in `deploy/cloudrun_deploy.sh`) so judges on one shared network are not rate-limited.

## Kill switch and cost limits
Switch live AI off at once: `gcloud run services update aerocivic --region us-central1 --update-env-vars AEROCIVIC_LIVE=0` (the site keeps serving saved results). Worst case at the defaults: $1.00/day of model spend (an upper bound), 150 live requests/day, 10 per visitor per day.

## If something fails
- 403 or PERMISSION_DENIED: the API is not enabled or the account lacks permission; redo step 3.
- 404 on the model: retired or wrong region; stop and report.
- 429: Vertex quota; wait a minute (the app already retries once).
- The page shows "Saved result, NOT newly generated": live AI is off, paused or capped; the reason is shown on the page.

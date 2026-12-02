# Cloud recovery: read-only checks (nothing here changes or bills anything)

Context: earlier Gemini calls succeeded (see `experimental/data/vertex_endpoint_success_evidence.json`), then returned HTTP 403 PERMISSION_DENIED ("Access requires an eligible paid billing account in a supported region"). That is a **provider permission/billing error, not a planner validation failure**: the planner had already produced valid decisions (1 to 3 per run) and the deterministic tools ran. Do not create a new billing account until these checks say the existing one is the problem.

Run in Cloud Shell (replace PROJECT_ID; every command is read-only):
```
export PROJECT_ID=<your-project-id> REGION=us-central1
gcloud config set project $PROJECT_ID
# 1 billing: linked? open? which account?
gcloud billing projects describe $PROJECT_ID --format="value(billingEnabled,billingAccountName)"
gcloud billing accounts list --format="table(name,displayName,open)"
# 2 credits (education credit is applied by the billing account; look at the console Billing > Credits; no CLI needed)
# 3 APIs
gcloud services list --enabled --filter="config.name:(aiplatform OR run OR secretmanager OR storage)" --format="value(config.name)"
# 4 service account and its roles
gcloud iam service-accounts list --format="value(email)"
gcloud projects get-iam-policy $PROJECT_ID --flatten=bindings --filter="bindings.members:aerocivic-run@" --format="value(bindings.role)"
# 5 state bucket, secret, Cloud Run
gcloud storage ls | grep aerocivic-state
gcloud secrets list --format="value(name)" | grep aerocivic-salt
gcloud run services list --region $REGION --format="table(metadata.name,status.url,status.latestReadyRevisionName)"
# 6 model access (metadata only, no charge); try the configured model, then the alternative
TOK=$(gcloud auth print-access-token)
for M in gemini-3.5-flash-lite gemini-2.5-flash-lite gemini-2.5-flash; do
  printf "%s -> " $M; curl -s -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer $TOK" -H "x-goog-user-project: $PROJECT_ID" "https://aiplatform.googleapis.com/v1/publishers/google/models/$M"; done
# 7 region/org policy that could restrict billing eligibility
gcloud org-policies list --project $PROJECT_ID 2>&1 | head
```
Reading the result: `billingEnabled False` or a closed account means relink billing (console, Billing > Account management). `200` for a model means it is listed for your project; `403` means the project/billing is the limit, not the code; `404` means that model name is not available there.

**Alternative model (only if gemini-3.5-flash-lite stays restricted).** Google's Vertex locations documentation lists `gemini-2.5-flash-lite` and `gemini-2.5-flash` as supported on the global endpoint and US regions. The repository already holds traces for `gemini-2.5-flash`. It is not in `MODEL_PRESETS`, so set prices from Google's current Vertex pricing page when you approve it: `VERTEX_MODEL=gemini-2.5-flash-lite PRICE_IN_PER_M=<usd> PRICE_OUT_PER_M=<usd>`. I have not changed any model or made any call.

**After checks pass (approvals are yours):** write `experimental/APPROVAL.json` = `{"approved_by": "<name>", "stage": "S", "max_usd": 0.05, "date": "2026-12-02"}`; run `python3 experimental/scripts/live_smoke.py`; if it reports success with real model events, deploy only the lab service reusing existing infrastructure: `EXECUTE=yes LIVE=yes PROJECT_ID=$PROJECT_ID bash deploy/lab_cloudrun_deploy.sh` (skip `cloudrun_deploy.sh` if step 4 and 5 show the service account, bucket and secret already exist). Rollback: `EXECUTE=yes PROJECT_ID=$PROJECT_ID bash deploy/lab_cloudrun_deploy.sh rollback <REVISION>`. Kill switch: `gcloud run services update aerocivic-lab --region $REGION --max-instances 0` or `AEROCIVIC_LIVE=0`.

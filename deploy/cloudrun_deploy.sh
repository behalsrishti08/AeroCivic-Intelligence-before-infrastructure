#!/usr/bin/env bash
# AeroCivic -> Google Cloud Run with Vertex AI Gemini. DRY RUN BY DEFAULT: prints every command and runs none.
# Real run (after you have read it and set your project):   EXECUTE=yes PROJECT_ID=your-project bash deploy/cloudrun_deploy.sh
# Run from the repository root. Nothing here is executed by Claude. Deploying creates billable resources in YOUR project.
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID to your Google Cloud project}"
REGION="${REGION:-us-central1}"
BUCKET="${BUCKET:-${PROJECT_ID}-aerocivic-state}"
SERVICE="${SERVICE:-aerocivic}"
SA_NAME="aerocivic-run"; SA="${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com"
IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/aerocivic/${SERVICE}:$(date +%Y%m%d-%H%M%S)"
VERTEX_LOCATION="${VERTEX_LOCATION:-global}"   # Gemini 3.x models answered 404 in us-central1 and 200 on the global endpoint (tested 2026-11-27)
VERTEX_MODEL="${VERTEX_MODEL:-gemini-3.5-flash-lite}"   # gemini-2.5-flash was retired 2026-10-20; alternative: gemini-3.8-flash (untested here) (prices come from MODEL_PRESETS in aerocivic/live.py)
DAILY_USD="${DAILY_USD:-1.00}"          # hard server-side daily cap for live analysis (decision: USD 1/day)
# Public access. Default: --no-invoker-iam-check (public even when an organisation policy blocks granting "allUsers"; needs a recent gcloud).
# If your gcloud does not know that flag, use:  PUBLIC_FLAG=--allow-unauthenticated   (this fails under Domain Restricted Sharing).
PUBLIC_FLAG="${PUBLIC_FLAG:---no-invoker-iam-check}"
run() { if [ "${EXECUTE:-no}" = yes ]; then "$@"; else printf '+ %s\n' "$*"; fi; }

run gcloud config set project "$PROJECT_ID"
run gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com aiplatform.googleapis.com storage.googleapis.com secretmanager.googleapis.com
run gcloud artifacts repositories create aerocivic --repository-format=docker --location="$REGION" --quiet || true

# Runtime identity: no key files. Vertex AI access via the service account; storage access only to the one state bucket.
run gcloud iam service-accounts create "$SA_NAME" --display-name="AeroCivic runtime" || true
run gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="serviceAccount:$SA" --role=roles/aiplatform.user --condition=None
run gcloud storage buckets create "gs://$BUCKET" --location="$REGION" --uniform-bucket-level-access --public-access-prevention || true
run gcloud storage buckets update "gs://$BUCKET" --lifecycle-file=deploy/bucket_lifecycle.json
run gcloud storage buckets add-iam-policy-binding "gs://$BUCKET" --member="serviceAccount:$SA" --role=roles/storage.objectUser

# Secret Manager: the only secrets are a random salt (hashes visitor addresses) and optional codes. Vertex needs no API key.
run bash -c "head -c 24 /dev/urandom | base64 | gcloud secrets create aerocivic-salt --data-file=- || true"
run gcloud secrets add-iam-policy-binding aerocivic-salt --member="serviceAccount:$SA" --role=roles/secretmanager.secretAccessor
# Optional (event day): VIP code lifts per-visitor limits for judges sharing one network address.
#   printf '%s' 'choose-a-code' | gcloud secrets create aerocivic-vip --data-file=-   then add  AEROCIVIC_VIP_CODE=aerocivic-vip:latest  to --set-secrets below.

run gcloud builds submit --config deploy/cloudbuild.yaml --substitutions "_IMAGE=${IMAGE}" .

run gcloud run deploy "$SERVICE" --image "$IMAGE" --region "$REGION" --service-account "$SA" \
  ${PUBLIC_FLAG} --max-instances 2 --min-instances 0 --concurrency 8 --cpu 1 --memory 512Mi --timeout 180 \
  --set-env-vars "AEROCIVIC_LIVE=1,VERTEX_PROJECT=${PROJECT_ID},VERTEX_LOCATION=${VERTEX_LOCATION},VERTEX_MODEL=${VERTEX_MODEL},AEROCIVIC_STORE=gcs:${BUCKET}/state,LIVE_DAILY_USD=${DAILY_USD},LIVE_DAILY_REQUESTS=150,LIVE_CLIENT_DAILY=10,LIVE_CLIENT_HOURLY=4,AEROCIVIC_TRUST_XFF=1,AEROCIVIC_ALLOWED_HOSTS=.run.app" \
  --set-secrets "AEROCIVIC_SALT=aerocivic-salt:latest"

cat <<'EOF'

Next (manual):
  1. Open the service URL; /api/health must say live_inference true and /api/live must list the daily budget.
  2. Vertex AI quotas: in the Cloud console lower the per-minute request quota for the Gemini model in use (belt and braces; the in-app ledger is the primary cap).
  3. Kill switch:  gcloud run services update aerocivic --region REGION --update-env-vars AEROCIVIC_LIVE=0
  4. Billing budgets and alerts are NOT spending caps. The in-app ledger and the Vertex quota are.
EOF

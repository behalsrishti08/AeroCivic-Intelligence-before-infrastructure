#!/usr/bin/env bash
# AeroCivic Lab -> Cloud Run, alongside (never replacing) the production service. DRY RUN BY DEFAULT: prints every command, runs none.
# Real run:  EXECUTE=yes PROJECT_ID=your-project bash deploy/lab_cloudrun_deploy.sh      (run from the repository root; run deploy/cloudrun_deploy.sh first so the bucket and service account exist)
# Rollback:  EXECUTE=yes PROJECT_ID=... bash deploy/lab_cloudrun_deploy.sh rollback REVISION     |   Kill switch: scale to zero with  gcloud run services update aerocivic-lab --max-instances 0
set -euo pipefail
: "${PROJECT_ID:?set PROJECT_ID to your Google Cloud project}"
REGION="${REGION:-us-central1}"; BUCKET="${BUCKET:-${PROJECT_ID}-aerocivic-state}"; SERVICE="${SERVICE:-aerocivic-lab}"
SA="aerocivic-run@${PROJECT_ID}.iam.gserviceaccount.com"; IMAGE="${REGION}-docker.pkg.dev/${PROJECT_ID}/aerocivic/${SERVICE}:$(date +%Y%m%d-%H%M%S)"
PUBLIC_FLAG="${PUBLIC_FLAG:---no-invoker-iam-check}"; MIN_INSTANCES="${MIN_INSTANCES:-0}"; MAX_INSTANCES="${MAX_INSTANCES:-1}"   # ONE instance: rate limits, the stress concurrency cap and the stress cache are per process, so one instance makes them global. Raise only after moving them to shared state.
LIVE="${LIVE:-no}"; LIVE_ENV=""; LIVE_SECRETS=""
if [ "$LIVE" = yes ]; then
  VERTEX_LOCATION="${VERTEX_LOCATION:-global}"; VERTEX_MODEL="${VERTEX_MODEL:-gemini-3.5-flash-lite}"; DAILY_USD="${DAILY_USD:-1.00}"
  LIVE_ENV=",AEROCIVIC_LIVE=1,VERTEX_PROJECT=${PROJECT_ID},VERTEX_LOCATION=${VERTEX_LOCATION},VERTEX_MODEL=${VERTEX_MODEL},AEROCIVIC_STORE=gcs:${BUCKET}/state,LIVE_DAILY_USD=${DAILY_USD},LIVE_DAILY_REQUESTS=150,LIVE_CLIENT_DAILY=10,LIVE_CLIENT_HOURLY=4,AEROCIVIC_TRUST_XFF=1,AEROCIVIC_ALLOWED_HOSTS=.run.app,LAB_INTERPRET_PER_MIN=6"
  LIVE_SECRETS="--set-secrets AEROCIVIC_SALT=aerocivic-salt:latest"
fi
run() { if [ "${EXECUTE:-no}" = yes ]; then "$@"; else printf '+ %s\n' "$*"; fi; }
if [ "${1:-}" = rollback ]; then
  : "${2:?usage: rollback REVISION  (list with: gcloud run revisions list --service $SERVICE --region $REGION)}"
  run gcloud run services update-traffic "$SERVICE" --region "$REGION" --to-revisions "$2=100"; exit 0
fi
# Preconditions (the production deploy creates these; this script creates nothing billable by itself except Cloud Build and Cloud Run usage):
#   bucket gs://$BUCKET (uniform access, public access prevention), service account $SA with roles/storage.objectUser on that bucket.
# LIVE=no (default): the service carries NO Vertex/Gemini settings, so no paid model call is possible from it (offline engine, labelled as such).
# LIVE=yes: the six-workspace product runs with the SAME guarded Vertex analyzer as the production service (ledger, daily USD cap, per-visitor limits, circuit breaker, kill switch AEROCIVIC_LIVE=0).
#   Needs the production prerequisites (cloudrun_deploy.sh): roles/aiplatform.user on the runtime account, secret aerocivic-salt. Deploying creates NO model call; calls happen only when a visitor asks.
run gcloud builds submit --config deploy/cloudbuild_lab.yaml --substitutions "_IMAGE=${IMAGE}" .
# First deployment: Cloud Run cannot create a service with --no-traffic, so the first revision takes 100% of traffic immediately.
# Later deployments: canary (no traffic under a tag), check health, then shift traffic. The previous revision stays available for rollback.
CANARY_FLAGS=""; if gcloud run services describe "$SERVICE" --region "$REGION" >/dev/null 2>&1; then CANARY_FLAGS="--no-traffic --tag canary"; fi
run gcloud run deploy "$SERVICE" --image "$IMAGE" --region "$REGION" --service-account "$SA" ${PUBLIC_FLAG} ${CANARY_FLAGS} \
  --max-instances "$MAX_INSTANCES" --min-instances "$MIN_INSTANCES" --concurrency 16 --cpu 2 --memory 1Gi --timeout 120 \
  --set-env-vars "LAB_STORE=gcs:${BUCKET}/lab,LAB_PUBLIC=1,LAB_ALLOWED_HOSTS=.run.app,LAB_GEO_PER_MIN=60,LAB_STRESS_PER_MIN=30,STRESS_MAX_SECONDS=60,STRESS_CONCURRENCY=2,LAB_MAX_INV_PER_VISITOR=20,LAB_LOG=json${LIVE_ENV}" ${LIVE_SECRETS} \
  --startup-probe httpGet.path=/healthz,periodSeconds=5,failureThreshold=12 --liveness-probe httpGet.path=/healthz,periodSeconds=30
cat <<'NEXT'

Next (manual):
  1. curl https://canary---aerocivic-lab-<hash>-<region>.a.run.app/healthz   -> ok true, public true, store gcs, build.files_hash matches /healthz of your local run.
  2. Open the canary URL, run /?demo=1, save an investigation, reopen it (audit_verified true), open the same URL in a private window: it must list none.
  3. Shift traffic:  gcloud run services update-traffic aerocivic-lab --region REGION --to-latest
  4. Logs (JSON, no queries or cookies):  gcloud run services logs read aerocivic-lab --region REGION
  5. Billing budgets are alerts, not caps. The caps are max-instances 1, per-visitor limits and the absence of any model credentials.
NEXT

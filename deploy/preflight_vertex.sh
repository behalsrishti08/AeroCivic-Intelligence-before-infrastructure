#!/usr/bin/env bash
# AeroCivic preflight: FREE read-only checks before any paid step. Run from the repository root:  PROJECT_ID=aerocivic bash deploy/preflight_vertex.sh
# It changes nothing. It never prints tokens. Set PING=yes ONLY after approving one tiny paid test call (about USD 0.0001).
set -uo pipefail
: "${PROJECT_ID:=aerocivic}"; REGION="${REGION:-us-central1}"
if [ "$REGION" = global ]; then HOST="aiplatform.googleapis.com"; else HOST="${REGION}-aiplatform.googleapis.com"; fi; MODEL="${VERTEX_MODEL:-gemini-2.5-flash}"
ok() { printf 'OK    %s\n' "$*"; }; bad() { printf 'FAIL  %s\n' "$*"; FAILED=1; }; note() { printf 'NOTE  %s\n' "$*"; }
FAILED=0
command -v gcloud >/dev/null || { bad "gcloud is not installed"; exit 1; }
ACC="$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -1)"
[ -n "$ACC" ] && ok "logged in as $ACC" || bad "not logged in: run  gcloud auth login"
CUR="$(gcloud config get-value project 2>/dev/null)"; [ "$CUR" = "$PROJECT_ID" ] && ok "active project is $PROJECT_ID" || bad "active project is '$CUR': run  gcloud config set project $PROJECT_ID"
BA="$(gcloud billing projects describe "$PROJECT_ID" --format='value(billingEnabled)' 2>/dev/null)"; [ "$BA" = "True" ] && ok "billing is linked (trial credits are applied to the linked billing account)" || bad "billing not linked or not visible"
for API in aiplatform.googleapis.com run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com storage.googleapis.com secretmanager.googleapis.com; do
  gcloud services list --enabled --project "$PROJECT_ID" --filter="config.name=$API" --format='value(config.name)' 2>/dev/null | grep -q . && ok "API enabled: $API" || note "API not enabled yet: $API  (gcloud services enable $API)"
done
TOK="$(gcloud auth print-access-token 2>/dev/null)"
if [ -n "$TOK" ]; then
  CODE="$(curl -s -o /tmp/aerocivic_model.json -w '%{http_code}' -H "Authorization: Bearer $TOK" -H "x-goog-user-project: ${PROJECT_ID}" "https://${HOST}/v1/publishers/google/models/${MODEL}" )"
  case "$CODE" in 200) ok "Vertex lists model $MODEL (metadata only, no charge). Check that it is not retired: see docs/RUNBOOK_VERTEX.md";; 404) bad "model $MODEL NOT found in $REGION: it may be retired or renamed";; 403) note "model lookup forbidden (HTTP 403): enable aiplatform.googleapis.com or check permissions";; *) note "model lookup returned HTTP $CODE";; esac
  [ "$CODE" != 200 ] && note "reason from Google: $(python3 -c 'import json;print(json.load(open("/tmp/aerocivic_model.json")).get("error",{}).get("message","")[:300])' 2>/dev/null)"
  rm -f /tmp/aerocivic_model.json
else note "no access token (run gcloud auth login)"; fi
gcloud org-policies describe iam.allowedPolicyMemberDomains --project "$PROJECT_ID" --effective >/dev/null 2>&1 && note "Domain Restricted Sharing may be active: use --no-invoker-iam-check (the default in deploy/cloudrun_deploy.sh), not --allow-unauthenticated"
if [ "${PING:-no}" = yes ]; then
  R="$(curl -s -w '\n%{http_code}' -H "Authorization: Bearer $TOK" -H "x-goog-user-project: ${PROJECT_ID}" -H 'Content-Type: application/json' -d "{\"model\":\"google/${MODEL}\",\"max_tokens\":8,\"messages\":[{\"role\":\"user\",\"content\":\"Reply with the word ok.\"}]}" "https://${HOST}/v1/projects/${PROJECT_ID}/locations/${REGION}/endpoints/openapi/chat/completions")"
  printf 'PING  HTTP %s (a tiny paid call, about 20 tokens)\n' "$(printf '%s' "$R" | tail -1)"; printf 'PING  response start: %s\n' "$(printf '%s' "$R" | sed '$d' | tr -d '\n' | cut -c1-350)"
fi
[ "$FAILED" = 0 ] && echo "Preflight finished: no blocking failures (read the NOTE lines)." || echo "Preflight found blocking problems."; exit "$FAILED"

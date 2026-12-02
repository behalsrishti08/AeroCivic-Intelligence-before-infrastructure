# Production architecture review (review only: NOTHING here has been executed)

Date 2026-11-29. Production service `aerocivic`, revision `aerocivic-00002-qrl`, `AEROCIVIC_LIVE=0` (inference off). Stage F NO-GO. No deployment, IAM or billing change has been made.

## 1. Can one unified public service work?
Yes, in principle. The lab (`experimental/lab_server.py`) already shares the public `State` bundle and serves the unified Cesium app (`experimental/web/`), `/api/lab/answer`, the 573-page corpus (baked into the image) and the rights filter. It is a superset of the public app's evidence features. Two services exist today:
- `aerocivic` (public, `aerocivic/server.py`): guarded `/api/analyze`, `AEROCIVIC_LIVE=0`.
- `aerocivic-lab` (`deploy/lab.Dockerfile`, `deploy/lab_cloudrun_deploy.sh`): no model env, no model IAM role, so no model call is possible.
Recommendation: for the judge URL deploy the LAB image as the single public service only when (a) inference is approved and (b) the checklist in section 3 passes. Until then keep both as they are. Two URLs are acceptable for submission; one is cleaner.

## 2. Audit: every code path that can call a model (grep of `*.py`, excluding tests)
| Path | Gate | Reachable from a public HTTP route? |
|---|---|---|
| `aerocivic/server.py` -> `Analyzer.analyze` | `AEROCIVIC_LIVE=1`, ledger, caps, breaker | yes, guarded |
| `lab_server.py:70-74` -> `Analyzer.guarded_text` | only built when `AEROCIVIC_LIVE=="1"`; otherwise synth=None (no call) | yes, guarded; same ledger code |
| `lab/planner.py LLMPlanner` | takes an injected `llm`; no network itself | no route builds one |
| `lab/vertex.py`, `lab/evalgate.py` | Stage approval file (`APPROVAL.json`, written only by the owner) | scripts only |
| `scripts/live_smoke.py`, `live_one_flow_s2.py`, `aam_baseline/c2_run_vertex.py` | approval file / CLI | scripts only |
| `aam_baseline/system_c_llm.py` (OpenRouter) | CLI baseline script | not imported by either server |
Finding: no alternate endpoint bypasses the spend controls. Residual risks: (1) the kill switch is per service (`AEROCIVIC_LIVE=0` on each, or `--max-instances 0`); (2) `AEROCIVIC_LIVE` is read from the lab environment at first use, so a lab revision with the variable set AND model env present would call the model, which is the intended path only after approval.

## 3. Checklist before enabling inference on the lab/unified service
1. Env on the service: `AEROCIVIC_LIVE=1, VERTEX_PROJECT, VERTEX_LOCATION=global, VERTEX_MODEL=gemini-3.5-flash-lite, AEROCIVIC_STORE=gcs:<bucket>/state` (SAME prefix as the public service so the daily USD cap, request cap and circuit breaker are shared, not doubled), `LIVE_DAILY_USD`, `LIVE_DAILY_REQUESTS`, `LIVE_CLIENT_DAILY`, `LIVE_CLIENT_HOURLY`, `AEROCIVIC_TRUST_XFF=1` only behind Cloud Run, secret `AEROCIVIC_SALT`.
2. Runtime service account: `roles/aiplatform.user` (needed for chat-completions prediction) and `roles/storage.objectUser` on the one bucket only. Least-privilege note: `aiplatform.user` is a broad predefined role; a custom role with only `aiplatform.endpoints.predict` is tighter but untested here. Do not grant anything else.
3. Use a separate runtime service account for any service that has the model role, so the no-model lab keeps no model permission.
4. Verify after deploy: `/healthz` shows the build files hash; one request with `AEROCIVIC_LIVE=0` returns "no model synthesis"; ledger objects appear under `state/`.
5. Billing budgets are alerts, not caps. The caps are the ledger, per-visitor limits and `--max-instances`.
Unverified from here: model credentials on Cloud Run, the live ledger in GCS, concurrent reservation under real load.

## 4. Commands for REVIEW (not executed). Replace PROJECT_ID and REGION.
Dry run (prints commands only):
    PROJECT_ID=PROJECT_ID bash deploy/lab_cloudrun_deploy.sh
Deploy the lab canary with no traffic (existing script; adds no model env):
    EXECUTE=yes PROJECT_ID=PROJECT_ID bash deploy/lab_cloudrun_deploy.sh
Health check of the canary, then shift traffic only after manual checks:
    curl https://canary---aerocivic-lab-HASH-REGION.a.run.app/healthz
    gcloud run services update-traffic aerocivic-lab --region REGION --to-latest
Rollback (previous revision stays available):
    gcloud run revisions list --service aerocivic-lab --region REGION
    gcloud run services update-traffic aerocivic-lab --region REGION --to-revisions PREVIOUS_REVISION=100
Kill switch / emergency stop:
    gcloud run services update aerocivic-lab --region REGION --update-env-vars AEROCIVIC_LIVE=0
    gcloud run services update aerocivic-lab --region REGION --max-instances 0
Enabling inference on the lab is NOT covered by the existing script (it deliberately sets no model env). It needs an edited script and your explicit approval after Stage S and S2 pass; I will not run or write that step until approved.

## 5. Packaging facts
- Corpus: `experimental/corpus/` is gitignored but copied into the image by `deploy/lab.Dockerfile`; `.dockerignore` keeps `_to_delete/`, `.venv`, tests data out. Check the image size before deploying.
- Public exposure is clipped by `lab/rights.json` (400-character excerpts, 250 for NASA) until publisher reuse terms are confirmed; see `docs/DOCUMENT_RIGHTS_MATRIX.md` (all 5 ingested documents currently "not reviewed").

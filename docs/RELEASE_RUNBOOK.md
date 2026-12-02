# Release runbook and approval checkpoint (compiled 2026-11-29)

Nothing in this file has been run. Every paid or deploying step is yours to approve and run. Claude never creates `APPROVAL.json` or `REUSE_REVIEWED.json`, never handles tokens, and makes no deployment, billing, IAM or quota change.

## 0. Automated gate (free, offline, changes nothing)
```
python3 experimental/scripts/release_check.py
```
Exit 0 means the automated checks pass: rights records and caps, container contents, deploy script settings, public-mode safeguards, repository hygiene. It prints OWNER ACTION lines for decisions only you can make. It does not replace section 6.

## 1. What is protected, and how
| Concern | Safeguard | Evidence |
|---|---|---|
| Saved projects between public visitors | Public mode (`LAB_PUBLIC=1`, set by Dockerfile and deploy script) gives each visitor a random HttpOnly, SameSite=Strict cookie; only its hash is the storage namespace. Another visitor lists nothing and cannot open an id. Per-visitor cap 20. The welcome list also hides test-looking names, which is cosmetic only and not the safeguard. | `tests/test_cloud.py::test_visitors_are_isolated_and_capped` |
| Local saves entering the image | `.dockerignore` excludes `experimental/investigations`, caches, keys, env files | `release_check.py` |
| Source documents | Public responses carry at most a 400-character excerpt (250 for NASA) plus the official link, enforced by an egress filter | `tests/test_rights.py`, `docs/DOCUMENT_RIGHTS_MATRIX.md` |
| Model spend | The lab image has no Vertex or Gemini settings and its service account has no model role; `AEROCIVIC_LIVE` is not set | `release_check.py`, `docs/PRODUCTION_ARCHITECTURE_REVIEW.md` |

## 2. Production concurrency decision
Rate limits, the stress concurrency cap (2) and the stress result cache are held per process. With several Cloud Run instances each would apply its own copy, so the worst case multiplies. Decision for the judging window: **one instance** (`MAX_INSTANCES=1`, the new script default), 2 CPUs, concurrency 16.
- Stress simulation: at most 2 at once and 15 s each; further requests receive 429 "try again"; identical requests share one computation; 6 runs per client per minute (`LAB_STRESS_PER_MIN`).
- Map and publisher requests: 60 per client per minute (`LAB_GEO_PER_MIN`).
- The client is the last `X-Forwarded-For` entry, the one Google's front end appended. A forged header cannot dodge the limit (tested).
- Trade-off you are accepting: one instance is a single point of failure and a cold start (about a few seconds) after idle. `MIN_INSTANCES=1` removes the cold start at a small continuous cost. A later move to several instances needs the limits in shared state first.
- Judges behind one shared network address share one client limit. If a judging room hits 429s, raise `LAB_STRESS_PER_MIN` with `gcloud run services update`.

## 2b. Evidence labels and restart check
- Local-code pages are shown as supporting (reviewed link in `lab/evidence_links.json`), contextual (several issue terms; a person must read it) or keyword-only (not evidence, listed separately). Identified-but-unread official sources and missing evidence are separate lists.
- After pulling new code, restart the server (`bash experimental/scripts/restart_lab.command`) and reload. `/api/lab/status` reports `api.code_changed_since_start`; the page shows a banner when the running process is older than the page.
- Clipping to a 400-character excerpt limits exposure; it does not establish reuse rights. The container holds full page text privately for search; no route serves it (tested). Whether to bake unverified text into the public image is an owner decision (section 6, item 1).

## 3. Deploy (YOUR approval and YOUR run; billable: Cloud Build and Cloud Run only)
Preconditions: production deploy script has already created the bucket and service account (`deploy/cloudrun_deploy.sh`). Dry run first (prints, runs nothing):
```
PROJECT_ID=<your-project> bash deploy/lab_cloudrun_deploy.sh
```
Real run, only after you approve:
```
EXECUTE=yes PROJECT_ID=<your-project> bash deploy/lab_cloudrun_deploy.sh
```
It builds the image, deploys with `--no-traffic --tag canary`, and stops. Then:
1. `curl https://canary---<service-url>/healthz` must show `ok true`, `public true`, store `gcs`.
2. Open the canary URL, run a question, save a project, reopen it, then open the URL in a private window: it must list none.
3. `gcloud run services update-traffic aerocivic-lab --region <region> --to-latest`.

## 4. Rollback and kill switches
```
gcloud run revisions list --service aerocivic-lab --region <region>
EXECUTE=yes PROJECT_ID=<your-project> bash deploy/lab_cloudrun_deploy.sh rollback <previous-revision>
gcloud run services update aerocivic-lab --region <region> --max-instances 0
```
Third line is the kill switch (service stops answering). Production inference stays off (`AEROCIVIC_LIVE=0`, revision `aerocivic-00002-qrl`) and is not touched here. Stress alone can be switched off with `AEROCIVIC_STRESS=0`.

## 5. Stage S and S2 live validation (paid; separate approvals)
Prepared and verified offline only. Stage S previously ran once (`experimental/data/live_smoke_result.stage_s_2026-11-29.json`). **S2 has never run.** Offline S2 dry run (free) prints: about 4,999 input tokens, 1 call, worst case $0.0064 per attempt, $0.0129 with one transient retry, combined with Stage S worst case $0.0417 against the $0.05 ceiling. Steps, all yours:
1. `python3 experimental/scripts/live_one_flow_s2.py` (dry run; confirm the numbers).
2. Write `experimental/APPROVAL.json` yourself with `"stage": "S2"` and `max_usd` of at most 0.02.
3. Export `VERTEX_PROJECT` and a short-lived `VERTEX_ACCESS_TOKEN` in your own terminal (never in chat or a file).
4. `python3 experimental/scripts/live_one_flow_s2.py --run`, then send me the result file for checking, then delete `APPROVAL.json` and unset the token.
Stage F stays NO-GO. Enabling inference on the public lab is not covered by any script and needs a new approved change.

## 6. Owner decisions that block an unrestricted public release
1. Rights: confirm terms per document (matrix section "Owner actions"); supply the NASA source URL and Lakeland file origin. Until then excerpts stay capped.
2. FAA-7460 reuse review (`REUSE_REVIEWED.json` is yours to write).
3. Public repository: Apache license file, gitleaks scan of history, README (see `docs/PUBLIC_REPO_CHECKLIST.md`).
4. Add a "do not enter personal information" line wherever visitors can type.
5. Approve or decline: single-instance deploy; S2 run.

## 7. Approval checkpoint
Stop here. Nothing past section 0 runs without your explicit approval.

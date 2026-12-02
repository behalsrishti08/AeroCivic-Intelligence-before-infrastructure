# One-flow runbook: verify, then (only with your approval) run Stage S and S2

Nothing here deploys, changes billing or enables public inference. Stage F stays NO-GO. Commands are zsh-safe (no inline comments). Run from the repository root.

## 1. Targeted Mac verification (free, offline)

```
.venv/bin/python -X dev -W error::ResourceWarning -m unittest experimental.tests.test_geo experimental.tests.test_one_flow experimental.tests.test_ask_ui experimental.tests.test_s2_gate experimental.tests.test_judge_acceptance experimental.tests.test_rights experimental.tests.test_semantic_adversarial experimental.tests.test_workbench_ui
```

```
.venv/bin/python experimental/scripts/corpus_audit.py --page=pbc_article4,135,captured/pbc_article4/Article4.pdf
```

Expect: `problems: []`, `lab_pages: 573`, `public_pages: 207`, `frozen_ok: 6/6`, `stored_equals_original_text: true`. Then the complete suite:

```
bash experimental/scripts/run_all_tests.sh
```

Expect the last two lines `frozen baseline hashes OK: 6 of 6` and `ALL OFFLINE SUITES PASSED`. The FAA-7460 line must still read `SKIPPED ... reuse terms not reviewed`.

## 2. Page 135 against the original document

Source: `captured/pbc_article4/Article4.pdf` (Palm Beach County ULDC Article 4, Supplement No. 32, printed 10/25, sha256 3fc0558093bac76116300bdb84c07757b0404c5d77a118f5dc360b72feb2b951). PDF page 135 is also the printed page 135. Read it yourself:

```
pdftotext -f 135 -l 135 -layout captured/pbc_article4/Article4.pdf -
```

Section "B. General Transportation Standards for Aviation-Related Uses", item 1 "Setbacks": (a) structures and navigation aids not within 50 feet of any property line; (b) a 100-foot setback between the edge of the landing area, as defined by FDOT, and the property line. Item 4 sends FAA/FDOT approval questions to F.S. 125.022(4), the unresolved cross-reference the app reports. The stored page text equals the original page text exactly after whitespace normalisation (3434 characters each).

## 3. Stage S (planner, SunTrax, at most 4 calls)

Dry run, calls nothing:

```
.venv/bin/python experimental/scripts/live_smoke.py
```

Approval (you write it; Claude never does):

```
cat > experimental/APPROVAL.json <<'EOF'
{"approved_by": "YOUR NAME", "stage": "S", "max_usd": 0.05, "date": "2026-11-29"}
EOF
```

Run (the token stays in your shell, never in a file):

```
export VERTEX_PROJECT=aerocivic
export VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"
.venv/bin/python experimental/scripts/live_smoke.py --run
```

Expected honest outcome: status `evidence_gap` for Polk County (no local code captured), tools run, no invented citations. A new `live_smoke_result.<timestamp>.json` is written; earlier results are never overwritten.

## 3b. Stage S2 (one synthesis call, Palm Beach, evidence-rich)

Dry run, calls nothing, prints exact worst cases:

```
.venv/bin/python experimental/scripts/live_one_flow_s2.py
```

Last dry run (sandbox): Stage S worst case 0.02887 USD, S2 worst case 0.01291 USD (both counting one transient retry per call), combined 0.04178 USD against the 0.05 USD ceiling. S2 is exactly 1 request, max 1200 output tokens, isolated temporary quota store, never the production store. Prices assumed: 0.33 and 2.75 USD per million tokens with a 1.3 margin (the app's regional presets, verified 2026-11-27; check again).

Approval for S2 (overwrites the Stage S file; do this after Stage S has finished):

```
cat > experimental/APPROVAL.json <<'EOF'
{"approved_by": "YOUR NAME", "stage": "S2", "max_usd": 0.02, "date": "2026-11-29"}
EOF
```

Run:

```
export VERTEX_PROJECT=aerocivic
export VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"
.venv/bin/python experimental/scripts/live_one_flow_s2.py --run
```

Acceptance: `synthesis_status` is `live_generated`; at least one valid point with a page citation whose quote is found on the page; dropped points are reported, not hidden; `ledger.requests` is 1; cost upper bound well under 0.02 USD. If it prints `unavailable`, read `synthesis_reason`: the deterministic answer is still produced and nothing is charged for a 401/402/403/429.

## 4. SunTrax honesty and Palm Beach evidence (offline, already tested)

`test_judge_acceptance` and `test_one_flow` assert: SunTrax returns `evidence_gap`, names `no_documents_captured`, still runs facility, obstacle and energy tools; Palm Beach retrieves `pbc_article4` p.135 and the prompt carries the real page text.

## 5. Not done, needs your decision before any unified deployment

1. Reuse review. All five ingested lab documents are `not reviewed`. `/api/lab/page` shows up to 4000 characters of a page to anyone with the URL. See `experimental/docs/REUSE_REVIEW_TABLE.md`.
2. The lab image has no model settings and its service account has storage access only. Enabling synthesis later needs: `AEROCIVIC_LIVE=1`, `VERTEX_PROJECT`, `AEROCIVIC_STORE=gcs:BUCKET/PREFIX` (same prefix as production to share the budget and breaker), and the Vertex user role for the runtime account. None of this has been done.
3. Deploy dry run only: `PROJECT_ID=aerocivic bash deploy/lab_cloudrun_deploy.sh` prints commands and runs none.

## Release-validation addenda (2026-11-29)
Innovation lab (separate, optional): `.venv/bin/python -m unittest discover -s innovation_lab -p "test_unified_experiment.py"`
Browser acceptance (needs Node + Playwright + Chromium; run against a local lab server): `node experimental/scripts/browser_acceptance.js` (edit BASE inside it). Results so far: docs/BROWSER_ACCEPTANCE.md.
Before any live run: confirm `experimental/APPROVAL.json` says what you intend (it currently exists with approved_by "YOUR NAME", stage S2). After runs: `rm experimental/APPROVAL.json; unset VERTEX_ACCESS_TOKEN; rm -rf _to_delete/repo_run.tgz`.

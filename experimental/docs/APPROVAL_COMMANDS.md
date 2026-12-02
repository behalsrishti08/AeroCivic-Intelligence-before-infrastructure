# Commands that need your approval (nothing here has been run)

All of these are no-ops until you create the gate files yourself. Claude never writes `APPROVAL.json`, `REUSE_REVIEWED.json`, credentials or tokens.

## 1. See status (free, safe)
```
bash experimental/scripts/when_approved.sh
```

## 2. Official document ingestion (free public downloads)
1. Read each publisher's reuse terms, then write `experimental/data/official/REUSE_REVIEWED.json` as a JSON list of source ids you cleared (ids: faa-eb105a faa-ac-150-5390-4 faa-7460 fl-332-15 fl-330-30 fdot-aam fdot-site-approval).
2. `bash experimental/scripts/when_approved.sh --ingest`
Not yet registered, so not ingestable: FDOT Business Plan (Nov 2025), NASA 450+ considerations (reuse not reviewed), NREL vertiport electrical study.

## 3. Live Vertex AI verification, Stage S (paid; at most 4 calls, at most $0.05, enforced by the guard)
Prerequisites you provide: `experimental/APPROVAL.json`, `export VERTEX_PROJECT=<project>`, `export VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token)`.
```
bash experimental/scripts/when_approved.sh --stage-s
```
What it checks: the model chooses the next tool through the existing LangGraph loop, calls are traced, quotes verified. The tool list now also contains four deterministic tools (`energy_estimate`, `comparable_projects`, `planning_questions`, `regulatory_status`), so the lab planner prompt changed. Lab planner prompt hash now: is printed by `python3 -c "from experimental.lab import planner as P; print(P.prompt_hash())"` (run it; do not rely on an older recorded hash). The frozen C-v0.2 prompt (88607d9a79a4) is untouched.

## 4. Four-arm evaluation (Gemini alone, conventional RAG, agentic RAG, full AeroCivic): separate approval
Design and cost pack: `experimental/docs/PAID_EVAL_APPROVAL_PACK.md` and `EVAL_DESIGN_V2.md`. Not run. No performance claim is made until it is.

## 5. Probe public GIS sources from your machine (free; network allowed there)
```
.venv/bin/python experimental/scripts/probe_sources.py
```
Writes `experimental/results/probe_sources.json` (FDOT AADT, Orange County, Lakeland layers, DOF file validity).

## 6. Restart the lab server to pick up new code
Stop the running process and start it as before (with `--geo-live`). Needed for `/api/lab/energy`, the new components, the corrected Lakeland "documents captured" wording and cloud-mode code.

## 7. Preview the live Gemini run without calling anything (free, safe)
```
python3 experimental/scripts/gemini_dry_run.py --price-in <YOUR $/M in> --price-out <YOUR $/M out>
```
Prints the exact planner and synthesis prompts' size, hash and worst-case cost for the signature scenario (4 pads, 8 chargers). Synthesis points may cite page quotes, source ids or deterministic tool values; a tool value that is not in the tool's real output is dropped.

## 8. Evidence acquisition in one command, and the four-condition evaluation
```
python3 experimental/scripts/ingest_all.py          # dry run: shows what is fetchable, blocked, missing
# 1) read each publisher's terms; write experimental/data/official/REUSE_REVIEWED.json (a JSON list of ids) yourself
# 2) save manual files with their expected names into experimental/inbox/ (see docs/ACQUISITION_MANIFEST.md)
python3 experimental/scripts/ingest_all.py --go     # fetch + ingest; report in experimental/results/ingest_report.json
python3 experimental/scripts/eval_v3_run.py --price-in X --price-out Y   # free preview of the 4-condition evaluation
```
Real evaluation run (stage F) needs your `APPROVAL.json` and Vertex env; see docs/EVAL_DESIGN_V3.md.

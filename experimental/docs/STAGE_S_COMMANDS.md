# Stage S: exact commands (updated 2026-11-28: the live question is now the SunTrax planning + FAA-obstacle question, so the live model can choose `planning_considerations` and `obstacles_near`; same ceilings: at most 4 model calls, at most $0.05)

Free verification, split by purpose (bounded timeouts, no prompts, full log in `experimental/results/aerocivic_mac_verify_<mode>.log`, non-zero exit on any failure, PING=no, model defaults to gemini-3.5-flash-lite): `bash experimental/scripts/mac_verify.sh offline` (no network), `... cloud` (read-only gcloud/Vertex metadata), `... all`. Run the app in a second terminal tab.

# (original text follows)
# Stage S: exact commands (nothing here has been run; paid, at most 4 model calls, at most $0.05)
Existing configuration in the repo: project default `aerocivic` (deploy/preflight_vertex.sh; confirm it is YOUR project), location `global`, model `gemini-3.5-flash-lite` (aerocivic/live.py; price presets are built in and checked 2026-11-27, re-check before relying on them). LangGraph is not reinstalled.

Run from the repository root on your Mac.

1. Free checks (change nothing):
```
gcloud config get-value project                      # must print your project id; use it below
PROJECT_ID=<your-project> REGION=global bash deploy/preflight_vertex.sh
.venv/bin/python experimental/scripts/langgraph_check.py     # reports the engine in use; installs nothing
.venv/bin/python -m unittest experimental.tests.test_agent_obstacles   # LangGraph selects/executes obstacles_near, scripted model, free
```
2. Write the approval file yourself (I never create it):
```
cat > experimental/APPROVAL.json <<'EOF'
{"approved_by": "<your name>", "stage": "S", "max_usd": 0.05, "date": "2026-11-28"}
EOF
```
3. Environment (token is short-lived; do not paste it into chat or a file):
```
export VERTEX_PROJECT=<your-project>
export VERTEX_LOCATION=global
export VERTEX_MODEL=gemini-3.5-flash-lite
export VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"
```
4. Dry run (free; prints plan, ceilings, engine, whether approval is present):
```
.venv/bin/python experimental/scripts/live_smoke.py
```
5. The paid run (one planner investigation, at most 4 calls; the guard stops at $0.05):
```
.venv/bin/python experimental/scripts/live_smoke.py --run
```
Output: `experimental/data/live_smoke_result.json` (real tool trace, tokens, latency, settled cost). Send me that file; I will check the trace, the quote verification and the cost against the ceilings. It is not an evaluation result.
6. Afterwards: `rm experimental/APPROVAL.json` (or edit the stage) so no later stage runs by accident, and `unset VERTEX_ACCESS_TOKEN`.
Stage F (the 13-question evaluation) needs a new approval file with `"stage": "F"` and is not part of this step; `eval_v3_run.py` dry run is free.

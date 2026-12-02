#!/usr/bin/env bash
# Free verification for YOUR Mac, run from the repo root. Changes nothing, spends nothing, never writes APPROVAL.json, never passes --run, never pings Vertex (PING=no).
#   bash experimental/scripts/mac_verify.sh offline   # no network, no gcloud: LangGraph, tool execution, full offline suite, Stage S dry run   (default)
#   bash experimental/scripts/mac_verify.sh cloud     # read-only gcloud/Vertex metadata checks only (needs gcloud login)
#   bash experimental/scripts/mac_verify.sh all       # both
# Every step has a time limit, runs without prompts and without stdin, prints live, and is logged in full to experimental/results/aerocivic_mac_verify_<mode>.log.
# Exit code is non-zero if any step fails or times out. Start the app separately in another terminal tab:  .venv/bin/python experimental/lab_server.py
set -u -o pipefail
cd "$(dirname "$0")/../.."
MODE="${1:-offline}"; case "$MODE" in offline|cloud|all) ;; *) echo "usage: $0 [offline|cloud|all]"; exit 2;; esac
PY="${PY:-.venv/bin/python}"; "$PY" -c pass >/dev/null 2>&1 || { echo "cannot run $PY (project venv)"; exit 2; }
mkdir -p experimental/results; LOG="experimental/results/aerocivic_mac_verify_${MODE}.log"; : > "$LOG"
export CLOUDSDK_CORE_DISABLE_PROMPTS=1 PING=no PROJECT_ID="${PROJECT_ID:-aerocivic}" REGION="${REGION:-global}" VERTEX_MODEL="${VERTEX_MODEL:-gemini-3.5-flash-lite}" PYTHONDONTWRITEBYTECODE=1 PY
RESULTS=(); FAILS=0
say() { printf '%s\n' "$*" | tee -a "$LOG"; }
# step NAME SECONDS command...   (stdin closed; killed after SECONDS; macOS has no `timeout`, so perl alarm is used)
step() { local name="$1" secs="$2"; shift 2; say ""; say "== $name  (limit ${secs}s) =="; local t0=$SECONDS
  perl -e 'alarm shift; exec @ARGV or die "exec failed: $!"' "$secs" "$@" </dev/null 2>&1 | tee -a "$LOG"; local rc=${PIPESTATUS[0]}
  if [ "$rc" -eq 142 ] || [ "$rc" -eq 14 ]; then RESULTS+=("TIMEOUT  $name"); FAILS=$((FAILS+1)); say "-- TIMEOUT after ${secs}s"
  elif [ "$rc" -ne 0 ]; then RESULTS+=("FAIL($rc)  $name"); FAILS=$((FAILS+1)); say "-- FAILED with exit $rc"
  else RESULTS+=("ok       $name  ($((SECONDS-t0))s)"); fi; }
say "AeroCivic Mac verification  mode=$MODE  $(date)  model=$VERTEX_MODEL project=$PROJECT_ID region=$REGION PING=$PING"
if [ "$MODE" = offline ] || [ "$MODE" = all ]; then
  step "O1 engine and trace equivalence with the stored shim reference" 120 "$PY" experimental/scripts/langgraph_check.py
  step "O2 LangGraph executes obstacles_near (scripted model)" 120 "$PY" -m unittest experimental.tests.test_agent_obstacles
  O3CODE='import sys; sys.path[:0]=['\''.'\'','\''aam_baseline'\'','\''aerocivic'\'','\''experimental'\'']
import importlib.util, lab_server as L
from lab import agent as A, planner as P, engine as E
spec=importlib.util.spec_from_file_location("sm","experimental/scripts/live_smoke.py"); sm=importlib.util.module_from_spec(spec); spec.loader.exec_module(sm)
r=A.Investigator(L.Lab().ctx,P.HeuristicPlanner(),max_steps=5,run_id="mac-verify").run(sm.Q,sm.JUR,sm.CTX)
tools=[t["tool"] for t in r["tool_findings"]]; print("engine:",E.info()); print("tools:",tools); print("status:",r["status"],"| document pages retrieved:",len(r["evidence_pages"]),"(evidence_gap = no captured-document pages; the deterministic tool findings above are still present)")
assert E.ENGINE=="langgraph", "real LangGraph not in use"; assert {"obstacles_near","planning_considerations","development_findings"} <= set(tools), tools'
  step "O3 SunTrax question: expected tools ran, status stated" 120 "$PY" -c "$O3CODE"
  step "O4 full offline suite (venv python)" 400 bash experimental/scripts/run_all_tests.sh
  step "O5 Stage S dry run (calls nothing)" 120 "$PY" experimental/scripts/live_smoke.py
fi
if [ "$MODE" = cloud ] || [ "$MODE" = all ]; then
  step "C1 gcloud project (read-only)" 60 gcloud projects describe "$PROJECT_ID" --format="value(projectId,lifecycleState)"
  step "C2 Vertex preflight, metadata only, PING=no, model $VERTEX_MODEL" 180 bash deploy/preflight_vertex.sh
fi
say ""; say "== SUMMARY =="; for r in "${RESULTS[@]}"; do say "$r"; done
[ "$FAILS" -eq 0 ] && say "ALL STEPS PASSED ($MODE)" || say "$FAILS STEP(S) FAILED OR TIMED OUT ($MODE). Full log: $LOG"
[ -f experimental/APPROVAL.json ] && say "NOTE: experimental/APPROVAL.json exists (written by you); this script never creates or uses it."
exit $((FAILS>0))

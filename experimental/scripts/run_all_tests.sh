#!/usr/bin/env bash
# Offline regression for lab + production. No network, no model, no spend.
# Uses the project venv when present (it has openpyxl and langgraph); override with PY=... Exits non-zero if any suite fails.
set -u; cd "$(dirname "$0")/../.."; fail=0
PY="${PY:-}"; [ -z "$PY" ] && { if [ -x .venv/bin/python ] && .venv/bin/python -c pass >/dev/null 2>&1; then PY=.venv/bin/python; else PY=python3; fi; }
echo "python: $PY ($($PY --version 2>&1))"
$PY experimental/scripts/build_all.py >/dev/null || fail=1
for m in test_live_integration test_planner_limits test_afford test_suntrax test_judge_demo test_data_layer test_agent test_whatif test_models test_lab_server test_workbench_ui test_frontier test_offline_eval test_workstreams test_perf test_stakeholders test_ingest_all test_eval_v3 test_evidence_foundation test_dof_parser test_agent_obstacles test_synthesis test_coordination test_vertex_adapter test_ingest test_geo test_decision_impact test_diffbench test_intel test_store test_cloud test_energy test_kb test_planning test_stage_s_diagnostics test_one_flow test_ask_ui test_s2_gate test_judge_acceptance test_rights test_semantic_adversarial test_evo test_stress_endpoint test_one_flow_stress test_api_contract test_evidence_relevance test_planner_routes test_langgraph_reference test_playback test_obstacles_api test_adapt test_live_states test_decision_pkg test_decision_bridge test_decision_core test_decision_ui test_at_fixtures test_stitch_shell test_repair_p1 test_protocol_v2; do out=$($PY -m unittest experimental.tests.$m 2>&1); rc=$?; echo "$out" | tail -3 | tr '\n' ' '; echo " <- $m"; [ $rc -ne 0 ] && { fail=1; echo "----- full output of failed suite $m (last 60 lines) -----"; echo "$out" | tail -60; echo "-----"; }; done
node experimental/tests/test_wb_core.js | tail -1
node experimental/tests/test_studio.js | tail -1
for t in aerocivic/test_live.py aerocivic/test_live_provider_errors.py aerocivic/test_live_ui.py aerocivic/test_d9.py; do out=$($PY $t 2>&1); rc=$?; echo "$out" | tail -1; [ $rc -ne 0 ] && fail=1; echo "$out" | grep -q "^FAIL" && fail=1; done
n=$(shasum -a 256 -c FROZEN_HASHES.txt | grep -c ': OK'); echo "frozen baseline hashes OK: $n of 6"; [ "$n" != 6 ] && fail=1
[ $fail -eq 0 ] && echo "ALL OFFLINE SUITES PASSED" || echo "OFFLINE SUITE HAS FAILURES"
exit $fail

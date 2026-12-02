# AeroCivic execution checkpoint (resume here)
**2026-12-01 repair batch (see docs/BUG_REGISTER.md):** B1-B12 fixed, B13 open (owner decision: held-out finish-limit construction).
- Coordinate is now a real destination.
- Ask computes baseline versus proposed for "install N chargers/pads" (energy plus a paired simulation).
- An uncovered jurisdiction is a coverage gap, not rejected args, and is never retried.
- Airspace is reported surface-first (Class A is never the site's class).
- Closed-form bottleneck and alternatives; grouped failure rows; replay charts with axes.
- Concise findings; welcome and mobile layout fixes.
- Release readiness: NOT declared (B13 open; mobile header residual; fonts missing; owner blockers below).
Updated 2026-11-30 (batch 2). HEAD after this batch: see `git log -1`. Spec: `~/Desktop/AeroCivic_R9_8/REQUIREMENTS.md` (FTR01-28, SYS01-14, AT fixtures, DEMO-01-28).
Budget: owner balance $9.70 at start of R9.8 work; batch 1 target ~$2; actual cost not visible to Claude (unknown).

## Done (committed, tested)
- Batch A (c2bd241): policy comparison, shortest_remaining/hybrid, mixed fleet, joint candidates, 6-code sufficiency.
- Checkpoint A (5dbbd39): Apache-2.0 LICENSE; vendored decision package (lab/decision, hash-checked, 70 original tests); decision_bridge gates; provenance.INPUT_CLASS; reviewed_rules.json (EMPTY by design).
- Checkpoint B (a2910f1): MVI (strict + operational), operations vs equipment, cost reversal (+tie), journey reversal (keyword roles), robustness (training only), whatif_ops, fragility, claim-level passport. api-6.
- R9.8 batch 1 (this commit): `web/decision_ui.js` -> Improve "Decision intelligence" card (MVI, reversal, fragility, robustness grid) and Investigate "Try a change" what-if panel. Browser-verified (S1 scenario: 3 pads, 4 chargers, 80 kWh, 500 kW, storage 1000 kW/1500 kWh, grid 1.5 MW, arrivals 6 min): MVI "4 landing pads" 20/20 held-out, 32 hyp. units; fragility 3/6; what-if pads 4 -> 90/90 vs 45/90 paired; pads 9 refused with server reason; scenario untouched; no page errors.

- R9.8 batch 2: formulas + 25 AT fixture tests; mobility comparison (backend, endpoint, Explore UI); token alignment of new components; reproducible 3->4 pad demonstration recorded (debug log 56); screenshots in docs/evidence/.

- Batch 2.5: Stitch shell (sidebar/header/companion) + Decision Insights page (Understand) with real data; STITCH_IMPLEMENTATION_MATRIX.md; side-by-side evidence. Fonts: owner must add Newsreader + Plus Jakarta Sans woff2 (web/fonts/README.md).

## Next visual batches (from the matrix)
1. Simulation & Companion layout for Investigate (timeline, metric tiles, companion column; reuse invest_ui/playback/what-if). 2. Vertiport Design layout for Design (capacity/microgrid/protection tiles from real energy + stress; pad orchestration from policy comparison; pad drawer = replay per pad). 3. Header cleanup (journey strip -> companion/next action in sidebar), Welcome re-layout. Then R9.8 engineering: SunTrax planner, Mission Control, lenses, Round 9.

## R9.8 requirement status (W working, P partial, M missing, B blocked)
FTR 01 P (geo layers, no Census) | 02 W (Explore mobility panel) | 03 M (package reuse() not exposed) | 04 B (no reviewed criterion) | 05 W (DOF obstacles layer) | 06 W (formulas + AT01-05) | 07 W | 08 W (sim conservation) | 09 P (flood/wetland layers; noise/weather M) | 10 M | 11 M | 12 P (passenger budget eligibility W; service eligibility M) | 13 P (backend W, no UI) | 14 P (backend W, no UI) | 15 M | 16 P (outage sims) | 17 M | 18 M | 19 P (generalized cost, crossover; transfers/missed connections M) | 20 P (input validation, session isolation) | 21 W (replay, reconciliation) | 22 W | 23 W | 24 P (cost reversal; feasibility only via held-out gate) | 25 W | 26 W | 27 M (SunTrax experiment sheet) | 28 P (recorded-steps table; no station view)
SYS: 01 W (shared scenario; no explicit version id) | 02 B (S2/live approval) | 03 W offline | 05/06 W (ledger, kill switch; live untested) | 07 W | 08 W | 09 W | 10 W | 11 P | others: see FEATURE_ACCEPTANCE_INVENTORY.md

## Next batches (in order)
1. DONE (batch 2). Remaining from it: lifecycle/break-even UI in Understand; save S.mobility with projects; bundle Geist/JetBrains Mono fonts (owner).
2. Experiment planner (FTR27): stress result -> hypothesis, variables, controls, baseline, conditions, seeds, metrics, measurements, safety review; export.
3. Mission Control (FTR28): 2D station view driven by actual trace events (answer.investigation.trace + stress events); click -> inputs/results.
4. Batch B lenses (role in /answer, default unchanged) + four journeys script; Round 9 offline harness.
5. Full regression, frozen hashes, docs, release hygiene.

## Blockers (owner)
Live Gemini S2/Stage F approval; LangGraph Mac check (`.venv/bin/python experimental/scripts/langgraph_check.py`); FAA-7460 reuse review; per-document rights; reviewed engineering criterion; competition rules (deadline TZ, video length); untracked personal files at repo root must stay out of git.

## Resume commands
Mac tests: `cd ~/Desktop/AAM-Planning-Evidence && bash experimental/scripts/run_all_tests.sh` | frozen: `shasum -a 256 -c FROZEN_HASHES.txt` | release: `python3 experimental/scripts/release_check.py`


## Checkpoint 12-01 batch 3
Done: protocol v2 (opt-in), divider/modes, Improve grouping, what-if bounds, simulated-peak rows, experiment planner + lenses. See MASTER_STATUS.md. Owner: v2 default needs reviewed criterion; provide vendor-incoming (ECharts, Lucide, fonts). Next: Cytoscape dependency graph, lifecycle in Understand, SunTrax e2e script, final regression.

## Checkpoint batch 4
Landing minimal; lifecycle/break-even + civic card; 6 lenses; Cytoscape graph; protocol selector; feasibility result (nothing qualifies, documented). Next: browser-verify planner graph and protocol selector, then final regression. Owner: vendor-incoming (ECharts, Lucide, fonts); v2 default decision; live AI / deployment authorisation.

## Checkpoint P0 workspace repair (12-01 night)
Root causes: six stages were a facade over three internal stages (explore/plan/understand); Investigate/Improve were tabs inside plan and Coordinate was understand plus a scroll, so every stage's cards stacked in one body. Planner read `AeroInvest.simInputs` (a function) so pads/grid/kWh were missing. Insights page said "planner not built yet" while Coordinate showed it. Interpretation note survived a new location pick.
Changed: web/workspace.js (one active-workspace state, per-workspace visibility, header with title/purpose/metrics/tabs/one action, stale banner, hash history), stitch.css, stitch_shell.js (zero/not-evaluated labels, no repeated conclusion, no contradictory planner text), shell.js (planner inputs, interpretation reset, exportBrief), mobility_ui.js (conditional crossover wording), test_stitch_shell.py (retired string).
Not done: replay recorded-frame view, compact Design studio tabs beyond two, Explore visual categories, jurisdiction-vs-topic evidence reconciliation, live AI check, separate-charging-stand support (model limitation: charging occupies a pad; documented as proposed experiment E1).

## Checkpoint R1 release-readiness pass (2026-12-02)
Details: docs/RELEASE_READINESS.md. Fixed: Save project HTTP 400 (numeric strings) + Save project in the Export menu; Replay gained a "Grid power available" tile; Explore gained a "Map focus" row that only toggles existing layers. Verified in browser: 2D/3D, what-if, Evidence Passport, planning packet, dependency map, Cytoscape graph, project reopen. Diagnosed, no code change: all-resource relief is bounded by search limits (need 12 pads/10 chargers/3.33 MW vs bounds 4/4/5 MW at 4.5-min arrivals); jurisdiction vs topic evidence (documents captured for Palm Beach only; topic cells describe AI-extraction review state). Tests: 60 modules OK (test_planning assertion updated to the new save path), aerocivic/ tests OK, node wb_core OK, frozen hashes 6/6. Release: still NO-GO (live-AI smoke test and public deployment not approved or run).

## Checkpoint R2 unified AI product (2026-12-02)
See docs/RELEASE_READINESS.md "Unified product update". Vertex integration is local and fake-tested only; live smoke test, deployment and the final full regression result are recorded in the commit that follows.

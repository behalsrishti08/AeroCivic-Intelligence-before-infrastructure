# AeroCivic master status (single source; update in place)

**Updated:** 2026-12-01, after repair commit 621a4b7.

**Status codes:**
- V = implemented and verified (test + browser)
- U = implemented, unverified in the browser
- P = partial
- X = broken
- M = missing
- B = blocked (owner)

**Detail sources:** `BUG_REGISTER.md` (repairs), `FEATURE_ACCEPTANCE_INVENTORY.md` (older rows), `CHECKPOINT.md` (resume point).

## Competitive differentiators
| Feature | Existing implementation | Remaining issue | Action | Test evidence | Browser evidence | Status |
|---|---|---|---|---|---|---|
| Civic need / ground-first mobility | `decision_bridge.mobility`, `/mobility`, Explore panel (`mobility_ui.js`) | Lifecycle/break-even not surfaced in Understand; journeys are user inputs only | Show the crossover in Understand | test_at_fixtures, test_decision_core | b2_mobility*.png (11-30) | P |
| Affordability and accessibility | Generalized cost and budget eligibility in mobility | No dedicated affordability view; no accessibility metric beyond the coordination text | Decide the scope with the owner (data needed) | partial | none | P |
| Minimum Viable Infrastructure | `decision_bridge.mvi` (strict + operational) | Strict gates (engineering screen, evidence review) need a reviewed criterion, so strict is always empty. Held-out finish-limit flaw (B13) blocks validation when the arrival interval is ≥ ~18 min | Owner: approve the B13 fix; review one criterion | test_decision_core | repair_11 (explains why it is empty) | B |
| Joint equipment + policy optimization | `loop.propose_joint`, policy comparison, 6-code sufficiency | Improve view has no explicit equipment-only / policy-only / joint grouping | Group the Improve table by kind (data already present) | test_adapt | 11-30 run | P |
| Failure and bottleneck intelligence | evo diagnosis, breaking points, NEW closed-form capacity card, grouped rows | none known | — | test_repair_p1, test_evo | repair_03, repair_04 | V |
| Counterfactual engineering ("what if 8 chargers") | NEW `counterfactual.py`, Ask answer-first; operational what-if (`whatif_ops`) | What-if was not re-run with a value in the 12-01 probe (validation message only) | Re-run in the next browser pass | test_repair_p1 | repair_08 | V (Ask) / U (what-if panel) |
| Decision reversal and fragility | `cost_reversal`, `journey_reversal`, `fragility` | Unavailable whenever MVI is empty (see MVI); now explained in the UI | Depends on the MVI blockers | test_decision_core | repair_11 | B |
| Evidence Passport, evidence-gated recommendations | `answer.passport`, claim-level items, reviewed-link gate | Only 2 reviewed links | Owner review of more links | test_one_flow | export 12 KB .md (12-01) | V (mechanism) |
| Gemini + LangGraph orchestration | LangGraph shim engine, guarded Vertex analyzer, kill switch, ledger | Live path never run in this product (S2); LangGraph equality not run on the Mac | Owner: run `langgraph_check.py`; approve S2 | test_langgraph_reference, test_live* (fakes) | offline only | B |
| Integrated air–ground transport | mobility comparison + journey reversal | Same as the mobility row | — | as above | as above | P |
| Virtual experimentation + SunTrax validation planning | stress/replay/what-if exist; experiment planner (FTR27) not built | Planner missing | Build the planner from the stress result (no new engine) | — | — | M |
| Stakeholder dependencies and coordination | coordination, planning packet, dependency map, Coordinate destination (fixed) | Four professional lenses (Batch B) not built | Lenses in `/answer` (role) | test_coordination, test_planning | repair_10 | P |
| Independent evaluation and reproducibility | seeds, digests, frozen hashes 6/6, AT fixtures | Reproducibility not shown inside Investigate | Small UI item | test_stress_endpoint, frozen check | — | P |

## Repair items from the two 12-01 mission documents
| Item | Status | Evidence |
|---|---|---|
| Navigation, Coordinate, stale scenario marking | V | repair_10; probe 12-01: stale banner shown after a scenario change |
| Start behaviour (typed request) | V | probe 12-01: "two-pad … SunTrax … 4 chargers" gives pads 2, chargers 4, SunTrax point |
| 2D/3D switching, blank map | V (not reproduced) | probe 12-01: 3D, then 2D, then 3D; WebGL canvas present each time |
| AI intent routing, repeated jurisdiction errors, chart readability, airspace | V | BUG_REGISTER B2–B5, B8 |
| Simulation counters, event ordering, completion accounting | P | Replay reconciliation table matches; B13 found (finish limit vs slower held-out arrivals) |
| Charging occupies a pad | V disclosed / B configurable | frozen `sim.py` |
| Mobile layout | P | sidebar fixed (B12); header controls still sit under the bar |

## UI/visualization document: dependency facts (checked 12-01, no installs possible)
| Library | Available here? | Licence | Plan |
|---|---|---|---|
| CesiumJS | yes (vendored) | Apache-2.0 | keep |
| Cytoscape.js (+fcose, cose-bilkent) | yes, in the cloud tool cache (not yet in the repo) | MIT | vendor the minified file + licence for the dependency map |
| Apache ECharts | **no**; npm/pip network is off in both environments | Apache-2.0 | owner downloads the `echarts.min.js` release (or enables network); until then, the native SVG chart helper in `playback_ui.js` (axes, units, legend, hover) is reused |
| Split.js | **no** | MIT | not needed: a ~40-line native pointer-drag divider gives the same behaviour without a dependency |
| Lucide icons | **no** | ISC | owner download, or keep the text labels |

## Next batches (in priority order, each small and browser-verified)
1. **Owner decisions:**
   - B13 finish-limit fix (unblocks MVI, reversal and fragility for long intervals).
   - Vendor ECharts/Lucide files, or enable network.
2. **Workspace:**
   - Draggable map/reading divider (native).
   - Map-only and reading-only modes.
   - Mobile header fix.
   - Landing with one input and three journeys.
3. **Improve:** group alternatives as baseline / policy-only / equipment-only / joint in the existing table and chart; rejected candidates kept.
4. **Coordinate:** experiment planner from actual findings, plus the Cytoscape dependency graph (vendored).
5. **SunTrax journey script:** one reproducible end-to-end run with computed values only. Full regression and the master table updated.


## Update 12-01 (batch 3, after owner decisions)
| Feature | Existing implementation | Remaining issue | Action | Test evidence | Browser evidence | Status |
|---|---|---|---|---|---|---|
| Finish-time validation | v1 frozen rule | v1 fails lighter demand by construction | Opt-in versioned v2 (`stress.protocol`), v1 untouched, docs/PROTOCOL_V2.md | test_protocol_v2 (5), protocol_compare: 400 fresh runs, v2-only 118, v1-only 0; frozen 6/6 | n/a | Done; v2 not default (needs reviewed criterion) |
| Pad occupancy | frozen pad model | none | Stated in Design/Investigate/Improve/what-if/counterfactual; installed vs simulated peak draw rows | test_repair_p1 | Ask counterfactual 8 vs 2 chargers (1 pad): installed 2,800 kW vs simulated peak 350 kW | Done |
| Resizable workspace | map-compact toggle | none | divider.js: drag, keyboard, Split/Map only/Reading | n/a | drag, arrows, modes, reset, no errors (1440 px) | Done |
| Mobile header/stage bar | stage bar added | none seen at 390 px | verified | n/a | 390 px screenshot | Done |
| Improve grouping | flat table | none | Policy-only / equipment-only / joint groups, empty groups stated | test_evo | grouped table in browser | Done |
| What-if | existing, bounded by the scenario's tested range | out-of-range rejection gave no range | rejection now states the allowed range; explains no-change; bounds guard kept (test_decision_core) | test_whatif, test_decision_core | executed in browser (in-range value; 8 chargers is answered by Ask's counterfactual, which has its own spec) | Done |
| Coordinate experiment planner + 4 lenses | none | field data absent; proposals only | experiment.js from simulation findings, shared data, 4 lenses | test_wb_core.js (6) | planner on Coordinate, lens switch | Done (first version) |
| ECharts / Lucide / fonts | blocked | files not provided | wait for `vendor-incoming` | n/a | n/a | Blocked |

## Update 12-01 (batch 4)
| Feature | Existing implementation | Remaining issue | Action | Test evidence | Browser evidence | Status |
|---|---|---|---|---|---|---|
| Minimal landing | six-stage welcome with hero, cards, journey text | too loaded | wordmark, My projects/About (cards, journey, privacy, skip-to-map relocated under About), headline, one input + location + Start, 3 examples, footer; workspace chrome hidden until a project starts | test_stitch_shell | 1440 px and 390 px screenshots; Start -> workspace; no scroll; stale-server pill kept | Done |
| Acceptance protocol in UI | v2 backend | not selectable | Advanced select (v1 default / v2) + amended-results banner; summary.protocol only when v2 | test_evo, test_stress_endpoint | not yet run in browser | Built, unverified in browser |
| Lifecycle + break-even | `/mobility` lifecycle, break_even (backend only) | no UI | optional inputs in Explore mobility panel; Understand "civic need" card with reversal threshold, lifecycle, break-even | formulas tested earlier | Explore + Understand: PV $6,089,299.21 and break-even 19,230.8 match hand calculation | Done |
| Lenses | 4 | transport, research missing | 6 lenses (developer, utility, airspace, community, transportation planning, research validation) | test_wb_core.js (7) | lens switch verified (4-lens build); 6 not re-run | Done, partly verified |
| Cytoscape dependency graph | none | none | vendored Cytoscape 3.34.1 (MIT) in web/vendor/cytoscape; graph of findings, gaps, experiments, stakeholders; text alternative | test_wb_core.js | graph canvas not yet screenshotted | Built, unverified in browser |
| Bounded feasibility search | frontier tools | none | scripts/feasibility_search.py + docs/FEASIBILITY.md: 6-min arrivals impossible (needs 7 pads, 5 chargers; permitted 4/4); 12-min survivors simulated on fresh seeds: none qualify (best 74/90 with storage) | script | n/a | Done; no qualifying configuration |

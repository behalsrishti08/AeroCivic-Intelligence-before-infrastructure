# Feature acceptance inventory (2026-11-30)

Statuses are what was established in this repository state, not what documentation says. "Browser" = exercised in a real Chromium run with WebGL in the cloud sandbox this week (journey run 2026-11-30: welcome, Explore, Design, Investigate, Improve, Understand, Coordinate, Ask, apply and return). "Not re-run" means verified earlier or only by unit tests, not in this pass. Statuses: **W** working end-to-end, **P** partially working, **B** broken, **U** implemented but undiscoverable, **R** research only, **X** needs external data or validation.

| Feature | Origin | Backend | API | UI | Scenario link | Tests | Browser | Status | Remaining work |
|---|---|---|---|---|---|---|---|---|---|
| **Genesis** single-change candidates | Rounds 4-7 | evo/loop | /answer, /stress | Improve tab | yes | test_evo | yes | W | none |
| Genesis combined-resource candidates (pairs that each helped alone, plus bounded complementary pairs) | R7 | evo/loop `propose_pairs`, `propose_complements` | same | trade-off table, chart, origin text | yes | test_evo (incl. TestComplements) | yes (2026-11-30 pm) | W | complements limited to 3 named dependencies (storage energy/power, grid/storage, chargers/grid), max 2, each traced to a diagnosed limit and tested, never assumed to help; unsuccessful ones are listed |
| Genesis Pareto trade-off | R7 | `pareto` | same | interactive chart (capital vs pass rate or worst delay), table, select-a-point detail | n/a | test_evo | yes (6 evaluated points, keyboard operable) | W | capital is hypothetical units; the frontier line joins only evaluated, non-dominated, helpful points; nothing interpolated |
| Genesis apply alternative / return to original | product | n/a | n/a | confirm dialog, "Return to my original design" | yes (shared scenario, stale marking) | none (UI) | yes (this pass) | W | add a JS-level test; undo covers one level only |
| **Council** four stakeholder perspectives | R5-6 | stakeholders.py | /brief, /coordination | Understand, Coordinate | yes | test_stakeholders | yes | W | perspectives share one matrix; answers differ by emphasis, not by separate retrieval |
| Council evidence tiers (supporting / contextual / keyword-only / identified, unread / missing) | audit 2026-11-30 | `classify`, evidence_links.json | /brief | evidence list, summary | yes | test_evidence_relevance | yes | W | only three reviewed links exist (Palm Beach); Lakeland has none, so its local picture is "contextual or nothing" |
| Council contradicted / disagreeing evidence | R5 | tension and interaction text (authored) | /brief | listed as "to reconcile" | yes | partial | not re-run | P | no automatic contradiction detection; authored only |
| Council context-aware AI answers | R6, Stage S | agent, answer | /answer | Ask panel | yes | test_agent, test_one_flow | yes (offline engine) | P | live model path verified once (Stage S); synthesis (S2) never run |
| Offline question routing | R6 | HeuristicPlanner | /answer | Ask | yes | test_planner_routes | yes (4 persona runs earlier) | P | keyword routing only; abstains correctly when evidence is missing |
| **Ripple** breaking points | R7 | evo/view | /stress | Where it breaks | yes | test_evo | yes | W | none |
| Ripple bottleneck migration / decision delta | R7 | `migration()` in invest_ui | /stress (two runs) | "What changed since your original design": measure table, limits, improved/worse/unchanged conditions, questions to revisit | yes | none (UI) | yes: outage limit moved storage -> grid supply, 8 improved, 0 worse, 10 unchanged | W | compares two simulation runs of the user's own assumptions; stakeholder questions are generic prompts derived from which resources changed, not findings; add a JS-level test |
| Ripple dependency chains and documented bottlenecks | R5 | coordination, planning | /coordination | dependency map, findings | yes | test_coordination | map not re-run | W | scope now stated (2 sources, 4 of 11 findings) |
| Ripple stakeholder-specific consequences | R5 | decision_impact | /impact | Understand | yes | test_decision_impact | partial | P | no simulation-to-stakeholder linkage beyond text |
| **AAM Twin** 2D and 3D facility geometry | R4 | workbench.js | n/a | map, 2D/3D toggle | yes (pads, chargers) | test_workbench_ui | yes (3D visible in Understand) | W | not a connected twin; no live data |
| Twin geographic evidence layers | R4 | geo.py | /overlay, /legend | Map layers | yes | test_geo | not re-run | W | layer toggles not re-run in this pass |
| Twin: limiting resource highlighted on 3D | product | shell.js `highlight` | /stress | "Where a limit first appears" buttons in Replay and Where-it-breaks | yes | none (UI) | yes (Replay: highlights 1 component; says positions are illustrative) | W | chargers/storage/pads only where they exist in the layout; grid and policy are not drawn |
| Twin: operational playback driven by simulation events | R7 | evo/playback.py (recorder wraps the real policy; engine unchanged) | /playback | Replay tab: play, pause, restart, speed, scrub, aircraft timeline, power/storage strip, event log, reconciliation | yes | test_playback (7) | yes (clock advances, counts, outage phase, limit jump) | W | one run of the design-day model; reconciles to the engine summary (6 measures); CORRECTION: an earlier version of this inventory said "not started"; it had been built and committed (4fdc0de) |
| Twin: FAA-recorded obstacles on the 3D map | R3 | dof.py, `Lab.obstacles` | /obstacles | Map layers > "FAA-recorded obstacles (local file)"; list, select, detail; "Show these on the map" in Understand | yes (follows the chosen site) | test_obstacles_api (4) | yes (Lakeland: 8 records, 22 map primitives, selection shows the record's own fields) | W | each marker is at the record's own coordinates with a line to its recorded AGL height; verified filled, unverified hollow; no clearance surface, no Part 77 evaluation; needs the DOF file on the server (cache/dof, not redistributed) |
| **Mission Control** shared scenario | product | state | n/a | all stages | yes | test_planning | yes | W | none |
| Context-aware Ask (purpose questions, nudge to Investigate) | product | planner | /answer | journey bar, strip | yes | test_planner_routes | yes | W | none |
| Investigation and tool visibility | R6 | trace | /answer | "Recorded steps" table open by default in Ask (step, tool, ms, model call, result) + reproducibility details | yes | test_agent, test_ask_ui | yes (12 suggested questions run) | W | the trace is what the code did; no model reasoning is recorded or shown; a separate full investigation-history view is not built |
| Decision Passport and exports | R6 | answer.passport, brief | /answer, /impact | Investigate tab, Export menu (10 items) | yes | test_one_flow | yes: Passport .md plus all 10 Export items downloaded in a browser; every JSON parses; no evidence-like string over the 400-character cap | W | exports are generated in the browser from server payloads; PDF is via the printable HTML |
| Save and restore projects | product | store | /investigations/* | Understand, welcome list | yes | test_cloud, test_store, test_planning | yes: saved, reloaded, reopened; pads, chargers, energy and the Investigate form (grid, arrival, delay, policy) restored exactly | W | defect fixed 2026-11-30: the Investigate form inputs were not saved, so a reopened project lost its grid capacity |
| **Evolution Engine** loop with held-out validation | R7 | evo | /stress | Investigate | yes | test_evo (54) | yes | W | none |
| Honest negative findings (no improvement, unconfirmed) | R7 | evo/view | /stress | pills, text | yes | test_evo | yes | W | none |
| Reproducibility and provenance | R7 | seeds, digests | /stress | reproducibility block in Ask | yes | test_stress_endpoint | yes | P | scenario fingerprint, engine digest, seeds shown; not yet repeated inside the Investigate tab |
| Editable illustrative assumptions with units and validation | product | adapter limits | /stress | Investigate form | yes | none (UI) | yes (this pass) | W | add a JS-level test |
| LangGraph agreement | R6 | engine | n/a | n/a | n/a | test_langgraph_reference | needs your Mac | P | see below |
| Welcome page and journey | product | n/a | n/a | welcome, journey bar | yes | UI wiring tests | yes | W | none |
| Server and page compatibility check | defect 2026-11-30 | status | /status | banner | n/a | test_api_contract | yes | W | none |
| Privacy notice | request | n/a | n/a | welcome, Ask | n/a | none | yes | W | none |
| Public AI (Vertex) in the deployed lab | competition | analyzer exists | /answer | Ask | yes | test_live* with fakes | no | X | not enabled; needs your approval after Stage S and S2 |
| Noise, weather, corridor, airspace clearance geometry, decision memory | competitive review | none | none | none | no | none | no | R | see feasibility |

## LangGraph discrepancy (0 of 10)
Cause established, not a behavioural fault in either engine. The stored reference hashes (`data/langgraph_reference.json`) were written by the local shim at the first checkpoint. Replaying the checkpoint planner (`git show 4da10c3:experimental/lab/planner.py`) against today's tools reproduces the stored hashes 10 of 10; today's planner reproduces them 0 of 10. The change is mine and deliberate: the offline planner now routes height, road and access questions to different tools and sends keyword-trimmed search queries, so tool inputs, and therefore trace hashes, differ. Your Mac run compared real LangGraph with the outdated reference, hence 0 of 10.
Done: the old file is kept as `data/langgraph_reference.stale_2026-11-30_pre_routing.json`; the shim reference was regenerated from the current code; `tests/test_langgraph_reference.py` now fails whenever the stored hashes no longer match the current traces.
Equivalence is not yet established for the current code. On your Mac run, with the project venv (has langgraph): `.venv/bin/python experimental/scripts/langgraph_check.py`. It must print "trace hashes identical to shim: True". If it prints False, send me the output: that is a genuine divergence.

## Feasibility of additional capabilities (no claims made, nothing built)
| Idea | Credible with existing data and open tools? | Recommendation |
|---|---|---|
| Operational playback | Built (see table). | Done. |
| Contextual 3D highlighting of limiting resource | Built for pads, chargers and storage. | Done; grid and policy are not drawn. |
| Interactive Pareto chart | Built. | Done. |
| Noise | Only as a labelled illustrative calculator with a user-supplied source level (spreading and distance only). No type-specific source data is in the repository. | Optional; do not present contours as results. |
| Weather resilience | Only as extra stress conditions with user-chosen severity; real climatology needs an external feed. | Optional; label as assumption. |
| Corridor and trajectory | Straight-line distance and time between two chosen points at a user speed is trivial; no approved-corridor data exists. | Skip unless framed as a distance calculator. |
| Part 77 and approach-surface geometry | Needs the regulation text (public law) captured with page references and a person to check slopes; DOF obstacles are already available. | Valuable for FAA judges; needs careful verification; not started. |
| Decision memory | Yes: saved investigations and the passport already record decisions; adding notes and a timeline is small. | Next cheap item. |
| Advanced multidisciplinary optimization | Incremental: the current search is bounded and held-out validated. More candidates would raise runtime on one instance. | Not now. |

## Batch A (2026-11-30, handoff section 4): Adapt, joint search, sufficiency
| Feature | Code | API | UI | Tests | Browser | Status | Limits |
|---|---|---|---|---|---|---|---|
| Policy comparison (every causal policy, same conditions and seeds, paired counts vs yours) | `loop.compare_policies` (runs reused by `diagnose`) | /stress, /answer | Improve: "Charging order on your equipment" table | test_adapt | yes | W | paired counts over a designed grid, no confidence intervals; order only matters when aircraft compete for chargers or power (pad-limited sites show ties) |
| Shortest-remaining and hybrid (deadline-first when urgent) policies | `lab/evo/policies_ext.py` (engine untouched) | same | Charging order select (labelled "added in the product") | test_adapt: no violations over 48 runs, slot rule, determinism, causal | yes | W | product tests only, not Round 6-7 validated; in the grid-limited mixed case shortest-remaining did worse than first-come (10/90 vs 18/90), reported as is |
| Mixed-fleet demand (80/100/120% energy per aircraft) | adapter `demand_mix`, `loop.make_scenario` via `E.varied_energy` | same | "Aircraft energy needs" select; saved and reopened | test_adapt | yes | W | one delay allowance for every aircraft (per-aircraft deadlines would need an engine change) |
| Policy candidates that improve without fully passing | `loop.propose_policies` (max 2) | same | Improve table and chart (square markers) | test_adapt | yes | W | bounded |
| Joint charging order + equipment candidates | `loop.propose_joint` (max 3), contract kind "joint" | same | chart (triangles), apply/return, replay | test_adapt | yes: applied grid 3.25 MW + EDF-shared, returned exactly; replay reconciles | W | best policy x best three single equipment changes only |
| Held-out sufficiency label (6 codes) | `lab/evo/sufficiency.py` | `summary.sufficiency` | Improve: card above the chart | test_adapt (all six codes, precedence, wording) | yes ("helps but not enough", 0 to 2 of 20) | W | always "tested"; never claims nothing else works |
| Alternatives always applicable to the shared scenario | adapter `SHARED_MAX` (pads 4, chargers 8 = infra.ASSUME) | same | apply | test_adapt | yes | W | DEFECT FIXED: the engine proposed 5-6 pads, which made the next Investigate fail with a vague message |
| Live Gemini states (offline, live, disabled, quota, provider error) | `web/synth_state.js`, answer.build | /answer | Ask panel | test_live_states (fakes), test_one_flow | n/a (no paid call) | W | live path itself still owner-gated (S2) |

## Decision package integration (checkpoint A, 2026-11-30)
| Item | Code | Tests | Status | Limits |
|---|---|---|---|---|
| Vendored decision package (economics, engineering, regional, decision) | `lab/decision/` | test_decision_pkg (original 70 + integrity) | W | product must use the bridge |
| Reviewed-criterion gate for regulatory rules | `decision_bridge.rule_gate`, `lab/reviewed_rules.json` | test_decision_bridge | W | registry empty until a person reviews a criterion: screens say unknown |
| Evidence validity (reviewed links only) | `decision_bridge.evidence_validity`, `readiness` | test_decision_bridge | W | only 2 reviewed links exist (Palm Beach) |
| Input provenance classes | `provenance.INPUT_CLASS`, `tag` | test_decision_bridge | W | applied to decision outputs from checkpoint B |

## Decision capabilities (checkpoint B, 2026-11-30; UI in checkpoint C)
| Feature | Code | API | Tests | Status | Limits |
|---|---|---|---|---|---|
| Minimum Viable Infrastructure (strict and operational) | `decision_bridge.mvi` | stress summary `decision.mvi` | test_decision_core | W (backend) | strict needs reviewed engineering and evidence gates, currently none; costs in hypothetical units unless the user enters every USD coefficient |
| Operations vs equipment | `operations_vs_equipment` | same | same | W (backend) | needs one sufficient option of each kind |
| Decision reversal (cost; ground/air journey) | `cost_reversal`, `journey_reversal` | stress summary; `/api/lab/journey_reversal` | same | W (backend) | journeys are user inputs only |
| Bounded robustness | `evo/robustness.py` | stress summary | same | W (backend) | training conditions; at most 4 alternatives |
| Operational What-If Laboratory | `evo/whatif_ops.py` | `/api/lab/whatif_ops` | same | W (backend) | one change at a time; training conditions only |
| Decision Fragility | `decision_bridge.fragility` | stress summary | same | W (backend) | bands are display thresholds |
| Claim-level Passport | `answer.passport`, `decision_bridge.passport_items` | `/api/lab/answer` | same | W | |

# Research-to-Product Traceability Audit (2026-11-29)

Status vocabulary: **Implemented** (works end to end in the product, tested) · **Partial** (backend works, user cannot reach or understand all of it) · **Research-only** (offline scripts/results; nothing in the product) · **Future** (not built anywhere).
Claims below come from reading the round scripts/results, `audit/audit_results.json`, `ROUND6_VALIDATION.md`, `ROUND7_RESULTS.md`, `experimental/lab/evo/*`, `lab_server.py` routes and the web entry points. "Discoverable" is my reading of the code; every "unverified" item is checked in the browser acceptance step. All round results are SYNTHETIC (24 arrivals, 500 kW chargers, hypothetical cost units); none is an engineering or regulatory finding.

## A. Round-by-round

| Round | Validated finding (source) | Backend module / API | Frontend entry | Discoverable? | Missing | Tests / evidence | Status | Priority |
|---|---|---|---|---|---|---|---|---|
| R1 Genesis config generation + Pareto | 165 candidates, 42 meeting the rule, 9 Pareto; audit: Pareto set holds only utilization 0.5 because utilization is a free variable, not a design choice (`audit_results.json`) | `evo/loop.py` generates alternatives from diagnoses; `/api/lab/stress`, `/api/lab/answer` | Investigate card, "Alternatives tested" | Alternatives yes; **no Pareto view** | Cost-vs-pass-rate-vs-delay front; user-facing "generate more options" | `test_evo`, `round7_pareto.json` | Partial | P1 |
| R1 Council fixture | field status supported / contradicted / unknown | `stakeholders.py`, `coordination.py`, evidence validators in `answer.py` | Stakeholder bar, Ask | Yes (unverified per persona) | Disagreement shown side by side | `test_stakeholders`, `test_coordination` | Implemented | P1 verify |
| R1 Ripple (outage uncovered MWh) | grid + storage vs outage energy | `energy.py`, `/api/lab/energy`, `decision_impact.py` | Plan energy fields, Understand | Partial | Outage what-if is not one click | `test_energy`, `test_decision_impact` | Partial | P1 |
| R1 queue | wait grows sharply with too few chargers | `evo/sim.py` | Investigate | Indirect | none | `test_evo` | Implemented | - |
| R2 arrival variability / resilience | 2,772 runs, only 4 designs pass; regular arrivals overstate performance (R7 echo) | `evo/sim.py`, `adapter.py` (arrival interval) | "Aircraft arrive every (min)" in Advanced | Hidden in Advanced | Arrival pattern shown as an assumption chip; random-vs-regular note | `test_evo`, `test_stress_endpoint` | Partial | P1 |
| R3 breaking points / failure boundaries (**UPDATE 2026-11-29: now Implemented as the "Where it breaks" tab**) | 9,000 runs over baseline/alternative/reinforced | `evo/loop.py` challenge stressors (`soc50, eff90, reserve20, lost3_more, surge, severe_grid`) | "Tougher tests" (collapsed), per-condition grid | Weak | **No boundary view** ("where does it break": first failing condition, margin) | `test_evo` | Partial | **P0 (user-requested)** |
| R4 automatic modification + retest | design (8,8,2) passed 1,080/1,080 held-out on 54 conditions; holdout varied only arrival jitter (audit) | `evo/loop.py` Modify→Retest→Verify, held-out ledger | Alternatives with outcomes, confirm-apply | Yes | Audit caveat shown in evidence panel | `test_evo` (held-out ledger tests) | Implemented | P1 polish |
| R5 grid / battery energy / discharge power | 75 feasible designs; two held-out designs 1,080/1,080; efficiency 0.9 sensitivity | `evo/adapter.py` (`bess_kw`, `bess_kwh`, `grid_mw`), `energy.py` | Storage power/energy fields, grid candidates | Yes | Trade-off view of storage vs grid | `test_evo`, `test_energy` | Partial | P1 |
| R6 scheduling + infeasibility bounds | 3 of 54 conditions provably infeasible for any policy (corrected by independent audit); least-laxity passed 51/51 then 1,020/1,020 validation; strict rule vs trickle-starving; pads bind; "joint pad+charger scheduling" NOT implemented | `evo/loop.py` closed-form energy bound → `infeasibility`; policy candidates (`just_in_time`, `edf_fractional`, ...) | "What is limiting your design?" box; "schedule by ..." alternatives | Yes (new) | Plain-language explanation of "no schedule can fix this" with the shortfall range | `test_evo`, `audit/prove_infeasibility.py` | Implemented | P1 polish |
| R7 bottleneck migration | relieving one resource moves the limit (pads→grid) | `view.limiting_resource` | Bars "As designed / more X / everything relieved" | Yes | Name it "bottleneck migration" in UI copy | `test_evo` | Implemented | P1 polish |
| R7 joint vs sequential | joint = sequential only when pads chosen first; order-dependent | none (candidates change one resource at a time) | none | No | Combined-change candidates | `round7_results.json` | Research-only | P2 (backend) |
| R7 negative findings | joint pad-admission policy did not help; heuristics = exact solver on 48 instances | `view.RESEARCH_NOTES` | Collapsed "What earlier research showed" | Buried | Surface in Evidence tab | `test_evo` (notes present) | Partial | P1 |
| R7 held-out generalisation | tuned designs pass only 92-93% on new conditions | held-out verification in `loop.verify` | "tested on new conditions", outcome labels | Yes | none | `test_evo` | Implemented | - |
| R7 exact-solver comparison | MILP matched heuristics (scipy/HiGHS; CP-SAT not run) | `innovation_lab/round7`; test skipped without scipy | none | No | Not a product feature; cite as evidence only | `round7_results.json` | Research-only | P3 |
| R7 Pareto fronts | cost / pass rate / worst delay | none in product | none | No | Pareto panel in Improve | `round7_pareto.json` | Research-only | **P0 (user-requested)** |

## B. Five directions → product

| Direction | What exists | Not yet / do not claim |
|---|---|---|
| Genesis | alternative generation from diagnoses, hypothetical capital delta, `dominated` flag | no Pareto view, no combined designs |
| Council | per-stakeholder findings, evidence assurance, coordination actions | disagreement view per stakeholder; human review log |
| Ripple | decision impact, outage energy, bottleneck migration bars, stale-scenario banner | dependency graph |
| AAM Twin | Cesium conceptual facility + deterministic simulation on the same scenario | **no live synchronisation: never call it a connected digital twin** |
| Mission Control | one shared scenario, Ask AeroCivic, investigate, evidence, Passport | journeys across all six verbs; contextual next actions |

## C. Backend capabilities missing (not simulated in the UI)
Acoustic/noise contours · weather/atmospheric model · corridor and flight-trajectory model · Part 77 / OLS clearance geometry and "conflict check" · combined multi-resource candidates · Pareto computation exposed by an API · CAD/DXF export · persisted multi-workspace notebook. The Stitch values for these (feasibility %, disruption cost, DNL contours, SLA percentages) are invented and are not reproduced.

## D. Plan this implies
P0 now: **boundary view (R3)** and **trade-off view (R1/R7 Pareto)** built only from data the engine already returns or can return deterministically, then the Timeless Intelligence shell, then verb navigation. Anything needing new computation is reported separately before it is built.

## E. Update after implementation (2026-11-29)
- **R3 breaking points: Implemented.** `view.breaking_points` lists every tested condition with severity, worst delay, the engine's diagnosed limiting constraint and a "what to investigate next" action. `by_axis` only groups tested conditions; nothing is interpolated. Tests: `test_breaking_points_are_tested_conditions_only_and_add_up`.
- **R1/R4/R7 trade-off panel: Implemented** ("Improve" tab): your design vs each alternative, normal days vs outages (training conditions), worst delay, held-out result (outages only: no normal-day held-out condition exists, shown as "not tested"), hypothetical capital, and Improved / Unconfirmed / Did not help. `EvolutionReport.splits` carries the per-part numbers; tests check they add up to the reported totals.
- **Pareto:** the engine already marks `dominated` over (pass rate, capital, worst delay); the panel flags it. A plotted front is not added: with 4-8 candidates a table is clearer.

### Combined-resource candidates and Pareto: feasibility report (measured, nothing built)
- `CandidateModification.validate` already accepts multi-variable resource changes; `pareto()`, `_apply()`, `verify()` and the ledger work unchanged. `propose()` only generates single changes.
- Measured on the 18-condition x 5-seed scenario: the current loop is about 1,000 runs / 0.75 s; retesting 5 pairwise combinations of the improving singles took 250 runs / 0.13 s (50 runs per candidate). Held-out verification stays capped at 3 candidates, so cost does not grow.
- Required work: a bounded pair generator in `propose()` (cap ~6 pairs, only from singles that improved, never beyond registry/scenario bounds); `view._fmt` and `scenario_changes` already handle several changes; UI table already renders them.
- Required tests: pair candidates trace to diagnoses; bounds respected; capital delta = sum under the placeholder cost model; held-out ledger not burned by extra candidates; a pair never labelled "Improved" without held-out confirmation; run budget respected.
- Risk: pairs multiply apparent options. R7 showed the joint optimum is order-dependent, so the UI must keep "unconfirmed" labelling. Estimate: small (about a day of focused work, little compute). **Not implemented: awaiting your go-ahead.**

### Stakeholder journeys run in a real browser (offline engine, no model calls)
FAA, FDOT, SunTrax, local government/industry, each with two free-text questions. All ran real tools (obstacles_near, nearest_facilities, energy_estimate, development_findings), no forbidden approval language, first answer 9-11 s, follow-up about 1 s. SunTrax (Polk County) correctly abstained: no local code captured. Weaknesses found: the offline heuristic planner did not route outage/grid questions to the stress simulation, and FAA/FDOT follow-ups returned near-identical pages. Mitigation shipped: a contextual "Investigate my design" nudge in Ask for operations questions. Planner routing quality with the model planner is untested (needs paid inference; not run).

## Decision intelligence package (2026-11-30)
- Research source: owner-supplied `aerocivic_decision_v01` (economics, engineering, regional, decision modules; synthetic fixtures only; 70 standalone tests).
- Product path: `lab/decision/` (vendored, hash-checked) -> `lab/decision_bridge.py` (matched identities, units, provenance, reviewed evidence) -> endpoints and UI (checkpoints B-C).
- FDOT Guidebook citations in the package use PRINTED pages; the corpus uses PDF pages (printed 2 = PDF 5, printed 6 = PDF 9, printed 7-10 = PDF 10-13). The bridge records both.
- Checkpoint B: package `decision.minimum_infrastructure`, `economics.intelligence_value`, `decision.reversal` used through `decision_bridge` (mvi, operations_vs_equipment, journey_reversal); new product code reuses `loop.evaluate`, `loop.STRESSORS`, `loop._apply`; no second simulator.

# Integrated implementation specification
## Architecture (target, not claim of current implementation)
```mermaid
flowchart TD
 U[Explore / Design: shared scenario] --> I[Investigate: deterministic tools + scoped RAG]
 I --> G[Genesis: design alternatives]
 I --> A[Adapt: policy alternatives]
 G --> E[Evolution: joint search]
 A --> E
 E --> T[AAM Twin + Ripple: stress simulation]
 T --> V[Independent retest and reliability]
 V --> C[Council: evidence assurance and synthesis]
 C --> M[Understand / Coordinate: Mission Control + Passport]
```
Gemini via guarded Vertex synthesis; LangGraph real tool events; Cesium geospatial view; deterministic simulation and calculations; RAG with source passages and jurisdiction. Do not invent agent conversations or allow LLM to overwrite numeric results. Mission Control visualizes real tool events, not simulated staff activity presented as real.

## P0: shared state and operational intelligence
Canonical scenario ID/version/hash includes coordinates, jurisdiction, pads, chargers, kW per charger, grid MW, storage MWh, discharge MW, SOC, arrival/demand assumptions, policy, disruption and seed set. Explicit units and defaults; user can change inputs, compare, apply alternative, return to original, save/reopen. Any change invalidates stale analysis and export. Keep old results inspectable with version label.

Policy registry: FCFS, EDF, least laxity, shortest remaining, reserve-aware, hybrid. Compare on identical scenario seeds and information. Learned policies experimental only; no real aircraft control. Reconcile with existing coupled simulator; if charging-only model is used label scope and do not infer pad throughput. Include completion, on-time charging, turnaround, initial wait, tail delay, unfinished count, storage use, scenario pass count and denominator. Do not average away failures. Distinguish energy and power. Validate constraints before/after every step.

Joint search: policy-only, equipment-only, joint and unchanged reference; bounded search, explicit search space and budgets; no global optimality claim for heuristic search. Pareto dominance on stated objectives; separate cost assumptions from physical quantities. Hold out seeds before search, freeze selected candidates, retest without tuning, record all failures. Intelligence sufficiency labels: tested policy meets user targets; tested policies improve but insufficient; joint candidate meets targets; none tested meet targets; insufficient evidence. Never claim no possible policy works from finite search. Expose thresholds and distribution scope. Use paired bootstrap only when meaningful and show sample counts. Keep 8G reference results as research fixtures, not current scenario results.

## P1: explain and coordinate
Decision Delta: compare scenario versions, changed inputs, metrics, affected dependencies, evidence and stakeholder actions. Pareto chart/table from actual evaluated rows. Playback from actual event trace (arrival, queue, charge start/pause/end, grid outage, storage use); play/pause/scrub/restart/speed; reconcile end metrics with simulator. 3D highlight only actual spatial resources with known coordinates, otherwise schematic and labeled. FAA obstacle markers show source, height datum, distance and verification status; no clearance determination. Experiment generator exports reproducible assumptions, seeds, variables, targets, failure cases and next physical validation steps. Passport includes source/version/page/quote or gap, scenario hash, units, policy, simulator version, seed IDs, results, uncertainty, limitations and human review actions. No regulatory approval.

## API and acceptance contracts
Use existing routes where possible; inspect before adding. Suggested typed result: scenario_hash, model_version, scope, assumptions, policy, seed_set_id, metrics, scenario_passes, scenario_count, events, violations, evidence_refs, limitations, provenance, status. Errors distinguish invalid inputs, stale result, unsupported scope, missing evidence, quota, disabled live, provider error. Never substitute canned success. Bound workload and concurrency, avoid leaking saved scenarios across users.

Acceptance: each control changes real state; apply/return restores exact inputs; stale result cannot export as current; repeated seeds reproduce metrics; independent validation seeds disjoint; conservation and capacity assertions; all unfinished jobs counted; no unsupported regulatory claims; real browser desktop/tablet/375px, no overlap or overflow, actual Cesium WebGL, no console errors; citation opens supporting passage; passport export/reopen matches scenario; public private-window isolation; offline/disabled/provider/quota failure paths. Test four unscripted professional journeys, not just prefilled prompts. Report actual evidence per feature.

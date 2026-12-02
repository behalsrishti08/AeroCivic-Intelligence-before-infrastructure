# Evolution Engine: architecture and status

Status 2026-11-29: contracts + deterministic closed loop implemented and tested in the isolated lab (`innovation_lab/evolution/`). **Not yet** promoted into `experimental/lab`, not wired to the UI, not in any deployed image. SYNTHETIC; no engineering, compliance or cost authority.

## Loop
Generate (conditions x seeds from the shared scenario) -> Simulate (baseline) -> Challenge (pre-declared stressors: soc50, eff90, reserve20, lost3_more, surge, severe_grid) -> Diagnose -> Modify -> Retest (identical conditions and seeds) -> Verify (held-out: new CONDITIONS and new seeds, run once per candidate) -> Explain (templated from the report).

## Contracts (`contracts.py`, frozen dataclasses, JSON round-trip, SHA-256 digest)
ScenarioSpec (objective, baseline resources, policy, conditions, seeds, held-out conditions/seeds, stressors, bounds, hypothetical cost model, assumptions), ResourceSpec, Condition, Objective (strict and original rule both representable), CostModel (labelled hypothetical), MetricSet (includes the original initial-wait-only pass rate), EvidenceRef, FailureDiagnosis, CandidateModification, ParetoPoint, ValidationResult, Reproducibility, EvolutionReport. `REGISTRY` lists the only design variables (with ranges and steps) and the only causal policies the engine may propose; the perfect-information policy is a bound and cannot be a candidate.

## Diagnosis is computed, not narrated
Ordered rules, each backed by a computation named in an `EvidenceRef`:
1. `energy_infeasible_in_window`: the closed-form energy bound (same formula as `audit/prove_infeasibility.py`, checked against an HiGHS LP) shows no schedule can deliver the required energy by the deadlines on every seed. The only kind allowed to set `proven_infeasible`.
2. `pad_bound`: the identical design with unlimited pads passes every run.
3. `policy_limited`: another registered causal policy passes every run on the same resources (probe pass rates are recorded).
4. `incomplete_energy`: energy undelivered but no proof (failure to find, not infeasibility).
5. `resource_limited`: none of the above; reported as not identified.
`test_every_evidence_ref_is_recomputable` recomputes every reference from scratch.

## Modify and verify
Candidates come only from the registry and must cite at least one diagnosis. For proven-infeasible conditions the engine proposes only the smallest value of a variable that removes the proof (a **necessary** condition) and records variables that cannot help in `pruned_candidates` with the reason. Retest decides: e.g. grid 5.5 MW passes the necessary test but retests below 100%. Held-out runs are guarded by a ledger; a second look raises `LedgerError`.

## Tests (27, `python3 -m unittest discover -s evolution -p "test_evolution.py"`, about 3 s)
Contract validation, JSON round-trip, bound vs LP across binding regimes, bound never contradicting a passing run, no registered policy passing a proven-infeasible condition, deterministic digests, evidence recomputation, pad and policy diagnoses, necessary-not-sufficient candidates, held-out ledger, energy conservation and limits. Two deliberate mutations (bound always feasible; battery room ignoring grid use) were confirmed to make tests fail.

## Honest limits
Diagnoses depend on the registered mechanisms and the energy bound (which assumes unlimited chargers, divisible power); `resource_limited` means unexplained. Held-out conditions come from the same generator family. Gemini is not used and may only phrase the explanation later; it never supplies a number.

## Next
Joint resource (Round 7) experiments, then promote to `experimental/lab` behind the acceptance gates, then one Plan/Understand UI interaction.

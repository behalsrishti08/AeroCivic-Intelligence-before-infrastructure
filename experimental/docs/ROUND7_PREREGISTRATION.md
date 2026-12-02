# Round 7 pre-registration: joint resource optimisation (written BEFORE any Round 7 run)

Date 2026-11-29. SYNTHETIC research prototype. Hypothetical cost units only. No claim of real savings, engineering validity or compliance will be made from this round. The SHA-256 of this file is recorded inside the results file so a later edit is detectable.

## 1. Questions
- Q1 Congestion migration: when one resource (pads, chargers, grid, battery) is increased, does the binding constraint move to another resource, or does performance simply improve?
- Q2 Sequential vs joint design: does choosing resources one at a time (each given the others at generous values) produce a more expensive or less robust design than searching the resources jointly?
- Q3 Joint scheduling: does a scheduling policy that couples pad admission with charger allocation beat the best charging-only policy used with first-come pad admission?
- Q4 Perfect-information benchmark: on small instances, how far are the heuristics from an exact solver (MILP, scipy/HiGHS) that sees everything? (OR-Tools CP-SAT is NOT installable in this offline environment; the MILP is the exact method used, and this is stated wherever results are reported.)

## 2. Operational model (engine `sim_engine.py`, with one backward-compatible extension)
Whole 500 kW chargers; aircraft energy per aircraft; grid cap that drops during one disruption; one battery pool (energy, discharge power, efficiency, reserve); landing pads: an aircraft needs a free pad to be admitted, keeps it until charging ends plus turnaround, and waits in a queue otherwise (pad waiting counts in its delay); 5-minute steps. The extension adds an optional policy attribute `admission = "edf"` that orders the pad queue by deadline; default stays first-come, and the 22 existing engine tests plus the reproduction checks must still pass.
Policies: charging policies `fcfs`, `least_laxity`; joint policy `joint_ll_edf` (least-laxity charging + deadline-ordered pad admission), all causal. The MILP is a perfect-information bound only.

## 3. Variability (scenario sampler, fixed now)
Arrivals: interval in {4, 6} min with the original jitter {-5,0,5}; 24 aircraft. Energy per aircraft drawn from {200, 250, 300} kWh. Turnaround per scenario in {5, 10, 15} min. Battery discharge efficiency in {1.0, 0.9}. Initial battery charge in {1.0, 0.8}. Disruption: remaining grid in {0.25, 0.5, 0.75}, duration in {60, 120}, start in {30, 60}. Lost chargers in {0, 1, 2}.
Training conditions: 36 conditions drawn without replacement from the 2x3x2x2x3x3x2x2 = 1,728 factorial using `random.Random(7)`; seeds 0..9.
**Final validation (never used for selection): 24 conditions that are genuinely different:** values outside the training levels - interval {5, 8}, remaining {0.15, 0.4, 0.6}, duration {90, 150}, start {45}, turnaround {7.5, 20}, efficiency {0.85}, initial battery charge {0.9}, lost chargers {3} - drawn with `random.Random(77)`, new seeds 500..519. A run of validation is permitted once per selected design (ledger).

## 4. Acceptance criteria (fixed now; not relaxed after seeing results)
A run PASSES if: every aircraft completes; maximum initial wait <= 45 min; every aircraft's completion delay (completion - arrival - ideal charge time at 500 kW) <= 45 min; last completion <= 300 min. (Finish limit 300 because starts, turnaround and pad queues are now varied; the original 240 appears in the legacy comparison only.)
A run is **provably infeasible** if the closed-form energy bound (`evolution/loop.py::energy_bound`, checked against an independent LP) shows the required energy cannot be delivered by the deadlines for any policy.
A DESIGN is acceptable on a set of conditions if it passes every run that is NOT provably infeasible (primary), and its raw pass rate over all runs is reported (secondary). Infeasible runs are reported, never dropped silently.
Original initial-wait-only pass rate is reported beside each strict result.

## 5. Designs and cost (hypothetical)
Search space (180 designs): chargers {6, 8, 10, 12}; pads {4, 6, 8, 10, 12}; grid MW {4, 6, 8}; storage (MWh, discharge MW) in {(0,0), (2,2), (3,2)}.
Cost = per-unit coefficients from `CostModel` defaults (charger 1.0, grid MW 10.0, storage MWh 6.0, discharge MW 2.0, pad 0.5): HYPOTHETICAL, not prices. Sensitivity: a second weighting emphasising grid (grid 20) and a third emphasising pads (pad 3.0); the report shows whether the cheapest acceptable design changes.

## 6. Methods and comparisons
- Q1: baseline (8 chargers, 6 MW, 2 MWh/2 MW, 8 pads). Raise one resource at a time over its range; for each failing configuration relax each other resource alone to its maximum and record which relaxations restore acceptability (the binding set). Report whether the set changes as one resource grows.
- Q2: Sequential-A (pads, then chargers, then grid, then storage) and Sequential-B (storage, grid, chargers, pads); at each stage choose the cheapest value for that variable that is acceptable with all LATER variables at their maximum and earlier ones fixed; if none, take the maximum and flag. Joint = exhaustive over all 180 designs, cheapest acceptable. Each evaluated under fcfs and least_laxity. Compare cost, then validate each once.
- Q3: for every design, fcfs vs least_laxity vs joint_ll_edf on training; compare the number of acceptable designs and the minimum acceptable cost; validate once.
- Q4: MILP (HiGHS) with whole-charger binaries for instances of 8 aircraft; the question is only whether any schedule exists for the design; compare to which heuristics find one. Limit 30 s per instance; timeouts are reported as unknown, not as infeasible.
- Baselines: fcfs with the baseline design; "everything at maximum" design (12 chargers, 12 pads, 8 MW, 3 MWh, 2 MW).
- Reported with every result: runs, passes, strict vs original rule, interruptions, unmet energy, missed deadlines, worst delay, wall-clock cost, and a Wilson 95% interval for pass rates.

## 7. Falsification statements
- If the cheapest acceptable joint design costs the same as both sequential designs for every cost weighting, Q2's hypothesis (joint beats sequential) is not supported.
- If `joint_ll_edf` yields no more acceptable designs and no lower minimum cost than the better charging-only policy, Q3 is not supported.
- If single-relaxation binding sets never change as a resource is raised, Q1's migration hypothesis is not supported.
- Any condition class where no design in the space is acceptable is reported as infeasible within the space.

## 8. Not done / out of scope
Real arrival or aircraft data, real prices, electrical network limits, ramp rates, charger faults during a session, weather, noise, airspace, and OR-Tools CP-SAT (unavailable offline).

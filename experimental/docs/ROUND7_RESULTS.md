# Round 7 results: joint resource optimisation (SYNTHETIC; hypothetical cost units)

Date 2026-11-29. Protocol: `ROUND7_PREREGISTRATION.md` (SHA-256 stored in `innovation_lab/round7/round7_results.json`). Code: `innovation_lab/round7/round7_experiment.py`, `pareto_analysis.py`. Nothing here is a real saving, an engineering design, a price or a compliance finding.

## 1. Summary
1. **Raising one resource moved the bottleneck to another** (Q1 supported). At the baseline (8 chargers, 8 pads, 6 MW, 2 MWh/2 MW, FCFS) raising pads to 10 made the grid the binding resource (grid to 8 MW alone then restores acceptability); raising the grid to 8 MW made pads binding. Chargers beyond 10 added nothing.
2. **Joint vs sequential design was order-dependent, not a general win** (Q2 partly supported). Choosing pads first matched the joint optimum in every case. Choosing storage first cost more under least-laxity scheduling (109 vs 95 hypothetical units, +14.7%; +21.9% with a grid-heavy weighting, +11.7% pad-heavy) and equalled it under FCFS.
3. **A scheduling policy that couples pad admission and charging did not help** (Q3 not supported). `joint_ll_edf` produced exactly the same set of 18 acceptable designs and the same minimum cost as least-laxity with first-come admission. (Both beat FCFS: 18 vs 12 acceptable designs, minimum 95 vs 109.)
4. **Designs accepted on the training conditions did not hold on genuinely new conditions.** On the 24 untouched validation conditions (new levels of every parameter, 20 new seeds) the cheapest accepted designs passed 92.1-93.3% of the runs not proven infeasible (Wilson 95%: 89.3-95.2%), not 100%. Only the all-maximum design (12 chargers, 12 pads, 8 MW, 3 MWh/2 MW) passed all 480 (95% lower bound 99.2%), at a hypothetical cost of 120 vs 95.
5. **Heuristics matched the exact solver on all 48 small instances** (Q4): no instance where the MILP found a schedule and every heuristic failed. The first, pre-registered 8-aircraft set was non-discriminating (24/24 feasible, all heuristics pass); a post-hoc 12-aircraft set (declared as post-hoc) gave 8 feasible and 16 infeasible and the heuristics agreed with the MILP on every one.

## 2. Setup actually run
Model and criteria as pre-registered: strict rule (all complete, initial wait <= 45, completion delay <= 45, last completion <= 300 min). 180 designs x 3 policies x 36 training conditions x 10 seeds = 194,400 runs in 79 s (about 0.4 ms per run). No training condition was provably infeasible even for the all-maximum energy resources, so no training run was excluded; on validation, runs provably infeasible for the resources of the design (2 of 480 for the 2 MWh/8 MW designs, 40 of 480 for the baseline design) are excluded from the primary rate and reported in the JSON. Every run conserved energy (max error < 1e-6 kWh) and had zero state-of-charge and power violations.

## 3. Q1 congestion migration (training, FCFS, around the baseline; share of non-infeasible runs passing)
Pads 4: 0.0 (no single relaxation fixes it); 6: 0.548; 8: 0.879; 10: 0.949 (grid fixes it); 12: 0.952 (grid fixes it). Chargers 6: 0.720; 8: 0.879; 10: 0.896; 12: 0.896. Grid 4/6/8 MW: 0.855 / 0.879 / 0.931 (pads fixes it at 8 MW). Storage none / 2 MWh / 3 MWh: 0.809 / 0.879 / 0.922. "Fixes" means relaxing that one resource to its maximum makes the design acceptable. Least-laxity rows are in the JSON.

## 4. Q2/Q3 minimum acceptable designs (training; hypothetical cost)
| Policy | acceptable designs | cheapest (default weights) | cost | grid-heavy | pad-heavy |
|---|---|---|---|---|---|
| fcfs | 12 / 180 | 8 chargers, 10 pads, 8 MW, 2 MWh/2 MW | 109 | 189 | 134 |
| least_laxity | 18 / 180 | 8 chargers, 10 pads, 6 MW, 3 MWh/2 MW | 95 | 155 | 120 |
| joint_ll_edf | 18 / 180 (same set) | same | 95 | 155 | 120 |
Under all three weightings the cheapest design did not change, so the ranking is insensitive to these three weightings; the coefficients themselves are placeholders. The Pareto fronts over (cost, pass rate, worst delay) are in `round7_pareto.json` (25-29 points per policy and weighting); choosing a point on the front is a stakeholder decision and is not computed here.

## 5. Validation (once per design and policy, ledger-guarded)
| design (policy) | hypothetical cost | passes / non-infeasible runs | Wilson 95% | original initial-wait-only |
|---|---|---|---|---|
| joint / pads-first, least laxity: 8ch, 10 pads, 6 MW, 3 MWh/2 MW | 95 | 448 / 480 | 90.7-95.2% | 99.6% |
| FCFS cheapest: 8ch, 10 pads, 8 MW, 2 MWh/2 MW | 109 | 440 / 478 | 89.3-94.2% | 91.9% |
| storage-first (least laxity): 8ch, 10 pads, 8 MW, 2 MWh/2 MW | 109 | 440 / 478 | 89.3-94.2% | 97.1% |
| baseline FCFS: 8ch, 8 pads, 6 MW, 2 MWh/2 MW | 88 | 391 / 440 | 85.6-91.5% | 83.5% |
| all-maximum FCFS or joint | 120 | 480 / 480 | 99.2-100% | 100% |
The original metric overstates least-laxity designs (99.6% vs 93.3% strict) because it ignores interruptions.

## 6. Computational cost
Whole training stage 79 s on one core; policy decision time under 1 ms per run. MILP: 48 instances, each solved in at most 1.1 s (limit 25-30 s); no `unknown` outcomes.

## 7. Limits (read before quoting any number)
- OR-Tools CP-SAT was **not** run: it cannot be installed in this offline environment. The exact method is a MILP (scipy/HiGHS) in a model that lets aircraft wait off the pad and uses divisible power with whole-charger binaries; "infeasible" is within that model.
- Heuristics were only compared with the MILP on 8- and 12-aircraft instances; nothing is shown for 24 aircraft.
- Joint scheduling here means deadline-ordered pad admission plus least-laxity charging only; no richer coupled optimiser (e.g. rolling-horizon MILP) was built.
- The validation set is new in every parameter level, but it is drawn from the same generator family; the 24 conditions include harder ones (3 lost chargers, 15% grid remaining) and easier ones (8-minute intervals).
- Hypothetical cost coefficients; no real prices, no operating cost, no electrical network, no ramp rates, no weather, no demand data.
- Pass rates are counts with Wilson intervals; seeds are independent but conditions within a design are not independent samples of a population.
- **Engine fix during this round:** with aircraft energies that are not whole 5-minute steps (200, 300 kWh) the last step used to charge full power and over-count energy (up to 425 kWh per run). The engine now throttles the last step; two regression tests were added. Earlier rounds are unaffected: they used 250 kWh (whole steps) or dt = 1 min with varied energy (384 paired comparisons of old and new engine: 0 differences).

## 8. Reproduce
    python3 round7/round7_experiment.py train      # about 80 s
    python3 round7/round7_experiment.py milp        # needs scipy
    python3 round7/round7_experiment.py milp_hard   # post-hoc set
    python3 round7/round7_experiment.py validate    # refuses a second run (validation_used.json)
    python3 round7/pareto_analysis.py

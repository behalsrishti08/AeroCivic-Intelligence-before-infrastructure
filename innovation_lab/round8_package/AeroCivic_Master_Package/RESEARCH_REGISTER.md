# Research register | evidence and decision gates
All experiments are synthetic. Original JSON and code are the authoritative records; earlier conversational summaries are not authoritative. Counts refer to recorded executions, not newly rerun experiments. Do not add counts across incompatible experiment types and call them independent samples.

| Round | Artifact prefix | Finding and product implication |
|---|---|---|
| 1 | aerocivic_experiments / aerocivic_experiment_results | Genesis resource enumeration, Council structured claim fixture, Ripple ideal energy balance, deterministic queue, event fixture. Not actual LLM debate or digital twin. Genesis lacks delivered-energy constraint. |
| 2 | aerocivic_round2 | 2,772 simulations; 7 chargers/4 MW/2 MWh candidate reduced stressed worst wait 75→30 min vs 8/4/0 reference. |
| 3 | aerocivic_round3 | 9,000 runs across stress combinations; use stored rows for breaking-point analysis, no interpolation or probabilistic interpretation. |
| 4 | aerocivic_round4 | 81,000 screening + 1,080 held-out runs; local search can stall; frontier 8 chargers/8 MW/2 MWh, fixed 1 MW discharge. |
| 5 | aerocivic_round5 | 219,240 runs; variable discharge power. Frontier 8/4/3/2 and 8/7/2/2 (chargers/grid MW/storage MWh/discharge MW), each 1,080/1,080 held-out passes. |
| 6–7 | Missing here | Reported coupled pad/charger experiments, infeasibility, bottleneck migration, exact-solver comparisons, negative joint scheduling results. Recover original files and validate in repository before claiming. |
| 8A | aerocivic_round8 | 12,000 training + 7,000 evaluation; immediate dispatch 121/500 passes vs RL average 103/500. |
| 8B | aerocivic_round8b | 22,500 training + 13,000 evaluation; reserve-aware 298/500 vs immediate 293/500; RL underperformed, even zero battery penalty. |
| 8C | aerocivic_round8c | 200 LP solves + 600 conventional runs. Perfect-foresight relaxed turnaround bound 45.587 vs immediate 46.777 min held-out; ~2.54% headroom. Not executable schedule or causal optimizer. |
| 8D | aerocivic_round8d | 10,500 training + 8,000 evaluation; heterogeneous energy/deadlines; EDF 90.08% vs FCFS 82.90% on time, RL ~87.13%. |
| 8E | aerocivic_round8e | 1,800 training + 3,600 evaluation; compact DQN (12→32→8, 680 parameters); EDF 90.75%, hybrid 90.25%, DQN ~87.22%. |
| 8F | aerocivic_round8f | 768 design-policy combinations, 30,720 screening + 6,400 validation. Smaller storage candidate meets aggregate targets, not equal performance. |
| 8G | aerocivic_round8g | 12,000 runs, 3,000 paired scenarios; 2,000 bootstrap resamples seed 13; EDF improves on-time completion but smaller storage loses reliability. |

Round 8 total: 128,320 recorded training/evaluation/simulation/optimization operations, including 200 LP solves; not unique independent scenarios. No paid inference in these scripts.

## 8F/8G decision
A = 8 chargers, 4 MW grid, 2 MWh storage, 2 MW discharge, FCFS. B = same with EDF. C = 1 MWh/1 MW with FCFS. D = same smaller equipment with EDF. 8F aggregate targets: ≥90% on time, ≤50 min average turnaround, 24 completed. 8G applies these to each scenario (24 aircraft implies at least 22 on time). All are illustrative thresholds.

| Stress | A pass % | B pass % | C pass % | D pass % | D−C on-time pp (95% CI) |
|---|---:|---:|---:|---:|---:|
| fresh | 88.6 | 96.2 | 58.8 | 74.8 | 6.72 (6.12, 7.31) |
| shifted | 69.2 | 81.8 | 43.8 | 58.8 | 6.95 (6.34, 7.55) |
| depleted | 55.6 | 69.0 | 36.2 | 55.0 | 6.40 (5.82, 7.03) |
| charger_failure | 89.8 | 97.0 | 58.4 | 79.0 | 6.71 (6.14, 7.32) |
| burst | 8.0 | 34.6 | 1.2 | 8.4 | 13.25 (12.34, 14.18) |
| combined | 1.6 | 10.8 | 0.0 | 2.2 | 10.07 (9.23, 10.93) |

The smaller configuration is not a recommendation: fresh D passes 74.8% vs A 88.6%; combined D passes 2.2%. Operational improvement B is a stronger candidate but still fails most combined scenarios. Report paired differences, not universal guarantees. The intervals are unadjusted and conditional on synthetic distributions. Lower storage use is not cost or lifetime savings. On-time charging is not actual departure readiness certification.

## Model limitations and audit tasks
Five-minute discrete slots, ideal battery, no recharge between outages, no degradation, no switching cost, synthetic demand and deadlines, no pad coupling in 8F/G. Early wait metric measures first admission; horizon-censored unfinished jobs require explicit reporting. Round 8C relaxation and rounding correction must be independently checked before using as a production bound. RL policies select heuristics/dispatch modes rather than direct aircraft control. No rolling-horizon causal solver comparison or expert/physical validation. Verify seeds and terminal handling, units, conservation and action feasibility. Keep results for failed alternatives. Future work: continuous charging, realistic equipment constraints, causal optimization, independent physical validation. Do not spend release time on larger RL models unless evidence justifies it.

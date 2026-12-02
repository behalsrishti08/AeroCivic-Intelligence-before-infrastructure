# Round 6: can causal scheduling meet the Round 5 targets with 4 MW and 2 MWh?

Date 2026-11-29. SYNTHETIC research prototype. Not an engineering, electrical, aviation or regulatory result, not a cost saving, not an equipment recommendation.

## 1. Answer
**No, not as stated, and for 3 of the 54 disruption conditions no scheduling policy can do it.** The hypothesis (same targets as Round 5, 4 MW grid, 2 MWh storage, strict per-aircraft rule) fails in two separable ways:
1. **Provable infeasibility.** In 3 of 54 conditions (arrival interval 4 min, grid remaining 25%, disruption 120 min, with 0/1/2 chargers lost) 4 MW + 2 MWh cannot deliver all 6,000 kWh inside the strict deadlines, for any policy. **CORRECTION (independent audit, `audit/prove_infeasibility.py`):** my first summary said the shortfall was "exactly 250 kWh, one aircraft". That was the Round 6 max-flow value for seed 0 only, and that relaxation (5-minute slots that may partly overlap an aircraft's window) is looser than necessary. A tighter, 1-minute closed-form bound, confirmed by a separate LP solved with HiGHS, gives a shortfall of **400-800 kWh depending on seed (1.6 to 3.2 aircraft)**; the Round 6 values were 208-583 kWh. Both are valid proofs of infeasibility; the tighter one is the more accurate statement. See section 7.
2. **On the other 51 conditions, one causal policy does pass.** Least-laxity (8 chargers, 4 MW grid, 2 MWh) passes all 51 on the training seeds and, unchanged, all 1,020 runs of the untouched validation seeds (strict rule, worst completion delay 45 min, 0 energy-conservation or state-of-charge violations).

Overall on validation (all 54 conditions x 20 seeds = 1,080 runs): original rule 1,023/1,080, strict 1,020/1,080; the 60 failures are exactly the three provably infeasible conditions.

## 2. Protocol (what was fixed when)
- Identical scenarios and seeds for every policy; training seeds for search, a separate validation seed set (20 seeds, never used for selection; `validation_used.json` records exactly what was run), a separate out-of-distribution set.
- Policies must be causal (no future knowledge) except the labelled `oracle_battery_upper_bound`.
- 8 policies pre-registered: FCFS, least laxity, earliest deadline, adaptive share, predictive battery 60/120/240 min, oracle battery. **They produced no finalist on training seeds** (best 510/540).
- **POST-HOC AMENDMENT (disclosed):** after that null result, four deadline-aware fractional policies were added (edf_fractional, just_in_time, and 100 kW-minimum-rate variants), because the energy bound showed energy alone did not rule the targets out. They were added looking only at training results; validation seeds were untouched. Treat them as exploratory. None became a finalist either.
- Selection of what to validate came from training only (`validation.selected_from = "training only"`).
- Training: 12 policies x 20 designs x 54 conditions x 10 seeds = 129,600 runs. Best training pass counts (of 540, strict): FCFS 504, least laxity 510 (7 chargers), earliest deadline 504, adaptive share 502, predictive 60/120 min 504, predictive 240 min 423, oracle battery 504, just-in-time 383. The 504 plateau = 540 minus the 36 infeasible-condition runs; the policies are not distinguishing themselves there.
- Every run checks energy conservation (max error 6.4e-12 kWh), battery state-of-charge, and power limits: 0 violations.

## 3. Findings
| Finding | Evidence |
|---|---|
| Predictive or perfect-information battery dispatch added nothing at the tested settings | oracle upper bound = FCFS = 504/540 |
| The original pass rule can be satisfied by starving everyone with a trickle | diagnostic, 24 chargers/4 MW: trickle-start passes 540/540 original but 495/540 strict, worst completion delay 70 min; FCFS 498/540 strict |
| Policy ranking out of distribution is not settled here | e.g. soc50: FCFS 447/540, 7-charger least laxity 450/540 strict (453 original); I have not audited every perturbation, see `ood` in the JSON |
| Pad limits, unmodelled in Rounds 1-5, bind | FCFS, 10 min turnaround, Round 5B design: 0/540 pass with 2-4 pads, 90/540 with 5 pads; the table in the JSON continues to higher pad counts |
| "Joint pad + charger scheduling" | **not implemented**; only FCFS with pads was run. Do not claim it was compared |

## 4. Out-of-distribution (7 perturbations, seeds 300..309, selected configuration not retuned)
soc50 (50% initial charge), eff90 (90% battery efficiency), reserve20, lost3 (three chargers lost), surge (heavier demand), severe (grid 0-10%), and a "realistic" bundle. Exact counts are in `round6_results.json -> ood.rows`. Round 5 sensitivity numbers for the original designs are in `EXPERIMENT_REPRODUCTION.md`. The Rounds 1-5 sensitivity table shows the 4 MW design is most exposed to battery assumptions; I did not separately verify that statement for every Round 6 policy.

## 5. What this does and does not support
Supports: for these synthetic conditions, scheduling changes who is delayed but not the energy available; the binding constraint on the small-grid design is energy during the disruption, and a lossless full battery.
Does not support: that 4 MW suffices in any real facility; any statement about equipment cost; any claim beyond one aircraft class, one disruption per scenario, whole-charger granularity, a 5-minute step, and no pad, electrical-network or ramp-rate modelling.
Residual limits: pass counts only, no confidence intervals; 20 validation seeds with the same 54 conditions as training (arrival jitter generalisation only); least-laxity ties to 51 conditions that are easy for several policies.

## 6. Reproduce
    python3 -m unittest discover -s round6 -p "test_round6.py"      # 8 tests
    python3 round6/round6_experiment.py                               # long; writes round6_results.json
Files: `round6/round6_experiment.py`, `round6_results.json`, `validation_used.json`, `test_round6.py`; engine in `engine/sim_engine.py` (22 tests).

## 7. Independent verification of the infeasibility proof
Script: `audit/prove_infeasibility.py`; results `audit/infeasibility_proof.json`. Three unrelated computations agree on feasibility; two (closed form and LP) agree on the value for all 10 seeds.
**Setting (what the proof needs):** 24 aircraft x 250 kWh = 6,000 kWh; each aircraft takes at most 500 kW, only after arrival and only until its deadline d_i = a_i + 30 + 45 min (strict rule: completion delay <= 45 min beyond the ideal 30-minute charge); arrival i = max(0, 4i + jitter in {-5,0,5}); grid 4 MW normally and 1 MW (25%) during [30, 150) min; battery 2 MWh usable (state of charge 100%, no reserve, efficiency 1), discharge <= 2 MW and only during the disruption; chargers >= 24 so the charger count never binds (best case for any policy).
**Closed-form bound (hand-checkable):** energy delivered <= sum over minutes of min(grid power, 500 kW x number of open aircraft windows)/60, plus min(2,000 kWh, the same minute-by-minute room for battery power). For the jitter-free arrivals (a_i = 4i) this gives 5,441.7 kWh against 6,000 required, so at least 558.3 kWh is undeliverable. The reasons are visible in the arithmetic: only about 1,067 kWh of the 2,000 kWh the 4 MW grid could supply in the first 30 minutes can be used because only 8 aircraft have arrived by then and each takes at most 500 kW; the disruption grid supplies 1 MW; the battery adds at most 2,000 kWh; the last aircraft arrives at ~92 min and must finish by ~167 min.
**Seeds 0-9 (jittered arrivals):** required 6,000; closed-form = LP bound 5,200-5,600 kWh (shortfall 400.0-800.0); Round 6 max-flow 5,416.7-5,791.7 (shortfall 208.3-583.3). The two agree that every seed is infeasible.
**What would change it (necessary-condition sweep, seed 0, not a recommendation):** the relaxation bound reaches 6,000 kWh when the allowed completion delay is raised to 55 min (it is 5,775 at 50 min) or storage to 2.5 MWh (5,775 at 2.25 MWh). Reaching the bound only means the relaxation no longer *rules it out*; it does not show any real policy achieves it.
**Proven vs not found:** "infeasible" above is proven for the stated rule and parameters. Cases where a policy merely failed (e.g. FCFS at 504/540) are failures to find a solution, not proofs.
**Not covered by the proof:** other aircraft energies, soc0 < 1, other storage sizes, relaxed deadlines, equipment failures beyond those conditions, and the 51 other conditions (where feasibility is shown constructively by least laxity, not by proof).

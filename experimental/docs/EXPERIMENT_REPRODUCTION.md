# Independent reproduction and audit of Rounds 1-5

Date 2026-11-29. Status: SYNTHETIC research prototypes. Nothing here is a validated engineering, electrical, aviation or regulatory result, and nothing is a financial saving or an equipment recommendation.

## 1. Verdict in six lines
1. **All five original artifacts reproduce exactly.** Every supplied JSON is byte-identical to the output of its script (Round 1 compared as parsed JSON). Hashes match `SHA256SUMS.txt`.
2. **All reported counts are right** (165/42/9; 63 x 22 = 2,772; 9,000; 82,080; 219,240; 75 feasible; two frontier designs; 1,080 held-out runs each).
3. **An independently written engine agrees with the original simulator on all 216,000 Round 5 search runs** (completion, initial wait, finish time, pass/fail): 0 mismatches.
4. **The Round 5 result "8 chargers, 4 MW grid, 3 MWh storage, 2 MW discharge passes 540/540 search and 1,080/1,080 held-out tests" is reproduced.** It is true under the original pass rule. That rule only measures each aircraft's *initial* wait, not interruptions. Under a stricter rule (every aircraft's completion delay <= 45 min) Round 5A fails 3/540 search runs and 12/1,080 held-out runs (worst delay 48 and 52 min). Round 5B (8 chargers, 7 MW, 2 MWh, 2 MW) passes the strict rule on every run.
5. **The 4 MW alternative is fragile to the battery assumptions.** It needs a full, lossless, fully usable battery. At 90% discharge efficiency Round 5A passes 513/540 runs; at 50% initial charge 468/540; under a "realistic" bundle 501/540. The 8 MW Round 4 design passes all of these.
6. **The held-out set is not independent in the way the word suggests.** Different random seeds, same 54 disruption conditions, same generator, disruption always starting at minute 30.

## 2. What I ran (commands, from `innovation_lab/`)
    sha256sum -c rounds1_5/SHA256SUMS.txt                      # 10 of 10 OK
    python3 audit/audit_rounds.py repro                          # runs the originals from a temporary copy, compares with the supplied JSON
    python3 audit/audit_rounds.py counts | pareto | holdout | interruptions
    python3 audit/audit_rounds.py sensitivity [names]           # 15 pre-registered perturbations, seeds 300..309
    python3 -m unittest discover -s engine -p "test_engine.py"  # 22 tests
The originals live unchanged in `innovation_lab/rounds1_5/` (a README there says not to edit them). Results: `audit/audit_results.json`.
Round 3's "refined failure-boundary search" was not part of the handoff (the README says so) and is **not reproduced**.

## 3. Reproduction table
| Round | Reported | Reproduced | Notes |
|---|---|---|---|
| 1 | 165 candidates, 42 match, 9 Pareto, queue 110/25/0/0 min | identical | `candidates` is a hard-coded constant, equal to the true product size 5x11x3 = 165 |
| 2 | 63 designs, 22 patterns, 2,772 runs, 4 passing | byte-identical | the "burst" pattern has 30 arrivals, the others 24. Frontier recomputed independently: (7 chargers, 4 MW, 2 MWh) |
| 3 | 3 designs x 300 combinations x 10 seeds = 9,000 runs | byte-identical | |
| 4 | 150 candidates, 81,000 + 1,080 = 82,080 runs, 9 feasible, frontier (8, 8, 2) | byte-identical | local repair from (7,4,2) stalls; exhaustive search finds (8,8,2): reproduced |
| 5 | 400 candidates, 219,240 runs, 75 feasible, 2 frontier, 1,080 held-out each | byte-identical | 219,240 = (400 + 2) x 540 + 2 x 1,080 (the two extra designs are the original and the Round 4 design) |

Pareto recheck with separately written dominance code: Round 1 (9), Round 2 (1), Round 4 (1), Round 5 (2) all match. Round 5 feasible designs by charger count: 6 -> 0, 7 -> 0, 8 -> 25, 9 -> 25, 10 -> 25 (inside the searched space).

## 4. Audit findings
| # | Finding | Severity | Evidence |
|---|---|---|---|
| F1 | The pass rule counts only **initial** wait. An aircraft can start charging, be paused, and finish late without affecting it. | High | Round 5A: 77/540 search runs and 167/1,080 held-out runs interrupt at least one aircraft (up to 4); worst completion delay 48/52 min vs the 45 threshold. 5A fails the strict rule 3/540 and 12/1,080; 5B 0 |
| F2 | When capacity drops, the aircraft admitted **last** are paused first; paused aircraft resume instantly with no cost. | Medium | code (`active[:served]` order) and engine behaviour |
| F3 | Held-out validation uses new seeds but the **same 54 conditions** and generator. It tests arrival-jitter generalisation only. | High | 30 distinct training patterns vs 60 held-out, 0 shared; disruption start fixed at 30 min; no condition outside intervals 4-6, grid remaining .25-.75, duration 60/120 |
| F4 | Search-space edges: grid 4-7 MW, so "4 MW" is the lowest tested value, not a found minimum. Discharge 1-4 MW, storage 0-4 MWh, chargers 6-10. | Medium | code |
| F5 | Battery model: starts 100% full, no recharge, no efficiency loss, no reserve, no degradation; one disruption at a fixed time; whole 500 kW chargers only. | High | code; see sensitivity |
| F6 | Time step 5 min. Arrivals at intervals 3, 4, 6, 7 are off the 5-minute grid and are admitted at the next step (up to 4 min added to the measured wait). | Low | code; dt = 1 min test below |
| F7 | The energy assertion (`energy == 6000`) only checks the total delivered, which is true by construction. It does not check grid + battery = delivered. | Low | the engine checks it every run: max error 4e-12 kWh, 0 state-of-charge violations |
| F8 | Round 1's "key discovery" is correct and explainable: `peak_mw = chargers x 0.5 x utilization`, so lowering utilisation always lowers peak at no cost; the 9 Pareto points are all utilisation 0.5. Utilisation is a free variable, not a design choice. | Info | recomputed |
| F9 | My own round-2 lab result (6 chargers = 8 chargers) is true only for perfectly regular arrivals; with random arrivals the mean p95 wait is 15.5 min at 6 chargers and 4.2 at 8. Preserved as a correction to the deterministic Round 1 conclusion. | Info | `innovation_lab/README.md` |
| F10 | Statistics: pass counts only (10 search seeds, 20 held-out). "All runs pass" is a maximum-statistic and carries no confidence interval. | Medium | design |

## 5. Does the conclusion survive more realistic assumptions? (pre-registered perturbations)
Perturbations were fixed in the script docstring before any result was seen. 75 designs that passed the original search, seeds 300..309, 54 conditions (or the stated replacement), original FCFS policy. "Survive" = passes every run. Round 5A = (8 ch, 4 MW, 3 MWh, 2 MW), 5B = (8, 7, 2, 2); numbers are passed runs out of the run count.
| Perturbation | Survive (of 75) | 5A | 5B | 5A worst delay (min) | Round 4 (8 MW) |
|---|---|---|---|---|---|
| time step 1 min | 75 | 540/540 | 540/540 | 39 | 540/540 |
| aircraft energy 200/250/300 kWh | 75 | 540/540 | 540/540 | 40 | 540/540 |
| disruption start 0 / 60 / 120 / 240 min | 75 each | 540/540 | 540/540 | 41 / 24 / 11 / 11 | 540/540 |
| duration 180 / 240 min | 75 (72 strict) | 540/540 (534 strict) | 540/540 | 48 | 540/540 |
| battery efficiency 0.9 | 67 | 513/540 | 540/540 | 58 | 540/540 |
| battery efficiency 0.8 | 54 | 507/540 | 527/540 | 69 | 540/540 |
| 20% storage reserve | 54 | 507/540 | 527/540 | 69 | 540/540 |
| initial charge 50% | **11** | 468/540 | 506/540 | 82 | 537/540 |
| three chargers lost | 50 (48 strict) | 171/180 | 171/180 | 48 | 171/180 |
| heavier demand (arrivals every 2-3 min) | **19** (18 strict) | 240/360 | 258/360 | 61 | 240/360 |
| grid remaining 0% or 10% | **0** | 225/360 | 180/360 | 87 | 102/360 |
| "realistic" bundle (dt 1, eff 0.9, 10% reserve, 90% charge, variable energy) | 45 | 501/540 | 525/540 | 69 | 540/540 |
Reading: time step, disruption timing, duration and aircraft-energy variability did not break any of the 75 designs in the tested ranges. Battery assumptions, demand above the searched range, severe grid loss and charger loss do. A design that leans on the battery (5A) loses the most; the design with more grid (Round 4) is the least sensitive. No tested design survives a grid that is nearly gone. Disruptions that start after the arrival wave (120/240 min) are not stress tests; they are included because they were pre-registered.

## 6. What survives
- The computational claims (counts, passing sets, Pareto sets) are correct as stated.
- "Local search can stall; an incomplete design space can hide cheaper solutions" is supported (Round 4 to Round 5).
- "Round 5A uses half the nominal grid capacity of Round 4" is arithmetic (4 vs 8 MW), true only with 3 MWh storage and 2 MW discharge, and only under the initial-wait rule and the full-lossless-battery assumptions. It is **not** a verified cost saving.
## 7. What does not survive as stated
- "Passes all tests" for 5A: not under per-aircraft completion delay (F1).
- Any statement that held-out testing validates the design beyond arrival-timing jitter (F3).
- Treating 4 MW as a minimum (F4).

## 8. Limits
Synthetic inputs, one aircraft class (250 kWh, 500 kW), one disruption per scenario, no real arrival or aircraft data, no equipment failures during charging, no pads (see Round 6 diagnostics), no electrical network, no cost model. Whole-charger granularity. These are exploration tools, not a digital twin.

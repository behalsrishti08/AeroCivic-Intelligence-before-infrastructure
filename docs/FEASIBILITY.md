# Bounded feasibility search (SunTrax-style scenario: 250 kWh, 500 kW chargers, 2.5 MW assumed grid)
Method: (1) closed-form necessary capacity under the frozen pad-occupancy model (`experimental/scripts/feasibility_search.py`, `counterfactual.throughput_bounds`); (2) simulate only candidates that pass step 1, on training conditions with fresh seeds 300-304 (not used for discovery, not held-out). Acceptance rule unchanged; v1 and v2 both shown (identical here).

| Arrivals | Needed (pads / chargers / grid) | Permitted search space | Verdict |
|---|---|---|---|
| every 6 min (10/h) | 7 / 5 / 2.5 MW | up to 4 pads, 4 chargers | **Impossible** in the permitted space: pad time (30 min charge + 10 turnaround) caps each pad at 1.5 aircraft/h. No simulation run. |
| every 12 min (5/h) | 4 / 3 / 1.25 MW | within space | Feasible on a normal day; survivors simulated |

Simulated survivors (fresh seeds, 90 runs each): 4 pads/3 chargers 36/90; 4/4 40/90 (normal day 10/10, outages 30/80); 4/4 + 750 kW / 1,500 kWh storage 74/90 (outages 64/80, worst delay 76 min vs 45 min limit). **No configuration qualified.** Search stopped by design.

Failure boundary: capacity is sufficient on a normal day; grid outages (25-50% supply for 60-120 min) are what fails. Storage closes most but not all of the gap. Next investigations: a larger storage/discharge rating or a lower outage-depth assumption (needs utility data), a charging-order rule for outages, and real turnaround timing (E1). Nothing here validates any design; held-out ledger not used.

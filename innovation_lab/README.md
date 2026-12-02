# AeroCivic Innovation Lab, round 2 (isolated, free, offline)
Not part of the product: not imported by any server, not copied into the Docker image, no model calls. SYNTHETIC inputs (24 arrivals, 5 min apart, 30 min x 500 kW per charge). I re-implemented the round-1 queue model from its written description (I did not have its script); the tests confirm it reproduces the round-1 waits (2/4/6/8 chargers: avg 110/25/0/0 min).

Run: `python3 innovation_lab/unified_experiment.py` ; tests: `python3 -m unittest discover -s innovation_lab -p "test_unified_experiment.py"`.

What it joins: pad and charger counts (generated, 7 x 11), grid capacity as a design variable (5 levels), FCFS queue with pads+chargers held while charging, managed charging (concurrent chargers <= grid cap / 500 kW), 200 seeded random-arrival runs for p95 wait, and a simplified 2 h outage energy balance. 385 configurations; 128 meet "max wait <= 20 min and >= 4 pads" on the regular arrival pattern; 4 are Pareto-optimal.

Findings (synthetic):
1. With a 2 MW grid cap NO configuration meets the 20 min limit for this arrival pattern (it needs about 6 chargers at once = 3 MW). Charger count alone cannot fix a grid limit.
2. The round-1 claim "8 chargers add nothing over 6" is true only for perfectly regular arrivals. With random arrivals the mean p95 wait is 15.5 min at 6 chargers versus 4.2 min at 8. Regular-arrival results overstate how well small configurations perform.
3. Chargers beyond grid_cap / 500 kW add installed kW but no throughput.
4. The outage supply assumed (1 MW external + 2 MWh battery = 4 MWh) just covers the 3.6-3.9 MWh demand, so the outage axis does not separate the options; it needs tighter or varied outage assumptions before it means anything.

Limits: no real arrival data, aircraft energy needs, charger failures, battery power limits, losses, spatial layout or utility data. Not validated. Not a recommendation for any site. Next step if pursued: calibrate arrivals and energy per aircraft from SunTrax or operator data, vary outage parameters, then decide whether any of this belongs in the product (after release validation).

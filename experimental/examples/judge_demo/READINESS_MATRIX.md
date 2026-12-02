# Demo readiness matrix (verified build)

All executable missions: implementation **executable**; test status **pass** (tests/test_judge_demo.py: load fixture, independent expected formulas, one parameter change, reset, adversarial cases); execution mode **offline deterministic, no AI model**; browser-verified in Playwright (run, edit, reset, error).

| Mission | Title | Expected (independent) | Actual | Runtime (engine, ms) | Known limitations | Mode | Ready |
|---|---|---|---|---|---|---|---|
| ST01 | Baseline feasibility | pads bind 1.14/h; demand 13.33; grid 3.6; chargers 2.8; need 12/10/3.33 MW | Matches (tol 0.01) | 1424 | Closed-form is a necessary condition; reconstructed fixture inputs | offline | Yes |
| ST02 | Capacity disruption | grid 3.6 -> 2.4/h; binding stays pads | Matches | 3020 | Same | offline | Yes |
| ST03 | Investment prioritization | limit: base 1.14; +1 pad 2.27; +1 charger 1.14; +0.3 MW 1.14 | Matches | 6576 | Throughput only; no cost (ST12 proposed) | offline | Yes |
| ST05 | Failure investigation | 0 of 90 runs (18x5); search 4/4/2.9 vs need 12/10/3.33 | Matches | 1437 | 90 = runs of one configuration, not 90 configurations; simulation counts not independently derivable | offline | Yes |
| ST08 | Experimental validation | 3 proposals; E1 pad-occupancy hypothesis labelled untested | Matches | 1820 | Proposals only; not approved SunTrax experiments | offline | Yes |
| ST09 | Regulatory evidence gaps | 3 verified public facts; grid power etc. not stated | Matches | 21 | Fixture reviewed, not independently derived; facts captured 2026-12-02 | offline | Yes |
| FP01 | Affordable mobility ($30) | shuttle $8 / $24.67 gen; air $30 / $46.67; cab $62.50 / $78.50; best Shuttle | Matches | <5 | Synthetic fares; air/cab minutes are labelled assumptions | offline | Yes |
| FP02 | Shuttle vs air taxi | shuttle $24.67 vs air $46.67 (diff $22) | Matches | <5 | Equal assumed times => value of time does not change ranking | offline | Yes |
| FP06 | Air competitiveness | equal-cost air fare $8.00 (shuttle 50 min); $14.67 at 70 min | Matches | <5 | Air time assumed | offline | Yes |

## Not ready (proposed research questions, no result shown)
ST04, ST06, ST07, ST10, ST11, ST12, FP03, FP04, FP05, FP07, FP08, FP09, FP10, FP11, FP12.

## Not verified in this build
* Live Gemini behaviour (cloud shell cannot reach Vertex; run locally with your credentials).
* Original inputs of the previously reported SunTrax run (not stored; candidate set reproduces all reported outputs).
* Simulation pass counts are checked against a necessary-condition argument, not an independent simulator.

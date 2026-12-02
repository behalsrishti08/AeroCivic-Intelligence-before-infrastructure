# Judge demo dataset: data dictionary (v1.0.0)

All data is **synthetic or hypothetical**. No personal, student or private records. Nothing here is real SunTrax equipment, a real fare, a schedule or a validated service.

## Mission record (suntrax_missions.json, florida_poly_missions.json; schema: scenario_schema.json)
| Field | Meaning |
|---|---|
| id | ST01-ST12, FP01-FP12 |
| title, question, purpose | what the judge sees |
| category, scenario_label | library category; "Synthetic scenario" label shown in the UI |
| synthetic_data | always true |
| inputs[] | key, label, unit, default, min, max, step, **provenance** (where the default came from) |
| parameter_units | key -> unit |
| assumptions | model assumptions shown to the user |
| runner | which UI/engine path executes it (`none` = proposed, not executable) |
| supported_tools | existing endpoints/functions used (no new analytics) |
| expected_output_structure | the result fields a run must provide |
| expected_outcome_refs | key into expected_outcomes.json |
| evidence_references | sources or code locations |
| known_limitations | shown in the UI under the mission |
| implementation_status | `executable` or `proposed` |
| verification_status | `verified_by_acceptance_test` or `not_applicable_proposed` |
| execution_mode | `offline_deterministic` (no AI model) or `none` |
| reset_configuration | exact defaults restored by "Reset to default" |

## Parameters
| Key | Unit | Notes |
|---|---|---|
| pads, charging_units | count | engine range 1-24 |
| charger_kw | kW | 50-1500 |
| kwh_per_charge | kWh | 10-2000 |
| turnaround_min | min | 0-60 |
| grid_mw | MW | 0.1-50 (zero is rejected) |
| arrival_interval_min | min | 2-20; demand/h = 60 / interval |
| budget_usd | USD | out-of-pocket budget; eligibility uses fare + connection cost, **not** generalized cost |
| value_of_time | USD/h | generalized cost = fare + value of time x hours |
| shuttle_fare / shuttle_minutes | USD / min | synthetic example |
| air_fare | USD one way | flagship-question value ($30 one way) |
| cab_fare | USD one way | midpoint of the flagship question's $100-150 round trip, halved |

## Provenance classes
* **synthetic**: declared by us for the demo. * **labelled AeroCivic assumption**: door-to-door minutes for air taxi (50) and cab (48) from `lab/afford.py`. * **source-backed**: only the three SunTrax public statements captured 2026-12-02 (ST09).

## expected_outcomes.json
Each check is a Python expression over the mission inputs `p`, evaluated by the test **independently of the engine**. `independence`: `independent_formula` (closed-form arithmetic written separately from the engine), `independent_argument` (e.g. zero passing runs follow from capacity < demand), `reviewed_fixture` (a reviewed constant or rule, NOT an independent derivation, e.g. 18 conditions x 5 seeds, the engine's search-range rule, the three captured SunTrax facts). Simulation pass counts are not independently derivable; they are checked only against the necessary-condition argument.

## adversarial_cases.json
ADV01-ADV10. A case passes when the system correctly rejects, reports infeasibility or reports insufficient evidence. It says nothing about whether any real infrastructure is feasible.

## Reconstructed flagship fixture (important)
The previously reported results (13.33/h, 900 kW -> 3.6/h, 600 kW -> 2.4/h, pad capacity 1.14/h, 0 of 90) were **not stored with their inputs** in this repository. The SunTrax defaults here (1 pad, 2 chargers, 350 kW, 250 kWh, 10 min, 4.5 min, 0.9 MW) are a **declared candidate input set that reproduces all of those outputs through the current engine**. They are not proof of the original run's inputs; chargers (2) is the adapter default because it was not reported.

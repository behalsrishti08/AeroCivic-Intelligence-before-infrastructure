# AeroCivic Judge Demo Library (v1.0.0)

Open the product and press **Judge demo library** (bottom left). Pick **SunTrax** or **Florida Poly**, open a mission, edit any input, press **Investigate mission**, press **Reset to default** to restore the verified fixture.

* **9 executable missions**: ST01, ST02, ST03, ST05, ST08, ST09, FP01, FP02, FP06. Each calls an existing deterministic endpoint (`/api/lab/stress`, `/api/lab/mobility`, `/api/lab/journey_reversal`, `/api/lab/answer`) or the existing experiment planner. No analytics were duplicated; no AI model is used in this panel.
* **15 proposed research questions** (ST04, ST06, ST07, ST10-ST12, FP03-FP05, FP07-FP12) are listed and labelled; they show **no** result.
* Dataset: `suntrax_missions.json`, `florida_poly_missions.json`, `scenario_schema.json`, `expected_outcomes.json`, `adversarial_cases.json`, `data_dictionary.md`. Canonical copies live here; `bash experimental/scripts/sync_judge_demo.sh` copies the two mission files to `web/assets/judge_demo/` (the test fails if they differ).
* Tests: `python3 experimental/tests/test_judge_demo.py` (about 45 s, offline).
* Demo scripts: `DEMO_PATHS.md`. Readiness: `READINESS_MATRIX.md`. Offline fallback: `OFFLINE_FALLBACK.md`. Screenshots: `experimental/docs/judge_demo_screens/`.

A passing test means the software behaves as specified. It does not mean any SunTrax or Florida Poly infrastructure is feasible.

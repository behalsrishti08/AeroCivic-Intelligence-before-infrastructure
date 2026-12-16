# AeroCivic

Decision intelligence for Florida advanced air mobility (AAM) planning. AeroCivic helps a planner ask "what would it take to host a vertiport here, where does it break, and what do we still not know?" It combines a deterministic simulation and evidence engine with an optional Gemini (Vertex AI) layer that reads the question, chooses which tools to run, and writes a validated summary. **Every number comes from deterministic code; the model never produces results.**

> Status: hackathon prototype for the Florida Polytechnic "Cleared for Takeoff: AI for Florida's Skies" hackathon. Simulated results are not measurements, approvals or validated operations. On December 2, 2026, all four live Gemini planner calls succeeded through Vertex AI and LangGraph. Full public end-to-end live verification remains pending (see [Limitations](#limitations)).

**Public demo:** https://aerocivic-lab-uzlh6i2r3q-uc.a.run.app (Google Cloud Run, one instance). Capability status: the deterministic engines, simulations and the Judge Demo Library are live there. Guarded live Gemini mode is configured (daily budget $1.00, 150 requests per day, 10 per visitor per day, kill switch), but a model-written answer on the public site has not yet been verified end to end. Every answer labels whether the tool choice was made by Gemini or by the deterministic planner, and whether the summary was model-written. The regulatory evidence corpus is not bundled in the public deployment, so regulatory questions return an explicit evidence-unavailable gap and never invented citations.

## Try it in two minutes
1. Open the public demo and press **Judge demo library** (bottom left).
2. Run **ST01 Baseline feasibility** (SunTrax): pads bind at about 1.14 aircraft/h against about 13.3 arriving; 0 of 90 simulated runs meet the delay rule (18 conditions x 5 seeds, one configuration). Then **ST02** (grid power 0.9 to 0.6 MW) and **FP06** (when does air match the shuttle?).
3. Change an input and press **Reset to default**. Missions marked PROPOSED have no result by design.
4. Open the Ask panel, ask about SunTrax, and expand **Advanced** to see the recorded steps (node, tool, duration, hashes, whether a model was used).
Nine missions execute offline and deterministically with no AI model: ST01, ST02, ST03, ST05, ST08, ST09, FP01, FP02, FP06 (`experimental/examples/judge_demo/`).

## Use cases
- **SunTrax (Polk County):** a conceptual vertiport near the FDOT SunTrax test facility. Where do pads, chargers and power limit throughput? What evidence (e.g. Polk County regulatory documents) is missing? Which experiments would settle it?
- **Florida Poly affordability:** a secondary scenario on rider affordability for AAM trips (Explore workspace).

## Six workspaces
| Workspace | What you do |
|---|---|
| Explore | Map-first view of public layers and a location inspector (jurisdiction, captured documents, evidence gaps). |
| Design | Set pads, chargers, charger kW, kWh per aircraft, available power; see required vs provided power. |
| Investigate | Simulate busy periods and outages; constraint register shows which limit binds; before/after what-if. |
| Improve | Alternatives, rejection reasons, sensitivity, reversal thresholds, minimum infrastructure. |
| Understand | Document-style decision briefing; open any claim to see its evidence basis, assumptions, limitations. |
| Coordinate | Research Mission Studio (proposed experiments, exportable packet) and AI Mission Control (what actually ran). |

![Investigate at 600 kW](docs/evidence/studio_investigate_600.png)
![Design](docs/evidence/studio_design_900.png)
![Coordinate: Research Mission Studio](docs/evidence/studio_coordinate_studio.png)
![AI Mission Control](docs/evidence/studio_coordinate_control_ask.png)

## Two energy views (do not confuse them)
- **Simplified energy-only fixture (hypothetical):** 12 flights/h demand, 60 kWh per flight, 0.80 utilization. 900 kW supports 12 flights/h; 600 kW supports 8 flights/h (300 kW short).
- **Full simulator:** pads, chargers, power, arrivals and outages. In the verified SunTrax example, lowering power from 900 to 600 kW cuts the power limit from 3.6 to 2.4 aircraft/h while landing pads (1.1/h) still bind first.

## Architecture
Browser UI (vanilla JS, native SVG, Cesium map) -> Python lab server -> LangGraph investigator that calls deterministic tools (evidence search, FAA obstacle and geographic layers, stress simulator, decision analysis). A guarded Vertex AI analyzer (budget ledger, per-visitor and global quotas, circuit breaker, kill switch `AEROCIVIC_LIVE=0`) is the only model path. With the model off, a labelled offline planner runs the same tools.

## Evidence methodology
Answers cite page-level passages from captured public documents. Missing documents are reported as evidence gaps, never as "allowed". Each claim is labelled calculated, assumed or sourced. Experiments are generated from actual bottlenecks, evidence gaps and model limitations and are marked "proposed: not run, not approved".

## Setup
```
python3 experimental/lab_server.py --port 8091      # then open http://127.0.0.1:8091/
bash experimental/scripts/run_all_tests.sh         # offline tests: no network, no credentials, no spend
```
Live AI (optional, billable): see `docs/CLOUD_RECOVERY.md`, `docs/RELEASE_READINESS.md` and `deploy/lab_cloudrun_deploy.sh`. Never commit credentials; approval files are git-ignored.

## Limitations
- Inputs (pads, chargers, kW, kWh, power, arrivals) are hypothetical assumptions; results are simulations.
- Separate charging stands are not modelled (proposed experiment E1).
- No Polk County regulatory documents are captured.
- No experiment has been run or approved; nothing here claims regulatory approval, operational readiness or validation.
- Live Gemini planner smoke testing succeeded on December 2, 2026 (4/4 calls). The investigation identified an evidence coverage gap. Earlier HTTP 403 failures were provider billing-eligibility errors.
- The SunTrax scenario is a reconstructed fixture (1 pad, 2 chargers, 350 kW, 250 kWh, 10 min turnaround, 4.5 min arrival interval, 0.9 MW), not SunTrax telemetry. The throughput bounds are closed-form necessary conditions; the 90 runs are one configuration across 18 conditions and 5 seeds.
- Florida Poly fares are synthetic; air-taxi and cab journey times are labelled assumptions.
- The public deployment does not include the evidence corpus (`results/passages.jsonl`); regulatory answers there report an evidence gap.
- Public live Gemini mode is configured and budget-capped; end-to-end public verification of a model-written answer is pending. Live mode may use up to three Gemini tool-choice steps plus one synthesis call per question.

## Licensing, Intellectual Property & Commercial Partnerships

AeroCivic — Intelligence Before Infrastructure — is an evidence-grounded decision intelligence platform designed for advanced air mobility, infrastructure planning and public-sector innovation.

### Open-Source License

The publicly released components of AeroCivic are licensed under the Apache License, Version 2.0. See `LICENSE` for applicable terms and `NOTICE` for authorship and third-party attributions.

Third-party datasets, research publications and source documents remain subject to their respective ownership and licensing terms.

### Commercial Opportunities

AeroCivic welcomes opportunities for:

- Commercial partnerships and technology integration.
- Government and institutional pilot programs.
- Enterprise deployments and customized solutions.
- Research and development collaborations.
- Infrastructure planning and decision-support applications.

Future products, hosted services, proprietary extensions and enterprise capabilities may be offered under separate commercial terms.

### Brand and Intellectual Property

The Apache-2.0 license does not grant permission to use AeroCivic's name, logo or brand identity beyond the permissions expressly provided by the license or applicable law.

### Technology and Research

AeroCivic combines evidence-grounded computational models, geospatial intelligence, validated engineering methods and controlled AI-assisted reasoning. Technical methodology, dependencies and historical engineering documentation are maintained within the project documentation.

For commercial inquiries, licensing discussions and strategic partnerships, please contact the project authors.

# AeroCivic

Decision intelligence for Florida advanced air mobility (AAM) planning. AeroCivic helps a planner ask "what would it take to host a vertiport here, where does it break, and what do we still not know?" It combines a deterministic simulation and evidence engine with an optional Gemini (Vertex AI) layer that reads the question, chooses which tools to run, and writes a validated summary. **Every number comes from deterministic code; the model never produces results.**

> Status: hackathon prototype for the Florida Polytechnic "Cleared for Takeoff: AI for Florida's Skies" hackathon. Simulated results are not measurements, approvals or validated operations. On December 2, 2026, all four live Gemini planner calls succeeded through Vertex AI and LangGraph. Full public end-to-end live verification remains pending (see [Limitations](#limitations)).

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
- Public deployment: not yet available.

## License and attribution
Apache-2.0, see `LICENSE`. Authors and third-party material: see `NOTICE`. Source documents belong to their publishers. Code was written with AI assistance (Claude by Anthropic); runtime AI is Gemini on Vertex AI, limited to mission interpretation, tool choice and validated synthesis.

The earlier engineering-screening module README is preserved in `docs/ENGINEERING_SCREENING_README.md`.

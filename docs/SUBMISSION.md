# AeroCivic: submission notes

**What it is.** A six-workspace decision-intelligence lab for Florida advanced air mobility planning (Explore, Design, Investigate, Improve, Understand, Coordinate). Deterministic simulation and evidence tools produce every number; Gemini (Vertex AI) only reads the mission, chooses which tools to run, and writes a validated synthesis. Offline mode runs everything without a model and is labelled as such.

**Run locally (no network, no credentials, no spend).** `python3 experimental/lab_server.py --port 8091`, then open http://127.0.0.1:8091/ . Tests: `bash experimental/scripts/run_all_tests.sh`. Live AI is off unless `AEROCIVIC_LIVE=1` plus Vertex settings; `AEROCIVIC_LIVE=0` is the kill switch.

**License.** Apache-2.0 (`LICENSE`). Source documents belong to their publishers (see `NOTICE`, `aam_baseline/SOURCES.json`). `NOTICE` still has a TODO to confirm author names and year.

**AI attribution.** Code was written with Claude (Anthropic) assistance. Runtime AI is Gemini on Vertex AI, used only for mission interpretation, tool choice and validated synthesis; calculations, evidence and quotas are deterministic code.

**Known limitations.** Simulated results are not measurements, approvals or validated operations. Inputs (pads, chargers, kW, kWh, power, arrivals) are hypothetical assumptions. The 12 -> 8 flights/h energy fixture is a simplified, hypothetical illustration, separate from the full simulator (e.g. 3.6 -> 2.4 aircraft/h power limit). Separate charging stands are not modelled (experiment E1). No Polk County regulatory documents are captured (an evidence gap, not a finding). No experiment has been run or approved. Live Gemini has NOT yet passed a smoke test for this release (earlier attempts hit provider HTTP 403, billing eligibility). Public URL: not deployed yet.

**4-minute demo (all steps use working, verified features).**
1. (0:00) Landing: click the SunTrax example. Explore opens with the map; read the location inspector (Polk County documents missing = evidence gap).
2. (0:40) Design: set 1 pad, 2 chargers, 350 kW, 250 kWh, available power 900 kW. Point out "two different models".
3. (1:10) Investigate: run. Show the constraint register (pads bind first) and the 0/90 explanation.
4. (1:40) Set available power 600 kW, re-run. Before/after shows power limit 3.6 -> 2.4 aircraft/h; the fixture shows 12 -> 8 flights/h.
5. (2:10) Improve: rejection reasons, sensitivity, reversal thresholds, minimum infrastructure, next investigation.
6. (2:40) Understand: decision briefing; open a claim to inspect its evidence basis.
7. (3:00) Ask about this site: submit a question; open Coordinate > AI Mission Control to show interpretation, steps, tool rows and provenance (only after a verified live run is it genuine Gemini).
8. (3:30) Coordinate > Research Mission Studio: open E6 (power shortfall); Export research planning packet.

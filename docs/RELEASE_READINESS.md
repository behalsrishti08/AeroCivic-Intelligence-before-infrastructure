# Release readiness (2026-12-02, checkpoint after 1fd5c94). Nothing paid, deployed or billed.

## Verified in a browser on a restarted server (SunTrax, 1 pad, 2 chargers, 350 kW, 250 kWh, 2.5 MW)
2D/3D map toggle, Evidence Passport download (.md, 9,974 bytes), planning packet export (.md 78 KB), Investigate run, what-if (2 pads: 0/90 vs 0/90 met, worst delay 1,169 -> 564 min), planning dependency map (SVG), Cytoscape experiment graph (19 items, 20 links, 3 canvases), Replay, My projects reopen.
## Reproduced failure, fixed
Save project returned HTTP 400 after an investigation: the Investigate form keeps numbers as strings ("2.5") and the server accepts numbers or blank only. Fixed with a conversion (`stressForSave`); Save project is also reachable from the Export menu on every stage (the old button sat in a hidden panel). Verified HTTP 200 and reopen.
## Vendor assets
Vendored: Cesium, Cytoscape (with licences). Not vendored and not needed: ECharts, Lucide, web fonts (charts are native SVG; system fonts). No change made.
## Findings
- All-resource relief: for 4.5-min arrivals the closed-form need is 12 pads, 10 chargers, 3.33 MW; the permitted search bounds are 4 pads, 4 chargers, 5 MW. No candidate inside the bounds can pass; "not established" is correct and bounded, not a search failure.
- Jurisdiction vs topic evidence: not a retrieval bug. Documents are captured for Palm Beach only (1 document, 207 pages; matrix cells say AI extraction "unfinished" while keyword search still finds pages for every topic). Polk County (SunTrax), Orlando, Lakeland: no captured documents. The UI already labels the cell states (wb_core.js).
- Separate charging stands are not modelled (frozen engine: aircraft holds the pad while charging). Documented limitation; proposed extension E1 is in Coordinate.
## Deployment facts (read-only inspection)
- `deploy/cloudrun_deploy.sh` deploys the PRODUCTION service `aerocivic` (Vertex-enabled, global endpoint, gemini-3.5-flash-lite, daily cap USD 1, max 2 instances). `deploy/lab_cloudrun_deploy.sh` deploys the LAB workbench `aerocivic-lab` (the six-workspace UI) with NO Vertex settings, max 1 instance. Today the public service with live AI and the new workspace UI are different services. Decision needed: ship the lab UI as the public demo (offline engine, honest label) or wire Vertex into the lab image (not done).
- No `experimental/APPROVAL.json` exists. `gcloud` was not run from this environment, so billing, project and API state are unverified.
## Minimal live smoke test (needs your approval; paid)
Free first: `PROJECT_ID=<id> REGION=global bash deploy/preflight_vertex.sh` (read-only, no PING).
Then `experimental/APPROVAL.json` written by you (`{"approved_by":"<you>","stage":"S","max_usd":0.05,"date":"2026-12-02"}`), `export VERTEX_PROJECT=<id> VERTEX_LOCATION=global VERTEX_MODEL=gemini-3.5-flash-lite VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"`, `python3 experimental/scripts/live_smoke.py` (dry run), then `... --run`. At most 4 calls, guard stops at USD 0.05.
Estimate: price 0.33 in / 2.75 out USD per 1M tokens x1.3 margin; ~1,500 in + 150 out per call -> about USD 0.001 per call, about USD 0.005 for four; ceiling 0.05.
## Deployment commands needing approval (dry run by default, prints only)
`EXECUTE=yes PROJECT_ID=<id> bash deploy/cloudrun_deploy.sh` (production, billable) then `EXECUTE=yes PROJECT_ID=<id> bash deploy/lab_cloudrun_deploy.sh` (lab canary, no traffic). Rollback: `... lab_cloudrun_deploy.sh rollback REVISION`; kill switch: `gcloud run services update aerocivic-lab --max-instances 0`.


# Unified product update (Phase B, option 2: Vertex AI inside the six-workspace lab)
Nothing paid was run. All live behaviour below was verified with an in-process fake of the guarded analyzer (no network, no model call, no spend).

## What changed
- `lab_server.py`: the lab now uses the production `aerocivic/live.py` Analyzer (ledger, daily USD cap, per-visitor limits, circuit breaker, kill switch) for three things when `AEROCIVIC_LIVE=1`: (1) grounded synthesis (already wired), (2) NEW tool orchestration: `HybridPlanner` lets Gemini choose each next whitelisted tool; any refusal/failure continues the same run on the deterministic planner and says so (`planner_mode`), at most 3 model steps per answer, (3) NEW `/api/lab/interpret`: Gemini proposes mission fields, every field is range-checked and the keyword reading stays the default. Calculations remain deterministic.
- `deploy/lab_cloudrun_deploy.sh`: `LIVE=yes` adds the same Vertex/ledger environment as production (default `LIVE=no` keeps the offline-only service). Dry run by default.
- UI: live chip/Companion mode from the server; "Gemini also read" line; "How this was produced" line in every Companion answer; "Reading this workspace" block (means / matters / can change / next / missing evidence / evidence basis) in all six workspaces; Explore map focus; Replay grid-available tile.
- Energy balance fixture (900 kW demand vs 600 kW supply -> 600 kW delivered, 300 kW short, 50.0 min instead of 33.3 min per 250 kWh): `lab/energy.balance`, `test_energy.EnergyBalanceFixture`, and the Investigate "What your numbers imply" box.
- Coordinate: model limitation node (separate charging stands not modelled; E1 is the proposed extension) and E5 (missing local regulatory documents, shown when the jurisdiction has none, e.g. Polk County) are in the experiments and in the Cytoscape graph (23 items, 25 links for SunTrax).
- Start no longer fails if pressed before the map finishes loading (it waits up to 60 s). This was the intermittent "Could not start" failure.

## Approval file and commands (nothing executed)
1. `gcloud config set project <id>`; `PROJECT_ID=<id> REGION=global bash deploy/preflight_vertex.sh` (read-only; do NOT set PING).
2. You write `experimental/APPROVAL.json`: `{"approved_by":"<you>","stage":"S","max_usd":0.05,"date":"2026-12-02"}` (Claude never creates it).
3. Bounded smoke test: `export VERTEX_PROJECT=<id> VERTEX_LOCATION=global VERTEX_MODEL=gemini-3.5-flash-lite VERTEX_ACCESS_TOKEN="$(gcloud auth print-access-token)"; python3 experimental/scripts/live_smoke.py` (dry run) then `... --run` (at most 4 calls, guard stops at USD 0.05, estimate about USD 0.005). `rm experimental/APPROVAL.json; unset VERTEX_ACCESS_TOKEN` afterwards.
4. Local live check of the unified app (about 6 model calls, under USD 0.02): `AEROCIVIC_LIVE=1 VERTEX_PROJECT=<id> VERTEX_LOCATION=global python3 experimental/lab_server.py`, ask one question, read the "How this was produced" line.
5. Deploy (billable, after 1-4): `EXECUTE=yes PROJECT_ID=<id> bash deploy/cloudrun_deploy.sh` (creates bucket, service account, salt secret) then `EXECUTE=yes LIVE=yes PROJECT_ID=<id> bash deploy/lab_cloudrun_deploy.sh` (canary, no traffic). Check `/healthz`, then `gcloud run services update-traffic aerocivic-lab --region us-central1 --to-latest`.
6. Rollback: `EXECUTE=yes PROJECT_ID=<id> bash deploy/lab_cloudrun_deploy.sh rollback REVISION`. Kill switch: `gcloud run services update aerocivic-lab --region us-central1 --update-env-vars AEROCIVIC_LIVE=0` (or `--max-instances 0`).
Budget note: billing budgets are alerts, not caps; the caps are the in-app ledger (USD 1/day default), per-visitor limits, max-instances 1 and the kill switch.

## Acceptance matrix
The master prompt text is not in the repository or this session. "Seven capabilities" below is therefore my reading, taken from the differentiator table in MASTER_STATUS.md; please confirm or correct the list.
| # | Capability | Implementation | Browser check this session | Status |
|---|---|---|---|---|
| 1 | Civic need / ground-first mobility + affordability | mobility panel, Florida Poly example | Poly commute loads, shuttle lowest-cost eligible | verified (synthetic inputs) |
| 2 | Simulation, bottlenecks, replay | stress, breaking points, replay | run + replay + what-if | verified |
| 3 | Alternatives, rejected options, search bounds | Improve | 9 alternatives, none met rule, bounds text | verified |
| 4 | Evidence Passport and gated decision | Understand | passport download | verified |
| 5 | Gemini + LangGraph orchestration, grounded synthesis | HybridPlanner, guarded analyzer | fake-live only | implemented; live not run |
| 6 | Energy (900->600 kW) | energy.balance + UI | 900 kW vs 600 kW text shown | verified |
| 7 | Stakeholders, dependencies, proposed experiments | Coordinate, Cytoscape | graph 23 items, E5, limitation node | verified |

## Phase C addendum (studio layer, research studio, mission control)
- **Studio layer** (`experimental/web/studio.js`): per-workspace three-column view (shared-scenario controls | native-SVG visualization | interpretation) above the existing analytics. Screenshots: `docs/evidence/studio_*.png`.
- **Energy fixture (HYPOTHETICAL, separate from the operational simulator):** 12 flights/h, 60 kWh/flight, utilization 0.80. 900 kW: required 900 kW, shortfall 0, 12/h. 600 kW: required 900 kW, shortfall 300 kW, 8/h. Python `lab/energy.py::throughput_fixture`, client mirror `AeroStudio.throughput`; both tested.
- **Propagation (browser-verified, 900 -> 600 kW):** the same input (`AeroInvest.in.grid_mw`) feeds the simulator: power supports 3.6 -> 2.4 aircraft/h, shown in the Investigate constraint register, before/after panel, Design required-vs-provided bars, Understand briefing assumptions, and a power-shortfall experiment E6 that appears in Coordinate only when the fixture shows a shortfall.
- **Research Mission Studio:** every experiment exposes question, hypothesis, linked finding, variables, measurements, acceptance criteria with basis, safety/authorization prerequisites, stakeholder categories, decision impact, limitations; status "proposed: not run, not approved"; exportable as a Markdown planning packet.
- **AI Mission Control:** shows interpretation, planner steps, tool rows, errors (failures are listed), and a provenance chip. It never claims genuine Vertex inference without a verified live smoke test; the existing recorded smoke runs ended `planner_invalid`, so release stays NO-GO.
- **Cost/security:** public quotas unchanged (daily 150 requests, 10/visitor/day, 4/visitor/hour). `tests/test_planner_limits.py` verifies per-visitor cap, global cap, kill switch, circuit breaker, failed-call accounting and concurrency with the real guarded analyzer and a fake provider.
- **Not done / honest gaps:** `design_refs/` was not available (visual direction taken from `stitch_review_contact.png`); existing analytics are not wrapped in a collapsible; Explore inspector is minimal; separate charging stands remain unmodelled (experiment E1).

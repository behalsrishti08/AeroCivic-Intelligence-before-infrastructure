# Progress ledger (updated Fri 2026-11-27, evening)

## Completed (all under experimental/, production untouched)
Data layer: provenance schema, inventory builder (refuses input without provenance; fixture stamped), graph (345 nodes, 1,126 edges), coverage matrix, trace summary, corpus capture-priority frontier, offline behavioural comparison. Agent: 8-tool allow-list, bounded investigator, planners (mock, rule, heuristic, LLM-ready), replay check. Lab server (loopback, no model). Workbench page (6 panels). Original glTF models. Scripts: fetch_ntad.py, vendor_cesium.sh, make_models.py, build_all.py, run_all_tests.sh. docs/ARCHITECTURE_NEXT.md saved.

## Test results (actual, run here, offline, no model, no spend)
Lab Python: data layer 26, agent 21, what-if 7, models 2, lab server 12, workbench UI wiring 8, frontier 7, offline eval 4 = 87 passed. Lab JS page logic: 9 passed. Production regression: live 38, frontend 5, D9 18 passed; frozen hashes 6 of 6 OK. UI tests use a Node DOM stand-in, not a real browser.

## Verified sources and licences
CesiumJS Apache-2.0; Cesium ion non-commercial terms (avoided); Google Photorealistic 3D Tiles terms and $6 per 1,000 root requests (not used); LangGraph MIT v1.2.24 (not installable here); NTAD Aviation Facilities FeatureServer URL and CC0 per data.gov metadata (unconfirmed on BTS page; not yet fetched); OSM ODbL (not used); FAA DOF public domain (not used); FDOT page lists resources with no reuse terms (link only); NASA and SunTrax pages state no reuse terms; AirNav coordinates for 67FA are a secondary reproduction. Not verified: FDOT/FGDL GIS licence, Overture, USGS 3DEP, Three.js, Unity fees.

## Not done or not verified
Screenshots: none (no browser access to a server running here). CesiumJS 3D render and the glTF models in Cesium: not tested. Real LangGraph: not run. NTAD inventory: not fetched (needs your Mac). Model-driven planner: not run. Judges list: missing. Primary-source inspection: FAA, NASA, FDOT index and SunTrax pages read; FDOT guidebook PDF and USDOT strategy PDF text not read. Git branch: this mount has no .git; create it on your Mac.

## Blockers needing you
1. Run on your Mac: create the branch; `python3 experimental/scripts/fetch_ntad.py`; `bash experimental/scripts/vendor_cesium.sh`; `python3 experimental/scripts/build_all.py`; `python3 experimental/lab_server.py`; open http://127.0.0.1:8091/ and tell me what you see.
2. Paste the confirmed judge and sponsor list.
3. Approve or change the Stage A to C evaluation budget in EVALUATION_PLAN.md.
4. Still open from before: your browser test of the production live button, trial-credit check, LICENSE file, gitleaks scan, README, demo video.

## Criteria map: see DIFFERENTIATION.md.

## Cesium browser fix (real browser, built-in Claude browser pane, Cesium 1.147.0)
- Cause: bundled Knockout evaluates `(0,eval)("this")` at load, which the strict CSP blocks. Second cause: the IIFE build starts blob workers, also blocked.
- Fix: pinned patch of that one expression in `Cesium.js` and `index.js` (hashes in CESIUM_PATCH.json, Apache notice in CESIUM_PATCH.md); the page loads the ES-module build so workers are same-origin module workers; `CesiumWidget` replaces `Viewer` (Viewer needs `new Function`). The CSP is unchanged: no `unsafe-eval`, no `blob:` in `script-src`. No opt-in relaxation was needed.
- Observed in the browser: `window.Cesium` defined, status "ready", 0 CSP violations, 0 errors, imagery layer loaded (`tilesLoaded: true`), 941 NTAD points, both glTF models loaded (`models_failed: []`, 2 in scene), only the 127.0.0.1 origin requested, no ion token or third-party request.
- Not verified: Playwright (not installed here; the real-browser check used the built-in browser pane). The eVTOL is small at the closest zoom I tried, and I have not judged its look. Screenshots were viewed in the session but not saved to files. The Cesium credit logo shows "ion": it is Cesium's required credit, and no ion service is called.
- Also fixed: the Place panel printed the text "null" (a null passed to `replaceChildren`).
- Tests: lab Python suites all OK; added CSP and vendor-patch tests; the UI test no longer assumes an unbuilt inventory. Frozen hashes OK. `ThirdParty.json` is not in the npm package, so only LICENSE.md and ThirdParty/ are preserved.

## Integrated spatial workspace (Workstreams A to D), status as of this entry
Legend: IMPLEMENTED = code exists; TESTED-OFFLINE = automated tests pass (Python unittest, Node unit tests, Node DOM stand-in; none of these is a browser); BROWSER = checked in the real built-in browser; PENDING = not done or not verified.

| Capability | Implemented | Tested offline | Real browser | Pending / limits |
|---|---|---|---|---|
| USGS imagery layer via same-origin cache proxy (`lab/naip.py`, `--naip`, `scripts/prefetch_naip.py`) | yes | yes (fake upstream; Florida-only, zoom <= 18, cache-only default, CSP unchanged) | not yet | Live fetch from USGS NOT tried (sandbox cannot reach the host). Needs your Mac. |
| Natural Earth offline fallback | yes (bundled) | n/a | yes (earlier run) | |
| Zoom-dependent clustering, facility categories (FAA site-type letters decoded), layer toggles | yes | yes (Node) | see below | |
| Search by identifier, name, city | yes | yes (Node) | see below | |
| City labels derived from the dataset (not a gazetteer) | yes | yes | see below | 336 cities derived; top 60 labelled |
| Camera presets: statewide, SunTrax/Lakeland, Orlando, Palm Beach, conceptual site | yes | preset data tested | see below | Regional centres are schematic markers, not boundaries |
| Clickable facility details with provenance and licence | yes | wiring via stand-in | see below | |
| Five original glTF components (pad, eVTOL, terminal, charging bay, ground access) | yes | yes (structure, realistic size classes: pad ~30 m, eVTOL ~12 m span / 9 m long) | partly (earlier models only) | Not a specific aircraft or design; Blender authoring NOT attempted (Blender not installed here); models are script-generated |
| Individually selectable components, highlight, evidence panel | yes | yes (server and logic) | see below | |
| 3D inspection mode (orbit, tilt, zoom limits 8 to 600 m) | yes | no (needs a browser) | see below | |
| True-size default; labelled x3 exaggeration toggle | yes | yes | see below | |
| Component-to-evidence linking (`lab/infra.py`): pages, authority-class prompts, frontier dependencies | yes | yes | see below | Authority classes are lab prompts, not a legal taxonomy |
| Agent context (location, component, assumptions) into the investigator and model prompt | yes | yes (deterministic replay, validation) | n/a | Model-driven planner never run |
| Paid-evaluation gate (`lab/evalgate.py`, `scripts/eval_gate.py`) | yes (closed) | yes | n/a | No APPROVAL.json exists; Vertex adapter intentionally not wired; LangGraph real run still pending (not installable here) |
| Workspace UI (nav rail, large canvas, search, layer panel, contextual panel, provenance legend) | yes | stand-in only | see below | |

## 2026-11-27 (evening): performance, cross-stakeholder planning, agent preparation
Legend: **implemented** = code exists; **tested** = automated offline test passes; **measured** = observed in the real browser/server with numbers; **pending** = not done.

| Capability | Implemented | Tested | Measured / browser-verified | Pending |
|---|---|---|---|---|
| gzip + ETag/304 + cache policy (static, data, gz memoised) | yes | yes (test_perf, incl. a real bug found: dynamic responses were flagged gzip but not compressed; fixed) | **BASELINE measured**: 10.6 MB per load, 38 requests, no compression, `no-store` on everything (cold = warm). After: pending server restart | after numbers |
| Lazy loading of graph/coverage/traces/frontier | yes | yes (Node stand-in found two real bugs: jurisdiction picker and coverage panel depended on eager data; fixed) | pending | measure first-paint bytes |
| Cesium request-render mode, Retina capped at 1.5x (`?res=2` restores) | yes | no automated test possible | **FPS not measurable**: the browser pane is throttled to ~1 frame/s; CPU per frame 2.5 ms and per redraw 6 ms measured. Real FPS needs your MacBook | FPS on your Mac |
| Tile request de-duplication, atomic cache writes | yes | yes | pending (needs live tile load) | cold/warm tile latency |
| Server HTTP/1.1 keep-alive | yes | via suites | pending | |
| Cross-Stakeholder brief (10 issues x 4 perspectives, 5 evidence tiers), HTML/Markdown/CSV/GeoJSON/JSON downloads | yes | yes (11 tests, incl. no-overclaim, tier separation, escaping) | UI in browser: pending restart | screenshots; QGIS/ArcGIS open test |
| 10 official sources identified (FAA, FDOT, Fla. Stat. 332.15, SunTrax) | yes (register) | yes | located by search 2026-11-27; **not ingested, not read end to end**; one is a state-hosted copy of an FAA form (flagged) | ingest EB 105A etc. |
| Regional-intelligence panel (replaces empty panel) | yes | partly (stand-in) | pending | |
| official_sources agent tool, structured synthesis + citation validator | yes | yes (5 tests, LLM is a test double) | never run with a model | paid run |
| Baseline-vs-agentic harness (no gold labels) | yes | ran offline: `data/compare_offline.json` | stand-ins only, not Gemini | paid run |
| Paid-evaluation approval pack, stages D/E in the gate | yes | gate tests pass | cost is an estimate, not a measurement | **your approval** |
| Real LangGraph engine check script | yes | shim reference hashes written | real LangGraph not installed here | run on your Mac |
| Competitive map, interoperability notes, judging map, improvement backlog | yes (docs) | n/a | search-snippet based | |

## Update 2026-11-27 (evening, after the 22:00 request)
| Capability | Implemented | Tested | Measured | Pending |
|---|---|---|---|---|
| Cross-stakeholder coordination (graph, change-impact, conflicts, action register, save/open/compare, audit chain) | yes (`lab/coordination.py`, endpoints, Stakeholders tab) | 10 unit tests | n/a | browser verification after server restart |
| Real LangGraph in the app | status shows engine, version, Python; `--require-langgraph` | via lab_server tests; user ran the real-engine hash check (identical) | n/a | user restarts with `.venv` Python |
| Vertex Gemini adapter behind the gate + stage S smoke script | yes (`lab/vertex.py`, `scripts/live_smoke.py`) | 8 tests with a fake transport | no live number exists | APPROVAL.json (user) then one live smoke run |
| Evidence ingestion (HTML/PDF, page provenance, federal/state vs local scopes, retrieval check) | yes (`lab/corpus_ingest.py`, `scripts/fetch_official.py`, `search_official` tool) | 6 fixture tests (synthetic text) | n/a | user runs the fetch (no network here); 20 official sources still only identified |
| Official-source register | 20 sources with authority, version, reuse and verification fields; 11 issues | 11 tests | n/a | full-text read of each source |
| UI: framing, cluster contrast, city label collisions, stakeholder bar, stat tiles, nav width | yes | JS syntax + stand-in tests | not measured | visual check in a real browser |
| Statewide basemap sharpness | not solved (Natural Earth II is a low-resolution raster) | n/a | n/a | needs a public-domain Florida outline/vector layer (fetch) |
| Performance | see `docs/PERFORMANCE.md` | 6 tests | cold 2.79 MB (was 10.6 MB) | FPS, tile latency, Cloud Run, fresh cold re-measure |
| Evaluation tasks, questionnaire, criteria map | `docs/EVALUATION_AND_ADOPTION.md` | n/a | none claimed | run with mentors |
Full offline suite green at this point; FROZEN_HASHES.txt 6/6 OK; no paid calls; `experimental/APPROVAL.json` does not exist.

## Update 2026-11-27 22:27 request: geographic jurisdiction integrity
| Capability | Implemented | Tested | Measured | Pending |
|---|---|---|---|---|
| Boundary-based jurisdiction resolution (county, municipality, unincorporated), grid index | `lab/geo.py`, `/api/lab/resolve` | 15 tests on SYNTHETIC square boundaries | not measured | real Census boundaries (`scripts/fetch_geo.py`, user-run) |
| Mismatch blocked; audited override; unresolved never defaults; never substitute another jurisdiction | server policy used by brief, coordination, investigate, saved investigations | yes (mismatch, override audit, unresolved, gap-not-substitution) | n/a | browser check |
| Lazy cached map-fact layers (FEMA flood, NWI, FAA class airspace, Census population, roads) with provenance, reuse, limits | `Facts`, `--geo-live`, `geo_context` agent tool | fake-service tests (lazy, cache, failures as gaps) | no live query has been made; 3 layer URLs/names unverified | `fetch_geo.py --check`, then live use |
| Land use / zoning, FDOT aviation data | registered as identified gaps | n/a | n/a | no statewide authority found; per-jurisdiction ingestion |
| Facts wired to stakeholder rows, exports, UI cards | yes | yes | n/a | visual check |
Full offline suite green; FROZEN_HASHES.txt 6/6 OK; no paid calls; no network used.

## Update 2026-11-27 22:41 request: component intelligence and 3D layout
| Capability | Implemented | Tested | Measured | Pending |
|---|---|---|---|---|
| Unified component intelligence (SunTrax, FAA, FDOT, local sections built independently; a local-code gap no longer blocks the others) | `CO.component_intel`, `/api/lab/component_intel`, `intelCard` | 3 unit tests + stand-in UI test with no local code | n/a | browser check after restart |
| Scenario change shown per stakeholder in the component panel | yes (change-impact strip) | yes | n/a | browser check |
| Inspection framing of the whole facility, clutter and measurement lines hidden, zoom-level breadcrumb (Statewide > Region > Site > Inspect), layout summary label | yes | wb_core + stand-in | n/a | browser check |
| Layout responds to pads, charging units, terminal, aircraft class; ground access moves clear of extra pads | yes | existing layout tests | n/a | browser check |
| Upgraded ORIGINAL procedural glTF models (PBR materials, emissive lights/signage, pad markings, columns, curbs) | `scripts/make_models.py` (Apache-2.0, authored here; no third-party assets, so no attribution is owed) | JSON/asset checks | 229 KB total (was 174 KB), lazily loaded, cache-busted `?v=3` | visual check; Blender-authored or third-party glTF not adopted |
| Official-document ingestion / real Gemini | pipelines and gate ready (previous updates) | fixtures / fake transport | none | user-run fetch; APPROVAL.json for stage S |
Real Census boundaries are present on the user's machine (SunTrax point resolves to unincorporated Polk County per the user's browser check). Full offline suite green; FROZEN_HASHES.txt 6/6 OK; no paid calls.

## Update 2026-11-27 23:xx (Decision Impact phase)
- Implemented + tested (offline, 5 tests): `lab/decision_impact.py`, `/api/lab/impact`, "Run decision impact brief" button in the stakeholder view, exports md/html/csv/json. Real tool re-search per changed assumption; Polk County returns an explicit gap, never another jurisdiction's pages.
- Implemented + measured (offline, structural only): `lab/diffbench.py`, `scripts/run_diffbench.py` -> `results/diffbench_offline.json`. Tasks=4, arms=conventional RAG, agentic RAG, full AeroCivic. T4 (stale selector at SunTrax): both RAG arms return 5 Palm Beach pages (wrong jurisdiction); AeroCivic resolves Polk County and reports the gap. Not relevance, not statistical.
- Pending: Gemini-alone arm and any model arm (needs APPROVAL.json); human gold labels; browser verification of the new UI (server restart needed); official corpus ingestion; live GIS validation; Phase 6 market research.

## Update 2026-11-27 (evidence, validation, positioning)
- Implemented+tested: eval v2 (controlled/stress split, ablations, 10 tasks), `polk-ldc` source registered (identified, not ingested), tests updated; 18 suites green; frozen 6/6.
- Docs: COMPETITIVE_LANDSCAPE, DEMO_AND_ADOPTION, EVAL_DESIGN_V2.
- Measured (offline structural): see results/diffbench_offline_v2.json. Pending: browser verification (server restart), corpus ingestion, live GIS check, Stage S run, model arms, human review.

## Update 2026-11-27 23:4x (real-browser acceptance + version registry)
- **Real browser (built-in pane, user's restarted server, no --geo-live, no ingested documents):** PASS site placement (28.12859,-81.83331 -> unincorporated Polk County, local-code gap shown); PASS 3D inspection (pad, terminal, apron, road; clutter hidden; 1 -> 4 pads re-lays out 4 pads and reframes camera); PASS Stakeholders view; PASS Decision Impact run (Polk County, pads 1->4, 4 findings with review flags); PASS component intelligence for Terminal (FAA section shows 4 identified sources while SunTrax shows a gap: sections independent); PASS all 9 exports generated (5 brief + 4 impact; content captured in-page, first 80 chars checked, file sizes 2.7-53 KB); PASS save investigation + status change persisted, audit chain verified (2 events via API).
- **Defects found:** (1) saved-investigation list shows jurisdiction `null` for location-resolved runs; (2) audit-event count in the open panel stays stale (1) until reopened; (3) "Nearest schematic jurisdiction centre: Lakeland ... NOT a boundary test" line sits under a boundary-resolved result and reads as contradictory; (4) standing action "Read the retrieved local pages..." appears though none were retrieved; (5) map facts all "not loaded": server was started without --geo-live.
- **Not verified:** downloaded file contents opened from disk; screenshots were viewed in-session, not saved to docs/screenshots (tool cannot write images to disk).
- **Version registry:** schema fields `status` (current|draft) and `relations` added to the existing source records. `faa-ac-150-5390-4` (DRAFT, issued 2026-10-22; would cancel EB 105A and AC 150/5390-2D on final publication) kept in a separate `draft_guidance` list; EB 105A remains current. fl-332-15 and fl-330-30 re-pointed to the 2026 Florida Statutes with `previous_edition` relations. Needs one more server restart to show in the UI.

## 2026-11-27 geospatial phase (offline)
- `lab/geo.py`: layer groups; `endpoint_status` (verified_response | documented_unverified | candidate_not_integrated; verified only after a real response is cached); new USGS EPQS point-elevation layer (response unverified here); candidates registered with no assumed URLs (FDOT AADT/transit, FAA obstacles mirror, UF GeoPlan FLU, FDOR parcels, Polk zoning/FLU, Lakeland/Orlando, utilities, Census accessibility); `outdated` status for cached answers older than `max_age_days`.
- `geo_context` tool takes optional `layers` (≤8, validated); `/api/lab/resolve` accepts `layers`.
- Workbench: GIS layer manager (grouped, provenance, reuse, limits, per-layer query). Tests: LayerManager (4). Full regression green; FROZEN 6/6.
- NOT done: vector basemap/labels, dependency-graph and before/after visuals, evidence viewer, agent trace view, executive dashboard, live endpoint verification.

## 2026-11-27 intelligence workbench (offline; browser retest pending server restart)
- New `lab/intel.py` + `POST /api/lab/intel`: graph (location→geo facts→issues→evidence→components→stakeholders→conflicts→actions, affected flags), 1-vs-4-pad comparison, evidence rows (exact page excerpt verified as substring, current/draft, review status), dashboard counts (no scores).
- `geo.py`: point vs area (`radius_m` ≤5000, scope recorded, cache keyed separately, EPQS refuses area), server-side bounded overlay export (`/api/lab/overlay`, ≤1° bbox, disk-cached, live only), legend endpoint, `/api/lab/basemap` (Census counties/places).
- `web/intel.js`: layer manager (scope, overlays, opacity, legend, inspection, attribution), Overview, Scenarios (plan views + 3D buttons), interactive graph (keyboard accessible), Evidence viewer, Agent trace (tool inputs/outputs recorded by `agent.py`; deterministic vs live labelled). Vector county basemap + area circle in Cesium adapter.
- Polk research: Property Appraiser offers parcel GIS shapefiles (web + FTP, stated daily); no official zoning/FLU download or query service confirmed.
- Tests: test_intel (5), geo AreaAndOverlay (4), UI IntelPanels; full regression and FROZEN 6/6 re-run below.

## 2026-11-28 product experience + acceptance
- Nav grouped into 5 workflows (Explore, Design, Investigate, Coordinate, Review & Export) with sub-tabs; all prior views kept. Guided demo tab (`?demo=1` opens it) runs 9 real steps; nothing canned.
- Scope semantics: point | conceptual layout envelope (rectangle from the illustrative layout, labelled not a surveyed boundary) | circular search area (labelled not the facility footprint). Every fact carries `scope` and `verification` ("returned by the publisher's service; not independently verified").
- Live results (user's server, 2026-11-28 ~05:00Z, SunTrax-area point): FEMA NFHL, NWI, FAA class airspace, Census block group, USGS EPQS returned data (first verified responses). Census roads: service error "Failed to execute query" -> added retry with all fields (needs restart to test).
- Browser acceptance (built-in pane): demo 9/9 steps in ~9 s; scenario/graph/evidence/dashboard rendered for SunTrax, Lakeland, Orlando, unincorporated Palm Beach County; 12/12 evidence excerpts independently confirmed in page text via /api/lab/page; saved investigation stores jurisdiction (Polk County), audit verified.

## 2026-11-28 high-fidelity 3D + final integration (offline; browser retest of envelope/roads pending restart)
- `make_models.py`: original procedural glTF (Apache-2.0): richer terminal (mullions, roof plant), parking with cars + crossing, and per-pad-count `site_context_p1..4` (taxi spine + connectors, walkways, access road, light poles, trees, hedges) and `site_surface_p1..4` (illustrative lawn + paving, architectural mode only). Layout re-spaced in `wb_core.js` (no overlaps; tested for 1-4 pads). No third-party assets used.
- Modes: Architectural (default in inspection: no imagery, soft shadows, labelled ILLUSTRATIVE) and Geographic (USGS aerial). Fit site / Fit selected / Reset with eased transitions; regional controls hidden while inspecting.
- FDOT AADT registered as documented-unverified queryable layer (FDOT TDA hosted service, layer index assumed); FAA DOF = official download documented, GIS copies are third-party mirrors (not queried); UF GeoPlan FLU 2020 = outdated statewide source. No official Polk zoning/FLU dataset found.
- `scripts/when_approved.sh`: dry-run by default; ingestion + Stage S in one command once APPROVAL.json exists (never created by Claude).

## 2026-11-28 real-world intelligence completion
- **FDOT AADT verified (metadata only)**: FeatureServer has one layer, id 0 "Annual Average Daily Traffic (SECTADT)", polyline, UTM 17N, maxRecordCount 2000, data last edited 2026-11-23; fields YEAR_, ROADWAY, DESC_FRM, DESC_TO, AADT, COUNTY, K/D/T factors. Layer metadata has no licence or access text; copyright text empty at layer level, service credits FDOT TDA. Registry now requests explicit fields. A live query response is still unverified (server restart needed).
- **FAA DOF**: official file is a .dat (zip) on a 56-day cycle, latest listed DOF_261122 (released 2026-11-24); no DOF-specific terms on the page. `lab/dof.py` parses the 127-column layout from the DOF ReadMe (05-21-2026) and does bounded radius/envelope queries over a user-placed file in `cache/dof/` (streaming, no network, never redistributed). Not tested on real FAA data: this shell cannot reach aeronav.faa.gov; tests use a synthetic fixture built to the documented columns. Horizontal-accuracy codes 2-7 are not asserted (ReadMe text I could read lists only 1, 8, 9).
- **Polk Property Appraiser**: web/FTP data files updated daily, GIS as zipped shapefiles; page states no redistribution terms and refers to a "Privacy Policy & Disclaimers" page not read. Not integrated; terms must be confirmed first. No official Polk zoning/FLU layer found.
- **Local planning candidates** (not queried): Orange County MapServer (FLU layer 21, Orlando zoning 82, Orlando FLU 83, zoning 51); Lakeland Community Development MapServer (licenseInfo "Public", layers unread). Statewide 2020 FLU stays labelled outdated and is not used for local records.
- **Retest on old server process**: area query OK (NWI, census_bg, 1500 m); Census roads point query still fails (old code); envelope returns 400 and new layers unknown (process predates changes). Restart required for the rest.
- **GCP readiness findings (code audit, nothing deployed)**: lab server is loopback-only by design (non-loopback bind refused, Host check); no auth; the existing deploy scripts target the production image (`aerocivic/Dockerfile` copies only aerocivic, results, captured), not the lab. State is local disk: `cache/geo` (verified.json guarded by an in-process lock only), `investigations/` (hash-chained audit, no cross-process locking), `cache/dof`, `cache/naip`. With Cloud Run `--max-instances 2 --concurrency 8` these would diverge between instances. Needed before any deploy: lab Dockerfile with `--allow-network-bind` and a Host allowlist for the Cloud Run hostname; IAP or invoker IAM; GCS-backed (or Firestore) investigations with generation-match writes; per-instance geo cache acceptable but warm from a bucket; keep `--geo-live` egress rate-limited per publisher; DOF file kept in a private bucket until FAA reuse is confirmed; Vertex via service account with the existing daily cap in `aerocivic/live.py`. Web assets 25 MB, data 8 MB: fits 512 Mi.

## 2026-11-28 final integration (usability, reuse gate, GCP lab container)
- **Fixed**: "undefined" component buttons (site context/surface entries were listed as components; test added). Wheel and trackpad-pinch zoom: Cesium ignored ctrl+wheel and moved little for small deltas, so zoom is now handled in `CesiumMap` (proportional, to the cursor on the regional map, to the site centre in inspection; touch pinch stays Cesium's). Exiting 3D inspection now flies back to a regional view instead of staying at 44 m. Verified in the live pane: wheel, ctrl-pinch and small trackpad deltas change distance in both views; mode switch, Fit site, Exit work.
- **Build fingerprint**: `/api/lab/status` and `/healthz` return `build.files_hash`, start time and layer ids, so a restart can be checked.
- **Reuse gate**: `fetch_official.py` skips any source recorded "not verified" unless its id is in `data/official/REUSE_REVIEWED.json` (written by the owner). `when_approved.sh` now has `--ingest`, `--stage-s`, `--run`; `verify_ingest.py` checks manifests, contiguous pages, empty pages and a probe quote after ingestion. Stage S limits remain enforced by `evalgate.Guard` (<=4 calls, $0.05, APPROVAL.json).
- **Investigation storage**: Cloud Storage chosen over Firestore: the production quota ledger already uses GCS generation preconditions (`aerocivic/live.py` GcsStore), the state bucket and IAM exist, documents are small and one-object-per-investigation, and optimistic compare-and-swap protects the hash chain; Firestore would add an API, a database and IAM for no needed capability (no queries beyond per-visitor list). `Store` now writes by compare-and-swap with retry; `lab/store_gcs.py` reuses GcsStore; tests cover concurrent writers and tampering.
- **Cloud mode**: `lab_server.py --cloud` (or $PORT): binds 0.0.0.0:$PORT, `.run.app` host allowlist, `/healthz` (no bucket name), per-visitor private namespaces via HttpOnly cookie (cap 20), publisher-request rate limit, JSON logs without queries/cookies. `deploy/lab.Dockerfile`, `deploy/cloudbuild_lab.yaml`, `deploy/lab_cloudrun_deploy.sh` (dry run default, canary with no traffic, rollback). Not built or deployed: no Docker on this machine. The image carries no Vertex settings.
- **Measured in the live pane (hidden pane, so timings are throttled)**: 7/7 models loaded, 0 failed; JS heap 50 MB; four exports generated with correct names/types (md 11 kB, html 8.6 kB, csv 12 rows, json valid). Frame rate NOT measured: the pane reports itself hidden and ran at 1-2 fps.

## 2026-11-28 (UX redesign, discovery, energy)
- UX redesign: `web/shell.js` + `web/shell.css` (presentation layer; `?classic=1` rollback). Verified in Browser pane: Welcome -> Explore -> Plan -> Understand for four-pad Lakeland; Export menu produced 26 KB HTML brief; 14 advanced views open; classic rollback works. Doc: `docs/UX_REDESIGN.md`. FPS not measured (pane hidden). Developer testing only.
- Regression after shell: lab_server 15, geo 31, intel 6, store 4, cloud 5, wb_core 16/16 OK; test_workbench_ui OK on rerun (one transient failure first run, cause not identified); FROZEN hashes OK. Full `run_all_tests.sh` not completed (background run does not persist in this shell).
- `docs/USER_DISCOVERY.md`: secondary research from 10 named sources; no interviews; page numbers from extracts need PDF verification.
- `lab/energy.py` + `tests/test_energy.py`: deterministic kW/kWh arithmetic; FDOT 2-charger reference totals 1,223 kW (verify vs PDF). Not yet wired to UI or briefs.

## 2026-11-28 night: integrated energy, regulatory and knowledge work
Status key: V = verified by an executed test or browser check, U = implemented but unverified in a browser, B = blocked.
- Energy: `lab/energy.py` (V unit-tested, 13 tests), endpoint `/api/lab/energy`, brief and impact exports carry the same numbers (V by tests), Plan energy card and Understand card (U: needs server restart to run in the browser), three new 3D models and selectable components `electrical`, `bess`, `solar` (V layout test; U visual).
- FDOT reference: table title, rows and 1,223 kW total verified from the PDF text; printed page is the spread "21 22"; per-charger rating NOT stated by FDOT.
- Regulatory: FAA current vs draft card (U), comment deadline 2027-01-11 now sourced to the FAA page updated 2026-10-23; FDOT guidebook planning questions (our paraphrase, unverified against PDF pages); NASA categories recorded, 0 considerations ingested (reuse unreviewed).
- Knowledge bases (V schema tests, 7): `data/kb/aam_projects.json` (11 entries, secondary sources flagged, no inferred causes), `aircraft_charging.json` (4 manufacturers with sourced or null fields; Wisk not researched), `dataset_inventory.json` (23 datasets with exact verification status).
- LangGraph: four deterministic tools registered; heuristic planner calls them on matching questions (V, 0 model calls). Live model use: B on approval (`docs/APPROVAL_COMMANDS.md`).
- MAP-null flake: cause found: `/status` re-hashed vendored Cesium files on every call (0.3 to 0.5 s) while the stand-in test waited 500 ms; fixed by caching the build fingerprint and polling in the test. 5 consecutive passes.
- Blocked: Polk/Lakeland zoning and FLU layers not found; DOF file; EIA key; LODES download; HIFLD service status; Wisk and other pages blocked by the fetch allowlist.

### Judging criteria map (honest status)
| Criterion | What supports it | State |
|---|---|---|
| 1 Demo video | Scenario: Lakeland, 1 to 4 pads, 2 to 8 chargers (0.7 to 2.8 MW), brief export | script not recorded; browser verification of energy UI pending restart |
| 2 Live presentation and Q&A | `USER_DISCOVERY.md`, `docs/UX_REDESIGN.md`, honesty rules | ready; no Q&A rehearsal |
| 3 Technical feasibility | deterministic tools + LangGraph + cached evidence; 160+ tests | live Gemini run not done (needs approval) |
| 4 Theme objectives | stakeholder coordination for Florida AAM | strong on documents, weak on local zoning data (gap shown, not hidden) |
| 5 Usability and UI | three-stage shell, one primary action per stage | developer-tested only; independent test protocol written, not run |
| 6 Creativity | one decision to cross-stakeholder and energy consequences with cited gaps | demonstrated in code, not yet validated by users |
| 7 Future work, scale | cloud-mode lab, store, deploy scripts (not deployed), KB structure | nothing deployed |

## 2026-11-28 02:xx  Stage-adaptive UI, findings restructure, regulatory sources, Gemini readiness
**UI (verified in the browser pane, 1024 px wide):** Choose location 744/280 px (about 73/27, the 280 px floor applies at this width), Configure 666/358 (65/35), Understand 461/563 (45/55). Understand now keeps the architectural 3D facility on the left, leads with "What changes" (peak demand, alternative vs proposal bars), then "Investigate this plan", then top findings (each planning question once, with stakeholder chips and one next action). Evidence counts, limitations, FAA current/draft, energy detail, stakeholders, trace sit in accordions; one visible "Evidence gaps" line keeps uncertainty on screen. The primary bottom button is "Investigate this plan" until an investigation has run, then "Export planning brief".
**3D:** trees now excluded from pads, terminal, charging bays, energy yards and the road; the road runs past the lawn edge in both directions; energy components share one column (e=106 m).
**Agent:** `/api/lab/investigate` now returns `tool_findings` (energy estimate, FAA current/draft, comparable projects) so the UI shows what the deterministic tools found, labelled "deterministic tool, no model". 0 model calls. Needs a server restart to appear.
**Regulatory sources added (identified, NOT read end to end, not ingested):** Palm Beach ULDC Article 4 (official PDF, Supplement 32 printed 10/25) and Article 16 index; Orlando AAM Transportation and Environmental report (Feb 2021); Orange County AAM Feasibility Technical Memorandum (June 2026). Polk: LDC contact page only; an Aug 2026 commission item (LDCT-2026-10, airport permit/height-zone text moved into the LDC) was seen only via a secondary site and is not recorded as law. Lakeland: official LDC pages exist (lakelandgov.net) but the Municode text and the article PDFs were not read; zoneomics mirrors are not authorities. None of these has had reuse terms reviewed; ingestion needs your REUSE_REVIEWED.json.
**Gemini readiness (no call made):** Stage S command, guard (4 calls, $0.05), and tool list are unchanged and documented in APPROVAL_COMMANDS.md. The planner prompt now offers four deterministic tools, so a live run would exercise the integrated agent. Gemini-written interpretation of tool_findings is deliberately NOT enabled in the UI until approved.

## 2026-11-28 02:5x  Provenance, verified FDOT table, BETA resolved, synthesis over tool results
- "Where does this come from?" (lab/where.py): six kinds (official data, your assumption, calculation, retrieved evidence, AI interpretation, unavailable); shown collapsed under each card and appended to every exported brief with the same records, plus "Supporting excerpts" (cited page passages). Plan-step energy card gets it from `/api/lab/energy`.
- FDOT energy table is from the **AAM Business Plan (Nov 2025)**, not the Land Use Compatibility and Site Approval Guidebook (listed, unopened). Re-read: nine rows add to 1,223 kW; page = between spread markers 19-20 and 21-22; no charger rating stated.
- BETA: 320 kW is the rated Charge Cube spec; 350 kW is marketing/press wording of the same product.
- synthesis.py accepts tool-result citations validated against real tool output; `scripts/gemini_dry_run.py` previews prompts and worst-case cost with no call. Full coverage table: docs/EVIDENCE_COVERAGE.md.

## 2026-11-28 03:xx  Advanced menu in four categories; Understand refinement
Advanced menu: Research & Evidence (6), Compare Scenarios (3), Stakeholder Coordination (2), Technical Details (3); all 14 views kept. Understand: summary line, "What changes" (Current proposal vs Alternative), prominent investigation input with plain-language results (steps/hashes/tool names moved to Technical Details), findings with stakeholder chips and cited excerpts, one Limits line, three sections (Supporting Evidence, Stakeholder Responsibilities, Technical Details), human error messages. Facility markers now white-outlined and larger; city labels bolder. Basemap research: docs/BASEMAP_OPTIONS.md (not integrated).

## 2026-11-28 03:xx  UI frozen; acquisition manifest, one-command ingestion, four-condition evaluation harness
Added: data/official/MANIFEST.json + docs/ACQUISITION_MANIFEST.md (16 documents; 11 auto, 5 manual; only URLs actually seen), scripts/ingest_all.py (dry run default, reuse gate, inbox for manual files, report), data/kb/fact_cards.json + `search_facts` tool, `stakeholder_dependencies` tool, lab/eval_v3.py + data/eval/questions_v3.json (13 questions, gold machine-checked) + scripts/eval_v3_run.py + stage F in evalgate, docs/EVAL_DESIGN_V3.md. Tests: test_ingest_all, test_eval_v3. No model call, no results, no deployment.

## 2026-11-28 04:xx  Real evidence ingested; evaluation audited
Ingested FAA EB 105A, FDOT Guidebook, FDOT Business Plan, NASA considerations, Lakeland Ch.14 (private working copies, page-level, printed page labels heuristic). ingest_all.py now prefers local files (filename or SHA-256), supports docx. DOF 12-FL parsed 44,236/44,236; obstacles_near tool. KBs: nasa_considerations (OCR), nasa_to_planning_map (5 of 18 categories have no existing planning question), fdot_workflow_map, eb105a_criteria. Energy layers: 700 charging + 523 other = 1,223 illustrative; utility capacity unknown. Evaluation: fact cards removed, gold from primary pages, 3-layer citation scoring. Excerpts now include federal/state guidance, labelled. Tests: test_evidence_foundation, expanded test_eval_v3.

## 2026-11-28 05:xx  Competition readiness
FDOT local-government checklist captured in full (20/20, anchor-verified, paraphrased). NASA 18 categories in KB with verified-text vs OCR separation (kb.nasa_coverage now uses the 18 groupings; OCR item file git-ignored). DOF parser fixed (accuracy codes 2-7 were missing) and validated by hand-checked records plus an independent parser on all 44,236 records. SunTrax signature scenario (pads 1-4 x chargers 2-8) in scripts/suntrax_signature.py. LangGraph investigator selects/executes obstacles_near (test_agent_obstacles). Eval audit: leakage found and fixed in E02/E03; 17-question expansion proposed (E14-E30). Docs: STAGE_S_COMMANDS.md, REUSE_REVIEW_TABLE.md; manifest gained Lakeland Art. 2.3 permitted-uses (auto) and manual hints for Polk, Orlando, PBC Art. 16.

## 2026-11-28 planning and dependency expansion
Added: planning_considerations / planning_evidence / delay_cases / org_questions KBs, NASA 18/18 mapping, `lab/planning.py`, LangGraph tool, `/api/lab/planning`, 28 tests (suite green, frozen hashes 6/6), 10 manifest entries, docs/PLANNING_RESEARCH_FINDINGS.md. Decision: tool NOT added to eval TOOLSETS so eval design/prompt hashes stay unchanged before the live run. UI frozen, not wired. Stage S unchanged and still pending user approval.

## 2026-11-28 (later) targeted UI unfreeze: planning intelligence in Explore / Plan / Understand
- `web/planning_ui.js` (new): interactive dependency map (gates, documented/start-early/parallel edges, bottleneck and "touched by your change" markers, evidence/unknowns/owners/prepared questions per item, Ask-the-investigator and Show-in-3D actions). `shell.js`: Explore "Planning flags", Plan "What this configuration touches", Understand planning card + analysis step, Advanced panel `pmap`, exports (packet Markdown/JSON, packet appended to brief HTML/Markdown), welcome SunTrax 4-pad/8-charger starter, parser reads "N chargers". No tabs added.
- Live investigation: `obstacles_near` heuristic rule; Stage S smoke question is SunTrax planning + obstacles.
- Verified offline only (stand-in DOM, not a real browser). Not verified: real browser render, real LangGraph, GCP project. `experimental/scripts/mac_verify.sh` does those free checks on the Mac.

## 2026-11-28 (evening) actionable findings layer
- `lab/findings.py` (new): 11 findings (FAA obstacles/airspace, zoning, electricity, approvals, coordination, environment, safety, transportation, construction/materials/labor, procurement, commercial), each with found/why/could-affect/next steps/who+questions/known-vs-unknown, evidence, downstream links; priority by 5 transparent rules, no scores.
- Dynamic: facts from DOF file, map services (client passes whitelisted values), energy calculator, pads/chargers/terminal/aircraft, change-touched ids. Wired: packet.findings, markdown "## 0. Key findings" (export), LangGraph tool `development_findings` (heuristic rule + Stage S question), UI `devFindings` in Explore (top 3), Plan (what changed), Understand (top 5, expandable).
- Not in eval TOOLSETS (hashes unchanged). Tests: 41 planning tests, suite green, frozen hashes 6/6. Real browser at 127.0.0.1:8091 still runs the pre-change Python (planning endpoint returns 400 for new fields): restart required.

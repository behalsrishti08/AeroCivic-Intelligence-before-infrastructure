# AeroCivic Next-Generation Architecture: Design and Audit

Status: DESIGN ONLY. No code written, no paid call made, no deployment changed.
Date: Fri 2026-11-27. Submission due Wed Dec 2, 4:00 PM (internal target 2 PM). Judging Thu Dec 3.

Labels used throughout:
- **[SOURCE]** a finding documented by an official source I read (search excerpts; see section 2 for how much of each page I actually read).
- **[PROPOSED]** a capability we would build. Not a source finding.
- **[VERIFIED]** checked in this session against a published page.
- **[UNVERIFIED]** recalled or inferred; must be checked before relying on it.

---

## 0. Bottom line

1. **Do not let this threaten the submission.** The submission needs a README, a demo video, a licence file, a secrets scan and a confirmed live test. Those come first (Phase 0).
2. **Build a "static-first" geospatial layer, not a new backend.** The evidence graph, infrastructure inventory, readiness matrix and trace dashboard are all generated offline from files we already own, and shipped as static JSON and GeoJSON inside the existing container. This keeps cost near zero and risk low.
3. **Recommended for the Dec 3 demo (in order):** M5 inventory, M1 Cesium workspace on that inventory, M6 evidence graph, M8 trace dashboard, M9 evidence explorer and brief, M7 readiness matrix. M4 agent investigator only in a deliberately small form.
4. **Defer past the event:** M3 Unity, Google Photorealistic 3D Tiles, glTF eVTOL models, the full what-if lab. Reasons are in section 5.
5. **Production stays untouched.** All new work lives in `experimental/` on a branch, deployed (only with approval) as a separate Cloud Run service with its own spend ledger.

---

## 1. Design principles (binding)

| # | Principle | Consequence |
|---|---|---|
| P1 | Find and cite provisions; never judge | No "suitable", "approved", "complies". The existing banned-phrase test is extended to all new pages. |
| P2 | Three evidence classes stay separate | Structural validation, AI reviewer observation, independent human evaluation (none exists). New UI never merges them into one score. |
| P3 | Real events only | Every trace row is emitted by code at an actual function boundary and stored with a hash. No simulated "agent thinking". |
| P4 | Verified vs conceptual is always visible | Every map object carries `feature_status` (section 6). Conceptual objects render with a distinct style and a fixed label. |
| P5 | Saved is never shown as new | Existing result kinds (live_generated, cached_live_result, saved_fallback, unavailable, no_evidence) are reused unchanged. |
| P6 | Frozen artifacts are read-only | New code imports frozen modules; it never edits them. |
| P7 | Spend is capped before it is incurred | Every paid call goes through the existing L-v1 ledger (reserve worst case, then settle). |
| P8 | Licence before dependency | Nothing enters a public build until its licence row in section 5 says KEEP. |

---

## 2. Source inventory

**How much I read.** Task #23 used search results and excerpts for the six requested sources. I have **not** done a direct full-page read of suntraxfl.com or the FDOT AAM page. Findings below come from excerpts; items marked [UNVERIFIED] need a direct read before we quote them in the README or video.

### 2.1 Documented findings [SOURCE]

| Source | Documented finding relevant to us | Product implication (proposed, not sourced) |
|---|---|---|
| SunTrax (FDOT-operated) | The nation's first dedicated AAM aerial test track; a 212-acre aviation campus within a ~775-acre site on the I-4 corridor; eVTOL test flights expected by end of 2026. | A geographic anchor for the demo and a natural "research context" slide. |
| USDOT AAM National Strategy and Comprehensive Plan (Dec 17, 2025) | 40 recommendations, six pillars. Pillar 2 (Infrastructure), Recs 2.1, 2.2, 2.4: lack of performance and operational data for vertiport policy, site reviews and separation standards; SLTT governments use non-binding FAA design standards in zoning. Pillar 4 (Community Planning), Recs 4.1, 4.2: confusion over federal vs SLTT authority; insufficient data on noise, privacy, land-use and environmental impacts. | Our core claim: planners need traceable, citeable local provisions. The tool addresses "SLTT zoning evidence", not performance data. |
| FDOT AAM resources | AAM Land Use Compatibility and Site Approval Guidebook (Sept 2024), Local Government Toolkit, Recommended Standards, Roadmap. | These are candidate documents to add to the corpus (not yet captured). |
| FAA | Engineering Brief 105 is interim vertiport design guidance; an Advisory Circular is planned. "Vertiports are a type of heliport." FAA does not select AAM locations. | Strong reason to keep "no suitability determinations". Heliport provisions in local codes are relevant evidence. |
| NASA AAM | Research areas: airspace, aircraft, community integration. Projects: High Density Vertiport, AMP, ATM-X, SWS. AAM Playbook. Noise research. | Context slide; we cite NASA as research context, not as a data source. |

### 2.2 Proposed capabilities (NOT source findings)

Everything in sections 4 onward is [PROPOSED]. The sources document the problem; they do not endorse any tool of ours.

### 2.3 Documents we hold vs lack

Held: Palm Beach County zoning text (PDF, reuse terms still unverified) and the existing bundle. Not captured: Lakeland, Orlando, FDOT, FAA documents. The readiness matrix (M7) must show these as "not captured", which is itself an honest finding.

---

## 3. Reuse audit of existing components

| Existing component | Reuse for | Change needed |
|---|---|---|
| `aerocivic/live.py` (ledger, breaker, cache, TokenProvider) | M4 agent calls, M7 what-if re-queries | None. Wrap, don't edit. |
| Evidence bundle / passages / `xref_index.py` | M5 links, M6 graph nodes and edges | Read-only import. |
| `quote_match.py` Q-v1 and `c2_checks.py` K-v2 | M4 and M9 validation of any AI-produced quote | Import as-is. |
| `results/c2/*` traces | M8 dashboard source | Read-only. New runs write new files. |
| `aerocivic/static/index.html` brief builder | M9 downloadable brief | Extend in a copy under `experimental/`. |
| `server.py` hardening (host check, CSP, allow-list) | New experimental service | Copy the pattern; CSP must be relaxed for Cesium workers/WebGL in the experimental build only. |
| `deploy/cloudrun_deploy.sh` | Separate experimental service | Parameterise the service name; default dry run stays. |
| Test suites (38 live, 5 UI, etc.) | Regression gate | Must stay green; run before any merge. |

Rewrites avoided: no new RAG, no new validator, no new ledger, no framework migration of the production page.

---

## 4. Modular architecture

```
                 OFFLINE BUILD (our laptops, free)                    RUNTIME
  FAA NTAD / FDOT GIS / (OSM optional)                       +--------------------------+
        |  build_inventory.py  --> data/geo/inventory.geojson |  production service      |
  evidence bundle + xref   --> build_graph.py --> graph.json  |  (unchanged)             |
  results/c2 traces        --> build_traces.py -> traces.json +--------------------------+
  bundle x jurisdictions   --> build_matrix.py -> matrix.json
        |                                                     +--------------------------+
        +----- static files, hashed manifest ---------------->|  experimental service    |
                                                              |  M1 Cesium viewer        |
                                                              |  M6 graph, M7 matrix     |
                                                              |  M8 trace dashboard      |
                                                              |  M9 explorer + brief     |
                                                              |  M4 /api/investigate     |
                                                              |      -> L-v1 ledger      |
                                                              +--------------------------+
```

Key decision: the experimental service serves mostly static files. Only M4 needs an API, and it reuses the L-v1 ledger.

### M5 Geographic infrastructure inventory [PROPOSED]
- Offline script reads FAA NTAD Aviation Facilities (Florida subset: airports, heliports, seaplane bases) and writes `inventory.geojson`.
- Each feature stores: `source_id`, `dataset_version`, `retrieved_on`, `licence`, `feature_status="verified_geographic"`, original attributes, and a content hash.
- FAA Digital Obstacle File: public domain, but must not be altered; store untouched copies and display only. Obstacles are optional.
- SunTrax gets a manually entered point labelled `verified_geographic` only if we can cite an official coordinate source; otherwise `reference_marker` with the citation of the SunTrax page. [UNVERIFIED coordinates]
- Test: every feature has all provenance fields; no feature lacks a licence; hash matches manifest.

### M1 CesiumJS Florida 3D workspace [PROPOSED]
- CesiumJS (Apache 2.0) with **no Cesium ion dependency**: bundled Natural Earth II imagery and default ellipsoid terrain, plus our GeoJSON. This avoids the ion non-commercial terms entirely.
- Layers: verified infrastructure (M5), jurisdiction boundaries (source TBD, [UNVERIFIED]), conceptual markers (user-placed, always labelled).
- Clicking a feature opens a side panel: provenance, and "Evidence for this place" listing captured provisions for the containing jurisdiction (via M6 links). Where none is captured the panel says "No evidence captured".
- Optional toggle `Photorealistic 3D context` (Google tiles) is OFF by default and absent from the public build unless approved (section 5).
- Test: renders with network blocked except our origin; zero requests to third-party tile hosts in default mode.

### M2 Three.js / glTF infrastructure and eVTOL visualisation [PROPOSED, LOW PRIORITY]
- Cesium can render glTF natively, so Three.js adds a second engine for no gain. **Recommendation: use Cesium's glTF model support, not Three.js**, unless we later want a standalone cockpit-style scene.
- Assets: procedurally built primitives (a pad, a simple low-poly rotorcraft) we author ourselves, so licence is ours. Third-party models only if CC0 or CC-BY with attribution verified per file.
- Every model rendered must carry the label "Illustrative model, not a specific aircraft or certified design".

### M3 Unity + Cesium immersive simulator [REJECT for submission]
- Cesium for Unity is Apache 2.0, v1.23.2 [VERIFIED]. Its Web build needs Unity 6+, native multithreading, special hosting headers and up to 4 GB memory, with reported Linux CI problems [VERIFIED].
- Unity Personal has a revenue threshold ($200k per one page, $100k per an older page) and a new internal-deployment add-on fee for apps launching from Aug 2026 [UNVERIFIED details].
- A 3-day window, a heavy Web build and unclear fee terms make this poor value. Treat as a post-event research spike with a written go/no-go.

### M4 Agentic planning investigator [PROPOSED, SMALL FORM]
- Use LangGraph (MIT, v1.2.24 [VERIFIED]) only if it earns its place. A **deterministic state machine of 5 to 6 nodes** with at most 1 to 2 LLM calls is enough and easier to verify:
  1. `parse_question` (rules, no LLM)
  2. `select_jurisdiction_and_topics` (rules over the bundle)
  3. `retrieve_passages` (existing retrieval)
  4. `llm_extract` (existing C-v0.2 prompt via L-v1, hash 88607d9a79a4; no C-v0.3)
  5. `validate_quotes` (Q-v1, K-v2, X-v1)
  6. `assemble_brief`
- Each node writes a real trace event (section 7).
- Spend: the flash-lite preset caps one request at $0.05 worst case [VERIFIED from presets]. A 2-call investigation reserves up to ~$0.10. Against the $1.00 daily cap that is roughly 10 investigations per day at worst-case reservation, more in practice (settled cost is lower; **actual per-call cost is not yet measured except the single Stage 1 run**). Recommendation: the investigator is gated by the existing per-visitor and daily limits and defaults to saved/cached results in the demo.
- Rejected: free-form tool-calling agent loops. They make cost unbounded, break the frozen-prompt discipline, and produce unverifiable behaviour.

### M6 Interactive evidence knowledge graph [PROPOSED]
- Nodes: `Jurisdiction`, `Document`, `Provision`, `Topic`, `Definition`, `CrossReference`, `Facility` (from M5).
- Edges: `contains`, `cites`, `defines`, `cross_references` (from the frozen X-v1 index), `located_in` (facility to jurisdiction, geometric).
- Built offline into `graph.json`; viewer is a small force/tree layout with no external service.
- Edges derived by AI are not allowed; only structural edges from the bundle and X-v1. This keeps the graph an evidence structure, not an opinion.
- Test: every node and edge resolves to a source passage hash or an M5 feature; no orphan edges.

### M7 Evidence readiness matrix and what-if lab [PROPOSED, RENAME]
- **Rename "readiness" to "evidence coverage".** "Ready" implies a project is ready; we only describe our corpus.
- Matrix: jurisdictions (rows) by evidence topics (columns: heliport/vertiport definition, use table, height, noise, FAA notification reference, accessory use). Cell states: `captured_and_cited`, `captured_not_yet_analysed`, `not_captured`. Derived from the bundle and run files; no scoring.
- What-if lab, **conceptual only**: the user changes inputs we can honestly vary (jurisdiction, topic, a placed conceptual marker). The lab then shows (a) which captured provisions are relevant to that jurisdiction and topic, (b) pure geometry such as distance from the marker to the nearest verified facility, labelled "geometric measurement, not a standard". It never outputs allowed/not allowed, never compares to numeric standards we have not captured and cited.

### M8 AI evaluation and execution-trace dashboard [PROPOSED]
- Reads stored traces (existing `results/c2/*` plus new investigator traces).
- Shows per run: result kind badge, model, location, token and cost figures (as recorded), validator outcomes (structural), reviewer observations (separately), and an explicit empty panel "Independent human evaluation: none yet".
- Replay is labelled "Replay of recorded trace, recorded at <time>". It is never animated as if live.
- Does not display accuracy percentages. Gold labels are pending.

### M9 Integrated evidence explorer and brief [PROPOSED]
- One page ties M1 click, M6 graph, M7 matrix and M4 result together; the downloadable brief (extending the current `makeBrief`) adds a provenance appendix: source hashes, result kind, validator outcomes, conceptual-vs-verified legend.
- Brief carries a fixed footer: a human planner decides; semantic entailment not checked.

---

## 5. Dependency and licence assessment

| Item | Finding | Verdict |
|---|---|---|
| CesiumJS | Apache 2.0 [VERIFIED] | KEEP |
| Cesium ion (hosted tiles/terrain) | Free tier is personal / non-commercial; commercial use needs a paid plan; terms forbid embedding ion in a commercially available solution without an integration licence [VERIFIED] | REJECT for public build. Use bundled imagery. |
| Google Photorealistic 3D Tiles | Needs billing + API key + attribution; forbids caching, offline use, machine interpretation (image analysis, object detection) and data extraction [VERIFIED]. Priced at $6.00 per 1,000 root-tile requests after 1,000 free per month at the lowest tier [VERIFIED]; the $200 monthly credit ended Feb 28, 2025 [VERIFIED]. Whether trial credit applies is [UNVERIFIED]. | DEFER. Visualisation only, never feed into analysis. Needs a hard quota and an approval before use. |
| FAA NTAD Aviation Facilities | Updated every 28 days; data.gov metadata lists licence CC0 1.0 [VERIFIED from catalog excerpt; the catalog entry also shows an odd `accessLevel: non-public` field, so confirm on the BTS page before publishing] | KEEP, with a confirm step |
| FAA Digital Obstacle File | Public domain, must not be altered [VERIFIED] | KEEP, unaltered, optional |
| FDOT Open Data Hub / FGDL aviation layers | Exist (FDOT portal; UF GeoPlan hosts aviation layers derived from FAA data) [VERIFIED]. Reuse licence not found. | UNVERIFIED. Prefer FAA NTAD (clear licence) over FDOT/FGDL until terms are read. |
| OpenStreetMap | ODbL: attribution required; share-alike for derived databases; tile.openstreetmap.org has a usage policy and is not a free map API for third parties [VERIFIED] | Keep OUT of M5. If used later: separate layer, attribution "© OpenStreetMap contributors", no merging into our published inventory, own tile source. |
| Overture Maps | Mixed licences; per a community post several themes are ODbL and some CDLA Permissive [partially VERIFIED, secondhand] | UNVERIFIED, not used |
| USGS 3DEP elevation | Not checked this session | UNVERIFIED, not used |
| LangGraph | MIT, v1.2.24, Python 3.10+ [VERIFIED] | KEEP as optional; deterministic state machine acceptable without it |
| Three.js | MIT per general knowledge | UNVERIFIED in this session. Not needed if Cesium renders glTF. |
| glTF format | Open Khronos standard | KEEP as format; per-asset licence check required |
| Cesium for Unity / Unity | See M3 | REJECT for submission |

Design constraint from the Google terms: any capability that analyses imagery or geometry extracted from Google 3D Tiles is prohibited. Our analytics (distance, containment) must run only on our own M5/FAA data.

---

## 6. Verified versus conceptual labelling

Every map or graph object has:

```json
{
  "feature_status": "verified_geographic | derived_measurement | reference_marker | conceptual",
  "source": {"id": "...", "dataset_version": "...", "retrieved_on": "YYYY-MM-DD", "licence": "...", "sha256": "..."},
  "display_label": "fixed text per status"
}
```

| Status | Meaning | Display |
|---|---|---|
| verified_geographic | Location comes from an authoritative dataset we cite | Solid symbol; click shows source |
| derived_measurement | Computed from verified features (e.g. distance) | Dashed line plus method text |
| reference_marker | Place we point to from a cited narrative source | Outline symbol plus citation |
| conceptual | User-placed or illustrative | Hatched symbol, fixed text "CONCEPTUAL. Not a real, proposed or approved site." |

Tests: a conceptual object can never be exported without its label; no object lacking `feature_status` renders.

---

## 7. Real-event trace design

Event schema (one JSON line per event, appended by the orchestrator, not by the UI):

```json
{"run_id":"...","seq":3,"ts":"ISO","node":"validate_quotes","tool":"quote_match.Q-v1",
 "input_sha256":"...","output_sha256":"...","duration_ms":12,
 "result_kind":"live_generated","cost_usd_reserved":0.05,"cost_usd_settled":0.0031,
 "error":null}
```

Rules:
- Emitted only inside the function that did the work; a unit test fails if the dashboard renders an event with no matching stored line.
- Cost fields come from the ledger, never estimated in the UI.
- Replays are labelled as replays. No synthetic delays.

---

## 8. Production versus experimental separation

- Git: branch `experimental/geo-lab`; code under `experimental/`; production directories untouched.
- Cloud: separate Cloud Run service (for example `aerocivic-lab`), separate ledger object in the bucket, separate daily cap (suggest $0.50, to be approved).
- A frozen-file hash check runs in CI of both branches (existing check shows 0 mismatches).
- Promotion rule: nothing moves to production without the full regression suite green plus approval.
- If the lab breaks or runs late, the production URL and the submission are unaffected.

---

## 9. Implementation sequence

Today is Fri Nov 27 evening. About 4.5 working days remain. Dates are plans, not promises.

| Phase | When | Work | Exit gate |
|---|---|---|---|
| 0 Submission essentials | Sat | Confirm live button works in a browser; Apache LICENSE file; gitleaks on history; README with AI credits; decide access code; storyboard demo video | Checklist in `docs/PUBLIC_REPO_CHECKLIST.md` green |
| 1 Data layer | Sat to Sun | `build_inventory.py` (M5), `build_graph.py` (M6), `build_matrix.py` (M7 matrix only), `build_traces.py` (M8 data) | Provenance tests pass; hashes in manifest |
| 2 Viewer | Sun to Mon | M1 Cesium viewer on M5; side panel with M6 links; M8 dashboard page; M9 brief extension | Acceptance tests A1 to A8 pass offline |
| 3 Small investigator | Mon | M4 deterministic 6-node flow behind the ledger; trace emission | Tests T1 to T4 pass; dry-run cost plan approved before any paid call |
| Freeze | Mon night | Feature freeze; bug fixes only; record video Tue | No new features |
| 4 Submit | Tue to Wed 2 PM | Final check, submit by internal target | Form submitted |
| 5 After the event | Later | Unity spike, 3D tiles trial, glTF models, what-if lab beyond geometry | Separate go/no-go |

If any phase slips, drop from the bottom of Phase 3 upward. M4 is the first to go; the evidence graph and map carry the demo without it.

---

## 10. Cost estimates

All figures are estimates; none measured in production except where stated.

| Item | Estimate | Basis |
|---|---|---|
| Static assets in the experimental service | Likely within Cloud Run free tier | Free-tier numbers [UNVERIFIED]; scale-to-zero already used |
| Gemini for M4 | Worst-case reservation about $0.05 per request (flash-lite preset); actual settled cost lower; measured only for one Stage 1 call | Presets in `live.py` |
| Daily Gemini ceiling | $1.00 production; suggest $0.50 for lab | Existing ledger; lab cap needs approval |
| Google 3D Tiles (if ever enabled) | $6.00 per 1,000 root-tile requests after 1,000 free per month | [VERIFIED]; session-to-request ratio [UNVERIFIED]; must set a hard API quota |
| Cesium ion | $0 only if not used | Avoided by design |
| Unity | Unknown | Deferred |
| Egress / GCS | Negligible at demo traffic | Estimate |

Billing note: confirm in the console whether trial credits cover Vertex Gemini; this is still [UNVERIFIED].

---

## 11. Acceptance tests

Run offline unless stated.

| ID | Test |
|---|---|
| A1 | Every M5 feature has source, version, retrieval date, licence, hash, and `feature_status` |
| A2 | Manifest hashes of all static data match files |
| A3 | Default viewer makes zero third-party tile requests |
| A4 | Conceptual objects always show the fixed label, including in the exported brief |
| A5 | Graph: every node and edge resolves to a source passage or M5 feature; no AI-derived edges |
| A6 | Matrix cells derive from bundle and run files; a missing document shows `not_captured` |
| A7 | Banned phrases ("approved site", "suitable site", "complies with") absent in all new pages |
| A8 | No `innerHTML`, `document.write` or `eval(` in new pages |
| T1 | Trace events exist for every node executed; dashboard shows no event lacking a stored line |
| T2 | Replay is labelled as a replay; saved results never display as newly generated |
| T3 | Investigator spend never exceeds the ledger caps (fake endpoint test, as in `test_live.py`) |
| T4 | Quote validation uses frozen Q-v1 and K-v2; frozen-file hash check: 0 mismatches |
| R1 | Existing suites remain green (38 live, 5 UI, 18 D9, 37 D8E, 7 D8D, 40 C-v0.2, 21 D8A, 30 D8C) |
| B1 | Browser QA on a real browser: map loads, panel opens, brief downloads (not yet done for any page) |

---

## 12. Judging-criteria map

| Criterion | M1 map | M4 agent | M5 inventory | M6 graph | M7 matrix | M8 trace | M9 brief |
|---|---|---|---|---|---|---|---|
| Demo video | Strong visual | Moderate | Supports | Strong visual | Moderate | Strong | Supports |
| Live presentation and Q&A | Strong | Risky if live | Supports | Strong | Moderate | Strong for rigour questions | Supports |
| Technical feasibility and implementation | Moderate | High, but cost and verification risk | Strong | Strong | Moderate | Strong | Moderate |
| Meets theme objectives | Strong | Moderate | Strong | Strong | Strong | Supports | Strong |
| Usability and UI | Strong | Moderate | Supports | Moderate | Strong | Moderate | Strong |
| Creativity and innovation | Strong | Moderate | Moderate | Strong | Moderate | Strong | Moderate |
| Future work and scalability | Strong | Strong | Strong | Strong | Strong | Moderate | Moderate |

Reading: M5, M1, M6 and M8 give the best return. M2 and M3 mostly serve "creativity" at high risk, which is why they are deferred.

---

## 13. Two-person task split

Names are placeholders; swap as you prefer.

| Track A (Srishti): data and evidence | Track B (Sami): viewer and platform |
|---|---|
| Phase 0: LICENSE, README, AI credits, gitleaks | Phase 0: live-button browser test, access-code decision, video storyboard |
| `build_inventory.py` and licence confirm for NTAD | Cesium viewer shell with bundled imagery, no ion |
| `build_graph.py` from bundle and X-v1 | Graph and matrix viewers |
| `build_matrix.py`, coverage definitions | M8 dashboard and trace schema |
| Acceptance tests A1, A2, A5, A6 | Acceptance tests A3, A4, A7, A8, B1 |
| Capture more documents (Lakeland, Orlando, FDOT) if time | M4 flow and `/api/investigate` behind the ledger, tests T1 to T4 |

Interface contract between tracks: the JSON schemas in sections 6 and 7 and a `manifest.json` of hashes. Agree these first (about one hour) so both tracks work in parallel.

---

## 14. Risks and open items

- Not yet directly read: suntraxfl.com pages and the FDOT AAM page. Read before quoting.
- Unverified: FDOT/FGDL reuse terms; Overture; USGS 3DEP; Three.js licence; Cloud Run free-tier figures; Unity fee details; trial-credit coverage; SunTrax coordinates; jurisdiction boundary source.
- Palm Beach PDF reuse terms are still unverified.
- Real-browser QA has never been done on any page.
- Gold labels (30) remain pending and must not be created by Claude; no accuracy figures may appear in any new dashboard.
- First real cloud analysis from the browser is not yet confirmed by the user.
- Risk: a visually impressive map can overshadow the evidence message. Keep the evidence panel as the primary element of every view.

## 15. Decisions needed from you

1. Approve building Phases 1 and 2 on the `experimental/` branch (no paid calls).
2. Approve or change the lab daily Gemini cap ($0.50 suggested) before any M4 paid test.
3. Confirm Cesium without ion and no Google 3D Tiles for the submission build.
4. Confirm that M3 Unity is post-event only.

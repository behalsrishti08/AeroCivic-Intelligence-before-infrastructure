# Landscape, differentiation, interoperability, and judging-criteria map

## Existing approaches (what I found by search on 2026-11-27; summaries from search snippets, not full reading)
- **NASA VAMOS** (Vertiport Assessment and Mobility Operations System): vertiport site-suitability modelling plus flight-feasibility simulation, evaluated with regional-planning experts. https://ntrs.nasa.gov/citations/20230007349 , https://technology.nasa.gov/patent/TOP2-298
- **Mineta Transportation Institute, SF Bay Area study** (2023): GIS parameters (safety, access, equity) for vertiport suitability, free data sources. https://transweb.sjsu.edu/node/4118
- **Utah DOT land-use planning for vertiports** (2022): parcel suitability across the Wasatch Front using many spatial datasets (five categories incl. regulatory requirements). https://connect.udot.utah.gov/wp-content/uploads/2022/08/UDOT-Research-Land-use-planning-for-Vertiports.pdf
- **ArcGIS-based AAM mapping** by NEXA Advisors and UAM Geomatics with Esri (airports/heliports as candidate sites, emergency response, airway design). https://mediaspace.esri.com/media/t/1_1pwe24p5
Common pattern: **geospatial suitability scoring**. They answer "where might a vertiport fit?" from spatial layers.

## Defensible differentiation (what AeroCivic does differently)
1. **Evidence-first, not score-first.** Output is cited provisions, official sources, and explicit missing evidence, never a suitability score or a pass/fail.
2. **Missing-evidence discovery.** The Evidence Frontier lists provisions that retrieved pages cite but the corpus lacks (89 unresolved targets on the captured document).
3. **Cross-stakeholder dependency matrix.** One conceptual project seen from SunTrax, FAA, FDOT and local government/industry, with evidence tiers kept apart.
4. **Auditable agent.** Real execution traces, bounded tools, structural citation validation, a budget gate.
5. **Honest limits as a feature.** Every output states it makes no determination and that no agency endorses it.
Not claimed: better site selection than the GIS tools above, accuracy, or coverage beyond one captured document. These tools could be complementary: GIS suitability layers for "where", AeroCivic for "what must be read, by whom, and what is missing".

## Interoperability
- **GeoJSON**: the Stakeholders tab exports a conceptual point plus its five nearest verified facilities (with provenance) as GeoJSON (WGS84). QGIS opens it directly (Layer > Add Vector Layer). ArcGIS Pro: "JSON To Features" or add as a GeoJSON layer. Tested structurally (`test_stakeholders.test_geojson`); **not yet opened in QGIS or ArcGIS** (neither is installed here).
- **CSV** dependency matrix opens in any spreadsheet. **HTML/Markdown** brief prints to PDF.
- Not built: Esri feature-service connector, shapefile/GeoPackage export, WMS/WMTS layers, parcel/zoning-boundary layers (needs official boundary data).

## Judging criteria (seven official criteria as given to us) mapped to evidence
| Criterion | What we can show | Honest gap |
|---|---|---|
| Demo video | Place a conceptual site, inspect the 3D components, open Stakeholders, download the brief, show the Trace tab | Video not recorded; script pending |
| Live presentation / Q&A | Prepared answers: no determinations, sources, tiers, budget gate | Practice and timing |
| Technical feasibility | Local-first stack, strict CSP, gzip/ETag, request-render, tile cache, 100+ offline tests, frozen artifacts | Real Gemini+LangGraph run pending approval |
| Theme objectives (AI for Florida's skies) | Florida inventory (940 records), four stakeholders, AAM planning dependencies | Corpus covers one local document |
| Usability / UI | Task-oriented workspace, search, filters, selectable 3D parts | Items in the improvement list below |
| Creativity / innovation | Cross-stakeholder evidence matrix; missing-evidence discovery | No user study |
| Future work / scalability | Ingest FAA EB 105A and Florida statutes; boundary polygons; utility/fire layers; Cloud Run | Cost model for Cloud Run not measured |

## Visual and product improvement opportunities (recorded, not all done)
1. Statewide base map is Natural Earth raster (coarse, no roads or county lines). A vector basemap needs an approved same-origin source (e.g. a self-hosted extract of public data); not adopted.
2. USGS imagery seams: low-zoom tiles are dark and the Florida-rectangle edge shows, so imagery is hidden above 350 km. Seams between cached and uncached tiles at regional zoom still need a systematic check.
3. Label collisions: clusters, city labels and reference markers are tiered by zoom; no true collision detection yet.
4. Empty contextual panel: replaced by regional intelligence (this change); still no per-region statistics beyond counts.
5. Professional aviation UI: consistent dark/light header, units (nm/ft) shown, but no aeronautical chart styling, no airspace layers (needs authoritative data).
6. Accessibility: tab roles, labels and focus outlines exist; no full keyboard path through the 3D scene and no screen-reader test yet.

## Planning and dependency intelligence: judging-criteria map (2026-11-28)
| Criterion | Evidence now | Still missing |
|---|---|---|
| Demo video | Developer story below; packet markdown export | Recording; real-browser run |
| Live presentation / Q&A | Basis labels (documented / hypothesis / unknown), gaps list, "no determination" line | Rehearsal |
| Technical feasibility | `lab/planning.py`, LangGraph tool, endpoint, 28 planning tests, full suite green, frozen hashes 6/6 | Live Gemini run (Stage S) |
| Theme objectives | Florida cases, FDOT/FAA/NASA sources, 4 stakeholder types | 4 local codes not yet supplied |
| Usability / UI | Packet reachable by API; no new tab | Surfacing in Explore/Plan/Understand needs one-component unfreeze |
| Creativity / innovation | Connects aviation, transport, local planning, research and energy in one evidence-backed packet; design-change consequences | Human-reviewed results |
| Future work / scalability | Per-jurisdiction corpora; KB is data, extendable | Utility/insurance primary records |

### Developer-centered demo (about 4 min)
1. Developer: "one vertiport, one pad, two chargers near SunTrax-like site in Polk/Palm Beach." Open the packet: what it touches, what to check first.
2. Change to 4 pads / 8 chargers: consequences panel shows which items and documented downstream gates are touched (utility, FAA notice, construction).
3. Show order: site control + zoning + FAA notice feed FDOT site approval; utility engagement runs in parallel per FAA page.
4. Who to contact + prepared (unsent) questions per organisation.
5. Delay cases: West Palm Beach hearing concerns (Florida) vs Paris Austerlitz (COMPARATIVE). Say what is unknown.
6. HB 1093: draft vs enacted text flagged for human reading.
Never say approved, compliant, suitable or safe.

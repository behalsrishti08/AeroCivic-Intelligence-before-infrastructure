# Evidence coverage and verification status (2026-11-28)
Actual state, not a target. "Read" means page text was inspected; "identified" means the official location is known and nothing more.

## Regulatory documents
| Source | State | What is verified | What is not |
|---|---|---|---|
| Palm Beach County ULDC Article 4 (`pbc_article4`) | **captured, page-level, searchable** (207 pages) | Retrieval cites document and page; excerpts shown in the app and exports | Edition/date of the captured copy not confirmed against the official site; Article 16 not captured |
| Orlando LDC, Lakeland LDC, Polk LDC | identified only (0 pages captured) | Official landing pages located | Text not ingested, so every local-code question for these places shows as a gap. Needs the official PDFs or Municode export and your reuse review |
| Orlando AAM environmental report (Feb 2021), Orange County feasibility memo (Jun 2026), Palm Beach Art. 16 | identified | URLs and titles | Not read end to end |
| FAA EB 105A and draft AC 150/5390-4 | status read from FAA pages | Current vs draft, 2027-01-11 comment date | Documents not ingested; no provision-level diff |
| FDOT AAM Business Plan (Nov 2025) | **table verified from PDF text** | Title, table name, nine rows, 1,223 kW total (re-added), the "at least 1 MW" statement | Single page unknown (between spread markers 19-20 and 21-22); no charger rating stated |
| FDOT Land Use Compatibility and Site Approval Guidebook (Sept 2024) | listed, **not opened** | Title and date on FDOT's page | Contents; our 18 planning questions are paraphrased topics, unchecked against it |
| NASA vertiport considerations | category list only | 8 categories | Individual considerations not ingested; reuse not reviewed |

## Aircraft and charging
Joby, Archer, BETA, Eve have sourced fields with explicit nulls; Wisk not researched. **BETA 320 vs 350 kW resolved to 320 kW** (spec table, PDF and glossary); 350 kW appears in marketing prose and some press for the same Charge Cube; no separate version found; 350 A (current) is a possible but unconfirmed origin of the 350 figure.

## Datasets (24 inventoried): {'verified_metadata_and_live_query': 1, 'format_verified_parser_tested_on_fixture': 1, 'researched_terms_unread': 1, 'not_found': 1, 'candidate_unverified': 3, 'researched_not_downloaded': 1, 'researched_not_integrated': 1, 'researched_page_empty': 1, 'registry_documented_unverified_live': 2, 'live_tested': 1, 'identified_not_read': 1, 'table_verified_spread_markers_only': 1, 'read_2026-11-28': 1, 'secondary_reports_only': 1, 'not_researched': 5, 'partly_used': 1, 'listed_not_opened': 1}
| Dataset | Status | Integrated | Missing |
|---|---|---|---|
| FDOT Annual Average Daily Traffic (SECTADT) | verified_metadata_and_live_query | yes |  |
| FAA Digital Obstacle File (DOF) | format_verified_parser_tested_on_fixture | yes | real DOF file |
| Polk County Property Appraiser parcel data | researched_terms_unread | no | terms; a parcel-only (no owner) extract |
| Polk County / Lakeland zoning and future land use | not_found | no | official layer URL |
| Orange County FLU and zoning MapServer layers | candidate_unverified | no | live probe result |
| City of Lakeland community development MapServer | candidate_unverified | no | layer list |
| LEHD Origin-Destination Employment Statistics (LODES v8.4) | researched_not_downloaded | no | Florida file download; terms |
| EIA electricity retail sales and price (API v2) | researched_not_integrated | no | API key; reuse terms |
| Electric retail service territories (HIFLD Open, archived) | candidate_unverified | no | live service check; current official host |
| Florida Geographic Data Library | researched_page_empty | no | dataset list; terms |
| FEMA National Flood Hazard Layer | registry_documented_unverified_live | yes |  |
| USFWS National Wetlands Inventory | registry_documented_unverified_live | yes |  |
| Census TIGER roads | live_tested | yes |  |
| FAA/NREL Vertiport Electrical Infrastructure Study | identified_not_read | no | full reading; page citations |
| FDOT Advanced Air Mobility Business Plan: Florida's Aerial | table_verified_spread_markers_only | no | exact single page; reuse review |
| FAA AAM infrastructure page (EB 105A, draft AC 150/5390-4) | read_2026-11-28 | yes |  |
| Florida HB 1093 (2026) | secondary_reports_only | no | statute text |
| National Transportation Noise Map | not_researched | no | everything |
| EPA AirData | not_researched | no | everything |
| NSRDB, PVWatts, REopt | not_researched | no | API key; terms |
| Aviation Weather Center | not_researched | no | everything |
| USAspending | not_researched | no | everything |
| National Transportation Atlas Database | partly_used | no | terms |
| FDOT AAM Land Use Compatibility and Site Approval Guideboo | listed_not_opened | no | PDF; page-level text; reuse review |


## 2026-11-28 04:xx Verified evidence foundation (real files)
| Document | Publisher / edition | SHA-256 (first 16) | PDF pages | Authority | Status |
|---|---|---|---|---|---|
| EB 105A Vertiport Design | FAA AAS-100, Dec 27, 2024 | 4eaa3696d9e527bc | 67 | guidance, voluntary (PDF p4) | ingested, scope official |
| AAM Land Use Compatibility and Site Approval Guidebook | FDOT Aviation, Sept 2024 | 4269c2d61a68add6 | 39 | state guidance, cites F.S. 330.30/333, FAC 14-60.005 | ingested |
| AAM Business Plan | FDOT, Nov 2025 | 93194a50ef6e3427 | 25 (two-page spreads) | state plan; 1,223 kW table PDF p12 | ingested |
| Vertiport Considerations: A List and Overview | NASA et al., Aug 2022 | 9f454768997f8ee2 | 26 | research paper; considerations, not requirements | ingested; 18 groupings confirmed p3; "over 450" p1; item lists are figures, OCR-extracted (467, approximate) |
| Chapter 14 AVIATION | City of Lakeland Code of Ordinances | 68496c2ea34d | 209 text chunks (no page numbers in a docx) | local ordinance for the airport only | ingested under Lakeland; contains no vertiport/heliport/landing-pad terms; **not** the land development code |
| FAA DOF 12-FL.Dat | FAA, data currency 09/27/26 (README dated 2026-05-21) | zip 3eedb38b…; file 4ecca530… | 44,236 records | official data; 11,396 verified, 32,840 unverified | parser validated on 100% of records; `obstacles_near` tool |

Coverage now: local code pages exist only for Palm Beach (Art. 4) and the Lakeland airport chapter; Orlando and Polk County still have none; official guidance is read for FAA EB 105A, FDOT Guidebook, FDOT Business Plan, NASA. Printed page numbers are heuristic labels stored beside the PDF page index (`printed_page`, `labels: heuristic`); the PDF index is authoritative. Tables are kept as layout text (`has_table` flag), not parsed cell by cell. Remaining missing: see docs/ACQUISITION_MANIFEST.md (4 manual, 8 blocked on your reuse review).
SunTrax re-run vs original brief: official sources captured 0 -> 2 issues, excerpts 0 -> 3 (all federal/state guidance, labelled), local code pages 0 -> 0 (unchanged); see results/suntrax_rerun_vs_original.json.

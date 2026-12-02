# Demonstration workflow, adoption assessment and judging map
## A. Demonstration workflow (eight steps; each names its evidence)
1. **Conceptual SunTrax-area location**: set the point 28.10376, -81.88522 (conceptual, not a surveyed site).
2. **Jurisdiction resolution**: panel shows unincorporated Polk County, basis point-in-polygon; stale "Palm Beach" selector is overridden by geography (offline stress test S1).
3. **Infrastructure configuration**: 1 pad, assumptions panel; 3D inspection shows an illustrative layout, labelled conceptual.
4. **Real evidence investigation**: stakeholder brief for SunTrax, FAA, FDOT and local. Polk local code: gap stated (identified source `polk-ldc`, no pages captured until ingested). Other three sections still show evidence. With Stage S approved, an LLM-planned LangGraph run shows real execution events.
5. **Change one → four pads**: "Run decision impact brief".
6. **Cross-stakeholder ripple**: affected issues, documented FAA/FDOT/local sequence links, potential conflicts, re-search status per changed assumption.
7. **Cited comparative brief**: export Markdown/HTML/CSV/JSON; each finding lists supports, basis and review flags.
8. **Human review**: finding-level flags; saved investigation with hash-chained audit trail; review status set by a person.
**Status:** steps 1-8 pass offline tests and a Node DOM stand-in. NOT yet verified in a real browser (the running server predates the new endpoints). Step 4's Polk local-code pages need ingestion; Gemini step needs approval.

## B. Industry adoption assessment
- **Intended users**: city/county planners (zoning, comprehensive plan), airport and FDOT aviation staff, FAA-facing consultants, SunTrax-type test-site operators, AAM developers scoping a site. Early users = planners writing or reviewing a first heliport/vertiport provision.
- **Existing workflow problems (documented)**: guidance spread across toolkits and agencies that must be hand cross-referenced (UDOT, NCDOT, FDOT pages); few jurisdictions have a vertiport category and rely on discretionary permits (law-firm note, Oct 2026); FAA guidance changing (EB 105 → 105A → draft AC 150/5390-4).
- **Integration opportunities**: export GeoJSON/CSV into GIS or planning suites; link to a jurisdiction's Municode copy; share a saved investigation with its audit log; future supersession checks on FAA documents.
- **Data governance**: private working copies of sources (corpus is git-ignored); reuse note per source reviewed before ingest; no personal data; no cloud upload of corpus; model calls only after explicit approval, capped; every output carries source id, version, retrieval date.
- **Limitations**: corpus coverage (Palm Beach code only today); keyword retrieval; trigger rules authored by us; no semantic entailment check; no legal advice; boundary data currency; no engineering validation.
- **Measurable pilot success criteria (proposed, to agree with a pilot partner)**:
  1. Time for a planner to list the provisions and agencies touched by a one-pad→four-pad change, vs their current process (stopwatch, same task, N≥5 planners).
  2. Share of cited pages a reviewing planner marks relevant (human-labelled, ≥2 reviewers, agreement reported).
  3. Count of material provisions/agencies the planner finds missing from the brief (recall proxy).
  4. Zero wrong-jurisdiction citations in the pilot set.
  5. Planner-rated usefulness and trust (survey), plus % of findings where "requires review" was judged appropriate.
  No target values are claimed; none have been measured.

## C. Judging-criteria map (verified vs pending)
| Criterion | Verified now (offline) | Remaining gap |
|---|---|---|
| Demo video | Workflow in A passes tests | real-browser run, screenshots, recording |
| Live presentation / Q&A | honest-limits docs, competitive table with sources | rehearsal |
| Technical feasibility | LangGraph engine info, point-in-polygon, gated Vertex adapter, 18 suites green, frozen hashes 6/6 | live Gemini run; live GIS validation; official corpus ingestion |
| Theme objectives (AI for Florida's skies) | AAM zoning evidence across four stakeholders in Florida | Polk/Lakeland/Orlando code pages not yet ingested |
| Usability / UI | component panel, impact button, exports | real-browser usability check |
| Creativity / innovation | change-ripple + gap-first jurisdiction integrity, separated eval design | human-reviewed results |
| Future work / scalability | lazy cached geo layers, per-jurisdiction corpora, pilot criteria | supersession checks, more jurisdictions |

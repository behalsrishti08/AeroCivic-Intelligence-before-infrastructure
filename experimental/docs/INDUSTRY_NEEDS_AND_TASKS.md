# Industry needs, differentiation and professional tasks (research notes, 2026-11-27)
Sources were found by web search on 2026-11-27 and summarized in our words; titles and URLs are listed so each can be checked. No endorsement, partnership or agency review is implied.

## What the sources show about documented needs
- **Planners get toolkits and guides, not an evidence workbench.** Utah DOT publishes a vertiport siting and land-use guide (UT-25.03, Jan 2025, https://rosap.ntl.bts.gov/view/dot/80399) and an AAM toolkit with a draft ordinance framework (https://airmobility.udot.utah.gov/?p=3358). North Carolina published a 2026 zoning framework (NCDOT "Advanced Mobility NC Zoning Framework"). APA's PAS Report 606 "Planning for Advanced Air Mobility" (https://planning.org/publications/report/9286262/). These are static documents a planner must read and cross-reference by hand.
- **Roles are split across levels.** FAA's community resources page says local governments carry zoning, land-use compatibility and engagement (https://www.faa.gov/aam/community_resources). The UDOT framework tells local officials to coordinate with FAA and the state early and lists FAA Forms 7480-1 and 7460-1 as ordinance tools. Florida's FDOT AAM summary points to Florida Administrative Code 14-60.005 site approval (https://fdotwww.blob.core.windows.net/sitefinity/docs/default-source/aviation/fdot-aam-executive-summary---june-28-2022-final.pdf).
- **Few places have a "vertiport" zoning category.** A law-firm note (Clark Hill, Oct 2026) says localities will likely lean on conditional or special use permits and similar discretionary tools.
- **Guidance is moving.** FAA EB 105 (2022) was replaced by EB 105A (Dec 27, 2024), and a draft AC 150/5390-4 would cancel EB 105A and AC 150/5390-2D (https://www.faa.gov/regulations_policies/advisory_circulars/index.cfm/go/document.information/documentID/1045778). Version currency is a real planner problem.

## Defensible differentiation (and its limits)
1. Provision finder tied to the **resolved jurisdiction**, with explicit gaps instead of another place's rules. Measured offline (task T4, `results/diffbench_offline.json`): both RAG arms returned five pages from the wrong jurisdiction; AeroCivic did not.
2. **Change-impact view** across SunTrax, FAA, FDOT and local perspectives, with each link labelled documented, derived or hypothesis. Static toolkits do not do this; we did not find a tool that does, but we did not exhaustively survey commercial products, so we do not claim uniqueness.
3. **Version-aware citations** are a planned strength, not yet built: the manifest records a source version, but no automated supersession check exists.
Not claimed: compliance checking, site suitability, safety, design validation, engineering-grade layouts.

## Realistic professional tasks (each is a "find and cite, then a human decides" task)
- **Local planner (Polk County, unincorporated):** "A developer proposes 3 pads and a terminal near SunTrax. Which of our code pages mention heliports, and what is missing?" Expected: explicit local-code gap until Polk documents are ingested.
- **Local planner (Palm Beach):** Compare the provisions touched when pads go 1→3 and a terminal is added; export a brief for the file.
- **FAA-facing reviewer:** List the documented sequence (local zoning → Form 7480-1 → FDOT site approval) and which steps a changed assumption touches.
- **FDOT aviation staff:** Which FAC 14-60 questions does a changed charging assumption raise, and which sources are identified but not yet read?
- **SunTrax research team:** Track assumptions across a test configuration and see which stakeholders' open questions change.

## Mapping to the seven judging criteria (what exists vs what is pending)
| Criterion | Evidence in repo | Pending |
|---|---|---|
| Demo video | scripted workflow: locate → configure → change → impact brief | recording; browser verification of new UI |
| Live presentation/Q&A | `docs/` pitch text, honest-limits list | rehearsal |
| Technical feasibility | real LangGraph engine, geo point-in-polygon, 100+ offline tests, frozen hashes | live Gemini smoke (needs approval); live GIS validation |
| Theme objectives | AAM zoning provisions for Florida, four stakeholders | more local corpora |
| Usability/UI | 3D conceptual inspection, component panels, exports | real-browser verification |
| Creativity/innovation | change-impact across stakeholders, gap-first jurisdiction integrity | none |
| Future work/scalability | cached lazy GIS layers, per-jurisdiction corpora | supersession check, more jurisdictions |

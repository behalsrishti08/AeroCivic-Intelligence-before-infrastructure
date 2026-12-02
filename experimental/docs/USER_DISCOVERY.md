# AeroCivic — Evidence-Based User Discovery (secondary research)

Prepared 2026-11-28. **No interviews were conducted and none are implied.** Every claim is tagged:
**[D]** documented in a cited source · **[I]** our interpretation · **[H]** hypothesis needing interviews.

## 0. Method and limits
- Ten sources you named were read on 2026-11-28 via a page/PDF fetch tool that returns a model-written extract, plus one search for the DOE tool. **Page numbers, tables and figures below come from those extracts and must be checked against the PDFs before being cited publicly.** The NASA PDFs, the APA PDF (only the landing page and contents were read) and the VHB GIS viewer itself were not read in full.
- Undated pages: VHB Orange County page (only a 2026 footer), Utah toolkit page. FAA pages show "last updated" 2026-10-16 and 2026-10-23 and change often.
- Secondary research cannot show what planners *actually do day to day*, what they would pay for, or whether they would trust AI output. Those are [H].

## 1. Sources
| # | Source | Date | Used for |
|---|---|---|---|
| 1 | FDOT AAM Business Plan | Nov 2025 | Engagement phases; electrical example; Hub |
| 2 | FDOT AAM Land Use Compatibility & Site Approval Guidebook | Sep 2024 | Roles, approval workflow, challenges, Appendix B checklist |
| 3 | NASA NTRS 20220007100, Mendonca et al., "AAM Vertiport Considerations: A List and Overview" | 2022-06-27 | 450+ expert considerations |
| 4 | NASA NTRS 20230007349, Sheth, "VAMOS!" | 2023-06-12 | Site assessment + simulation tool |
| 5 | City of Orlando AAM page | undated; workshop 2023-12-05 | Workshops, stakeholders |
| 6 | VHB Orange County AAM Feasibility | undated | Parcel GIS, staff viewer |
| 7 | FAA Infrastructure & Operations Considerations | updated 2026-10-16 | Developer duties, energy |
| 8 | FAA AAM infrastructure (airports) | updated 2026-10-23 | EB 105A, draft AC 150/5390-4, forms, changes |
| 9 | APA PAS Report 606, Cohen/Shaheen/Wulff | 2024-03-08 | Planner roles and challenges |
| 10 | Utah DOT vertiport toolkit page | undated | Developer steps, checklist |
| 11 | NREL/FAA Vertiport Electrical Infrastructure Study (search result only) | FY24 | Energy-tool landscape |

## 2. Who the users are
**Local-government AAM planner** (county/municipal planning, engineering, environmental, fire rescue) [D 2, 5, 6, 9]
- Check whether zoning and future land use allow vertiports; if not, rezoning, plan amendment or ordinance [D 2].
- Hold pre-application meetings, review conceptual site plans, coordinate cross-agency review and public hearings [D 2].
- Recommended practice: tie zoning approval to a favorable FAA determination and an FDOT site approval order [D 2].
- Update comprehensive plans and codes; engage stakeholders who have little history working together [D 9].
- Protect against property-rights exposure (Bert J. Harris Act) with their attorney [D 2]; VHB built an air-rights framework for Orange County [D 6].

**Infrastructure developer / proponent** [D 2, 7, 10]
- File FAA Form 7480-1 at least 90 days before construction (7460-1 on federally obligated airports, with ALP and NEPA) [D 2, 8].
- File FDOT Airport Site Approval Order with ownership, diagram, geodetic map, zoning determinations, nearby aviation facilities [D 2].
- Estimate load, then confirm grid capacity with the utility early [D 1, 7, 10]; screen sites for airspace class, obstacles, zoning, parcel size, emergency access [D 1].

**Secondary:** FAA, FDOT (state site approval and licensing), utilities, fire/emergency, airport sponsors, SunTrax-type research operators [D 2, 10]. [I] We serve them as *reviewers of the brief*, not as primary users.

## 3. Existing workflow (as documented)
```mermaid
flowchart TD
  A[Idea / candidate site] --> B[Screen: zoning, FLU, airspace, obstacles, parcel, emergency access]
  B --> C[Pre-application meeting with local government]
  C --> D{Zoning allows vertiport?}
  D -- no --> E[Rezoning / plan amendment / ordinance]
  D -- yes --> F[Utility contact: load estimate, grid capacity, upgrade time]
  E --> F
  F --> G[FAA Form 7480-1 or 7460-1 airspace review]
  G --> H[FDOT Site Approval Order: 21-day notice, 2-year validity]
  H --> I[Local approval, often contingent on FAA + FDOT]
  I --> J[Build, then FDOT license/registration]
  G -. FAA notes vertiport reviews are running long .-> G
```
Sources: [2] workflow steps; [8] review timing. [I] The order is not strictly linear; FAA advises running utility agreements and electrical permits in parallel with other permits [D 7].

## 4. Evidence-backed problem inventory
| ID | Problem | Evidence | Status |
|---|---|---|---|
| P1 | Many parallel approvals (local, FAA, FDOT, utility) with no single view | [2] workflow; [10] "FAA review does not replace local/state approvals" | D |
| P2 | FAA vertiport guidance is interim and changing: EB 105A current; draft AC 150/5390-4 would cancel it; comments due 2027-01-11 | [8] | D |
| P3 | Airspace reviews are slower than the 90-day goal for vertiports | [8] | D |
| P4 | Charging loads are large and uncertain; utility upgrades can take years; public maps show no available capacity | [1] p.23–24, grid steps; [2] | D |
| P5 | FDOT planning baseline ≥1 MW per vertiport; its illustrative 2-charger example totals 1,223 kW | [1] | D |
| P6 | Community impacts (noise, downwash, visual) not fully known because operations have not begun | [2], [9] | D |
| P7 | Fire departments may lack lithium-ion battery protocols | [2] | D |
| P8 | Local staff need screening tools and training | [1] Local Government AAM Toolkit; [6] staff GIS viewer | D |
| P9 | Hydrogen storage has no national guidance; charging-station siting criteria in development | [8] | D |
| P10 | Stakeholders have little experience working together | [9] | D |
| P11 | Engagement is broad (300 officials/planners, 20 workshops) but the plan records no specific stakeholder concerns | [1] | D (a gap in the record) |
| P12 | How much time a planner loses assembling evidence across these documents | none | H |
| P13 | Whether planners would act on AI-surfaced evidence | none | H |

## 5. Jobs to be done
- **Planner:** "When a vertiport application or inquiry arrives, help me see which of my rules apply, what is missing, who else must weigh in, and what to ask the applicant, so my review is defensible." [I from 2, 9]
- **Developer:** "Before I spend on a site, show me the approval path, the airspace/zoning/utility unknowns and the power I must request, so I know what could stop the project." [I from 1, 2, 7, 10]
- **Both:** "When the plan changes (pads, chargers), show what else changes and who must be told." [I; the decision-impact idea has no direct document support, so it is a hypothesis about value [H]]
- **Both:** "Tell me when guidance changes and what it replaces." [I from P2]

## 6. Competing and complementary tools
| Tool | What it does (documented) | Overlap | Our position [I] |
|---|---|---|---|
| FDOT Engagement Hub (planned) [1] | Central platform for info sharing, stakeholder input, progress tracking; monthly coordination | Stakeholder coordination | Complement; not yet released, so no feature comparison is possible |
| FDOT Local Government AAM Toolkit (forthcoming) [1] | Training on land use and site approval | Local guidance | Complement; could cite it once published |
| DOE JOET electric load planning tool [7] | Under development to model energy needs of a potential AAM site. **Not mentioned in the FDOT plan**; it appears on the FAA page. Status and features unknown | Energy | Possible competitor or data partner; do not claim parity |
| NREL tools (REopt, DISCO, SMART-DS) with FAA/NREL study [11] | Utility-oriented grid and DER analysis | Energy depth | Far deeper; we offer a planning-level sketch that routes to these |
| NASA VAMOS [4] | Weighted site suitability + fast-time flight simulation, tested with experts from four metro areas | Site screening | More analytical; scoring-based. We deliberately give no suitability score |
| VHB Orange County GIS viewer [6] | Parcel-based vertiport potential; staff viewer | Closest to us | Bespoke consultancy; features undocumented |
| Utah DOT toolkit [10] | Developer steps, checklist, law and resource spreadsheets | Evidence and checklists | Static; we make it location-specific |
| FDOT Guidebook Appendix B [2] | ~19-question local checklist, discretionary | Checklist | Strong seed for our open-question list |
| APA PAS 606 [9] | Education/framework | Background | Citation source |

## 7. Opportunities for AI [I unless noted]
Meaningful: finding and citing the passages that bear on a specific site; assembling a per-jurisdiction gap list; tracking what changed between FAA versions; drafting a coordination brief for a human to edit. Not meaningful or risky: scoring suitability, predicting approval, computing engineering results by language model. Trust and adoption factors [H, partly echoed by D]: exact citations to official text, clear current-versus-draft labels, visible gaps ("not captured" instead of silence), human sign-off, no approval language. NASA's and FAA's own framing is that the FAA issues an airspace review, not a safety certification [D 2].

## 8. NASA 450+ considerations as knowledge base / benchmark
- **What it is [D 3]:** Paper from SME input at NASA AAM Ecosystem Working Groups, Oct 2021; categories: siting, design, regulations, safety, environmental impact, social acceptance, equity, operational integration. Authors include a City of Los Angeles planner.
- **Reuse [D 3]:** distribution Public; "portions may include copyright protected material"; no specific licence stated. **Must be reviewed before ingesting or redistributing**; your REUSE_REVIEWED.json gate applies.
- **Fit [I]:** good as a *coverage checklist* (do our issue categories span NASA's categories?) and as a benchmark of "did the tool surface considerations an expert list contains". Weakness: expert-derived, not jurisdiction-specific, how items were screened is undescribed, so it measures breadth, not correctness. Not a ground truth for compliance.
- **Proposed use:** after review, map our 23 open questions to NASA categories (counts only); report uncovered categories as gaps. No score claims.

## 9. Feature matrix: essential vs optional
Essential = tied to a documented problem; Optional = attractive but unsupported by the sources.
| Feature | Documented driver | Class |
|---|---|---|
| Jurisdiction + zoning/FLU lookup with explicit "not available" | P1, [2] zoning check | **Essential** (zoning data remains a gap for Polk) |
| Cited regulatory evidence, current vs draft FAA labelled | P2, P9 | **Essential** |
| Approval-path / stakeholder dependency view | P1, P10 | **Essential** |
| Open-question list (seeded by Appendix B) | P11, [2] | **Essential** |
| Energy planner: kW vs kWh, utility handoff, reference scenario | P4, P5 | **Essential** (build next, deterministic) |
| Regulatory change tracking (EB 105A → draft AC) | P2 | **Essential**; currently manual, only text notes |
| One shared brief export | P1, P10 | **Essential** |
| Airspace/obstacle context (DOF) | [1] screening, [8] | Important; blocked on user-downloaded DOF file |
| 3D facility | none specific | **Optional**, contextual support only |
| Layout "what changes" comparison | none direct | Optional until interviews [H] |
| Scenario/graph/trace/evaluation views | none | Optional (advanced drawer; already moved) |
| Passenger-demand, economics, weather | partial | Later (P1/P2 in your brief) |

## 10. Updated UX priorities (task-first)
Current stages are Explore/Plan/Understand over components. Recommended wording around professional tasks, same three stages, no new screens:
1. **Explore → "Check the site"**: jurisdiction, what rules apply, what data exists and what is missing.
2. **Plan → "Define the facility"**: pads, chargers, power; the 3D view stays a small contextual preview rather than the main canvas for planners.
3. **Understand → "Prepare the review"**: approval path, who must be consulted, open questions, energy handoff to the utility, one brief.
Add a persistent "What changed in guidance" notice (FAA draft vs current) in the brief. Persona switch (planner / developer) changes wording and default questions only.

## 11. Research-informed pitch (claims limited to documented facts)
"Vertiport approvals run through local zoning, FAA airspace review, state site approval and a utility, and the FDOT guidebook says power needs are large and uncertain and FAA guidance is still interim. AeroCivic assembles, for one Florida site, the cited official passages, what is missing, who must weigh in and a first power estimate, and hands a planner or developer one brief. It finds and cites; it never approves, scores or certifies."
Do not say: "saves time", "validated by planners", or "FDOT/FAA partner". [H] until tested.

## 12. Questions for Monday's industry conversations
Planners: Which application trigger starts your review? Which documents do you open first? Where do you lose time (zoning, airspace, utilities, fire)? What would you refuse to trust from software? Do you need citations to the page? How do you track FAA draft vs current? Would you share a brief with the applicant? What data do you lack (Polk zoning/FLU)? Developers: What do you estimate before calling the utility, and what does the utility ask back? How long did airspace review take you? Which unknown stops projects most? Utilities: What load inputs do you need (charger kW, schedule, simultaneity)? FAA/FDOT (if present): Is a cited gap list useful to reviewers or a burden? Would you rather receive structured briefs or nothing? Everyone: What would make you stop using this tool?

## 13. Recommended implementation changes
1. **Energy planner (deterministic, new `lab/energy.py`)** with the FDOT 2-charger reference scenario (loads 3+30+132+700+5+10+10+135+198 = 1,223 kW, verify against the PDF) and test; output kW vs kWh, assumptions, "not site capacity", utility questions. No substation-implies-capacity claim.
2. **Regulatory change panel:** current EB 105A vs draft AC 150/5390-4 with dates (comments due 2027-01-11), sourced from register entries.
3. **Seed open questions** from FDOT Appendix B categories (cite, paraphrase only).
4. Rename stage labels to task wording (copy only).
5. Planner/developer wording switch.
6. NASA category coverage report after reuse review.
7. Do **not** add suitability scoring, passenger-demand forecasts or new dashboards before interviews.

## 14. Evidence limitations summary
Extracts, not full texts; undated pages; no interviews; FDOT plan "records no specific stakeholder concerns" so user needs are mostly inferred from guidance documents written *for* these users, not *by* them; FAA pages are living documents.

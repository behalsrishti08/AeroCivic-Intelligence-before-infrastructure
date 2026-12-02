# Planning research findings (developer / planner view)

Status: research notes for the planning and dependency capability. Generated cases table comes from `data/kb/delay_cases.json`; every item carries a basis label. **No delay estimates, costs, approval sequences or outcomes are invented.** Nothing here is a compliance, approval, suitability, safety or engineering determination.

## What was built
- 8 domains, 34 considerations (basis: {'documented': 25, 'documented_research': 4, 'unknown': 2, 'documented_secondary': 2, 'hypothesis': 1}), 20 edges, 15 organisations, 40 draft questions (none sent), all 18 NASA groupings mapped.
- Deterministic packet (`lab/planning.py`): what the proposal touches, what to investigate, documented order/overlap, delay risks, who to contact, prepared questions, evidence, missing information.
- Wired to the LangGraph investigator as tool `planning_considerations` (HeuristicPlanner rule), `POST /api/lab/planning`, and `coordination.planning_summary`. UI unchanged (frozen).

## Documented ordering (only what sources state)
- Site control, zoning/land use and FAA airspace notice are inputs to FDOT site approval; zoning and FAA notice may run in parallel.
- FDOT site approval, local building permits and wetlands/stormwater precede construction; construction precedes operations.
- FAA infrastructure page: engage the utility early and pursue utility agreements and electrical permits in parallel with other permitting.
- `no_dependency_found` pairs mean absence of evidence, not independence.

## Delay and outcome cases (from primary/secondary sources as labelled)
| Case | Label | Documented cause | Basis | Limits |
|---|---|---|---|---|
| wpb-cityplace | FLORIDA | Not a delay or failure. Approval of a zoning amendment is not construction, FAA clearance or operation. | stated by source for the concerns; outcome per news report | News snippet only; the commission record was not read; date of the vote not confirmed from a primary source. Later steps (FAA, FDOT, utility) are not covered. |
| suntrax-vertiports | FLORIDA | No delay cause is documented. The two milestones (vertiport operational, test flights begin) are different, so the difference is not evidence of delay. | not established | Snippets only. One entity holds the land, funding and regulatory role, which most developers do not; it is a poor model for a private developer's timeline. |
| mco-vertiport | FLORIDA | No delay cause documented. The outcome of the operator solicitation was not found. | not established | Snippets only. A demonstration vertiport is not a commercial operation. |
| miami-beach-heliport | FLORIDA | Opposition from some neighbours; others supported it. No outcome known to us. | stated by source | A heliport, not a vertiport; used only as a local analogue for the hearing path. Outcome unknown. |
| faa-review-time | COMPARATIVE (non-Florida) | Review workload or complexity is not given as a cause; only the fact that reviews run longer is stated. | stated by source (fact), cause not stated | Federal, not Florida-specific. No actual durations given. |
| paris-austerlitz | COMPARATIVE (non-Florida) | A missed mandatory consultation step, per the law-firm analysis; the decision text itself could not be read here. | stated by legal commentary | Different legal system; temporary experiment; commentary, not the judgment. The lesson is about process, not about merits. |
| haines-heliports | COMPARATIVE (non-Florida) | Noise under the local conditional-use criteria, per local reporting. | stated by local news | Heliports in a small borough; local news; not Florida. Shows that conditional-use criteria can make noise decisive. |
| osaka-dubai | COMPARATIVE (non-Florida) | Not applicable (completions). | stated by sources | Company and trade press; different regulatory systems; government-led or event-driven. Completion is not commercial success. |

## Gaps (stated, not filled)
- No Florida vertiport cancellation or denial with a stated cause was found
- No primary court or commission record was read (all via commentary or snippets)
- No documented utility-driven delay for a vertiport project was found; the utility lead-time statement comes from FDOT guidance, not a case
- Insurance and financing delays: no project-level record found

## Open items requiring a human
- Read the enrolled text of Florida HB 1093 (draft c2 shows preemption; Senate summary of the passed bill does not). Treated as not law.
- FDOT June 2022 recommended minimum standards PDF not fetched; identity and version unverified.
- Utility capacity, interconnection lead time, insurance and financing terms: unknown; no value assumed.
- 350 kW per charger is our inference; FDOT Business Plan states 700 kW (2 chargers) + 523 kW.

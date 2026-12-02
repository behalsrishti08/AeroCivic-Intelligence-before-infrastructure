# AeroCivic differentiation: capability analysis (implementation status stated for each)

Status words: **Built** = code exists and passes tests here. **Partial** = some parts built. **Untested** = built but not rendered in a real browser/engine. **Planned** = nothing built. Weights of the seven criteria are NOT confirmed in our documents (docs/JUDGING_RUBRIC.md); the 70-point total is taken from the team. Scores below are not predictions; "Contributes to" says which criterion the capability serves.

## Why a RAG chatbot, map or dashboard is not enough
Every team can generate those with a coding assistant. What a team cannot get from a template is (a) a defensible account of what is NOT known, (b) traceable, replayable AI behaviour, and (c) evidence tied to places. AeroCivic's lane is **planning-evidence intelligence with an auditable gap model**. Public repositories from other teams in this event (found by search) emphasise operations: route planning, traffic prediction, safety copilots. A planning-evidence, gap-aware platform is a different lane.

## Architectural inspiration (general knowledge, NOT verified in this session; no proprietary implementation copied)
| Platform | Idea we adapt | What we do NOT do |
|---|---|---|
| ArcGIS | Layered features with metadata and source provenance | No Esri code, formats or services |
| Palantir Foundry | An ontology: typed objects (Jurisdiction, Document, Provision, Facility) linked to sources, with lineage | No claim of an equivalent platform; our graph is a small structural graph |
| Cesium | Open 3D globe, glTF models, own data layers | No ion, no Google tiles |
| NVIDIA Omniverse | Digital-twin idea of linking scene objects to data | No USD/Omniverse build; Unity is a separate time-boxed experiment |

## Capabilities
Each row: 1 problem, 2 why AI, 3 authoritative data, 4 integration, 5 demo and evaluation, 6 rubric.

### F1 Evidence Frontier (Built)
1. **Problem.** USDOT Pillars 2 and 4 name missing data and authority confusion between federal and state/local levels. A zoning page cites other articles and statutes; a planner cannot tell what they have not read.
2. **Why AI.** The model-free index finds references; AI is needed next, to read the uncaptured targets once captured and to explain how they relate. The frontier tells the agent and the planner WHAT to fetch.
3. **Data.** Captured Palm Beach Article 4 (207 pages) and the frozen X-v1 cross-reference index (regex; completeness not claimed). Real result today: 89 unresolved targets (56 local code, 31 Florida statute, 2 federal regulation); top capture priorities are Article 2.B, 2.C, 5.E.
4. **Integration.** Allow-listed agent tool, computed at the end of every investigation, shown in the workbench, and drives the corpus capture plan (what to capture next).
5. **Demo and evaluation.** Demo: investigate "definition of heliport or vertiport"; page 135 shows its dependency on F.S. 125.022(4). Tests: 7 (tier mapping, only-unresolved, ranking, arg validation, agent integration, replay, no "requires" language). Not evaluated for completeness (X-v1 is regex).
6. **Rubric.** Creativity and innovation; technical feasibility; theme objectives.

### F2 Verified vs conceptual spatial workbench (Built, 2D verified; 3D Untested)
1. **Problem.** Planners need to reason about places without mistaking a sketch for a site.
2. **Why AI.** The map is not AI; AI is used to retrieve evidence for the selected place. The differentiator is the enforced labelling schema.
3. **Data.** FAA/BTS NTAD Aviation Facilities (public-domain licence per data.gov metadata, unconfirmed): NOT yet loaded (needs one command on the Mac). Today: 3 schematic jurisdiction markers and SunTrax Heliport 67FA as a reference marker from a secondary source.
4. **Integration.** Click map, conceptual marker, nearest facilities, jurisdiction choice, investigation, what-if, brief.
5. **Demo and evaluation.** Tests: provenance schema (7), geometry (4), UI wiring against the real server (8), page logic (9). Not browser tested; CesiumJS not installed here.
6. **Rubric.** Usability and UI; creativity; theme objectives; demo video.

### F3 Bounded agentic investigator (Built with a deterministic planner; model-driven planner Planned, needs approval)
1. **Problem.** Real questions need several retrieval steps and an honest stop when evidence is missing.
2. **Why AI.** Choosing the next tool from observations (widen terms, read a page, inspect references, check coverage) is a judgement a model can make; a fixed pipeline cannot adapt.
3. **Data.** Same corpus; tools are the existing validators (Q-v1, X-v1).
4. **Integration.** LangGraph-compatible graph (falls back to a local engine here; real LangGraph untested until installed on the Mac), 8 allow-listed tools, step and model-call budgets, real trace events.
5. **Demo and evaluation.** Offline tests with mock planners: happy path, gap, widening, invalid decisions, budgets, hostile arguments (21 tests). Model-driven behaviour is NOT demonstrated yet. The model planner makes no claim until Stage A below is approved and run.
6. **Rubric.** Technical feasibility; creativity; future work.

### F4 What-if evidence differential (Built)
1. **Problem.** Comparing how several jurisdictions treat the same topic is slow.
2. **Why AI.** Retrieval across jurisdictions is automated; model-based summaries are deferred.
3. **Data.** Captured corpus; coverage matrix.
4. **Integration.** Takes the conceptual marker; outputs geometry and per-jurisdiction per-topic pages. No suitability, approval, score or ranking exists in the code (tested).
5. **Demo and evaluation.** Palm Beach vs Orlando shows retrieval vs an explicit "no documents captured" gap. 7 tests.
6. **Rubric.** Meets theme objectives; usability; creativity.

### F5 Replayable observability (Built)
1. **Problem.** Judges and regulators cannot trust AI behaviour they cannot inspect.
2. **Why AI.** The trace covers AI and non-AI steps alike.
3. **Data.** Hashes of real inputs and outputs per step; stored Stage 1 run records.
4. **Integration.** Trace table in the workbench; `replay_check` re-runs and compares hashes (deterministic planner: identical).
5. **Demo and evaluation.** Show a run, replay it, show identical hashes; show a different question diverging. Stored 404 runs are shown as failed calls, not results. Replay does not apply to live model output (non-deterministic); there we store, not replay.
6. **Rubric.** Technical feasibility; live Q&A.

### F6 Evidence knowledge graph (Partial)
Built: 345 nodes and 1,126 edges from structure only (jurisdiction, document, page, cross-reference target, known gap, topic); no AI edges. Missing: visual layout, federal and state document nodes (not captured). Rubric: creativity; theme; future work.

### F7 Original glTF vertiport pad and eVTOL (Untested)
Two low-poly models generated by our own script; structure validated (accessor bounds, indices). They have NOT been rendered in Cesium. Feasibility verdict is pending that test. Labelled illustrative, not a specific aircraft. Rubric: demo video; creativity.

### F8 Unity experiment (Planned; see UNITY_FEASIBILITY.md). Separate from the main application.

### F9 Community and transportation considerations (Planned)
The Strategy names noise, privacy and land-use data gaps. We can surface where noise provisions are missing (today: Article 5.E not captured), and link NASA community-noise research as reference only. We will NOT model noise.

### F10 Corpus expansion (Planned; reuse unverified)
FDOT page lists the Land Use Compatibility and Site Approval Guidebook (Sept 2024), Recommended Standards, Roadmap, Business Plan (Nov 2025), toolkit documents. The page states no reuse terms (footer is an FDOT copyright notice). Until reuse is cleared we link and cite; we do not republish text. The FDOT PDF itself could not be fetched in this session.

## Judging map (seven criteria, weights unconfirmed)
| Criterion | Strongest contributors |
|---|---|
| Demo video | F2 map flow, F1 frontier reveal, F5 replay |
| Live presentation and Q&A | F5 (inspectability answers "how do you know"), F1 (what it does not know) |
| Technical feasibility | F3, F5, tests, cost controls |
| Meets theme | F4, F1, F2 |
| Usability and UI | F2 workbench, plain-language labels |
| Creativity and innovation | F1, F3, F2 labelling schema |
| Future work and scalability | F10, F6, F8, F9, model-driven F3 |

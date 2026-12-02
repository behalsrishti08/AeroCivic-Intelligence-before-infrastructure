# Evaluation and industry-adoption plan

Nothing here is a result. These are tasks and success criteria to run with mentors, judges or planners. Timings below are placeholders to be MEASURED, not claims. AeroCivic finds and cites provisions and gaps; a human planner decides. It makes no compliance, suitability, approval, certification or endorsement finding.

## Three realistic planning tasks

### Task 1: SunTrax test-program planner ("what does our next test need from everyone else?")
- **Existing workflow (hypothesis to confirm):** read FAA EB 105A, the FDOT AAM page, Fla. Stat. 332.15 and 330.30 separately; keep a private spreadsheet of open questions; email each office.
- **AeroCivic workflow:** place a conceptual pad near SunTrax, set assumptions (pads, charging, aircraft class), open Stakeholders, read the four perspectives, download the brief and CSV.
- **Deliverable:** one Cross-Stakeholder Planning Brief with an issue matrix, evidence tiers, unresolved questions and a suggested-actions register.
- **Success criteria (measure):** (a) minutes from scenario to a brief the planner would circulate (target: under 10; baseline measured by timing the manual route on the same scenario); (b) number of issues in the brief the planner had not listed beforehand; (c) share of cited sources the planner can open and confirm; (d) planner rates "would I circulate this to FDOT/FAA?" 1-5.

### Task 2: FDOT aviation planner ("what changes if the local jurisdiction or scale changes?")
- **Existing workflow:** reconcile local zoning, the FDOT site-approval sequence and FAA notices by hand for each candidate site.
- **AeroCivic workflow:** open the same scenario in two jurisdictions (Palm Beach, captured; Orlando, gap), use change-impact analysis, then Save and Compare the two investigations.
- **Deliverable:** a comparison of issues touched, evidence gaps and the documented sequence (local zoning, then FAA notice, then FDOT site approval).
- **Success criteria:** (a) planner finds the documented sequence and the federal-state tension without being told; (b) every gap shown is one the planner agrees is a real gap; (c) false-confidence check: planner never reads a gap as "no requirement"; (d) time to compare two scenarios versus manual.

### Task 3: Local infrastructure planner ("which provisions do I read first, and who else must see this?")
- **Existing workflow:** keyword-search a municipal code PDF, then ask colleagues which other agencies matter.
- **AeroCivic workflow:** Investigate with a heliport/vertiport question, review pages found with cross-reference frontier, then open Stakeholders for the shared action register.
- **Deliverable:** a reading list of page-level citations plus an action register with suggested stakeholder categories.
- **Success criteria:** (a) precision and recall of pages against the planner's own list (the planner's list is the gold; AeroCivic never creates gold labels); (b) cross-references the planner missed that the frontier surfaced; (c) number of unsupported statements found in the brief (target 0); (d) saved investigation reopened with a verified audit chain.

## Baselines to run (all offline and free first)
Palm Beach: keyword baseline vs agentic stand-in (already in `data/compare_offline.json`: 45 pages versus 45 pages plus 6 gaps plus 9 official-source lookups; that is a retrieval comparison with no accuracy claim). Orlando and Lakeland produce gaps only. Paid model comparisons wait for approval (stage S, then D, E).

## Stakeholder interview questionnaire (10 minutes, mentors and judges)
1. Which of SunTrax, FAA, FDOT, local government or industry do you work closest to?
2. Today, how do you learn what the other three need before a vertiport proposal moves? How long does it take?
3. Which of the issue rows (land use, state site approval, FAA notice, design criteria, hazard zones, noise, power, ground access, accessibility, research handoff) would you add, rename or remove?
4. For the dependency sequence shown (local zoning, FAA notice, FDOT site approval), is it correct for vertiports? What is missing?
5. The potential conflicts listed are prompts to reconcile. Which would you want escalated, and to whom?
6. Would you trust a brief that separates captured, identified, missing and assumed evidence? What would make you stop trusting it?
7. What must be true before you would circulate a brief like this outside your office (review step, sign-off, version stamp)?
8. Which official documents should we ingest first? Do you know of a current version we should use?
9. What would a pilot with your office need (data, access, legal review)?
10. One thing the tool must never say.
Record answers verbatim with consent; do not report them as agency positions.

## Mapping to the seven judging criteria
| Criterion | What demonstrates it | Status |
|---|---|---|
| Demo video | scripted path: statewide, SunTrax, place site, 3D, Stakeholders, change-impact, brief download | pending (to record) |
| Live presentation / Q&A | honest-limits slide; evidence tiers; frozen-hash and no-spend gate | prepared in docs |
| Technical feasibility | real LangGraph engine verified, offline test suites (see PROGRESS_LEDGER), measured performance, gated Vertex adapter | implemented and tested; live smoke pending approval |
| Theme objectives | AAM zoning provisions found, cited, gaps surfaced for four stakeholders | implemented (one captured local code) |
| Usability / UI | stakeholder bar, dependency graph, brief exports, label collision handling | implemented; visual verification pending restart |
| Creativity / innovation | cross-stakeholder dependency graph with evidence-basis labels and change-impact | implemented |
| Future work / scalability | ingestion pipeline, official-source register, Cloud Run production unchanged | pipeline tested on fixtures; real documents pending a user-run fetch |

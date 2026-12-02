# Judging rubric alignment (internal working document)

The official rubric totals 70 points across seven categories. **The weight of each category has not been confirmed to us, so this document treats the seven as equally important and assumes no individual weights.** Re-check the official rubric text before final submission, including the exact wording of each criterion and of the theme.

Dates: working prototype for **Monday 30 Nov office hours**; internal final submission **Wednesday 2 Dec, 2:00 PM**; official deadline 2 Dec, 4:00 PM. A **future-work question is mandatory in judging**, so criterion 7 has a prepared answer (end of this file).

Status words: **Exists** = in the repository and tested here. **Prepared** = written but not run or checked on the Mac. **Missing** = not done. **Proposed** = a plan only; never to be shown as built.

## 1. Demo video (3 to 5 minutes)

| | |
|---|---|
| Existing evidence | Three guided scenarios in the app built on real saved results (S1 vertiport definition, S2 conditional heliport approval, S3 responsible abstention). Evidence brief download. Script below. |
| Missing deliverables | The recorded video. A final take on the Mac with the real browser. |
| Acceptance tests | Length between 3:00 and 5:00. Shows the three scenarios without error. Says "saved results" on screen. Never says approved, compliant or suitable. Mentions the incomplete claim-level run honestly. Ends with future work. Audio is clear. |
| Remaining tasks | Rehearse on Sun 29 Nov. Record Tue 1 Dec. Review by both teammates by Tue evening. Export and store two copies. |

Script (about 4:30): 0:00 the planner's problem (finding the rule is slow and the source matters). 0:30 choose Palm Beach on the coverage map; point out Lakeland and Orlando are hollow, not captured. 1:00 Scenario 1: definition with exact quote and page; open the captured PDF page. 1:45 Scenario 2: conditions and thresholds (1,000 feet, Class A approval); say plainly that the claim-level run did not finish for this question. 2:45 Scenario 3: noise abstention, then Lakeland no-evidence state. 3:20 Knowledge Base: version, source, hash verification. 3:45 Evaluation Lab as the separate technical module: methods, cost, the incomplete run banner, no gold labels yet. 4:15 future work (roadmap). 4:30 close.

## 2. Live presentation and Q&A

| | |
|---|---|
| Existing evidence | Tested app that starts with one command; docs/experiment_log.md; D8D audit and D8E report for honest answers about limits. |
| Missing deliverables | Slides (or a live walkthrough plan), a one-page backup of the three scenarios (screenshots), a Q&A sheet. |
| Acceptance tests | Whole demo works with the Wi-Fi off. A backup exists if the browser fails. Both teammates can answer: What does it not do? Where does each answer come from? What happens when evidence is missing? How do you know it is right (answer: we don't yet, gold labels pending, and we say so)? |
| Remaining tasks | Split speaking parts. Two rehearsals (Tue 1 Dec). Prepare answers to the likely hard questions below. |

Likely questions: Is this legal advice? (No; evidence finder, human planner decides.) Why only Palm Beach? (Capture is manual and verified; Lakeland and Orlando are next.) How accurate is it? (Not measured: no independent gold labels yet.) What if the AI is wrong? (Every quote is checked against the page; nothing is shown as a determination; abstention is first-class.) What does it cost? (Saved runs cost about USD 0.09 in total on this key; the app itself makes no paid calls.)

## 3. Technical feasibility and implementation

| | |
|---|---|
| Existing evidence | Corpus of 207 hash-verified pages. Retrieval systems A, B1, B2 with reproducibility checks. Claim-level pipeline C-v0.2 with quote matching and wording checks. Execution layer E-v2 with run status, retry policy and 402 stop. Local app (stdlib only) with 18 passing integration tests, plus 37 E-v2 tests and the earlier suites. Frozen hashes verified. |
| Missing deliverables | A complete claim-level run (Stage 1 is prepared, needs your approval). Real-browser check. Docker build on a machine with Docker. |
| Acceptance tests | `python3 -I aerocivic/test_d9.py` 18/18. `test_d8e.py` 37/37. Frozen hash checks all OK. App starts in under 3 seconds with no network. |
| Remaining tasks | Stage 1 then audit. Mac browser QA on Chrome and Safari. Docker build and run. Keep all claims in slides consistent with the evaluation lab. |

## 4. Meets theme objectives

| | |
|---|---|
| Existing evidence | The app addresses finding and citing municipal zoning provisions for vertiports and aviation facilities in Florida. Planning Workspace, Knowledge Base and Evidence Review serve planners, FDOT staff, municipalities and developers. |
| Missing deliverables | A written statement tying the project to the exact theme text (we have not re-read the official theme statement in this sprint). Real coverage beyond Palm Beach. |
| Acceptance tests | A slide states the theme in the organisers' words and shows which parts of AeroCivic meet it. The app never claims approval or suitability. At least one other jurisdiction is captured if time allows; if not, the app says so plainly. |
| Remaining tasks | Re-read the official theme and rubric. Capture Lakeland and Orlando (docs/MANUAL_CAPTURE.md), then add them with `document_classification.json` entries and `build_data.py --force`. |

## 5. Usability and user interface

| | |
|---|---|
| Existing evidence | Workflow in three steps (jurisdiction, question, evidence). Plain-language status messages instead of model jargon. Keyboard navigation, skip link, focus outlines, contrast-checked navy and blue palette, responsive layout, reduced-motion support, no external resources. Evidence brief download. |
| Missing deliverables | A real-browser check on Mac and a phone-width check. A screen-reader pass. One person outside the team trying the three scenarios. |
| Acceptance tests | A first-time user completes Scenario 1 in under two minutes without help. Tab order reaches every control. Text zoom to 200% stays usable. No screen shows model or retrieval jargon without explanation. Lakeland and Orlando show a clear no-evidence state. |
| Remaining tasks | Sami to run the Chrome, Safari and narrow-window pass. One outside tester. Fix what they find. |

## 6. Creativity and innovation

| | |
|---|---|
| Existing evidence | Abstention treated as a feature, not a failure. Every claim tied to an exact, machine-checked quotation on a numbered page. Applicability conditions, exceptions and dependencies shown with each claim. Honest execution status (what did and did not finish). Hash-verified knowledge base with authority types kept apart. The evaluation lab shows the system's own failures. |
| Missing deliverables | A one-slide explanation of what is new compared with a chatbot over documents. |
| Acceptance tests | A judge can state the difference in one sentence after the demo: "it shows where each rule is written and says when it cannot find one." |
| Remaining tasks | Write the slide. Keep claims modest: the quote check is structural, not proof of meaning. |

## 7. Future work and scalability

| | |
|---|---|
| Existing evidence | Roadmap in the Knowledge Base view, each item marked "Proposed, not built" and paired with what already exists. Document schema already stores version, capture date, URL, hash and superseded documents. E-v2 runner supports staged, spend-limited reruns. |
| Missing deliverables | A one-slide roadmap with an order and rough effort. Named owners if the project continues. |
| Acceptance tests | Each roadmap item states what exists today and what is not built. No proposed feature appears as implemented anywhere in the app, slides or video. |
| Remaining tasks | Slide. Rehearse the answer below. |

Prepared answer to "What is the future work?" (about 45 seconds): "Today AeroCivic covers one document, Palm Beach County Article 4, and we have not measured accuracy because independent gold labels are still pending. Next: first, add Lakeland, Orlando and then more Florida jurisdictions, plus FDOT and FAA guidance kept separate as technical guidance. Second, regulatory versioning: dated snapshots, an as-of date, and warnings when an answer rests on superseded text. Third, geospatial integration: link a parcel to its zoning district so the right rules are retrieved; it would still produce evidence, never a suitability or approval finding. Fourth, professional human review: reviewer sign-off per claim with an audit trail, and measured accuracy once independent labels exist. None of these four is built yet; the knowledge base already stores the version, source and hash fields they need."

## Cross-cutting rules for all seven criteria

- Show saved results as saved results. The app header says "Live AI: OFF"; the video and slides must say the same.
- Never describe the Dev-10 claim-level run as complete. It is 3 of 10 finished.
- Never say a location is approved, suitable or compliant.
- Do not present proposed features as implemented.
- Do not quote accuracy numbers: none exist.

---
## Addendum, 27 Nov: official requirements read from the organisers' page (screenshots)

Confirmed: the seven criteria and the 70-point total match this file. **Individual weights are not shown**, so we still assume none.

Dates corrected: **video and form due Wed 2 Dec, 4:00 PM (firm, no late entries). Event Thu 3 Dec: check-in 12:30 PM (not checked in by 1:00 PM = not judged), judging 1:00 to 3:00 PM, awards 3:00 PM, at Florida Poly, Lakeland.** Bring charged laptop, demo already open.

Eligibility requirements (failing one can disqualify, so they outrank polish):
| Requirement (organisers' wording, paraphrased) | Status today |
|---|---|
| App must integrate an LLM **and be hosted on Google Cloud Platform with public access** | **NOT MET.** App is local, with "Live AI: OFF". Highest priority. |
| Working functional prototype; mockups without functional backend integrations do not qualify | **AT RISK.** Only saved results plus keyword search are live. |
| User-friendly interface | Built; needs real-browser and outside-tester check |
| Public GitHub repo, clear docs, complete setup instructions | Not done (repo public? README final?) |
| Open-source license in repo | **Not chosen** |
| No secrets in public repo; no real personal or sensitive data | Needs a scan of files and git history before going public |
| Original work; AI coding tools allowed and must be credited in README; copying a matching existing repo disqualifies | Credit Claude Code and others in README |
| Video 3 to 5 min, narrated, includes **live walkthrough**, explains problem, key features, **role AI plays**; .mp4/.mov, 720p/1080p, team name in file name; uploaded via the form (no YouTube/Drive links); enter exact file name | Not recorded |
| Team of 2 to 4, students at a Florida college | OK (2) |
| GCP credits covered by sponsor; **teams pay LLM costs** | Our OpenRouter key: USD 1 limit, about 0.91 left |

Judges include FDOT AAM staff (Maloney, Platt), who will test regulatory accuracy, and software, cloud and security people. Open the repo and play the video in an incognito window before submitting.

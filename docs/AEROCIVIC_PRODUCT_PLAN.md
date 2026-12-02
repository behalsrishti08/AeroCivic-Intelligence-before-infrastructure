# AeroCivic product integration plan (Sprint D9)

AeroCivic: AI-assisted planning evidence for Advanced Air Mobility. Team: Srishti Behal and Sami El Yaagoubi. Prototype for Mon 30 Nov office hours; internal submission Wed 2 Dec, 2:00 PM (official 4:00 PM). Rubric mapping: `docs/JUDGING_RUBRIC.md`.

It finds and cites provisions in captured documents. It does not decide compliance, approval or site suitability.

## 1. Audit result

| Area | Working | Incomplete | Blocker |
|---|---|---|---|
| Corpus | Palm Beach Article 4: 207 pages, hash-verified, versioned | Coverage not verified; Art. 16, 2.B, 5.E, Tables 4.A.9.A-B, F.S. 125.022(4) not captured; p.133 matrix needs a human read | None for the prototype |
| Other documents | Ingestion pipeline and knowledge-base schema | Lakeland, Orlando, FDOT, FAA not captured | Manual capture (your time) |
| Retrieval A, B1, B2 | Saved runs, reproducible (B2 reran twice: identical top-5 on 10/10) | None | None |
| C-v0.1 | 10 real saved answers with checked quotes | Not claim-level | None |
| C-v0.2 | Validators frozen; Dev-10 run saved | Run finished only 3 of 10 (truncation, HTTP 402, unsent) | Stage 1 rerun needs your approval and spend-limited key |
| E-v2 execution layer | Built, frozen, 37 offline tests | Never run live | Same approval |
| Review v4.1 page | Built, DOM-stand-in tested | Not checked in a real browser | Mac check |
| AeroCivic app | Built this sprint; 18 integration tests | Not checked in a real browser or on Docker | Mac check; Docker needs a Docker host |
| Gold labels | Annotation workbook | 0 of 30 labelled | Independent annotators |

Shortest path chosen: **reuse everything, add a thin offline product layer.** The AI engine is untouched (no C-v0.3). The app reads saved artifacts through a build step and serves them with the Python standard library.

## 2. Architecture

Diagram: `docs/aerocivic_architecture.svg`.

```
captured PDFs (+ SHA-256) -> ingestion (passages.jsonl, juris.json, document_classification.json)
   -> retrieval A / B1 / B2 and analysis C-v0.1 / C-v0.2 (saved runs; E-v2 for any new run)
   -> aerocivic/build_data.py  ->  aerocivic/data/bundle.json (hashes of every source)
   -> aerocivic/server.py (stdlib, 127.0.0.1, read-only)  ->  browser UI with four modules
```

| Module | Where | Source of data | Kind shown |
|---|---|---|---|
| Planning Workspace | `static/index.html` | bundle + live keyword search over captured pages | saved real run, saved deterministic, live keyword search (no AI) |
| Knowledge Base | same | bundle + `/api/verify` re-hashing | verified facts |
| Evidence Review | same | C-v0.2 claims or C-v0.1 citations, evidence brief download | saved real run |
| AI Evaluation Laboratory (separate technical module) | same | A, B1, B2, C-v0.1, C-v0.2, costs, completion, reproducibility | saved |

Data modes, always labelled: **Live AI: OFF** (the app makes no model call and reads no API key). **Saved real run**: a model run that was really made on 2026-11-24. **Saved result, no AI**: deterministic retrieval. **Live keyword search**: computed on request, no AI. **Synthetic demonstration data: none in this build**; the builder refuses synthetic or mock runs.

## 3. Data policy

Binding regulations, technical guidance and research literature are separate groups in the knowledge base. Each ingested document needs a person-written entry in `aerocivic/data/document_classification.json`; the builder refuses to guess. Placeholders for Lakeland, Orlando, FDOT and FAA are marked "Not ingested" with no invented version, URL or hash.

Adding a jurisdiction: capture (docs/MANUAL_CAPTURE.md) -> ingest -> add classification entry -> `python3 aerocivic/build_data.py --force` -> `python3 -I aerocivic/test_d9.py`. Keyword search and the knowledge-base listing then work at once; saved AI analysis for the new documents needs a new, approved run.

## 4. AI reliability in the product

Failures are shown, not hidden: the Evaluation Lab opens with "INCOMPLETE: 3 of 10 ...", each question view says "Did not finish: the answer was cut off" or "No evidence available", and abstentions are labelled as not proof that no rule exists. Quote checks are described as structural. Every result carries "Not reviewed by a human".

## 5. Engineering

Input validation (length, allow-listed jurisdictions and documents, integer page range), read-only GET server, Host-header check, loopback-only bind unless explicitly overridden, CSP and no-store headers, no `innerHTML` in the page, no external resources, API key never read or stored (tested with a fake key in the environment), graceful states for missing bundle and missing evidence.

**Local startup (Mac, no installs needed beyond Python 3):**
```bash
cd ~/Desktop/AAM-Planning-Evidence
python3 aerocivic/server.py            # then open http://127.0.0.1:8770
```
Rebuild data after new results: `python3 aerocivic/build_data.py --force` (needs openpyxl, already in your .venv).
Tests: `python3 -I aerocivic/test_d9.py` (expect 18/18).

**Docker plan (written, not built or run):** `aerocivic/Dockerfile` and `.dockerignore`. Build `docker build -f aerocivic/Dockerfile -t aerocivic .`; run `docker run --rm -p 127.0.0.1:8770:8770 -e AEROCIVIC_ALLOWED_HOSTS=localhost aerocivic`. Publishing the port on 127.0.0.1 keeps it local. A public deployment would first need a reverse proxy with TLS and a review of hosting of the captured PDF.

## 6. Test and deployment checklist

- [ ] Freeze checks all OK (FROZEN_HASHES, FROZEN_C2_PREREG, FROZEN_C2E_EXEC).
- [ ] `test_d9.py` 18/18, `test_d8e.py` 37/37, `test_c2.py` 40/40, `test_d8c.py` 30/30, `test_d8d.py` 7/7.
- [ ] App starts with one command; `/api/health` says `live_inference: false`.
- [ ] "Verify hashes now" in the Knowledge Base shows every artifact verified.
- [ ] Chrome and Safari: scenarios 1 to 3 work; keyboard-only run-through; 200% zoom; narrow window.
- [ ] PDF links open the captured copy at the right page.
- [ ] Evidence brief downloads and reads correctly.
- [ ] Wi-Fi off: whole demo still works.
- [ ] `docker build` and `docker run` succeed on a machine with Docker.
- [ ] `grep -r "sk-or" .` finds nothing in the repo.
- [ ] Open-source license chosen and added (required before submission; not yet chosen).

## 7. Remaining tasks (proposed split; adjust to your strengths)

| Srishti | Sami |
|---|---|
| Approve and run Stage 1 (docs/RUNBOOK_C2_E2.md), paste output for audit; decide on Stages 2 and 3 | Browser QA on Chrome and Safari, keyboard and zoom pass, phone-width check |
| Capture Lakeland and Orlando; give classification entries | Docker build and run test on a Docker host |
| Read the p.133 matrix and enrolled HB 1093 against the PDF | Demo video: script, record, edit (docs/JUDGING_RUBRIC.md) |
| Re-read official theme and rubric; confirm weights if published | Slides and screenshots backup |
| License choice and submission form | README polish (draft: docs/README_DRAFT.md), repo tidy |
| **Both:** independent annotation of the 30 gold labels (separate, without seeing model outputs), two rehearsals, outside tester | |

Timeline: Fri 27 Nov Stage 1 and capture start. Sat 28 browser QA, Docker, capture. Sun 29 video draft, slides, fixes. **Mon 30 office hours with a working prototype.** Tue 1 Dec video final, rehearsals, outside tester, README final. **Wed 2 Dec 2:00 PM internal submission**, 4:00 PM official.

## 8. November 30 demonstration readiness

- [ ] Server starts from a clean terminal with one command.
- [ ] Scenario 1 (PBC-01), Scenario 2 (PBC-04), Scenario 3 (PBC-07 and Lakeland) each take under one minute.
- [ ] Screenshots of all three saved as backup.
- [ ] Stage 1 outcome known (answered, truncated or not run) and the Lab shows it truthfully.
- [ ] One sentence ready for: what it does not do; why only one jurisdiction; how accurate it is (not measured yet).
- [ ] Both teammates can run the app and answer the future-work question.

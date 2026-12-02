# AeroCivic: planning evidence for Advanced Air Mobility (README draft)

Hackathon: Florida Polytechnic, "Cleared for Takeoff: AI for Florida's Skies". Team: Srishti Behal, Sami El Yaagoubi.

AeroCivic helps a planner find and cite the provisions of municipal zoning that bear on a vertiport or heliport. It shows the exact quotation, the page, and the conditions and exceptions around it. **It does not decide compliance, approval or site suitability. A human planner decides.**

## What is in this prototype

| Module | Purpose |
|---|---|
| Planning Workspace | Pick a jurisdiction and a question; see evidence with plain-language status. Three guided scenarios. |
| Knowledge Base | Captured documents with version, source, capture date and SHA-256 (re-verifiable in the app). Binding regulations, technical guidance and research literature are kept apart. Roadmap marked "Proposed, not built". |
| Evidence Review | Claim-by-claim view with quotation, page, applicability, exceptions; downloadable evidence brief. |
| AI Evaluation Laboratory | Separate technical module: retrieval methods, claim-level pipeline, costs, completion status, failures. |

## Honest status

- Corpus: Palm Beach County Unified Land Development Code Article 4 (207 pages). Lakeland, Orlando, FDOT and FAA are **not captured yet**.
- The app makes **no AI calls** ("Live AI: OFF"). It shows results of real runs made on 2026-11-24 and labels them as saved, plus a live keyword search that uses no AI.
- The claim-level (C-v0.2) development run is **incomplete: 3 of 10 questions finished.** A controlled rerun is prepared but not executed.
- Accuracy is **not measured**. Independent human gold labels (30) are pending.
- Quote checks are structural (the text appears on the cited page); they do not prove the meaning is right.
- No result is reviewed by a human.

## Run it (Mac, Python 3, no installs for the app)

```bash
cd ~/Desktop/AAM-Planning-Evidence
python3 aerocivic/server.py          # open http://127.0.0.1:8770
python3 -I aerocivic/test_d9.py      # expect 18/18
python3 aerocivic/build_data.py --force   # rebuild data (needs openpyxl)
```

Docker (plan, not yet built): see `aerocivic/Dockerfile`.

## Repository map

- `aerocivic/` app (server, static UI, bundle builder, tests)
- `aam_baseline/` retrieval and analysis systems, E-v2 execution runner, tests
- `results/` saved runs and traces (frozen; do not edit)
- `captured/` source PDFs; `docs/` plans, audits, runbooks, experiment log

## Security

Read-only local server bound to 127.0.0.1; no API key is read or stored; no external resources are loaded.

## Roadmap (proposed, not built)

Florida-wide ingestion; regulatory versioning with as-of dates; geospatial parcel-to-zoning linking (evidence only); professional human review with audit trail and measured accuracy.

## License

Not yet chosen (required before submission).

## Live analysis (optional, server-capped)

With `AEROCIVIC_LIVE=1` and a Google Cloud project, the app can send retrieved pages to Gemini 2.5 Flash on Vertex AI using the **same frozen C-v0.2 prompt and validators** as the research runs. Every answer is labelled: newly generated, cached (earlier model output), or saved from the 24 Nov 2026 development runs (not newly generated). A persistent server-side ledger enforces a daily dollar cap, request caps and per-visitor limits; billing alerts are not relied on. Quote checks are structural, nothing is human-reviewed, and no accuracy has been measured. See `docs/RUNBOOK_VERTEX.md`.

## Credits

AI coding assistance (Anthropic Claude), runtime model (Google Gemini 2.5 Flash), libraries and source-document publishers: see `NOTICE` and `docs/PUBLIC_REPO_CHECKLIST.md` section 5.

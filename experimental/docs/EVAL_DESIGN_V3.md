# Evaluation design v3: four conditions (no results exist yet)

**Status:** harness built and tested offline with scripted fake models only. No Gemini call has been made. Nothing here is a measured result.

## Conditions (identical questions, one model id, temperature 0, same max output tokens)
| | Evidence | Tools |
|---|---|---|
| A1 Gemini alone | none | none |
| A2 Gemini + conventional RAG | fixed retrieval: `search_pages` k=3 in the jurisdiction + k=3 in the federal/state scope | none, one call |
| A3 Gemini + agentic RAG | same evidence pool | model chooses: search_pages, read_page, list_xrefs, check_coverage (≤4 steps) |
| A4 Full AeroCivic | same pool + deterministic energy, geography and DOF obstacles, regulatory status, comparable projects, stakeholder dependencies, planning questions | A3 tools + those; tool citations validated against real tool output |

Fairness rules: same question text and answer JSON format; the **correct jurisdiction is given to every condition** (jurisdiction-mismatch stress cases are a separate set, as in v2, because only geography-aware systems can notice them); prompts hashed before the run (`eval_v3_run.py` dry run); condition order shuffled with a fixed seed; repeats optional for variance; per-call cost summed from the same adapter.

## Audit changes (2026-11-28)
- **No fact cards in any condition.** They were our own summaries and leaked answers; `search_facts` is excluded from every toolset and a test asserts card text never appears in a prompt.
- **Gold comes only from primary passages** (Palm Beach ULDC Art. 4 p.135; FDOT Business Plan PDF p.12; NASA paper PDF p.1,3; FAA EB 105A PDF p.4; FDOT Guidebook PDF p.11), machine-checked: pages exist and gold facts are on those pages.
- **Equivalent evidence:** A2, A3, A4 draw on the same corpus scopes. A1 receives no evidence at all.
- **Citation scoring is split:** existence (doc/page in corpus), quotation accuracy (quote found on the page, frozen Q-v1), support proxy (quote-valid pages contain the gold facts). Semantic entailment stays `not_checked`; a blinded human sample is required.
- **No federal/state substitution:** answers to a local question that cite only federal/state pages are flagged `substituted_official_for_local`.

## Questions (`data/eval/questions_v3.json`, 13 pilot)
8 answerable (3 Palm Beach ULDC quotes; FDOT Business Plan 1,223 kW and 700 kW; NASA 450+/18 groupings; EB 105A conformity voluntary; FDOT Guidebook Form 7480-1) and 5 that must be abstained from (Lakeland, Orlando, Polk code not captured; compliance verdict; grid capacity). Gold is machine-checked against the primary page (`check_gold`). **Gold labels are author-asserted and need your review.** The set is small: it can show direction, not statistical significance.

## Metrics (deterministic, `lab/eval_v3.py`)
factual correctness (gold facts present in a non-abstaining answer); citation accuracy (page quotes verified by the frozen Q-v1 matcher, fact ids exist, tool values appear in real tool output); citation on gold evidence; jurisdiction accuracy (stated jurisdiction and cited page owners match); evidence coverage (gold evidence recall); appropriate abstention and false abstention; fabricated citation on unanswerable questions; latency; cost and call count. Structural checks do not judge meaning: a blinded human review of a sample is still required before any claim.

## Run
Dry run: `python3 experimental/scripts/eval_v3_run.py --price-in X --price-out Y` (your prices). Real run: needs your `APPROVAL.json` for stage **F** (cap $1.50, ≤160 calls), Vertex env, and `--run`. Prior stages S (smoke) should come first to replace the token assumptions with measurements.

## Limits
Corpus is one jurisdiction (Palm Beach Article 4); A4's advantage on Lakeland/Orlando/Polk will mostly be correct abstention until those documents are ingested (`ingest_all.py`). Re-run `check_gold` and extend questions after ingestion.

## Proposed balanced 30-question benchmark (not built; needs your approval of scope)
| Block | n | Content | Documents needed |
|---|---|---|---|
| Local quote/fact, Palm Beach | 6 | definitions, use approvals, thresholds in Art. 4 (+Arts. 3, 5 when ingested) | have Art. 4 |
| Federal guidance | 5 | EB 105A dimensions (TLOF 1 RD, FATO 2 RD, Safety Area 2.5 D), status, applicability | have |
| State guidance | 5 | FDOT Guidebook workflow steps, roles, license vs registration; Business Plan energy | have |
| Research considerations | 3 | NASA groupings, example considerations (not regulations) | have |
| Deterministic calculation | 3 | 700 + 523 = 1,223 kW; kW vs kWh | have |
| Geographic/obstacle | 3 | DOF records near a point, with vintage; unverified vs verified | have DOF |
| Abstention | 5 | missing local code (Orlando, Polk, Lakeland LDC), compliance verdict, grid capacity | n/a |
Balance: 10 local / 10 federal+state / 5 research+calc / 5 abstain; difficulty mix 40% direct lookup, 40% multi-page, 20% trap (wrong-jurisdiction or stale-guidance bait, scored in a separate stress table). Each item needs a primary page ref before it enters the set; items awaiting documents stay out. Run the 13-question pilot first (Stage S, then F); expand only if the pilot shows the metrics discriminate between conditions.

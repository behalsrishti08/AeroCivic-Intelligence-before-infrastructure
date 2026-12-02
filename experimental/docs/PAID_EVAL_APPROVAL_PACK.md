# Paid evaluation approval pack (Gemini + LangGraph). NOTHING HERE HAS BEEN RUN.

Status: **prepared, not approved, not run.** No paid call, deployment or publication has happened. `experimental/APPROVAL.json` does not exist and Claude never creates it.

## What would be evaluated
One cross-stakeholder investigation for a conceptual site, run two ways on the same 9 issue questions (`lab/stakeholders.ISSUES`):
1. **Controlled-RAG baseline**: `RulePlanner`, one keyword search per question (existing AeroCivic retrieval path).
2. **Bounded agentic workflow**: `LLMPlanner` (Gemini) choosing among 9 whitelisted tools (`search_pages, read_page, list_xrefs, evidence_frontier, topic_terms, check_coverage, verify_quote, nearest_facilities, official_sources`) plus a final structured synthesis (`lab/synthesis.py`).
Jurisdictions: Palm Beach (the only one with captured documents) and Lakeland (a gap case: the correct behaviour is to report the gap, not invent evidence).

## What is already built and tested offline (no model)
- LangGraph-compatible engine (`lab/engine.py`): real LangGraph if installed, otherwise a local shim with the same API. `scripts/langgraph_check.py` proves the real engine reproduces the shim's trace hashes (needs `pip install langgraph` on your Mac; free).
- Bounds: `max_steps` 6, `max_llm_calls` 6, `max_invalid` 2, tool args validated, tool whitelist, graph step limit.
- Execution events are recorded by code that ran (`lab/trace.py`), with input/output hashes, cost per event and replay check.
- Citation validation: every synthesized point must cite a captured page (quote checked by the frozen Q-v1 matcher, max 25 words) or a registered official source id; determination/endorsement language is rejected; failures are dropped and counted. Semantic entailment stays `not_checked`.
- Context wiring: location, selected component and assumptions flow into the planner prompt (labelled CONCEPTUAL).
- Offline baseline-vs-agentic comparison with deterministic stand-ins: `data/compare_offline.json` (counts only; see its `reading` field).

## What is NOT built (needs your approval first)
- The Vertex AI Gemini client. `vertex_llm_factory` deliberately raises. Wiring goes through the production L-v1 ledger (`aerocivic/live.py`: daily cap, per-request cap, settled cost with reasoning tokens and a 1.3x margin).
- Human evaluation. No gold labels exist and none will be invented. Without them the run can report **behaviour and validity**, not accuracy.

## Cost estimate (arithmetic shown; prices copied from `aerocivic/live.py` MODEL_PRESETS, verified there on 2026-11-27, re-check before approving)
Assumptions per investigation: up to 6 planner calls, about 1,500 prompt tokens and 150 output tokens each. 18 investigations (9 questions x 2 jurisdictions) = 108 planner calls: 162,000 in / 16,200 out. Plus 3 syntheses at 7,000 in / 900 out = 21,000 / 2,700. Total 183,000 in / 18,900 out, 111 calls maximum.
| Model | USD per 1M in / out (incl. regional uplift) | Estimate (x1.3 margin) | With 2x output allowance (thinking tokens) |
|---|---|---|---|
| gemini-3.5-flash-lite | 0.33 / 2.75 | $0.146 | $0.214 |
| gemini-3.8-flash | 1.65 / 8.25 | $0.595 | $0.798 |
Proposed gate stages (added to `lab/evalgate.py`): **D** flash-lite, cap $0.50, at most 120 calls; **E** 3.8 Flash, cap $1.50, at most 120 calls. The earlier stages A/B/C (dev-question evaluation) are unchanged.

## Request limits and failure handling
- Hard stop at the stage call ceiling or the approved `max_usd`, whichever comes first (`Guard`). The last call may overshoot the cap by one request; the Guard then stops and reports it.
- Unparseable or invalid planner output: counted, up to 2 invalid decisions, then the run stops with `planner_invalid` and the incomplete trace is kept.
- Tool errors are returned to the planner as `rejected_args`; they never crash a run.
- Synthesis output that fails validation is dropped point by point and reported; it is never shown as validated.
- If Vertex returns an error: stop that investigation, record it, continue within budget; no retries beyond one.
- Cached results are labelled cached; nothing replayed is shown as newly generated.

## Evaluation criteria (reported side by side, no single score)
Behaviour: pages and documents cited, gaps surfaced, uncaptured provisions surfaced, official sources identified, tool calls, planner calls, cost, latency, trace completeness and replay identity.
Validity: structural citation validity rate (quote found on the cited page; source id exists), dropped-point reasons, determination-language rejections.
Gap honesty: on Lakeland, zero invented evidence and the gap reported.
Pending human evaluation (not part of this approval): usefulness and correctness of each point, judged by an independent person against the page text. Until then no accuracy claim is made.

## What I need from you to proceed
1. Approve stage **D** (and optionally **E**) with a `max_usd`, by creating `experimental/APPROVAL.json` yourself: `{"approved_by": "...", "stage": "D", "max_usd": 0.5, "date": "YYYY-MM-DD"}`.
2. Confirm `pip install langgraph` and `python3 experimental/scripts/langgraph_check.py` on your Mac (free) so the run uses the real engine.
3. Confirm the Vertex project, region and the existing production ledger settings may be reused for this stage.

## Stage S: live smoke test (added 2026-11-27)
The smallest meaningful live test, to run BEFORE stages D/E. One agentic investigation (Palm Beach heliport question), at most 4 model calls, flash-lite, hard cap $0.05, worst-case about $0.006 per call by the adapter's own pessimistic estimate (it refuses a call whose worst case exceeds $0.02).
- Adapter: `experimental/lab/vertex.py` (same endpoint, token provider and conservative cost rule as production; no retries; no response schema; token never logged).
- Gate: `Guard` + a human-written `experimental/APPROVAL.json` with `"stage": "S"`. Claude never creates this file.
- To run (you): `export VERTEX_PROJECT=<project> VERTEX_ACCESS_TOKEN=$(gcloud auth print-access-token)`, write APPROVAL.json (`{"approved_by":"you","stage":"S","max_usd":0.05,"date":"YYYY-MM-DD"}`), then `.venv/bin/python experimental/scripts/live_smoke.py --run`.
- Output: `experimental/data/live_smoke_result.json` (real tool events, measured tokens, latency and cost). Dry run (no approval needed, nothing called): `python3 experimental/scripts/live_smoke.py`.
- Tested offline with a fake transport (8 tests): cost maths, worst-case billing when usage is missing, per-call limit, auth halt, token redaction, wrong stage or over-cap approval blocked.

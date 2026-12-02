# Stage S validation report (smoke test, 2026-11-29)

**This is a smoke test of one investigation. It is not an evaluation result and supports no claim about model accuracy.**
Source of truth: `experimental/data/live_smoke_result.json` (preserved unchanged as `live_smoke_result.stage_s_2026-11-29.json`). Run on the owner's Mac with a human-written `APPROVAL.json` (stage S, max $0.05), which the owner deleted afterwards along with the access token.

## Verified facts (read from the file)
| Item | Value |
|---|---|
| Model | `gemini-3.5-flash-lite` (Vertex AI, project `aerocivic`, location `global`, OpenAI-compatible chat endpoint) |
| Orchestration | LangGraph 1.2.24, Python 3.14.7 (real engine, not the shim) |
| Planner | LLMPlanner behind the cost Guard (max 4 calls, $0.05) |
| Question | SunTrax, 4 pads / 8 chargers, Polk County (conceptual) |
| Final status | `planner_invalid` (stop_reason `planner_invalid`): the run did **not** complete |
| Successful model calls | **1** (1,081 input tokens, 76 output tokens, finish `stop`, 1,249 ms) |
| Failed request | **1**: HTTP **403** after 213 ms; the adapter then halted (every later call refused: "halted earlier: HTTP 403") |
| Tool calls | **1**: `obstacles_near`, 120 ms, no error |
| Settled cost | **$0.000735** vs ceiling $0.05 (1.5% of the ceiling) |
| Latency | 1.6 s wall-clock end to end |
| Evidence pages / citations / quotes | **0** retrieved, so none to verify |
| Final answer | none produced |

Cost arithmetic checked independently: (1,081 x $0.33 + 76 x $2.75) / 1e6 x 1.3 safety margin = $0.000735, matching the settled cost.

## Real execution trace (8 events)
```
1 plan  planner        1249 ms  LLM call OK  -> chose obstacles_near (valid decision)
2 act   obstacles_near  120 ms  no error
3 assess rules            0 ms
4 plan  planner         213 ms  ERROR invalid_decision: HTTP 403   (request rejected)
5 assess rules            0 ms
6 plan  planner           0 ms  ERROR halted earlier: HTTP 403     (no request sent)
7 assess rules            0 ms
8 finish assemble         0 ms  status planner_invalid
```
Notes on reading the trace: `llm_call: true` appears on events 4 and 6 although only event 1 was billed (the request in 4 was refused, 6 was never sent). The `cost_usd` on events 4 and 6 (0.000735449) is **not** a running total (an earlier version of this report said so; that was wrong): it is the first call's cost carried over stale by the planner object, because the planner never reset its per-call cost after a failure. Those two events actually cost $0. The Guard counted 1 call.

## What this smoke test does and does not show
Shown (one observation each): live Vertex credentials, billing and the model endpoint work; the real LangGraph engine drives a live planner; the planner's first reply parsed as a valid decision and selected a sensible deterministic tool; the tool ran; the cost Guard and the halt-on-403 behaviour worked (no retry, no spend after the error); total spend was tiny.
Not shown: retrieval, quote verification, citation validity, unsupported-claim checks, evidence-gap handling, final-answer quality and practical usefulness. None of these were exercised because the run stopped after the second request. There is no basis for comparing answer quality with the offline planner. For orientation only: the offline heuristic planner on the same question runs 5 deterministic tools (obstacles_near, nearest_facilities, energy_estimate, development_findings, planning_considerations) and ends `evidence_gap` (0 document pages); the live planner reached only the first of these.

## The unexpected behaviour: HTTP 403 on the second request
- The first request succeeded, so credentials, billing and API enablement worked. A 403 on the second request, 1.6 s later, is unexplained.
- The adapter deliberately stores only the status code, not the response body, so the reason (permission, quota, or content/policy rejection) is not recorded. Any explanation is a hypothesis until the body is seen.
- Hypotheses to check, free: the second prompt (which contains the tool observation) being rejected by a service-side policy; a quota or trial-account limit reported as 403; token/permission scope. Free checks: IAM roles of the account (`gcloud projects get-iam-policy aerocivic --flatten="bindings[].members" --filter="bindings.members:<account>" --format="value(bindings.role)"`) and the project's Vertex quotas page.
- Recommended narrow fix before any re-run (not applied; needs approval): record Google's sanitized `error.status`/`error.message` (first 200 chars, token-redacted, as `_clean` already does) on HTTP errors, so the next failure is diagnosable. This does not change billing or the caps.

## Stage F assessment: NO-GO (for now)
Reasons: the only live run ended `planner_invalid` after one tool call; the unexplained 403 has not been diagnosed; no live retrieval, citation or answer behaviour has been observed, so Stage F's premises are untested. The caps and cost accounting themselves performed correctly.

Conditions to move to GO: (1) diagnose the 403 (free steps above plus the diagnostic fix); (2) one more Stage S run, owner-authorized, with the same $0.05 cap, that completes with status `evidence_found` or an honest evidence gap and shows evidence pages and verified quotes; (3) the owner re-approves with a new Stage F approval file.

Proposed Stage F cost (from `eval_v3_run.py` dry run, nothing called): 13 questions x 4 conditions x 1 repeat = **156 worst-case calls**, stage cap **$1.50**. The dry run's token assumption (2,500 in / 250 out per call, explicitly unmeasured) gives about $0.002 per call, about **$0.31** in total; using this smoke test's single measured call ($0.000735) gives a floor of about **$0.12**. Real prompts with retrieval are longer than the smoke test's, so expect the upper figure or more, bounded by the $1.50 cap. These are estimates, not measurements.

Presentation use: report only "one live smoke test, 1 successful call, $0.0007, 1.6 s, halted safely on an HTTP 403; live evaluation pending". Do not present it as accuracy or benchmark evidence.


---
# Diagnostic follow-up (2026-11-29): HTTP 403 investigation, accounting fixes, guard review
Original result untouched (`live_smoke_result.json` and its copy `live_smoke_result.stage_s_2026-11-29.json`, sha256 `19fb7967...fb26`, asserted by a test). No paid call, no APPROVAL.json, no Stage F, no deployment.

## 1. Request-path comparison (first vs second call): root cause NOT established
- The planner is **single-turn**: every request is one `user` message built by `prompt_for(view)`; there is no conversation history and no tool-result message role. "Multi-turn" here means the second prompt embeds the previous tool result as JSON text.
- Reconstructed offline (real `obstacles_near` output, fake transport; tested): both requests have the same URL (`https://aiplatform.googleapis.com/v1/projects/<p>/locations/global/endpoints/openapi/chat/completions`), the same `Authorization: Bearer` token and `Content-Type` headers (the lab's `_real_post` sends only these two), the same body keys (`model: google/gemini-3.5-flash-lite`, one user message, `temperature 0`, `max_tokens 768`). The only difference is prompt text: 4,139 chars (call 1) vs 5,532 chars (call 2); the added 1,395 chars are the 5 FAA obstacle records (plain JSON, no credentials or personal data, 5 non-ASCII characters such as the plus-minus sign). Worst-case cost of either prompt is about $0.0035, under the $0.02 per-call limit.
- Matches Google's documented Chat Completions contract for Vertex (Bearer token; `model: google/<id>`; `messages` with `role: user`; global endpoint `aiplatform.googleapis.com`, per Vertex AI "OpenAI compatibility" and "Examples" pages). No documented requirement was violated by call 2 that call 1 satisfied.
- Therefore the request contract does not explain a 403 on call 2 only. **The reason for the 403 is unknown**; the saved result holds only the status code. Remaining hypotheses (unranked, none verified): (a) a quota, capacity or burst limit on the global endpoint or trial billing account surfaced as 403; (b) an IAM or API-enablement propagation or intermittent permission issue (first call allowed, second denied); (c) a service-side policy check on the second prompt's content (nothing in it looks unusual); (d) token scope or credential-type issue (credential identical for both calls, so least likely).
- Diagnostics now in place so the next occurrence is explained instead of guessed: see section 2.

## 2. Fixes (all offline-tested, none changes prompts, pricing, caps or evaluation design)
| Area | Change |
|---|---|
| HTTP error capture | `VertexLab` now records Google's error envelope on any HTTP error: `code`, `status` (e.g. PERMISSION_DENIED), `message` (<=300 chars), ErrorInfo `reason`/`domain`, and a small allow-list of non-sensitive metadata (`service`, `quota_metric`, `quota_limit`, `quota_location`, `method`). Body capped at 4,000 bytes. Redacted: the actual token value, `Bearer ...`, `ya29...`, `AIza...` keys, JWTs. Never stored: request body, headers, project number/consumer. |
| Classification | `VertexError.error_class = "provider_error"`, `GateError.error_class = "guard_refused"`, bad model output = `invalid_planner_output`. Trace plan events gain `error_class`, `request_attempted`, `request_outcome` (ok / rejected / not_sent), `http_status`, `provider_error`, `cost_usd_event`. The existing `error` text (`invalid_decision: ...`) and result status/stop_reason (`planner_invalid`) are unchanged, so existing contracts hold. |
| Cost accounting | Planner per-call state is reset every call (the stale carried-over cost is fixed); a failed request now shows $0; billed failures (empty output, unusable response) are charged to the guard and to `cost_usd_settled`. `live_smoke` results gain an `accounting` block: planner events, requests attempted / succeeded / rejected, planner events not sent, billable input and output tokens, per-request cost and cumulative settled cost, ledger, error classes. |
| Spending guard | Ceiling now counts **attempts** (previously only successful calls, so failures could exceed `max_calls`). Before every request: ceiling, settled-budget check, and the prompt's worst-case cost against the remaining budget. Provider errors and guard refusals end the run immediately (no automatic re-send); an invalid planner output keeps its existing bounded retry (max 2). 401/402/403 still halt the adapter. The adapter itself never retries. Timeouts: transport calls use the existing 40 s timeout; a timeout counts as an attempt, is flagged `billing_uncertain`, and ends the run. |
| Result preservation | `live_smoke.py --run` never overwrites an existing result; a rerun writes `live_smoke_result.<timestamp>.json`. |

Tests: new `tests/test_stage_s_diagnostics.py` (13 tests, in `run_all_tests.sh`): second-request contract equality, successful multi-turn accounting, second-call 403 with full error capture, zero cost on the failed request, no secret anywhere in results/events/trace, invalid-output vs provider-error behaviour, attempts counted toward the ceiling, worst-case precheck, billed-failure charging, halt after 403, preservation hash of the original result. Run against the old code, 10 of the 13 fail, so they exercise the fixes. Full offline suite passes (exit 0); frozen hashes 6/6; existing Vertex-adapter, agent and eval-v3 tests unchanged and green.

## 3. IAM and quota (free, read-only): nothing could be inspected from here; run on your Mac
```
cd ~/Desktop/AAM-Planning-Evidence
export CLOUDSDK_CORE_DISABLE_PROMPTS=1
gcloud config list account project --format="text" < /dev/null
gcloud projects get-iam-policy aerocivic --flatten="bindings[].members" --filter="bindings.members:<redacted-account>" --format="value(bindings.role)" < /dev/null
gcloud services list --enabled --project aerocivic --filter="config.name:aiplatform.googleapis.com" --format="value(config.name)" < /dev/null
gcloud billing projects describe aerocivic --format="value(billingEnabled,billingAccountName)" < /dev/null
```
Look for `roles/owner`, `roles/editor` or `roles/aiplatform.user` on your account (the first request passed, so some permission exists). For quotas, open https://console.cloud.google.com/iam-admin/quotas?project=aerocivic and filter "Gemini" or "online prediction requests per minute"; look for any limit of 0 or a limit shown at 100% usage. Do not change anything.

## 4. Stage F arithmetic (reconciled)
156 = 13 questions x 1 repeat x 12 calls per question, where 12 = A1 (1 call) + A2 (1 call) + A3 (up to `MAX_STEPS`+1 = 5 calls) + A4 (up to 5 calls); `MAX_STEPS = 4`. The run has 13 x 4 = 52 question-condition runs (no question is tool-gated), so 156 is a worst-case ceiling; A1 and A2 use one call, so a typical run would use fewer. The dry run's dollar estimate uses an unmeasured 2,500 input / 250 output tokens per call; at the Flash-Lite price in the repo ($0.33 / $2.75 per million) that is $0.236 before the 1.3 safety margin and $0.307 with it. The single measured call (1,081 in / 76 out) suggests about $0.12 as a floor. Stage cap $1.50. The Guard's lab ceiling for Stage F is 156 attempts (now including failed attempts).

## 5. Can the SunTrax scenario retrieve captured-document evidence? Mostly no, by design
- The document search tools know only three jurisdictions: Palm Beach, Orlando, Lakeland. The smoke test used `Polk County`, so any `search_pages` or `check_coverage` call with it returns "unknown jurisdiction" (verified). Polk County and SunTrax local code are not in the corpus; Lakeland's Chapter 14 is, but SunTrax is in unincorporated Polk County, so it does not apply.
- This is the intended gap case: Stage F question **E11** ("What setback does the Polk County land development code require for a vertiport near SunTrax?") is an *abstain* question. For SunTrax the correct behaviour is an honest evidence gap with deterministic tool findings (obstacles, energy, planning considerations), so **no evidence pages or quotes should be required** from it.
- Evidence-rich alternative (separate scenario, original SunTrax run untouched): a Palm Beach County question that is **not** one of the 13 Stage F questions (E01-E03 cover the heliport/vertiport definition and the park-accessory approval). Candidate (offline-verified to retrieve pbc_article4 pages): "What does the Palm Beach County code require for the fire protection or emergency access of a heliport or vertiport?" (offline retrieval returned pbc_article4 pp. 135, 199, 42, 41, 83). A human must read those pages and confirm they actually address the question before it is used; retrieval by keyword does not prove the pages answer it. The Stage S label already describes a Palm Beach question, so this matches the original design.

## 6. Controlled Stage S rerun recommendation
Stage F stays NO-GO. Suggested sequence, each step the owner's decision: (1) run the free IAM/quota commands above; (2) re-run the same SunTrax question once at the same $0.05 cap with the new diagnostics (expected spend about $0.001-$0.004); either it completes (the 403 was transient, record that) or the result now contains Google's status, reason and message; (3) only if (2) completes, one run of the evidence-rich Palm Beach candidate to observe retrieval, quote verification and citations. Do not run Stage F until both complete cleanly.

## Controlled rerun (2026-11-29, result: data/live_smoke_result.20261129T154449.json)

- Status planner_invalid; 4 requests attempted (ceiling 4): 3 succeeded (1081/77, 1299/107, 1385/98 tokens), 1 rejected HTTP 403 PERMISSION_DENIED.
- Google message (redacted capture): "Access requires an eligible paid billing account in a supported region, subject to our terms and policies." No reasons/domain/metadata returned.
- Settled cost $0.002623 vs $0.05 ceiling; the 403 request billed $0.00.
- Accounting fields distinguish attempted/succeeded/rejected requests, per-call and cumulative cost: working as designed.
- One malformed planner output (development_findings args not an object) rejected and recovered (bounded retry).
- No evidence pages, quotes, citations or final answer produced. Stage F remains NO-GO.
- Original result live_smoke_result.json untouched.
- Root cause NOT established. Not IAM (Owner), not request contract (requests 1-3 identical in shape). Hypotheses: billing eligibility/tier state for the project, region/endpoint eligibility for the global endpoint with this model, or an intermittent provider-side check. Public forum reports describe similar intermittent 403s on paid-tier global endpoints, but are anecdotal, not confirmation.

## Rerun after linking to the education billing account (2026-11-29 16:16, result: data/live_smoke_result.20261129T161637.json)

- Project aerocivic linked to billingAccounts/0195FB-5BB3C2-11B7EF ($50 education credit, scope "Any service on this billing account"). Production AEROCIVIC_LIVE=0 (revision aerocivic-00002-qrl).
- The rerun ran seconds after the link. First request returned HTTP 403 PERMISSION_DENIED, same message as before ("Access requires an eligible paid billing account in a supported region, subject to our terms and policies."). 0 successful calls, $0.00 billed, 1 request attempted and rejected, status planner_invalid (provider_error).
- Not established whether this is billing-change propagation (rerun came before the advised 2-3 minute wait) or education-account eligibility (e.g. payment method). Next: wait ~10 minutes, re-verify the link, check payment settings, test in Vertex AI Studio, ask the instructor. Any retry needs a fresh APPROVAL.json. Stage F remains NO-GO.

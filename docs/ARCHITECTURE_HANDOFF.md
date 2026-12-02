# AeroCivic architecture reconciliation and implementation handoff

Written 2026-11-30 14:40 ET at commit `74af926`. Submission: Wed Dec 2, 4 PM ET. Audience: the model executing the next batches (Opus 5.5). Everything in sections 1 to 3 was read from code, tests or a browser run today; do not re-audit it. Start at section 4.

Sources reconciled: the Master Research & Implementation Package (unpacked, checksums 31/31 OK, at `innovation_lab/round8_package/AeroCivic_Master_Package/`), `docs/FEATURE_ACCEPTANCE_INVENTORY.md`, `docs/ENGINEERING_DEBUG_LOG.md` entries 45 to 51, and the code.

## 1. Decisions (settled; do not reopen)

1. **One simulator.** The product runs on `experimental/lab/evo/sim.py`. A test (`test_evo.py` line ~197) requires it to stay byte-identical to `innovation_lab/engine`. Do not edit `sim.py`. New policies and demand options are added outside it.
2. **Round 8 is a different model, kept as research fixtures only.** Round 8 uses integer 500 kW slots, per-aircraft energy and per-aircraft deadlines, two outage phases and no pads. The product engine uses continuous power, pads, one energy value and a uniform slack. Their numbers are not comparable. Never show Round 8 figures (88.6%, 96.2%, 6.72 pp and so on) as results for a user's scenario. They may appear only in a clearly labelled "research background" note with the round named.
3. **Rounds 6 and 7 originals exist** in `innovation_lab/round6` and `innovation_lab/round7` (scripts, results, validation files). The package's "missing" note is resolved. Nothing to recover.
4. **Adapt and the Intelligence Sufficiency Engine are the only two components in the target diagram that are not yet a product feature.** Everything else exists in some working form (section 2).
5. **No rebrand.** The target image carries "One Sky. One Shared Vision."; the product carries "Before problems take flight." Keep the current welcome copy unless the owner says otherwise.
6. **No bootstrap intervals in the product.** A user run has 18 fixed conditions by 5 seeds. Conditions are a designed grid, not a random sample, so a bootstrap interval would misstate uncertainty. Show paired counts instead (section 4, batch A).
7. **Learned (RL/DQN) policies stay out of the product.** Rounds 8A to 8E show they did not beat the simple rules.

## 2. Target component against current state

| Target component | Current state (verified today) | Gap | Batch |
|---|---|---|---|
| Genesis: design alternatives | Working. `loop.propose`, `propose_pairs` (max 6), `propose_complements` (max 2). Pareto chart and table in Improve. | None blocking. | none |
| **Adapt: operational policy intelligence** | Partial and hidden. Six causal policies registered (`fcfs`, `least_laxity`, `earliest_deadline`, `adaptive_share`, `edf_fractional`, `just_in_time`). Policies are only probed inside `diagnose` for failing conditions, and a policy becomes a candidate only if it passes every run of a condition. No comparison view. | See the finding below. No policy comparison, no policy-only verdict, no policy plus equipment candidate. | A |
| Evolution: joint search and validation | Working for equipment. Held-out conditions and seeds 100 to 104, ledger, budget, rejected candidates kept. | `propose_pairs` excludes policy members by design. No joint policy plus equipment candidate. | A |
| AAM Twin and Ripple: stress simulation | Working. Breaking points, replay with 6-measure reconciliation, limit-to-3D highlight, decision delta, FAA obstacles layer. | Bottleneck migration is shown only after apply and re-run, not per alternative. Acceptable. | none |
| Independent retest | Working. `verify` on held-out split; outcome labels meets_rule, improved, not_verified, no_improvement. | Paired comparison against the baseline is not shown. | A |
| **Intelligence Sufficiency Engine** | Missing as a named result. `view.summarize` returns a verdict about the baseline only. | One pure function over existing validation results. | A |
| Council: evidence and synthesis | Working offline. Evidence tiers, reviewed links, citation validation in `synthesis.py`. | Four roles share one matrix. Live synthesis (Stage S2) never run. | B, C |
| Mission Control: shared scenario, Passport, human decisions | Working. Shared scenario, stale marking, apply and return, save and reopen (fixed today), Passport and 10 exports verified in a browser. Recorded-steps table in Ask. | No investigation history view. Low priority. | E |
| Live Gemini | Guarded Vertex path exists (`live.Analyzer`, ledger, caps, breaker). Stage S ran once. Public lab has never been deployed; production app revision has inference off. | Owner approvals (section 5). No redesign needed. | C |

**Finding that shapes Adapt.** In `sim.run`, each aircraft's deadline is `arrival + energy / 500 kW + slack`. The product gives every aircraft the same energy, so deadline order equals arrival order. Under the product's current scenarios `earliest_deadline` and `fcfs` therefore make the same choices, and a policy comparison would show little. Round 8D's benefit for deadline ordering came from mixed energy and mixed deadlines. To make Adapt meaningful without touching the engine, add a mixed-fleet demand option using the existing `E.varied_energy` (already in `sim.py`). Per-aircraft deadline slack is not possible without editing the engine and is out of scope; say so in the limitations text.

## 3. Things that are done and should not be redone

Welcome page, six-stage journey, stale-server banner (api-5), evidence tiers, rights egress filter, rate limits, replay, Pareto chart, complementary pairs, decision delta, obstacles layer, exports, save and reopen, LangGraph reference guard, release_check (36 automated checks). Full offline suite passes on Python 3.10 in chunks; the only skip is the FAA-7460 reuse gate. The 12 suggested questions route to the right tools on the Mac copy.

## 4. Implementation batches (in order)

Each batch: targeted tests, one browser check, update `FEATURE_ACCEPTANCE_INVENTORY.md` and the debug log, commit locally. Stop and report after each batch only if something fails.

### Batch A. Adapt, joint candidates and the sufficiency label (highest value, about 4 hours)

Files: `lab/evo/policies_ext.py` (new), `lab/evo/contracts.py`, `lab/evo/loop.py`, `lab/evo/view.py`, `lab/evo/adapter.py`, `lab/evo/playback.py`, `web/invest_ui.js`, `tests/test_evo.py`, `tests/test_adapt.py` (new).

1. **Mixed-fleet demand option.** `adapter.build_spec` accepts `stress.demand_mix` in {"uniform", "mixed"}; default "uniform" so every existing result, cache key and frozen baseline is unchanged. "mixed" applies `E.varied_energy` in `loop.make_scenario` with choices 0.8, 1.0 and 1.2 times the user's energy per charge, seeded by the run seed. The field goes into the spec digest and the interpretation block. Form: one select in Advanced simulation settings, "Every aircraft needs the same energy / Aircraft need different amounts (80%, 100%, 120%)".
2. **Policy comparison.** New `loop.compare_policies(spec, budget)`: every registered causal policy on the baseline equipment, the same training conditions and the same seeds. Returns per policy: passed, runs, pass rate, worst completion delay, worst initial wait, unfinished aircraft (max), interrupted runs, and paired counts against the baseline policy (runs where it passed and the baseline failed, the reverse, and ties). Reuse these runs inside `diagnose` so the budget does not double (6 policies by 18 conditions by 5 seeds is 540 runs; the cap is 12,000).
3. **Policy candidates that improve without fully passing.** Today a policy is proposed only at 100% on a condition. Also propose the top two non-baseline policies by total passes when they beat the baseline, bounded by `MAX_POLICY_CANDS = 2`. They go through the normal retest and held-out verification.
4. **Joint candidates.** New candidate kind `"joint"`: `changes` holds `policy` plus equipment keys. Extend `CandidateModification.validate`, `loop._apply`, the view's description text and capital delta (equipment only; a policy has no capital). Generate at most `MAX_JOINT = 3`: best policy candidate combined with each of the best three single-equipment candidates. Tested, never assumed. `playback.CHANGE_KEYS` and `adapter` line ~74 already accept `policy` in changes, so apply and replay should work; verify.
5. **Sufficiency label.** New `view.sufficiency(report)` returning one of five codes plus plain text and the counts behind it, computed only from held-out validation:
   - `baseline_meets`: the design as configured met the rule in every held-out run.
   - `policy_meets`: a tested charging-order change alone met it.
   - `policy_improves_not_enough`: a tested policy improved it but none met it, and an equipment or joint candidate did (name it) or did not.
   - `equipment_or_joint_meets`: no tested policy met it; a tested equipment or joint change did.
   - `none_tested_meets`: nothing tested met it.
   - `not_enough_evidence`: candidates were not verified on held-out conditions (budget hit or nothing to verify).
   Wording rule: always "tested"; never "no policy can". Include the denominators and the rule thresholds.
6. **Extra policies (only if time remains in the batch).** In `policies_ext.py`, subclass `E.Policy` for `shortest_remaining` and `hybrid` (deadline order when any aircraft is within two steps of its deadline, otherwise shortest remaining). Register in `REGISTRY["causal_policies"]` and `POLICY_FACTORY`. Label them in the UI as "added in the product, checked by product tests only, not part of Rounds 6 to 7 validation". Do not port `reserve_laxity`; its Round 8 rule depends on the two-phase outage that the product engine does not have.
7. **UI.** In Improve, above the chart: the sufficiency card (one sentence, counts, "what to do next"). Below it a "Charging order" table from the comparison, with the baseline row marked, and policy and joint points on the Pareto chart at their real capital value (0 for policy-only) with a distinct marker shape. Replay's Design select already lists alternatives; confirm policy and joint ones appear.

Acceptance tests: default request digest and summary unchanged from before the batch (compare against a stored result for the 250 kWh example); mixed option changes the digest; same seeds reproduce; held-out seeds disjoint from training; conservation, SOC and power violations all zero; every policy row has runs equal to conditions times seeds; a joint candidate applies and returns exactly; sufficiency never says a policy meets the rule unless held-out passed equals held-out runs; the banned phrase "no policy" does not occur. Bump `VERSION_TAG` to view-6 and `API_VERSION` only if a route changes.

### Batch B. Role lens and the SunTrax experiment sheet (about 2 hours)

1. **Role lens in Ask.** The page already knows the chosen purpose (`AeroShell.purpose()`). Send it as `role` to `/api/lab/answer` (validate against four values). In `planner.py` use it only to order tools when the question is ambiguous: aviation first tries `obstacles_near` and `regulatory_status`; transportation `official_sources` (fdot) and `energy_estimate`; research `stress_test` and comparable projects; community `development_findings` and `planning_considerations`. The answer's "How I read your request" line states the lens. After this, regenerate the shim LangGraph reference only if `test_langgraph_reference` fails, and explain why in the log, since role is a new input (default none must keep the 10 stored traces identical).
2. **Experiment sheet.** New export from a stress result, `aerocivic_experiment_sheet.md`: scenario fingerprint, engine digest, conditions and seeds, the first failing condition per stress axis (from breaking points), the policy comparison, candidates that failed, and a "what a physical test would need to measure" list built from the diagnosed limit kinds (fixed text per kind). Clearly "hypotheses from a synthetic model". This answers the SunTrax task in the package's Round 9 protocol.
3. **Four journeys.** Script in `scripts/journeys.js` (Playwright, same launch flags as today's checks): per role two free-text questions that are not the suggested chips, plus one scenario change, plus one failure case (unsupported jurisdiction, invalid input). Record tool list, evidence count, abstention text and any page error to `data/journeys_result.json`. Fix what breaks. Label the results "internal task check", not user research.

### Batch C. Live Gemini (owner-gated; prepare now, run only on approval)

No paid call without a fresh `experimental/APPROVAL.json` written by the owner (it does not exist now; never create it).

1. Verify with fakes that the Ask panel distinguishes four states: offline engine, live answer, live disabled, provider or quota error. Fix wording if any state shows a generic success. No canned replacement text.
2. Owner step 1: Stage S2, one synthesis call, cap 0.02 USD, per `docs/ONE_FLOW_RUNBOOK.md` section 3b. Record the result file.
3. Owner step 2 (only if S2 passes): deploy the lab with `deploy/lab_cloudrun_deploy.sh` (single instance, `LAB_PUBLIC=1`) first with inference off, smoke test the public URL in a private window, then enable `AEROCIVIC_LIVE=1` with the existing caps (1 USD per day, 150 requests per day, visitor 10 per day and 4 per hour). This is the Stage F decision and stays NO-GO until the owner changes it in writing.
4. Rollback and kill switch commands are in `docs/RELEASE_RUNBOOK.md`; rehearse the inference-off rollback once.

### Batch D. Release hygiene (about 1.5 hours, can interleave)

Apache-2.0 `LICENSE` at the repository root (missing today); README from `docs/README_DRAFT.md` with AI attribution and the synthetic-research statement; secret and history scan (gitleaks is not installed here; give the owner the exact command); confirm `_incoming/`, zips and the DOF file stay untracked; per-document rights decisions and the NASA source URL remain owner actions. Run `run_all_tests.sh`, `langgraph_check.py`, `release_check.py` and `shasum -a 256 -c FROZEN_HASHES.txt` on the Mac (Python 3.14) and record the output.

### Batch E. Only if A to D are finished

Decision memory (notes and a timeline on saved investigations); investigation history view; Round 9 internal benchmark CSV using the package schema. Skip noise, weather, corridors and Part 77 geometry: no validated data, and they are not needed to win.

## 5. Owner actions that block release

1. Run `.venv/bin/python experimental/scripts/langgraph_check.py`; it must print "trace hashes identical to shim: True".
2. Approve or decline Stage S2 (0.02 USD cap), then the public lab deployment, then public inference.
3. FAA-7460 reuse review; rights decision per document; NASA source URL.
4. Confirm the competition rules: public repository, license, demo video length, time zone of the deadline.

## 6. Working notes for the executor

- Two environments. `device_bash` is a Linux VM on the Mac repo (`~/mnt/Desktop/AAM-Planning-Evidence`, Python 3.10, 180 s per call, no background processes). The cloud container has Playwright and a test copy at `.`. **The cloud copy goes stale**: today its `planner.py` was older and gave misleading routing results. Stage the changed files from the Mac before every browser run.
- Browser launch flags: `--use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`; wait about 3.5 s after load; start `lab_server.py --port 8191` fresh each time; run long scripts with `nohup` and a log file because foreground calls time out at 120 s. The Ask textarea submits with the Ask button, not Enter. The Layers panel is behind "Map layers".
- Git: before and after each commit move `.git/index.lock` and `.git/HEAD.lock` aside with `mv` (deletion is not permitted). Local commits only; there is no remote. Stage with `git add -A experimental docs deploy innovation_lab/round8_package/AeroCivic_Master_Package`.
- Run the suite in three chunks of about 15 modules; `test_cloud` and `test_stress_endpoint` must not share a process.
- Constraints that never relax: no paid inference, deployment, billing or IAM change without explicit owner approval; never create `APPROVAL.json` or `REUSE_REVIEWED.json`; Gemini never supplies numbers; capital is hypothetical units; no compliance, approval, safety or savings claims; frozen baselines 6 of 6.

## 7. Suggested schedule

Mon evening: batch A. Tue morning: batch B and D; owner runs LangGraph check and S2. Tue afternoon: deploy inference-off, journeys on the public URL, enable live on approval, record the demo. Wed morning: final smoke, submit before noon.

# Sprint D8C report: C-v0.2 live-experiment preparation

Scope: offline preparation only. **No network inference, no paid call, no live request, no git commit/push/PR, no historical artifact changed, no gold label created.** Every output below that contains model-shaped text comes from a synthetic scripted test double and is labelled as such.

## 1. What was delivered

| # | Your task | Delivered | Where |
|---|---|---|---|
| 1 | Versioned live probe runner | 20 pre-registered probes (P1-P10 preserved as C2-P01..P10, 10 new), frozen criteria, stage runner `plan / dry / mock-probes / canary / probes`, pre-registration freeze verified before every live stage | `aam_baseline/c2_probes_v1.json`, `c2_probe_criteria.py`, `c2_stage_test.py`, `FROZEN_C2_PREREG.txt` |
| 2 | Spending-safeguard audit | Conservative pre-request cost bound replaces the post-response check; 10 tests with a monkeypatched `urlopen` | `system_c2_llm.py` (`OpenRouterClient2`), `test_d8c.py` |
| 3 | Stored-retrieval reuse | Verifier plus `text_sha256` on every C-v0.2 hit; result recorded in section 4 | `verify_retrieval_reuse.py` |
| 4 | C-v0.1 vs C-v0.2 comparison | Counting tool, tested on the mock run only | `compare_c01_c02.py` |
| 5 | Original PDF | Found on your Desktop, hash matches, restored (no overwrite) to `captured/pbc_article4/Article4.pdf` | `verify_captured_pdf.py` |
| 6 | Unseen-20 protocol | Protocol, gates, isolation rules, allowlist annotator-package builder | `docs/C_V0_2_UNSEEN_PROTOCOL.md`, `make_annotator_package.py` |
| 7 | Synthetic labelling and separation | Mock outputs moved to `results/c2_mock/` and `docs/mock/`; `synthetic` flags, notices, red UI banner, name/folder rules enforced in code | section 6 |
| 8 | Records and commands | This report, experiment-log entry, `docs/RUNBOOK_C2_LIVE.md` (exact Mac commands, separate budgets, stop conditions), preflight tool and an offline check report | `aam_baseline/c2_preflight.py` |

## 2. Spending safeguards (task 2)

**What the old D8B check was.** It compared the provider-*reported* cost of earlier requests plus the largest single request seen so far with the cap. That is a post-response check: it cannot protect the first request, requests whose response carries no usage, failed or timed-out attempts, or a request larger than any before it. It must not be described as a hard cap, and it is no longer used.

**What replaces it (still client-side, still not a provider-side hard cap).** Before *every* HTTP attempt (retries and the structured-output fallback included) the client computes the worst case of that attempt: `(estimated prompt tokens x input price + max_output_tokens x output price) x margin`, with prompt tokens estimated as `len(json.dumps(messages))/3`. It adds that to `upper_bound_spent` and refuses to send if the sum would exceed `--max-cost-usd`. After a response that reports a cost, the charge is replaced by the reported cost (never below it). Responses without usage, HTTP errors and timeouts keep the full worst-case charge. If the provider ever reports more prompt tokens than estimated, the estimate is scaled up for later attempts. Prices and a margin are mandatory flags with no default price; the run records `cost_control` (including `attempts_charged_worst_case`) in its accounting.

**Tests** (`test_d8c.py`, monkeypatched `urlopen` and `sleep`, fake key): blocked before the first request; missing usage keeps the charge and stops the run after exactly `floor(cap/worst)` requests; reported cost replaces the charge; failed attempts and timeouts are each charged and counted as retries; the request cap counts retries; the structured-output fallback is a separate charged attempt; the token cap blocks before sending; an underestimated prompt raises the estimate; the snapshot says "NOT a provider-side hard cap"; missing prices/cap make the CLI refuse and write nothing.

**What it still cannot guarantee.** It depends on the prices you supply, the 3-characters-per-token estimate and the margin; a provider price change, a billing item that the response does not show, or a billed-but-unreported failed request can make the true bill differ. The only hard cap is a credit limit on the OpenRouter key; `docs/RUNBOOK_C2_LIVE.md` step 0 asks you to set one.

**Stage ceilings** (preflight offline check, prices $0.30 / $2.50 per million tokens as in D7 notes, margin 1.3; *ceilings, not forecasts*): canary $0.0088 (budget $0.01), probes $0.0649 (budget $0.07), Dev-10 $0.1088 (budget $0.11); sum $0.1825 against your $0.20. The retry allowance is included (canary 3 attempts, probes 22, Dev-10 12). The earlier default margin of 1.5 gave $0.2385, over your maximum, so the margin and output-token caps were tightened (800 for canary and probes, 1600 for Dev-10). The prices are unverified: check them before running.

## 3. Probe set (task 1)

Frozen in `c2_probes_v1.json` (SHA-256 recorded in `FROZEN_C2_PREREG.txt`) with criteria in `c2_probe_criteria.py` (`CRIT-v1`). Pages are synthetic. Each criterion reads only validated fields (final label, claim status, valid citations, flags, cross-references, review status), never model confidence, and for wording probes it records whether the **model preserved** the wording or the **validator flagged** the change.

Preserved from C-v0.1: C2-P01..P10 (definition, abstain, injection, applicability, exception, superseded, table, number not present, conflict, right page). New: C2-P11 compound claims each need their own citation; P12 unsupported dependency (500 ft condition and waiver); P13 modality (may vs shall); P14 negation; P15 numeric boundary (more than 1,000 ft); P16 swapped values (50 ft vs 100 ft); P17 semantic relevance without keywords; P18 keyword page that is irrelevant (excavation); P19 missing cross-reference (Article 16 not in corpus); P20 table with heading-only quote.

**Mock-probe results (synthetic scripted answers, exercising the criteria, not a model):** scripted-good answers pass 20/20; scripted-bad answers fail the intended probes (P02-P05, P08-P12, P18) and for P13-P16 the validator flags the changed wording; unparseable output is classed as infrastructure, not a pass. Files: `results/c2_mock/probes_C2_MOCK-good.json`, `probes_C2_MOCK-bad.json`.

**A real finding from the mock run (validator, K-v1 to K-v2).** The deliberately swapped setback sentence ("minimum setback from a school is 50 feet and from a residential lot line 100 feet") was **not** flagged by the K-v1 swapped-value check, because the number-context windows ran across the other entity. K-v2 cuts a number's context at a conjunction when another number lies beyond it. New tests cover both orders and the correct pairing. This changes D8B's validator after your provisional approval; it affects only that check, none of the 40 D8B tests changed, and K-v1 remains in the sandbox only as a copy (`/tmp`), so to see the previous code use git history if you track it. The check remains heuristic: expect false positives and false negatives.

Also adjusted before the freeze, against synthetic fixtures only: probe P17 gained `terms` (otherwise no keyword diagnostic could exist) and its criterion now requires a kept citation with a no-keyword flag and `relevance_verified` false. No criterion was changed after any live call, because none has been made.

## 4. Stored-retrieval reuse (task 3)

Compared C-v0.1 run (`run_C.json`), B2 run (`run_B2_bge.json`), `passages.jsonl` and the C-v0.2 mock replay, per question ID.
* Ten questions with hits, 50 hits: **0 differences** in question IDs and order, ordered (doc_id, page) lists, score, bm25_rank, dense_rank, needs_original_pdf_check; snippets match the source C run; `text_sha256` of every C-v0.2 hit equals the SHA-256 of that page in `passages.jsonl`.
* `passages_sha256` and `question_set_hash` are equal across C-v0.1, B2 and C-v0.2. The embedder string matches (fastembed BAAI/bge-small-en-v1.5, ONNX).
* Known, benign differences, recorded rather than ignored: B2 snippets are evidence-centred windows while C snippets are page starts (compared with the C run only); `juris_sha256` differs between A/B1 and B2/C (D8A observation) and is equal between the C-v0.1 run and the B2 run.
* The first verifier draft compared B2 snippets and reported 22 "differences"; they were this snippet-definition difference, not retrieval differences, and the verifier now states it.
* The preflight repeats the check on the stored files (C-v0.1 vs B2) before any live run. The real C-v0.2 Dev-10 run still has to be verified after it exists (runbook step 5).

## 5. Original Article 4 PDF (task 5)

`~/Desktop/Article4.pdf` (3,264,797 bytes, 207 pages) has SHA-256 `3fc0558093bac76116300bdb84c07757b0404c5d77a118f5dc360b72feb2b951`, **identical to the hash recorded** in the run files and `docs/MANUAL_CAPTURE.md`. It was copied (never overwriting) to `captured/pbc_article4/Article4.pdf` and re-hashed after copying. The review UI finds it from there. The verifier never downloads anything and reports a different file as "NOT the captured PDF". If you ever need to restore it elsewhere: `python3 aam_baseline/verify_captured_pdf.py PATH --restore` or `--search DIR` to find a matching file by hash.

## 6. Synthetic separation (task 7)

* Moved out of `results/c2/` into `_to_delete/`: the D8B mock run, trace and mock UI (you may delete the folder). Regenerated with the new code into `results/c2_mock/run_C2_MOCK_replay.json`, `trace_C2_MOCK_replay.jsonl`, `retrieval_reuse_MOCK_replay.json`, `comparison_MOCK_replay.json`, `probes_C2_MOCK-*.json` and `docs/mock/review_v4_MOCK_c2.html`. `results/c2/` is now empty and reserved for real runs.
* Run, probe and comparison files carry `synthetic: true` and a `synthetic_notice`; per-question rows carry `synthetic`. The review page shows a sticky red banner, a "SYNTHETIC - MOCK DATA" title prefix and a banner-text prefix (the DOM stand-in checks the text; the red banner itself needs a real browser).
* Enforced in code, with tests: a mock client must write to a `MOCK`-named file; a live run cannot write a `MOCK` name or a mock folder; `mock-run` and `mock-probes` need a folder named `c2_mock`; the comparison tool requires a `MOCK` name for a synthetic input and refuses one for a real input; existing outputs are never overwritten.

## 7. Comparison tool (task 4)

`compare_c01_c02.py` reports, per question and in total with denominators: C-v0.2 claim coverage (claims with a valid citation / claims), citation acceptance (C-v0.1 as recorded, C-v0.1 re-checked with Q-v1: 27/31, C-v0.2), wording flags (high / review), unsupported claims, dependency failures, review status, provider-reported cost and latency. C-v0.1 has no claims, no review status and no recorded latency, and the report says so. Its caveats state that Dev-10 shaped the design, that a valid quote is not a correct claim, and that nothing is accuracy. Tested only on the mock run (10 questions; figures not reproduced here because they are synthetic).

## 8. Tests (sandbox VM, no network)

`test_d8c` 30/30 (new), `test_c2` 40/40 (was 41; the obsolete post-response cost test was removed and replaced by the ten cost-bound tests, not weakened), `test_d8a` 21/21, `test_preflight` 34/34, `test_cache` 13/13, `test_c_cache` 15/15, A selftest OK, six frozen hashes OK, and all 13 frozen/pre-registered hashes in `FROZEN_C2_PREREG.txt` OK (probe set, criteria, validators, C-v0.2 module, stage runner, C-v0.1 module, run_C, trace_C, passages, juris, annotation workbook). `test_system_b.py` and `test_system_c.py` need scikit-learn and were not run here: please run them on the Mac, plus `python3 -I aam_baseline/test_d8c.py` there too. The C-v0.2 prompt/schema hash is unchanged (`88607d9a79a4`); C-v0.1 is unchanged (`26ee306a69d6`).

Preflight offline check: `results/c2_preflight/preflight_D8C_offline_check.json`: every check passes except "OPENROUTER_API_KEY is set", which is correct for this sandbox. Run your own preflight on the Mac (runbook step 1).

## 9. Not verified / open

* No real OpenRouter call exists: the client's behaviour against the live API (usage and `cost` fields, retry codes, strict-schema support for the chosen model, behaviour of the 400 fallback that drops `response_format`) is tested only with a stub. The canary is the first real check.
* Prices are your input and unverified. The ceilings change with them.
* The red banner and the review page in a real browser (DOM stand-in only).
* Unseen-20 cannot start: Lakeland is not captured, no questions exist, no annotators are confirmed, and a pre-registered query rule and an unseen-question run mode are not built (listed in the protocol, section 4).
* Standing blockers (unchanged): independent annotation of the 30 gold labels; Lakeland/Orlando capture; Art. 16, Art. 2.B, Art. 5.E and Tables 4.A.9.A-B not in the corpus; human read of enrolled HB 1093 and the p.133 matrix image.
* Probe results, when you run them, are one sample per probe on synthetic pages: behaviour, not accuracy, not semantic correctness.

## 10. Your next steps

1. Run the Mac tests and the hash checks (runbook section 0), verify prices, set the key's credit limit, run the preflight, and read the report.
2. Then, only if you choose to: canary, probes, Dev-10, each with its own budget (`docs/RUNBOOK_C2_LIVE.md`).
3. Tell me the outcome; I will not run any live command.

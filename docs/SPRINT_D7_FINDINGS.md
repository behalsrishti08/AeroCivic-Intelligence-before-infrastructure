# Sprint D7 findings (post-experiment audit)

Status: audit complete except real-browser verification. **No implementation done; awaiting approval.** Detail: `docs/SYSTEM_C_REAL_WORLD_AUDIT.md`. This is not human annotation; gold labels remain pending (30/30).

## Verified findings
1. Run integrity: 10/10 requests ok, 0 retries, all `stop`, 56,766 tokens, USD 0.027678 provider-reported, caps never hit. C retrieval = BGE B2 top-5 on 10/10.
2. Citations: 26/31 valid, 5 rejected, none fabricated. 4 length-cap (>40 words), 1 hyphen line-wrap (PBC-02).
3. Unvalidated claims survive: summary/applicability/uncertainty are not claim-validated. Rejected-citation answers still show their claims (PBC-02, 03, 05, 06, 09).
4. Uncertainty is uninformative: 10/10 "low"; 8/10 empty reasons.
5. Fidelity drift (PBC-04): "may be" dropped for hospitals; "within 1,000 ft" rendered "<1000 ft"; government-services structure altered.
6. Relevance: excavation (PBC-05) and wind-turbine (PBC-08) content in aviation answers.
7. PBC-10 reports one cross-reference; completeness not demonstrable (Art. 16 etc. not in corpus).
8. Probes: 10/10 pass; raw model alone 9/10; P6 validator-only; P7 validator-assisted. n=1 each, synthetic.
9. UI: shows frozen LSA run_B.json as "B" while C used BGE; quote highlight works on 0/26 valid citations; summary shown under Needs review.
10. Metadata fix confirmed in DOM stand-in only.

## Proposed versioned plan (not implemented; C-v0.1 and frozen A/B stay untouched)
- **C-v0.2 validator** (new spec version, new prompt hash, new run files): normalise hyphen-line-breaks and trailing ordinance tags; allow longer quotes by splitting into multiple <=40-word spans; per-claim citation ids in the output schema and drop/flag any claim without a valid citation; suppress summary when final label is Needs review.
- **Fidelity checks:** deterministic comparison of modal verbs (shall/may/must) and boundary phrases (within / more than / at least) between claim and quote; flag mismatches.
- **Relevance filter:** require a stated relevance reason per citation; flag pages with no question/spec-term overlap (excavation, wind turbines).
- **Uncertainty:** derive from rejected citations, coverage_verified=false, table-like pages, cross-references to uncaptured articles; stop displaying model self-rated confidence.
- **Cross-reference questions:** deterministic scan over all captured pages for "Article/Sec./F.S." references, shown as a list with "may be incomplete".
- **Principal-use matrix:** human read of p.133 image, or table-aware extraction, before any matrix claim.
- **UI v3:** selectable columns A, B1 (LSA), B2 (BGE), C with spec_version/embedder/model/hash; mismatch warning when C retrieval differs from displayed B; fix highlight by matching on whitespace-normalised offsets; visually separate validated, rejected and unvalidated claims.
- Any v0.2 experiment: new pre-registration, new output names, capped budget, paid run only on your command.

## Remaining blockers (yours)
- Real-browser checks. Mac: `open docs/review_with_C.html`; check (a) Palm Beach rows list Article 4 and Lakeland/Orlando rows say no documents captured; (b) clicking a citation opens the right PDF page number. For the app: `python3 aam_baseline/serve_app.py` then open the printed 127.0.0.1 URL.
- Independent human annotation of 30 gold labels (annotators must not open run_*.json, audit docs, review pages or the app first).
- Human read of enrolled HB 1093 and of p.133 matrix image.
- Lakeland/Orlando capture (docs/MANUAL_CAPTURE.md); Art. 16, 2.B, 5.E, Tables 4.A.9.A-B not captured.
- GCP deployment, license, public repo, demo video not started.

## Approval needed
Reply with which items (C-v0.2 validator, UI v3, others) to implement. Nothing will be changed until then.

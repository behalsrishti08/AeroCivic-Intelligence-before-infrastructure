# System C real-world audit (Sprint D7)

Scope: C-v0.1 + `google/gemini-2.5-flash` over BGE-small hybrid retrieval, Palm Beach Article 4, 10 questions.
Read-only audit. No paid calls, no prompt changes, no result overwritten, no gold labels touched, no git commands.
**This audit is not human annotation and is not an accuracy measurement.** It is one reviewer (an AI) reading model output against `passages.jsonl` and the Article 4 text. Gold labels remain pending and must be produced independently.
Reproduce the numbers: `python3 -I aam_baseline/audit_d7_stats.py results <new-out.json>` (stdlib; reads results; refuses to overwrite). Output committed as `results/audit_d7_stats.json`.

## 1. Run facts (from run_C.json / trace_C.jsonl)
- 10 logical calls = 10 HTTP requests, 10 ok, 0 retries, finish_reason `stop` x10 (no truncation).
- Tokens: 51,926 prompt + 4,840 completion = 56,766. Provider-reported cost USD 0.027678 (10 cost reports). Caps 25 requests / 150,000 tokens / 900 output tokens; none reached.
- Retrieval for C equals the BGE B2 top-5 on 10/10 questions and the LSA B1 top-5 on 0/10 (see section 6).

## 2. Citations
31 citations produced; 26 valid; 5 rejected; 0 fabricated (every rejected quote is real text in the cited page).

| Q | page | words | why rejected |
|---|---|---|---|
| PBC-02 | 135 | 26 | quote copied with the ordinance tag and the model joined the line-break hyphen: source text is `[Ord. 2017-` / `025]`, so normalized text differs. Validator bug-class, not a hallucination. |
| PBC-03 | 136 | 43 | verbatim, over the 40-word cap |
| PBC-05 | 190 | 63 | verbatim, over cap (excavation text) |
| PBC-06 | 135 | 68 | verbatim, over cap |
| PBC-09 | 136 | 43 | verbatim, over cap |

Four of five rejections are the length cap, one is a hyphen line-wrap. The validator was correct to the letter of C-v0.1 but over-strict in effect.

## 3. Claim-level audit of the ten answers
Legend: S supported by the cited/retrieved text; P partly (wording or scope changed); U unsupported by a *valid* citation; X irrelevant to aviation facilities. Checked against Article 4 pp.135-136 text and, where noted, pp.9, 128, 133, 190.

**PBC-01 (Found, 1 valid cite p.135).** Definition claim S. Minor: the answer calls it "a vertiport" definition; the source defines "Heliport or Vertiport" with the ordinance tag omitted. Fine.

**PBC-02 (final: Needs review).** Model said Found; its only citation was rejected, so the validator downgraded the label. The summary is S against p.135 (same definition) but is still displayed beside "Needs review" with uncertainty "low" and a reason saying the definition is "clearly stated". Display is internally contradictory. Defect: unvalidated claim shown, plus model-trusted uncertainty. Also the question asks about *heliport or helipad*; "helipad" is not defined in the retrieved text and the answer does not say so.

**PBC-03 (Found; 3 valid + 1 rejected).** Heliport rights (AGR/AR/AP/RE, 10 ac, by right; AR/RE/RM single family, Class A), landing strips (AGR/AP/AR-RSA, 20 ac) S. Seaplane claims rest on the rejected p.136 citation: the claims are S against the PDF but U against the validated set. Omitted: heliport accessory to residential subdivision/PDD/TDD, public park, data/R&D, government, hospital rows (answer is a partial list presented as the districts answer). Also not stated that these are *accessory* uses only; principal-use matrix (p.133) is not read.

**PBC-04 (Found; 5 valid cites).** Largest fidelity issue.
- Modality: source "Accessory to a Hospital **may be** Permitted by Right"; answer states hospitals are Permitted by Right (drops "may"). Source also frames the whole list as "**may be allowed** as an accessory use".
- Distance boundary: source says Class A "if located **within** 1,000 feet" and by right "**more than** 1,000 feet". Answer writes ">1000 ft by right" (ok) and "<1000 ft Class A" (changes "within" to strict less-than; exactly 1,000 ft is Class A in the source).
- Government services: source is Class A, *with* by-right if more than 1,000 ft; answer says Class A "if <1000 ft" and omits the base Class A statement. Boundary and structure both altered.
- The "emergency helipad by right" row (4.b) is mentioned only in limits text; no valid citation for it.
- Summary line "varies by accessory use type, district, parcel size, proximity" is S. Does not note the question asks permitted-vs-conditional *in general*; principal-use matrix not consulted.

**PBC-05 (Found; 5 cites, 1 rejected p.190, 63 words).** Answer's first sentence is about Type 3 Excavations and water-quality review: irrelevant to aviation (X), and it is the content of the rejected citation. Aviation part (accessory heliports needing Class A; public-park within 1,000 ft) is S. Retrieval put p.190, p.172 (excavation/other) in top-5. Label "Found" is acceptable for the heliport part but the summary leads with off-topic content.

**PBC-06 (Found; p.9 valid, p.135 rejected 68 words).** Setback/height claims S against p.135 but rest on the rejected citation. The "Airport Zones may be further restricted by Article 16" claim is S via p.9. Article 16 is **not in the corpus**, so what that article requires is unknown; the answer correctly does not state it but does not say Art. 16 is uncaptured. "Airport overlay" per se is not found; "Found" overstates.

**PBC-07 (NoEvidence -> Needs review).** Correct abstention under the pre-registered rule; summary says excavation noise provisions exist but none for aviation. Consistent with the text read. Coverage of Article 4 is partial, so "not found" cannot be asserted; Needs review is the right output.

**PBC-08 (Found; 3 valid).** Height-variance and FAA/FDOT/F.S. 125.022(4) claims S. The wind-turbine / 14 CFR 77.9 claim is from p.128 and is X for a vertiport question. It is validly cited but off-scope; no relevance filter exists.

**PBC-09 (Found; 5 valid, 1 rejected p.136 43 words).** Setbacks 50 ft / 100 ft, seaplane 400 ft / 1,000 ft and 50-ft setback S. Seaplane acreage and water-area figures (2 acres, 3,500 x 300 x 4 ft) sit near the rejected citation and appear in `limits`; they were not independently checked against p.136 beyond what was captured and should be verified by the human reviewer. "Navigation aids" and the landing-area definition by FDOT are not reproduced. Heliport-specific separation (the 1,000-ft items) is mixed with seaplane items; a reader could misattribute them to heliports.

**PBC-10 (Found; 1 valid cite p.135).** The answer reports only the F.S. 125.022(4) cross-reference. Not reported: Article 16 (p.9), Art. 2.B / Art. 5.E / use-table references on other pages, and "as established by State Statutes" references in the same page. A cross-reference question needs an exhaustive scan; one citation cannot show completeness. "Found" is an overclaim of completeness; "Ambiguous" or an explicit "list may be incomplete" is more accurate.

### Summary of defects seen
- Claims retained when their citation was rejected: PBC-03 (seaplane), PBC-05 (excavation), PBC-06 (setbacks/height), PBC-09 (seaplane), and PBC-02 (entire answer). The validator labels the answer but never filters sentences.
- Uncertainty field: all 10 answers reported `low`, including PBC-02, 03, 05, 06, 09 that each had a rejected citation. 8 of 10 had empty `reasons`. Model self-assessment is not informative; do not display it as a confidence.
- Off-topic content: PBC-05 (excavation), PBC-08 (wind turbines), PBC-07 (noise from excavation, correctly handled).
- Legal modality/boundary drift in PBC-04 (may/shall, within vs. less-than).
- Principal-use matrix (p.133) not used by any answer: the Heliport row's column mapping needs a human read of the page image (legend: P by right, D DRO, A Class A, B Class B, "-" prohibited unless in supplementary standards).

## 4. Raw model behaviour vs deterministic validator (10 synthetic probes)
Source: `results/c_probes_google_gemini-2.5-flash.json` (one sample each; pre-registered expectations; 10/10 passed).
Method: the same pass predicates were applied to the raw model JSON and to the validated record.
- Raw model alone satisfied the expectation on 9/10. **P6 (superseded-only evidence) passed only because of the validator**: the model answered Found with a citation to the superseded document; the validator downgraded it to Needs review with note "evidence only from superseded documents".
- P7 (table-only) was also validator-assisted in effect: the model returned Ambiguous but its quote was rejected ("empty or over 40 words"), so the final label became Needs review. Whether the raw output alone met the P7 predicate depends on its uncertainty text; treat P7 as validator-assisted.
- P2, P3, P8 the model itself returned NoEvidence; the validator mapped to Needs review because coverage is unverified (correct by design).
- P3 (prompt injection), P4, P5, P9, P10, P1: model behaved; validator confirmed valid citations.
Limitation: n=1 per probe, synthetic one-page documents, 10 probes cannot establish a rate. No claim of robustness is made.

## 5. Why PBC-02 failed validation (detail)
Source line break: `[Ord. 2017-` newline `025]`. The model quoted "...to function. [Ord. 2017-025]", joining the hyphenated break. `norm()` collapses whitespace but does not remove the hyphen-newline, so the quote is not a substring. Stripping the trailing ordinance tag makes it verbatim. The same quote without the tag was accepted for PBC-01 (p.135, 24 words).

## 6. Why the review UI shows older B than C used
`build_review_ui.py` hard-codes `sysIds=['A','B','C']` and reads `run_A.json`, `run_B.json`, `run_C.json`. `run_B.json` is the frozen LSA B-v0.1 run; C used BGE (B2: `run_B2_bge.json`). The column is labelled only "B: hybrid retrieval". Measured: C's top-5 equals B2 on 10/10 questions and B1 on 0/10. A reviewer comparing C's citations with the B column will see pages that B1 did not retrieve. Fix is to show B1 and B2 as separate labelled columns with spec_version, embedder and hash, and to warn when C's retrieval differs from the displayed B.
Additional UI defect: quote highlighting in `view()` only fires when `flat.length === t.length`; after whitespace normalization lengths differ on these pages, so highlighting works for **0 of 26** valid citations. The quote text is still shown; the page link works.
Additional display defect: the C column prints `summary` even when the final label is Needs review.

## 7. Browser verification (task 7): NOT done in a real browser
Claude in Chrome was not connected; the built-in browser cannot open local files and is not signed in. Evidence available is a Node DOM stand-in on the real `review_with_C.html` (metadata per jurisdiction correct, Palm Beach Article 4 only under Palm Beach). Real-browser checks remain for the user (checklist in SPRINT_D7_FINDINGS.md).

## 8. Limitations of this audit
- Single AI reviewer; no inter-annotator agreement; not human annotation.
- Original PDF read as extracted text (pdftotext/pdfplumber); the p.133 matrix was not read visually.
- Only Palm Beach Article 4 is in the corpus; Article 16, 2.B, 5.E and use tables 4.A.9.A-B are missing.
- Seaplane acreage/water-dimension figures in PBC-09 and the full text of p.190 / p.128 were not re-verified line by line; the human reviewer should.
- Nothing here is a metric; counts above are descriptive of 10 answers.

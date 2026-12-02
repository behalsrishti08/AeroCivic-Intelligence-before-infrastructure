# C-v0.2 Dev-10 live run: offline audit (Sprint D8D)

Scope: read-only audit of `results/c2/run_C2_dev10_google_gemini-2.5-flash.json`, its trace, `retrieval_reuse_dev10.json` and `comparison_dev10.json`, compared with C-v0.1 (`results/run_C.json`) and the captured Palm Beach Article 4 PDF (`captured/pbc_article4/Article4.pdf`, sha256 `3fc05580...b951`, 207 pages).
No inference, no network, no gold labels, no edits to frozen files.

## Evidence classes used in this document

| Class | Meaning | Who |
|---|---|---|
| A. Automated structural validation | Quote found on cited page (Q-v1), wording flags (K-v2), cross-reference index (X-v1) | Frozen code |
| B. AI reviewer observation | I read the model output against the PDF text by eye. **Not independent, not a gold label.** | Claude |
| C. Independent human evaluation | None exists. All 30 gold labels remain pending. | n/a |

No accuracy or improvement claim is made anywhere below. Without class C there is nothing to measure accuracy against.

## 1. Headline finding: exit status 0 hid an incomplete run

Of 10 Palm Beach questions, **2 produced a usable C-v0.2 answer** (PBC-01, PBC-02), **1 produced a "no evidence found" outcome** (PBC-07), and **7 produced no usable output**.

| Question | Outcome | Cause |
|---|---|---|
| PBC-01, 02 | Answered, 1 claim each | n/a |
| PBC-03, 04, 05, 06 | `no_usable_model_output` | Output truncated at the 1,600-token cap (`finish_reason=length`) and retried once with the same result |
| PBC-07 | Model returned zero claims, `Needs review` (`no_evidence_found_coverage_unverified`) | Valid response |
| PBC-08 | `no_usable_model_output` | HTTP 402 |
| PBC-09 | Not sent | HTTP request cap 12/12 reached |
| PBC-10 | Not sent | HTTP request cap 12/12 reached |

The earlier recommendation in `C_V0_2_LIVE_PROBE_AUDIT.md` ("proceed with the frozen Dev-10 run") did not anticipate this. The synthetic probes used short evidence sets and did not predict truncation on real pages. That recommendation should be treated as superseded for the purpose of judging readiness.

Observed defect (not fixed, per the instruction not to modify frozen code): the run command exits 0 even though most questions have no usable output, and `comparison_dev10.json` has no incomplete marker. A reader of the comparison alone would not know 7/10 are missing. The v4.1 build shows each question's review status, so the gaps are visible there.

Design note: `analyse` retries once on `JSONDecodeError`. A truncated response is invalid JSON, so it is retried with the same prompt at temperature 0. That is near-certain to truncate again, and each of PBC-03 to 06 spent 2 of the 12 requests this way (8 requests, all `finish_reason=length`).

## 2. Accounting (from the run's own `accounting` block)

| Item | Value |
|---|---|
| Logical calls | 13 |
| HTTP requests | 12 (cap 12, reached) |
| HTTP ok / failed | 11 / 1 (the failure is the HTTP 402 on PBC-08) |
| HTTP-layer retries | 0 (the 8 "retries" above are logical JSON retries in `analyse`, counted as separate HTTP requests) |
| Finish reasons | stop 3, length 8 |
| Prompt tokens | 59,938 |
| Completion tokens | 13,160 |
| Total tokens | 73,098 (cap 150,000) |
| Requests without usage | 0 |
| Provider-reported cost | $0.044957 (11 cost reports) |
| Client-side upper bound spent | $0.054 of a $0.11 limit (not a provider-side cap) |
| Budget status | `HTTP request cap reached (12/12, retries included)` |

Truncation: 8 of 11 successful responses ended with `length`. Every one of PBC-03 to 06 was truncated on both attempts. The 402 failure has no usage record and may still have been billed; the run file cannot tell. Check the provider dashboard.

Hashes: run `50645a65...`, probes `a921d842...`, as recorded earlier.

## 3. Page-level vs. necessary cross-references (limitation)

X-v1 lists every cross-reference found on any cited page and flags those whose target is not in the captured corpus. It does not decide whether a reference is needed to answer the question. Frozen validators are unchanged.

- **PBC-01 and PBC-02**: both flagged `unresolved_cross_references_on_cited_pages` for F.S. § 125.022(4), so their status is "Supported with review flags". On p.135 that reference sits in the DRO and Class A approval paragraph, not in the Heliport or Vertiport definition. For these two questions the flag is **page-level and not necessary** to the definition (class B).
- **Necessary example, C-v0.1 PBC-08 and PBC-10**: the question is about state or federal approvals, and the answer rests on F.S. § 125.022(4) and the FAA and FDOT requirements. There the reference is part of the answer.
- **Necessary example, truncated C-v0.2 PBC-06 output**: the model itself wrote claims that point to Art. 16, Airport Regulations ("subject to special regulations as specified in Art. 16"). Art. 16 is not captured, so an airport-compatibility answer cannot be completed from this corpus.
- Not in the captured corpus: Art. 16, Art. 2.B, Art. 5.E, Tables 4.A.9.A-B. Art. 5.E is the target of the excavation noise reference on p.193, so PBC-07 cannot be settled from Article 4 alone.

Consequence: the "review flags" status over-reports for pure definitions and cannot separate a harmless reference from a decisive one. A planner would need to read the flag detail. The right fix (a necessity classification) belongs in a future validator version, not this one.

## 4. Per-question findings

C-v0.1 citation counts are from `run_C.json` (26 valid citations across PBC-01 to 10). All 26 C-v0.1 quotes and both C-v0.2 quotes were found on the cited pages of the captured PDF (class A, text match).

| ID | Question | C-v0.1 (class A + B) | C-v0.2 (class A + B) | Notes against the PDF |
|---|---|---|---|---|
| PBC-01 | Explicit definition of vertiport | Found, 1 valid citation, p.135 | 1 claim, 1 citation p.135, valid, 24-word quote, no wording flags; status "Supported with review flags" (F.S. cross-ref, not necessary) | p.135 "2. Heliport or Vertiport a. Definition" matches. "Vertiport" appears only on pp.5 and 135. Claim text is a near-copy of the definition. Both systems agree. |
| PBC-02 | Definition of heliport or helipad | Needs review, **0 valid citations** (summary gives a definition without a validated quote) | Same single claim and citation as PBC-01, valid | The word "helipad" occurs only on p.135, in use text, never in a definition. The claim defines Heliport or Vertiport, not helipad. Answer is partial for "helipad" (class B). C-v0.2 is better supported structurally than C-v0.1 here, but this is not an accuracy claim. |
| PBC-03 | Zoning districts mentioning aviation landing facilities | Found, 4 valid, pp.135-136 | **Truncated, no usable output** | Unvalidated partial output (class B, no validators run): 16 complete claims, 9 citation ids, cut off mid-list at the Landing Strip subdivision item. Heliport claims match p.135 districts (AGR, AR, AP, RE, RM). Modality in the partial: the ag-use claims say "may be allowed" and "ten acres" but drop "shall be Permitted by Right"; the PDF has it. Numbers 1,000 ft and 10 and 20 acres match. |
| PBC-04 | Permitted vs conditional classification | Found, 5 valid, p.135 | **Truncated** | Partial (class B): 15 complete claims, 15 distinct citations, one per sub-item. Includes the 1,000 ft Public Park and Government split and the "measurement from helipad edge to property line" scope, matching p.135. The emergency-helipad exception and Hospital item are present. Output was cut after claim 15. Dependency fields look consistent. |
| PBC-05 | Special approval or hearing procedure | Found, 5 valid, p.135. C-v0.1 summary leads with Type 3 Excavation Class A review, which is off-topic for aviation | **Truncated** | Partial (class B): 15 claims. It pulls in Outdoor Entertainment (BDB notification, 1,000 ft) and Special Event collocation. These may be relevant to a Class A discussion but are not aviation-specific, so relevance is doubtful. It does capture the F.S. § 125.022(4) DRO and Class A sentence (a necessary reference here) and Art. 4.B.11.C.8. |
| PBC-06 | Airport overlay or compatibility | Found, 1 valid, **p.9** | **Truncated** | Partial (class B): 16 claims including 50 ft and 100 ft setbacks, the Variance height rule, and the tower lighting items. Several of these are communications-tower rules, which are off-topic. Art. 16 is flagged by the model as the controlling reference and is not in the corpus. C-v0.1 cites only p.9; the PDF text for that page was not independently judged as an overlay provision. |
| PBC-07 | Noise provisions for aviation facilities | "Pages do not contain explicit noise provisions; noise found pertains to excavation", Needs review | Zero claims; `Needs review`, no-evidence reason with coverage unverified | PDF scan: "noise" appears on 10 pages; p.193 is excavation noise referring to Art. 5.E, p.195 refers to Art. 4.B.10.C.5.i, and neither mentions aviation. Both systems abstain correctly relative to the captured Article 4 text (class B). This does not show that Palm Beach has no aviation noise rule. Art. 5.E is missing. |
| PBC-08 | State or federal aviation approvals | Found, 3 valid, pp.128, 135 | **HTTP 402, no output** | C-v0.1 only. Cited material (variance for height if required by Federal or Florida law; FAA and FDOT items in F.S. § 125.022(4)) is on p.135 per the PDF. Not re-judged in detail. |
| PBC-09 | Dimensional, setback, location | Found, 6 valid, pp.135-136 | **Not sent** | C-v0.1 only. The 50 ft structure setback and 100 ft landing area setback are on p.135 B.1. Seaplane separation distances were not re-checked. |
| PBC-10 | Cross-references needing another section | Found, 1 valid, p.135 | **Not sent** | C-v0.1 only. Only one reference (F.S. § 125.022(4)) is cited, so it is likely incomplete: the retrieval for this question also included p.133, 141, 1 and 5 (hits), and the 14 CFR § 77.9 item was not rechecked. |

Aspects requested in task 4:

- **Citation validity**: all cited quotes found on the cited page (class A). Not shown: that a quote supports the claim.
- **Unsupported claims**: none in the two usable C-v0.2 answers (0 unsupported, 0 partial, 0 flags).
- **Dependencies**: only the truncated outputs carry dependency structure; the IDs I read were internally consistent (class B, unvalidated).
- **Modality and exceptions**: one observed omission, "Permitted by Right" dropped from the ag-use claim in the truncated PBC-03 output; the emergency-helipad exception was kept in PBC-04.
- **Numerical boundaries**: 1,000 ft, 10 acres, 20 acres, 50 ft and 100 ft all match the PDF in the partial outputs. "More than 1,000 ft" vs "within 1,000 ft" was preserved. Class B only, because validators were not run on truncated output.
- **Relevance**: PBC-05 and PBC-06 partials include non-aviation material. PBC-02 answers only half the question.
- **Conflicting evidence**: none observed.
- **Unresolved cross-references**: section 3.

## 5. Retrieval-reuse and comparison files

- `retrieval_reuse_dev10.json`: matches the stored B2 retrieval; page-alignment checked by me with Jaccard >= 0.9 over the 24 retrieved pages. Class A.
- `comparison_dev10.json`: counts are correct, but it does not say the run is incomplete, and its aggregate must not be read as comparing two complete systems. Recommended future change: add an `incomplete: true` field and the count of questions with usable output.

## 6. What this does and does not show

Shows: the pipeline runs end-to-end on real pages; quotes validate on the cited pages in the answers it produced; the budget guards stopped the run at the cap.
Does not show: that C-v0.2 is more accurate than C-v0.1, or that it answers the Dev-10 set. Only 2 of 10 questions have a validated answer.

## 7. Options for the next step (not taken)

1. Rerun Dev-10 under a new output name (for example `run_C2_dev10b_...`) with a higher `--max-output-tokens` (the four truncated outputs hit the 1,600 cap with 15-16 claims each and were unfinished; the needed size is unknown, and a value such as 4,000 would be a guess to confirm) and a larger request cap with a cost limit. This needs your approval because it is paid inference.
2. Do not rerun truncated questions with the identical settings; they will truncate again.
3. Consider a future C-v0.3 note: do not retry on `finish_reason=length`; mark the run incomplete; exit non-zero.
4. Independent annotation of the 30 gold labels remains the blocker for any accuracy statement.

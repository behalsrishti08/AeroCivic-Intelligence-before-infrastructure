# Progress report for office hours, 2026-11-25 (updated 2026-11-23, after Sprint C)

**Project:** AAM Planning Evidence Assistant. Locates and cites municipal zoning provisions relevant to vertiports, with applicability, uncertainty and abstention. No legal compliance determinations. A human planner decides.

## Built (code complete and unit-tested on synthetic text)
- **System A** (frozen A-v0.2) and **System B-v0.1** (BM25 + LSA + rank fusion): run on the real Palm Beach Article 4.
- **System B-v0.2** (bge-small via FastEmbed): written; **not smoke-tested** (needs your Mac).
- **System C-v0.1** (hybrid retrieval + OpenRouter LLM with validated page citations, applicability, uncertainty, abstention): written; **no real LLM run yet, so no C results**.
- **Review interface** (single HTML page): A/B/C side by side, source pages with highlights, rejected citations, uncertainty, document versions.
- **Tests:** B 7/7, C and safety 13/13, A self-test, all on synthetic text. These show the safety logic works; they do not measure accuracy.

## Real results so far (descriptive; no gold labels)
Palm Beach, k=5: page 135 (the "Heliport or Vertiport" definition) is in the top 5 for A on 9 of 10 questions and B on 10 of 10. B returned 22 of 50 pages without any keyword (shown but never counted as evidence). With paraphrased queries B-v0.1 (LSA) lost page 135 on 2 of 10 questions and those two safely became "Needs review". These numbers say the known page is retrievable; they are not accuracy figures.

## Verified facts
- **Palm Beach Article 4:** SHA-256 `3fc05580…b951`, 207 pages, Supplement 32; definition on page 135 (teammate-verified).
- **HB 1093 (Ch. 2026-35):** enacted sections are public-private-partnership and airport-infrastructure funding; the model siting code and preemption appeared in a draft (c2) only. Based on a summarizing tool; one teammate should read the enrolled PDF.
- **Municode versions:** Lakeland "Mar 27, 2026 (current)", Supp. 7, through Ord. 6127; Orlando "Oct 7, 2026 (current)".

## Not done / blockers
1. FastEmbed smoke test and any real System C run (need your Mac and your OpenRouter key; see `RUNBOOK.md`). Your computer's Linux workspace could not start (low disk space), so I could not run anything there.
2. Lakeland and Orlando files are not captured (`MANUAL_CAPTURE.md` has exact steps).
3. Human annotation has not started; there are no gold labels, so no recall, F1 or unsupported-claim rate exists.
4. Page-level citations only; no deployment on GCP; submission is December 2, 4:00 PM.

## What we can honestly demo on the 25th
The pipeline on one real document, the interface with real retrieved pages and abstentions, the safety tests, and the plan. If System C is run before then, show its validated and rejected citations as unverified outputs. Do not claim accuracy.

## Questions for Professor Navarro
1. The HB 1093 link was the c2 draft; the enrolled text appears to be funding only. Is that your reading?
2. Which Polk County document should we add?
3. Do planners struggle with scattered provisions, and which approval documents matter most?

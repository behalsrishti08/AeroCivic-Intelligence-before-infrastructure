# C-v0.2 Unseen-20 evaluation protocol (Palm Beach + Lakeland)

Status: DRAFT, prepared in Sprint D8C. **Nothing here has been run. No question has been written, no gold label exists, and none is created by this document or its tooling.** This extends `docs/C_V0_2_EVALUATION_PROTOCOL.md` (the Unseen-N set) to a concrete 20-question design.

## 1. Gate conditions (all must hold; otherwise do not start, or shrink the design as stated)

| # | Condition | If it fails |
|---|---|---|
| G1 | **Lakeland corpus captured** (the municipal code pages that govern aviation, heliport and vertiport uses, plus its zoning definitions and use table), ingested into `passages.jsonl`, with documents and versions recorded in `juris.json`. Today Lakeland is **not captured**. | Run Palm Beach only (up to 20 questions) and state in every result that nothing is known about a second jurisdiction. Do not describe it as a cross-jurisdiction test. |
| G2 | **Coverage verified by a human** for each jurisdiction (the annotator confirms which articles/tables were captured and which are missing). Palm Beach today: Article 4 only; Art. 2.B, 5.E, 16 and Tables 4.A.9.A-B are not in the corpus. | Questions whose answer depends on missing text are marked `corpus-incomplete` by the annotators and reported separately, never scored as errors of the system. |
| G3 | **Two independent annotators plus one adjudicator**, none of whom wrote the questions and none of whom has seen a run file, audit, review page, probe result or model answer. | Without two annotators there is no agreement estimate: keep the set as exploratory and say so. Without any independent annotator, do not report accuracy figures at all. |
| G4 | The original captured PDFs are available to the annotators (Palm Beach: `captured/pbc_article4/Article4.pdf`, SHA-256 3fc05580…b951, 207 pages, restored and verified in D8C). | Do not substitute a newer live PDF; if a PDF changed, capture it as a new document version and re-ingest. |
| G5 | A pre-registered **query rule for unseen questions** exists (see section 4). It does not exist yet. | Retrieval for unseen questions cannot be run; build the rule first (this is code work, not part of D8C). |

## 2. Size and allocation

Target 20 questions: 10 Palm Beach (not reusing PBC-01..10, which are Dev-10 and contaminated) and 10 Lakeland. If G1 fails: up to 20 Palm Beach questions. Questions per category (balanced as far as the corpus allows): definition or existence of a term (2-3 per jurisdiction), where a use is permitted or prohibited (2-3), numeric standards (distances, heights, sizes: 2-3), conditions and exceptions (2-3), cross-reference-dependent questions (1-2), and at least 2 questions per jurisdiction whose true answer is **not in the corpus** (to test abstention). A question whose answer is a table cell is allowed only if the annotator can read the table in the original PDF; the system will report `Needs review` for it, and that is the correct behaviour to score.

Timing note: the hackathon deadline is Dec 2, 4 PM and judging is Dec 3. Writing 20 questions, two independent annotations of 20 questions against a 207-page ordinance (plus a second jurisdiction), adjudication, and runs is realistically days of human work. If annotators cannot be secured before the deadline, present this as the **planned** evaluation, not as a result.

## 3. Roles and isolation (the important part)

* **Question author**: a person who has not seen any system output for these questions. Writes the 20 questions from the PDFs and the category list, in plain language, one sentence each, no reference to systems, models, labels or retrieval terms. Questions are written to `unseen_questions.csv` with exactly the columns `ID, Jurisdiction, Question`, IDs `UPB-01..` and `ULK-01..`. The file is hashed (SHA-256) and the hash is recorded in the experiment log **before** any system runs on it; after that the wording is frozen.
* **Annotators A and B**: work alone, only from the annotator package (section 5), never from any file under `results/` or `docs/`.
* **Adjudicator**: resolves disagreements after both are done; sees both annotations and the PDFs only.
* **Engineer (you or me)**: builds the package, runs systems, never sees gold labels until the run files are written and hashed (blind order: freeze questions, run systems, then unseal gold).

Annotators must **not** be shown: any run file or trace, the audits, the review pages, probe results, the comparison report, existing annotation workbook rows for other questions, model summaries or citations, system names or confidence-like numbers. `aam_baseline/make_annotator_package.py` builds the package from an allowlist and refuses anything else (section 5). The existing `annotations_run1.xlsx` has 30 pending rows and is **not** used for Unseen-20; none of its rows is filled in by this protocol.

## 4. What must be built before a run (not built in D8C)

1. A pre-registered retrieval query rule for unseen questions. The current B2 retrieval uses a frozen query per question *type* (B.QUERIES); unseen questions need a rule fixed in advance, e.g. the question text verbatim, identical for A, B1 and B2, hashed, with no tuning after seeing results.
2. A run mode that takes `unseen_questions.csv` instead of the annotation workbook and records the question-set hash.
3. A new output namespace such as `run_C2_unseen_<model>.json`, and a separate cost approval (about 20 requests; expect on the order of the Dev-10 cost, but this is a planning figure, not a measurement).
4. A gold-label ingestion script that validates the filled template and joins on question ID after the runs are hashed.

## 5. Annotator package

```bash
python3 aam_baseline/make_annotator_package.py --questions unseen_questions.csv \
  --pdf captured/pbc_article4/Article4.pdf [--pdf captured/lakeland_<doc>/<file>.pdf ...] --out annotator_package_unseen20_v1
```

It writes only: the named PDFs (files under `captured/`), `questions.csv`, `gold_template_blank.csv` (ID, Jurisdiction, Question, then **empty** columns for answerability, reference pages, key facts with short exact quotes, conditions and exceptions, cross-references and whether their targets are in the corpus, modality- and number-sensitive facts, annotator ID, notes), `ANNOTATION_INSTRUCTIONS.md` and `MANIFEST.json` (SHA-256 of every file). It refuses a PDF outside `captured/`, a file name that looks like a run, trace, audit, review, probe, comparison or model output, a questions file with extra columns (for example a gold label column), a question that mentions a system, model or label term, and an output folder that already exists. It scans its own output and removes the package if a deny-listed term appears.

## 6. Procedure

1. Check G1-G5; record which hold.
2. Question author writes `unseen_questions.csv`; freeze and hash it; log the hash.
3. Build the package; send it to annotators A and B separately (no shared channel).
4. Annotators return filled templates. Compute raw agreement and Cohen's kappa on answerability and on the reference page sets; the adjudicator resolves disagreements; the adjudicated file is hashed and stored apart from `results/`.
5. **Only after step 4 is hashed:** run A, B1, B2, C-v0.1 and C-v0.2 on the frozen question file, with C-v0.2 and the validators exactly as frozen in `FROZEN_C2_PREREG.txt` (a new freeze if anything changed, recorded). No prompt, validator, threshold or retrieval change after the first unseen run.
6. Score with the metrics and denominators in `C_V0_2_EVALUATION_PROTOCOL.md` (retrieval hit@5 and rank; citation validity; claim structural support; human claim support; unsupported-conclusion rate; exception completeness; answer coverage; abstention in both directions; wording-flag precision; cross-reference recall; cost and latency). Report every denominator, counts before percentages, and the `corpus-incomplete` group separately. With 20 questions most rates carry very wide uncertainty; give counts and avoid ranking systems on small differences.

## 7. Limits to state next to any result

* 20 questions in at most two jurisdictions is a small, non-random sample. It supports statements about those questions, not about municipal codes in general.
* Gold labels come from at most two annotators and an adjudicator; they are human judgements with their own error. Report agreement.
* The language model may have seen public ordinance text during training; an unseen question is unseen by the *project*, not necessarily by the model.
* A valid citation shows the quoted words are on the cited page; it does not show the claim follows from them. The system gives planners evidence to review and makes no compliance determination.

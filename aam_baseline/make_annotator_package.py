#!/usr/bin/env python3
"""Build an ANNOTATOR PACKAGE for independent gold labelling (Unseen-N). Allowlist only; offline.
The package contains exactly: (1) the captured source PDFs you name (files under captured/ only), (2) a question list with ID / Jurisdiction / Question and nothing else,
(3) a blank gold-label template (ID, Jurisdiction, Question, then EMPTY annotation columns), (4) generated instructions, (5) MANIFEST.json with SHA-256 of every file.
It refuses: any file outside captured/, any file whose path suggests a run, trace, audit, review page, probe, comparison, model output or the existing annotation workbook,
a questions CSV with columns other than ID, Jurisdiction, Question, and an existing output directory. No label is generated; nothing is copied from results/.
  python3 make_annotator_package.py --questions unseen_questions.csv --pdf captured/pbc_article4/Article4.pdf [--pdf ...] --out annotator_package_<tag>
After building, the package is scanned for deny-listed terms; the scan result is printed and stored in the manifest."""
import argparse, csv, hashlib, json, re, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DENY = re.compile(r"(run_|trace_|audit|review|probe|compar|revalid|annotations?_run|gold|model|answer|c2?_|results/|\.jsonl$|\.xlsx$|\.html$|\.json$)", re.I)
BODY_DENY = re.compile(r"\b(System [ABC]|C-v0\.[12]|BM25|BGE|Gemini|OpenRouter|run_C|run_B|retrieval|model answer|Found|Needs review)\b", re.I)
GOLD_COLS = ["ID", "Jurisdiction", "Question", "Answerable in captured corpus (yes/partly/no/corpus-incomplete)", "Reference page(s)", "Key facts each with short exact quote",
             "Material conditions and exceptions", "Cross-references the answer depends on (in corpus? yes/no)", "Modality- or number-sensitive facts", "Annotator ID", "Notes / ambiguity"]
INSTR = """# Annotation instructions (independent gold labelling)

You are preparing the reference answer for each question BEFORE seeing any system. Work alone; do not discuss with the other annotator until both of you have finished.
Use only the PDFs in this folder. Do not use search engines or AI assistants for the answer.

For each question in `gold_template_blank.csv`:
1. Decide whether the PDFs answer the question (yes / partly / no / corpus-incomplete: the answer depends on a document that is not here).
2. List the page number(s) holding the answer (the page number printed in the PDF viewer).
3. List each key fact with a SHORT exact quotation (at most 40 words each).
4. List every condition or exception that changes the answer (distances, districts, 'unless', 'except', 'subject to').
5. List every cross-reference the answer depends on (e.g. 'Article 5.E') and whether its target is in these PDFs.
6. Mark facts where the exact modal word (shall / may / must / prohibited) or an exact number matters.
7. If you are unsure, write the uncertainty in Notes. 'No' and 'corpus-incomplete' are valid answers.

Fill in your Annotator ID on every row. Return the filled CSV only.
"""

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--questions", required=True); ap.add_argument("--pdf", action="append", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); out = Path(a.out)
    if out.exists(): sys.exit(f"{out} exists; not overwriting.")
    with open(a.questions, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f); rows = list(rd)
        if rd.fieldnames != ["ID", "Jurisdiction", "Question"]: sys.exit(f"questions CSV must have exactly the columns ID, Jurisdiction, Question (got {rd.fieldnames}).")
    if not rows or any(not (r["ID"] and r["Question"]) for r in rows): sys.exit("questions CSV is empty or has blank cells.")
    if len({r["ID"] for r in rows}) != len(rows): sys.exit("duplicate question IDs.")
    for r in rows:
        if BODY_DENY.search(r["Question"]) or len(r["Question"]) > 400: sys.exit(f"question {r['ID']} mentions a system/model/label term or is too long; fix before packaging.")
    pdfs = []
    for p in a.pdf:
        p = Path(p).resolve()
        try: rel = p.relative_to(ROOT)
        except ValueError: sys.exit(f"{p} is outside the repository; only files under captured/ are allowed.")
        if rel.parts[0] != "captured" or p.suffix.lower() != ".pdf" or not p.is_file(): sys.exit(f"{rel} is not a captured PDF under captured/.")
        if re.search(r"(run_|trace_|audit|review|probe|compar|answer|model)", p.name, re.I): sys.exit(f"{p.name} looks like a non-source file; refused.")
        pdfs.append(p)
    out.mkdir(parents=True)
    for p in pdfs: shutil.copy2(p, out / p.name)
    with open(out / "questions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["ID", "Jurisdiction", "Question"]); [w.writerow([r["ID"], r["Jurisdiction"], r["Question"]]) for r in rows]
    with open(out / "gold_template_blank.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(GOLD_COLS); [w.writerow([r["ID"], r["Jurisdiction"], r["Question"]] + [""] * (len(GOLD_COLS) - 3)) for r in rows]
    (out / "ANNOTATION_INSTRUCTIONS.md").write_text(INSTR)
    files = sorted(x for x in out.iterdir())
    leaks = [x.name for x in files if x.suffix.lower() != ".pdf" and DENY.search(x.name) and x.name not in ("gold_template_blank.csv", "questions.csv", "ANNOTATION_INSTRUCTIONS.md")]
    for x in files:
        if x.suffix.lower() in (".csv", ".md") and BODY_DENY.search(x.read_text(encoding="utf-8")): leaks.append(f"{x.name} (body)")
    man = dict(purpose="independent gold labelling package", files={x.name: dict(sha256=sha(x), bytes=x.stat().st_size) for x in files}, leak_scan=dict(terms_checked="run/trace/audit/review/probe/comparison/model/answer/system names", findings=leaks))
    (out / "MANIFEST.json").write_text(json.dumps(man, indent=1))
    if leaks: shutil.rmtree(out, ignore_errors=True); sys.exit(f"leak scan failed: {leaks}; package removed.")
    print(f"package {out}: {len(pdfs)} PDF(s), {len(rows)} question(s), blank template; leak scan clean")

if __name__ == "__main__":
    main()

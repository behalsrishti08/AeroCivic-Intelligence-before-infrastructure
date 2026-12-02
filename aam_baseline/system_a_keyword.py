#!/usr/bin/env python3
"""System A: keyword + curated synonyms baseline for the AAM planning-evidence pilot.

Status: v0.2 (candidate for freezing). No accuracy has been measured with this code.

Pipeline (all page-level, so Systems A, B and C can be scored on the same citations):
  ingest   CORPUS_DIR  PASSAGES.jsonl     PDF/text -> one passage per page, with file hash
  run      PASSAGES.jsonl  JURIS.json  ANNOTATIONS.xlsx  RUN.json  [--k 5]
  eval     RUN.json  ANNOTATIONS.xlsx      metrics from HUMAN-REVIEWED rows only
  selftest                                  plumbing check on throwaway synthetic text

JURIS.json maps a jurisdiction to its corpus and a HUMAN coverage attestation:
  {"Lakeland": {"documents": ["lakeland_art2", "lakeland_art5"],
                "required_documents": ["definitions", "permitted_uses", "master_use_list"],
                "coverage_verified": false}}
(A bare list of doc_ids is accepted and treated as coverage_verified = false.)
coverage_verified may be set true only by a person who has checked that the captured
documents contain every required part of the code. While it is false, or if a listed
document was not ingested, a negative result becomes "Needs review" (evidence found is
still shown). "Not found in reviewed scope" therefore always means: absent from a corpus
a person has attested as complete.

Matching semantics (explicit): a term matches as a whole word with an optional plural
(-s/-es), so "airport" matches "airports" but "noise" does not match "noiseless".
A trailing * marks a deliberate stem ("compatib*" matches compatible/compatibility).

Manual-review procedure for tables (use matrices, setback tables): the extracted text is a
pointer only. Open the original PDF at the cited page, read the row and column in the table
itself, and record the label and exact quote from the PDF. Never label from extracted text.

Gold pages in the workbook's "Section/page" column must be written as doc_id:page,
separated by ';'  (e.g. pbc_article4:135).  Anything else is excluded from recall.

Rules this code enforces:
  * eval never computes a metric from a row that is not marked Reviewed with a valid label.
  * a jurisdiction with no captured text gets "Needs review", never "Not found".
  * "Not found in reviewed scope" means only: not found in the documents ingested.
"""
import argparse, datetime, hashlib, json, math, re, shutil, subprocess, sys, tempfile
from collections import defaultdict
from pathlib import Path

SPEC_VERSION = "A-v0.2"
FACILITY = ["vertiport", "heliport", "helipad", "helistop"]
RELATED = ["rotorcraft", "helicopter", "vtol", "vertical take-off", "vertical takeoff",
           "vertical landing", "evtol", "landing pad", "aircraft landing", "landing area",
           "aviation facilit*"]
DEFN = ["means", "defined", "definition", "shall mean"]
LABELS = ["Found", "Not found in reviewed scope", "Ambiguous", "Needs review"]

# Frozen before any system is run. Change it only by bumping SPEC_VERSION and re-running.
# exact: terms that make a page count as Found.  related: terms that only make it Ambiguous.
# gate: every group needs at least one matching term on the page.  near: exact term must
# sit within 200 characters of a cue (used for "definition" questions).
SPEC = {
    1: dict(exact=["vertiport"], related=FACILITY[1:] + RELATED, cues=DEFN, near=True, gate=[]),
    2: dict(exact=["heliport", "helipad", "helistop"], related=["rotorcraft", "helicopter", "landing pad"],
            cues=DEFN, near=True, gate=[]),
    3: dict(exact=FACILITY, related=RELATED, cues=["district", "zoning", "table", "permitted"], gate=[]),
    4: dict(exact=FACILITY, related=RELATED, cues=["permitted", "conditional", "special exception", "by right"],
            gate=[["permitted", "conditional", "special exception", "prohibited", "by right"]]),
    5: dict(exact=FACILITY, related=RELATED, cues=["hearing", "special exception", "conditional use", "approval"],
            gate=[["hearing", "special exception", "conditional use", "approval", "site plan", "variance"]]),
    6: dict(exact=["airport"], related=["aviation", "airspace", "runway"],
            cues=["overlay", "compatib*", "height", "zoning"], gate=[["overlay", "compatib*", "airspace", "height"]]),
    7: dict(exact=["noise"], related=["sound", "decibel", "acoustic"], cues=FACILITY,
            gate=[FACILITY + ["aircraft", "airport", "aviation", "helicopter"]]),
    8: dict(exact=["faa", "federal aviation", "fdot", "department of transportation"],
            related=["federal", "florida statutes", "state approval"], cues=FACILITY,
            gate=[FACILITY + ["airport", "aircraft", "helicopter"]]),
    9: dict(exact=FACILITY, related=RELATED, cues=["setback", "distance", "feet", "minimum", "separation"],
            gate=[["setback", "distance", "feet", "height", "minimum", "separation"]]),
    10: dict(exact=FACILITY, related=RELATED,
             cues=["see section", "pursuant to", "in accordance with", "subject to", "chapter", "article"],
             gate=[["see section", "pursuant to", "in accordance with", "subject to", "chapter", "article"]]),
}


def spec_hash():
    return hashlib.sha256(json.dumps(SPEC, sort_keys=True).encode()).hexdigest()[:12]


def term_re(term):
    if term.endswith("*"):
        return r"\b" + re.escape(term[:-1])
    return r"\b" + re.escape(term) + r"(?:s|es)?\b"


def count(text_l, term):
    return len(re.findall(term_re(term), text_l))


def near(text_l, term, cues, win=200):
    cue_re = "|".join(re.escape(c) for c in cues)
    for m in re.finditer(term_re(term), text_l):
        if re.search(cue_re, text_l[max(0, m.start() - win): m.end() + win]):
            return True
    return False


def assess(text, spec):
    t = text.lower()
    ex = [x for x in spec["exact"] if count(t, x)]
    rel = [x for x in spec["related"] if count(t, x)]
    mention = []
    if spec.get("near") and ex:
        ok = [x for x in ex if near(t, x, spec["cues"])]
        mention = [x for x in ex if x not in ok]   # term present, no definition cue nearby
        rel = rel + mention
        ex = ok
    gate_ok = all(any(count(t, x) for x in g) for g in spec.get("gate", []))
    return ex, rel, gate_ok, mention


def bm25(pages, weighted, k1=1.5, b=0.75):
    n = len(pages)
    lens = [len(p["text"].split()) or 1 for p in pages]
    avg = sum(lens) / n
    low = [p["text"].lower() for p in pages]
    scores = [0.0] * n
    for term, w in weighted.items():
        tfs = [count(t, term) for t in low]
        df = sum(1 for x in tfs if x)
        if not df:
            continue
        idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
        for i, tf in enumerate(tfs):
            if tf:
                scores[i] += w * idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lens[i] / avg))
    return scores


def snippet(text, terms, width=160):
    flat = re.sub(r"\s+", " ", text)
    for t in terms:
        m = re.search(term_re(t), flat, re.I)
        if m:
            return flat[max(0, m.start() - width): m.end() + width].strip()
    return flat[: 2 * width].strip()


# ------------------------------------------------------------------ ingest
def pdf_pages(path):
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, text=True, check=True).stdout
        pages = out.split("\f")
        if pages and not pages[-1].strip():
            pages = pages[:-1]
        return pages, "pdftotext-layout"
    from pypdf import PdfReader
    return [(p.extract_text() or "") for p in PdfReader(str(path)).pages], "pypdf"


def cmd_ingest(a):
    out, n_docs = [], 0
    for f in sorted(Path(a.corpus).iterdir()):
        if f.suffix.lower() not in (".pdf", ".txt"):
            continue
        sha = hashlib.sha256(f.read_bytes()).hexdigest()
        if f.suffix.lower() == ".pdf":
            pages, extractor = pdf_pages(f)
        else:
            pages, extractor = f.read_text(encoding="utf-8").split("\f"), "text-formfeed"
        n_docs += 1
        for i, txt in enumerate(pages, 1):
            out.append(dict(doc_id=f.stem, page=i, text=txt, sha256=sha, extractor=extractor,
                            ingested_at=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")))
    Path(a.out).write_text("\n".join(json.dumps(r) for r in out), encoding="utf-8")
    print(f"ingested {n_docs} documents, {len(out)} pages -> {a.out}")
    print("Reminder: flattened PDF tables (use matrices) can lose column alignment; label from the original PDF.")


# ------------------------------------------------------------------ run
def read_sheet(path, sheet="Annotation 20"):
    import openpyxl
    ws = openpyxl.load_workbook(path, data_only=True)[sheet]
    head = [str(c.value).strip() if c.value is not None else "" for c in ws[1]]
    return [dict(zip(head, [c.value for c in row])) for row in ws.iter_rows(min_row=2)]


def qnum(qid):
    m = re.search(r"-(\d+)$", str(qid))
    return int(m.group(1)) if m else None


def load_juris(path):
    out = {}
    for j, v in json.loads(Path(path).read_text()).items():
        if isinstance(v, list):
            out[j] = dict(documents=v, required=[], coverage_verified=False)
        else:
            out[j] = dict(documents=v.get("documents", []), required=v.get("required_documents", []),
                          coverage_verified=bool(v.get("coverage_verified")))
    return out


def sha_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def question_hash(rows):
    key = [[str(r.get("ID")), str(r.get("Jurisdiction")), str(r.get("Question"))] for r in rows if r.get("ID")]
    return hashlib.sha256(json.dumps(key).encode()).hexdigest()[:12]


def evidence_type(ex, rel, mention, spec):
    if ex:
        return "definition" if spec.get("near") else "exact-term"
    return "mention only (no definition cue)" if mention else "related-term"


def cmd_run(a):
    pages = [json.loads(l) for l in Path(a.passages).read_text(encoding="utf-8").splitlines() if l.strip()]
    juris = load_juris(a.juris)
    rows = [r for r in read_sheet(a.annotations) if r.get("ID")]
    ingested = {p["doc_id"] for p in pages}
    manifest = {}
    for p in pages:
        m = manifest.setdefault(p["doc_id"], dict(sha256=p["sha256"], pages=0, extractor=p["extractor"]))
        m["pages"] += 1
    results = []
    for row in rows:
        qid, j = row.get("ID"), row.get("Jurisdiction")
        spec = SPEC.get(qnum(qid))
        cfg = juris.get(j, dict(documents=[], required=[], coverage_verified=False))
        docs = set(cfg["documents"])
        missing = sorted(docs - ingested)
        covered = cfg["coverage_verified"] and bool(docs) and not missing
        corpus = [p for p in pages if p["doc_id"] in docs]
        rec = dict(id=qid, jurisdiction=j, hits=[], label=None, coverage_verified=covered)
        if missing:
            rec["note"] = "listed documents not ingested: " + ", ".join(missing)
        if spec is None:
            rec["label"] = "Needs review"
            rec["note"] = "no frozen query spec for this question number"
        elif not corpus:
            rec["label"] = "Needs review"
            rec["note"] = "no captured text for this jurisdiction"
        else:
            weighted = {t: 2.0 for t in spec["exact"]}
            weighted.update({t: 1.0 for t in spec["related"]})
            weighted.update({t: 0.5 for t in spec["cues"] if t not in weighted})
            sc = bm25(corpus, weighted)
            ranked = []
            for p, s in zip(corpus, sc):
                ex, rel, gate_ok, mention = assess(p["text"], spec)
                if s > 0 and gate_ok and (ex or rel):
                    ranked.append((s, p, ex, rel, mention))
            ranked.sort(key=lambda x: -x[0])
            for s, p, ex, rel, mention in ranked[: a.k]:
                rec["hits"].append(dict(doc_id=p["doc_id"], page=p["page"], score=round(s, 3),
                                        evidence_type=evidence_type(ex, rel, mention, spec),
                                        exact=ex, related=rel, snippet=snippet(p["text"], ex or rel)))
            if any(h["exact"] for h in rec["hits"]):
                rec["label"] = "Found"
            elif rec["hits"]:
                rec["label"] = "Ambiguous"
            elif covered:
                rec["label"] = "Not found in reviewed scope"
            else:
                rec["label"] = "Needs review"
                rec["note"] = (rec.get("note", "") + " no hit, but corpus coverage is not verified, so absence is not concluded").strip()
        results.append(rec)
    run = dict(system="A", spec_version=SPEC_VERSION, spec_hash=spec_hash(), k=a.k,
               generated=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
               inputs=dict(passages_sha256=sha_file(a.passages), juris_sha256=sha_file(a.juris),
                           annotations_sha256_at_run=sha_file(a.annotations), question_set_hash=question_hash(rows),
                           corpus_manifest={d: m for d, m in manifest.items()
                                            if any(d in c["documents"] for c in juris.values())},
                           coverage={j: dict(c, covered=bool(c["coverage_verified"] and c["documents"]
                                                             and not set(c["documents"]) - ingested))
                                     for j, c in juris.items()}),
               results=results)
    Path(a.out).write_text(json.dumps(run, indent=1), encoding="utf-8")
    nr = sum(1 for r in results if r["label"] == "Needs review")
    print(f"{len(results)} questions -> {a.out}  (spec {SPEC_VERSION}/{run['spec_hash']}, k={a.k}); {nr} marked Needs review")


# ------------------------------------------------------------------ eval
def macro_f1(gold, pred):
    f1s = []
    for lab in set(gold) | set(pred):
        tp = sum(1 for g, p in zip(gold, pred) if g == lab and p == lab)
        fp = sum(1 for g, p in zip(gold, pred) if g != lab and p == lab)
        fn = sum(1 for g, p in zip(gold, pred) if g == lab and p != lab)
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return sum(f1s) / len(f1s)


def gold_pages(r):
    return set((d, int(n)) for d, n in re.findall(r"([A-Za-z0-9_\-]+):(\d+)", str(r.get("Section/page") or "")))


def cmd_eval(a):
    run = json.loads(Path(a.run).read_text())
    pred = {r["id"]: r for r in run["results"]}
    sheet = read_sheet(a.annotations)
    rows = []
    for r in sheet:
        status = str(r.get("Review status") or "").strip().lower()
        gold = r.get("Gold label")
        if status in ("reviewed", "second-reviewed", "verified") and gold in LABELS and r.get("ID") in pred:
            rows.append(r)
    print(f"System {run['system']}  spec {run['spec_version']}/{run['spec_hash']}  k={run['k']}")
    print(f"workbook sha256 {sha_file(a.annotations)[:12]}  (at run: {run['inputs']['annotations_sha256_at_run'][:12]})")
    if question_hash(sheet) != run["inputs"]["question_set_hash"]:
        print("WARNING: question set (ID/Jurisdiction/Question) changed since this run; re-run before scoring.")
    if not rows:
        print("0 reviewed gold records: no metrics computed. (No accuracy claims are possible yet.)")
        return
    tier_key = "Difficulty tier" if "Difficulty tier" in rows[0] else "Difficulty"
    by = defaultdict(list)
    for r in rows:
        by[str(r.get(tier_key) or "unknown")].append(r)
    by["ALL"] = rows
    report, nopages = {}, []
    hdr = ("slice", "n", "label acc", "macro-F1", "recall@k", "all-pages", "n(rec)", "unsup.", "n(Found)")
    print(f"{hdr[0]:<18}{hdr[1]:>3}{hdr[2]:>11}{hdr[3]:>10}{hdr[4]:>10}{hdr[5]:>10}{hdr[6]:>8}{hdr[7]:>8}{hdr[8]:>10}")
    for name, rs in by.items():
        g = [r["Gold label"] for r in rs]
        p = [pred[r["ID"]]["label"] for r in rs]
        acc = sum(1 for x, y in zip(g, p) if x == y) / len(rs)
        rec_hits = rec_all = rec_n = unsup = found_n = 0
        for r, pl in zip(rs, p):
            pages = gold_pages(r)
            got = set((h["doc_id"], h["page"]) for h in pred[r["ID"]]["hits"])
            if r["Gold label"] == "Found":
                if pages:
                    rec_n += 1
                    rec_hits += bool(pages & got)
                    rec_all += pages <= got
                elif name == "ALL":
                    nopages.append(r["ID"])
            if pl == "Found":
                # Unsupported = predicted Found and NOT (gold is Found with a gold page the system retrieved).
                # Gold-Found rows with no recorded gold pages cannot be judged: excluded and warned about.
                if r["Gold label"] == "Found" and not pages:
                    continue
                found_n += 1
                unsup += not (r["Gold label"] == "Found" and pages & got)
        report[name] = dict(n=len(rs), label_accuracy=acc, macro_f1=macro_f1(g, p),
                            recall_at_k=(rec_hits / rec_n if rec_n else None),
                            all_required_pages_recall=(rec_all / rec_n if rec_n else None), n_recall=rec_n,
                            unsupported_found_rate=(unsup / found_n if found_n else None), n_predicted_found=found_n)
        f = lambda x: f"{x:.2f}" if x is not None else "n/a"
        v = report[name]
        print(f"{name:<18}{len(rs):>3}{acc:>11.2f}{v['macro_f1']:>10.2f}{f(v['recall_at_k']):>10}"
              f"{f(v['all_required_pages_recall']):>10}{rec_n:>8}{f(v['unsupported_found_rate']):>8}{found_n:>10}")
    small = [k for k, v in report.items() if v["n"] < 5]
    if small:
        print("WARNING: n < 5 in slice(s): " + ", ".join(small) + ". Do not draw conclusions from these.")
    if nopages:
        print("WARNING: gold=Found with no doc_id:page in 'Section/page' (excluded from recall and unsupported rate): "
              + ", ".join(nopages))
    unver = [r["id"] for r in run["results"] if not r.get("coverage_verified")]
    if unver:
        print(f"NOTE: {len(unver)} predictions were made without verified corpus coverage (negatives forced to Needs review).")
    Path(a.run).with_suffix(".eval.json").write_text(json.dumps(report, indent=1))


# ------------------------------------------------------------------ selftest (synthetic, throwaway)
def cmd_selftest(_):
    import openpyxl
    # matching semantics
    assert count("noiseless engines", "noise") == 0 and count("noise limits", "noise") == 1
    assert count("airports are", "airport") == 1 and count("compatibility", "compatib*") == 1
    tmp = Path(tempfile.mkdtemp())
    corpus = tmp / "corpus"; corpus.mkdir()
    (corpus / "syn_alpha.txt").write_text("\f".join([
        "GENERAL PROVISIONS. Parking and signs are regulated elsewhere.",
        "Heliport means a facility for landing helicopters. Vertiport means a facility for vertical take-off and landing aircraft.",
        "Heliports are a conditional use in industrial districts and require a public hearing. A setback of 100 feet is required. See Section 9 for FAA approval."]))
    (corpus / "syn_beta.txt").write_text("A rotorcraft landing facility is permitted by right in district X.")
    (corpus / "syn_gamma.txt").write_text("Fences and signs.")
    (corpus / "syn_mention.txt").write_text("The vertiport parking lot shall be paved.")
    juris = {"Alpha": dict(documents=["syn_alpha"], coverage_verified=True),
             "Beta": dict(documents=["syn_beta"], coverage_verified=True),
             "Gamma": dict(documents=["syn_gamma"], coverage_verified=True),
             "Delta": dict(documents=["syn_gamma"], coverage_verified=False),   # same text, unattested coverage
             "Eps": dict(documents=["syn_gamma", "syn_missing"], coverage_verified=True),  # listed doc absent
             "Zeta": dict(documents=["syn_mention"], coverage_verified=True),
             "Empty": []}
    (tmp / "j.json").write_text(json.dumps(juris))
    names = {"ALP": "Alpha", "BET": "Beta", "GAM": "Gamma", "DEL": "Delta", "EPS": "Eps", "ZET": "Zeta", "EMP": "Empty"}
    T = "Exact-term lookup"
    rows = [("ALP-01", T, "Found", "syn_alpha:2"), ("ALP-02", T, "Found", "syn_alpha:2"),
            ("ALP-04", "Contextual", "Found", "syn_alpha:3"), ("BET-01", T, "Ambiguous", ""),
            ("GAM-01", T, "Not found in reviewed scope", ""),
            ("DEL-01", T, "Needs review", ""),          # no hit + coverage unverified -> never "Not found"
            ("EPS-01", T, "Needs review", ""),          # listed document missing -> unverified
            ("ZET-01", T, "Ambiguous", ""),             # term mentioned, no definition cue
            ("EMP-01", T, "Needs review", "")]
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Annotation 20"
    ws.append(["ID", "Jurisdiction", "Question", "Difficulty tier", "Gold label", "Section/page", "Review status"])
    for i, tier, g, pg in rows:
        ws.append([i, names[i[:3]], "q", tier, None, None, "Pending"])
    wb.save(tmp / "blank.xlsx")
    ns = argparse.Namespace
    cmd_ingest(ns(corpus=str(corpus), out=str(tmp / "p.jsonl")))
    cmd_run(ns(passages=str(tmp / "p.jsonl"), juris=str(tmp / "j.json"), annotations=str(tmp / "blank.xlsx"),
               out=str(tmp / "run.json"), k=5))
    run = json.loads((tmp / "run.json").read_text())
    got = {r["id"]: r["label"] for r in run["results"]}
    want = {r[0]: r[2] for r in rows}
    assert got == want, f"labels differ: {got} vs {want}"
    types = {r["id"]: [h["evidence_type"] for h in r["hits"]] for r in run["results"]}
    assert types["ALP-01"][0] == "definition" and types["ZET-01"] == ["mention only (no definition cue)"], types
    assert "corpus_manifest" in run["inputs"] and run["inputs"]["question_set_hash"]
    print("blank gold sheet ->", end=" "); cmd_eval(ns(run=str(tmp / "run.json"), annotations=str(tmp / "blank.xlsx")))
    wbk = openpyxl.load_workbook(tmp / "blank.xlsx"); ws2 = wbk["Annotation 20"]   # synthetic gold: maths only
    for r, (i, tier, g, pg) in zip(range(2, 2 + len(rows)), rows):
        ws2.cell(r, 5).value, ws2.cell(r, 6).value, ws2.cell(r, 7).value = g, pg, "Reviewed"
    wbk.save(tmp / "gold.xlsx")
    cmd_eval(ns(run=str(tmp / "run.json"), annotations=str(tmp / "gold.xlsx")))
    assert json.loads((tmp / "run.eval.json").read_text())["ALL"]["unsupported_found_rate"] == 0.0
    # predicted Found where gold says Not found must count as unsupported even with no gold pages
    ws2.cell(3, 5).value, ws2.cell(3, 6).value = "Not found in reviewed scope", ""
    wbk.save(tmp / "gold2.xlsx")
    cmd_eval(ns(run=str(tmp / "run.json"), annotations=str(tmp / "gold2.xlsx")))
    assert json.loads((tmp / "run.eval.json").read_text())["ALL"]["unsupported_found_rate"] > 0
    shutil.rmtree(tmp)
    print("SELFTEST OK (synthetic text, plumbing only; these are NOT results)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("ingest"); s.add_argument("corpus"); s.add_argument("out"); s.set_defaults(f=cmd_ingest)
    s = sub.add_parser("run"); s.add_argument("passages"); s.add_argument("juris"); s.add_argument("annotations")
    s.add_argument("out"); s.add_argument("--k", type=int, default=5); s.set_defaults(f=cmd_run)
    s = sub.add_parser("eval"); s.add_argument("run"); s.add_argument("annotations"); s.set_defaults(f=cmd_eval)
    s = sub.add_parser("selftest"); s.set_defaults(f=cmd_selftest)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()

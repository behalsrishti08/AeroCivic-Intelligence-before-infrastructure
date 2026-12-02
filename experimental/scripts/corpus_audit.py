"""Offline corpus audit for the unified (lab) deployment. No network, no model. Prints JSON and exits 1 on any hard mismatch.
Checks: the lab State is exactly the frozen public corpus plus the five ingested documents; every ingested manifest matches its pages.jsonl (page count, text_sha256); raw_sha256 matches the original file when it is present locally;
the frozen baseline files still match FROZEN_HASHES.txt; and (optionally) that stored page text matches the ORIGINAL PDF page extracted with pdftotext (whitespace-normalised)."""
import hashlib, json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
sha = lambda b: hashlib.sha256(b).hexdigest(); norm = lambda s: re.sub(r"\s+", " ", s).strip()
def main():
    import lab_server as L, server as PROD
    bad, rep = [], {}
    lab = L.Lab(); pub = PROD.State(ROOT, ROOT / "aerocivic/data/bundle.json")
    rep["lab_pages"], rep["public_pages"] = len(lab.state.page), len(pub.page)
    if not set(pub.page) <= set(lab.state.page) or any(lab.state.page[k] != v for k, v in pub.page.items()): bad.append("public pages are not an unchanged subset of the lab pages")
    docs = {}
    for d in sorted((ROOT / "experimental/corpus").iterdir()):
        if not (d / "manifest.json").exists(): continue
        m = json.loads((d / "manifest.json").read_text()); lines = [json.loads(x) for x in (d / "pages.jsonl").read_text().splitlines() if x.strip()]
        pages = [x["text"] for x in sorted(lines, key=lambda x: x["page"])]; ok_n = len(pages) == int(m["pages"]); ok_h = sha("\f".join(pages).encode()) == m["text_sha256"]
        in_state = sum(1 for k in lab.state.page if k[0] == m["doc_id"]); raw = None
        for f in list((ROOT / "experimental/_incoming").glob("*")) + list((ROOT / "captured").rglob("*.pdf")):
            if f.is_file() and sha(f.read_bytes()) == m["raw_sha256"]: raw = str(f.relative_to(ROOT)); break
        docs[m["doc_id"]] = dict(pages=len(pages), manifest_pages=int(m["pages"]), pages_in_lab_state=in_state, pages_jsonl_sha256=sha((d / "pages.jsonl").read_bytes()), text_sha256_matches=ok_h, raw_sha256=m["raw_sha256"], raw_file_found_locally=raw, version=m.get("version"), url=m.get("url") or None, scope=m.get("scope"), jurisdiction=m.get("jurisdiction"), reuse_status=m.get("reuse"))
        if not (ok_n and ok_h and in_state == len(pages)): bad.append(f"{m['doc_id']}: count/hash mismatch")
    rep["ingested_documents"] = docs; rep["ingested_total"] = sum(x["pages"] for x in docs.values()); rep["expected_total"] = rep["public_pages"] + rep["ingested_total"]
    if rep["expected_total"] != rep["lab_pages"]: bad.append("lab page total != public + ingested")
    fz = {}
    for line in (ROOT / "FROZEN_HASHES.txt").read_text().splitlines():
        if line.strip(): h, f = line.split(None, 1); fz[f.strip()] = sha((ROOT / f.strip()).read_bytes()) == h
    rep["frozen_hashes"] = fz; rep["frozen_ok"] = f"{sum(fz.values())}/{len(fz)}"
    if not all(fz.values()): bad.append("frozen baseline hash mismatch")
    for arg in sys.argv[1:]:
        if arg.startswith("--page="):
            doc, page, pdf = arg[7:].split(",", 2); t = subprocess.run(["pdftotext", "-f", page, "-l", page, "-layout", str(ROOT / pdf), "-"], capture_output=True, text=True).stdout; stored = norm(lab.state.page[(doc, int(page))]); orig = norm(t)
            rep.setdefault("original_pdf_checks", []).append(dict(doc=doc, page=int(page), pdf=pdf, pdf_sha256=sha((ROOT / pdf).read_bytes()), stored_equals_original_text=(stored == orig), stored_chars=len(stored), original_chars=len(orig), original_excerpt=orig[:700]))
    rep["problems"] = bad; print(json.dumps(rep, indent=1)); return 1 if bad else 0
if __name__ == "__main__": sys.exit(main())

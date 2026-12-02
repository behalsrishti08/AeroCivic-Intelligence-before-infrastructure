#!/usr/bin/env python3
"""Capture source documents into a versioned, hashed corpus directory.

Usage:
  python3 capture_sources.py SOURCES.json CORPUS_DIR

SOURCES.json (list; doc_id becomes the file stem used everywhere else):
  [{"doc_id": "pbc_article4", "jurisdiction": "Palm Beach", "url": "https://pbc.gov/uldc/pdf/Article4.pdf",
    "source_id": "PB1", "stated_version": "Supplement 32, printed 10/25"}]

For each source it downloads the file, writes CORPUS_DIR/<doc_id>.<ext>, records SHA-256,
byte size and UTC retrieval time in CORPUS_DIR/manifest.json, and writes
CORPUS_DIR/juris.json with coverage_verified = false for every jurisdiction.
Only a person may set coverage_verified to true, after checking the captured files.

Limits: handles direct PDF/text URLs only. Script-rendered viewers (e.g. Municode) and .docx
files are NOT ingestible by system_a_keyword.py; export those to PDF or text by hand and
list them with a local path in "url" using file:///absolute/path.
"""
import datetime, hashlib, json, sys, urllib.request
from pathlib import Path


def main(src, out):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    manifest, juris = [], {}
    for s in json.loads(Path(src).read_text()):
        ext = Path(s["url"].split("?")[0]).suffix.lower() or ".pdf"
        if ext not in (".pdf", ".txt"):
            print(f"SKIP {s['doc_id']}: {ext} is not ingestible; convert to PDF/text first")
            continue
        req = urllib.request.Request(s["url"], headers={"User-Agent": "aam-pilot-capture/0.1"})
        data = urllib.request.urlopen(req, timeout=120).read()
        if ext == ".pdf" and not data.startswith(b"%PDF"):
            print(f"FAIL {s['doc_id']}: response is not a PDF (login page or viewer?)"); continue
        (out / f"{s['doc_id']}{ext}").write_bytes(data)
        manifest.append(dict(s, file=f"{s['doc_id']}{ext}", bytes=len(data),
                             sha256=hashlib.sha256(data).hexdigest(),
                             retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")))
        j = juris.setdefault(s["jurisdiction"], dict(documents=[], required_documents=[], coverage_verified=False))
        j["documents"].append(s["doc_id"])
        print(f"OK   {s['doc_id']}  {len(data):,} bytes  sha256 {manifest[-1]['sha256'][:12]}")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))
    (out / "juris.json").write_text(json.dumps(juris, indent=1))
    print(f"manifest and juris.json (coverage_verified=false) written to {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])

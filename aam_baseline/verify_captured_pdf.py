#!/usr/bin/env python3
"""Verify (and optionally restore) the ORIGINAL captured Palm Beach Article 4 PDF. Offline; never downloads anything, never substitutes a live PDF.
  python3 verify_captured_pdf.py PATH                 -> hash PATH and compare with the SHA-256 recorded in the experiment artifacts
  python3 verify_captured_pdf.py PATH --restore       -> if (and only if) the hash matches, copy it to captured/pbc_article4/Article4.pdf (never overwrites)
  python3 verify_captured_pdf.py --search DIR [DIR..] -> hash every Article4*.pdf / *.pdf under the directories and report which one (if any) matches
The recorded hash is read from results/run_B.json (corpus_manifest) and cross-checked against docs/MANUAL_CAPTURE.md; a disagreement stops the script.
Exit status: 0 = match (and restored if requested), 1 = no match / disagreement, 2 = usage or I/O problem."""
import argparse, hashlib, json, re, shutil, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "captured" / "pbc_article4" / "Article4.pdf"
RECORDED_PAGES = 207

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def recorded_hash():
    found = {}
    for rel in ("results/run_B.json", "results/run_B2_bge.json"):
        try:
            txt = (ROOT / rel).read_text()
        except OSError:
            continue
        m = re.findall(r'"sha256"\s*:\s*"([0-9a-f]{64})"', txt)
        found[rel] = sorted(set(m))
    doc = (ROOT / "docs" / "MANUAL_CAPTURE.md").read_text() if (ROOT / "docs" / "MANUAL_CAPTURE.md").exists() else ""
    md = sorted(set(re.findall(r"\b[0-9a-f]{64}\b", doc)))
    return found, md

def pages(p):
    try:
        from pypdf import PdfReader
        return len(PdfReader(str(p)).pages)
    except Exception:
        return None

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", nargs="?"); ap.add_argument("--restore", action="store_true"); ap.add_argument("--search", nargs="+")
    ap.add_argument("--expected", help="override the recorded SHA-256 (only for a deliberate check)")
    a = ap.parse_args()
    exp = a.expected
    if not exp:
        found, md = recorded_hash()
        cands = {h for v in found.values() for h in v} & set(md) if md else {h for v in found.values() for h in v}
        if len(cands) != 1:
            print(f"cannot establish ONE recorded hash (run files: {found}; MANUAL_CAPTURE.md: {md}). Stop; do not guess.", file=sys.stderr); sys.exit(1)
        exp = next(iter(cands))
    print(f"recorded SHA-256 of the captured Article 4 PDF: {exp}")
    paths = []
    if a.search:
        for d in a.search:
            paths += [p for p in Path(d).expanduser().rglob("*.pdf") if p.is_file()]
    elif a.path:
        paths = [Path(a.path).expanduser()]
    else:
        ap.error("give PATH or --search DIR")
    match = []
    for p in paths:
        try:
            h = sha(p)
        except OSError as e:
            print(f"  cannot read {p}: {e}", file=sys.stderr); continue
        if h == exp: match.append(p); print(f"  MATCH    {p}  ({pages(p)} pages; recorded {RECORDED_PAGES})")
        elif a.path: print(f"  DIFFERENT {p}: {h}  -> this is NOT the captured PDF (a newer live supplement would look like this). Do not use it.")
    if not match:
        print("no file matches the recorded hash; nothing restored."); sys.exit(1)
    if a.restore:
        if DEST.exists():
            print(f"{DEST} already exists ({'identical' if sha(DEST) == exp else 'DIFFERENT - not touched'}); nothing copied."); sys.exit(0 if sha(DEST) == exp else 1)
        DEST.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(match[0], DEST)
        assert sha(DEST) == exp; print(f"restored -> {DEST} (hash verified)")
    sys.exit(0)

if __name__ == "__main__":
    main()

"""Fetch and ingest official sources into experimental/corpus (RUN BY YOU; needs network; Claude's workspace has none).
  python3 experimental/scripts/fetch_official.py --list                       # show the register: id, URL, reuse note, ingested?
  python3 experimental/scripts/fetch_official.py --only faa-eb105a            # fetch one registered source
  python3 experimental/scripts/fetch_official.py --local ~/Downloads/lakeland_ldc.pdf --source-id lakeland-ldc --doc-id lakeland_ldc --scope local --jurisdiction Lakeland --version "as printed on the file"
Safety: https only, hosts limited to those in the register, redirects to other hosts refused, 40 MB cap, no cookies, descriptive User-Agent. Read each source's reuse note first.
Files are stored as private working copies (experimental/corpus/ is git-ignored); nothing is republished. Scanned PDFs without text are rejected (no OCR)."""
import argparse, json, sys, urllib.request, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
from lab import stakeholders as SH, corpus_ingest as CI
CAP = 40 * 1024 * 1024
ALLOWED = {urllib.parse.urlparse(s["url"]).hostname for s in SH.SOURCES}
class _NoCross(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, newurl):
        if urllib.parse.urlparse(newurl).hostname not in ALLOWED or not newurl.startswith("https://"): raise RuntimeError(f"redirect to a host that is not in the register refused: {newurl}")
        return super().redirect_request(req, fp, code, msg, hdrs, newurl)
def fetch(url):
    if not url.startswith("https://") or urllib.parse.urlparse(url).hostname not in ALLOWED: raise RuntimeError("host not in the register")
    op = urllib.request.build_opener(_NoCross); req = urllib.request.Request(url, headers={"User-Agent": "AeroCivic-lab/0.1 (hackathon research; contact: project owner)"})
    with op.open(req, timeout=60) as r:
        data = r.read(CAP + 1); ct = (r.headers.get("Content-Type") or "").lower()
    if len(data) > CAP: raise RuntimeError("larger than the 40 MB cap")
    return data, ("pdf" if "pdf" in ct or data[:4] == b"%PDF" else "html")
def scope_of(s): return "federal" if s["authority"].lower().startswith(("federal", "faa", "u.s")) or s["applies_to"] == "United States" else ("local" if s["applies_to"] not in ("Florida", "United States") else "state")
def reviewed_ids():
    f = Path(__file__).resolve().parents[1] / "data/official/REUSE_REVIEWED.json"
    try: v = json.loads(f.read_text()); return set(v) if isinstance(v, list) else set()
    except Exception: return set()
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--list", action="store_true"); ap.add_argument("--only"); ap.add_argument("--local"); ap.add_argument("--source-id"); ap.add_argument("--doc-id"); ap.add_argument("--scope", choices=["federal", "state", "local"]); ap.add_argument("--jurisdiction"); ap.add_argument("--version", default="as retrieved; confirm"); a = ap.parse_args(argv)
    if a.list:
        for s in SH.SOURCES: print(f"{s['id']:22} {'INGESTED' if s['id'] in SH.INGESTED else 'identified':10} {s['url']}\n    reuse: {s['reuse']}")
        return 0
    if a.local:
        if not (a.source_id and a.doc_id and a.scope): sys.exit("--local needs --source-id, --doc-id and --scope")
        data = Path(a.local).expanduser().read_bytes(); kind = "pdf" if data[:4] == b"%PDF" else "html"; s = SH.SRC.get(a.source_id)
        m = CI.ingest_bytes(a.doc_id, a.source_id, data, kind, dict(scope=a.scope, jurisdiction=a.jurisdiction, url=(s or {}).get("url", ""), version=a.version, reuse=(s or {}).get("reuse", "user-supplied file; confirm terms"), retrieved_from="local file supplied by the project owner"))
        print(json.dumps(m, indent=1)); return 0
    ids = [a.only] if a.only else [s["id"] for s in SH.SOURCES]
    for i in ids:
        s = SH.SRC.get(i)
        if not s: sys.exit(f"unknown source id {i}")
        if str(s["reuse"]).lower().startswith("not verified") and i not in reviewed_ids():
            print(f"SKIPPED {i}: reuse terms not reviewed. Read the publisher's terms, then add the id to experimental/data/official/REUSE_REVIEWED.json (a JSON list you write; this script never writes it)."); continue
        try: data, kind = fetch(s["url"]); m = CI.ingest_bytes(i.replace("-", "_"), i, data, kind, dict(scope=scope_of(s), jurisdiction=None if scope_of(s) != "local" else s["applies_to"], url=s["url"], version=s["version"] or "as retrieved; confirm", reuse=s["reuse"], retrieved_from="official URL in the register"))
        except Exception as e: print(f"FAILED {i}: {e}"); continue
        print(f"ingested {i}: {m['pages']} {m['page_basis']}s, sha256 {m['raw_sha256'][:12]}")
    return 0
if __name__ == "__main__": sys.exit(main())

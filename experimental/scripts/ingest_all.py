"""One command for all evidence acquisition (RUN BY YOU; needs network for auto items).
  python3 experimental/scripts/ingest_all.py            # DRY RUN: shows what would be fetched, ingested, skipped, missing
  python3 experimental/scripts/ingest_all.py --go       # does it
  options: --refresh (re-ingest already ingested), --only ID
Rules: reads data/official/MANIFEST.json. Auto items are fetched only if the id is in data/official/REUSE_REVIEWED.json (you write that file; this script never does).
Manual items: save the file as its expected filename in experimental/inbox/ ; it is ingested if present (you supplied it, so no reuse gate).
Safety: https only, hosts limited to manifest URLs, redirects to other hosts refused, 40 MB cap. Output: results/ingest_report.json (+ a retrieval self-check per document)."""
import argparse, hashlib, json, sys, time, urllib.request, urllib.parse
from pathlib import Path
EXP = Path(__file__).resolve().parents[1]; ROOT = EXP.parent
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", EXP): sys.path.insert(0, str(p))
from lab import corpus_ingest as CI
CAP = 40 * 1024 * 1024
def load_manifest(path=None): return json.loads((path or EXP / "data/official/MANIFEST.json").read_text())["documents"]
def reviewed(path=None):
    try: v = json.loads((path or EXP / "data/official/REUSE_REVIEWED.json").read_text()); return set(v) if isinstance(v, list) else set()
    except Exception: return set()
def make_fetcher(allowed):
    class NoCross(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, hdrs, newurl):
            if urllib.parse.urlparse(newurl).hostname not in allowed or not newurl.startswith("https://"): raise RuntimeError(f"redirect refused: {newurl}")
            return super().redirect_request(req, fp, code, msg, hdrs, newurl)
    def fetch(url):
        if not url.startswith("https://") or urllib.parse.urlparse(url).hostname not in allowed: raise RuntimeError("host not in manifest")
        req = urllib.request.Request(url, headers={"User-Agent": "AeroCivic-lab/0.1 (hackathon research; contact: project owner)"})
        with urllib.request.build_opener(NoCross).open(req, timeout=60) as r: data = r.read(CAP + 1); ct = (r.headers.get("Content-Type") or "").lower()
        if len(data) > CAP: raise RuntimeError("larger than the 40 MB cap")
        return data, ("pdf" if "pdf" in ct or data[:4] == b"%PDF" else ("docx" if data[:4] == b"PK\x03\x04" and url.lower().endswith(".docx") else "html"))
    return fetch
def meta_for(d, how): return dict(scope=d["scope"], jurisdiction=d["jurisdiction"] if d["scope"] == "local" else None, url=d["url"], version=d["version"], reuse=d["reuse_status"], retrieved_from=how)
def sha_of(f): return hashlib.sha256(Path(f).read_bytes()).hexdigest()
def find_local(d, dirs):
    """A local file wins over a download (no duplicate downloads), for automatic sources too. Match by expected filename, else by expected_sha256 among the folder's files."""
    for dr in dirs:
        f = Path(dr) / d["expected_filename"]
        if f.exists(): return f, ("sha256_mismatch" if d.get("expected_sha256") and sha_of(f) != d["expected_sha256"] else "ok")
    if d.get("expected_sha256"):
        for dr in dirs:
            for f in Path(dr).glob("*") if Path(dr).exists() else []:
                if f.is_file() and f.stat().st_size > 1000 and sha_of(f) == d["expected_sha256"]: return f, "ok"
    return None, None
def plan(docs, corpus, inbox, ok, only=None, refresh=False, dirs=None):
    out = []; dirs = list(dirs or []) or [inbox]
    for d in docs:
        if only and d["id"] != only: continue
        have = (Path(corpus) / d["doc_id"] / "manifest.json").exists(); f, chk = find_local(d, dirs)
        if d.get("preingested_frozen") or (have and not refresh): act = "already_ingested"
        elif f and chk == "sha256_mismatch": act = "local_file_sha256_mismatch"
        elif f: act = "ingest_local"; d["_file"] = str(f)
        elif d["acquire"] == "auto" and d["url"]: act = "fetch" if d["id"] in ok else "blocked_reuse_not_reviewed"
        else: act = "missing_manual_file"
        out.append(dict(id=d["id"], action=act, expected_filename=d["expected_filename"], url=d["url"], where=d.get("manual_page") or d["url"]))
    return out
def run(docs, go, corpus=None, inbox=None, ok=None, only=None, refresh=False, fetcher=None, dirs=None):
    corpus = corpus or CI.CORPUS; inbox = inbox or EXP / "inbox"; ok = reviewed() if ok is None else ok
    P = plan(docs, corpus, inbox, ok, only, refresh, dirs); by = {d["id"]: d for d in docs}
    fetcher = fetcher or make_fetcher({urllib.parse.urlparse(d["url"]).hostname for d in docs if d["url"]})
    for it in P:
        d = by[it["id"]]; it["result"] = None
        if it["action"] not in ("fetch", "ingest_local") or not go: continue
        try:
            if it["action"] == "fetch": data, kind = fetcher(d["url"]); how = "official URL in the manifest"
            else:
                fp = Path(d["_file"]); data = fp.read_bytes(); n = fp.name.lower(); kind = "pdf" if data[:4] == b"%PDF" else ("docx" if n.endswith(".docx") else ("html" if n.endswith((".html", ".htm")) else "pdf")); how = "local file supplied by the project owner (sha256 " + hashlib.sha256(data).hexdigest()[:12] + ")"
            m = CI.ingest_bytes(d["doc_id"], d["source_id"], data, kind, meta_for(d, how), corpus=corpus)
            it["result"] = dict(pages=m["pages"], basis=m["page_basis"], sha256=m["raw_sha256"][:12], printed_labels=sum(1 for l in (Path(corpus) / d["doc_id"] / "pages.jsonl").read_text().splitlines() if json.loads(l).get("printed_page")))
        except Exception as e: it["result"] = dict(error=str(e)[:200])
    rep = dict(at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), dry_run=not go, items=P, counts={a: sum(1 for i in P if i["action"] == a) for a in {i["action"] for i in P}})
    return rep
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--go", action="store_true"); ap.add_argument("--refresh", action="store_true"); ap.add_argument("--only"); ap.add_argument("--from", dest="dirs", action="append", help="extra folder(s) with already-downloaded files; default: experimental/inbox and experimental/_incoming"); a = ap.parse_args(argv)
    rep = run(load_manifest(), a.go, only=a.only, refresh=a.refresh, dirs=[EXP / "inbox", EXP / "_incoming"] + [Path(x).expanduser() for x in (a.dirs or [])])
    if a.go: (EXP / "results").mkdir(exist_ok=True); (EXP / "results/ingest_report.json").write_text(json.dumps(rep, indent=1))
    for i in rep["items"]: print(f"{i['action']:28} {i['id']:28} {i['result'] or ''}" + (f"   -> save as inbox/{i['expected_filename']} from {i['where']}" if i["action"] == "missing_manual_file" else ""))
    print("DRY RUN: nothing done. Add --go." if not a.go else "report: experimental/results/ingest_report.json")
    return 0
if __name__ == "__main__": sys.exit(main())

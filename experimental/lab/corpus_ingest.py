"""Lab corpus ingestion: turns an official source (HTML or PDF, fetched by the user or supplied as a local file) into page-level text with provenance.
Writes ONLY under experimental/corpus/<doc_id>/ (never the frozen results/passages.jsonl) and merges into the running Lab state at start-up.
page_basis says what a 'page' is: "pdf_page" (printed page order) or "html_chunk" (a ~3000-character section of a web page; NOT a printed page).
Federal/state documents are registered under the pseudo-scope "__official__" so they never make a local jurisdiction look covered; local documents are registered under their jurisdiction.
Reuse: this stores a private working copy for retrieval and citation. It does not republish the text; redistribution depends on each source's reuse note."""
import hashlib, json, re, shutil, subprocess, time
from html.parser import HTMLParser
from pathlib import Path
CORPUS = Path(__file__).resolve().parents[1] / "corpus"
OFFICIAL = "__official__"
class _T(HTMLParser):
    SKIP = {"script", "style", "nav", "header", "footer", "noscript", "svg", "form"}; BLOCK = {"p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "table", "section", "article"}
    def __init__(self): super().__init__(); self.out, self.skip = [], 0
    def handle_starttag(self, t, a):
        if t in self.SKIP: self.skip += 1
        elif t in self.BLOCK: self.out.append("\n")
    def handle_endtag(self, t):
        if t in self.SKIP: self.skip = max(0, self.skip - 1)
        elif t in self.BLOCK: self.out.append("\n")
    def handle_data(self, d):
        if not self.skip: self.out.append(d)
def html_to_pages(html, chunk=3000):
    p = _T(); p.feed(html); text = re.sub(r"[ \t\r\f\v]+", " ", "".join(p.out)); paras = [x.strip() for x in re.split(r"\n\s*\n|\n", text) if x.strip()]
    pages, cur = [], ""
    for para in paras:
        if cur and len(cur) + len(para) > chunk: pages.append(cur); cur = ""
        cur += (" " if cur else "") + para
    if cur: pages.append(cur)
    return pages, "html_chunk"
def pdf_to_pages(path):
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, timeout=300)
        if r.returncode == 0: pages = r.stdout.decode("utf-8", "replace").split("\f"); return [p for p in pages if p.strip()] if False else pages[:-1] if pages and not pages[-1].strip() else pages, "pdf_page"
    try:
        import pypdf; return [(pg.extract_text() or "") for pg in pypdf.PdfReader(str(path)).pages], "pdf_page"
    except ImportError: raise RuntimeError("need pdftotext (poppler) or pypdf to read PDFs")

def docx_to_pages(data, chunk=3000):
    """Word file -> text chunks that break at 'Sec.' headings where possible. page_basis 'docx_chunk' (NOT a printed page); tables are flattened row by row with ' | '."""
    import io, docx
    d = docx.Document(io.BytesIO(data)); out = []
    from docx.table import Table; from docx.text.paragraph import Paragraph
    for el in d.element.body.iterchildren():
        if el.tag.endswith("}p"): t = Paragraph(el, d).text.strip(); out += [t] if t else []
        elif el.tag.endswith("}tbl"): out += [" | ".join(c.text.strip() for c in r.cells) for r in Table(el, d).rows]
    pages, cur = [], ""
    for para in out:
        if cur and (len(cur) + len(para) > chunk or (re.match(r"Sec\. \d", para) and len(cur) > 800)): pages.append(cur); cur = ""
        cur += ("\n" if cur else "") + para
    if cur: pages.append(cur)
    return pages, "docx_chunk"
_NUM = re.compile(r"^(?:page\s+)?(\d{1,3}|[ivxlc]{1,6})(?:\s+of\s+\d+)?$", re.I); _FOOT = re.compile(r"(?:Page|Pg\.?)\s+(\d{1,3})\s+of\s+\d+", re.I)
def page_info(pages):
    """HEURISTIC per-page metadata: printed page label (a lone number on the first/last 3 lines, or 'Page N of M'), up to 3 headings, has_table. Always labelled heuristic; the PDF page index is authoritative."""
    info = []
    for t in pages:
        lines = [l.strip() for l in t.splitlines() if l.strip()]; printed = None
        for l in (lines[-3:][::-1] + lines[:3]):
            m = _FOOT.search(l)
            if m: printed = m.group(1); break
            m = _NUM.match(l) or (re.search(r"\s{4,}(\d{1,3})$", l) and re.search(r"(\d{1,3})$", l)); 
            if m: printed = m.group(1); break
        heads = [l[:90] for l in lines[:40] if (re.match(r"^(\d+(\.\d+)*\.?|[A-Z]\.|Chapter \d+|Sec\. [\d-]+\.?|ARTICLE [IVX]+\.?)\s+[A-Za-z]", l) and len(l) < 90 and not l.endswith(",")) or (l.isupper() and 6 < len(l) < 70)][:3]
        tbl = sum(1 for l in lines if len(re.findall(r"\S\s{3,}\S", l)) >= 2) >= 4 or sum(1 for l in lines if " | " in l) >= 3
        info.append(dict(printed_page=printed, headings=heads, has_table=tbl, labels="heuristic"))
    return info
def write_doc(doc_id, source_id, pages, page_basis, meta, raw_sha256, corpus=CORPUS, info=None):
    if not re.fullmatch(r"[a-z0-9_]{3,40}", doc_id): raise ValueError("doc_id must be 3..40 lowercase letters, digits or underscore")
    if meta.get("scope") not in ("federal", "state", "local"): raise ValueError("scope must be federal, state or local")
    if meta["scope"] == "local" and not meta.get("jurisdiction"): raise ValueError("local documents need a jurisdiction")
    pages = [p for p in pages]
    if not any(p.strip() for p in pages): raise ValueError("no text extracted (scanned image? OCR is not done here)")
    d = Path(corpus) / doc_id; d.mkdir(parents=True, exist_ok=True)
    (d / "pages.jsonl").write_text("\n".join(json.dumps(dict(doc_id=doc_id, page=i + 1, text=t, **((info[i] if info and i < len(info) else {})))) for i, t in enumerate(pages)) + "\n", encoding="utf-8")
    man = dict(doc_id=doc_id, source_id=source_id, pages=len(pages), page_basis=page_basis, raw_sha256=raw_sha256, text_sha256=hashlib.sha256("\f".join(pages).encode()).hexdigest(), ingested_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **meta)
    (d / "manifest.json").write_text(json.dumps(man, indent=1)); return man
def ingest_bytes(doc_id, source_id, data, kind, meta, corpus=CORPUS, tmpdir=None):
    sha = hashlib.sha256(data).hexdigest()
    if kind == "html": pages, basis = html_to_pages(data.decode("utf-8", "replace"))
    elif kind == "pdf":
        import tempfile
        with tempfile.TemporaryDirectory() as td: f = Path(td) / "in.pdf"; f.write_bytes(data); pages, basis = pdf_to_pages(f)
    elif kind == "docx": pages, basis = docx_to_pages(data)
    elif kind == "text": pages, basis = [data.decode("utf-8", "replace")], "text"
    else: raise ValueError("kind must be html, pdf, docx or text")
    return write_doc(doc_id, source_id, pages, basis, meta, sha, corpus, info=page_info(pages) if kind in ("pdf", "docx") else None)
def load(state, corpus=CORPUS):
    """Merge ingested documents into a running State. Idempotent. Returns the manifests loaded."""
    from aerocivic.server import tokens
    out = []; corpus = Path(corpus)
    if not corpus.exists(): return out
    for m in sorted(corpus.glob("*/manifest.json")):
        man = json.loads(m.read_text()); did = man["doc_id"]
        if any(p["doc_id"] == did for p in state.passages[-5000:]) or (did, 1) in state.page: continue
        for l in (m.parent / "pages.jsonl").read_text(encoding="utf-8").splitlines():
            if not l.strip(): continue
            p = json.loads(l); state.passages.append(p); key = (did, int(p["page"])); state.page[key] = p["text"]; tf = {}
            for w in tokens(p["text"]): tf[w] = tf.get(w, 0) + 1
            state.doc_tf[key] = (tf, sum(tf.values()))
        scope = OFFICIAL if man["scope"] in ("federal", "state") else man["jurisdiction"]
        j = state.juris.setdefault(scope, dict(documents=[], required_documents=[], coverage_verified=False, document_meta={}, superseded_documents=[]))
        j["documents"].append(did); j["document_meta"][did] = dict(stated_version=man.get("version", "not stated"), retrieved=man["ingested_at"], source_url=man.get("url", ""), scope=man["scope"], page_basis=man["page_basis"], source_id=man["source_id"])
        out.append(man)
    return out
def retrieval_check(state, doc_id, n=5):
    """Deterministic self-check: for n evenly spaced pages, search with a distinctive 8-word phrase from the page and require that page in the top 5 of its own scope."""
    man = next((m for m in loaded_manifests(state) if m["doc_id"] == doc_id), None); res = []
    pages = sorted(k[1] for k in state.page if k[0] == doc_id); scope = next(j for j, v in state.juris.items() if doc_id in (v.get("documents") or []))
    picks = [pages[int(i * (len(pages) - 1) / max(n - 1, 1))] for i in range(min(n, len(pages)))]
    for pg in dict.fromkeys(picks):
        words = [w for w in re.findall(r"[A-Za-z]{5,}", state.page[(doc_id, pg)])]; q = " ".join(words[len(words) // 3: len(words) // 3 + 8])
        if not q: continue
        hits = state.search(q, scope, k=5)["results"]; res.append(dict(page=pg, query=q, found=any(h["doc_id"] == doc_id and h["page"] == pg for h in hits)))
    return dict(doc_id=doc_id, checked=len(res), passed=sum(r["found"] for r in res), details=res)
def loaded_manifests(state): return getattr(state, "_manifests", [])

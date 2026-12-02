"""Document rights registry and egress filter. Rights are recorded in lab/rights.json (see docs/DOCUMENT_RIGHTS_MATRIX.md). Policy: unless redistribution is confirmed, nothing leaves the HTTP layer
longer than a short excerpt of a corpus page, and /api/lab/page returns a window centred on the cited passage plus the official source link. Private processing (search, validation, prompts) uses full text."""
import json, re
from pathlib import Path
RIGHTS = json.loads((Path(__file__).with_name("rights.json")).read_text())
DEFAULT_CAP = int(RIGHTS["policy"]["default_public_excerpt_chars"]); K = 8; MARK = " … [text limited by publisher-rights policy; open the official source]"
def cap(doc_id): return int((RIGHTS["documents"].get(doc_id) or {}).get("permitted_public_excerpt_chars", DEFAULT_CAP))
def info(doc_id): return RIGHTS["documents"].get(doc_id)
def _norm(s): return " ".join(str(s).split())
def window(text, q=None, n=None, doc_id=None):
    """A <= n character window of normalised page text, centred on q (a quotation) when found, else the start."""
    t = _norm(text); n = n or cap(doc_id)
    if len(t) <= n: return t, False
    i = t.lower().find(_norm(q).lower()) if q else -1
    s = 0 if i < 0 else max(0, min(i - (n - len(_norm(q))) // 2, len(t) - n))
    return t[s:s + n], True
class Egress:
    """Walks any JSON-able object and clips every string that reproduces more than the document's cap of corpus text (8-word shingles). Deterministic; never raises."""
    def __init__(self, pages):
        self.sh = {}
        for (doc, pg), text in pages.items():
            w = [x.lower() for x in re.findall(r"\w+", str(text))]
            for i in range(len(w) - K + 1): self.sh.setdefault(hash(tuple(w[i:i + K])), doc)
        self.clipped = 0
    def clip_str(self, s):
        if len(s) < 120: return s
        ms = list(re.finditer(r"\w+", s)); w = [m.group().lower() for m in ms]
        if len(w) < K: return s
        cov = [False] * len(w); docs = [None] * len(w)
        for i in range(len(w) - K + 1):
            d = self.sh.get(hash(tuple(w[i:i + K])))
            if d:
                for j in range(i, i + K): cov[j] = True; docs[j] = docs[j] or d
        out, pos, i = [], 0, 0
        while i < len(w):
            if not cov[i]: i += 1; continue
            j = i
            while j < len(w) and cov[j]: j += 1
            a, b = ms[i].start(), ms[j - 1].end(); c = cap(docs[i])
            if b - a > c + 40: out.append(s[pos:a + c]); out.append(MARK); pos = b; self.clipped += 1
            i = j
        out.append(s[pos:]); return "".join(out)
    def clip(self, o):
        if isinstance(o, str): return self.clip_str(o)
        if isinstance(o, dict): return {k: self.clip(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)): return [self.clip(v) for v in o]
        return o

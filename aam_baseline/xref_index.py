#!/usr/bin/env python3
"""Deterministic cross-reference index (version X-v1). Stdlib only. Regex extraction over the captured page text.

Each record: doc_id, page, kind, exact (the text as written, whitespace collapsed), start/end (offsets in the ORIGINAL page text), target
(normalized), availability and availability_detail. It is NOT a complete list: references split by table layout, written in unusual words, or
missed by the patterns are absent, and references inside tables are unreliable. `completeness` is always "not claimed".

availability values:
  captured_document      target names an article that a captured document covers (the specific subsection is not verified)
  captured_heading_found a heading line for the target was found in captured text (pages listed)
  not_captured           target names an article/section/table with no captured document or heading
  external_not_captured  statute or regulation (F.S., CFR) outside the corpus
"""
import re
from collections import Counter

XREF_VERSION = "X-v1"
PATTERNS = [
    ("article", re.compile(r"\b(?:Article|Art\.)\s*(\d{1,2})(?:\.([A-Z]))?(?!\d)")),
    ("table", re.compile(r"\bTable\s+(\d{1,2}(?:\.[A-Z0-9]{1,3}){1,4})")),
    ("section", re.compile(r"\b(?:Section|Sec\.)\s*(\d{1,2}(?:\.[A-Z0-9]{1,3})*)")),
    ("chapter", re.compile(r"\bChapter\s+([A-Z]|\d{1,3})\b")),
    ("statute", re.compile(r"\bF\.S\.\s*§*\s*(\d{1,3}\.\d{1,4}(?:\(\d+\))?)|§\s*(\d{1,3}\.\d{1,4}(?:\(\d+\))?)")),
    ("cfr", re.compile(r"\b(\d{1,2})\s*C\.?F\.?R\.?\s*(?:§|Part|Sec\.)?\s*(\d{1,4}(?:\.\d+)?)")),
]


def collapse(s):
    return re.sub(r"\s+", " ", s).strip()


def _doc_articles(pages):
    out = {}
    for p in pages:
        if p["page"] <= 3:
            for m in re.finditer(r"\bARTICLE\s+(\d{1,2})\b", p["text"]):
                out.setdefault(p["doc_id"], set()).add(m.group(1))
    return out


def _headings(pages):
    """Lines that START with 'Table x.y' or a section number are treated as headings of that target."""
    heads = {}
    for p in pages:
        for m in re.finditer(r"(?m)^\s*(?:Table\s+(\d{1,2}(?:\.[A-Z0-9]{1,3}){1,4})|(?:Section\s+)?(\d{1,2}(?:\.[A-Z0-9]{1,3}){1,3})\s{2,}[A-Z])", p["text"]):
            t = m.group(1) or m.group(2)
            heads.setdefault(t, []).append((p["doc_id"], p["page"]))
    return heads


def build_index(pages):
    """pages: list of dicts with doc_id, page, text. Returns the index dict."""
    arts, heads, refs = _doc_articles(pages), _headings(pages), []
    captured_articles = {a for s in arts.values() for a in s}
    for p in pages:
        for kind, pat in PATTERNS:
            for m in pat.finditer(p["text"]):
                exact = collapse(m.group(0))
                if kind == "chapter" and m.group(0).isupper():
                    continue
                if kind == "section" and m.start() > 0 and p["text"][max(0, m.start() - 1)].isalnum():
                    continue
                if kind in ("section", "chapter") and not p["text"][p["text"].rfind("\n", 0, m.start()) + 1:m.start()].strip():
                    continue                                   # a heading at the start of a line is not a reference to it
                g = [x for x in m.groups() if x]
                if kind == "article":
                    target = f"Article {m.group(1)}" + (f".{m.group(2)}" if m.group(2) else "")
                    if m.group(1) in captured_articles and not m.group(2):
                        av, det = "captured_document", f"document(s) covering Article {m.group(1)}: " + ", ".join(sorted(d for d, s in arts.items() if m.group(1) in s))
                    else:
                        av, det = "not_captured", ("Article " + m.group(1) + " is captured but the specific subsection is not verified" if m.group(1) in captured_articles
                                                  else f"no captured document covers Article {m.group(1)}")
                        if m.group(1) in captured_articles:
                            av = "captured_document"
                elif kind in ("table", "section"):
                    target = f"{kind.capitalize()} {g[0]}"
                    hp = heads.get(g[0])
                    av, det = (("captured_heading_found", "heading on page(s) " + ", ".join(sorted({str(pg) for _, pg in hp}, key=int))) if hp
                               else ("not_captured", "no heading with this number found in captured text"))
                elif kind == "chapter":
                    target = f"Chapter {g[0]}"; av, det = "not_captured", "chapter headings are not resolved to documents by this index"
                elif kind == "statute":
                    target = "F.S. § " + (m.group(1) or m.group(2)); av, det = "external_not_captured", "statute text is not part of the corpus"
                else:
                    target = f"{m.group(1)} CFR {m.group(2)}"; av, det = "external_not_captured", "federal regulation text is not part of the corpus"
                refs.append(dict(doc_id=p["doc_id"], page=p["page"], kind=kind, exact=exact, start=m.start(), end=m.end(), target=target,
                                 availability=av, availability_detail=det))
    return dict(version=XREF_VERSION, completeness="not claimed", pages_scanned=len(pages), refs=refs,
                summary=dict(total=len(refs), by_availability=dict(Counter(r["availability"] for r in refs)), by_kind=dict(Counter(r["kind"] for r in refs))),
                limitations=["regex extraction; may miss or mis-parse references, especially in tables and across line breaks",
                             "a reference counted as captured_document only means a document for that article exists; the cited subsection was not checked",
                             "completeness is not claimed"])


def refs_for(index, keys):
    """References located on the given (doc_id, page) pages: the question-relevant subset (pages retrieved or cited for a question)."""
    ks = set(map(tuple, keys))
    return [r for r in index["refs"] if (r["doc_id"], r["page"]) in ks]


def unresolved(refs):
    return [r for r in refs if r["availability"] in ("not_captured", "external_not_captured")]

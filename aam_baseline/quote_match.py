#!/usr/bin/env python3
"""Q-v1 quotation matcher (Sprint D8A). Stdlib only. Does NOT change C-v0.1 (system_c_llm.norm stays as it was).

Goal: accept a model quotation when it is the same text as the PDF page apart from PDF line-break artifacts, and return where it
sits in the ORIGINAL page text so the interface can highlight it. It is deliberately not fuzzy.

Rules (all deterministic):
  * Base normalization is the C-v0.1 one: lower-case, remove straight/curly quotes and backticks, '...'/ellipsis -> space,
    whitespace runs -> one space. Every normalized character keeps the index of the original character it came from.
  * Three views of the page are tried in order; the first view with a match wins and is reported as `mode`:
      plain        - base normalization only (identical to C-v0.1 behaviour; a C-v0.1 match is always a Q-v1 match
                     unless it fails a guard below).
      hyphen_keep  - a hyphen at a line end between two alphanumerics keeps the hyphen and drops only the line break and
                     indentation:  "2017-\\n     025" -> "2017-025", "1,000-\\n foot" -> "1,000-foot".
      hyphen_drop  - a hyphen at a line end between two LOWER-CASE letters is removed with the line break (soft hyphenation):
                     "condi-\\ntional" -> "conditional". Never applied next to digits, capitals or punctuation.
  * Hyphens inside a line, dashes, digits, commas, decimal points, section signs and brackets are never changed.
  * Match must start and end on a word boundary (no match from the middle of a word).
  * Guard: the numbers and the modal words (shall, may, must, should, not, no, within, more, less, than, at, least, most,
    minimum, maximum, only, except) in the quotation must equal, in order, those in the matched page span.
  * No truncation: the 40-word cap in `check_citation` rejects over-long quotations; it never shortens them.
"""
import re

QM_VERSION = "Q-v1"
MAX_QUOTE_WORDS = 40
_STRIP = set("‘’“”\"'`")
_MODAL = {"shall", "may", "must", "should", "not", "no", "within", "more", "less", "than", "at", "least", "most",
          "minimum", "maximum", "only", "except", "unless", "required", "permitted", "prohibited"}
_NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WORD = re.compile(r"[a-z]+")
_BREAK = re.compile(r"-([ \t]*\r?\n[ \t]*)")


def _deleted(text, mode):
    d = set()
    if mode == "plain":
        return d
    for m in _BREAK.finditer(text):
        a, b = m.start(), m.end()
        if a == 0 or b >= len(text):
            continue
        p, n = text[a - 1], text[b]
        if mode == "hyphen_keep" and p.isalnum() and n.isalnum():
            d.update(range(m.start(1), m.end(1)))
        elif mode == "hyphen_drop" and "a" <= p <= "z" and "a" <= n <= "z":
            d.update(range(a, b))
    return d


def normalize(text, mode="plain"):
    """Return (normalized_string, index_map) where index_map[i] is the original index of normalized char i."""
    dele = _deleted(text, mode)
    out, mp, prev_sp, i, n = [], [], True, 0, len(text)
    while i < n:
        ch = text[i]
        if i in dele or ch in _STRIP:
            i += 1; continue
        if text.startswith("...", i) or ch == "…" or ch.isspace():
            if not prev_sp:
                out.append(" "); mp.append(i); prev_sp = True
            i += 3 if text.startswith("...", i) else 1
            continue
        for c in ch.lower():
            out.append(c); mp.append(i)
        prev_sp = False
        i += 1
    if out and out[-1] == " ":
        out.pop(); mp.pop()
    return "".join(out), mp


def _tokens(s):
    s = s.lower()
    return _NUM.findall(s), [w for w in _WORD.findall(s) if w in _MODAL]


def _boundary_ok(norm, i, j):
    if i > 0 and norm[i].isalnum() and norm[i - 1].isalnum():
        return False
    if j < len(norm) and norm[j - 1].isalnum() and norm[j].isalnum():
        return False
    return True


def find_quote(quote, page_text):
    """-> dict(matched, mode, start, end, occurrences, reason). start/end index the ORIGINAL page_text (end exclusive)."""
    q, _ = normalize(str(quote), "plain")
    if not q:
        return dict(matched=False, mode=None, start=None, end=None, occurrences=0, reason="empty quotation")
    seen = None
    for mode in ("plain", "hyphen_keep", "hyphen_drop"):
        s, mp = normalize(page_text, mode)
        pos, hits, i = [], [], s.find(q)
        while i >= 0:
            pos.append(i); i = s.find(q, i + 1)
        if not pos:
            continue
        for i in pos:
            j = i + len(q)
            if not _boundary_ok(s, i, j):
                seen = seen or "match starts or ends inside a word"; continue
            a, b = mp[i], mp[j - 1] + 1
            if _tokens(q) != _tokens(normalize(page_text[a:b], mode)[0]):
                seen = seen or "numbers or modal words differ from the page span"; continue
            hits.append((a, b))
        if hits:
            return dict(matched=True, mode=mode, start=hits[0][0], end=hits[0][1], occurrences=len(hits), reason="")
    return dict(matched=False, mode=None, start=None, end=None, occurrences=0, reason=seen or "quotation not found on the cited page")


def check_citation(quote, page_text, max_words=MAX_QUOTE_WORDS):
    """Status for one citation under Q-v1 (never shortens the quotation)."""
    words = len(str(quote).split())
    if not normalize(str(quote))[0]:
        return dict(status="rejected", why="quote empty", words=words, match=None)
    if words > max_words:
        return dict(status="rejected", why=f"quote over {max_words} words", words=words, match=None)
    m = find_quote(quote, page_text)
    return dict(status="valid" if m["matched"] else "rejected", why=m["reason"], words=words, match=m)

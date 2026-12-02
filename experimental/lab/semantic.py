"""Heuristic semantic-risk flags for model-written points. OFFLINE, deterministic, conservative.
This is NOT entailment checking. It cannot establish that a point means what its source means. It raises review flags for specific, known failure shapes:
  modal_escalation, unit_mismatch, possible_wrong_entity, unsupported_recommendation, interpretation_not_in_quote.
A flagged point is kept but marked; the caller shows the flag. An unflagged point is NOT verified. docs/SEMANTIC_VALIDATION.md lists what is and is not caught."""
import re
STRONG = re.compile(r"\b(must|shall|required|requires?|requirement|mandatory|mandated|prohibited|prohibits?|forbidden|not allowed|illegal|banned)\b", re.I)
SOFT = re.compile(r"\b(may|should|recommended|encouraged|suggested|consider|typically|generally|can)\b", re.I)
REC = re.compile(r"\b(we recommend|recommend(?:ed|s)?|should (?:install|build|approve|proceed|choose|reduce|increase|use|add|select)|best option|advise[sd]?|ought to)\b", re.I)
INTERP = re.compile(r"\b(exempt(?:ed|ion)?|does not apply|do not apply|not apply|waiv(?:ed|er)|grandfathered|satisf(?:y|ies|ied)|meets?|exceeds?)\b", re.I)
UNIT_FAMILY = {"ft": "len_ft", "feet": "len_ft", "foot": "len_ft", "m": "len_m", "meter": "len_m", "meters": "len_m", "metre": "len_m", "metres": "len_m", "km": "len_km", "mi": "len_mi", "mile": "len_mi", "miles": "len_mi",
               "kw": "pow_kw", "mw": "pow_mw", "kwh": "en_kwh", "mwh": "en_mwh", "acre": "area_ac", "acres": "area_ac", "sq ft": "area_ft", "%": "pct", "percent": "pct",
               "min": "t_min", "minutes": "t_min", "minute": "t_min", "hours": "t_h", "hour": "t_h", "h": "t_h", "degrees": "deg", "deg": "deg", "dba": "dba", "db": "dba"}
UNIT_RE = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?)\s*(sq\.?\s?ft|feet|foot|ft|meters?|metres?|km|miles?|mi|kwh|mwh|kw|mw|acres?|percent|%|minutes?|min|hours?|h|degrees?|deg|dba|db|m)\b", re.I)
ENTITIES = ["heliport", "vertiport", "landing area", "landing pad", "pad", "charger", "property line", "residential", "runway", "taxiway", "building", "tower", "fato", "tlof", "parking", "fence", "setback", "stormwater"]
def _unit(u): u = re.sub(r"\.", "", u.lower()); u = "sq ft" if re.match(r"sq\s?ft", u) else u; return UNIT_FAMILY.get(u)
def _pairs(text):
    out = []
    for m in UNIT_RE.finditer(text or ""):
        try: v = float(m.group(1).replace(",", ""))
        except ValueError: continue
        f = _unit(m.group(2))
        if f: out.append((v, f, m.start()))
    return out
def _bare(text):
    return [float(m.group(0).replace(",", "")) for m in re.finditer(r"(?<![\w.])\d[\d,]*(?:\.\d+)?", text or "") if m.group(0).replace(",", "").replace(".", "").isdigit()]
def _window(text, pos, n=60):
    return (text or "")[max(0, pos - n):pos + n].lower()
def _ents(s): return {e for e in ENTITIES if e in s}
def _source_texts(p, findings):
    qs = [str(c.get("quote", "")) for c in p.get("cites", []) if c.get("kind") == "page"]
    ts = [str((findings or {}).get(c.get("tool"))) for c in p.get("cites", []) if c.get("kind") == "tool"]
    return qs, ts

NEG = re.compile(r"\b(not|no|never|neither|nor|cannot|can't|without|none|prohibit(?:s|ed)?|except|exempt)\b|n't\b", re.I)
NEG_DISCLAIMER = re.compile(r"(is|are|was|were|does|do|did|has|have)?\s*not\s+(a|an|the)?\s*(requirement|determination|finding|approval|certification|verified|checked|reviewed|established|confirmed|legal|engineering|site assessment|capacity|binding)|not\s+(been\s+)?(verified|checked|reviewed|established|confirmed|determined)|no (local|regulatory|captured) |nothing (here )?(says|states)", re.I)
COND = re.compile(r"\b(if|unless|where|when|provided that|provided|except|only if|subject to|in the event|exceed(?:s|ing)?|more than|at least|greater than|less than|within \d+)\b", re.I)
ACTORS = r"(?:the\s+)?(applicant|developer|owner|property owner|operator|permittee|airport sponsor|sponsor|city|county|FAA|FDOT|state|director|planning director|county commission|board|vertiport operator|heliport operator)"
OBLIG = re.compile(ACTORS + r"\b[^.;]{0,40}?\b(must|shall|is required to|are required to|needs? to|has to|have to|is responsible for)\b", re.I)
DETERM_LIKE = re.compile(r"\b(is|are)\s+(allowed|permitted|approved|compliant|acceptable|authorized|lawful|safe|cleared)\b|\b(complies|satisfies|qualifies)\b|\bno (approval|permit) (is )?(needed|required)\b", re.I)
SCOPE_WORDS = dict(federal=re.compile(r"\b(FAA|federal|NASA|AC 150|Advisory Circular)\b", re.I), state=re.compile(r"\b(FDOT|state of florida|florida statutes?|F\.S\.|state)\b", re.I),
                   local=re.compile(r"\b(county|city|municipal|local code|local government|ordinance|ULDC|Palm Beach|Lakeland|Polk)\b", re.I))
JUR_BY_DOC = {"pbc": ("palm beach",), "lakeland": ("lakeland", "polk")}
YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
STATUS = re.compile(r"\b(draft|final|proposed|superseded|withdrawn|rescinded|interim|effective)\b", re.I)
def doc_meta(lab):
    out = {}
    for m in getattr(lab, "corpus", []) or []: out[m["doc_id"]] = dict(scope=m.get("scope"), version=m.get("version"), jurisdiction=m.get("jurisdiction"))
    out.setdefault("pbc_article4", dict(scope="local", version=None, jurisdiction="Palm Beach"))
    return out
def _sentences(t): return [x for x in re.split(r"(?<=[.;!?])\s+", t or "") if x.strip()]
def _negation(text, qs):
    if not qs: return []
    t = NEG_DISCLAIMER.sub(" ", text); tn = bool(NEG.search(t)); qn = any(NEG.search(q) for q in qs)
    if tn and not qn: return [dict(flag="negation_mismatch", detail="the point is negative (" + NEG.search(t).group(0) + ") but the cited quotation is not; check for a reversed meaning")]
    if qn and not tn: return [dict(flag="negation_mismatch", detail="the cited quotation contains a negation or exception (" + [NEG.search(q) for q in qs if NEG.search(q)][0].group(0) + ") that the point does not carry")]
    return []
def _years(text, qs, p, meta):
    out = []; src = " ".join(qs); vers = " ".join(str((meta or {}).get(c.get("doc_id"), {}).get("version") or "") for c in p.get("cites", []) if c.get("kind") == "page")
    for y in sorted(set(YEAR.findall(text))):
        if y not in src and y not in vers: out.append(dict(flag="year_not_in_source", detail=f"{y} appears in the point but not in the cited quotation or the cited document's recorded version"))
    ts = {m.group(0).lower() for m in STATUS.finditer(text)}; qsd = {m.group(0).lower() for q in qs for m in STATUS.finditer(q)} | {m.group(0).lower() for m in STATUS.finditer(vers)}
    for w in sorted(ts - qsd):
        if w in ("draft", "final", "proposed", "superseded", "withdrawn", "interim"): out.append(dict(flag="edition_status_mismatch", detail=f"the point calls the document '{w}' but the quotation or recorded version does not"))
    return out
def _scope(text, p, meta):
    docs = [c.get("doc_id") for c in p.get("cites", []) if c.get("kind") == "page"]
    if not docs: return []
    scopes = {(meta or {}).get(d, {}).get("scope") for d in docs} - {None}; scopes = {"local" if s in ("local", "county", "city", "municipal") else s for s in scopes}; out = []
    said = {k for k, rx in SCOPE_WORDS.items() if rx.search(text)}
    if scopes and said and not (said & scopes): out.append(dict(flag="scope_mismatch", detail=f"the point attributes this to {sorted(said)} but the cited document(s) are {sorted(scopes)}"))
    low = text.lower()
    for d in docs:
        pre = next((k for k in JUR_BY_DOC if str(d).startswith(k)), None)
        for k, names in JUR_BY_DOC.items():
            if k != pre and pre and any(n in low for n in names) and not any(n in low for n in JUR_BY_DOC[pre]): out.append(dict(flag="jurisdiction_mismatch", detail=f"the point names {names[0]} but cites a {pre} document"))
    return out
def _condition(text, qs):
    if not qs: return []
    qc = [COND.search(q).group(0) for q in qs if COND.search(q)]
    if qc and not COND.search(text): return [dict(flag="dropped_condition", detail=f"the cited quotation is conditional ('{qc[0]}') but the point states it without a condition")]
    return []
def _attribution(text, qs):
    out = []
    for m in OBLIG.finditer(text):
        actor = m.group(1).lower()
        if qs and not any(actor in q.lower() for q in qs): out.append(dict(flag="obligation_attribution", detail=f"the point assigns an obligation to '{actor}' but the cited quotation does not name that party"))
    return out
def _determination_like(text, qs):
    m = DETERM_LIKE.search(text)
    if m: return [dict(flag="determination_like", detail=f"'{m.group(0)}' reads as a regulatory determination; this tool lists provisions and makes none")]
    return []

def flags(p, findings, doc_meta=None, scenario=None):
    """Return a list of dict(flag, detail) for one valid point."""
    text = str(p.get("text", "")); qs, ts = _source_texts(p, findings); src = " ".join(qs + ts); out = []
    if STRONG.search(text) and qs and not any(STRONG.search(q) for q in qs):
        out.append(dict(flag="modal_escalation", detail="the point uses mandatory wording (" + STRONG.search(text).group(0) + ") that the cited quotation does not contain"))
    if REC.search(text) and not any(c.get("kind") == "tool" for c in p.get("cites", [])):
        out.append(dict(flag="unsupported_recommendation", detail="a recommendation-style statement with no calculated result cited; a quotation alone does not support a recommendation"))
    if INTERP.search(text) and qs and not any(INTERP.search(q) for q in qs):
        out.append(dict(flag="interpretation_not_in_quote", detail="an applicability or exemption reading (" + INTERP.search(text).group(0) + ") that the cited quotation does not state"))
    src_pairs = _pairs(src); src_bare = _bare(src)
    for v, fam, pos in _pairs(text):
        same = [x for x in src_pairs if abs(x[0] - v) < 1e-9]
        if same and not any(x[1] == fam for x in same):
            out.append(dict(flag="unit_mismatch", detail=f"{v:g} appears in the sources with a different unit ({', '.join(sorted({x[1] for x in same}))}), the point says {fam}"))
        elif not same and v in src_bare and not any(abs(x[0] - v) < 1e-9 for x in src_pairs):
            pass   # number present without a unit in the source: not enough to judge
        ew = _ents(_window(text, pos))
        for q in qs:
            for m in re.finditer(re.escape(f"{v:g}"), q):
                eq = _ents(_window(q, m.start()))
                if ew and eq and not (ew & eq): out.append(dict(flag="possible_wrong_entity", detail=f"{v:g} is attached to {sorted(ew)} in the point but to {sorted(eq)} in the quotation")); break

    out += _negation(text, qs) + _years(text, qs, p, doc_meta) + _scope(text, p, doc_meta) + _condition(text, qs) + _attribution(text, qs) + _determination_like(text, qs)
    seen, uniq = set(), []
    for f in out:
        k = (f["flag"], f["detail"])
        if k not in seen: seen.add(k); uniq.append(f)
    return uniq

#!/usr/bin/env python3
"""C-v0.2 deterministic wording-consistency and relevance diagnostics (checks version K-v2; K-v1 plus conjunction-aware number context, D8C). Stdlib only. No model, no network.

WHAT THIS IS: heuristic detectors that compare a claim's text with the text of the quotations it cites and FLAG differences in
regulatory modality, negation, numbers, units, boundary operators and number-to-entity association. Flags are for a human reader.
Nothing here rewrites a claim, rejects a citation or decides what a rule means.
WHAT THIS IS NOT: semantic entailment. A claim with no flags can still misstate the quotation (for example by omitting an exception that is
phrased in words these detectors do not know). `semantic_entailment` is always reported as "not_checked".

Severity: "high" = likely change of legal meaning; "review" = a reader should look; "note" = informational only.
"""
import re

CHECKS_VERSION = "K-v2"
STOP = set("""a an the of to in on at for and or but with by from as is are be been was were it its this that these those which who whom whose
any all each such shall may must should can will would not no if than then there their they them into over under within more less least most only
also other another one two three four five six seven eight nine ten per upon where when while either both same use uses used located location
approval approved subject permitted allowed require required requires""".split())
NUMW = dict(one=1, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, fifteen=15, twenty=20,
            thirty=30, forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90, hundred=100)
UNIT = {"feet": "ft", "foot": "ft", "ft": "ft", "acres": "acre", "acre": "acre", "ac": "acre", "miles": "mi", "mile": "mi", "mi": "mi",
        "percent": "%", "%": "%", "days": "day", "day": "day", "stories": "story", "story": "story", "inches": "in", "inch": "in",
        "meters": "m", "metres": "m", "meter": "m", "hours": "hour", "hour": "hour", "years": "year", "year": "year", "decibels": "db", "db": "db",
        "dba": "db", "pounds": "lb", "lbs": "lb", "lb": "lb", "gallons": "gal", "units": "unit", "spaces": "space"}
CONJ = {"and", "or", "but", "while", "whereas", ","}
TOK = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|[a-z]+|[<>≤≥]=?|%|[^\sa-z\d]", re.I)
OPS = [("<=", r"(?:not more than|no more than|at most|maximum of|maximum|up to|not exceeding|<=|≤)$"),
       (">=", r"(?:not less than|no less than|at least|minimum of|minimum|>=|≥)$"),
       ("not_within", r"(?:not within|outside(?: of)?)$"),
       (">", r"(?:more than|greater than|in excess of|exceeding|exceeds|over|above|beyond|>)$"),
       ("<", r"(?:less than|fewer than|under|below|<)$"),
       ("within", r"within(?: (?:a|an|the) (?:distance|radius|range) of)?$")]
OPNAME = {"<=": "at most", ">=": "at least", ">": "more than", "<": "less than", "within": "within", "not_within": "not within"}
MANDATORY = {"shall", "must", "required", "requires", "require", "mandatory"}
PERMISSIVE = {"may", "can", "might"}
NEG = {"not", "no", "never", "neither", "nor", "without", "cannot", "none"}
STRONG_COND = re.compile(r"\b(except|unless|provided that|only if|other than|excluding|exempt)\b", re.I)


def words(s):
    return re.findall(r"[a-z]+", s.lower())


def stem(w):
    return w[:-1] if w.endswith("s") and len(w) > 3 and not w.endswith("ss") else w


def content(ws):
    return {stem(w) for w in ws if w not in STOP and w not in UNIT and w not in MANDATORY and w not in PERMISSIVE and w not in NEG and len(w) > 2}


def quantities(text):
    t = [m.group(0).lower() for m in TOK.finditer(text)]
    out = []
    for i, tok in enumerate(t):
        val = None
        if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", tok):
            val = float(tok.replace(",", ""))
        elif tok in NUMW:
            val = float(NUMW[tok])
        if val is None:
            continue
        j = i + 1
        if j < len(t) and t[j] == "-":
            j += 1
        unit = UNIT.get(t[j]) if j < len(t) else None
        if tok in NUMW and unit is None:
            continue                                          # a spelled-out number is only a quantity when a unit follows ("one of" is not)
        if unit is None and j < len(t) and t[j] in ("'", "′"):
            unit = "ft"
        op = None
        back = " ".join(t[max(0, i - 6):i])
        for name, pat in OPS:
            if re.search(pat, back):
                op = name; break
        if op is None and unit is not None:
            k = j + 1
            if k + 1 < len(t) + 1 and t[k:k + 2] == ["or", "more"]:
                op = ">="
            elif t[k:k + 2] == ["or", "less"]:
                op = "<="
        ctx = set()
        for rng in (range(i - 1, max(-1, i - 11), -1), range(i + 1, min(len(t), i + 11))):
            buf, first_conj = [], None
            for k in rng:                                   # words around the number, up to 10 tokens, stopping at another number or a sentence break
                if re.fullmatch(r"\d.*", t[k]):
                    if first_conj is not None:              # K-v2: words after a conjunction that lie between two numbers belong to the other number
                        buf = buf[:first_conj]
                    break
                if t[k] in (".", ";", ":"):
                    break
                if t[k] in CONJ and first_conj is None:
                    first_conj = len(buf)
                if re.fullmatch(r"[a-z]+", t[k]):
                    buf.append(t[k])
            ctx |= content(buf)
        out.append(dict(value=val, unit=unit, op=op, ctx=ctx, raw=tok))
    return out


def fmt(q):
    v = int(q["value"]) if q["value"] == int(q["value"]) else q["value"]
    return f"{v}{(' ' + q['unit']) if q['unit'] else ''}"


def check_numbers(claim, quotes):
    """claim: text; quotes: list of cited quotation strings (valid ones). Returns list of flag dicts."""
    flags, cq, qq, pairs = [], quantities(claim), [x for q in quotes for x in quantities(q)], []
    for c in cq:
        same = [q for q in qq if q["value"] == c["value"]]
        if not same:
            flags.append(dict(code="number_not_in_quote", severity="high", detail=f"{fmt(c)} does not appear in the cited quotation(s)")); continue
        if c["unit"] and any(q["unit"] for q in same) and not any(q["unit"] == c["unit"] for q in same if q["unit"]) and all(q["unit"] for q in same):
            flags.append(dict(code="unit_changed", severity="high", detail=f"claim {fmt(c)}; quotation has " + ", ".join(sorted({fmt(q) for q in same})))); continue
        best = next((q for q in same if q["unit"] == c["unit"]), same[0])
        if c["op"] != best["op"]:
            if c["op"] and best["op"]:
                flags.append(dict(code="boundary_operator_changed", severity="high",
                                  detail=f"{fmt(c)}: quotation says '{OPNAME[best['op']]}', claim says '{OPNAME[c['op']]}'"))
            elif best["op"]:
                flags.append(dict(code="boundary_operator_dropped", severity="review", detail=f"{fmt(c)}: quotation says '{OPNAME[best['op']]}', claim has no boundary word"))
            else:
                flags.append(dict(code="boundary_operator_added", severity="high", detail=f"{fmt(c)}: claim says '{OPNAME[c['op']]}', quotation has no boundary word"))
        own = max((len(c["ctx"] & q["ctx"]) for q in same), default=0)
        if c["ctx"] and own == 0:
            flags.append(dict(code="entity_association_unconfirmed", severity="review", detail=f"could not confirm what {fmt(c)} applies to in the quotation"))
        pairs.append((c, best))
    for x in range(len(pairs)):
        for y in range(x + 1, len(pairs)):
            (ci, bi), (cj, bj) = pairs[x], pairs[y]
            if ci["value"] == cj["value"] or bi is bj:
                continue
            ov = lambda u, v: len(u["ctx"] & v["ctx"])
            if ov(ci, bj) + ov(cj, bi) > ov(ci, bi) + ov(cj, bj):
                flags.append(dict(code="possible_swapped_values", severity="high", detail=f"{fmt(ci)} and {fmt(cj)} appear attached to each other's entities in the quotation"))
    return flags


def check_modality(claim, quote):
    c, q = set(words(claim)), set(words(quote))
    cm, cp, qm, qp = bool(c & MANDATORY), bool(c & PERMISSIVE), bool(q & MANDATORY), bool(q & PERMISSIVE)
    fl = []
    if cm and qp and not qm:
        fl.append(dict(code="modality_changed", severity="high", detail="quotation is permissive (may/can); claim is mandatory (shall/must/required)"))
    elif cp and qm and not qp:
        fl.append(dict(code="modality_changed", severity="high", detail="quotation is mandatory (shall/must/required); claim is permissive (may/can)"))
    elif qp and not cp and not cm:
        fl.append(dict(code="modality_dropped", severity="review", detail="quotation says 'may/can'; the claim does not preserve it"))
    elif qm and not cm and not cp:
        fl.append(dict(code="modality_dropped_mandatory", severity="note", detail="quotation says shall/must/required; the claim has no modal word"))
    elif cp and not qp and not qm:
        fl.append(dict(code="modality_added", severity="review", detail="claim says may/can; the quotation has no such word"))
    elif cm and not qm and not qp:
        fl.append(dict(code="modality_added", severity="review", detail="claim says shall/must/required; the quotation has no such word"))
    return fl


def check_negation(claim, quote):
    c, q = bool(set(words(claim)) & NEG), bool(set(words(quote)) & NEG)
    if q and not c:
        return [dict(code="negation_dropped", severity="high", detail="quotation contains a negation (not/no/without/nor...); the claim has none")]
    if c and not q:
        return [dict(code="negation_added", severity="high", detail="claim contains a negation; the quotation has none")]
    return []


def check_conditions(kind, has_dependency, quote):
    """Possible omitted exception: strong exception wording in a quotation while a rule/definition claim links to no condition or exception claim."""
    m = STRONG_COND.search(quote)
    if m and kind in ("rule", "definition", "limit") and not has_dependency:
        return [dict(code="condition_in_quote_not_represented", severity="review", detail=f"quotation contains '{m.group(1).lower()}' but no condition/exception claim is linked")]
    return []


def consistency_flags(claim_text, kind, has_dependency, quotes):
    """All wording checks for one claim against its valid cited quotations. `quotes` is a list of strings."""
    if not quotes:
        return []
    joined = " ".join(quotes)
    fl = check_numbers(claim_text, quotes) + check_negation(claim_text, joined) + check_modality(claim_text, joined)
    for q in quotes:
        fl += check_conditions(kind, has_dependency, q)
    seen, out = set(), []
    for f in fl:
        k = (f["code"], f["detail"])
        if k not in seen:
            seen.add(k); out.append(f)
    return out


def term_hits(text, terms):
    low, hit = text.lower(), []
    for t in terms:
        stem = t.lower().rstrip("*")
        if re.search(r"(?<![a-z])" + re.escape(stem) + (r"[a-z]*" if t.endswith("*") else r"(?![a-z])"), low):
            hit.append(t)
    return hit


def relevance(question, terms, quote, page_text, span, explanation, ctx_chars=300):
    """Diagnostic only. Keyword overlap is NEVER a rejection gate; `relevance_verified` is always False (a person decides relevance)."""
    start, end = (span or (None, None))
    ctx = page_text[max(0, start - ctx_chars):end + ctx_chars] if start is not None else ""
    q_hits = term_hits(quote, terms)
    c_hits = [t for t in term_hits(ctx, terms) if t not in q_hits]
    qwords = content(words(question)) | content(words(" ".join(terms)))
    ex = (explanation or "").strip()
    ex_hits = sorted(content(words(ex)) & qwords)
    if q_hits:
        sig = "keyword_in_quote"
    elif c_hits:
        sig = "keyword_in_context"
    elif ex:
        sig = "explanation_only"
    else:
        sig = "none"
    flags = []
    if sig == "explanation_only":
        flags.append(dict(code="no_keyword_signal", severity="note", detail="no question term in the quotation or its surrounding text; relevance rests on the model's explanation"))
    if sig == "none":
        flags.append(dict(code="no_relevance_signal", severity="review", detail="no question term in the quotation or context and no explanation given"))
    if ex and not ex_hits:
        flags.append(dict(code="explanation_not_connected_to_question", severity="review", detail="the model's relevance explanation shares no content word with the question or its terms"))
    if not ex:
        flags.append(dict(code="explanation_missing", severity="review", detail="no relevance explanation given"))
    return dict(signal=sig, quote_terms=q_hits, context_terms=c_hits, explanation_terms=ex_hits, explanation=ex[:300], flags=flags,
                relevance_verified=False, note="deterministic diagnostic only; topical relevance is not verified")

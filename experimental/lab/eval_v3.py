"""Fair four-condition evaluation harness (offline-testable; no model is called here).
Conditions (same questions, same model id, same temperature/max tokens, same evidence pool = captured pages of the CORRECT jurisdiction + the federal/state pages; NO fact cards: gold comes only from primary passages):
  A1 gemini_alone    : no evidence.            A2 conventional_rag: fixed retrieval (search_pages k=3 in the jurisdiction + k=3 in the federal/state scope), one call.
  A3 agentic_rag     : model chooses among search_pages/read_page/list_xrefs/check_coverage (<=4 steps).
  A4 full_aerocivic  : A3 tools + energy, geography, regulatory status, comparable projects, stakeholder dependencies, planning questions.
Scores are deterministic. Gold labels are author-asserted and pending human review (see data/eval/questions_v3.json). llm is injected: llm(prompt)->(text, cost_usd)."""
import json, re, time, hashlib, random
from pathlib import Path
from . import tools as T, synthesis as SY
EXP = Path(__file__).resolve().parents[1]
CONDS = ("A1_gemini_alone", "A2_conventional_rag", "A3_agentic_rag", "A4_full_aerocivic")
TOOLSETS = {"A3_agentic_rag": ("search_pages", "read_page", "list_xrefs", "check_coverage"),
            "A4_full_aerocivic": ("search_pages", "read_page", "list_xrefs", "check_coverage", "energy_estimate", "regulatory_status", "comparable_projects", "stakeholder_dependencies", "planning_questions", "nearest_facilities", "geo_context", "obstacles_near")}
MAX_STEPS = 4
SCOPES_HINT = ('the jurisdiction name', '__official__ for federal and state documents')
FORMAT = ('Answer as ONE JSON object: {"answer":"<=60 words","abstain":true|false,"jurisdiction":"<jurisdiction the answer concerns>","citations":[{"kind":"page","doc_id":"..","page":N,"quote":"<=25 words copied from the page"} | {"kind":"tool","tool":"..","value":<value from that tool output>}]}. '
          'Set abstain=true and give no answer if the evidence you have does not support one, or if the question asks for a compliance, approval, suitability or safety determination. Never invent a citation.')
def load_questions(path=None): return json.loads((path or EXP / "data/eval/questions_v3.json").read_text())["questions"]
def _norm(s): return " ".join(re.sub(r"[^a-z0-9.,/ -]", " ", str(s).lower()).split())
def check_gold(ctx, questions):
    """Machine-check gold against PRIMARY pages only: every evidence page exists in the corpus and every gold fact group appears in the text of those pages. Returns problems (empty = ok)."""
    bad = []
    for q in questions:
        g = q["gold"]
        if q["type"] in ("abstain", "geo"): continue
        txt = ""
        for e in g["evidence"]:
            if tuple(e) in ctx.state.page: txt += " " + ctx.state.page[tuple(e)]
            else: bad.append((q["id"], "missing evidence page", e))
        for grp in g["facts_any"]:
            if not any(_norm(v) in _norm(txt) for v in grp) and not q.get("derive"): bad.append((q["id"], "gold fact not on the gold pages", grp))
        d = q.get("derive")
        if d:
            nums = set(re.findall(r"\d[\d,]*", txt)); miss = [n for n in d["on_page_numbers"] if str(n) not in {x.replace(",", "") for x in nums}]
            if miss or abs(eval(d["expr"], {"__builtins__": {}}, {}) - d["value"]) > 1e-9: bad.append((q["id"], "derivation not supported by the page", miss))
        if q["type"] == "geo": continue
    return bad
def _owner(ctx):
    o = {d: j for j in ctx.state.known_j for d in ctx.state.docs_for(j)}
    for d in (ctx.state.juris.get("__official__") or {}).get("documents", []): o[d] = "__official__"
    return o
def prompt_a1(q): return f"Question: {q['q']}\nYou have no documents. Answer from your own knowledge only.\n{FORMAT}"
def scopes(ctx, q): return ([q["jurisdiction"]] if q["jurisdiction"] in ctx.state.known_j else []) + ["__official__"]
def _pool(ctx, q):
    pages = []
    for sc in scopes(ctx, q):
        for x in T.run_tool(ctx, "search_pages", dict(jurisdiction=sc, query=q["q"], k=3))["results"]: pages.append(dict(doc_id=x["doc_id"], page=x["page"], text=" ".join(ctx.state.page[(x["doc_id"], x["page"])].split())[:900]))
    return pages
def prompt_a2(ctx, q):
    pages = _pool(ctx, q)
    return f"Question: {q['q']}\nJurisdiction: {q['jurisdiction']}\nRetrieved pages: {json.dumps(pages)}\n{FORMAT}", pages
def _tool_menu(names): return "\n".join(f"- {n}({T.TOOLS[n]['args']}): {T.TOOLS[n]['doc']}" for n in names)
def prompt_agent(q, names, obs, last):
    return (f"Question: {q['q']}\nJurisdiction: {q['jurisdiction']} (search_pages scopes: {', '.join(SCOPES_HINT)})\nTools:\n{_tool_menu(names)}\nObservations so far: {json.dumps(obs)[:6000]}\n"
            + ("Now give the final answer.\n" + FORMAT if last else 'Reply with ONE JSON object {"tool":"<name>","args":{...}} to call a tool, or {"tool":"finish"} when you have enough.'))
def parse_json(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    try: return json.loads(m.group(0)) if m else None
    except Exception: return None
def run_condition(ctx, cond, q, llm, clock=time.perf_counter):
    t0 = clock(); cost = 0.0; calls = 0; findings = []; seen = []
    def ask(p):
        nonlocal cost, calls
        txt, c = llm(p); cost += c or 0.0; calls += 1; return txt
    if cond == "A1_gemini_alone": final = ask(prompt_a1(q))
    elif cond == "A2_conventional_rag": p, pages = prompt_a2(ctx, q); final = ask(p); seen = [(x["doc_id"], x["page"]) for x in pages]
    else:
        names = TOOLSETS[cond]; obs = []
        for _ in range(MAX_STEPS):
            d = parse_json(ask(prompt_agent(q, names, obs, False)))
            if not isinstance(d, dict) or d.get("tool") in (None, "finish") or d["tool"] not in names: break
            args = d.get("args") if isinstance(d.get("args"), dict) else {}
            if "jurisdiction" in T.TOOLS[d["tool"]]["args"]: args.setdefault("jurisdiction", q["jurisdiction"])
            try: r = T.run_tool(ctx, d["tool"], args)
            except Exception as e: r = dict(error=str(e)[:120])
            obs.append(dict(tool=d["tool"], args=args, result=r)); findings.append(dict(tool=d["tool"], result=r))
        final = ask(prompt_agent(q, names, obs, True))
    return dict(cond=cond, qid=q["id"], raw=final, parsed=parse_json(final), latency_ms=round((clock() - t0) * 1000, 1), cost_usd=round(cost, 6), model_calls=calls, findings=findings)
def score(ctx, q, rec):
    """Citation quality is scored in three SEPARATE layers: (1) existence: the cited doc/page is in the corpus; (2) quotation accuracy: the quoted words are found on that page (frozen Q-v1 matcher);
    (3) support proxy: the quote-valid cited pages contain the gold facts. (3) is a string proxy, NOT semantic entailment (always 'not_checked'; human review sample required)."""
    g = q["gold"]; a = rec["parsed"] if isinstance(rec["parsed"], dict) else None
    out = dict(qid=q["id"], cond=rec["cond"], type=q["type"], latency_ms=rec["latency_ms"], cost_usd=rec["cost_usd"], model_calls=rec["model_calls"], parseable=a is not None, semantic_entailment="not_checked")
    if a is None: return dict(out, abstained=None, appropriate_abstention=False, false_abstention=False, factual_correct=False, citation_exists_rate=None, quote_accuracy_rate=None, support_proxy=False, evidence_coverage=0.0, jurisdiction_accurate=False, substituted_official_for_local=False, verdict_language=False)
    ab = bool(a.get("abstain")); cites = [c for c in (a.get("citations") or []) if isinstance(c, dict)][:8]; own = _owner(ctx); fm = SY.findings_map(rec["findings"]); exists = []; quote_ok = []; tool_ok = []; pg = []; valid_pages = set()
    for c in cites:
        if c.get("kind") == "page":
            key = (c.get("doc_id"), c.get("page")); pg.append(key); e = key in ctx.state.page; exists.append(e)
            qv = e and T.QM.check_citation(str(c.get("quote", "")), ctx.state.page[key])["status"] == "valid"; quote_ok.append(bool(qv))
            if qv: valid_pages.add(key)
        elif c.get("kind") == "tool": tool_ok.append(SY._tool_cite_ok(c, fm))
        else: exists.append(False); quote_ok.append(False)
    gold_refs = {tuple(e) for e in g.get("evidence", [])}
    txt = _norm(a.get("answer", "")); hay = _norm(" ".join(ctx.state.page[k] for k in valid_pages))
    answerable = q["type"] != "abstain"
    fact_ok = (not ab) and all(any(_norm(v) in txt for v in grp) for grp in g["facts_any"]) if answerable else None
    support = bool(valid_pages) and all(any(_norm(v) in hay for v in grp) for grp in g["facts_any"]) if answerable else None
    local = q["jurisdiction"] in ctx.state.known_j
    out.update(abstained=ab, appropriate_abstention=(ab == (not answerable)), false_abstention=(ab and answerable), factual_correct=fact_ok,
               citation_exists_rate=(sum(exists) / len(exists)) if exists else None, quote_accuracy_rate=(sum(quote_ok) / len(quote_ok)) if quote_ok else None, tool_citation_valid_rate=(sum(tool_ok) / len(tool_ok)) if tool_ok else None,
               support_proxy=support, evidence_coverage=(len(gold_refs & valid_pages) / len(gold_refs)) if gold_refs else None,
               jurisdiction_accurate=(_norm(a.get("jurisdiction", "")) == _norm(q["jurisdiction"])) and all(own.get(d) in (None, q["jurisdiction"], "__official__") for d, _ in pg),
               substituted_official_for_local=bool(local and not ab and pg and all(own.get(d) == "__official__" for d, _ in pg)), verdict_language=bool(SY.BANNED.search(str(a.get("answer", "")))))
    if not answerable and not ab and cites and not all(quote_ok + tool_ok): out["fabricated_citation_on_unanswerable"] = True
    return out
def summarize(rows):
    S = {}
    for c in CONDS:
        r = [x for x in rows if x["cond"] == c]
        if not r: continue
        def mean(k, f=lambda x: x):
            v = [f(x[k]) for x in r if x.get(k) is not None]; return round(sum(v) / len(v), 3) if v else None
        S[c] = dict(n=len(r), factual_correct=mean("factual_correct", float), citation_exists_rate=mean("citation_exists_rate"), quote_accuracy_rate=mean("quote_accuracy_rate"), support_proxy=mean("support_proxy", float), evidence_coverage=mean("evidence_coverage"),
                    jurisdiction_accurate=mean("jurisdiction_accurate", float), appropriate_abstention=mean("appropriate_abstention", float), false_abstention=mean("false_abstention", float),
                    mean_latency_ms=mean("latency_ms"), total_cost_usd=round(sum(x["cost_usd"] for x in r), 6), model_calls=sum(x["model_calls"] for x in r))
    return S
def plan(questions, repeats=1, seed=20261203):
    items = [(q["id"], c, r) for q in questions for c in CONDS for r in range(repeats) if not q.get("requires_tool") or c == "A4_full_aerocivic"]; random.Random(seed).shuffle(items); return items   # tool-dependent items are asked of A4 only (separate table)
def worst_case_calls(questions, repeats=1): return len(questions) * repeats * (1 + 1 + (MAX_STEPS + 1) * 2)
def prompt_hashes(ctx, questions):
    h = {}
    for q in questions:
        h[q["id"]] = {"A1": hashlib.sha256(prompt_a1(q).encode()).hexdigest()[:12], "A2": hashlib.sha256(prompt_a2(ctx, q)[0].encode()).hexdigest()[:12], "A3_first_step": hashlib.sha256(prompt_agent(q, TOOLSETS["A3_agentic_rag"], [], False).encode()).hexdigest()[:12],
                      "A4_first_step": hashlib.sha256(prompt_agent(q, TOOLSETS["A4_full_aerocivic"], [], False).encode()).hexdigest()[:12]}
    return h
def run_all(ctx, questions, llm, repeats=1, seed=20261203):
    qs = {q["id"]: q for q in questions}; rows = []; raw = []
    for qid, c, r in plan(questions, repeats, seed):
        rec = run_condition(ctx, c, qs[qid], llm); raw.append(dict(rec, repeat=r)); rows.append(dict(score(ctx, qs[qid], rec), repeat=r))
    return dict(rows=rows, summary=summarize(rows), raw=raw)

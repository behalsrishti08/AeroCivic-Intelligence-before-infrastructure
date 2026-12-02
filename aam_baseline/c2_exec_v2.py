"""C-v0.2 execution runner E-v2 (Sprint D8E). Offline-tested; no live run has used it yet.

This module replaces only the EXECUTION layer of the D8C runner (client loop, retry policy, run status, exit status, output records).
It imports, and does not modify, the frozen C-v0.2 research pieces: prompt, JSON schema, message builder, validate_answer, derive_status,
Q-v1 quote matcher, K-v2 wording checks and X-v1 cross-reference index. A live run verifies FROZEN_C2_PREREG.txt (research layer) and
FROZEN_C2E_EXEC.txt (this execution layer) and the C-v0.2 prompt/schema hash BEFORE any request.

What changed against the archived D8C execution layer (aam_baseline/archive/c2_exec_v1_D8C/):
  1. Run status: complete | incomplete | budget_exhausted | aborted; exit status 0 | 2 | 3 | 4. Only a complete run exits 0.
  2. A truncated response (finish_reason=length, or no finish_reason and completion tokens >= 95% of the cap) is NEVER retried with identical
     settings. Default policy: no retry. Optional policy: one retry at a strictly larger cap, only if the cost gate allows it.
  3. HTTP 402 (and 401/403) stops the run immediately. Remaining questions are recorded as unsent with the reason.
  4. Every HTTP attempt is logged with its own max_tokens, finish_reason, tokens (reasoning/cached where reported) and cost.
  5. Per-question execution status: answered | abstained | truncated | invalid_output | http_failed | unsent | not_selected | no_corpus.
     The denominator (selected questions that have a captured corpus) is always printed with every status count.
  6. --only restricts a run to named questions (staged reruns). Unselected questions are listed, not silently dropped.
  7. A planned worst-case cost for the selected questions is computed and checked against --max-cost-usd before the first request.
The cost bound is client-side and conservative; it is NOT a provider-side hard cap. Set a credit limit on the key as well.
"""
import argparse, hashlib, json, os, re, sys, time, urllib.error, urllib.request
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import system_a_keyword as A
import system_c_llm as C
import system_c2_llm as S
import xref_index as X

EXEC_VERSION = "E-v2"
EXPECTED_SPEC_VERSION = "C-v0.2"
EXPECTED_PROMPT_HASH = "88607d9a79a4"
ROOT = Path(__file__).resolve().parent.parent
FREEZES = ("FROZEN_C2_PREREG.txt", "FROZEN_C2E_EXEC.txt")

RUN_COMPLETE, RUN_INCOMPLETE, RUN_BUDGET, RUN_ABORTED = "complete", "incomplete", "budget_exhausted", "aborted"
EXIT_CODES = {RUN_COMPLETE: 0, RUN_INCOMPLETE: 2, RUN_BUDGET: 3, RUN_ABORTED: 4}
Q_ANSWERED, Q_ABSTAINED, Q_TRUNCATED, Q_INVALID, Q_HTTP, Q_UNSENT, Q_NOT_SELECTED, Q_NO_CORPUS = (
    "answered", "abstained", "truncated", "invalid_output", "http_failed", "unsent", "not_selected", "no_corpus")
Q_DONE = (Q_ANSWERED, Q_ABSTAINED)                    # the only statuses that count as finished
Q_IN_SCOPE_FAILED = (Q_TRUNCATED, Q_INVALID, Q_HTTP, Q_UNSENT)
ALL_Q_STATUSES = (Q_ANSWERED, Q_ABSTAINED, Q_TRUNCATED, Q_INVALID, Q_HTTP, Q_UNSENT, Q_NOT_SELECTED, Q_NO_CORPUS)


# ------------------------------------------------------------------ errors and records
class HaltRun(Exception):
    """The run must stop sending requests (HTTP 402 payment required; 401/403 authorisation)."""
    def __init__(self, kind, http_status, message):
        super().__init__(message); self.kind, self.http_status = kind, http_status


class ProviderError(RuntimeError):
    def __init__(self, message, http_status=None):
        super().__init__(message); self.http_status = http_status


@dataclass
class Response:
    content: str
    usage: dict
    model: str
    finish_reason: object = None
    http_status: int = 200


def usage_fields(u):
    """Fields the provider may or may not report. None means UNAVAILABLE, never zero."""
    u = u if isinstance(u, dict) else {}
    cd = u.get("completion_tokens_details") if isinstance(u.get("completion_tokens_details"), dict) else {}
    pd = u.get("prompt_tokens_details") if isinstance(u.get("prompt_tokens_details"), dict) else {}
    g = lambda d, k: d.get(k) if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) else None
    return dict(prompt_tokens=g(u, "prompt_tokens"), completion_tokens=g(u, "completion_tokens"), reasoning_tokens=g(cd, "reasoning_tokens"),
                cached_tokens=g(pd, "cached_tokens"), cost_usd=g(u, "cost"))


@dataclass
class RetryPolicy:
    """Bounded retry policy (E-v2). Everything not listed here is not retried.
      truncation          : on_truncation='none' (default) never retries. 'escalate-once' retries ONCE, only with escalate_to > the cap just used.
                            A truncated response is never retried with identical settings.
      invalid JSON        : a response that is not valid JSON and is NOT truncated may be retried up to invalid_json_retries times (default 1).
      transient HTTP      : 429/5xx/timeouts are retried inside the client, up to transient_retries times per logical call (default 1).
      HTTP 400 response_format : the structured-output parameter is dropped once and remembered; not counted as a retry of the question.
      HTTP 402/401/403    : no retry; the whole run stops (HaltRun).
      max_logical_calls   : hard ceiling on logical model calls per question (default 2)."""
    on_truncation: str = "none"
    escalate_to: int = 0
    invalid_json_retries: int = 1
    max_logical_calls: int = 2
    transient_retries: int = 1
    truncation_fraction: float = 0.95

    def __post_init__(self):
        if self.on_truncation not in ("none", "escalate-once"):
            raise SystemExit("--on-truncation must be 'none' or 'escalate-once'. Nothing was run.")
        if self.on_truncation == "escalate-once" and self.escalate_to <= 0:
            raise SystemExit("--on-truncation escalate-once needs --escalate-to greater than --max-output-tokens. Nothing was run.")
        if self.max_logical_calls < 1 or self.invalid_json_retries < 0 or self.transient_retries < 0:
            raise SystemExit("retry limits must be non-negative and --max-logical-calls >= 1. Nothing was run.")

    def describe(self):
        return dict(on_truncation=self.on_truncation, escalate_to=self.escalate_to or None, invalid_json_retries=self.invalid_json_retries,
                    max_logical_calls_per_question=self.max_logical_calls, transient_retries_per_call=self.transient_retries,
                    truncation_detected_when=f"finish_reason == 'length', or finish_reason absent and completion_tokens >= {self.truncation_fraction:.0%} of the cap",
                    identical_retry_of_truncation="never")


def is_truncated(resp, max_tokens, fraction=0.95):
    if resp.finish_reason == "length":
        return True
    if resp.finish_reason is None:
        ct = usage_fields(resp.usage)["completion_tokens"]
        return ct is not None and max_tokens > 0 and ct >= fraction * max_tokens
    return False


# ------------------------------------------------------------------ clients
class _AttemptLog:
    def _log(self, max_tokens, http_status, finish_reason=None, usage=None, detail=None):
        f = usage_fields(usage)
        self.attempt_log.append(dict(n=len(self.attempt_log) + 1, question=getattr(self, "current_question", None), max_tokens=max_tokens, http_status=http_status,
                                     finish_reason=finish_reason, error_detail=detail, **f))


class ExecClient(S.OpenRouterClient2, _AttemptLog):
    """Live client. Same conservative pre-request cost bound as D8C (inherited); new request loop. Never built by a test without a fake _send."""

    def __init__(self, model, max_requests, max_total_tokens, max_output_tokens, max_cost_usd, price_in_per_m, price_out_per_m, price_margin=1.3,
                 transient_retries=1, max_attempts_per_call=3):
        super().__init__(model, max_requests, max_total_tokens, max_output_tokens, max_cost_usd, price_in_per_m, price_out_per_m, price_margin)
        self.base_cap = max_output_tokens
        self.transient_retries, self.max_attempts_per_call = transient_retries, max_attempts_per_call
        self.no_response_format = False
        self.halted = None
        self.attempt_log = []
        self.current_question = None
        self._sleep = time.sleep

    def _err_text(self, e):
        """First 200 characters of a provider error body (e.g. why HTTP 402), with the API key redacted. None when unavailable."""
        try:
            txt = e.read().decode("utf-8", "replace")[:200]
        except Exception:
            return None
        if not txt.strip():
            return None
        return txt.replace(self.key, "[redacted]") if self.key else txt

    def _send(self, body):
        req = urllib.request.Request(C.OPENROUTER_URL, data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json", "X-Title": "AAM Planning Evidence Assistant"})
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read())

    def complete_ex(self, messages, max_tokens=None):
        if self.halted:
            raise HaltRun(self.halted["kind"], self.halted.get("http_status"), "run already halted: " + self.halted["reason"])
        self.calls += 1
        mt = int(max_tokens or self.base_cap)
        saved, self.max_output_tokens = self.max_output_tokens, mt
        try:
            body = dict(model=self.model, messages=messages, temperature=0, max_tokens=mt)
            if not self.no_response_format:
                body["response_format"] = dict(type="json_schema", json_schema=S.JSON_SCHEMA)
            transient_left = self.transient_retries
            for attempt in range(self.max_attempts_per_call):
                self._gate(messages)                       # BudgetExhausted propagates; nothing was sent
                self.http_requests += 1
                try:
                    d = self._send(body)
                except urllib.error.HTTPError as e:
                    self.http_failed += 1; code = e.code; self._log(mt, code, detail=self._err_text(e))
                    if code in (401, 402, 403):
                        kind = "payment_required" if code == 402 else "authorisation"
                        self.halted = dict(kind=kind, http_status=code, reason=f"HTTP {code}")
                        raise HaltRun(kind, code, f"HTTP {code}")
                    if code == 400 and "response_format" in body:
                        body.pop("response_format"); self.no_response_format = True; continue
                    if code in (429, 500, 502, 503, 504) and transient_left > 0:
                        transient_left -= 1; self._sleep(2 ** attempt); continue
                    raise ProviderError(f"HTTP {code}", code)
                except HaltRun:
                    raise
                except Exception as e:                      # timeouts and network errors; never include request headers or the key
                    self.http_failed += 1; self._log(mt, None)
                    if transient_left > 0:
                        transient_left -= 1; self._sleep(2 ** attempt); continue
                    raise ProviderError(type(e).__name__, None)
                ch = (d.get("choices") or [{}])[0] if isinstance(d, dict) else {}
                fin = ch.get("finish_reason") if isinstance(ch, dict) else None
                self._record_usage(d.get("usage") if isinstance(d, dict) else None, fin)
                self._log(mt, 200, fin, d.get("usage") if isinstance(d, dict) else None)
                msg = ch.get("message") if isinstance(ch, dict) else None
                content = msg.get("content") if isinstance(msg, dict) else None
                return Response(content if isinstance(content, str) else "", (d.get("usage") or {}) if isinstance(d, dict) else {},
                                (d.get("model") or self.model) if isinstance(d, dict) else self.model, fin, 200)
            raise ProviderError("attempts exhausted", None)
        finally:
            self.max_output_tokens = saved

    def snapshot(self):
        d = super().snapshot()
        d["caps"]["max_output_tokens"] = self.base_cap
        d["response_format_dropped"] = self.no_response_format
        d["halted"] = self.halted
        d["attempts_logged"] = len(self.attempt_log)
        return d


class ScriptedClient(C.Accounting, _AttemptLog):
    """Deterministic test double ONLY. `script` is a list whose items are Response objects or exceptions to raise, or `fn(messages, max_tokens) -> Response`.
    Its outputs are synthetic and are never results."""
    model = "mock-synthetic"

    def __init__(self, script=None, fn=None, max_requests=None, max_total_tokens=None, max_output_tokens=1600):
        self.script, self.fn = list(script or []), fn
        self._init_acct(max_requests, max_total_tokens, max_output_tokens)
        self.base_cap = max_output_tokens; self.halted = None; self.attempt_log = []; self.current_question = None; self.max_tokens_seen = []

    def complete_ex(self, messages, max_tokens=None):
        if self.halted:
            raise HaltRun(self.halted["kind"], self.halted.get("http_status"), "run already halted: " + self.halted["reason"])
        self.calls += 1
        mt = int(max_tokens or self.base_cap)
        saved, self.max_output_tokens = self.max_output_tokens, mt
        try:
            self._gate(messages)
            self.http_requests += 1; self.max_tokens_seen.append(mt)
            item = self.fn(messages, mt) if self.fn else self.script.pop(0)
            if isinstance(item, urllib.error.HTTPError):
                self.http_failed += 1; self._log(mt, item.code)
                if item.code in (401, 402, 403):
                    self.halted = dict(kind="payment_required" if item.code == 402 else "authorisation", http_status=item.code, reason=f"HTTP {item.code}")
                    raise HaltRun(self.halted["kind"], item.code, f"HTTP {item.code}")
                raise ProviderError(f"HTTP {item.code}", item.code)
            if isinstance(item, BaseException):
                self.http_failed += 1; self._log(mt, None); raise item
            self._record_usage(item.usage, item.finish_reason); self._log(mt, 200, item.finish_reason, item.usage)
            return item
        finally:
            self.max_output_tokens = saved

    def snapshot(self):
        d = super().snapshot(); d["halted"] = self.halted; d["attempts_logged"] = len(self.attempt_log)
        return d


# ------------------------------------------------------------------ per-question execution
def analyse2(client, qid, question, pages, meta, policy):
    """One question under the bounded retry policy. Never raises for HTTP or budget problems: they are returned as status and halt."""
    msgs = S.build_messages(question, pages, meta)
    cap = getattr(client, "base_cap", client.max_output_tokens)
    client.current_question = qid
    log0 = len(client.attempt_log)
    mt, logical, invalid_retries, escalated, sent_any = cap, 0, 0, False, False
    out = raw = None; usage, model = {}, getattr(client, "model", None)
    status = err = halt = None; http_status = None; notes = []
    t0 = time.perf_counter()
    while True:
        logical += 1
        try:
            resp = client.complete_ex(msgs, max_tokens=mt)
        except HaltRun as h:
            status, err, http_status = Q_HTTP, f"HTTP {h.http_status}: run halted" if h.http_status else str(h), h.http_status
            halt = dict(kind=h.kind, http_status=h.http_status, reason=str(h)); sent_any = True; break
        except C.BudgetExhausted as b:
            halt = dict(kind="budget", http_status=None, reason=str(b))
            if sent_any:
                notes.append("a further attempt was not sent: " + str(b))
            else:
                status, err = Q_UNSENT, "not sent: " + str(b)
            break
        except ProviderError as pe:
            status, err, http_status, sent_any = Q_HTTP, f"LLM call failed ({pe})", pe.http_status, True; break
        sent_any = True
        usage, raw, model = resp.usage, resp.content, resp.model
        try:
            out = C.parse_json(raw)
            if resp.finish_reason == "length":
                notes.append("finish_reason was 'length' but the output parsed as JSON; check for a cut-off final claim")
            break
        except json.JSONDecodeError:
            out = None
            if is_truncated(resp, mt, policy.truncation_fraction):
                if policy.on_truncation == "escalate-once" and not escalated and policy.escalate_to > mt and logical < policy.max_logical_calls:
                    escalated = True; notes.append(f"truncated at max_tokens={mt}; one retry at {policy.escalate_to}"); mt = policy.escalate_to; continue
                status, err = Q_TRUNCATED, f"output truncated at max_tokens={mt} (finish_reason={resp.finish_reason}); not retried with identical settings"
                break
            if invalid_retries < policy.invalid_json_retries and logical < policy.max_logical_calls:
                invalid_retries += 1; notes.append("invalid JSON without truncation; one identical retry"); continue
            status, err = Q_INVALID, "invalid JSON from model (not truncated)"
            break
    lat = time.perf_counter() - t0
    attempts = client.attempt_log[log0:]
    info = dict(logical_calls=logical if sent_any else 0, http_attempts=len(attempts), max_tokens_used=[x["max_tokens"] for x in attempts],
                finish_reasons=[x["finish_reason"] for x in attempts], http_status=http_status, escalated=escalated, notes=notes)
    return dict(out=out, raw=raw, usage=usage, model=model, msgs=msgs, err=err, lat=lat, status=status, info=info, halt=halt)


def classify(out, status):
    if out is None:
        return status or Q_INVALID
    if S.structure_errors(out):
        return Q_INVALID
    return Q_ANSWERED if out.get("claims") else Q_ABSTAINED


# ------------------------------------------------------------------ freeze
def verify_freeze(root=ROOT):
    bad = []
    for name in FREEZES:
        fz = Path(root) / name
        if not fz.exists():
            bad.append(f"{name} is missing"); continue
        for line in fz.read_text().splitlines():
            if not line.strip() or line.startswith("#") or len(line.split(None, 1)) != 2 or len(line.split()[0]) != 64:
                continue
            h, rel = line.split(None, 1); f = Path(root) / rel.strip()
            if not f.exists(): bad.append(f"missing {rel.strip()}")
            elif hashlib.sha256(f.read_bytes()).hexdigest() != h: bad.append(f"CHANGED {rel.strip()}")
    if S.SPEC_VERSION != EXPECTED_SPEC_VERSION or S.prompt_hash() != EXPECTED_PROMPT_HASH:
        bad.append(f"C-v0.2 prompt/schema hash is {S.prompt_hash()} (expected {EXPECTED_PROMPT_HASH})")
    return bad


# ------------------------------------------------------------------ planning (offline)
def worst_attempt(msgs, max_out, pin, pout, margin):
    est = len(json.dumps(msgs)) // 3 + 1
    return est, (est * pin + max_out * pout) / 1e6 * margin


def planned_worst_case(est_in, base_cap, policy, pin, pout, margin):
    """Worst case of one question counting every permitted LOGICAL call at the largest cap it could use (transient HTTP retries are extra and are gated by the client)."""
    top = max(base_cap, policy.escalate_to if policy.on_truncation == "escalate-once" else 0)
    calls = [base_cap] + [top] * (policy.max_logical_calls - 1)
    return sum((est_in * pin + c * pout) / 1e6 * margin for c in calls)


# ------------------------------------------------------------------ run
def parse_only(only, rows):
    if not only: return None
    want = [x.strip() for x in only.split(",") if x.strip()]
    ids = {r["ID"] for r in rows}
    unknown = [x for x in want if x not in ids]
    if unknown: raise SystemExit(f"--only names unknown question IDs: {', '.join(unknown)}. Nothing was run.")
    return set(want)


def summarise(results):
    counts = {s: 0 for s in ALL_Q_STATUSES}
    for r in results:
        counts[r["exec"]["status"]] += 1
    denominator = sum(counts[s] for s in (Q_ANSWERED, Q_ABSTAINED, Q_TRUNCATED, Q_INVALID, Q_HTTP, Q_UNSENT))
    return counts, denominator


def run_status(counts, denominator, halt, aborted=False):
    if aborted: return RUN_ABORTED
    if halt and halt.get("kind") == "authorisation": return RUN_ABORTED
    unfinished = denominator - counts[Q_ANSWERED] - counts[Q_ABSTAINED]
    if denominator == 0: return RUN_INCOMPLETE
    if halt and unfinished > 0: return RUN_BUDGET
    return RUN_INCOMPLETE if unfinished > 0 else RUN_COMPLETE


def cmd_run(a, client=None, embedder=None):
    S.check_namespace(a.out, getattr(a, "trace", None))
    is_mock = client is not None and getattr(client, "model", "") == "mock-synthetic"
    S.check_mock_separation([a.out, getattr(a, "trace", None)], is_mock)
    C.check_outputs(a.out, getattr(a, "trace", None))
    if not is_mock:
        problems = verify_freeze()
        if problems:
            raise SystemExit("frozen files do not match; refusing a live run: " + "; ".join(problems) + ". Nothing was run.")
    state = {}
    try:
        return _run(a, client, embedder, state)
    except Exception as e:
        if getattr(a, "_reserved", False):
            try:
                if json.loads(Path(a.out).read_text()).get("status") == "in_progress":
                    Path(a.out).write_text(json.dumps(dict(status="aborted", run_status=RUN_ABORTED, exec_version=EXEC_VERSION, exit_code=EXIT_CODES[RUN_ABORTED],
                                                           error=type(e).__name__, note="run did not finish; the partial list below is NOT a result",
                                                           completed_question_ids=[r["id"] for r in state.get("results", []) if r.get("exec", {}).get("status") not in (Q_NOT_SELECTED, Q_NO_CORPUS)],
                                                           attempts=getattr(state.get("client"), "attempt_log", None)), indent=1))
            except Exception:
                pass
        raise


def _run(a, client, embedder, state):
    pages, juris, superseded, meta, rows = S.load_inputs(a)
    xidx = X.build_index(pages)
    only = parse_only(getattr(a, "only", None), rows)
    replay = None
    if getattr(a, "retrieval_from", None):
        replay = json.load(open(a.retrieval_from))
        if replay.get("inputs", {}).get("passages_sha256") != A.sha_file(a.passages):
            raise SystemExit("--retrieval-from was made from different passages (hash mismatch). Nothing was run.")
        replay_hits = {r["id"]: r for r in replay["results"]}
    cache_ctx = None
    if replay is None and embedder is None:
        embedder, cache_ctx = C.make_retrieval_embedder(a)
    policy = RetryPolicy(on_truncation=getattr(a, "on_truncation", "none"), escalate_to=getattr(a, "escalate_to", 0) or 0,
                         invalid_json_retries=getattr(a, "invalid_json_retries", 1), max_logical_calls=getattr(a, "max_logical_calls", 2),
                         transient_retries=getattr(a, "transient_retries", 1))
    ingested = {p["doc_id"] for p in pages}; byk = {(p["doc_id"], p["page"]): p for p in pages}
    # ---- pass 1: retrieval and scope for every question (no request is made here)
    prepared, indexes = [], {}
    for row in rows:
        qid, j, qtext = row["ID"], row.get("Jurisdiction"), row.get("Question")
        qn = A.qnum(qid); spec = A.SPEC.get(qn)
        cfg = juris.get(j, dict(documents=[], required=[], coverage_verified=False)); docs = set(cfg["documents"])
        covered = cfg["coverage_verified"] and bool(docs) and not (docs - ingested)
        corpus = [p for p in pages if p["doc_id"] in docs]
        rec = dict(id=qid, jurisdiction=j, hits=[], label=None, coverage_verified=covered, question=qtext)
        if only is not None and qid not in only:
            rec.update(label="Needs review", note="not selected for this run (--only)", exec=dict(status=Q_NOT_SELECTED, reason="not selected with --only"))
            prepared.append(dict(rec=rec, skip=True)); continue
        if spec is None or not corpus:
            why = "no frozen spec for this question number" if spec is None else "no captured text for this jurisdiction"
            rec.update(label="Needs review", note=why, exec=dict(status=Q_NO_CORPUS, reason=why))
            prepared.append(dict(rec=rec, skip=True)); continue
        if replay is not None:
            src = replay_hits[qid]; hits = [dict(h) for h in src["hits"]]; pg = [byk[(h["doc_id"], h["page"])] for h in hits]
        else:
            import system_b_hybrid as B
            if j not in indexes:
                indexes[j] = B.JurisdictionIndex(corpus, embedder)
            found = indexes[j].search(B.QUERIES[qn], a.k); pg = [indexes[j].pages[h["i"]] for h in found]
            hits = [dict(doc_id=p["doc_id"], page=p["page"], score=round(h["rrf"], 5), bm25_rank=h["bm25_rank"], dense_rank=h["dense_rank"],
                         needs_original_pdf_check=B.table_like(p["text"]), snippet=re.sub(r"\s+", " ", p["text"])[:200].strip()) for h, p in zip(found, pg)]
        prepared.append(dict(rec=rec, skip=False, qid=qid, j=j, qtext=qtext, spec=spec, covered=covered, hits=hits, pg=pg,
                             retrieved={(p["doc_id"], p["page"]): p for p in pg}))
    # ---- planned worst case, checked BEFORE any request
    plan_total, plan_rows = 0.0, []
    if client is None:
        if not getattr(a, "confirm_live_spend", False):
            raise SystemExit("A live run needs --confirm-live-spend and --max-cost-usd. Nothing was run.")
        for p in prepared:
            if p["skip"]: continue
            est, _ = worst_attempt(S.build_messages(p["qtext"], p["pg"], meta), a.max_output_tokens, a.price_in_per_m, a.price_out_per_m, a.price_margin)
            w = planned_worst_case(est, a.max_output_tokens, policy, a.price_in_per_m, a.price_out_per_m, a.price_margin)
            plan_rows.append(dict(id=p["qid"], est_prompt_tokens=est, planned_worst_case_usd=round(w, 5))); plan_total += w
        if plan_total > a.max_cost_usd:
            raise SystemExit(f"planned worst case ${plan_total:.4f} for the selected questions exceeds --max-cost-usd ${a.max_cost_usd}. "
                             "Raise the limit, lower --max-output-tokens, or select fewer questions with --only. Nothing was run.")
        client = ExecClient(a.model, a.max_requests, a.max_total_tokens, a.max_output_tokens, a.max_cost_usd, a.price_in_per_m, a.price_out_per_m,
                            a.price_margin, transient_retries=policy.transient_retries)
    state["client"] = client
    C.reserve_outputs(a.out, getattr(a, "trace", None)); a._reserved = True
    results, trace, latencies, halt = [], [], [], None
    state["results"] = results
    t_run = time.perf_counter()
    for p in prepared:
        rec = p["rec"]
        if p["skip"]:
            results.append(rec); continue
        qid, spec, hits, pg = p["qid"], p["spec"], p["hits"], p["pg"]
        if halt:
            res = dict(out=None, raw=None, usage={}, model=getattr(client, "model", None), msgs=[], err="not sent: " + halt["reason"], lat=0.0, status=Q_UNSENT,
                       info=dict(logical_calls=0, http_attempts=0, max_tokens_used=[], finish_reasons=[], http_status=None, escalated=False, notes=[]), halt=None)
        else:
            res = analyse2(client, qid, p["qtext"], pg, meta, policy)
            if res["halt"]:
                halt = dict(res["halt"], at_question=qid)
        latencies.append(round(res["lat"], 3))
        status = classify(res["out"], res["status"])
        terms = list(spec.get("exact", [])) + list(spec.get("related", []))
        an = S.validate_answer(res["out"], p["retrieved"], superseded.get(p["j"], set()), p["qtext"], terms, p["covered"], xidx, llm_error=res["err"])
        cited = {(c["doc_id"], c["page"]) for c in an["citations"] if c["status"] == "valid"}
        for h in hits: h["cited"] = (h["doc_id"], h["page"]) in cited
        for h, pp in zip(hits, pg): h["text_sha256"] = hashlib.sha256(pp["text"].encode("utf-8")).hexdigest()
        ex = dict(status=status, reason=res["err"], **res["info"])
        rec.update(hits=hits, **an, llm_error=res["err"], latency_s=round(res["lat"], 3), exec=ex, synthetic=bool(getattr(client, "model", "") == "mock-synthetic"))
        trace.append(dict(id=qid, model=res["model"], prompt_sha256=hashlib.sha256(json.dumps(res["msgs"]).encode()).hexdigest(),
                          retrieved=[[x["doc_id"], x["page"]] for x in pg], raw_output=res["raw"], usage=res["usage"], exec_status=status,
                          finish_reasons=res["info"]["finish_reasons"], attempts=[x for x in client.attempt_log if x.get("question") == qid],
                          final_label=rec["label"], review_status=rec["review_status"]["status"], latency_s=round(res["lat"], 3)))
        results.append(rec)
    import system_b_hybrid as B
    is_mock = bool(getattr(client, "model", "") == "mock-synthetic")
    counts, denom = summarise(results)
    rstatus = run_status(counts, denom, halt)
    acct = dict(getattr(client, "snapshot", lambda: {})(), budget_exhausted=(halt["reason"] if halt else None))
    unsent = [dict(id=r["id"], reason=r["exec"].get("reason")) for r in results if r["exec"]["status"] == Q_UNSENT]
    run = dict(system="C", synthetic=is_mock, synthetic_notice=(S.SYNTHETIC_NOTICE if is_mock else None), exec_version=EXEC_VERSION,
               run_status=rstatus, exit_code=EXIT_CODES[rstatus],
               spec_version=S.SPEC_VERSION, spec_hash=S.prompt_hash(), quote_matcher=S.Q.QM_VERSION, checks_version=S.K.CHECKS_VERSION, xref_version=X.XREF_VERSION,
               k=a.k, llm_model=getattr(client, "model", None), mock=is_mock,
               exec=dict(version=EXEC_VERSION, run_status=rstatus, exit_code=EXIT_CODES[rstatus], denominator=denom, denominator_definition="selected questions with a captured corpus",
                         status_counts=counts, unsent=unsent, halt=halt, retry_policy=policy.describe(), only=sorted(only) if only else None,
                         planned_worst_case_usd=(round(plan_total, 5) if plan_rows else None), planned_worst_case_by_question=plan_rows or None,
                         attempts=client.attempt_log,
                         note="complete = every selected question answered or abstained; abstained is a valid model outcome, not a failure"),
               retrieval=dict(spec=f"{B.SPEC_VERSION}/{B.spec_hash(B.QUERIES)}", embedder=(replay["retrieval"]["embedder"] if replay else getattr(embedder, "name", None)), rrf_k=B.RRF_K,
                              source=(f"replayed ordered pages from {Path(a.retrieval_from).name} (sha256 {A.sha_file(a.retrieval_from)[:16]})" if replay else "computed in this run"),
                              cache=(replay["retrieval"].get("cache") if replay else "see fingerprint")),
               generated=time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()), accounting=acct,
               timing=dict(per_question_latency_s=latencies, total_s=round(time.perf_counter() - t_run, 3)),
               inputs=dict(passages_sha256=A.sha_file(a.passages), juris_sha256=A.sha_file(a.juris), annotations_sha256_at_run=A.sha_file(a.annotations), question_set_hash=A.question_hash(rows),
                           coverage={j: dict(c, covered=bool(c["coverage_verified"] and c["documents"] and not set(c["documents"]) - ingested)) for j, c in juris.items()}, document_meta=meta),
               cross_reference_index=dict(version=xidx["version"], completeness=xidx["completeness"], summary=xidx["summary"], limitations=xidx["limitations"]),
               results=results)
    Path(a.out).write_text(json.dumps(run, indent=1), encoding="utf-8")
    if getattr(a, "trace", None):
        Path(a.trace).write_text("\n".join(json.dumps(t) for t in trace), encoding="utf-8")
    print(f"System C-v0.2 / exec {EXEC_VERSION}: RUN STATUS {rstatus.upper()} (exit {EXIT_CODES[rstatus]}); {denom} selected questions: " +
          ", ".join(f"{k} {v}" for k, v in counts.items() if v and k not in (Q_NOT_SELECTED, Q_NO_CORPUS)) +
          f"; not selected {counts[Q_NOT_SELECTED]}, no corpus {counts[Q_NO_CORPUS]} -> {a.out}")
    if halt: print(f"HALTED: {halt['kind']} {halt['reason']} at {halt.get('at_question')}; {len(unsent)} question(s) unsent")
    return run


# ------------------------------------------------------------------ cli
def cmd_plan(a):
    pages, juris, superseded, meta, rows = S.load_inputs(a)
    replay = json.load(open(a.retrieval_from)); hits = {r["id"]: r for r in replay["results"]}
    byk = {(p["doc_id"], p["page"]): p for p in pages}
    policy = RetryPolicy(on_truncation=a.on_truncation, escalate_to=a.escalate_to or 0, invalid_json_retries=a.invalid_json_retries, max_logical_calls=a.max_logical_calls)
    out = []
    only = parse_only(a.only, rows)
    for r in rows:
        if only is not None and r["ID"] not in only: continue
        h = hits.get(r["ID"], {}).get("hits") or []
        if not h: continue
        pg = [byk[(x["doc_id"], x["page"])] for x in h]
        est, one = worst_attempt(S.build_messages(r["Question"], pg, meta), a.max_output_tokens, a.price_in_per_m, a.price_out_per_m, a.price_margin)
        w = planned_worst_case(est, a.max_output_tokens, policy, a.price_in_per_m, a.price_out_per_m, a.price_margin)
        out.append(dict(id=r["ID"], est_prompt_tokens=est, worst_case_one_attempt_usd=round(one, 5), planned_worst_case_usd=round(w, 5),
                        if_full_cap_used_once_no_margin_usd=round((est * a.price_in_per_m + a.max_output_tokens * a.price_out_per_m) / 1e6, 5)))
    tot = dict(questions=len(out), planned_worst_case_usd=round(sum(x["planned_worst_case_usd"] for x in out), 5),
               one_attempt_worst_case_usd=round(sum(x["worst_case_one_attempt_usd"] for x in out), 5))
    print(json.dumps(dict(max_output_tokens=a.max_output_tokens, policy=policy.describe(), prices_per_m=[a.price_in_per_m, a.price_out_per_m], margin=a.price_margin,
                          per_question=out, total=tot), indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("run", "mock-run", "plan"):
        s = sub.add_parser(name)
        for n in ("passages", "juris", "annotations"):
            s.add_argument(n)
        if name != "plan": s.add_argument("out")
        s.add_argument("--retrieval-from"); s.add_argument("--embedder", choices=["lsa", "fastembed", "st", "fake"])
        s.add_argument("--cache-dir"); s.add_argument("--no-cache", action="store_true"); s.add_argument("--k", type=int, default=5); s.add_argument("--trace")
        s.add_argument("--only", help="comma-separated question IDs for a staged run, e.g. PBC-03")
        s.add_argument("--on-truncation", choices=["none", "escalate-once"], default="none"); s.add_argument("--escalate-to", type=int, default=0)
        s.add_argument("--invalid-json-retries", type=int, default=1); s.add_argument("--max-logical-calls", type=int, default=2); s.add_argument("--transient-retries", type=int, default=1)
        if name in ("run", "plan"):
            s.add_argument("--max-output-tokens", type=int, required=True, help="no default: choose it deliberately")
            s.add_argument("--price-in-per-m", type=float, required=True); s.add_argument("--price-out-per-m", type=float, required=True); s.add_argument("--price-margin", type=float, default=1.3)
        if name == "run":
            s.add_argument("--model", required=True); s.add_argument("--confirm-live-spend", action="store_true")
            s.add_argument("--max-cost-usd", type=float, required=True); s.add_argument("--max-requests", type=int, required=True)
            s.add_argument("--max-total-tokens", type=int, default=C.DEFAULT_MAX_TOTAL_TOKENS)
    a = ap.parse_args(argv)
    if not a.retrieval_from and not a.embedder:
        raise SystemExit("Give --retrieval-from or --embedder (no default, no silent substitution). Nothing was run.")
    if a.cmd == "plan":
        cmd_plan(a); return 0
    if a.cmd == "mock-run":
        if "MOCK" not in Path(a.out).name or "c2_mock" not in Path(a.out).resolve().parts:
            raise SystemExit("mock outputs must have MOCK in the file name AND be written inside a folder named c2_mock. Nothing was run.")
        run = cmd_run(a, client=ScriptedClient(fn=lambda m, mt: Response(S.mock_model(m), dict(prompt_tokens=0, completion_tokens=0), "mock-synthetic", "stop")))
    else:
        run = cmd_run(a)
    return run["exit_code"]


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as e:
        print(f"RUN STATUS ABORTED: {type(e).__name__}: {str(e)[:200]}", file=sys.stderr)
        sys.exit(EXIT_CODES[RUN_ABORTED])

"""Vertex AI Gemini adapter for the lab planner/synthesis. NEVER constructed unless evalgate.Guard has a valid human-written approval.
Same endpoint, token provider and conservative cost accounting as the production client (aerocivic/live.py), but with no response schema (the lab planner
returns a small JSON decision) and NO automatic retries: every request is one billed attempt.
Cost per call = (prompt_tokens*in + (completion+reasoning tokens)*out)/1e6 * margin. With no usage block the worst case (estimated input + max output) is charged.
Credentials are read by the token provider; they are never logged, stored or returned."""
import io, json, re, time, urllib.error
class VertexError(RuntimeError):
    """Provider-side failure (HTTP, transport, unusable response). `error_class` lets the agent tell it apart from an invalid planner output.
    billed_usd is what this failed request is believed to have cost (0 for a rejected request); billing_uncertain marks cases where we cannot know."""
    error_class = "provider_error"
    def __init__(self, msg, http_status=None, provider=None, billed_usd=0.0, billing_uncertain=False, attempted=True):
        super().__init__(msg); self.http_status, self.provider, self.billed_usd, self.billing_uncertain, self.attempted = http_status, provider, float(billed_usd or 0.0), billing_uncertain, attempted
class VertexLab:
    def __init__(self, cfg, tokens, post, max_output_tokens=768, max_call_usd=0.02, clock=time.time):
        if not cfg.project: raise VertexError("VERTEX_PROJECT is not set")
        if not cfg.price_known: raise VertexError("no price known for this model; set PRICE_IN_PER_M and PRICE_OUT_PER_M")
        self.cfg, self.tokens, self._post, self.mo, self.max_call_usd, self.clock = cfg, tokens, post, int(max_output_tokens), float(max_call_usd), clock
        self.events = []; self.halted = None
    def url(self):
        c = self.cfg; host = "aiplatform.googleapis.com" if c.location == "global" else f"{c.location}-aiplatform.googleapis.com"
        return f"https://{host}/v1/projects/{c.project}/locations/{c.location}/endpoints/openapi/chat/completions"
    def _worst(self, prompt):
        est_in = len(prompt) / 3.0   # deliberately pessimistic: ~3 characters per token
        return (est_in * self.cfg.price_in + self.mo * self.cfg.price_out) / 1e6 * self.cfg.margin
    @staticmethod
    def _clean(t, secrets=(), n=200):
        t = str(t)
        for sec in secrets:
            if sec and len(str(sec)) >= 8: t = t.replace(str(sec), "[redacted]")
        t = re.sub(r"Bearer\s+\S+", "Bearer [redacted]", t); t = re.sub(r"ya29\.[A-Za-z0-9._-]+", "[redacted]", t)
        t = re.sub(r"AIza[0-9A-Za-z_-]{20,}", "[redacted]", t); t = re.sub(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]*", "[redacted]", t)
        return t[:n]
    META_KEYS = ("service", "quota_metric", "quota_limit", "quota_location", "method")   # non-sensitive ErrorInfo metadata worth keeping
    def _provider_error(self, e, token):
        """Google's error envelope -> {code, status, message, reasons, domain, metadata}. Only these fields are kept (body capped at 4000 bytes, redacted); never the request, never headers."""
        out = dict(code=getattr(e, "code", None), status=None, message=None, reasons=[], domain=None, metadata={}, body_parsed=False)
        try: raw = e.read(4000)
        except Exception: raw = b""
        if isinstance(raw, bytes): raw = raw.decode("utf-8", "replace")
        try:
            d = json.loads(raw); d = d[0] if isinstance(d, list) and d else d; er = d.get("error", d) if isinstance(d, dict) else {}
            if isinstance(er, dict):
                out["body_parsed"] = True; out["code"] = er.get("code", out["code"]); out["status"] = self._clean(er.get("status"), (token,), 60) if er.get("status") else None
                out["message"] = self._clean(er.get("message", ""), (token,), 300) or None
                for det in er.get("details") or []:
                    if isinstance(det, dict) and det.get("reason"):
                        out["reasons"].append(self._clean(det["reason"], (token,), 80)); out["domain"] = out["domain"] or (self._clean(det.get("domain"), (token,), 80) if det.get("domain") else None)
                        for k, v in (det.get("metadata") or {}).items():
                            if k in self.META_KEYS: out["metadata"][k] = self._clean(v, (token,), 120)
        except Exception:
            out["message"] = self._clean(raw, (token,), 300) or None
        return out
    def __call__(self, prompt):
        if self.halted: raise VertexError("halted earlier: " + self.halted, attempted=False)
        worst = self._worst(prompt)
        if worst > self.max_call_usd: raise VertexError(f"worst-case cost ${worst:.4f} exceeds the per-call limit ${self.max_call_usd}; prompt not sent", attempted=False)
        body = dict(model="google/" + self.cfg.model, messages=[dict(role="user", content=prompt)], temperature=0, max_tokens=self.mo)
        if getattr(self.cfg, "reasoning_effort", None): body["reasoning_effort"] = self.cfg.reasoning_effort
        t0 = self.clock()
        try: tok = self.tokens.token()
        except Exception as e: raise VertexError("no usable token: " + self._clean(e), attempted=False)
        try: d = self._post(self.url(), body, tok)
        except urllib.error.HTTPError as e:
            pe = self._provider_error(e, tok)
            self.events.append(dict(kind="http_error", status=e.code, ms=round((self.clock() - t0) * 1000), provider=pe, billed_usd=0.0))
            if e.code in (401, 402, 403): self.halted = f"HTTP {e.code}"
            raise VertexError(f"HTTP {e.code}" + (f" {pe['status']}" if pe.get("status") else "") + (f": {pe['message']}" if pe.get("message") else ""), http_status=e.code, provider=pe)
        except Exception as e:
            self.events.append(dict(kind="error", ms=round((self.clock() - t0) * 1000), billing_uncertain=True)); raise VertexError("request failed: " + self._clean(e, (tok,)), billing_uncertain=True)
        ms = round((self.clock() - t0) * 1000); u = d.get("usage") if isinstance(d, dict) else None
        try: text = d["choices"][0]["message"]["content"]; finish = d["choices"][0].get("finish_reason")
        except Exception:
            self.events.append(dict(kind="bad_response", ms=ms, billed_usd=round(worst, 6)))
            raise VertexError("unexpected response shape (billed at worst case: unknown usage)", billed_usd=worst)
        if isinstance(u, dict) and isinstance(u.get("prompt_tokens"), (int, float)) and isinstance(u.get("completion_tokens"), (int, float)):
            rt = (u.get("completion_tokens_details") or {}).get("reasoning_tokens") if isinstance(u.get("completion_tokens_details"), dict) else 0
            rt = rt if isinstance(rt, (int, float)) else 0
            cost = (u["prompt_tokens"] * self.cfg.price_in + (u["completion_tokens"] + rt) * self.cfg.price_out) / 1e6 * self.cfg.margin; tin, tout = u["prompt_tokens"], u["completion_tokens"] + rt
        else: cost, tin, tout = worst, None, None
        self.events.append(dict(kind="call", ms=ms, input_tokens=tin, output_tokens=tout, finish=finish, cost_usd=round(cost, 6), usage_reported=tin is not None))
        if not isinstance(text, str) or not text.strip(): raise VertexError("empty model output (billed)", billed_usd=cost)
        return text, cost

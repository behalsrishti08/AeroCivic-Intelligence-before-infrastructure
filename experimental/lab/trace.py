"""Real-event trace writer. Events are appended only by code that did the work. No timers, no synthetic rows."""
import hashlib, json, time
def h(o): return hashlib.sha256(json.dumps(o, sort_keys=True, default=str, separators=(",", ":")).encode()).hexdigest()
class Trace:
    def __init__(self, run_id, clock=time.time):
        self.run_id, self.events, self.clock = run_id, [], clock
    def record(self, node, tool, inp, out, started, error=None, llm_call=False, cost_usd=0.0, extra=None):
        e = dict(run_id=self.run_id, seq=len(self.events) + 1, ts=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(self.clock())), node=node, tool=tool,
                 input_sha256=h(inp), output_sha256=h(out), duration_ms=int((self.clock() - started) * 1000), llm_call=bool(llm_call),
                 cost_usd_settled=float(cost_usd), error=error)
        if extra: e["detail"] = extra
        self.events.append(e); return e
    def jsonl(self): return "\n".join(json.dumps(e, sort_keys=True) for e in self.events) + "\n"

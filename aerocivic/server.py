#!/usr/bin/env python3
"""AeroCivic local server. Python standard library only. Offline: it reads saved project artifacts and makes NO model call and NO network request.

  python3 aerocivic/server.py                 # http://127.0.0.1:8770
  python3 aerocivic/server.py --port 8780

Safety: binds 127.0.0.1 by default; checks the Host header; GET only; every input is length- and value-checked; static and PDF routes serve only
allow-listed files; no API key is read by this file. Live analysis is optional and lives in live.py (off unless AEROCIVIC_LIVE=1; see /api/live).
Inside a container use --host 0.0.0.0 --allow-network-bind and set AEROCIVIC_ALLOWED_HOSTS to the host names you serve."""
import argparse, hashlib, json, math, os, re, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAX_Q = 300
STOP = set("the a an of to in and or for on at by with is are be as it its from that this which shall may not".split())
CSP = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


def tokens(s): return [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP and len(w) > 1]


class State:
    def __init__(self, root, bundle_path):
        self.root = Path(root); self.bundle_path = Path(bundle_path)
        self.bundle = json.loads(self.bundle_path.read_text(encoding="utf-8"))
        b = self.bundle
        self.juris = json.loads((self.root / b["sources"]["juris"]["path"]).read_text(encoding="utf-8"))
        pp = self.root / b["sources"]["passages"]["path"]
        # The evidence corpus is optional at start-up (the sanitized public release does not redistribute it). Missing means "evidence unavailable", never an empty finding.
        self.corpus_available = pp.is_file()
        self.passages = [json.loads(l) for l in pp.read_text(encoding="utf-8").splitlines() if l.strip()] if self.corpus_available else []
        self.page = {(p["doc_id"], int(p["page"])): p["text"] for p in self.passages}
        self.pdfs = {d["doc_id"]: d["pdf_path"] for d in b["knowledge_base"]["documents"] if d.get("pdf_path")}
        self.known_j = {j["name"] for j in b["jurisdictions"]}
        self._index = {}
        self.doc_tf = {}
        for p in self.passages:
            tf = {}
            for w in tokens(p["text"]): tf[w] = tf.get(w, 0) + 1
            self.doc_tf[(p["doc_id"], int(p["page"]))] = (tf, sum(tf.values()))

    def docs_for(self, jurisdiction):
        return list((self.juris.get(jurisdiction) or {}).get("documents") or [])

    def search(self, q, jurisdiction, k=5):
        if not self.corpus_available:
            return dict(state="evidence_unavailable", results=[], message="The evidence corpus is not installed in this deployment, so no captured regulatory text can be searched or cited. This is a limitation of the deployment, not a finding about any jurisdiction.")
        docs = set(self.docs_for(jurisdiction))
        if not docs:
            return dict(state="no_documents_captured", results=[], message=f"No documents have been captured for {jurisdiction}, so there is no evidence to search. This is a gap in the knowledge base, not a finding about the jurisdiction.")
        terms = tokens(q)
        if not terms:
            return dict(state="query_too_generic", results=[], message="The question has no searchable words. Try the specific term you need, for example the use or facility name.")
        keys = [key for key in self.doc_tf if key[0] in docs]; N = len(keys)
        avg = sum(self.doc_tf[key][1] for key in keys) / max(N, 1)
        df = {t: sum(1 for key in keys if t in self.doc_tf[key][0]) for t in set(terms)}
        scored = []
        for key in keys:
            tf, dl = self.doc_tf[key]; s = 0.0
            for t in set(terms):
                f = tf.get(t, 0)
                if f: s += math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5)) * f * 2.5 / (f + 1.5 * (0.25 + 0.75 * dl / avg))
            if s > 0: scored.append((s, key))
        scored.sort(key=lambda x: (-x[0], x[1][1]))
        out = []
        for s, key in scored[:k]:
            text = re.sub(r"\s+", " ", self.page[key]); low = text.lower()
            pos = min([low.find(t) for t in terms if low.find(t) >= 0] or [0]); a = max(0, pos - 120)
            out.append(dict(doc_id=key[0], page=key[1], score=round(s, 3), snippet=text[a:a + 320], matched_terms=sorted(t for t in set(terms) if t in self.doc_tf[key][0])))
        if not out:
            return dict(state="no_matching_pages", results=[], message="No captured page contains those words. That does not show the jurisdiction has no rule: the captured documents may be incomplete.")
        return dict(state="ok", results=out, message="Pages ranked by keyword match. This is a search, not an AI answer and not a compliance finding.")

    def verify(self):
        items = []
        for k, v in self.bundle["sources"].items():
            p = self.root / v["path"]
            cur = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
            items.append(dict(name=k, path=v["path"], expected=v["sha256"], current=cur, status="missing" if cur is None else ("verified" if cur == v["sha256"] else "CHANGED")))
        return dict(checked=len(items), verified=sum(1 for i in items if i["status"] == "verified"), problems=[i for i in items if i["status"] != "verified"], items=items,
                    note="Each saved artifact is re-hashed now and compared with the hash recorded when the bundle was built.")


def make_handler(state, allowed_hosts, analyzer=None):
    static = HERE / "static" / "index.html"

    class H(BaseHTTPRequestHandler):
        server_version = "AeroCivic"
        def log_message(self, *a): pass
        def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
            if isinstance(body, (dict, list)): body = json.dumps(body).encode()
            elif isinstance(body, str): body = body.encode()
            self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", CSP); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Referrer-Policy", "no-referrer"); self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items(): self.send_header(k, v)
            self.end_headers(); self.wfile.write(body)
        def _err(self, code, msg): self._send(code, dict(error=msg))
        def _host_ok(self):
            h = (self.headers.get("Host") or "").strip().lower()
            name = h.rsplit(":", 1)[0] if not h.startswith("[") else h.split("]")[0] + "]"
            return name in allowed_hosts or any(a.startswith(".") and name.endswith(a) for a in allowed_hosts)      # ".run.app" allows any *.run.app host
        def do_GET(self):
            if not self._host_ok(): return self._err(403, "host not allowed")
            u = urlparse(self.path); q = parse_qs(u.query); p = u.path
            live_on = bool(analyzer is not None and analyzer.cfg.enabled)
            if p in ("/", "/index.html"): return self._send(200, static.read_bytes(), "text/html; charset=utf-8")
            if p == "/api/health": return self._send(200, dict(ok=True, app="AeroCivic", mode=("live_vertex" if live_on else "offline_saved_results"), live_inference=live_on, bundle_built_at=state.bundle["built_at"], pages=len(state.passages)))
            if p == "/api/bundle": return self._send(200, dict(state.bundle, runtime=dict(live_inference=False, mode="offline_saved_results")))
            if p == "/api/live" and analyzer is not None: return self._send(200, analyzer.status())
            if p == "/api/live": return self._send(200, dict(enabled=False, reason="Live inference is not part of this application. Results shown are saved runs. A new run is a separate, approved, spend-limited step.", how="docs/RUNBOOK_C2_E2.md (Stage 1)"))
            if p == "/api/verify": return self._send(200, state.verify())
            if p == "/api/search":
                text = (q.get("q") or [""])[0].strip(); j = (q.get("jurisdiction") or [""])[0]
                if not (2 <= len(text) <= MAX_Q): return self._err(400, f"q must be 2 to {MAX_Q} characters")
                if j not in state.known_j: return self._err(400, "unknown jurisdiction")
                return self._send(200, dict(jurisdiction=j, query=text, kind="live_keyword_search_no_ai", **state.search(text, j)))
            if p == "/api/page":
                doc = (q.get("doc") or [""])[0]; pg = (q.get("page") or [""])[0]
                if not re.fullmatch(r"[a-z0-9_]{1,40}", doc) or not re.fullmatch(r"\d{1,4}", pg): return self._err(400, "bad doc or page")
                t = state.page.get((doc, int(pg)))
                return self._send(200, dict(doc_id=doc, page=int(pg), text=t)) if t is not None else self._err(404, "page not captured")
            m = re.fullmatch(r"/captured/([a-z0-9_]{1,40})\.pdf", p)
            if m and m.group(1) in state.pdfs:
                f = state.root / state.pdfs[m.group(1)]
                if f.exists(): return self._send(200, f.read_bytes(), "application/pdf", {"Content-Disposition": "inline"})
            return self._err(404, "not found")
        def _no(self): self._err(405, "read-only application: GET only")
        def _client_ip(self):
            if analyzer is not None and analyzer.cfg.trust_xff:
                xff = [x.strip() for x in (self.headers.get("X-Forwarded-For") or "").split(",") if x.strip()]
                if xff: return xff[-1]                      # the entry appended by Google's front end; the left side is client-controlled
            return self.client_address[0]
        def do_POST(self):
            if not self._host_ok(): return self._err(403, "host not allowed")
            if urlparse(self.path).path != "/api/analyze" or analyzer is None: return self._no()
            if (self.headers.get("Content-Type") or "").split(";")[0].strip().lower() != "application/json": return self._err(415, "Content-Type must be application/json")
            org = self.headers.get("Origin")
            if org and urlparse(org).netloc.lower() != (self.headers.get("Host") or "").lower(): return self._err(403, "cross-origin request refused")
            try: n = int(self.headers.get("Content-Length") or "0")
            except ValueError: return self._err(400, "bad Content-Length")
            if not (0 < n <= 2048): return self._err(413 if n > 2048 else 400, "request body must be 1 to 2048 bytes")
            try: payload = json.loads(self.rfile.read(n).decode("utf-8"))
            except (ValueError, UnicodeDecodeError): return self._err(400, "body is not valid JSON")
            try: code, body = analyzer.analyze(payload, self._client_ip(), self.headers.get("X-AeroCivic-Code") or "")
            except Exception: return self._err(500, "internal error; no details are returned")      # never a traceback or provider text
            return self._send(code, body)
        do_PUT = do_DELETE = do_PATCH = _no
    return H


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8770); ap.add_argument("--host", default="127.0.0.1"); ap.add_argument("--allow-network-bind", action="store_true")
    ap.add_argument("--bundle", default=str(HERE / "data" / "bundle.json")); ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args(argv)
    if a.host not in ("127.0.0.1", "localhost", "::1") and not a.allow_network_bind:
        raise SystemExit("Refusing to bind a non-loopback address without --allow-network-bind (intended for a container).")
    if not Path(a.bundle).exists():
        raise SystemExit(f"{a.bundle} not found. Build it first: python3 aerocivic/build_data.py")
    st = State(a.root, a.bundle)
    analyzer = None
    try:
        import live
        analyzer = live.Analyzer(st)
    except Exception as e:                                   # live analysis is optional: the saved-results app must always start
        print(f"live analysis unavailable ({type(e).__name__}); running with saved results only", flush=True)
    allowed = {"localhost", "127.0.0.1", "[::1]"} | {h.strip().lower() for h in os.environ.get("AEROCIVIC_ALLOWED_HOSTS", "").split(",") if h.strip()}
    srv = ThreadingHTTPServer((a.host, a.port), make_handler(st, allowed, analyzer))
    live_on = bool(analyzer and analyzer.cfg.enabled)
    print(f"AeroCivic running at http://{a.host}:{a.port}  ({'LIVE Vertex AI analysis ON, spend-capped' if live_on else 'saved results only; live inference OFF'}). Ctrl+C to stop.", flush=True)
    if analyzer and not live_on: print("live analysis: " + str(analyzer.cfg.disabled_reason), flush=True)
    try: srv.serve_forever()
    except KeyboardInterrupt: print("\nstopped")


if __name__ == "__main__":
    main()

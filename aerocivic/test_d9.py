#!/usr/bin/env python3
"""Sprint D9 integration tests for the AeroCivic app: data bundle, HTTP API, input validation, secret protection, offline behaviour, rendering smoke
test (Node DOM stand-in, NOT a real browser), and preservation of frozen artifacts. NO network, NO paid request, no model call.
Run from the repo root: python3 -I aerocivic/test_d9.py"""
import hashlib, http.client, json, os, re, subprocess, sys, tempfile, threading, traceback
from http.server import ThreadingHTTPServer
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import server as SV
import build_data as BD
TESTS = []
def t(f): TESTS.append(f); return f
BUNDLE = HERE / "data" / "bundle.json"
SECRET = "sk-or-" + "v1-TESTSECRETVALUE0123456789"          # built at run time so secret scanners do not flag this file


class Srv:
    def __enter__(self):
        os.environ["OPENROUTER_API_KEY"] = SECRET           # present in the environment: the app must never read or leak it
        self.st = SV.State(ROOT, BUNDLE)
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), SV.make_handler(self.st, {"localhost", "127.0.0.1", "[::1]"}))
        self.port = self.srv.server_address[1]; threading.Thread(target=self.srv.serve_forever, daemon=True).start(); return self
    def __exit__(self, *a): self.srv.shutdown(); self.srv.server_close(); os.environ.pop("OPENROUTER_API_KEY", None)
    def get(self, path, host=None, method="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        c.request(method, path, headers={"Host": host or f"127.0.0.1:{self.port}"}); r = c.getresponse(); body = r.read(); h = dict(r.getheaders()); c.close(); return r.status, h, body
    def json(self, path, **kw):
        s, h, b = self.get(path, **kw); return s, json.loads(b)


def bundle(): return json.loads(BUNDLE.read_text(encoding="utf-8"))

@t
def health_reports_offline_mode_and_live_inference_off():
    with Srv() as s:
        st, d = s.json("/api/health"); assert st == 200 and d["live_inference"] is False and d["mode"] == "offline_saved_results" and d["pages"] == 207
        st, d = s.json("/api/live"); assert d["enabled"] is False and "RUNBOOK_C2_E2" in d["how"]

@t
def bundle_has_four_module_data_and_thirty_questions():
    b = bundle(); assert len(b["questions"]) == 30 and {q["jurisdiction"] for q in b["questions"]} == {"Lakeland", "Orlando", "Palm Beach"}
    assert sorted(b["results"]) == [f"PBC-{i:02d}" for i in range(1, 11)] and all(q["topic"] for q in b["questions"] if q["id"].startswith("PBC"))
    assert [j["name"] for j in b["jurisdictions"]] == ["Palm Beach", "Orlando", "Lakeland"] and set(b["evaluation"]) >= {"systems", "reproducibility", "limitations", "e2_stage1"}
    assert b["evaluation"]["e2_stage1"] is None

@t
def knowledge_base_separates_authority_types_and_invents_nothing():
    kb = bundle()["knowledge_base"]; assert set(kb["authority_types"]) == {"binding_regulation", "technical_guidance", "research_literature"}
    d = kb["documents"][0]; assert d["doc_id"] == "pbc_article4" and re.fullmatch(r"[0-9a-f]{64}", d["pdf_sha256"]) and d["pdf_sha256"].startswith("3fc0558093bac76116") and d["pages"] == 207
    assert d["coverage"]["verified"] is False and len(d["coverage"]["known_gaps"]) >= 5 and d["source_url"].startswith("https://pbc.gov/")
    for p in kb["planned"]:
        assert p["status"] == "not_ingested" and not ({"source_url", "version", "pdf_sha256", "capture_date", "pages"} & set(p)), p["doc_id"]
    assert {p["authority_type"] for p in kb["planned"]} == {"binding_regulation", "technical_guidance", "research_literature"}

@t
def every_result_block_is_labelled_saved_real_or_deterministic_and_none_is_synthetic():
    for qid, r in bundle()["results"].items():
        assert [r[k]["kind"] for k in ("A", "B1", "B2")] == ["deterministic_saved"] * 3 and r["C1"]["kind"] == r["C2"]["kind"] == "saved_real_run", qid
    assert "synthetic" not in json.dumps(bundle()).lower().replace("synthetic fixtures", "")
    for bad in (dict(synthetic=True), dict(mock=True)):
        try: BD.refuse_synthetic(bad, "x"); raise AssertionError("accepted")
        except SystemExit: pass

@t
def d8d_execution_failures_are_exposed_not_hidden():
    b = bundle(); ev = {s["id"]: s for s in b["evaluation"]["systems"]}["C2"]["completion"]
    assert ev["banner"].startswith("INCOMPLETE: 3 of 10") and ev["denominator"] == 10 and ev["derived_from_legacy_fields"]
    c = ev["status_counts"]; assert (c["answered"], c["abstained"], c["truncated"], c["http_failed"], c["unsent"]) == (2, 1, 4, 1, 2)
    st = {q: r["C2"]["exec_status"] for q, r in b["results"].items()}
    assert [q for q, s in st.items() if s == "truncated"] == ["PBC-03", "PBC-04", "PBC-05", "PBC-06"] and st["PBC-07"] == "abstained" and st["PBC-08"] == "http_failed" and st["PBC-09"] == st["PBC-10"] == "unsent"
    assert b["results"]["PBC-01"]["C2"]["claims"] and b["results"]["PBC-01"]["C2"]["citations"][0]["page"] == 135 and not b["results"]["PBC-03"]["C2"]["claims"]
    assert b["results"]["PBC-01"]["C2"]["semantic_entailment"] == "not_checked"

@t
def verify_endpoint_rehashes_every_source_artifact_and_the_pdf():
    with Srv() as s:
        st, v = s.json("/api/verify"); assert st == 200 and v["problems"] == [] and v["verified"] == v["checked"] >= 12, v["problems"]
        assert any(i["name"] == "pdf" and i["status"] == "verified" for i in v["items"])
    st = SV.State(ROOT, BUNDLE); b = json.loads(BUNDLE.read_text()); b["sources"]["juris"]["sha256"] = "0" * 64
    tmp = Path(tempfile.mkdtemp()) / "b.json"; tmp.write_text(json.dumps(b)); v = SV.State(ROOT, tmp).verify()
    assert [p["name"] for p in v["problems"]] == ["juris"] and v["problems"][0]["status"] == "CHANGED"

@t
def keyword_search_returns_cited_pages_and_states_missing_evidence_clearly():
    with Srv() as s:
        st, d = s.json("/api/search?jurisdiction=Palm%20Beach&q=heliport%20setback%20property%20line"); assert st == 200 and d["state"] == "ok" and d["kind"] == "live_keyword_search_no_ai"
        assert 1 <= len(d["results"]) <= 5 and all(r["doc_id"] == "pbc_article4" and 1 <= r["page"] <= 207 and r["snippet"] for r in d["results"]) and "not an AI answer" in d["message"]
        assert 135 in [r["page"] for r in s.json("/api/search?jurisdiction=Palm%20Beach&q=vertiport%20definition")[1]["results"]]
        for j in ("Lakeland", "Orlando"):
            d = s.json(f"/api/search?jurisdiction={j}&q=heliport")[1]; assert d["state"] == "no_documents_captured" and d["results"] == [] and "gap in the knowledge base" in d["message"]
        assert s.json("/api/search?jurisdiction=Palm%20Beach&q=zzzqqxx")[1]["state"] == "no_matching_pages"
        assert s.json("/api/search?jurisdiction=Palm%20Beach&q=the%20of%20and")[1]["state"] == "query_too_generic"

@t
def inputs_are_validated():
    with Srv() as s:
        for path in ("/api/search?jurisdiction=Palm%20Beach&q=a", "/api/search?jurisdiction=Palm%20Beach&q=" + "x" * 301, "/api/search?jurisdiction=Miami&q=heliport", "/api/search?q=heliport",
                     "/api/page?doc=pbc_article4&page=abc", "/api/page?doc=../x&page=1", "/api/page?doc=pbc_article4&page=99999", "/api/page"):
            assert s.get(path)[0] == 400, path
        assert s.get("/api/page?doc=pbc_article4&page=999")[0] == 404
        st, d = s.json("/api/page?doc=pbc_article4&page=135"); assert st == 200 and "Heliport or Vertiport" in d["text"]
        assert s.get("/api/search?jurisdiction=Palm%20Beach&q=%3Cscript%3Ealert(1)%3C%2Fscript%3E")[0] == 200       # odd characters are inert (the page renders text only)

@t
def server_is_read_only_host_checked_and_traversal_safe_with_security_headers():
    with Srv() as s:
        for m in ("POST", "PUT", "DELETE", "PATCH"): assert s.get("/api/search", method=m)[0] == 405, m
        assert s.get("/api/health", host="evil.example.com")[0] == 403 and s.get("/api/health", host="127.0.0.1.evil.com")[0] == 403
        for p in ("/captured/../../etc/passwd", "/captured/other.pdf", "/static/../server.py", "/aerocivic/server.py", "/results/run_C.json", "/%2e%2e/README.md"): assert s.get(p)[0] == 404, p
        st, h, b = s.get("/"); assert st == 200 and b.startswith(b"<!DOCTYPE html>") and "default-src 'self'" in h["Content-Security-Policy"] and h["X-Content-Type-Options"] == "nosniff" and h["Cache-Control"] == "no-store"
        st, h, b = s.get("/captured/pbc_article4.pdf"); assert st == 200 and b[:4] == b"%PDF" and h["Content-Type"] == "application/pdf" and int(h["Content-Length"]) == len(b)

@t
def secrets_are_never_read_stored_or_sent():
    with Srv() as s:
        for p in ("/", "/api/health", "/api/bundle", "/api/live", "/api/verify", "/api/search?jurisdiction=Palm%20Beach&q=heliport", "/api/page?doc=pbc_article4&page=1", "/nope"):
            assert SECRET.encode() not in s.get(p)[2] and b"sk-or" not in s.get(p)[2], p
    for f in (HERE / "server.py", HERE / "build_data.py", HERE / "static" / "index.html", BUNDLE):
        txt = f.read_text(encoding="utf-8"); assert "sk-or" not in txt, f.name
    code = "\n".join(l for l in (HERE / "server.py").read_text().splitlines() if not l.strip().startswith(("#", '"""')))
    assert not re.search(r"environ[^\n]*OPENROUTER|getenv\([^)]*OPENROUTER", code + (HERE / "build_data.py").read_text()), "the app must not read the API key"
    assert re.findall(r"os\.environ\.get\(\"([A-Z_]+)\"", code) == ["AEROCIVIC_ALLOWED_HOSTS"]

@t
def app_is_offline_stdlib_only_and_refuses_unsafe_start():
    for f in ("server.py", "build_data.py"):
        src = (HERE / f).read_text(); assert not re.search(r"^\s*(import|from)\s+(urllib\.request|requests|httpx|socket|openai|anthropic)\b", src, re.M), f
    imports = set(re.findall(r"^(?:import|from)\s+([a-z_]+)", (HERE / "server.py").read_text(), re.M)); assert imports <= {"argparse", "hashlib", "json", "math", "os", "re", "sys", "time", "http", "pathlib", "urllib"}, imports
    try: SV.main(["--host", "0.0.0.0"]); raise AssertionError
    except SystemExit as e: assert "non-loopback" in str(e)
    try: SV.main(["--bundle", "/nonexistent/bundle.json"]); raise AssertionError
    except SystemExit as e: assert "build_data.py" in str(e)

@t
def bundle_is_reproducible_from_the_stored_artifacts_without_touching_them():
    before = {k: hashlib.sha256((ROOT / v).read_bytes()).hexdigest() for k, v in BD.SRC.items() if (ROOT / v).exists()}
    out = Path(tempfile.mkdtemp()) / "b.json"; p = subprocess.run([sys.executable, "-I", str(HERE / "build_data.py"), "--out", str(out)], capture_output=True, text=True, cwd=ROOT); assert p.returncode == 0, p.stderr[-400:]
    a, b = json.loads(out.read_text()), bundle(); a.pop("built_at"); b.pop("built_at"); assert a == b, "shipped bundle differs from a rebuild"
    assert before == {k: hashlib.sha256((ROOT / v).read_bytes()).hexdigest() for k, v in BD.SRC.items() if (ROOT / v).exists()}
    p = subprocess.run([sys.executable, "-I", str(HERE / "build_data.py"), "--out", str(out)], capture_output=True, text=True, cwd=ROOT); assert p.returncode != 0 and "--force" in (p.stderr + p.stdout)
    e2 = Path(tempfile.mkdtemp()) / "legacy.json"; e2.write_text((ROOT / BD.SRC["run_C2"]).read_text())
    p = subprocess.run([sys.executable, "-I", str(HERE / "build_data.py"), "--out", str(out) + "2", "--e2", str(e2)], capture_output=True, text=True, cwd=ROOT); assert p.returncode != 0 and "E-v2" in (p.stderr + p.stdout)

NODE = ["node", str(HERE / "dom_smoke.js"), str(HERE / "static" / "index.html"), str(BUNDLE)]
@t
def every_view_renders_from_the_saved_bundle_with_honest_states():
    p = subprocess.run(NODE, capture_output=True, text=True); assert p.returncode == 0, p.stderr[-500:]; v = json.loads(p.stdout)
    assert len(v) == 12 and all("[object" not in x and "undefined" not in x and "NaN" not in x for x in v.values()), [k for k, x in v.items() if "[object" in x or "undefined" in x]
    assert "No evidence available for Lakeland" in v["workspace_lakeland"] and "gap in the knowledge base" in v["workspace_lakeland"]
    assert "Did not finish: the answer was cut off" in v["workspace_q_truncated"] and "Did not finish: the answer was cut off" in v["review_truncated"]
    assert "Finished: answer produced" in v["workspace_q_answered"] and "facility designed to accommodate helicopter operations" in v["review_answered"] and "Not reviewed by a human" in v["workspace_q_answered"]
    assert "INCOMPLETE: 3 of 10" in v["lab"] and "Not run yet" in v["lab"] and "no gold labels" in v["lab"] and "Saved real run" in v["lab"]
    assert "Not ingested" in v["kb"] and "Verify hashes now" in v["kb"] and "Technical guidance" in v["kb"] and "Research literature" in v["kb"]
    assert "Pick a Palm Beach question" in v["review_none"] and "Live AI: OFF" in v["kb"] and "No compliance determinations" in v["lab"]
    assert "does not decide whether a project complies" in v["workspace_none"] and "not sites" in v["workspace_none"]

@t
def three_demo_scenarios_rest_on_real_saved_data_and_state_their_caveats():
    b = bundle(); sc = {x["id"]: x for x in b["demo_scenarios"]}; assert list(sc) == ["S1", "S2", "S3"] and all(x["caveat"] for x in sc.values())
    r = b["results"]["PBC-01"]; assert sc["S1"]["qid"] == "PBC-01" and r["C2"]["exec_status"] == "answered" and r["C1"]["label"] == "Found" and r["C1"]["citations"][0]["page"] == 135
    r = b["results"]["PBC-04"]; assert sc["S2"]["qid"] == "PBC-04" and r["C1"]["label"] == "Found" and len(r["C1"]["citations"]) >= 3 and any("1,000 feet" in c["quote"] for c in r["C1"]["citations"])
    assert r["C2"]["exec_status"] == "truncated" and "did not finish" in sc["S2"]["caveat"].lower()
    r = b["results"]["PBC-07"]; assert sc["S3"]["qid"] == "PBC-07" and r["C1"]["citations"] == [] and r["C2"]["exec_status"] == "abstained" and "not proof" in sc["S3"]["caveat"].lower()
    assert next(j for j in b["jurisdictions"] if j["name"] == "Lakeland")["status"] == "none"

@t
def roadmap_items_are_marked_proposed_and_separate_what_exists_from_what_is_next():
    rm = bundle()["roadmap"]; assert {x["id"] for x in rm} == {"R1", "R2", "R3", "R4", "R5"} and all(x["status"] == "proposed" and x["exists_today"] and x["next_steps"] for x in rm)
    assert {"Florida-wide document ingestion", "Regulatory versioning", "Geospatial integration", "Professional human review"} <= {x["title"] for x in rm}
    assert "No parcel, zoning or airspace data" in next(x for x in rm if x["id"] == "R3")["exists_today"]

@t
def evidence_brief_contains_quotes_provenance_and_the_not_a_determination_notice():
    v = json.loads(subprocess.run(NODE, capture_output=True, text=True).stdout)
    a, c = v["brief_PBC01"], v["brief_PBC03"]
    assert "facility designed to accommodate helicopter operations" in a and "page 135" in a and "3fc0558093bac761" in a and "not a compliance determination" in a and "Not reviewed by a human" in a
    assert "Supplement No. 32" in a and "https://pbc.gov/uldc/pdf/Article4.pdf" in a and "Did not finish: the answer was cut off" in c and "C-v0.1" in c
    assert not re.search(r"\b(approved site|suitable site|complies with)\b", a + c, re.I)

@t
def page_basics_for_accessibility_responsiveness_and_offline_use():
    html = (HERE / "static" / "index.html").read_text(encoding="utf-8")
    assert '<html lang="en">' in html and 'name="viewport"' in html and 'class="skip"' in html and 'aria-label="Modules"' in html and "prefers-reduced-motion" in html and "focus-visible" in html and "@media(max-width" in html
    assert 'role="img"' in html and 'role="status"' in html or "role:\"status\"" in html
    assert not re.search(r'(src|href)=["\']https?://', html) and not re.search(r"https?://(?!www\.w3\.org)", re.sub(r"<!--.*?-->", "", html)), "no external resources: the page must work offline"
    assert "innerHTML" not in html and "document.write" not in html and "eval(" not in html, "text only; no HTML injection"

@t
def frozen_research_artifacts_and_historical_outputs_are_unchanged():
    for fz in ("FROZEN_HASHES.txt", "FROZEN_C2_PREREG.txt", "FROZEN_C2E_EXEC.txt"):
        for line in (ROOT / fz).read_text().splitlines():
            if len(line.split()) >= 2 and re.fullmatch(r"[0-9a-f]{64}", line.split()[0]):
                h, rel = line.split(None, 1); assert hashlib.sha256((ROOT / rel.strip().lstrip("*")).read_bytes()).hexdigest() == h, (fz, rel)
    for rel, pre in (("results/c2/run_C2_dev10_google_gemini-2.5-flash.json", "50645a65"), ("results/annotations_run1.xlsx", "99ab92b4df3bb523")):
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest().startswith(pre), rel

if __name__ == "__main__":
    fails = 0
    for f in TESTS:
        try: f(); print("PASS ", f.__name__)
        except Exception as e:
            fails += 1; print("FAIL ", f.__name__, "->", repr(e)[:300]); traceback.print_exc(limit=3)
    print(f"\n{len(TESTS) - fails}/{len(TESTS)} D9 tests passed (local server on loopback, saved artifacts, NO network, NO model call; NOT results)")
    sys.exit(1 if fails else 0)

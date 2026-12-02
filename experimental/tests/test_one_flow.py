import os
"""One-flow integration tests: lab investigation + calculations + scenario + decision findings -> guarded Gemini synthesis -> validated points.
ALL OFFLINE: the Vertex call is a scripted fake, the quota store is a temp file. No network, no credentials, no model, no spend. Model outputs here are SYNTHETIC test data, not results."""
import io, json, re, sys, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
import live as LIVE
import server as PROD
from lab import answer as AN
LAB = L.Lab(); ST = LAB.state
PB = dict(question="What setback and FAA or FDOT requirements apply to a heliport?", jurisdiction="Palm Beach", assumptions=dict(pads=4, charging_units=8, terminal=True), before=dict(pads=2, charging_units=4))
SUN = dict(question="What could delay a 4-pad vertiport near SunTrax, and who should we coordinate with first?", assumptions=dict(pads=4, charging_units=8, terminal=True))
TOKEN = "ya29" + ".FAKE_TOKEN_DO_NOT_LEAK"
def words_around(text, needle, before=4, after=6):
    t = " ".join(text.split()); i = t.index(needle); w = t[:i].split(); a = t[i:].split()
    return " ".join(w[-before:] + a[:after + len(needle.split())])
def page135(): return ST.page[("pbc_article4", 135)]
def http_err(code, body=b'{"error":"x"}'): return urllib.error.HTTPError("https://x", code, "m", {}, io.BytesIO(body))
def model_resp(points, usage=dict(prompt_tokens=3500, completion_tokens=400)): return dict(choices=[dict(message=dict(content=json.dumps(dict(points=points))), finish_reason="stop")], usage=dict(usage), model="google/gemini-3.5-flash-lite")
class Rig:
    def __init__(self, script=None, fn=None, env=None):
        self.calls, self.script, self.fn, self.t = [], list(script or []), fn, [1_800_000_000.0]
        e = {"AEROCIVIC_LIVE": "1", "VERTEX_PROJECT": "demo-project", "AEROCIVIC_STORE": "file:" + tempfile.mkdtemp(), "VERTEX_MODEL": "gemini-3.5-flash-lite", "PRICE_IN_PER_M": "0.30", "PRICE_OUT_PER_M": "2.50"}; e.update(env or {})
        self.cfg = LIVE.Config(e); self.tokens = LIVE.TokenProvider(env={"VERTEX_ACCESS_TOKEN": TOKEN})
        self.an = LIVE.Analyzer(ST, self.cfg, tokens=self.tokens, now=lambda: self.t[0], post=self._post)
        orig = self.an.factory
        def fac(m):
            c = orig(m); c._sleep = lambda s: None; return c
        self.an.factory = fac
        self.lab = L.Lab(); self.lab._an = self.an
    def _post(self, url, body, token):
        self.calls.append(dict(url=url, body=body, token=token)); x = self.fn(body) if self.fn else self.script.pop(0)
        if isinstance(x, BaseException): raise x
        return x
    def ask(self, p, ip="203.0.113.9"): return self.lab.answer(p, ip)

class Mapping(unittest.TestCase):
    def test_lab_uses_the_public_corpus_object_and_ids(self):
        pub = PROD.State(ROOT, ROOT / "aerocivic/data/bundle.json")
        # the lab corpus is a SUPERSET: every public page exists in the lab with identical text; the extra lab-only documents are listed explicitly
        self.assertTrue(set(pub.page) <= set(ST.page)); self.assertTrue(len(pub.page) > 100)
        for k in pub.page: self.assertEqual(ST.page[k], pub.page[k])
        self.assertEqual({d for d, _ in ST.page} - {d for d, _ in pub.page}, {"faa_eb105a", "fdot_business_plan", "fdot_landuse_guidebook", "lakeland_ch14_aviation", "nasa_vertiport_considerations"})
    def test_every_evidence_page_the_lab_returns_exists_in_the_public_corpus_with_the_same_text(self):
        pub = PROD.State(ROOT, ROOT / "aerocivic/data/bundle.json")
        for q in ("heliport setback requirements", "vertiport definition", "what approval applies to a heliport accessory to a park", "noise provisions aviation facility", "FAA and FDOT requirements for landing facilities"):
            r = LAB.investigate(dict(question=q, jurisdiction="Palm Beach"))
            for e in r["evidence_pages"]: self.assertEqual(ST.page[(e["doc_id"], e["page"])], pub.page[(e["doc_id"], e["page"])])

class SunTrax(unittest.TestCase):
    def test_suntrax_is_accessible_and_the_evidence_gap_is_explicit(self):
        r = AN.build(LAB, SUN)
        self.assertEqual(r["status"], "evidence_gap"); self.assertEqual(r["scenario"]["jurisdiction"], "Polk County"); self.assertIn("SunTrax", r["scenario"]["location_basis"])
        self.assertEqual(r["investigation"]["evidence_pages"], []); self.assertIn("no_documents_captured", [g["code"] for g in r["investigation"]["gaps"]])
        self.assertTrue({"nearest_facilities", "development_findings"} <= set(r["investigation"]["tools_run"])); self.assertTrue(r["decision"]["coordination"]["action_count"] > 0)
        self.assertEqual(r["synthesis"]["status"], "disabled"); self.assertTrue(r["determination"].startswith("none"))
    def test_gemini_is_told_to_state_the_gap_and_receives_the_tool_results(self):
        seen = {}
        AN.build(LAB, SUN, lambda prompt: seen.setdefault("p", prompt) and dict(ok=False, reason="x", message="x"))
        p = seen["p"]; self.assertIn("evidence_gap", p); self.assertIn("nearest_facilities", p); self.assertIn("no_documents_captured", p); self.assertIn("no regulatory text was captured", p)

class PalmBeach(unittest.TestCase):
    def test_actual_results_reach_the_model(self):
        seen = {}
        r = AN.build(LAB, PB, lambda prompt: seen.setdefault("p", prompt) and dict(ok=False, reason="x", message="x")); p = seen["p"]
        self.assertEqual(r["status"], "evidence_found"); self.assertIn(("pbc_article4", 135), [(e["doc_id"], e["page"]) for e in r["investigation"]["evidence_pages"]])
        self.assertIn(" ".join(page135().split())[:80], p)                                  # real page text, not only an id
        for needle in ("charging_units", "energy_plan", "decision_impact", "design-criteria", "total_peak_kw"): self.assertIn(needle, p)
        self.assertEqual(r["engineering"]["energy"]["peak"]["total_peak_kw"], 2800.0); self.assertEqual(r["engineering"]["energy"]["inputs"]["chargers"], 8)
    def test_scenario_change_propagates_to_calculation_findings_and_prompt(self):
        prompts = []
        a = AN.build(LAB, dict(PB, assumptions=dict(pads=4, charging_units=8, terminal=True)), lambda pr: prompts.append(pr) or dict(ok=False, reason="x", message="x"))
        b = AN.build(LAB, dict(PB, assumptions=dict(pads=2, charging_units=4, terminal=False), before=dict(pads=4, charging_units=8, terminal=True)), lambda pr: prompts.append(pr) or dict(ok=False, reason="x", message="x"))
        self.assertEqual(a["engineering"]["energy"]["peak"]["total_peak_kw"], 2800.0); self.assertEqual(b["engineering"]["energy"]["peak"]["total_peak_kw"], 1400.0)
        ka = {c["key"]: (c["from_"], c["to"]) for c in a["decision"]["impact"]["changed"]}; kb = {c["key"]: (c["from_"], c["to"]) for c in b["decision"]["impact"]["changed"]}
        self.assertEqual(ka["pads"], (2, 4)); self.assertEqual(kb["pads"], (4, 2)); self.assertNotEqual(prompts[0], prompts[1]); self.assertIn("1400", prompts[1])
    def test_unfamiliar_questions_do_not_crash_and_never_fabricate(self):
        for q in ("Does the airport nearby have a noise abatement procedure for night helicopter flights?", "Who pays for the transformer upgrade?", "What about drones over the lake?", "zzzz qqqq xxxx"):
            r = AN.build(LAB, dict(question=q, jurisdiction="Palm Beach")); self.assertIn(r["status"], ("evidence_found", "evidence_gap")); self.assertEqual(r["synthesis"]["status"], "disabled"); self.assertTrue(r["determination"].startswith("none"))
    def test_unknown_jurisdiction_without_location_is_an_honest_gap_and_bad_input_is_rejected(self):
        r = AN.build(LAB, dict(question="setbacks for a vertiport", jurisdiction="Atlantis")); self.assertEqual(r["status"], "evidence_gap"); self.assertIn("Palm Beach", r["covered_jurisdictions"])
        self.assertEqual(AN.build(LAB, dict(question="x", surprise=1))["status"], "invalid_request"); self.assertEqual(AN.build(LAB, dict(question="", jurisdiction="Palm Beach"))["status"], "invalid_request")

class OfficialGuidance(unittest.TestCase):
    def prompt_json(self, p):
        return json.loads(p.split("RESULTS (JSON): ", 1)[1])
    def test_faa_and_fdot_questions_retrieve_federal_and_state_documents_not_only_local_code(self):
        r = AN.build(LAB, dict(question="What does EB 105A say about touchdown and liftoff area dimensions?", jurisdiction="Palm Beach")); self.assertIn("faa_eb105a", {e["doc_id"] for e in r["investigation"]["official_pages"]})
        r = AN.build(LAB, dict(question="What is FDOT's planning baseline for vertiport charging power?", jurisdiction="Palm Beach")); self.assertTrue({e["doc_id"] for e in r["investigation"]["official_pages"]} & {"fdot_business_plan", "fdot_landuse_guidebook"})
        for e in r["investigation"]["official_pages"]: self.assertIn(e["scope"], ("federal", "state"))
    def test_state_question_in_an_uncovered_city_keeps_the_local_gap_but_shows_guidance(self):
        r = AN.build(LAB, dict(question="Which state agency reviews site approval for a vertiport in Florida?", jurisdiction="Orlando")); self.assertEqual(r["status"], "evidence_gap"); self.assertEqual(r["investigation"]["evidence_pages"], []); self.assertTrue(r["investigation"]["official_pages"])
        self.assertTrue(any("guidance" in str(i.get("text")) for s in r["passport"]["sections"] for i in s["items"] if s["name"] == "Regulatory evidence")); self.assertIn("No LOCAL code text", r["passport"]["markdown"])
    def test_prompt_is_never_cut_mid_json_for_any_question_type(self):
        for q in (PB, SUN, dict(question="What does EB 105A say about touchdown dimensions?", jurisdiction="Palm Beach", assumptions=dict(pads=4, charging_units=8), before=dict(pads=1, charging_units=2))):
            seen = {}; AN.build(LAB, q, lambda pr: seen.setdefault("p", pr) and dict(ok=False, reason="x", message="x")); d = self.prompt_json(seen["p"])
            self.assertIn("coordination", d); self.assertIn("energy_plan", d); self.assertIn("official_guidance_pages", d["investigation"]); self.assertLessEqual(len(seen["p"].split("RESULTS (JSON): ", 1)[1]), 14000)
    def test_model_page_cite_to_a_federal_document_validates_against_that_document(self):
        txt = " ".join(ST.page[("faa_eb105a", 17)].split()); q = " ".join(txt.split()[10:18])
        r = AN.validate_points([dict(stakeholder="faa", text="EB 105A page 17 is a guidance page to read in full.", cites=[dict(kind="page", doc_id="faa_eb105a", page=17, quote=q)])], LAB.ctx, {}, dict(assumptions={}, question="q"))
        self.assertEqual(len(r["valid_points"]), 1, r["dropped"])

class Validation(unittest.TestCase):
    def points(self, items): return AN.validate_points(items, LAB.ctx, {"energy_plan": dict(peak=dict(total_peak_kw=2800.0)), "decision_impact": dict(finding_count=5)}, dict(assumptions=dict(pads=4, charging_units=8), question="q"))
    def test_valid_and_invalid_points(self):
        q50 = words_around(page135(), "50 feet"); good = dict(stakeholder="local", text="Section text on aviation-related uses sets a 50 feet setback figure to read in full.", cites=[dict(kind="page", doc_id="pbc_article4", page=135, quote=q50)])
        bad_num = dict(good, text="The setback is 75 feet from the property line.")
        energy_ok = dict(stakeholder="fdot", text="Estimated peak demand is about 2,800 kW under the stated charger assumptions.", cites=[dict(kind="tool", tool="energy_plan", value=2800.0)])
        energy_mw = dict(stakeholder="fdot", text="That is roughly 2.8 MW, an estimate under stated assumptions.", cites=[dict(kind="tool", tool="energy_plan", value=2800.0)])
        energy_bad = dict(stakeholder="fdot", text="Estimated peak demand is about 3,100 kW.", cites=[dict(kind="tool", tool="energy_plan", value=2800.0)])
        tool_fake = dict(stakeholder="fdot", text="Peak is an estimate.", cites=[dict(kind="tool", tool="energy_plan", value=9999)])
        det = dict(good, text="The 50 feet setback means the project is compliant with the code.")
        fake_page = dict(good, cites=[dict(kind="page", doc_id="pbc_article4", page=9999, quote="anything")]); fake_quote = dict(good, cites=[dict(kind="page", doc_id="pbc_article4", page=135, quote="purple elephants require hangars")])
        nocite = dict(stakeholder="faa", text="Ask the FAA about airspace notice.", cites=[])
        r = self.points([good, bad_num, energy_ok, energy_mw, energy_bad, tool_fake, det, fake_page, fake_quote, nocite])
        kept = [p["text"][:20] for p in r["valid_points"]]
        self.assertEqual(len(r["valid_points"]), 3, r["dropped"]); self.assertEqual(len(r["dropped"]), 7)
        reasons = " | ".join(d["reason"] for d in r["dropped"]); self.assertIn("number not traceable", reasons); self.assertIn("determination", reasons); self.assertIn("page not in corpus", reasons); self.assertIn("quote not found", reasons); self.assertIn("tool value", reasons); self.assertIn("no citation", reasons)
        self.assertEqual(r["semantic_entailment"], "not_checked"); self.assertFalse(r["human_reviewed"])

class GuardedFlow(unittest.TestCase):
    """These tests pin the SYNTHESIS call contract (one guarded call, shared ledger, per-visitor limit). Gemini-driven tool choice is tested in test_live_integration, so it is switched off here to keep each count about synthesis only."""
    def setUp(self): self._old = os.environ.get("LAB_LLM_PLANNER"); os.environ["LAB_LLM_PLANNER"] = "0"
    def tearDown(self):
        if self._old is None: os.environ.pop("LAB_LLM_PLANNER", None)
        else: os.environ["LAB_LLM_PLANNER"] = self._old
    def good_points(self):
        q50 = words_around(page135(), "50 feet")
        return [dict(stakeholder="local", text="Article 4 aviation standards on page 135 include a 50 feet setback item; read the full provision before relying on it.", cites=[dict(kind="page", doc_id="pbc_article4", page=135, quote=q50)]),
                dict(stakeholder="fdot", text="Peak charging plus other load is an estimate of about 2,800 kW for the stated 8 chargers; utility capacity is unknown.", cites=[dict(kind="tool", tool="energy_plan", value=2800.0)])]
    def test_live_synthesis_goes_through_the_shared_ledger_and_is_validated(self):
        g = Rig(fn=lambda b: model_resp(self.good_points()))
        r = g.ask(PB)
        s = r["synthesis"]; self.assertEqual(s["status"], "live_generated", s); self.assertEqual(len(s["valid_points"]), 2, s["dropped"]); self.assertEqual(len(g.calls), 1)
        c = g.calls[0]; self.assertNotIn("response_format", c["body"]); self.assertEqual(c["body"]["model"], "google/gemini-3.5-flash-lite"); self.assertIn("RESULTS (JSON)", c["body"]["messages"][0]["content"])
        led = g.an.ledger.read(); self.assertEqual(led["requests"], 1); self.assertTrue(0 < led["spent_upper_usd"] < 0.02); self.assertEqual(s["cost_upper_bound_usd"], led["spent_upper_usd"])
        self.assertNotIn(TOKEN, json.dumps(r)); self.assertEqual(r["status"], "evidence_found")
    def test_invented_numbers_from_the_model_are_dropped_not_shown(self):
        pts = self.good_points(); pts[0]["text"] = "Page 135 sets a 75 feet setback for heliports."
        r = Rig(fn=lambda b: model_resp(pts)).ask(PB); self.assertEqual(len(r["synthesis"]["valid_points"]), 1); self.assertIn("number not traceable", r["synthesis"]["dropped"][0]["reason"])
    def test_garbage_model_output_leaves_the_deterministic_answer_intact(self):
        g = Rig(fn=lambda b: dict(choices=[dict(message=dict(content="not json at all"), finish_reason="stop")], usage=dict(prompt_tokens=100, completion_tokens=5), model="m")); r = g.ask(PB)
        self.assertEqual(r["synthesis"]["valid_points"], []); self.assertIn("unparseable", r["synthesis"]["dropped"][0]["reason"]); self.assertEqual(r["status"], "evidence_found"); self.assertTrue(r["investigation"]["evidence_pages"])
    def test_billing_403_gives_an_honest_unavailable_state_releases_budget_and_pauses(self):
        g = Rig(script=[http_err(403, b'{"error":{"code":403,"status":"PERMISSION_DENIED","message":"Access requires an eligible paid billing account"}}')]); r = g.ask(PB)
        self.assertEqual(r["synthesis"]["status"], "unavailable"); self.assertIn("deterministic results", r["synthesis"]["notice"]); self.assertEqual(r["status"], "evidence_found"); self.assertTrue(r["engineering"]["energy"])
        self.assertEqual(g.an.ledger.read()["spent_upper_usd"], 0.0); self.assertTrue(g.an.ledger.breaker_open()[0])
        r2 = g.ask(PB); self.assertEqual(r2["synthesis"]["reason"], "provider_paused"); self.assertEqual(len(g.calls), 1)
    def test_kill_switch_means_no_model_call_at_all(self):
        g = Rig(env={"AEROCIVIC_LIVE": "0"}); r = g.ask(PB); self.assertEqual(r["synthesis"]["status"], "disabled"); self.assertEqual(g.calls, []); self.assertEqual(r["status"], "evidence_found")
    def test_per_visitor_limit_applies_to_the_one_flow_path(self):
        g = Rig(fn=lambda b: model_resp(self.good_points()), env={"LIVE_CLIENT_HOURLY": "1", "LIVE_CLIENT_DAILY": "5"})
        self.assertEqual(g.ask(PB)["synthesis"]["status"], "live_generated"); r2 = g.ask(PB); self.assertEqual(r2["synthesis"]["reason"], "visitor_hourly_limit"); self.assertEqual(len(g.calls), 1)
        self.assertEqual(g.ask(PB, ip="198.51.100.5")["synthesis"]["status"], "live_generated")
    def test_daily_budget_cap_applies(self):
        g = Rig(fn=lambda b: model_resp(self.good_points()), env={"LIVE_DAILY_USD": "0.01"}); r = g.ask(PB)
        self.assertIn(r["synthesis"]["status"], ("unavailable", "live_generated"))
        if r["synthesis"]["status"] == "live_generated": self.assertLessEqual(g.an.ledger.read()["spent_upper_usd"], 0.01 + 1e-9)

class Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = ThreadingHTTPServer(("127.0.0.1", 0), L.handler(L.Lab(), {"127.0.0.1", "localhost"})); cls.srv.daemon_threads = True; cls.port = cls.srv.server_address[1]
        cls.th = threading.Thread(target=cls.srv.serve_forever, daemon=True); cls.th.start()
    @classmethod
    def tearDownClass(cls):
        # exception-safe: stop the loop, wait for the thread, then close the listening socket (shutdown() alone leaves the fd open -> ResourceWarning)
        try: cls.srv.shutdown()
        finally:
            try: cls.th.join(5)
            finally: cls.srv.server_close()
        assert not cls.th.is_alive(), "server thread did not stop"
    def post(self, body):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/lab/answer", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=20) as x: return x.status, json.loads(x.read())
        except urllib.error.HTTPError as e:
            try: return e.code, json.loads(e.read() or b"{}")
            finally: e.close()
    def test_endpoint_returns_the_deterministic_answer_with_no_model(self):
        c, d = self.post(dict(question=PB["question"], jurisdiction="Palm Beach", assumptions=PB["assumptions"])); self.assertEqual(c, 200); self.assertEqual(d["kind"], "lab_answer"); self.assertEqual(d["synthesis"]["status"], "disabled")
        c, d = self.post(SUN); self.assertEqual(c, 200); self.assertEqual(d["status"], "evidence_gap")
    def test_bad_requests_are_rejected_cleanly(self):
        c, d = self.post(dict(question="x" * 801, jurisdiction="Palm Beach")); self.assertIn(c, (200, 400)); self.assertNotEqual(d.get("status"), "evidence_found")
if __name__ == "__main__": unittest.main(verbosity=1)

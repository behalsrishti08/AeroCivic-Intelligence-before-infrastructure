import unittest
from experimental.lab.planner import HeuristicPlanner
def view(q, loc=True, obs=()):
    return dict(question=q, jurisdiction="Florida", step=1, observations=list(obs),
                context=dict(location=dict(lat=28.0, lon=-81.9)) if loc else {})
def first_tools(q, loc=True):
    p = HeuristicPlanner(); obs = []; out = []
    for _ in range(3):
        d = p(view(q, loc, obs)); out.append(d["tool"]); obs.append(dict(tool=d["tool"], args=d["args"], result={"state": "ok", "results": [], "terms": []}))
    return out
class Routes(unittest.TestCase):
    def test_height_questions_use_obstacles(self):
        for q in ("how tall can a structure be here", "is notice required for this building"):
            self.assertIn("obstacles_near", first_tools(q))
    def test_fdot_roads_route_to_fdot_sources(self):
        self.assertIn("official_sources", first_tools("what about traffic and interchange access", loc=False))
        d = HeuristicPlanner()(view("road access and ramps", loc=False)); self.assertEqual(d["args"]["stakeholder"], "fdot")
    def test_search_query_is_keywords(self):
        d = HeuristicPlanner()(view("what is the definition of a vertiport", loc=False))
        self.assertEqual(d["tool"], "search_pages"); self.assertNotIn("what is the", d["args"]["query"]); self.assertIn("vertiport", d["args"]["query"])
import re, pathlib
JS = (pathlib.Path(__file__).resolve().parents[1] / "web" / "journey.js").read_text()
def purpose_questions():
    blk = JS[JS.index("const PURPOSE = {"):JS.index("const ps = document")]
    return re.findall(r'"([A-Z][^"]*\?)"', blk)
class PurposeQuestions(unittest.TestCase):
    def test_every_welcome_purpose_question_reaches_a_real_capability(self):
        qs = purpose_questions(); self.assertEqual(len(qs), 12)
        generic = {"search_pages", "finish", "list_xrefs", "topic_terms"}
        for q in qs:
            tools = first_tools(q, loc=bool(re.search(r"airport|tall", q))); specialist = [t for t in tools if t not in generic]
            doc_question = bool(re.search(r"guidance|guidebook", q))
            self.assertTrue(specialist or doc_question, (q, tools))
            if doc_question:
                d = HeuristicPlanner()(view(q, loc=False)); self.assertEqual(d["tool"], "search_pages"); self.assertTrue(re.search(r"guidance|guidebook", d["args"]["query"].lower()), d["args"]["query"])
if __name__ == "__main__": unittest.main()

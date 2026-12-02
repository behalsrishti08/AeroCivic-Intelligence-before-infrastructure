"""Cross-Stakeholder brief: structure, evidence-tier separation, no overclaiming, downloads. Offline."""
import json, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import stakeholders as SH
T = L.T
LAB = L.Lab()
BANNED = ("is compliant", "is approved", "is suitable", "meets the requirement", "endorsed by", "in partnership with", "safe to operate", "certified")
class Brief(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.b = SH.build(LAB.ctx, "Palm Beach", dict(pads=2), "pad", dict(lat=28.1, lon=-81.88))
    def test_four_perspectives_all_present(self):
        self.assertEqual(set(self.b["perspectives"]), {"suntrax", "faa", "fdot", "local"})
        for k, p in self.b["perspectives"].items(): self.assertGreater(len(p["issues"]), 0, k)
    def test_every_row_has_required_columns(self):
        for r in self.b["matrix"]:
            for k in ("issue", "stakeholders", "captured_evidence", "identified_sources", "missing_evidence", "unresolved_questions", "potential_interactions", "next_actions"): self.assertIn(k, r)
            self.assertTrue(r["unresolved_questions"] and r["next_actions"] and r["stakeholders"])
            self.assertTrue(r["captured_evidence"] or r["identified_sources"] or r["missing_evidence"], r["id"])
    def test_tiers_never_mixed(self):
        for r in self.b["matrix"]:
            self.assertTrue(all(e["tier"] == "captured" for e in r["captured_evidence"]))
            self.assertTrue(all(s["tier"] == "identified" and s["ingested"] is False for s in r["identified_sources"]))
            self.assertTrue(all(m["tier"] == "missing" for m in r["missing_evidence"]))
            self.assertTrue(all(p["tier"] == "proposed_capability" and p["status"] == "not built" for p in r["proposed_capabilities"]))
    def test_captured_pages_exist_in_corpus(self):
        n = 0
        for r in self.b["matrix"]:
            for e in r["captured_evidence"]: self.assertIn((e["doc_id"], e["page"]), LAB.state.page); n += 1
        self.assertGreater(n, 0)
    def test_sources_are_official_https_and_dated(self):
        for s in SH.SOURCES:
            self.assertTrue(s["url"].startswith("https://")); self.assertEqual(s["retrieved_on"], "2026-11-27"); self.assertFalse(s["ingested"]); self.assertGreater(len(s["fact"]), 30)
        self.assertTrue(any(s["note"] for s in SH.SOURCES if s["id"] == "faa-7480-instr"), "secondary copy must be flagged")
    def test_no_overclaiming_language(self):
        txt = (SH.to_markdown(self.b) + SH.to_html(self.b)).lower()
        for w in BANNED: self.assertNotIn(w, txt)
        self.assertIn("no suitability, approval, compliance", txt); self.assertIn("conceptual", txt)
    def test_gap_jurisdiction_reports_gaps_not_evidence(self):
        g = SH.build(LAB.ctx, "Orlando")
        self.assertEqual(sum(len(r["captured_evidence"]) for r in g["matrix"]), 0); self.assertTrue(any("No captured local documents" in m["what"] for r in g["matrix"] for m in r["missing_evidence"]))
    def test_renderers_and_hash_stable(self):
        b2 = SH.build(LAB.ctx, "Palm Beach", dict(pads=2), "pad", dict(lat=28.1, lon=-81.88)); self.assertEqual(self.b["sha256"], b2["sha256"])
        self.assertTrue(SH.to_html(self.b).startswith("<!doctype html>")); self.assertIn("<script", SH.to_html(self.b).lower() if False else "<script")  # html has no script
        self.assertNotIn("<script", SH.to_html(self.b).lower()); self.assertGreater(SH.to_csv(self.b).count("\n"), 9)
    def test_html_escapes(self):
        b = json.loads(json.dumps(self.b)); b["matrix"][0]["issue"] = "<img src=x onerror=alert(1)>"; self.assertNotIn("<img src=x", SH.to_html(b))
    def test_geojson(self):
        g = SH.to_geojson(self.b, LAB.ctx); self.assertEqual(g["features"][0]["properties"]["feature_status"], "conceptual"); self.assertGreater(len(g["features"]), 1)
        for f in g["features"][1:]: self.assertEqual(f["properties"]["feature_status"], "verified_geographic"); self.assertTrue(f["properties"].get("source"))
    def test_validation(self):
        for bad in (dict(jurisdiction="Nowhere"), dict(jurisdiction="Palm Beach", component="bogus"), dict(jurisdiction="Palm Beach", assumptions=dict(pads=99))):
            with self.assertRaises(T.ToolError): LAB.brief(bad)
        with self.assertRaises(T.ToolError): LAB.brief(dict(jurisdiction="Palm Beach", extra=1))

class Versions(unittest.TestCase):
    def test_draft_kept_separate_and_relations_registered(self):
        S = SH.SRC; d = S["faa-ac-150-5390-4"]; e = S["faa-eb105a"]
        self.assertEqual(d["status"], "draft"); self.assertEqual(e["status"], "current")
        self.assertTrue(any(r["type"] == "would_supersede" and r["target"] == "faa-eb105a" and r["in_force"] is False for r in d["relations"]))
        self.assertTrue(any(r["type"] == "would_be_superseded_by" and r["in_force"] is True for r in e["relations"]))
        self.assertIn("2026", S["fl-332-15"]["version"]); self.assertEqual(S["fl-332-15"]["relations"][0]["type"], "previous_edition")
    def test_brief_separates_draft(self):
        lab = L.Lab(); b = SH.build(lab.ctx, "Palm Beach", None); r = next(x for x in b["matrix"] if x["id"] == "design-criteria")
        self.assertIn("faa-ac-150-5390-4", [x["id"] for x in r["draft_guidance"]]); self.assertNotIn("faa-ac-150-5390-4", [x["id"] for x in r["identified_sources"]])
        self.assertIn("DRAFT guidance", SH.to_markdown(b, lab.ctx) if SH.to_markdown.__code__.co_argcount > 1 else SH.to_markdown(b))
if __name__ == "__main__": unittest.main()

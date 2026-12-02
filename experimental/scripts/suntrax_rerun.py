"""Offline re-run of the SunTrax 1->4 pad scenario and comparison with the originally generated brief (no model, no network).
  python3 experimental/scripts/suntrax_rerun.py [--original experimental/_incoming/aerocivic_suntrax_brief.md]
Writes experimental/results/suntrax_rerun_vs_original.json. Compares EVIDENCE COVERAGE and CITATION QUALITY counts only; it does not judge correctness."""
import argparse, json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
def original_counts(md):
    ev = [json.loads(m) for m in re.findall(r"Evidence before → after: (\{.*?\}) →", md)]
    return dict(issues=len(ev), local_pages_captured=sum(e["captured"] for e in ev), official_sources_captured=sum(e["official_captured"] for e in ev), official_sources_identified=sum(e["identified"] for e in ev),
                issues_flagged_sources_not_read=md.count("official sources identified but not read by the tool") // 2, excerpts=md.count("Supporting excerpts"), page_citations=len(re.findall(r"\bp\.\d+", md)), actions=len(re.findall(r"^- \[(?:standing|raised|potential)", md, re.M)), conflicts=md.count("- [documented]"), provenance_section="Where does this come from" in md)
def main(a=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--original", default=str(ROOT / "experimental/_incoming/aerocivic_suntrax_brief.md")); a = ap.parse_args(a); lab = L.Lab()
    loc = dict(lat=28.10376, lon=-81.88522); i = lab.impact(dict(jurisdiction="Polk County", location=loc, before=dict(pads=1), after=dict(pads=4)))["impact"]
    b = lab.brief(dict(jurisdiction="Polk County", location=loc, assumptions=dict(pads=4))); md = b["markdown"]; ev = [f["evidence"] if "evidence" in f else {} for f in i["findings"]]
    from lab import tools as T
    obs = T.run_tool(lab.ctx, "obstacles_near", dict(lat=loc["lat"], lon=loc["lon"], radius_m=3000))
    new = dict(issues=len(i["findings"]), official_sources_captured=sum(1 for f in i["findings"] for s in f["supports"] if s["kind"] == "official_source" and s.get("tier") == "captured"), local_pages_captured=sum(1 for f in i["findings"] for s in f["supports"] if s["kind"] == "local_code_page"),
               excerpts=len(b["evidence_excerpts"]), excerpt_scopes=sorted({e["scope"] for e in b["evidence_excerpts"]}), excerpt_pages=[(e["doc_id"], e["page"]) for e in b["evidence_excerpts"]], issues_flagged_sources_not_read=sum(1 for f in i["findings"] if "official sources identified but not read by the tool" in f["review_flags"]),
               issues_flagged_no_local_code=sum(1 for f in i["findings"] if any("no local-code pages" in x for x in f["review_flags"])), conflicts=len(i["conflicts"]), provenance_section="Where does this come from" in md or bool(b.get("provenance")), obstacle_records_within_3km=obs["count"], obstacle_vintage=obs["vintage"]["data_currency"])
    orig = original_counts(Path(a.original).read_text()) if Path(a.original).exists() else None
    out = dict(kind="suntrax_rerun_offline", scenario="Polk County, SunTrax point, pads 1 -> 4", original=orig, rerun=new,
               reading="Federal/state guidance pages are now read and excerpted with PDF page numbers; LOCAL CODE coverage is unchanged (Polk County has no captured pages), so no local-code finding can be made. Excerpts are retrieved text, not compliance findings.")
    (ROOT / "experimental/results/suntrax_rerun_vs_original.json").write_text(json.dumps(out, indent=1)); print(json.dumps(out, indent=1)); return 0
if __name__ == "__main__": sys.exit(main())

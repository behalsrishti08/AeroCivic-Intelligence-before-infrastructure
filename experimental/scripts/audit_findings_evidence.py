#!/usr/bin/env python3
"""Deterministic audit of the 11 development findings: for every corpus-backed citation (GB/BP/EB) the cited page must exist, and the claim's distinctive words must appear on it.
Output: a table on stdout (and --md PATH). Exit 1 if a cited page does not exist. Low word overlap is reported for HUMAN review; overlap is not proof of support."""
import sys, re, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import findings as F
DOC = {"GB": "fdot_landuse_guidebook", "BP": "fdot_business_plan", "EB": "faa_eb105a"}
STOP = set("the and for are that with from this have has not any its into than then also been were was their they them will would could should when which while about under over such each other more most only within without between upon may can one two per via".split())
def pages(where):
    out = []
    for a, b in re.findall(r"p{1,2}\.?\s*(\d+)(?:\s*[-–]\s*(\d+))?", where or ""): out += list(range(int(a), int(b or a) + 1))
    return out
def main(quiet=False):
    lab = L.Lab(); pk = lab.planning(dict(location=dict(lat=28.0395, lon=-81.9498), assumptions=dict(pads=2, charging_units=2, terminal=True)))["packet"]
    fs = F.build(pk)["findings"]; rows = []; bad = 0
    for f in fs:
        for e in f["evidence"]:
            if e["src"] not in DOC: continue
            doc = DOC[e["src"]]; pg = pages(e["where"]); words = {w for w in re.findall(r"[a-z]{5,}", e["says"].lower()) if w not in STOP}
            if not pg: rows.append((f["rank"], f["title"], e["src"], e["where"], "NO PAGE CITED", 0)); continue
            txt = " ".join(" ".join(lab.state.page.get((doc, p), "")).lower() if False else (lab.state.page.get((doc, p)) or "").lower() for p in pg)
            missing = [p for p in pg if (doc, p) not in lab.state.page]
            if missing: bad += 1; rows.append((f["rank"], f["title"], e["src"], e["where"], f"PAGE MISSING {missing}", 0)); continue
            hit = sum(1 for w in words if w in txt); ratio = hit / max(1, len(words)); rows.append((f["rank"], f["title"], e["src"], e["where"], "ok" if ratio >= .35 else "REVIEW: low word overlap", round(ratio, 2)))
    for r in ([] if quiet else rows): print(r)
    low = [r for r in rows if r[4].startswith("REVIEW")]
    if not quiet: print(f"\n{len(fs)} findings; {len(rows)} corpus-backed citations; missing pages: {bad}; low word overlap (for human review): {len(low)}")
    if "--md" in sys.argv:
        Path(sys.argv[sys.argv.index("--md") + 1]).write_text("| finding | source | where | result | word overlap |\n|---|---|---|---|---|\n" + "\n".join(f"| {r[0]}. {r[1]} | {r[2]} | {r[3]} | {r[4]} | {r[5]} |" for r in rows) + "\n")
    return 1 if bad else 0
if __name__ == "__main__": sys.exit(main())

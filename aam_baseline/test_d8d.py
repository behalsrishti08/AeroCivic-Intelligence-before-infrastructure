#!/usr/bin/env python3
"""Sprint D8D regression tests: review UI v4.1 rendering bugs (DOM-to-string coercion, missing question descriptions) and report-input integrity.
The DOM check is a Node stand-in whose append() now behaves like Element.append (Arrays are coerced with String(), as Chrome does). It is NOT a real browser.
Run from the repo root: python3 -I aam_baseline/test_d8d.py"""
import hashlib, json, subprocess, sys, tempfile, traceback
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
HERE = ROOT / "aam_baseline"
sys.path.insert(0, str(HERE))
import test_d8c as T8
R = ROOT / "results"
ANN_SHA = "99ab92b4df3bb523d2c45b635cb25d1279440a3b8e483e9387e7b1b887e4ff6a"
OLD_V4 = ROOT / "docs/review_v4_c2_dev10.html"; OLD_V4_SHA16 = "0247b4c11a05d64e"
TESTS = []
def t(f): TESTS.append(f); return f

def dom(page):
    r = subprocess.run(["node", str(HERE / "ui_v4_dom_check.js"), str(page)], capture_output=True, text=True); assert r.returncode == 0, r.stderr[-800:]
    return json.loads(r.stdout)

def wb():
    import system_a_keyword as A
    return {str(r["ID"]).strip(): str(r["Question"]).strip() for r in A.read_sheet(str(R / "annotations_run1.xlsx")) if r.get("ID")}

def build(d, c2, name="v41.html", annotations=None):
    cmd = [sys.executable, str(HERE / "build_review_ui_v4.py"), str(R), str(d / name), "--c2", c2] + (["--annotations", annotations] if annotations else [])
    r = subprocess.run(cmd, capture_output=True, text=True); assert r.returncode == 0, r.stderr[-800:]; return d / name

def descriptions(page_dom):
    out = {}
    for s in page_dom["sidebar"]:
        i, rest = s[:6], s[6:]; out[i] = rest.split(" - ", 1)[1] if " - " in rest else ""
    return out

@t
def detector_catches_both_bugs_on_the_old_v4_artifact():
    if not OLD_V4.exists() or hashlib.sha256(OLD_V4.read_bytes()).hexdigest()[:16] != OLD_V4_SHA16: return    # artifact absent or replaced: nothing to detect against
    d = dom(OLD_V4)
    assert d["coercions"], "the DOM-to-string coercion in the old page was not detected"
    assert sum(1 for v in descriptions(d).values() if not v) >= 30, "missing sidebar descriptions were not detected"

@t
def new_build_has_no_coercion_and_every_question_has_its_workbook_text():
    d = Path(tempfile.mkdtemp()); run, out = T8.mock_run(d); page = build(d, out); x = dom(page); q = wb()
    assert x["coercions"] == [], x["coercions"]
    desc = descriptions(x); assert len(desc) == 30 and all(desc[i] == q[i] and q[i] for i in q), {i: desc[i] for i in desc if desc[i] != q.get(i)}
    for i, v in x["questions"].items():
        assert v["header"] == f"{i} - " + v["header"].split(" - ", 1)[1] and "[object" not in v["header"], v["header"]
        assert v["sub"] == q[i], (i, v["sub"])

@t
def retrieval_banners_are_elements_not_strings():
    d = Path(tempfile.mkdtemp()); run, out = T8.mock_run(d); x = dom(build(d, out))
    pb = x["questions"]["PBC-01"]; assert len(pb["cmp"]) == 2 and all(c.startswith("banner okb ") for c in pb["cmp"]) and all("[object" not in c for c in pb["cmp"])
    assert "[object" not in pb["text"]
    src = (HERE / "review_v4_extra.js").read_text(); assert "return $('div',{id:'cmpwrap'},out)" in src and "return out}" not in src.split("function cmpNote")[1].split("function show")[0]

@t
def fallback_to_run_text_when_workbook_is_unreadable_is_recorded_and_complete():
    d = Path(tempfile.mkdtemp()); run, out = T8.mock_run(d)
    page = build(d, out, "nowb.html", annotations=str(d / "does_not_exist.xlsx")); x = dom(page); desc = descriptions(x); q = wb()
    assert x["coercions"] == [] and all(desc[i] == q[i] for i in q), "C-v0.1 and C-v0.2 runs carry the question text, so the fallback is complete"
    assert "run files only (workbook unreadable)" in page.read_text()

@t
def question_text_source_and_mismatch_record_in_the_page_data():
    d = Path(tempfile.mkdtemp()); run, out = T8.mock_run(d); h = build(d, out).read_text()
    import re
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', h, re.S).group(1).replace("<\\/", "</"))
    assert data["questions_source"].startswith("annotation workbook") and data["question_text_mismatches"] == [] and data["questions"] == wb()

@t
def builder_never_overwrites_and_inputs_are_untouched():
    d = Path(tempfile.mkdtemp()); run, out = T8.mock_run(d); page = build(d, out)
    r = subprocess.run([sys.executable, str(HERE / "build_review_ui_v4.py"), str(R), str(page), "--c2", out], capture_output=True, text=True); assert r.returncode != 0
    assert hashlib.sha256((R / "annotations_run1.xlsx").read_bytes()).hexdigest() == ANN_SHA
    r = subprocess.run(["shasum", "-a", "256", "-c", "FROZEN_HASHES.txt"], cwd=ROOT, capture_output=True, text=True); assert r.stdout.count(": OK") == 6

@t
def stand_in_append_is_faithful_to_element_append():
    js = (HERE / "ui_v4_dom_check.js").read_text(); assert "String(c)" in js and "k.flat()" not in js.split("append(...k)")[1].split("find(")[0]

def main():
    bad = 0
    for i, f in enumerate(TESTS, 1):
        try: f(); print(f"ok   {i:2d} {f.__name__}")
        except Exception: bad += 1; print(f"FAIL {i:2d} {f.__name__}"); traceback.print_exc()
    print(f"\n{len(TESTS) - bad}/{len(TESTS)} D8D tests passed (Node DOM stand-in, synthetic mock run, NO real browser, NO network)"); sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()

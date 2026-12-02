#!/usr/bin/env bash
# Build a sanitized PUBLIC copy of the committed tree. The private repository (full history, logs, corpus) is never modified.
# Usage (repo root):  bash scripts/make_public_release.sh ../AeroCivic-public
set -euo pipefail
OUT="${1:?output directory (must not exist)}"; [ -e "$OUT" ] && { echo "refusing: $OUT exists"; exit 1; }
mkdir -p "$OUT"; git archive HEAD | tar -x -C "$OUT" --exclude=results/passages.jsonl --exclude="experimental/results/aerocivic_mac_verify*.log"; cd "$OUT"
# 1. Excluded at extraction (tar --exclude): full-text corpus with unverified redistribution rights (see docs/DOCUMENT_RIGHTS_MATRIX.md), logs naming the developer's account
# 2. Scrub personal identifiers, absolute local paths and machine details from every remaining text file
python3 - <<'PY'
import os,re
subs=[(re.compile(r"[A-Za-z0-9._%+-]+@gmail\.com"),"<redacted-account>"),(re.compile(r"/Users/[A-Za-z0-9._-]+"),"~"),(re.compile(r"."),"."),(re.compile(r"/sessions/[A-Za-z0-9._-]+"),"~"),(re.compile(r"<user>"),"<user>"),(re.compile(r" |dev@aerocivic\.local")," ")]
n=0
for d,_,fs in os.walk("."):
    for f in fs:
        p=os.path.join(d,f)
        if f.endswith((".png",".gltf",".glb",".pdf",".xlsx",".jpg",".ico")): continue
        try: s=open(p,encoding="utf-8").read()
        except Exception: continue
        t=s
        for rx,r in subs: t=rx.sub(r,t)
        if t!=s: open(p,"w",encoding="utf-8").write(t); n+=1
print("files scrubbed:",n)
PY
# 3. Fail closed if anything identifying remains
if grep -rIlE "gmail\.com|/Users/|/sessions/|AIza[0-9A-Za-z_-]{20}|ya29\.[A-Za-z0-9_-]{20}" . --exclude-dir=.git --exclude=make_public_release.sh | grep -v "tests/\|test_live.py\|STAGE_S_VALIDATION"; then echo "LEAK: see files above"; exit 2; fi
echo "clean: $OUT"; echo "next: cd $OUT && git init -b main && git add -A && git commit -m 'AeroCivic public release'"

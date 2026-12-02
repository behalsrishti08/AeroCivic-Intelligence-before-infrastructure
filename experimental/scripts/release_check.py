#!/usr/bin/env python3
"""Deterministic release gate (offline, free, no model, no network, changes nothing).
Run from the repository root:  python3 experimental/scripts/release_check.py
Exit code 0 = every automated check passed. It cannot replace the owner decisions listed in docs/RELEASE_RUNBOOK.md."""
import json, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; EX = ROOT / "experimental"
FAIL = []; OK = []; OWNER = []
def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name + ((" :: " + detail) if detail and not cond else ""))
def txt(p): return Path(p).read_text(errors="replace") if Path(p).exists() else ""
def git(*a):
    try: return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, timeout=60).stdout
    except Exception: return ""

# 1. Rights: every corpus document has a record; nothing exposes more than the default excerpt cap without a recorded confirmation.
R = json.loads(txt(EX / "lab/rights.json")); cap = R["policy"]["default_public_excerpt_chars"]; docs = R["documents"]
corpus = [p.name for p in (EX / "corpus").iterdir() if p.is_dir()] if (EX / "corpus").exists() else []
check("rights: every corpus document has a rights record", all(c in docs for c in corpus), str([c for c in corpus if c not in docs]))
check("rights: default excerpt cap is 400 characters or less", cap <= 400, str(cap))
for k, d in docs.items():
    confirmed = str(d.get("status", "")).startswith("confirmed")
    check(f"rights: {k} cap {d['permitted_public_excerpt_chars']} needs a recorded confirmation to exceed {cap}", int(d["permitted_public_excerpt_chars"]) <= cap or (confirmed and d.get("evidence")))
    check(f"rights: {k} has attribution", bool(d.get("attribution")))
    if not (d.get("source_url") or d.get("disclaimer_url")): OWNER.append(f"rights: supply the official source URL for {k} (the public excerpt cannot link to a source until you do)")
    if not confirmed: OWNER.append(f"rights: {k} is unverified; public excerpts stay capped at {d['permitted_public_excerpt_chars']} characters until you confirm terms")
check("rights: FAA-7460 stays out of the corpus until reviewed", "faa-7460" in R.get("not_in_corpus", {}) and not (EX / "data/official/REUSE_REVIEWED.json").exists())
check("rights: no APPROVAL.json present (owner creates it only for a paid stage)", not (EX / "APPROVAL.json").exists())

# 2. Container: private saves, caches, keys never enter the image; no model settings baked in.
di = txt(ROOT / ".dockerignore"); df = txt(ROOT / "deploy/lab.Dockerfile")
for need in ("experimental/investigations", "experimental/cache/geo", ".env", "*.key", "*.pem", "service-account*.json"):
    check(f"dockerignore excludes {need}", need in di)
check("Dockerfile sets LAB_PUBLIC=1", "LAB_PUBLIC=1" in df)
check("Dockerfile bakes no model or credential settings", not re.search(r"VERTEX|GEMINI|AEROCIVIC_LIVE|ACCESS_TOKEN|API_KEY", df.replace("No Vertex/Gemini settings", "")))

# 3. Deploy script: dry run default, one instance, no model settings, rollback present, kill switch documented.
dp = txt(ROOT / "deploy/lab_cloudrun_deploy.sh")
check("deploy: dry run by default", 'EXECUTE:-no' in dp)
check("deploy: single instance by default (process-local limits are then global)", 'MAX_INSTANCES:-1' in dp and '--max-instances "$MAX_INSTANCES"' in dp)
check("deploy: public mode and visitor limits set", all(x in dp for x in ("LAB_PUBLIC=1", "LAB_STRESS_PER_MIN", "LAB_MAX_INV_PER_VISITOR")))
check("deploy: no model credentials or live flag", not re.search(r"VERTEX|AEROCIVIC_LIVE=1|ACCESS_TOKEN|API_KEY", dp.replace("No Vertex", "")))
check("deploy: canary with no traffic and a rollback command", "--no-traffic" in dp and "rollback" in dp)

# 4. Public-mode safeguards present in the server and covered by tests.
sv = txt(EX / "lab_server.py"); tc = txt(EX / "tests/test_cloud.py")
check("server: visitor namespace cookie is HttpOnly and SameSite=Strict", "HttpOnly; SameSite=Strict" in sv)
check("server: rate limit uses the last X-Forwarded-For entry", "xff[-1] if xff else self.client_address[0]" in sv)
check("server: stress has a separate per-client limit and a concurrency cap", "LAB_STRESS_PER_MIN" in sv and "STRESS_CONCURRENCY" in sv)
check("tests: visitor isolation, spoofed forwarded-for and stress limit are tested", all(x in tc for x in ("test_visitors_are_isolated_and_capped", "ignores_client_supplied_forwarded_for", "stress_has_its_own_tighter_limit")))

# 5. Repository hygiene: no secrets, keys or private state tracked.
tracked = git("ls-files").splitlines()
bad = [f for f in tracked if re.search(r"(^|/)(\.env(\..*)?|.*\.(pem|key)|service-account.*\.json|APPROVAL\.json|investigations/.*\.json)$", f)]
check("git: no keys, env files, approval file or saved investigations tracked", not bad, str(bad[:5]))
pat = re.compile(r"AIza[0-9A-Za-z_\-]{30,}|ya29\.[0-9A-Za-z_\-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|sk-or-v1-[0-9a-f]{20,}|ghp_[0-9A-Za-z]{30,}")
hits = [f for f in tracked if f.endswith((".py", ".js", ".sh", ".json", ".md", ".html", ".yaml", ".txt")) and "/tests/" not in f and pat.search(txt(ROOT / f))]
check("git: no secret-shaped strings in tracked text files", not hits, str(hits[:5]))
check("production inference stays disabled in the lab image path", "AEROCIVIC_LIVE" not in df and "AEROCIVIC_LIVE=1" not in dp)

print(f"release_check: {len(OK)} passed, {len(FAIL)} failed")
for f in FAIL: print("  FAIL", f)
for o in OWNER: print("  OWNER ACTION", o)
sys.exit(1 if FAIL else 0)

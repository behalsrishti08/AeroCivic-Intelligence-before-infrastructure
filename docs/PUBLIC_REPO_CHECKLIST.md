# Public repository compliance checklist

Organisers' rules (read 27 Nov): public repo with README and complete setup instructions; open-source license; no secrets and no real personal or sensitive data; original work (open-source libraries, APIs and AI tools allowed and **must be credited in the README**; copying a matching existing repo disqualifies); keep the repo public through judging. Open the repo in an incognito window before submitting. Status words: DONE, TODO (you), CHECKED (Claude scanned, you confirm).

## 1. License (Apache 2.0, subject to compatibility)
- [ ] TODO: `curl -L -o LICENSE https://www.apache.org/licenses/LICENSE-2.0.txt` (use the unmodified official text; Claude did not retype it).
- [ ] DONE (draft): `NOTICE` file added (copyright holders, third-party credits). Put your legal names and year.
- [ ] Compatibility. The AeroCivic app itself uses only the Python standard library, so it adds no dependency obligations. The research tools use `requirements-local.txt`. Typical licenses are permissive (MIT/BSD/Apache, a few MPL-2.0) and compatible with Apache 2.0, but **this list is from general knowledge, not checked**: run `pip install pip-licenses && pip-licenses --format=markdown` on the Mac and look for GPL/AGPL/unknown. The embedding model (BAAI bge-small-en-v1.5 through FastEmbed) is downloaded at run time, not committed; confirm its license on its model card.
- [ ] Source documents. `captured/pbc_article4/Article4.pdf` (3.2 MB) and the extracted `results/passages.jsonl` are Palm Beach County's published code. Apache 2.0 does not relicense them. Confirm the county's reuse terms (pbc.gov/uldc), keep the source URL and capture note, and add a README line that the documents belong to their publisher. If you cannot confirm, remove the PDF from the repo and rely on `docs/MANUAL_CAPTURE.md`; the app then loses its page viewer. Claude is not a lawyer.
- [ ] Google Gemini output and Vertex terms: no extra file needed, but credit the model (section 5).

## 2. Secrets and sensitive data
- [x] CHECKED 27 Nov: scan of the working tree for OpenRouter, Google API, OAuth access token, private key, AWS and GitHub token patterns found only fake test strings (now built at run time so scanners do not flag them). Re-run before pushing.
- [ ] TODO: scan **git history**, not just files. A key removed later is still public. On the Mac: `brew install gitleaks && gitleaks detect --source . --log-opts="--all" --redact`. If anything is found: rotate the key, then rewrite history or start a clean repo.
- [x] `.gitignore` extended: `.aerocivic_state/`, `_incoming/`, `_to_delete/`, `*.zip`, `*.mp4`, `*.mov`, `.env.*`, `*.pem`, `service-account*.json`.
- [ ] TODO: check `git status` shows no `_incoming/`, `_to_delete/`, `.cache/`, `.DS_Store`, `results/app_sessions.jsonl`.
- [ ] TODO: the OpenRouter key from the screenshots (limit USD 1, expires 23 Dec): never commit; **revoke it after submission**.
- [ ] No real personal data: the annotation workbook and logs contain no personal data as far as Claude saw, but you must open `results/annotations_run1.xlsx` and confirm no annotator names or emails you do not want public.
- [ ] Live service privacy: visitor questions (max 300 characters) are cached up to 8 days and visitor addresses are stored only as salted hashes. README states this; the UI needs a "do not enter personal information" notice.

## 3. README (draft in docs/README_DRAFT.md; update before submission)
- [ ] What it does and who it is for; the honest status paragraph (no accuracy claims; independent gold labels pending; Dev-10 run incomplete; Palm Beach only).
- [ ] Setup in under 10 lines: `python3 aerocivic/server.py`; tests; optional live mode variables; pointer to `docs/RUNBOOK_VERTEX.md`.
- [ ] Architecture picture (`docs/aerocivic_architecture.svg`), note that live mode is optional and server-capped.
- [ ] Public demo URL (Cloud Run) once deployed, and a note that a live call may fall back to a labelled saved result.
- [ ] AI-tool and library credits (section 5). License line.
- [ ] Remove or fix anything that says "Live AI: OFF" as a fixed fact once the UI calls live mode.

## 4. Original work and pre-existing solutions
- [ ] State in the README that the project was built by the team during the hackathon, with credited AI assistance. Nothing was copied from an existing repo for this theme (confirm this is true for you).
- [ ] Keep `docs/experiment_log.md` public: it shows the work history and the honest failures.

## 5. Acknowledgements to paste into the README (edit to match what you actually used)
- **AI coding assistance:** Anthropic Claude (via Claude Code / Claude agent sessions) for code, tests, documentation and audits; ChatGPT for planning notes (if you used it for anything in the repo). Say what humans reviewed.
- **Runtime/evaluation LLM:** Google Gemini 2.5 Flash via Google Cloud Vertex AI (live demo) and via OpenRouter (historical development runs of 24 Nov 2026).
- **Models/libraries (research tooling):** FastEmbed with BAAI bge-small-en-v1.5 embeddings, scikit-learn (LSA), NumPy, openpyxl, pdfplumber, pypdf (versions in `requirements-local.txt`).
- **Hosting:** Google Cloud Run, Vertex AI, Cloud Storage, Secret Manager.
- **Source documents:** Palm Beach County Unified Land Development Code, Article 4 (publisher: Palm Beach County; retrieved as noted in `aam_baseline/SOURCES.json`).

## 6. Submission mechanics (form, due Wed 2 Dec 4:00 PM, firm)
- [ ] Team name, members, title, short description (what it does, who it is for).
- [ ] Public GitHub URL opens in an incognito window and shows the README and LICENSE.
- [ ] Video: 3 to 5 minutes, narrated, live walkthrough, explains the problem, key features and **the role AI plays**; .mp4 or .mov; 720p or 1080p; team name in the file name; **upload the file** (no YouTube/Drive links); enter the exact file name in the form. Play it start to finish in an incognito window.
- [ ] Event Thu 3 Dec: checked in by 12:30 to 1:00 PM (not checked in by 1:00 = not judged), charged laptop, charger, demo already open, local copy ready in case the public URL or Wi-Fi fails. Ask in Discord how many team members must be present.

"""FREE, read-only: list Gemini model IDs that Vertex AI shows for your project (all pages). Prints names only; no token, no spend.
Usage:  python3 deploy/list_vertex_gemini.py aerocivic us-central1"""
import json, subprocess, sys, urllib.request, urllib.parse
project, region = (sys.argv + ["aerocivic", "us-central1"][len(sys.argv) - 1:])[1:3]
tok = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True).stdout.strip()
names, page = set(), None
for _ in range(60):
    q = {"pageSize": 100, "listAllVersions": "true"}
    if page: q["pageToken"] = page
    req = urllib.request.Request(f"https://{region}-aiplatform.googleapis.com/v1beta1/publishers/google/models?" + urllib.parse.urlencode(q),
                                 headers={"Authorization": "Bearer " + tok, "x-goog-user-project": project})
    try: d = json.load(urllib.request.urlopen(req, timeout=60))
    except Exception as e: print("request failed:", getattr(e, "code", ""), str(e)[:200]); break
    for m in d.get("publisherModels", []):
        n = m["name"].split("/")[-1]; v = m.get("versionId", "")
        if "gemini" in n.lower() or "gemini" in v.lower(): names.add(f"{n}   (version {v})" if v and v != n else n)
    page = d.get("nextPageToken")
    if not page: break
print("\n".join(sorted(names)) or "no Gemini models found")

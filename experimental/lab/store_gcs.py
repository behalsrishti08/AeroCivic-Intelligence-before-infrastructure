"""Cloud Storage backend for investigations. Reuses the production GcsStore (REST, generation preconditions, service-account tokens from the metadata server).
One object per investigation: <prefix>/inv/<id>.json. Writes are compare-and-swap on the object generation, so the hash-chained audit trail cannot fork across Cloud Run instances."""
import json, os, sys, urllib.parse
from pathlib import Path
_R = Path(__file__).resolve().parents[2]
for _p in (_R, _R / "aerocivic"):
    if str(_p) not in sys.path: sys.path.insert(0, str(_p))
from aerocivic import live as LIVE

class GcsBackend:
    def __init__(self, bucket_path, tokens=None, http=None):
        self.tokens = tokens or LIVE.TokenProvider(); self.gcs = LIVE.GcsStore(bucket_path, self.tokens, http); self.http = self.gcs.http
    def get(self, iid): return self.gcs.get(f"inv/{iid}.json")
    def cas(self, iid, d, expected): return self.gcs.cas(f"inv/{iid}.json", d, expected)
    def ids(self):
        pre = (self.gcs.prefix + "/" if self.gcs.prefix else "") + "inv/"; out = []; tok = None
        for _ in range(20):
            u = f"https://storage.googleapis.com/storage/v1/b/{self.gcs.bucket}/o?prefix={urllib.parse.quote(pre, safe='')}&fields=items(name),nextPageToken" + (f"&pageToken={tok}" if tok else "")
            st, body = self.http("GET", u, self.gcs._h(), None)
            if st != 200: raise LIVE.StoreError(f"store list HTTP {st}")
            j = json.loads(body); out += [i["name"][len(pre):-5] for i in j.get("items", []) if i["name"].endswith(".json")]; tok = j.get("nextPageToken")
            if not tok: break
        return sorted(out)

def make_store(CO, default_dir, env=None):
    """LAB_STORE=gcs:bucket/prefix selects Cloud Storage; anything else (or unset) keeps the local-file store."""
    env = os.environ if env is None else env; v = env.get("LAB_STORE", "")
    if v.startswith("gcs:"): return CO.Store(backend=GcsBackend(v[4:]))
    if v and not v.startswith("file:"): raise ValueError("LAB_STORE must start with gcs: or file:")
    return CO.Store(v[5:] if v.startswith("file:") else default_dir)

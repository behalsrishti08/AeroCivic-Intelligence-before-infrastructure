"""Investigation store: file and (faked) Cloud Storage backends, audit-chain integrity under concurrent writers. No network."""
import json, sys, tempfile, threading, unittest, re, urllib.parse
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT, ROOT / "aam_baseline", ROOT / "aerocivic", ROOT / "experimental"): sys.path.insert(0, str(p))
import lab_server as L
from lab import coordination as CO, store_gcs as SG, tools as T

class FakeGcs:
    """Just enough of the GCS JSON API: object metadata/media GET, upload with ifGenerationMatch, prefix list."""
    def __init__(self): self.o = {}; self.gen = 0; self.lock = threading.Lock()
    def __call__(self, method, url, headers, data):
        with self.lock:
            u = urllib.parse.urlparse(url); q = urllib.parse.parse_qs(u.query)
            if method == "POST":
                name = q["name"][0]; cur = self.o.get(name, (None, 0))[1]
                if int(q["ifGenerationMatch"][0]) != cur: return 412, b""
                self.gen += 1; self.o[name] = (data, self.gen); return 200, b"{}"
            m = re.match(r"/storage/v1/b/[^/]+/o/(.+)", u.path)
            if m:
                name = urllib.parse.unquote(m.group(1)); 
                if name not in self.o: return 404, b""
                return 200, (self.o[name][0] if "alt" in q else json.dumps(dict(generation=str(self.o[name][1]))).encode())
            pre = q.get("prefix", [""])[0]; return 200, json.dumps(dict(items=[dict(name=n) for n in sorted(self.o) if n.startswith(pre)])).encode()

def sc(): return dict(jurisdiction="Palm Beach", assumptions={"pads": 1})
class Backends(unittest.TestCase):
    def stores(self):
        fake = FakeGcs(); tp = SG.LIVE.TokenProvider(env={"VERTEX_ACCESS_TOKEN": "t"})
        return [("file", lambda: CO.Store(tempfile.mkdtemp()) if False else None)], fake, tp
    def _both(self):
        d = tempfile.mkdtemp(); fake = FakeGcs(); tp = SG.LIVE.TokenProvider(env={"VERTEX_ACCESS_TOKEN": "t"})
        return [CO.Store(d), CO.Store(backend=SG.GcsBackend("bkt-test/lab", tp, fake))]
    def test_save_load_list_verify(self):
        for st in self._both():
            d = st.save("one", sc(), "abc", [dict(id="a1", status="open", review="unreviewed")]); self.assertEqual(st.load(d["id"])["name"], "one"); self.assertEqual([x["id"] for x in st.list()], [d["id"]]); self.assertTrue(st.verify(d["id"])["ok"])
            st.review(d["id"], "a1", status="done", review="reviewed", reviewer="tester"); self.assertEqual(st.verify(d["id"]), dict(ok=True, events=2))
    def test_concurrent_writers_keep_one_unbroken_chain(self):
        for st in self._both():
            d = st.save("c", sc(), "abc", [dict(id="a1", status="open", review="unreviewed")]); errs = []
            def go(i):
                try: st.note(d["id"], "note", dict(i=i))
                except T.ToolError as e: errs.append(str(e))
            th = [threading.Thread(target=go, args=(i,)) for i in range(10)]; [x.start() for x in th]; [x.join() for x in th]
            v = st.verify(d["id"]); self.assertTrue(v["ok"]); self.assertEqual(v["events"], 1 + 10 - len(errs))      # every accepted write is in the chain exactly once
    def test_tampering_breaks_verification_and_bad_ids_refused(self):
        st = self._both()[1]; d = st.save("t", sc(), "abc", []); obj, gen = st.backend.get(d["id"]); obj["audit"][0]["detail"]["actions"] = 99; self.assertTrue(st.backend.cas(d["id"], obj, gen)); self.assertFalse(st.verify(d["id"])["ok"])
        with self.assertRaises(T.ToolError): st.load("../x")
    def test_env_selection(self):
        self.assertEqual(SG.make_store(CO, tempfile.mkdtemp(), {}).backend.__class__.__name__, "FileBackend")
        with self.assertRaises(ValueError): SG.make_store(CO, "x", {"LAB_STORE": "s3:bad"})
if __name__ == "__main__": unittest.main()

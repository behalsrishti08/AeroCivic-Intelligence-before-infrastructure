#!/usr/bin/env python3
"""Make the vendored CesiumJS 1.147.0 browser bundle load under a strict CSP (no 'unsafe-eval').
Cause (verified in a real browser): the bundled Knockout 3.5.1 runs `var t=this||(0,eval)("this")` at load time. In the strict-mode bundle `this` is undefined, so eval is called and the
CSP blocks it before `window.Cesium` is defined. The patch replaces that single expression with `this||globalThis` (same meaning, no eval). Nothing else is changed.
Knockout also compiles bindings with `new Function` when Cesium.Viewer builds its toolbar; the lab therefore uses Cesium.CesiumWidget (no Knockout widgets) and never Viewer.
Apache-2.0 requires modified files to carry notice of the change: see vendor/cesium/CESIUM_PATCH.md written by this script. Idempotent; refuses unexpected input hashes."""
import hashlib, json, sys
from pathlib import Path
V = Path(__file__).resolve().parents[1] / "web" / "vendor" / "cesium"
PIN = "1.147.0"; ORIG = {"Cesium.js": "ca180396f07e0c96f5f53b4d18d95ffab7a8a2b5cc115aa9a6fe7037a043c2c7", "index.js": "e2dbf902fae929fccc8b1b13d65a67a1dcb3954221ac2e112b8c753984dcc271"}
OLD = b'var t=this||(0,eval)("this")'; NEW = b'var t=this||globalThis'
def sha(b): return hashlib.sha256(b).hexdigest()
def main():
    lock = V / "CESIUM_PATCH.json"; done = {}
    old_lock = json.loads(lock.read_text()) if lock.exists() else {"files": {}}
    for name, orig in ORIG.items():
        p = V / name
        if not p.exists(): sys.exit(f"vendor/cesium/{name} missing: run scripts/vendor_cesium.sh first")
        b = p.read_bytes()
        if OLD not in b:
            if NEW in b and (old_lock.get("files", {}).get(name) or {}).get("patched_sha256") == sha(b): done[name] = old_lock["files"][name]; print(name, "already patched, hash matches lock"); continue
            sys.exit(f"{name}: expected eval expression not found and file does not match the lock: version drift? (pinned {PIN})")
        if sha(b) != orig: sys.exit(f"{name}: hash {sha(b)} is not the pinned {PIN} original; refusing to patch an unknown build")
        if b.count(OLD) != 1: sys.exit(f"{name}: expected exactly one occurrence")
        nb = b.replace(OLD, NEW); p.write_bytes(nb); done[name] = dict(original_sha256=orig, patched_sha256=sha(nb)); print(name, "patched")
    lock.write_text(json.dumps(dict(cesium_version=PIN, change="Knockout global lookup: (0,eval)(\"this\") -> globalThis", files=done), indent=1))
    (V / "CESIUM_PATCH.md").write_text(f"""# Modification notice (Apache License 2.0, section 4(b))
Files modified from CesiumJS {PIN}: {', '.join(done)}. SHA-256 values before and after are in CESIUM_PATCH.json.
Change: in bundled Knockout 3.5.1, `var t=this||(0,eval)("this")` became `var t=this||globalThis`, so the bundle loads under a Content-Security-Policy without 'unsafe-eval'.
No other change. Original license text: LICENSE.md in this folder. Third-party notices: ThirdParty/ and ThirdParty.json when present.
""")
if __name__ == "__main__": main()

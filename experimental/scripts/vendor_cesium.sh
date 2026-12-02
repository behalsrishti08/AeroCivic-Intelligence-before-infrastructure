#!/usr/bin/env bash
# RUN ON YOUR MAC (needs network + node/npm; free). Installs CesiumJS (Apache-2.0) into experimental/web/vendor/cesium. No Cesium ion token is used or needed.
# After this, the workbench switches from the 2D fallback to the 3D globe automatically. Keep Cesium's LICENSE.md and ThirdParty.json with it.
set -euo pipefail
cd "$(dirname "$0")/../.."
command -v npm >/dev/null || { echo "npm not found. Install Node first: brew install node"; exit 1; }
TMP="$(mktemp -d)"; (cd "$TMP" && npm init -y >/dev/null && npm install cesium@1.147.0 --save-exact --no-audit --no-fund >/dev/null)
mkdir -p experimental/web/vendor/cesium && cp -R "$TMP/node_modules/cesium/Build/Cesium/." experimental/web/vendor/cesium/
cp "$TMP/node_modules/cesium/LICENSE.md" experimental/web/vendor/cesium/LICENSE.md 2>/dev/null || true
grep '"version"' "$TMP/node_modules/cesium/package.json" | head -1
cp "$TMP/node_modules/cesium/ThirdParty.json" experimental/web/vendor/cesium/ThirdParty.json 2>/dev/null || true
python3 experimental/scripts/patch_cesium_csp.py
du -sh experimental/web/vendor/cesium; rm -rf "$TMP"; echo "Cesium installed. Start the lab: python3 experimental/lab_server.py"

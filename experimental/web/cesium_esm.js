/* Loads the ES-module build of CesiumJS (real same-origin module workers: no blob: scripts, no 'unsafe-eval'). Records WHY it fails so the page can say so. */
const d = window.__diag;
window.__cesiumReady = (async () => {
try {
  const mod = await import("/vendor/cesium/index.js");
  window.Cesium = mod;
} catch (e) {
  d.moduleError = String((e && e.message) || e);
  try { d.assetStatus = (await fetch("/vendor/cesium/index.js", { method: "HEAD" })).status; } catch (x) { d.assetStatus = "fetch failed: " + x; }
}
})();
await window.__cesiumReady;

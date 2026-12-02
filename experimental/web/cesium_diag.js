/* Runs BEFORE Cesium.js. Sets the asset base URL and records why Cesium may fail to load, so the page can tell missing files, CSP-blocked execution and init errors apart. */
(function () {
  "use strict";
  window.CESIUM_BASE_URL = "/vendor/cesium/";
  const d = window.__diag = { cspViolations: [], errors: [], scriptErrors: [], initError: null };
  document.addEventListener("securitypolicyviolation", e => d.cspViolations.push({ directive: e.violatedDirective, blocked: e.blockedURI, line: e.lineNumber, source: String(e.sourceFile || "").split("/").pop() }));
  window.addEventListener("error", e => {
    if (e.target && e.target !== window && e.target.tagName === "SCRIPT") d.scriptErrors.push(e.target.src);
    else d.errors.push({ message: String(e.message || ""), file: String(e.filename || "").split("/").pop(), line: e.lineno });
  }, true);
})();

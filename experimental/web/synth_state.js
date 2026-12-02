/* What the Ask panel says about the model, for every synthesis state the server can return. Pure (no DOM), so tests can check it. Never a generic success message, never a canned answer:
   the deterministic results are always shown; this only says whether a model added anything and, if not, why. */
(function (g) {
  const LIMIT = /paused|limit|budget|cap|busy|rate|quota|429/i;
  g.AeroSynthState = function (s) {
    s = s || {}; const r = s.reason ? ` (${s.reason})` : "";
    if (s.status === "live_generated") return { kind: "live", cls: "ask-note", text: `Live answer: Gemini via Vertex AI (model ${s.model || "not reported"}) wrote ${(s.valid_points || []).length} point(s) from the results above; ${(s.dropped || []).length} point(s) failed the checks and were dropped. Quotations and numbers were checked; meaning was not.` };
    if (s.status === "disabled") return { kind: "disabled", cls: "ask-note", text: "Model synthesis is off on this server (live AI disabled). Everything shown comes from the offline engine: deterministic tools, retrieval and calculations, no model." };
    if (s.status === "unavailable" && LIMIT.test(s.reason || "")) return { kind: "quota", cls: "ask-warn", text: `${s.notice ? s.notice.replace(/ The deterministic results above are unaffected\.?$/, "") + " " : ""}Live AI is held by a usage or availability limit${r}. This is not an error in your question; the offline results above are complete and unaffected.` };
    if (s.status === "unavailable") return { kind: "provider_error", cls: "ask-warn", text: `The model provider returned an error${r}, so no model text was added. The offline results above are unaffected. ${s.notice && !/unaffected/.test(s.notice) ? s.notice : ""}`.trim() };
    if (s.status === "not_requested") return { kind: "offline", cls: "ask-note", text: "Answered by the offline engine: deterministic tools, retrieval and calculations, no model." };
    return { kind: "unknown", cls: "ask-warn", text: "The model state was not reported by the server, so treat every point as offline engine output." };
  };
})(typeof window !== "undefined" ? window : globalThis);

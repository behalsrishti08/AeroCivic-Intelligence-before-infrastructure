/* Continuous journey: Explore > Design > Investigate > Improve > Understand > Coordinate. Navigation and contextual next action only; no computation. */
(function () {
  "use strict"; if (typeof document === "undefined" || !window.AeroShell || !window.AeroShell.go) return;
  const SH = window.AeroShell, bar = document.createElement("div"); bar.id = "ux-journey"; bar.setAttribute("role", "navigation"); bar.setAttribute("aria-label", "Planning journey");
  const VERBS = [["explore", "Explore"], ["design", "Design"], ["investigate", "Investigate"], ["improve", "Improve"], ["understand", "Understand"], ["coordinate", "Coordinate"]];
  const ol = document.createElement("ol"), btns = {}; bar.append(ol);
  const jx = document.createElement("div"); jx.className = "jx"; const jt = document.createElement("span"); jt.className = "jt"; const jn = document.createElement("button"); jn.type = "button"; jn.className = "jn"; const ja = document.createElement("button"); ja.type = "button"; ja.className = "ja"; ja.textContent = "Ask AeroCivic"; ja.onclick = () => { const f = document.getElementById("ask-open"); if (f) f.click(); }; jx.append(jt, ja, jn); bar.append(jx);
  const placed = () => typeof S !== "undefined" && S.sel && S.sel.lat != null, I = () => window.AeroInvest || {};
  const stale = () => { const el = document.querySelector("#qi-card .qi-stale"); return el && !el.hidden; };
  const hasRes = () => !!(I().res && I().res.engineering && I().res.engineering.stress_state && I().res.engineering.stress_state.status === "completed");
  let focus = null;   /* "coordinate" when the person chose Coordinate: a real destination, not a timed scroll */
  function alignTop(el) { const bd = document.getElementById("body"); el.scrollIntoView({ block: "start" }); if (bd && bd.scrollHeight > bd.clientHeight) bd.scrollTop += el.getBoundingClientRect().top - bd.getBoundingClientRect().top - 12; }   /* scrollIntoView alone did not move #body in the Stitch layout */
  function scrollToText(re, tries, stale) { const bd = document.getElementById("body"); const fresh = bd && bd.firstElementChild && bd.firstElementChild !== stale && SH.stage() === "understand";   /* never match the page being replaced (bug e10) */
    const el = fresh && [...bd.querySelectorAll("h2,h3,h4,h5,summary,.ux-sh,b")].find(e => re.test(e.textContent));
    if (el) { const d = el.closest("details"); if (d) d.open = true; alignTop(el); el.classList.add("ux-flash"); setTimeout(() => el.classList.remove("ux-flash"), 1600);
      /* sections above it are still filling in asynchronously and push it down: re-align while the page settles, unless the person has scrolled away */
      let n = 0; const keep = () => { if (focus !== "coordinate") return; if (!el.isConnected) { if ((tries || 0) < 40) scrollToText(re, (tries || 0) + 4, null); return; }   /* matched a progress list that was then replaced: look again in the finished page */ const t = el.getBoundingClientRect().top - bd.getBoundingClientRect().top; if (Math.abs(t - 12) > 40 && n < 6) alignTop(el); if (++n < 6) setTimeout(keep, 500); }; setTimeout(keep, 500); return true; }
    if ((tries || 0) < 40) setTimeout(() => scrollToText(re, (tries || 0) + 1, stale), 250); return false; }   /* Understand renders asynchronously: wait up to 10 s for the section */
  window.AeroJourney = { focus: () => focus, clearFocus: () => { focus = null; } };
  const act = {
    explore: () => SH.go("explore"),
    design: () => { SH.go("plan"); setTimeout(() => { const bd = document.getElementById("body"); if (bd) bd.scrollTo({ top: 0, behavior: "smooth" }); }, 80); },
    investigate: () => { SH.go("plan"); setTimeout(() => I().show && I().show(hasRes() ? "answer" : null), 120); },
    improve: () => { SH.go("plan"); setTimeout(() => I().show && I().show("improve"), 120); },
    understand: () => { focus = null; SH.go("understand"); },
    coordinate: () => { const bd = document.getElementById("body"), stale = SH.stage() === "understand" ? null : bd && bd.firstElementChild; focus = "coordinate"; SH.go("understand"); scrollToText(/who to coordinate with|coordinate with|coordination/i, 0, stale); },
  };
  for (const [k, label] of VERBS) { const b = document.createElement("button"); b.type = "button"; b.className = "jv"; b.dataset.verb = k; const n = document.createElement("i"); n.textContent = String(VERBS.findIndex(v => v[0] === k) + 1); const sp = document.createElement("span"); sp.textContent = label; b.append(n, sp); b.onclick = () => act[k](); btns[k] = b; const li = document.createElement("li"); li.append(b); ol.append(li); }
  const head = document.getElementById("ux-head"); if (head && head.parentNode) head.parentNode.insertBefore(bar, head.nextSibling); else return;
  function cur() { const st = SH.stage(), I_ = I(); if (st !== "understand") focus = null; if (st === "explore" || st === "welcome") return "explore"; if (st === "understand") return focus === "coordinate" ? "coordinate" : "understand"; if (hasRes()) return I_.tab === "improve" ? "improve" : "investigate"; return "design"; }
  function next(c) {
    if (!placed()) return ["Search above or click the map to choose a place.", null, null];
    if (c === "explore") return ["Place chosen.", "Design a facility here", act.design];
    if (c === "design") return ["Set energy per charge and grid capacity, then investigate.", "Investigate my design", () => { I().show && I().show(null); const g = document.querySelector("#qi-card .qi-go"); if (g && !g.disabled) g.click(); }];
    if (stale()) return ["Your scenario changed since this result.", "Investigate again", () => { const b = document.querySelector("#qi-card .qi-stale .qi-btn"); if (b) b.click(); }];
    if (c === "investigate" && I().tab === "breaking") return ["You have seen where it breaks.", "Compare alternatives", () => I().show("improve")];
    if (c === "investigate") { const bp = hasRes() && I().res.engineering.stress.summary.breaking_points; return bp && bp.failing ? [`${bp.failing} of ${bp.tested} tested conditions did not fully meet the rule.`, "See where it breaks", () => I().show("breaking")] : ["Results are ready.", "Compare alternatives", () => I().show("improve")]; }
    if (c === "improve") return ["Alternatives are compared on new conditions.", "Understand who is affected", act.understand];
    if (c === "understand") return ["See what the change means for each stakeholder.", "Coordinate: who to contact", act.coordinate];
    return ["", null, null];
  }
  let sig = "";
  function paint() {
    const c = cur(), order = VERBS.map(v => v[0]), ci = order.indexOf(c), on = placed(), nx = next(c), s2 = [c, on, hasRes(), stale(), I().tab, nx[0]].join("|"); if (s2 === sig) return; sig = s2;
    for (const k of order) { const b = btns[k], i = order.indexOf(k); b.setAttribute("aria-current", k === c ? "step" : "false"); b.classList.toggle("done", i < ci || (k === "design" && c !== "explore" && c !== "design") || (k === "investigate" && hasRes() && ci > 2)); b.disabled = k !== "explore" && !on; if (k === "improve" || k === "understand" || k === "coordinate") b.disabled = !on || (k === "improve" && !hasRes()); }
    ja.textContent = on ? "Ask about this site" : "Ask AeroCivic"; ja.setAttribute("aria-label", on ? "Ask AeroCivic a question about this site" : "Ask AeroCivic a question");
    jt.textContent = nx[0]; jn.hidden = !nx[1]; jn.textContent = nx[1] || ""; jn.onclick = nx[2];
    if (!on) jn.hidden = true;
  }
  /* Contextual discovery: a question about operations under stress is answered from retrieved evidence and calculations; the simulation lives in Investigate, so offer it right where the question was asked. */
  const OPS = /\b(outage|blackout|grid|charger|charging|storage|battery|resilien\w*|stress|surge|congestion|capacity|queue|delay)\b/i;
  function nudge() {
    const pn = document.getElementById("ask-panel"), A = window.AeroAsk && window.AeroAsk.state; if (!pn || pn.hidden || !A || !A.ans) return;
    const q = String(A.q || ""); if (!OPS.test(q) || !placed()) { const o = pn.querySelector(".ask-nudge"); if (o) o.remove(); return; }
    if (pn.querySelector(".ask-nudge")) return;
    const d = document.createElement("div"); d.className = "ask-nudge"; d.setAttribute("role", "note");
    const t = document.createElement("span"); t.textContent = hasRes() ? "You already ran the simulation for this scenario." : "This answer is evidence and calculation only. To test how the design performs under outages and busy periods, run the simulation.";
    const b = document.createElement("button"); b.type = "button"; b.className = "jn"; b.textContent = hasRes() ? "See where it breaks" : "Investigate my design";
    b.onclick = () => { const x = document.getElementById("ask-open"); if (x && x.getAttribute("aria-expanded") === "true") x.click(); SH.go("plan"); setTimeout(() => I().show && I().show(hasRes() ? "breaking" : null), 150); };
    d.append(t, b); const anchor = pn.querySelector(".ask-sc"); if (anchor && anchor.parentNode) anchor.parentNode.insertBefore(d, anchor.nextSibling); else pn.prepend(d);
  }

  /* Purpose strip: a professional entry point from the welcome page suggests questions that existing tools can answer, and the next real step. Prefills only; nothing is sent until the person presses Ask. */
  const PURPOSE = {
    aviation: ["Aviation & Airspace", ["How tall can a structure be here before FAA notice is needed?", "What airports and controlled airspace are near this site?", "What does FAA vertiport guidance say about the takeoff and landing area?"], null],
    transport: ["Transportation Planning", ["What roads and traffic access does this site have?", "Which FDOT sources apply to road access and interchanges?", "What does the land use guidebook say about site access?"], null],
    research: ["Research & Innovation", ["What happens to charging if the grid supply is limited?", "Which comparable projects have documented lessons?", "What could change this design's power demand?"], ["Run the stress simulation", "investigate"]],
    community: ["Community & Development", ["What could delay this project and who should I contact first?", "What flood or wetland constraints should a developer check?", "Who has to coordinate with whom?"], null],
  };
  const ps = document.createElement("div"); ps.id = "ux-purpose"; ps.hidden = true; bar.after(ps); let psKey = "";
  function purposeStrip() {
    const k = SH.purpose && SH.purpose(), on = k && PURPOSE[k] && SH.stage() !== "welcome" && ["explore", "design"].includes(cur());
    if (!on) { if (!ps.hidden) { ps.hidden = true; psKey = ""; } return; }
    if (psKey === k && !ps.hidden) return; psKey = k; ps.hidden = false; ps.replaceChildren();
    const [name, qs, act_] = PURPOSE[k], lab = document.createElement("span"); lab.className = "pl"; lab.textContent = name + " \u00b7 questions worth asking"; ps.append(lab);
    for (const q of qs) { const b = document.createElement("button"); b.type = "button"; b.className = "pq"; b.textContent = q; b.onclick = () => window.AeroAsk && window.AeroAsk.prefill(q); ps.append(b); }
    if (act_) { const b = document.createElement("button"); b.type = "button"; b.className = "pq pa"; b.textContent = act_[0]; b.onclick = () => btns[act_[1]] && btns[act_[1]].click(); ps.append(b); }
    const x = document.createElement("button"); x.type = "button"; x.className = "px"; x.setAttribute("aria-label", "Dismiss suggestions"); x.textContent = "\u00d7"; x.onclick = () => { SH.setPurpose(null); purposeStrip(); }; ps.append(x);
  }
  setInterval(() => { paint(); nudge(); purposeStrip(); }, 500); paint();
})();

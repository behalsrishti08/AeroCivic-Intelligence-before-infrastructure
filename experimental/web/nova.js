/* NOVA (the Little Researcher) and PIP (the Paper Pilot): presentation-only companions for the Ask panel. ORIGINAL inline SVG, no external assets, no model, no network.
   They only reflect real application state passed in by ask_ui.js (idle, working, done, missing, error); they never generate content. */
(function (root) {
  if (typeof document === "undefined") return;
  const NS = "http://www.w3.org/2000/svg", C = { ivory: "#F6EEDC", ochre: "#C9922E", brown: "#6B4A2F", ink: "#2B3F63", sage: "#8BA888", skin: "#EBCBA8", paper: "#F2D675" };
  const svg = (w, vb, label, inner) => { const d = document.createElement("div"); d.innerHTML = `<svg xmlns="${NS}" width="${w}" height="${w}" viewBox="${vb}" role="img" aria-label="${label}">${inner}</svg>`; return d.firstChild; };
  const css = document.createElement("style"); css.textContent = `
.nova-wrap{display:flex;align-items:center;gap:10px;min-width:0}.nova-av{flex:none;background:${C.ivory};border:2px solid ${C.ochre};border-radius:50%;overflow:hidden;width:46px;height:46px}.nova-av svg{display:block}
.nova-t{display:flex;flex-direction:column;min-width:0}.nova-t b{font:600 14px Georgia,"Iowan Old Style",serif;letter-spacing:.01em}.nova-t span{font-size:11px;color:#E8DCC0}
.nova-say{display:flex;align-items:center;gap:8px;background:${C.ivory};color:${C.brown};border-bottom:1px solid #E2D3AE;padding:6px 12px;font:13px Georgia,"Iowan Old Style",serif}.nova-say .pip{flex:none}
.nova-mouth-b,.nova-q,.nova-spark{display:none}[data-nova=done] .nova-mouth-a,[data-nova=missing] .nova-mouth-a{display:none}[data-nova=done] .nova-mouth-b{display:inline}[data-nova=done] .nova-spark{display:inline}[data-nova=missing] .nova-q{display:inline}
.nova-book{transform-origin:520px 250px;transform-box:view-box}.nova-gog{transform-origin:510px 130px}
@keyframes nova-bob{0%,100%{transform:translateY(0)}50%{transform:translateY(-6px)}}@keyframes nova-page{0%,100%{transform:scaleX(1)}50%{transform:scaleX(.55)}}@keyframes nova-tilt{0%,100%{transform:rotate(-3deg)}50%{transform:rotate(3deg)}}@keyframes nova-blink{0%,92%,100%{transform:scaleY(1)}96%{transform:scaleY(.1)}}
.nova-m [data-nova=idle] .nova-book,.nova-m [data-nova=done] .nova-book{animation:nova-bob 4s ease-in-out infinite}.nova-m [data-nova=working] .nova-book{animation:nova-page .9s ease-in-out infinite}.nova-m [data-nova=working] .nova-gog{animation:nova-tilt 1.6s ease-in-out infinite}
@keyframes pip-bob{0%,100%{transform:translateY(0) rotate(-8deg)}50%{transform:translateY(-3px) rotate(-4deg)}}@keyframes pip-fly{0%{transform:translate(0,2px) rotate(-12deg)}50%{transform:translate(18px,-5px) rotate(8deg)}100%{transform:translate(0,2px) rotate(-12deg)}}
.pip svg{display:block;overflow:visible}.nova-m [data-pip=idle] svg{animation:pip-bob 3.5s ease-in-out infinite}.nova-m [data-pip=working] svg{animation:pip-fly 1.4s ease-in-out infinite}.pip .pip-ck{display:none}[data-pip=done] .pip-ck{display:inline}
.nova-card-h{display:flex;gap:14px;align-items:center;padding-bottom:10px;border-bottom:1px solid #E2D3AE}.nova-card-h b{font:600 20px Georgia,serif}.nova-big{flex:none;width:72px;height:72px;border-radius:16px;overflow:hidden;background:${C.ivory};border:1px solid #E2D3AE}.nova-big svg{width:72px;height:72px}.nova-ok{color:#4F7A55;font-size:13px;margin-top:2px}
.nova-opt{margin-left:auto;background:none;border:1px solid #D9C79A;color:${C.brown};border-radius:10px;font:11px system-ui;padding:1px 7px;cursor:pointer}
.nova-still *{animation:none!important}@media(prefers-reduced-motion:reduce){.nova-m *{animation:none!important}}`; document.head.append(css);
  /* NOVA artwork: assets/nova.svg = Open Doodles "reading" by Pablo Stanley (CC0 1.0), recoloured, with original goggles and a small paper plane added. Loaded once from the same origin and cached; no external requests. */
  let ART = null, ASKED = false; const waiting = new Set();
  const loadArt = () => { if (ASKED) return; ASKED = true; fetch("assets/nova.svg").then(r => r.ok ? r.text() : "").then(x => { const i = x.indexOf("<g"), j = x.lastIndexOf("</svg>"); ART = i > -1 && j > i ? x.slice(i, j) : ""; waiting.forEach(f => f()); waiting.clear(); }).catch(() => { ART = ""; }); };
  const extras = `<g class="nova-q"><circle cx="420" cy="120" r="40" fill="${C.ochre}"/><text x="420" y="140" text-anchor="middle" font-size="54" font-weight="700" fill="${C.ivory}" font-family="Georgia,serif">?</text></g><g class="nova-spark" fill="${C.ochre}"><path d="M420 70l11 31 31 11-31 11-11 31-11-31-31-11 31-11z"/></g>`;
  const fill = (el, state) => { if (ART === null) return; el.querySelector("svg g[data-nova]").innerHTML = `<rect x="300" y="0" width="460" height="460" fill="${C.ivory}"/>${ART}${extras}`; };
  const avatar = state => { const a = svg(46, "330 20 420 420", "NOVA, the little researcher", `<g data-nova="${state}"><rect x="300" y="0" width="460" height="460" fill="${C.ivory}"/></g>`);
    if (ART === null) { loadArt(); waiting.add(() => fill(a, state)); } else fill(a, state); return a; };
  const pip = state => { const d = document.createElement("span"); d.className = "pip"; d.dataset.pip = state; d.append(svg(26, "0 0 40 40", "PIP, the paper pilot", `<path d="M3 20L37 5 25 36 19 24z" fill="${C.paper}" stroke="${C.ochre}" stroke-width="1.4" stroke-linejoin="round"/><path d="M19 24L37 5" stroke="${C.ochre}" stroke-width="1.2"/><path d="M19 24l-1 9 7-3" fill="#E5C25A" stroke="${C.ochre}" stroke-width="1"/><circle cx="24" cy="16" r="1.6" fill="${C.ink}"/><g class="pip-ck"><circle cx="33" cy="32" r="6" fill="${C.sage}"/><path d="M30 32l2 2 4-4" stroke="${C.ivory}" stroke-width="1.8" fill="none"/></g>`)); return d; };
  root.AeroNova = { avatar, pip, state: s => s };
})(window);

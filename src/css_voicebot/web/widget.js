/* Embed script for a customer portal (e.g. myCSS): one <script src=".../widget.js" defer></script>.
 *
 * Adds an "assistance" launcher at the bottom right. Its help menu keeps the portal's existing
 * channels (contact centre, medical advice) and adds the voice assistant, which opens as a panel
 * (an iframe of /assistant) or full screen on small screens. No portal data is read or sent:
 * the assistant only gets what the user types or says in it.
 *
 * Options as data attributes on the script tag:
 *   data-lang="de|fr|it|en"      language of the launcher and the assistant (default: <html lang>)
 *   data-contact-url="https://…"  where "contact centre" / "medical advice" link to
 *   data-open="true"             open the assistant right away (demo)
 *   data-mascot="2d"             keep the flat SVG penguin (no WebGL / three.js download)
 */
(function () {
  "use strict";
  var script = document.currentScript;
  var base = new URL(script.src).origin;
  var lang = (script.dataset.lang || document.documentElement.lang || "de").slice(0, 2);
  var contactUrl = script.dataset.contactUrl || "#";

  var TEXTS = {
    de: { assist: "Brauchen Sie Hilfe?", help: "Hilfe erhalten", bot: "Digitaler Assistent", botSub: "Franchise & Selbstbehalt einfach erklärt · sprechen oder tippen", beta: "Beta",
          contact: "Kundencenter", contactSub: "Telefon und Kontaktformular", med: "Medizinische Beratung 24 h", medSub: "Telefonische Gesundheitsberatung", close: "Schliessen" },
    fr: { assist: "Besoin d'aide ?", help: "Obtenir de l'aide", bot: "Assistant numérique", botSub: "Franchise et quote-part expliquées simplement · parler ou écrire", beta: "Bêta",
          contact: "Service clientèle", contactSub: "Téléphone et formulaire de contact", med: "Conseil médical 24 h/24", medSub: "Conseil santé par téléphone", close: "Fermer" },
    it: { assist: "Serve aiuto?", help: "Ottenere aiuto", bot: "Assistente digitale", botSub: "Franchigia e aliquota spiegate semplicemente · parlare o scrivere", beta: "Beta",
          contact: "Servizio clienti", contactSub: "Telefono e modulo di contatto", med: "Consulenza medica 24 h", medSub: "Consulenza sanitaria telefonica", close: "Chiudi" },
    en: { assist: "Do you need assistance?", help: "Get help", bot: "Digital assistant", botSub: "Deductible & co-payment explained · speak or type", beta: "Beta",
          contact: "Contact centre", contactSub: "Phone and contact form", med: "24-hr medical advice", medSub: "Health advice by phone", close: "Close" }
  };
  if (!TEXTS[lang]) lang = "de";
  var T = TEXTS[lang];

  var css = [
    ".vb-launch{position:fixed;right:28px;bottom:22px;z-index:2147483000;display:flex;align-items:center;gap:10px;",
    "background:#fff;border:1px solid #d7e6f3;box-shadow:0 6px 22px rgba(11,42,91,.16);font:500 16px/1.2 system-ui,-apple-system,'Segoe UI',sans-serif;color:#0b2a5b;cursor:pointer;padding:6px 18px 6px 8px;border-radius:32px}",
    ".vb-launch:hover,.vb-launch[aria-expanded=true]{background:#f2f8fd}",
    ".vb-face{width:46px;height:46px;border-radius:50%;background:#e8f6fd;border:2px solid #00A5DF;display:grid;place-items:center;overflow:hidden;transition:transform .15s}",
    ".vb-face img{width:42px;height:42px;display:block}",
    ".vb-face{position:relative}.vb-face.has3d{overflow:visible;background:#e8f6fd}",
    ".vb-stage{position:absolute;left:-14px;top:-26px;width:74px;height:74px;pointer-events:none}",
    ".vb-launch:hover .vb-face{transform:translateY(-2px) rotate(-4deg)}",
    "@media (prefers-reduced-motion:reduce){.vb-face{transition:none}.vb-launch:hover .vb-face{transform:none}}",
    ".vb-dim{position:fixed;inset:0;background:rgba(15,23,42,.28);z-index:2147482998;display:none}",
    ".vb-menu{position:fixed;right:28px;bottom:86px;z-index:2147482999;width:300px;background:#fff;border-radius:10px;",
    "box-shadow:0 12px 40px rgba(15,23,42,.22);font:15px/1.35 system-ui,-apple-system,'Segoe UI',sans-serif;color:#0b2a5b;overflow:hidden;display:none}",
    ".vb-menu h2{font-size:18px;font-weight:500;margin:0;padding:18px 18px 14px;border-bottom:1px solid #e6eaf0}",
    ".vb-item{display:flex;align-items:center;gap:12px;width:100%;text-align:left;padding:14px 18px;border:0;border-bottom:1px solid #e6eaf0;",
    "background:#fff;color:inherit;font:inherit;text-decoration:none;cursor:pointer}",
    ".vb-item:last-child{border-bottom:0}.vb-item:hover{background:#f5f7fb}",
    ".vb-item b{font-weight:600;display:block}.vb-item small{color:#51607a;font-size:13px}",
    ".vb-item .vb-chev{margin-left:auto;color:#51607a}",
    ".vb-item.vb-bot{background:#f0f6ff}.vb-item.vb-bot:hover{background:#e4effe}",
    ".vb-ico{flex:none;width:34px;height:34px;border-radius:50%;background:#1d5fbf;color:#fff;display:grid;place-items:center}",
    ".vb-ico svg{width:18px;height:18px}",
    ".vb-ico-p{background:#fff;border:2px solid #00A5DF;overflow:hidden}.vb-ico-p img{width:32px;height:32px}",
    ".vb-tag{display:inline-block;margin-left:6px;padding:1px 6px;border-radius:6px;background:#dbe8fb;color:#1d4f9a;font-size:11px;font-weight:600;vertical-align:1px}",
    ".vb-panel{position:fixed;right:24px;bottom:24px;z-index:2147483001;width:420px;height:min(720px,calc(100vh - 48px));",
    "border:0;border-radius:14px;box-shadow:0 18px 60px rgba(15,23,42,.30);background:#fff;display:none}",
    "@media (max-width:560px){.vb-panel{inset:0;width:100vw;height:100%;max-width:100vw;border-radius:0}.vb-menu{left:12px;right:12px;width:auto}}"
  ].join("");
  var style = document.createElement("style");
  style.textContent = css;
  document.head.appendChild(style);

  var mascot = '<img src="' + base + '/static/penguin-head.svg" alt="" width="40" height="40">';
  var phone = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 4h3l2 5-2.5 1.5a11 11 0 0 0 6 6L15 14l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/></svg>';
  var mic = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';

  var dim = document.createElement("div");
  dim.className = "vb-dim";
  var launch = document.createElement("button");
  launch.className = "vb-launch";
  launch.type = "button";
  launch.setAttribute("aria-expanded", "false");
  launch.setAttribute("aria-haspopup", "menu");
  launch.innerHTML = '<span class="vb-face">' + mascot + "</span><span>" + T.assist + "</span>";

  var menu = document.createElement("div");
  menu.className = "vb-menu";
  menu.setAttribute("role", "menu");
  menu.innerHTML =
    "<h2>" + T.help + "</h2>" +
    '<button class="vb-item vb-bot" role="menuitem" data-open-bot><span class="vb-ico vb-ico-p">' + mascot + "</span><span><b>" + T.bot +
    '<span class="vb-tag">' + T.beta + "</span></b><small>" + T.botSub + '</small></span><span class="vb-chev">›</span></button>' +
    '<a class="vb-item" role="menuitem" target="_blank" rel="noopener" href="' + contactUrl + '"><span><b>' + T.contact + "</b><small>" + T.contactSub +
    '</small></span><span class="vb-chev">›</span></a>' +
    '<a class="vb-item" role="menuitem" target="_blank" rel="noopener" href="' + contactUrl + '"><span><b>' + T.med + "</b><small>" + T.medSub +
    '</small></span><span class="vb-chev">›</span></a>';

  var panel = document.createElement("iframe");
  panel.className = "vb-panel";
  panel.title = T.bot;
  panel.allow = "microphone";

  function setMenu(open) {
    menu.style.display = open ? "block" : "none";
    dim.style.display = open ? "block" : "none";
    launch.setAttribute("aria-expanded", String(open));
  }
  function openBot() {
    setMenu(false);
    if (!panel.src) panel.src = base + "/assistant?lang=" + encodeURIComponent(lang) + "&embedded=1";
    panel.style.display = "block";
    launch.style.display = "none";
  }
  function closeBot() {
    panel.style.display = "none";
    launch.style.display = "";
    launch.focus();
  }

  launch.addEventListener("click", function () { setMenu(menu.style.display !== "block"); });
  dim.addEventListener("click", function () { setMenu(false); });
  menu.querySelector("[data-open-bot]").addEventListener("click", openBot);
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") setMenu(false); });
  window.addEventListener("message", function (e) {
    if (e.origin === base && e.data && e.data.type === "vb-close") closeBot();
  });

  // 3D penguin on the launcher (loaded after the page; the SVG stays if WebGL is missing).
  var penguin = null;
  function mount3d() {
    import(base + "/static/penguin3d.js").then(function (mod) {
      var face = launch.querySelector(".vb-face"), stage = document.createElement("span");
      stage.className = "vb-stage"; face.appendChild(stage);
      penguin = mod.mountPenguin(stage, { scale: 1.05, interactive: true });
      if (!penguin) { stage.remove(); return; }
      face.classList.add("has3d"); face.querySelector("img").style.visibility = "hidden";
      setTimeout(function () { penguin.wave(); }, 800);
      setInterval(function () { if (menu.style.display !== "block" && panel.style.display !== "block") penguin.wave(); }, 15000);
      launch.addEventListener("mouseenter", function () { penguin.hop(); });
    }).catch(function (e) { console.warn("3D mascot not available", e); });
  }

  function mount() {
    document.body.appendChild(dim);
    document.body.appendChild(menu);
    document.body.appendChild(launch);
    document.body.appendChild(panel);
    if (script.dataset.open === "true") openBot();
    if (script.dataset.mascot !== "2d") (window.requestIdleCallback || setTimeout)(mount3d);
  }
  if (document.body) mount(); else document.addEventListener("DOMContentLoaded", mount);
})();

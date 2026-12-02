/* Frank Takes It: analítica (Google Analytics 4) con consentimiento.
   Pon aquí tu ID de medición (formato G-XXXXXXXXXX). Mientras sea el de ejemplo, no se envía nada. */
(function () {
  var GA_ID = "G-HEDPN0S5PC";
  var KEY = "ft_consent";
  var enabled = /^G-[A-Z0-9]{6,}$/.test(GA_ID) && GA_ID !== "G-XXXXXXXXXX";

  window.dataLayer = window.dataLayer || [];
  function gtag() { dataLayer.push(arguments); }
  window.gtag = gtag;

  function get() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function set(v) { try { localStorage.setItem(KEY, v); } catch (e) {} }

  // Sin aviso de cookies (decisión de Adrian): analítica concedida por defecto, anonimizada.
  gtag("consent", "default", { ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied", analytics_storage: "granted" });

  if (enabled) {
    var s = document.createElement("script");
    s.async = true; s.src = "https://www.googletagmanager.com/gtag/js?id=" + GA_ID;
    document.head.appendChild(s);
    gtag("js", new Date());
    gtag("config", GA_ID, { anonymize_ip: true });
  }

  function ev(name, params) { if (enabled) gtag("event", name, params || {}); }

  // Eventos clave
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (f && f.name === "free-guide") ev("generate_lead", { form: "free-guide", source: (f.querySelector("[name=source]") || {}).value });
  }, true);

  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a) return;
    var h = a.getAttribute("href") || "";
    if (h.indexOf("payhip.com") > -1) ev("begin_checkout", { item_name: "Frank's 30-Day Reset", value: 19.99, currency: "USD", link_url: h });
    else if (/youtube|instagram|tiktok|facebook/.test(h)) ev("social_click", { link_url: h });
    else if (/\.pdf($|\?)/.test(h)) ev("file_download", { link_url: h });
  }, true);

  if (location.pathname.indexOf("/free/thanks") === 0) ev("lead_confirmed");

  // Formulario de la guía gratis: alta en Brevo (lista FREE GUIDE, arranca la secuencia de emails)
  // Después lleva a /free/thanks/.
  var BREVO = "https://923ba318.sibforms.com/serve/MUIFAC2NduMfeZt17XWh9OcGtaIf40cGDJmbgTRoV2BX6hoNBLxaDJrscSPi9oRA2BzdFDjsidTpa6vzYsTWnBTzYFCrQ_DqQEeJgjMEYstNQQj-crWyF0GunEJBYzljlel-jSwiiOhmTbCAt06LgI86LR1O0x808nLtYgaEJI0s38s1r0vtAfW7pgpK_5F0BwLs7dYyYYVXnWxLsQ==";
  document.addEventListener("submit", function (e) {
    var f = e.target;
    if (!f || f.name !== "free-guide" || !window.fetch) return;
    e.preventDefault();
    var hp = f.querySelector("[name=company]");
    if (hp && hp.value) return; // bot
    var email = (f.querySelector("[name=email]") || {}).value || "";
    var b = new FormData();
    b.append("EMAIL", email); b.append("email_address_check", ""); b.append("locale", "en"); b.append("html_type", "simple");
    var btn = f.querySelector("button"); if (btn) { btn.disabled = true; btn.textContent = "Sending…"; }
    var go = function () { location.href = "/free/thanks/"; };
    fetch(BREVO, { method: "POST", mode: "no-cors", body: b }).then(go, go);
    setTimeout(go, 4000);
  });

})();

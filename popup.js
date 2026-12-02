/* Pop-up de captación: guía gratis → Brevo (lo envía analytics.js al enviar un form "free-guide") */
(function () {
  var K = "ft_pop", S = "ft_sub", DAYS = 7;
  function get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function set(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  if (get(S) || (+get(K) || 0) > Date.now()) return;
  var shown = false, el;
  function close(snooze) { if (el) el.remove(); el = null; if (snooze) set(K, String(Date.now() + DAYS * 864e5)); }
  function show() {
    if (shown) return; shown = true;
    el = document.createElement("div"); el.className = "pop"; el.setAttribute("role", "dialog"); el.setAttribute("aria-modal", "true"); el.setAttribute("aria-label", "Free guide");
    el.innerHTML = '<div class="pop-box"><button class="pop-x" type="button" aria-label="Close">×</button>' +
      '<img class="pop-av" src="/img/avatar.jpg" alt="Frank"><div class="lmk">FREE GUIDE</div>' +
      '<h2>Before you go, Frank has a free gift</h2>' +
      '<p>“5 Supplements to Check After 60”: what 13 studies really say, in a 10-page PDF. Plus Frank\'s weekly tips by email.</p>' +
      '<form class="lm" name="free-guide" method="POST" action="https://923ba318.sibforms.com/serve/MUIFAC2NduMfeZt17XWh9OcGtaIf40cGDJmbgTRoV2BX6hoNBLxaDJrscSPi9oRA2BzdFDjsidTpa6vzYsTWnBTzYFCrQ_DqQEeJgjMEYstNQQj-crWyF0GunEJBYzljlel-jSwiiOhmTbCAt06LgI86LR1O0x808nLtYgaEJI0s38s1r0vtAfW7pgpK_5F0BwLs7dYyYYVXnWxLsQ==">' +
      '<input type="hidden" name="source" value="popup"><p hidden><label>Leave empty <input name="company"></label></p>' +
      '<input type="email" name="email" placeholder="Your best email" required autocomplete="email" aria-label="Email">' +
      '<button class="btn" type="submit">Send me the free guide →</button></form>' +
      '<div class="small">No spam. Unsubscribe anytime.</div></div>';
    document.body.appendChild(el);
    el.querySelector(".pop-x").onclick = function () { close(true); };
    el.addEventListener("click", function (e) { if (e.target === el) close(true); });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(true); });
    el.querySelector("form").addEventListener("submit", function () { set(S, "1"); }, true);
    var i = el.querySelector("input[type=email]"); if (i) setTimeout(function () { try { i.focus({ preventScroll: true }); } catch (e) {} }, 50);
  }
  var t = setTimeout(show, 25000);
  function sc() { var h = document.documentElement; if ((window.scrollY + innerHeight) / h.scrollHeight > 0.6) { window.removeEventListener("scroll", sc); clearTimeout(t); setTimeout(show, 1500); } }
  window.addEventListener("scroll", sc, { passive: true });
  document.addEventListener("mouseout", function (e) { if (!e.relatedTarget && e.clientY < 8 && innerWidth > 800) show(); });
})();

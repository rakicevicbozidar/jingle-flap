(function () {
  var splash = document.getElementById("jf-splash");
  var btn = document.getElementById("jf-start");
  if (!splash || !btn) return;
  if (/[?&]nosplash\b/.test(location.search)) { splash.remove(); return; }
  var snow = splash.querySelector(".jf-snow");
  for (var i = 0; i < 40; i++) {            // a little CSS snowfall
    var f = document.createElement("i");
    f.style.left = (Math.random() * 100) + "vw";
    f.style.setProperty("--dx", (Math.random() * 80 - 40) + "px");
    f.style.animationDuration = (6 + Math.random() * 8) + "s";
    f.style.animationDelay = (-Math.random() * 12) + "s";
    f.style.width = f.style.height = (3 + Math.random() * 5) + "px";
    snow.appendChild(f);
  }
  var native = null, started = false, ready = false;
  function findNative() {                    // pygbag's own "Ready to start! Please click/touch page" element
    var all = document.body.getElementsByTagName("*");
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      if (splash.contains(el) || el.children.length) continue;
      if (/ready to start/i.test(el.textContent || "")) return el;
    }
    return null;
  }
  function hideNative(el) { if (el) { el.style.setProperty("opacity", "0", "important"); } }
  function enable() {
    if (ready) return; ready = true;
    btn.disabled = false; btn.textContent = "Click to start"; btn.className = "jf-ready";
    splash.classList.add("jf-loaded"); btn.focus({ preventScroll: true });
  }
  function poll() {
    native = native || findNative();
    if (native) { hideNative(native); enable(); }
  }
  var t0 = Date.now();
  var timer = setInterval(function () {
    poll();
    if (!ready && Date.now() - t0 > 45000) enable();     // never leave the player stuck behind the splash
    if (ready) clearInterval(timer);
  }, 250);
  new MutationObserver(poll).observe(document.body, { childList: true, subtree: true, characterData: true });
  function start() {
    if (!ready || started) return; started = true;
    native = native || findNative();
    try { if (native) native.click(); } catch (e) {}      // this click is what lets the browser play sound
    splash.classList.add("jf-hide");
    setTimeout(function () { splash.remove(); }, 700);
  }
  btn.addEventListener("click", start);
})();

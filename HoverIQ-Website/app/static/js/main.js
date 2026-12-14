/* HoverIQ site interactions. Vanilla JS, no dependencies. */
(function () {
  "use strict";
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- Header: transparent over hero, solid after 80px ---------- */
  const header = $("#siteHeader");
  if (header) {
    const onScroll = () => header.classList.toggle("is-solid", window.scrollY > 80 || document.body.classList.contains("no-hero"));
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* ---------- Mega menus ---------- */
  let openMega = null;
  const closeMega = () => {
    if (!openMega) return;
    openMega.btn.setAttribute("aria-expanded", "false");
    openMega.panel.classList.remove("open");
    openMega = null;
  };
  $$("[data-mega]").forEach((btn) => {
    const panel = document.getElementById(btn.dataset.mega);
    const open = () => {
      if (openMega && openMega.panel !== panel) closeMega();
      btn.setAttribute("aria-expanded", "true");
      panel.classList.add("open");
      openMega = { btn, panel };
    };
    btn.addEventListener("click", (e) => { e.stopPropagation(); panel.classList.contains("open") ? closeMega() : open(); });
    let t;
    const li = btn.parentElement;
    li.addEventListener("mouseenter", () => { if (window.innerWidth > 1100) { clearTimeout(t); open(); } });
    li.addEventListener("mouseleave", () => { t = setTimeout(closeMega, 180); });
    panel.addEventListener("mouseenter", () => clearTimeout(t));
  });
  document.addEventListener("click", (e) => { if (openMega && !openMega.panel.contains(e.target)) closeMega(); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") { closeMega(); closeDrawers(); } });

  /* ---------- Mobile drawer ---------- */
  const drawer = $("#drawerNav");
  const toggle = $("#menuToggle");
  if (drawer && toggle) {
    const setOpen = (v) => {
      drawer.classList.toggle("open", v);
      drawer.setAttribute("aria-hidden", String(!v));
      toggle.setAttribute("aria-expanded", String(v));
      document.body.style.overflow = v ? "hidden" : "";
    };
    toggle.addEventListener("click", () => setOpen(true));
    $("#menuClose").addEventListener("click", () => setOpen(false));
    $$("a", drawer).forEach((a) => a.addEventListener("click", () => setOpen(false)));
  }

  /* ---------- Hero carousel ---------- */
  const hero = $(".hero[data-carousel]");
  if (hero) {
    const slides = $$(".hero-slide", hero);
    const dots = $$(".hero-dot", hero);
    const pauseBtn = $(".hero-pause", hero);
    let i = 0, timer = null, paused = reduceMotion;
    const show = (n) => {
      slides[i].classList.remove("active"); dots[i] && dots[i].classList.remove("active");
      slides[i].setAttribute("aria-hidden", "true");
      i = (n + slides.length) % slides.length;
      slides[i].classList.add("active"); dots[i] && dots[i].classList.add("active");
      slides[i].setAttribute("aria-hidden", "false");
      // restart dot animation
      if (dots[i]) { dots[i].classList.remove("active"); void dots[i].offsetWidth; dots[i].classList.add("active"); }
    };
    const play = () => { clearInterval(timer); if (!paused && slides.length > 1) timer = setInterval(() => show(i + 1), 7000); };
    dots.forEach((d, n) => d.addEventListener("click", () => { show(n); play(); }));
    hero.addEventListener("mouseenter", () => { clearInterval(timer); hero.classList.add("paused"); });
    hero.addEventListener("mouseleave", () => { hero.classList.remove("paused"); play(); });
    if (pauseBtn) pauseBtn.addEventListener("click", () => {
      paused = !paused; hero.classList.toggle("paused", paused);
      pauseBtn.setAttribute("aria-label", paused ? "Play slideshow" : "Pause slideshow");
      pauseBtn.innerHTML = paused ? '<svg class="icon icon-sm" viewBox="0 0 24 24"><path d="m6 3 14 9-14 9z"/></svg>' : '<svg class="icon icon-sm" viewBox="0 0 24 24"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>';
      play();
    });
    let sx = 0;
    hero.addEventListener("touchstart", (e) => { sx = e.touches[0].clientX; }, { passive: true });
    hero.addEventListener("touchend", (e) => { const dx = e.changedTouches[0].clientX - sx; if (Math.abs(dx) > 50) { show(i + (dx < 0 ? 1 : -1)); play(); } });
    play();
  }

  /* ---------- Reveal on scroll + counters ---------- */
  const counters = (el) => {
    const target = parseInt(el.dataset.count, 10) || 0;
    if (reduceMotion) { el.textContent = target; return; }
    const start = performance.now(), dur = 1400;
    const step = (t) => {
      const p = Math.min(1, (t - start) / dur);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => {
      entries.forEach((en) => {
        if (!en.isIntersecting) return;
        en.target.classList.add("in");
        $$("[data-count]", en.target).forEach(counters);
        if (en.target.dataset.count) counters(en.target);
        io.unobserve(en.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.08 });
    $$(".reveal, [data-count]").forEach((el) => io.observe(el));
  } else {
    $$(".reveal").forEach((el) => el.classList.add("in"));
  }

  /* ---------- Side drawers (leadership bios, apply form) ---------- */
  let lastFocus = null;
  function openDrawer(id) {
    const d = document.getElementById(id);
    if (!d) return;
    lastFocus = document.activeElement;
    d.classList.add("open");
    document.body.style.overflow = "hidden";
    const f = d.querySelector("input, textarea, select, button.close");
    f && f.focus();
  }
  function closeDrawers() {
    $$(".side-drawer.open").forEach((d) => d.classList.remove("open"));
    document.body.style.overflow = "";
    lastFocus && lastFocus.focus && lastFocus.focus();
  }
  window.HQ = Object.assign(window.HQ || {}, { openDrawer, closeDrawers });
  $$("[data-drawer]").forEach((b) => b.addEventListener("click", () => openDrawer(b.dataset.drawer)));
  $$(".side-drawer [data-close]").forEach((b) => b.addEventListener("click", closeDrawers));
  const auto = $(".side-drawer[data-autoopen]");
  if (auto) openDrawer(auto.id);

  /* ---------- Tabs ---------- */
  $$("[data-tabs]").forEach((wrap) => {
    const tabs = $$(".tab", wrap);
    tabs.forEach((t) => t.addEventListener("click", () => {
      tabs.forEach((x) => { x.classList.remove("active"); x.setAttribute("aria-selected", "false"); });
      t.classList.add("active"); t.setAttribute("aria-selected", "true");
      const root = wrap.parentElement;
      $$(".tab-panel", root).forEach((p) => { p.hidden = p.id !== t.dataset.target; });
    }));
  });

  /* ---------- Toasts ---------- */
  window.HQ.toast = function (msg, kind) {
    const box = $("#toasts");
    if (!box) return alert(msg);
    const el = document.createElement("div");
    el.className = "toast " + (kind || "");
    el.setAttribute("role", "status");
    el.textContent = msg;
    box.appendChild(el);
    setTimeout(() => el.remove(), 5000);
  };
  $$("#toasts .toast").forEach((t) => setTimeout(() => t.remove(), 6000));

  /* ---------- Cookie consent ---------- */
  const bar = $("#cookieBar");
  let consent = null;
  try { consent = localStorage.getItem("hq-consent"); } catch (e) { /* storage blocked */ }
  if (bar && !consent) setTimeout(() => bar.classList.add("show"), 1200);
  $$("[data-consent]").forEach((b) => b.addEventListener("click", () => {
    try { localStorage.setItem("hq-consent", b.dataset.consent); } catch (e) { /* ignore */ }
    bar.classList.remove("show");
    if (b.dataset.consent === "all") loadAnalytics();
  }));
  function loadAnalytics() {
    const id = (window.HQ || {}).ga;
    if (!id) return;
    const s = document.createElement("script");
    s.async = true; s.src = "https://www.googletagmanager.com/gtag/js?id=" + id;
    document.head.appendChild(s);
    window.dataLayer = window.dataLayer || [];
    window.gtag = function () { window.dataLayer.push(arguments); };
    window.gtag("js", new Date()); window.gtag("config", id, { anonymize_ip: true });
  }
  if (consent === "all") loadAnalytics();

  /* ---------- Back to top ---------- */
  const top = $("#toTop");
  if (top) {
    window.addEventListener("scroll", () => top.classList.toggle("show", window.scrollY > 900), { passive: true });
    top.addEventListener("click", () => window.scrollTo({ top: 0, behavior: reduceMotion ? "auto" : "smooth" }));
  }

  /* ---------- File inputs: show chosen file name, drag and drop styling ---------- */
  $$(".file-drop").forEach((drop) => {
    const input = $("input[type=file]", drop);
    const out = $(".file-name", drop);
    if (!input) return;
    input.addEventListener("change", () => {
      const f = input.files[0];
      if (out) out.textContent = f ? `${f.name} · ${(f.size / 1024 / 1024).toFixed(2)} MB` : "";
    });
    ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, () => drop.classList.add("drag")));
    ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, () => drop.classList.remove("drag")));
  });

  /* ---------- Prevent double submits ---------- */
  $$("form[data-once]").forEach((f) => f.addEventListener("submit", () => {
    const b = $("button[type=submit]", f);
    if (b) { b.classList.add("is-loading"); b.dataset.label = b.textContent; b.textContent = "Sending…"; }
  }));

  /* ---------- Presence: office list drives the map ---------- */
  const offices = $$(".office-card");
  const frame = $("#mapFrame");
  offices.forEach((card) => card.addEventListener("click", () => {
    offices.forEach((c) => c.classList.remove("active"));
    card.classList.add("active");
    const lat = card.dataset.lat, lng = card.dataset.lng;
    if (window.HQMap && window.HQMap.focus) window.HQMap.focus(lat, lng, card.dataset.idx);
    else if (frame) frame.src = `https://www.google.com/maps?q=${lat},${lng}&z=15&output=embed`;
  }));

  /* ---------- Product filter chips on catalogue ---------- */
  $$("[data-filter-chip]").forEach((chip) => chip.addEventListener("click", (e) => {
    e.preventDefault();
    const val = chip.dataset.filterChip;
    $$("[data-filter-chip]").forEach((c) => c.classList.toggle("active", c === chip));
    $$("[data-industry]").forEach((card) => { card.style.display = !val || card.dataset.industry === val ? "" : "none"; });
    history.replaceState(null, "", val ? `?industry=${val}` : location.pathname);
  }));

  /* ---------- Small helper for fetch with CSRF ---------- */
  window.HQ.post = async function (url, data, isForm) {
    const opts = { method: "POST", headers: { "X-CSRF-Token": (window.HQ || {}).csrf || document.body.dataset.csrf } };
    if (isForm) opts.body = data;
    else { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(data || {}); }
    const res = await fetch(url, opts);
    let json = {};
    try { json = await res.json(); } catch (e) { /* not json */ }
    if (!res.ok) throw Object.assign(new Error(json.error || "Request failed"), { data: json, status: res.status });
    return json;
  };
})();

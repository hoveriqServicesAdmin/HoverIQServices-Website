/* Estimate studio: live progress over Server-Sent Events, summary tabs, what-if recalculation. */
(function () {
  "use strict";
  const S = window.STUDIO || {};
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const STEPS = ["describe", "breakdown", "plan", "cost", "summary"];
  const LABEL = { read: "breakdown", breakdown: "breakdown", validate: "breakdown", plan: "plan", cost: "cost", summary: "summary" };
  const COLORS = ["#2F6BFF", "#7C9CF5", "#F2A93B", "#12A150", "#7C3AED", "#0EA5A4", "#D93636", "#5A6474"];

  let est = S.est, currency = { code: "INR", rate: 1, symbol: "₹" }, data = null, options = { maintenance_years: 1, squads: 1, currency: "INR", excluded: [] };
  const epics = {};
  let sprintCount = 0, totalSprints = 0, storyCount = 0;

  /* ---------- formatting ---------- */
  function inr(n) {
    n = Math.round(n || 0);
    const s = String(Math.abs(n));
    let out = s.length > 3 ? s.slice(0, -3).replace(/\B(?=(\d{2})+(?!\d))/g, ",") + "," + s.slice(-3) : s;
    return (n < 0 ? "-" : "") + out;
  }
  function money(n, cur) {
    cur = cur || currency;
    if (!cur || cur.code === "INR") return "₹" + inr(n);
    return (cur.symbol || cur.code + " ") + Math.round((n || 0) / (cur.rate || 1)).toLocaleString("en-US");
  }
  function short(n, cur) {
    cur = cur || currency;
    if (!cur || cur.code === "INR") {
      if (n >= 1e7) return "₹" + (n / 1e7).toFixed(2) + " Cr";
      return "₹" + (n / 1e5).toFixed(1) + " L";
    }
    const v = n / (cur.rate || 1);
    return (cur.symbol || "") + (v >= 1e6 ? (v / 1e6).toFixed(2) + "M" : (v / 1e3).toFixed(0) + "K");
  }
  function countTo(el, value, fmt) {
    const start = parseFloat(el.dataset.v || "0"), t0 = performance.now(), dur = 700;
    el.dataset.v = value;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur), v = start + (value - start) * (1 - Math.pow(1 - p, 3));
      el.textContent = fmt(v);
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  /* ---------- stepper / progress ---------- */
  function setStep(key, done) {
    const idx = STEPS.indexOf(key);
    document.querySelectorAll("#stepper span").forEach((s, i) => {
      s.classList.toggle("done", i < idx || (done && i === idx));
      s.classList.toggle("now", i === idx && !done);
    });
  }
  function progress(pct, label) {
    if (pct != null) { $("progBar").style.width = pct + "%"; $("progPct").textContent = pct + "%"; }
    if (label) $("progLabel").textContent = label;
  }
  const statusItems = {};
  function status(step, label, state) {
    const list = $("statusList");
    let li = statusItems[step];
    if (!li || state === "info") {
      li = document.createElement("li");
      li.innerHTML = '<span class="st"></span><span class="tx"></span>';
      list.appendChild(li);
      if (state !== "info") statusItems[step] = li;
    }
    li.className = state || "";
    li.querySelector(".tx").textContent = label;
  }

  /* ---------- live backlog ---------- */
  function ensureEpic(e) {
    if (epics[e.id]) return epics[e.id];
    const card = document.createElement("div");
    card.className = "epic-card";
    card.innerHTML = `<header><strong>${esc(e.title)}</strong><span class="row" style="gap:6px"><span class="badge">${esc(e.priority || "Must")}</span><span class="badge badge-accent" data-n>0 stories</span></span></header><div class="stories"></div>`;
    card.querySelector("header").addEventListener("click", () => { const s = card.querySelector(".stories"); s.hidden = !s.hidden; });
    $("backlog").appendChild(card);
    epics[e.id] = { card, n: 0, pts: 0 };
    return epics[e.id];
  }
  function writing(on) {
    let w = $("writingNow");
    if (on && !w) { w = document.createElement("div"); w.className = "writing"; w.id = "writingNow"; w.innerHTML = '<span class="typing" style="padding:0"><i></i><i></i><i></i></span> Writing the next story…'; $("backlog").appendChild(w); }
    if (w) $("backlog").appendChild(w);
    if (!on && w) w.remove();
  }
  function addStory(epicId, st) {
    const e = epics[epicId] || ensureEpic({ id: epicId, title: "Other" });
    const el = document.createElement("div");
    el.className = "story";
    el.innerHTML = `<span class="pts">${esc(st.points)}</span><div><div class="t">${esc(st.title)}</div><div class="s">${esc(st.story || "")}</div></div><span class="badge">${esc(st.priority || "Must")}</span>`;
    e.card.querySelector(".stories").appendChild(el);
    e.n += 1; e.pts += st.points || 0;
    e.card.querySelector("[data-n]").textContent = `${e.n} stor${e.n === 1 ? "y" : "ies"} · ${e.pts} pts`;
    storyCount += 1;
    $("counts").textContent = `${Object.keys(epics).length} epics · ${storyCount} stories`;
    writing(true);
  }

  /* ---------- live estimate panel ---------- */
  function sprintBlock(kind) {
    const b = document.createElement("i");
    b.className = "on " + (kind === "setup" ? "setup" : kind === "hardening" ? "hard" : "");
    b.title = kind;
    $("sprintBlocks").appendChild(b);
  }
  function fillPanel(t) {
    if (!t) return;
    currency = t.currency || currency;
    countTo($("vSprints"), t.sprints, (v) => Math.round(v));
    $("vWeeks").textContent = `${t.weeks} weeks`;
    countTo($("vDev"), t.development, (v) => short(v));
    countTo($("vMaint"), t.maintenance, (v) => short(v));
    $("vTaxName").textContent = (t.tax && t.tax.name) || "Tax";
    countTo($("vTax"), t.tax_amount, (v) => short(v));
    countTo($("vTotal"), t.total, (v) => short(v));
    $("vTotalNote").textContent = `${money(t.total)} including tax`;
  }

  /* ---------- event stream ---------- */
  function connect(url) {
    setStep("breakdown");
    let es;
    try { es = new EventSource(url); } catch (e) { pollFallback(); return; }
    es.addEventListener("progress", (msg) => {
      const ev = JSON.parse(msg.data);
      handle(ev);
      if (ev.kind === "done" || ev.kind === "error") es.close();
    });
    es.onerror = () => { /* the browser reconnects automatically with Last-Event-ID */ };
  }
  function pollFallback() {
    const tick = async () => {
      const r = await fetch(est.data); const d = await r.json();
      if (["ready", "review", "sent"].includes(d.status)) loadSummary(); else setTimeout(tick, 1500);
    };
    tick();
  }
  function handle(ev) {
    switch (ev.kind) {
      case "step":
        if (ev.engine) $("engineBadge").textContent = ev.engine === "claude" ? "Claude-assisted" : "Rule-based";
        status(ev.step, ev.label, ev.state);
        progress(ev.percent, ev.state === "running" ? ev.label : null);
        setStep(LABEL[ev.step] || "breakdown", ev.state === "done" && ev.step === "summary");
        if (ev.step === "breakdown" && ev.state === "done") writing(false);
        break;
      case "info": status("info" + ev.seq, ev.label, "info"); break;
      case "reset": $("backlog").innerHTML = ""; Object.keys(epics).forEach((k) => delete epics[k]); storyCount = 0; break;
      case "epic": ensureEpic(ev.epic); progress(ev.percent); break;
      case "story": addStory(ev.epic_id, ev.story); progress(ev.percent); break;
      case "sprint":
        totalSprints = ev.total; sprintCount = ev.placed;
        sprintBlock(ev.sprint.kind);
        $("vSprints").textContent = `${ev.placed} of ${ev.total}`;
        $("vWeeks").textContent = `${ev.placed * 2} weeks`;
        countTo($("vDev"), ev.running_cost, (v) => short(v));
        progress(ev.percent, `Planning sprints: ${ev.placed} of ${ev.total} placed`);
        break;
      case "cost": fillPanel(ev.totals); progress(ev.percent); break;
      case "done":
        progress(100, "Your estimate is ready");
        setStep("summary", true);
        loadSummary();
        break;
      case "error":
        status("error", ev.label || "Something went wrong.", "info");
        progress(null, "We couldn't finish this estimate");
        window.HQ.toast("The estimate could not be completed. Our team has been notified.", "error");
        break;
    }
  }

  /* ---------- summary ---------- */
  async function loadSummary() {
    const r = await fetch(est.data);
    data = await r.json();
    options = Object.assign(options, data.options || {}, { excluded: (data.options && data.options.excluded) || [] });
    $("optMaint").value = String(options.maintenance_years ?? 1);
    $("optSquads").value = String(options.squads || 1);
    $("optCur").value = options.currency || "INR";
    if (!$("backlog").children.length || storyCount === 0) rebuildBacklog(data.backlog);
    progress(100, "Your estimate is ready");
    setStep("summary", true);
    status("summary", "Your estimate is ready", "done");
    $("engineBadge").textContent = data.engine === "claude" ? "Claude-assisted" : "Rule-based";
    renderAll(data.plan, data.totals);
    if (data.pdf) ["pdfBtn", "pdfBtn2"].forEach((id) => { const a = $(id); a.href = data.pdf; a.style.opacity = 1; a.style.pointerEvents = "auto"; a.removeAttribute("aria-disabled"); });
    $("reviewNote").hidden = data.engine !== "rules";
    $("summary").hidden = false;
    $("estPanel").classList.remove("mobile-sticky");
    $("sumTitle").textContent = `${data.ref} · version ${data.version}`;
    if (!S.scrolled) { S.scrolled = true; setTimeout(() => $("summary").scrollIntoView({ behavior: "smooth", block: "start" }), 400); }
  }
  function rebuildBacklog(b) {
    $("backlog").innerHTML = ""; Object.keys(epics).forEach((k) => delete epics[k]); storyCount = 0;
    (b.epics || []).forEach((e) => { ensureEpic(e); (e.stories || []).forEach((s) => addStory(e.id, s)); });
    writing(false);
  }
  function renderAll(plan, t) {
    currency = t.currency || currency;
    fillPanel(t);
    $("sprintBlocks").innerHTML = "";
    (plan.sprints || []).forEach((s) => sprintBlock(s.kind));
    const epicsN = (data.backlog.epics || []).length;
    const storiesN = (data.backlog.epics || []).reduce((a, e) => a + e.stories.length, 0);
    $("sumSub").textContent = `${epicsN} epics · ${storiesN} stories · ${t.sprints} sprints (${t.weeks} weeks) · ${t.team_name}${t.squads > 1 ? " ×" + t.squads : ""}`;

    // Overview
    $("t-overview").innerHTML = `
      <div class="kpis">
        <div class="kpi"><div class="v">${short(t.total)}</div><div class="l">Total incl. ${esc(t.tax.name)}</div></div>
        <div class="kpi"><div class="v">${t.weeks} wks</div><div class="l">${t.sprints} two-week sprints</div></div>
        <div class="kpi"><div class="v">${short(t.development)}</div><div class="l">Software development</div></div>
        <div class="kpi"><div class="v">${short(t.per_sprint)}</div><div class="l">Per sprint (${esc(t.team_name)})</div></div>
      </div>
      <div class="grid grid-2">
        <div><h3>Team per sprint</h3><table class="cost-table"><thead><tr><th>Role</th><th class="num">FTE</th><th class="num">Day rate</th></tr></thead><tbody>
          ${t.roles.map((r) => `<tr><td>${esc(r.role)}</td><td class="num">${r.fte}</td><td class="num">${money(r.day_rate)}</td></tr>`).join("")}</tbody></table></div>
        <div><h3>Cost by component</h3>${donut([["Resourcing", t.resourcing], ["Contingency", t.contingency], ["Maintenance", t.maintenance], ["Tax", t.tax_amount]])}</div>
      </div>
      ${t.optional_count ? `<div class="alert alert-info" style="margin-top:20px">Optional (Could-have) items: ${t.optional_count} stories, about ${money(t.optional_cost)} before tax, not included in the total.</div>` : ""}`;

    // Backlog with what-if checkboxes
    const ex = new Set(options.excluded || []);
    $("t-backlog").innerHTML = (data.backlog.epics || []).map((e) => `
      <div class="epic-card" style="margin-bottom:12px"><header><strong>${esc(e.title)}</strong><span class="badge">${esc(e.priority)}</span></header>
      <div class="stories">${e.stories.map((s) => `
        <label class="story ${ex.has(s.id) ? "excluded" : ""}" style="cursor:pointer">
          <input type="checkbox" data-story="${esc(s.id)}" ${ex.has(s.id) ? "" : "checked"} ${e.standard ? "disabled title='Always included'" : ""}>
          <div><div class="t">${esc(s.title)}</div><div class="s">${esc(s.story || "")}</div>
            ${(s.acceptance || []).length ? `<div class="s" style="margin-top:6px">${s.acceptance.map((a) => "✓ " + esc(a)).join("<br>")}</div>` : ""}</div>
          <span class="pts">${s.points}</span></label>`).join("")}</div></div>`).join("");
    $("t-backlog").querySelectorAll("[data-story]").forEach((cb) => cb.addEventListener("change", () => {
      const id = cb.dataset.story;
      options.excluded = (options.excluded || []).filter((x) => x !== id);
      if (!cb.checked) options.excluded.push(id);
      cb.closest(".story").classList.toggle("excluded", !cb.checked);
      recalc();
    }));

    // Plan (Gantt)
    const n = plan.sprints.length || 1;
    $("t-plan").innerHTML = `<div class="gantt">${plan.sprints.map((s, i) => `
      <div class="gantt-row"><div><strong>${esc(s.name.split(":")[0])}</strong><div class="muted small">Weeks ${i * 2 + 1}–${i * 2 + 2}</div></div>
      <div class="gantt-bar ${s.kind}"><span style="left:${(i / n) * 100}%;width:${Math.max(100 / n, 8)}%">${s.stories.length} stories · ${s.points} pts</span></div></div>`).join("")}</div>
      <div class="grid grid-2" style="margin-top:28px">${plan.sprints.map((s) => `<div class="card card-pad" style="padding:18px"><h4>${esc(s.name)}</h4><ul class="small muted" style="margin:0">${s.stories.map((x) => `<li>${esc(x.title)} <span class="badge">${x.points}</span></li>`).join("") || "<li>Buffer for fixes and polish</li>"}</ul></div>`).join("")}</div>`;

    // Cost table
    const maxEpic = Math.max(1, ...t.by_epic.map((e) => e.cost));
    $("t-cost").innerHTML = `
      <table class="cost-table"><thead><tr><th>Line</th><th>How it is calculated</th><th class="num">Amount</th></tr></thead><tbody>
        <tr><td>Resourcing</td><td class="muted">${t.sprints} sprints × ${money(t.per_sprint)} per sprint (${t.sprint_days} working days)</td><td class="num">${money(t.resourcing)}</td></tr>
        ${t.licences ? `<tr><td>Third-party licences</td><td class="muted">Supplied by HoverIQ</td><td class="num">${money(t.licences)}</td></tr>` : ""}
        <tr><td>Contingency</td><td class="muted">${t.contingency_pct}% of resourcing</td><td class="num">${money(t.contingency)}</td></tr>
        <tr class="strong"><td>Software development cost</td><td></td><td class="num">${money(t.development)}</td></tr>
        <tr><td>Software maintenance</td><td class="muted">${t.maintenance_pct}% of development × ${t.maintenance_years} year(s)</td><td class="num">${money(t.maintenance)}</td></tr>
        <tr class="strong"><td>Subtotal before tax</td><td></td><td class="num">${money(t.subtotal)}</td></tr>
        <tr><td>${esc(t.tax.name)}</td><td class="muted">${t.tax.rate_pct}% of subtotal${t.tax.note ? " · " + esc(t.tax.note) : ""}</td><td class="num">${money(t.tax_amount)}</td></tr>
        <tr class="grand"><td>Total estimate</td><td></td><td class="num">${money(t.total)}</td></tr>
        <tr><td>Infrastructure</td><td class="muted">Provided and paid by the client</td><td class="num">Excluded</td></tr>
      </tbody></table>
      <h3 style="margin-top:32px">Development cost by epic</h3>
      <div class="bar-list">${t.by_epic.map((e) => `<div class="bar"><span>${esc(e.epic)}</span><div class="track"><span style="width:${(e.cost / maxEpic) * 100}%"></span></div><strong class="num" style="text-align:right">${short(e.cost)}</strong></div>`).join("")}</div>
      <h3 style="margin-top:32px">Suggested payment milestones</h3>
      <table class="cost-table"><tbody>${t.milestones.map((m) => `<tr><td>${esc(m.label)}</td><td class="num">${money(m.amount)}</td></tr>`).join("")}</tbody></table>
      <p class="muted small">Milestone amounts are before tax.</p>`;

    // Assumptions
    const b = data.backlog;
    $("t-assume").innerHTML = `<ul class="check-list">
      <li>Infrastructure (cloud hosting, environments, domains, third-party subscriptions, app-store accounts) is provided and paid for by the client.</li>
      ${(b.infrastructure || []).map((x) => `<li>Client to provide: ${esc(x)}</li>`).join("")}
      ${(b.risks || []).map((x) => `<li>${esc(x)}</li>`).join("")}
      <li>Sprints are two weeks; each delivers at most ${plan.per_sprint_capacity / (plan.squads || 1)} stories per squad.</li>
      <li>Estimate valid until ${esc(data.valid_until || "")}; final scope and price are confirmed after a discovery workshop.</li></ul>
      ${(b.questions || []).length ? `<h3>Questions for you</h3><ul>${b.questions.map((q) => `<li>${esc(q)}</li>`).join("")}</ul>` : ""}`;
  }
  function donut(parts) {
    const total = parts.reduce((a, p) => a + (p[1] || 0), 0) || 1;
    let acc = 0;
    const r = 60, c = 2 * Math.PI * r;
    const segs = parts.map((p, i) => {
      const frac = (p[1] || 0) / total, len = frac * c;
      const s = `<circle r="${r}" cx="80" cy="80" fill="none" stroke="${COLORS[i]}" stroke-width="26" stroke-dasharray="${len} ${c - len}" stroke-dashoffset="${-acc}" transform="rotate(-90 80 80)"/>`;
      acc += len; return s;
    }).join("");
    return `<div class="donut-wrap"><svg width="160" height="160" viewBox="0 0 160 160" role="img" aria-label="Cost by component">${segs}<text x="80" y="76" text-anchor="middle" font-size="12" fill="#5A6474">Total</text><text x="80" y="96" text-anchor="middle" font-size="16" font-weight="700" fill="#0E1726">${short(total)}</text></svg>
      <div class="legend">${parts.map((p, i) => `<div><i style="background:${COLORS[i]}"></i>${esc(p[0])} · <strong>${short(p[1] || 0)}</strong> (${Math.round(((p[1] || 0) / total) * 100)}%)</div>`).join("")}</div></div>`;
  }

  /* ---------- what-if ---------- */
  let timer = null;
  function recalc() {
    clearTimeout(timer);
    timer = setTimeout(async () => {
      try {
        const res = await window.HQ.post(est.base + "/recalc", options);
        options = res.options;
        renderAll(res.plan, res.totals);
        $("saveVersion").hidden = false;
      } catch (e) { window.HQ.toast(e.message, "error"); }
    }, 250);
  }
  ["optMaint", "optSquads", "optCur"].forEach((id) => {
    const el = $(id);
    el && el.addEventListener("change", () => {
      options.maintenance_years = +$("optMaint").value; options.squads = +$("optSquads").value; options.currency = $("optCur").value;
      recalc();
    });
  });
  const sv = $("saveVersion");
  sv && sv.addEventListener("click", async () => {
    sv.classList.add("is-loading");
    try { const r = await window.HQ.post(est.base + "/version", options); location.href = r.url; }
    catch (e) { sv.classList.remove("is-loading"); window.HQ.toast(e.message, "error"); }
  });
  const em = $("emailBtn");
  em && em.addEventListener("click", async () => { try { const r = await window.HQ.post(est.base + "/email", {}); window.HQ.toast(r.message, "success"); } catch (e) { window.HQ.toast(e.message, "error"); } });
  const pr = $("proposalBtn");
  pr && pr.addEventListener("click", async () => {
    const note = prompt("Anything you'd like us to know for the proposal? (optional)") || "";
    try { const r = await window.HQ.post(est.base + "/proposal", { note }); window.HQ.toast(r.message, "success"); } catch (e) { window.HQ.toast(e.message, "error"); }
  });

  /* ---------- start ---------- */
  const form = $("studioForm");
  if (form) {
    const text = $("text");
    const wc = () => { $("wordCount").textContent = (text.value.trim().match(/\S+/g) || []).length; };
    text.addEventListener("input", wc);
    $("useExample").addEventListener("click", (e) => {
      e.preventDefault();
      $("title").value = "Clinic appointment and diagnostics app";
      text.value = "Patient app\n- Patients can register and log in with OTP\n- Patients can search doctors by speciality and book appointment slots\n- Patients pay online using UPI or cards\n- Patients receive SMS and WhatsApp reminders\n- Patients can view and download lab reports\n\nAdmin portal\n- Admin can manage doctors, schedules and holidays\n- Admin can view daily bookings dashboard and revenue reports\n- Export reports to Excel\n- Integrate with our existing lab system via API\n\nNice to have: video consultation in phase 2";
      wc();
    });
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = $("genBtn");
      btn.classList.add("is-loading"); btn.textContent = "Starting…";
      $("statusList").innerHTML = ""; $("backlog").innerHTML = "";
      try {
        const res = await window.HQ.post(S.startUrl, new FormData(form), true);
        est = { id: res.id, stream: res.stream, data: res.view + "/data", base: res.view };
        history.replaceState(null, "", res.view);
        $("inputPanel").querySelectorAll("input,textarea,select,button").forEach((x) => (x.disabled = true));
        btn.textContent = "Generating…";
        connect(res.stream);
      } catch (err) {
        btn.classList.remove("is-loading"); btn.textContent = "Generate estimate";
        window.HQ.toast(err.message || "Could not start the estimate", "error");
      }
    });
  } else if (est) {
    if (["ready", "review", "sent"].includes(est.status)) loadSummary();
    else connect(est.stream);
  }

  // Mobile: compact sticky estimate bar while generating.
  if (window.innerWidth < 900) $("estPanel").classList.add("mobile-sticky");
})();

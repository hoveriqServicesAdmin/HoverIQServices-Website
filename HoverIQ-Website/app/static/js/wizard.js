/* Candidate profile wizard: skills editor with type-ahead, work/education repeaters. */
(function () {
  "use strict";
  const form = document.getElementById("wizardForm");
  if (!form) return;
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------- Skills ---------- */
  const rows = document.getElementById("skillRows");
  if (rows) {
    const all = window.SKILLS_ALL || [];
    let mine = (window.SKILLS_MINE || []).map((s) => ({ name: s.name, proficiency: s.proficiency || 2, years: s.years || 1 }));
    const input = document.getElementById("skillInput");
    const list = document.getElementById("skillList");
    const empty = document.getElementById("skillEmpty");
    let hl = -1;
    const levels = [[1, "Beginner"], [2, "Intermediate"], [3, "Advanced"], [4, "Expert"]];
    const render = () => {
      rows.innerHTML = mine.map((s, i) => `
        <div class="skill-row" data-i="${i}">
          <strong class="name">${esc(s.name)}</strong>
          <select class="select" data-k="proficiency" aria-label="Proficiency for ${esc(s.name)}">${levels.map(([v, l]) => `<option value="${v}" ${+s.proficiency === v ? "selected" : ""}>${l}</option>`).join("")}</select>
          <input class="input" type="number" min="0" max="40" step="0.5" data-k="years" value="${esc(s.years)}" aria-label="Years using ${esc(s.name)}" title="Years">
          <button type="button" class="icon-btn" data-rm aria-label="Remove ${esc(s.name)}"><svg class="icon icon-sm" viewBox="0 0 24 24"><path d="M18 6 6 18M6 6l12 12"/></svg></button>
        </div>`).join("");
      empty.hidden = mine.length > 0;
    };
    const addSkill = (name) => {
      name = (name || "").trim();
      if (!name) return;
      const canonical = all.find((a) => a.toLowerCase() === name.toLowerCase()) || name;
      if (!mine.some((m) => m.name.toLowerCase() === canonical.toLowerCase())) mine.push({ name: canonical, proficiency: 2, years: 1 });
      input.value = ""; list.classList.remove("open"); render();
    };
    const suggest = () => {
      const q = input.value.trim().toLowerCase();
      if (!q) { list.classList.remove("open"); return; }
      const hits = all.filter((a) => a.toLowerCase().includes(q) && !mine.some((m) => m.name === a)).slice(0, 8);
      hl = -1;
      list.innerHTML = hits.map((h) => `<button type="button" role="option">${esc(h)}</button>`).join("") +
        (hits.some((h) => h.toLowerCase() === q) ? "" : `<button type="button" role="option" data-new>Add “${esc(input.value.trim())}”</button>`);
      list.classList.add("open");
    };
    input.addEventListener("input", suggest);
    input.addEventListener("keydown", (e) => {
      const opts = Array.from(list.querySelectorAll("button"));
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        hl = (hl + (e.key === "ArrowDown" ? 1 : -1) + opts.length) % opts.length;
        opts.forEach((o, i) => o.classList.toggle("hl", i === hl));
      } else if (e.key === "Enter") {
        e.preventDefault();
        const o = opts[hl];
        addSkill(o && !o.dataset.new ? o.textContent : input.value);
      }
    });
    list.addEventListener("click", (e) => { const b = e.target.closest("button"); if (b) addSkill(b.dataset.new ? input.value : b.textContent); });
    document.getElementById("skillAdd").addEventListener("click", () => addSkill(input.value));
    rows.addEventListener("change", (e) => { const r = e.target.closest(".skill-row"); if (r && e.target.dataset.k) mine[r.dataset.i][e.target.dataset.k] = e.target.value; });
    rows.addEventListener("click", (e) => { const r = e.target.closest(".skill-row"); if (r && e.target.closest("[data-rm]")) { mine.splice(+r.dataset.i, 1); render(); } });
    document.addEventListener("click", (e) => { if (!e.target.closest(".typeahead")) list.classList.remove("open"); });
    form.addEventListener("submit", () => { document.getElementById("skillsJson").value = JSON.stringify(mine); });
    render();
  }

  /* ---------- Repeaters: work, education, certifications ---------- */
  const defs = {
    work: { el: "workRows", data: window.WORK || [], out: "workJson", blank: { company: "", title: "", start: "", end: "", location: "", description: "", skills_used: "" },
      tpl: (w) => `
        <div class="form-row"><div class="field"><label>Job title</label><input class="input" data-k="title" value="${esc(w.title)}"></div>
          <div class="field"><label>Company</label><input class="input" data-k="company" value="${esc(w.company)}"></div></div>
        <div class="form-row"><div class="field"><label>Start (month)</label><input class="input" type="month" data-k="start" value="${esc(w.start)}"></div>
          <div class="field"><label>End (leave empty if current)</label><input class="input" type="month" data-k="end" value="${esc(w.end)}"></div></div>
        <div class="form-row"><div class="field"><label>Location</label><input class="input" data-k="location" value="${esc(w.location)}"></div>
          <div class="field"><label>Skills used</label><input class="input" data-k="skills_used" value="${esc(w.skills_used)}" placeholder="PySpark, Azure"></div></div>
        <div class="field"><label>What you did</label><textarea class="textarea" data-k="description" style="min-height:90px">${esc(w.description)}</textarea></div>` },
    edu: { el: "eduRows", data: window.EDU || [], out: "eduJson", blank: { institution: "", qualification: "", year: "" },
      tpl: (e) => `<div class="form-row"><div class="field"><label>Institution</label><input class="input" data-k="institution" value="${esc(e.institution)}"></div>
        <div class="field"><label>Qualification</label><input class="input" data-k="qualification" value="${esc(e.qualification)}"></div></div>
        <div class="field" style="max-width:200px"><label>Year</label><input class="input" data-k="year" value="${esc(e.year)}"></div>` },
    cert: { el: "certRows", data: window.CERT || [], out: "certJson", blank: { name: "", issuer: "", year: "" },
      tpl: (e) => `<div class="form-row"><div class="field"><label>Certification</label><input class="input" data-k="name" value="${esc(e.name)}"></div>
        <div class="field"><label>Issuer</label><input class="input" data-k="issuer" value="${esc(e.issuer)}"></div></div>
        <div class="field" style="max-width:200px"><label>Year</label><input class="input" data-k="year" value="${esc(e.year)}"></div>` },
  };
  Object.entries(defs).forEach(([key, d]) => {
    const host = document.getElementById(d.el);
    if (!host) return;
    const render = () => {
      host.innerHTML = d.data.map((item, i) => `<div class="repeater-item" data-i="${i}">
        <button type="button" class="icon-btn remove" aria-label="Remove"><svg class="icon icon-sm" viewBox="0 0 24 24"><path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg></button>${d.tpl(item)}</div>`).join("");
    };
    host.addEventListener("input", (e) => { const it = e.target.closest(".repeater-item"); if (it && e.target.dataset.k) d.data[+it.dataset.i][e.target.dataset.k] = e.target.value; });
    host.addEventListener("click", (e) => { const it = e.target.closest(".repeater-item"); if (it && e.target.closest(".remove")) { d.data.splice(+it.dataset.i, 1); render(); } });
    document.querySelectorAll(`[data-add="${key}"]`).forEach((b) => b.addEventListener("click", () => { d.data.push(Object.assign({}, d.blank)); render(); host.lastElementChild.querySelector("input").focus(); }));
    if (key === "work" && !d.data.length) d.data.push(Object.assign({}, d.blank));
    render();
    form.addEventListener("submit", () => { document.getElementById(d.out).value = JSON.stringify(d.data); });
  });
})();

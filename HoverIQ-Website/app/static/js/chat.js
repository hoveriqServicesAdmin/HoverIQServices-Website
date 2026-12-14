/* "Ask HoverIQ" chat assistant: FAQ answers + human handoff that emails businessops. */
(function () {
  "use strict";
  const panel = document.getElementById("chatPanel");
  if (!panel) return;
  const body = document.getElementById("chatBody");
  const bubble = document.getElementById("chatBubble");
  const input = document.getElementById("chatInput");
  const tip = document.getElementById("chatTip");
  const store = {
    get(k) { try { return sessionStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { sessionStorage.setItem(k, v); } catch (e) { /* ignore */ } },
  };
  let token = store.get("hq-chat");
  let started = false;
  let prefill = {};
  let handoffMsg = "";
  let lastQuestion = "";

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const scroll = () => { body.scrollTop = body.scrollHeight; };

  function add(html, who) {
    const el = document.createElement("div");
    el.className = "msg " + (who === "me" ? "me" : "bot");
    el.innerHTML = html;
    body.appendChild(el);
    scroll();
    return el;
  }
  function typing() {
    const el = document.createElement("div");
    el.className = "msg bot typing";
    el.innerHTML = "<i></i><i></i><i></i>";
    body.appendChild(el); scroll();
    return el;
  }
  function quick(replies) {
    const wrap = document.createElement("div");
    wrap.className = "quick";
    replies.forEach((r) => {
      const b = document.createElement("button");
      b.type = "button"; b.textContent = r;
      b.addEventListener("click", () => { wrap.remove(); send(r); });
      wrap.appendChild(b);
    });
    body.appendChild(wrap); scroll();
  }

  async function start() {
    if (started) return;
    started = true;
    try {
      const res = await window.HQ.post("/api/chat/start", { token, page_url: location.href });
      token = res.token; store.set("hq-chat", token);
      prefill = res.prefill || {};
      handoffMsg = res.handoff;
      if (res.history && res.history.length) {
        res.history.forEach((m) => add(m.sender === "visitor" ? esc(m.text) : m.text, m.sender === "visitor" ? "me" : "bot"));
      } else {
        add(`<p>${esc(res.greeting)}</p>`);
        quick(res.quick_replies || []);
      }
      document.getElementById("chatStatus").textContent = "Online · " + (res.hours || "");
    } catch (e) {
      add("<p>Sorry, the assistant is unavailable right now. Please use the contact form.</p>");
    }
  }

  async function send(text) {
    text = (text || "").trim();
    if (!text) return;
    lastQuestion = text;
    add(esc(text), "me");
    const t = typing();
    try {
      const res = await window.HQ.post("/api/chat/message", { token, text, scope: panel.dataset.scope || "" });
      await new Promise((r) => setTimeout(r, 350));
      t.remove();
      if (res.handoff) { add(res.html); handoffForm(text); return; }
      const m = add(res.html);
      if (res.related_url) {
        const a = document.createElement("a");
        a.href = res.related_url; a.className = "related"; a.textContent = (res.related_label || "Learn more") + " →";
        m.appendChild(a);
      }
      if (res.faq_id) {
        const fb = document.createElement("div");
        fb.className = "fb";
        fb.innerHTML = 'Was this helpful? <button type="button" data-v="1" aria-label="Yes">👍</button><button type="button" data-v="0" aria-label="No">👎</button>';
        fb.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
          window.HQ.post("/api/chat/feedback", { faq_id: res.faq_id, helpful: b.dataset.v === "1" }).catch(() => {});
          fb.textContent = b.dataset.v === "1" ? "Thanks for the feedback!" : "Sorry about that.";
          if (b.dataset.v === "0") { add(`<p>${esc(handoffMsg || "Would you like our team to reply personally?")}</p>`); handoffForm(text); }
        }));
        m.appendChild(fb);
      }
    } catch (e) {
      t.remove();
      add(`<p>${esc(e.message || "Something went wrong.")}</p>`);
    }
  }

  function handoffForm(question) {
    if (body.querySelector(".chat-form")) return;
    const f = document.createElement("form");
    f.className = "chat-form";
    f.innerHTML = `
      <input class="input" name="name" placeholder="Your name *" required value="${esc(prefill.name || "")}">
      <input class="input" name="email" type="email" placeholder="Work email *" required value="${esc(prefill.email || "")}">
      <input class="input" name="phone" placeholder="Phone (optional)" value="${esc(prefill.phone || "")}">
      <input class="input" name="company" placeholder="Company" value="${esc(prefill.company || "")}">
      <textarea class="textarea" name="message" style="min-height:70px;font-size:14px" placeholder="Your question">${esc(question || lastQuestion || "")}</textarea>
      <label class="check" style="font-size:12.5px"><input type="checkbox" name="consent" required> I agree to the <a href="/legal/privacy" target="_blank">privacy notice</a>.</label>
      <button class="btn btn-primary btn-sm" type="submit">Send to the HoverIQ team</button>`;
    f.addEventListener("submit", async (e) => {
      e.preventDefault();
      const data = Object.fromEntries(new FormData(f).entries());
      data.token = token;
      const btn = f.querySelector("button");
      btn.classList.add("is-loading"); btn.textContent = "Sending…";
      try {
        const res = await window.HQ.post("/api/chat/handoff", data);
        f.remove();
        add(res.html);
      } catch (err) {
        btn.classList.remove("is-loading"); btn.textContent = "Send to the HoverIQ team";
        const errs = (err.data && err.data.errors) || {};
        add(`<p>${esc(Object.values(errs).join(" ") || err.message)}</p>`);
      }
    });
    body.appendChild(f); scroll();
    f.querySelector("input[name=name]").focus();
  }

  function open() {
    panel.classList.add("open");
    bubble.setAttribute("aria-expanded", "true");
    tip.classList.remove("show");
    start();
    setTimeout(() => input.focus(), 50);
  }
  function close() {
    panel.classList.remove("open");
    bubble.setAttribute("aria-expanded", "false");
    bubble.focus();
  }
  bubble.addEventListener("click", () => (panel.classList.contains("open") ? close() : open()));
  document.getElementById("chatClose").addEventListener("click", close);
  document.getElementById("chatHuman").addEventListener("click", () => {
    open();
    setTimeout(() => { add(`<p>${esc(handoffMsg || "Sure, leave your details and our team will reply personally.")}</p>`); handoffForm(lastQuestion); }, 300);
  });
  document.getElementById("chatForm").addEventListener("submit", (e) => { e.preventDefault(); const v = input.value; input.value = ""; send(v); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && panel.classList.contains("open")) close(); });
  document.querySelectorAll("[data-open-chat]").forEach((b) => b.addEventListener("click", (e) => { e.preventDefault(); open(); }));

  // One-time contextual tooltip after 20s on product/service pages.
  const ctx = document.body.dataset.chatContext;
  if (ctx && !store.get("hq-chat-tip")) {
    setTimeout(() => {
      if (panel.classList.contains("open")) return;
      tip.textContent = `Questions about ${ctx}? Ask me.`;
      tip.classList.add("show");
      document.getElementById("chatPing").hidden = false;
      store.set("hq-chat-tip", "1");
      setTimeout(() => tip.classList.remove("show"), 8000);
    }, 20000);
  }
})();

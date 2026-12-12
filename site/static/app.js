// bugfix-agent website: theme toggle, mobile menu, the run replay, bar tooltips.
// Every page works without this file; it only adds interaction.
(() => {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];

  // ---- theme: two-state toggle over the system preference ----
  const meta = $('meta[name="color-scheme"]');
  const sysDark = matchMedia("(prefers-color-scheme: dark)");
  const rendered = () => (meta.content === "light dark" ? (sysDark.matches ? "dark" : "light") : meta.content);
  const btn = $(".theme-btn");
  const label = () => btn && btn.setAttribute("aria-label", `Switch to ${rendered() === "dark" ? "light" : "dark"} mode`);
  if (btn) {
    label();
    btn.addEventListener("click", () => {
      const target = rendered() === "dark" ? "light" : "dark";
      const system = sysDark.matches ? "dark" : "light";
      try { target === system ? localStorage.removeItem("color-scheme") : localStorage.setItem("color-scheme", target); } catch {}
      meta.content = target === system ? "light dark" : target;
      label();
    });
    sysDark.addEventListener("change", label);
    addEventListener("storage", (e) => { if (e.key === "color-scheme") { meta.content = e.newValue ?? "light dark"; label(); } });
  }

  // ---- mobile menu ----
  const menuBtn = $(".menu-btn"), menu = $("#mobile-nav");
  if (menuBtn && menu) menuBtn.addEventListener("click", () => {
    const open = menu.hidden;
    menu.hidden = !open;
    menuBtn.setAttribute("aria-expanded", String(open));
  });

  // ---- week switcher (agent / checklist) ----
  $$(".seg").forEach((seg) => {
    const buttons = $$("button", seg);
    buttons.forEach((b) => b.addEventListener("click", () => {
      buttons.forEach((x) => {
        x.setAttribute("aria-pressed", String(x === b));
        const panel = document.getElementById(x.getAttribute("aria-controls"));
        if (panel) panel.hidden = x !== b;
      });
    }));
  });

  // ---- bar tooltips ----
  $$(".bars").forEach((bars) => {
    const tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true;
    bars.style.position = "relative"; bars.appendChild(tip);
    $$(".bar", bars).forEach((b) => {
      const show = () => {
        tip.innerHTML = "";
        const th = document.createElement("div"); th.className = "th"; th.textContent = b.dataset.metric; tip.appendChild(th);
        const r = document.createElement("div"); r.className = "row";
        r.innerHTML = `<span class="key k-${b.classList.contains("agent") ? "s1" : "s2"}"></span><b></b><span></span>`;
        r.children[1].textContent = b.dataset.pct + "%"; r.children[2].textContent = b.dataset.say; tip.appendChild(r);
        tip.hidden = false;
        const cr = bars.getBoundingClientRect(), br = b.getBoundingClientRect();
        tip.style.left = Math.max(0, Math.min(cr.width - tip.offsetWidth, br.left - cr.left + (br.width * b.dataset.pct) / 100 - 40)) + "px";
        tip.style.top = br.top - cr.top - tip.offsetHeight - 8 + "px";
      };
      b.addEventListener("pointerenter", show); b.addEventListener("focus", show);
      b.addEventListener("pointerleave", () => (tip.hidden = true)); b.addEventListener("blur", () => (tip.hidden = true));
    });
  });

  // ---- replay: play the recorded run step by step ----
  $$("[data-replay]").forEach((btn) => {
    const list = document.getElementById(btn.dataset.replay);
    if (!list) return;
    const items = $$(".step, .verify", list);
    let timer = null;
    btn.hidden = false;
    btn.addEventListener("click", () => {
      clearTimeout(timer);
      list.classList.add("playing");
      items.forEach((x) => x.classList.remove("shown"));
      let i = 0;
      const next = () => {
        if (i >= items.length) { list.classList.remove("playing"); btn.textContent = "Replay the run"; return; }
        items[i++].classList.add("shown");
        if (list.scrollHeight > list.clientHeight) list.scrollTo({ top: list.scrollHeight, behavior: "smooth" });
        btn.textContent = `Step ${Math.min(i, items.length - 1)} of ${items.length - 1}…`;
        timer = setTimeout(next, matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 750);
      };
      next();
    });
  });
})();

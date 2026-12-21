// Animatsiyalar: 0 dan sanaladigan sonlar va yon paneldagi sirg'aluvchi belgi.
(() => {
  const root = document.documentElement;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  function countUp(scope) {
    if (calm.matches || root.classList.contains("quiet")) return;
    for (const node of scope.querySelectorAll("[data-count]")) {
      const target = Number(node.dataset.count);
      const final = node.textContent;
      if (!target) continue;
      const { prefix, suffix } = node.dataset;
      const start = performance.now();
      const step = (now) => {
        const t = Math.min((now - start) / 1100, 1);
        if (t === 1) { node.textContent = final; return; } // oxirida serverdagi aniq qiymat
        node.textContent = prefix + Math.round(target * (1 - (1 - t) ** 4)).toLocaleString("en-US") + suffix;
        requestAnimationFrame(step);
      };
      step(start);
    }
  }

  function moveIndicator() {
    const rail = document.querySelector(".rail");
    const page = document.querySelector("#page [data-active]");
    if (!rail || !page) return;
    const indicator = rail.querySelector(".rail-indicator");
    let active = null;
    for (const link of rail.querySelectorAll("[data-nav]")) {
      const on = link.dataset.nav === page.dataset.active;
      if (on) { link.setAttribute("aria-current", "page"); active = link; } else link.removeAttribute("aria-current");
    }
    indicator.style.opacity = active ? 1 : 0;
    if (active) indicator.style.transform = `translate(${active.offsetLeft}px, ${active.offsetTop}px)`;
  }

  window.crmMotion = { countUp, moveIndicator };
  document.addEventListener("DOMContentLoaded", () => {
    moveIndicator();
    if (root.classList.contains("booting")) addEventListener("crm:reveal", () => countUp(document), { once: true });
    else countUp(document);
  });
  addEventListener("resize", moveIndicator);
})();

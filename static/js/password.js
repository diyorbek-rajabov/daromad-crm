// Parol maydoni: chiziq arqon kabi (prujina fizikasi). Zaif parolda osiladi va qizaradi, kuchlisida
// tekis va yashil bo'ladi. Yakuniy tekshiruv baribir serverda (crm/validators.py).
(() => {
  const NS = "http://www.w3.org/2000/svg";
  const BASE = 48, RADIUS = 4.5, LEFT = 16;
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  const COLORS = { idle: "#a39a94", weak: "#dc2626", medium: "#c2700a", strong: "#15803d" };
  const SAG = { idle: 0, weak: 22, medium: 10, strong: 0 };
  let rope = null;
  const memory = { value: "", count: 0 }; // forma serverdan qayta kelganda kerak bo'ladi

  // StrongPasswordValidator bilan bir xil qoidalar
  function missing(value) {
    const rules = [
      [value.length >= 8, "kamida 8 ta belgi"], [/\p{Ll}/u.test(value), "kichik harf"],
      [/\p{Lu}/u.test(value), "katta harf"], [/\p{Nd}/u.test(value), "raqam"],
    ];
    return rules.filter(([ok]) => !ok).map(([, name]) => name);
  }

  class Rope {
    constructor(root) {
      this.root = root;
      this.input = root.querySelector("input");
      this.hint = root.parentElement.querySelector("[data-rope-hint]");
      this.judge = root.dataset.mode === "signup";
      this.svg = root.appendChild(document.createElementNS(NS, "svg"));
      this.svg.setAttribute("class", "rope-svg");
      this.svg.setAttribute("aria-hidden", "true");
      this.line = this.add("path", "rope-line");
      this.caret = this.add("rect", "rope-caret", { width: 2, height: 20, rx: 1 });
      this.dots = [];
      this.sag = this.sagSpeed = this.tilt = this.tiltSpeed = this.sagTo = this.tiltTo = 0;
      this.state = "idle";
      this.mode = "type";
      root.classList.add("rope-on");
      this.input.addEventListener("input", () => {
        root.parentElement.querySelector("[data-rope-error]")?.remove(); // eski server xatosi
        this.sync();
      });
      for (const type of ["focus", "blur", "keyup", "click", "select"]) this.input.addEventListener(type, () => this.wake());
      new ResizeObserver(() => this.wake()).observe(root);
      root.querySelector("[data-eye]").addEventListener("click", (event) => {
        const show = this.input.type === "password";
        this.input.type = show ? "text" : "password";
        event.currentTarget.setAttribute("aria-pressed", show);
        this.wake();
      });
      this.sync();
    }

    add(tag, name, attrs = {}) {
      const node = document.createElementNS(NS, tag);
      node.setAttribute("class", name);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      return this.svg.appendChild(node);
    }

    get width() { return this.root.clientWidth; }
    get gap() { return Math.min(14, (this.width - 70) / Math.max(this.dots.length, 1)); }
    ropeY(x) {
      const t = Math.max(0, Math.min(1, x / this.width));
      return BASE + 4 * t * (1 - t) * this.sag + t * this.tilt; // Bezier egri chizig'ining aniq qiymati
    }

    sync() {
      const value = this.input.value;
      while (this.dots.length < value.length) this.addDot();
      while (this.dots.length > value.length) this.dots.pop().node.remove();
      const lacks = missing(value);
      this.state = !this.judge || !value ? "idle" : !lacks.length ? "strong" : lacks.length >= 2 ? "weak" : "medium";
      this.sagTo = SAG[this.state];
      this.root.style.setProperty("--rope", COLORS[this.state]);
      if (this.judge && this.hint) {
        this.hint.textContent = !value ? "Kamida 8 ta belgi, katta va kichik harf hamda raqam"
          : lacks.length ? "Yetishmayapti: " + lacks.join(", ") : "Kuchli parol";
        this.hint.style.color = value ? { weak: "#b91c1c", medium: "#8a4d05", strong: "#166534" }[this.state] : "";
      }
      this.wake();
    }

    addDot() {
      const index = this.dots.length;
      this.dots.push({ node: this.add("circle", "rope-dot"), x: LEFT + index * 14, y: 20, vx: 0, vy: 0, r: 0 });
    }

    wake() {
      if (calm.matches) { this.sag = this.sagTo; this.tilt = this.tiltTo; this.dots.forEach((d) => (d.r = RADIUS)); this.place(1); this.draw(); return; }
      if (!this.frame) { this.last = performance.now(); this.frame = requestAnimationFrame((now) => this.tick(now)); }
    }

    tick(now) {
      const dt = Math.min((now - this.last) / 1000, 0.032);
      this.last = now;
      // Prujina: tezlanish = -k * siljish - c * tezlik
      this.sagSpeed += (-210 * (this.sag - this.sagTo) - 9 * this.sagSpeed) * dt;
      this.sag += this.sagSpeed * dt;
      this.tiltSpeed += (-160 * (this.tilt - this.tiltTo) - 14 * this.tiltSpeed) * dt;
      this.tilt += this.tiltSpeed * dt;
      if (this.mode === "slide") this.slide(dt); else if (this.mode === "type") this.place(Math.min(1, dt * 18));
      this.draw();
      const still = Math.abs(this.sagSpeed) + Math.abs(this.tiltSpeed) + Math.abs(this.sag - this.sagTo) + Math.abs(this.tilt - this.tiltTo) < 0.05;
      const settled = this.mode === "type" && this.dots.every((d) => Math.abs(d.r - RADIUS) < 0.05 && Math.abs(d.goal - d.x) < 0.1);
      this.frame = still && settled ? null : requestAnimationFrame((next) => this.tick(next));
    }

    place(ease) {
      this.dots.forEach((dot, index) => {
        dot.goal = LEFT + index * this.gap;
        dot.x += (dot.goal - dot.x) * ease;
        dot.r += (RADIUS - dot.r) * ease;
        dot.y = this.ropeY(dot.x) - dot.r - 9;
      });
    }

    slide(dt) {
      for (const dot of this.dots) {
        const slope = (this.ropeY(dot.x + 1) - this.ropeY(dot.x - 1)) / 2;
        if (dot.x < this.width) { // arqon ustida: qiyalik bo'ylab tezlashadi
          dot.vx += (900 * slope + 260) * dt;
          dot.x += dot.vx * dt;
          dot.y += (this.ropeY(dot.x) - dot.r - 1 - dot.y) * Math.min(1, dt * 24);
          dot.vy = dot.vx * slope;
        } else { // chetidan tushib ketdi
          dot.vy += 1500 * dt;
          dot.x += dot.vx * dt;
          dot.y += dot.vy * dt;
          dot.fade = Math.max(0, (dot.fade ?? 1) - dt * 2.4);
        }
      }
    }

    draw() {
      const w = this.width, end = BASE + this.tilt;
      this.line.setAttribute("d", `M0 ${BASE} Q${w / 2} ${BASE + this.tilt / 2 + 2 * this.sag} ${w} ${end}`);
      const hidden = this.input.type === "text" && this.mode === "type";
      for (const dot of this.dots) {
        dot.node.setAttribute("cx", dot.x); dot.node.setAttribute("cy", dot.y); dot.node.setAttribute("r", Math.max(dot.r, 0));
        dot.node.style.opacity = hidden ? 0 : dot.fade ?? 1;
      }
      const x = LEFT - 8 + (this.input.selectionStart ?? 0) * this.gap;
      const focused = document.activeElement === this.input && !hidden && this.mode === "type";
      this.caret.style.display = focused ? "" : "none";
      this.caret.setAttribute("x", x); this.caret.setAttribute("y", this.ropeY(x) - 24);
    }

    // Zaif yoki noto'g'ri parol: nuqtalar arqondan sirg'alib tushadi
    drop() {
      const finish = () => {
        this.dots.forEach((dot) => dot.node.remove());
        this.dots = [];
        this.mode = "type"; this.tiltTo = 0;
        this.input.readOnly = false; this.input.value = "";
        const text = this.hint?.textContent, color = this.hint?.style.color;
        this.sync();
        if (this.hint && text) { this.hint.textContent = text; this.hint.style.color = color; }
        this.input.focus();
      };
      if (calm.matches) return finish();
      this.mode = "slide"; this.tiltTo = 34; this.sagTo = 8; this.input.readOnly = true;
      this.root.style.setProperty("--rope", COLORS.weak);
      this.wake();
      setTimeout(finish, 1150);
    }

    // Muvaffaqiyat: nuqtalar yashil galochkaga aylanadi
    succeed(then) {
      this.root.style.setProperty("--rope", COLORS.strong);
      this.sagTo = this.tiltTo = 0;
      const cx = this.width / 2, points = [[cx - 14, 22], [cx - 4, 32], [cx + 16, 10]];
      const check = this.add("path", "rope-check", { pathLength: 100, d: `M${points.map((p) => p.join(" ")).join("L")}` });
      if (calm.matches) { this.dots.forEach((dot) => dot.node.remove()); check.classList.add("is-drawn"); return setTimeout(then, 300); }
      this.mode = "check";
      this.root.style.setProperty("--dots", COLORS.strong);
      const from = this.dots.map((dot) => [dot.x, dot.y]), total = Math.max(this.dots.length - 1, 1), start = performance.now();
      const goal = (share) => { // galochka chizig'idagi nuqta (birinchi bo'lak uzunlikning uchdan biri)
        const [a, b, t] = share < 1 / 3 ? [points[0], points[1], share * 3] : [points[1], points[2], (share - 1 / 3) * 1.5];
        return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
      };
      const fly = (now) => {
        const t = Math.min((now - start) / 520, 1), ease = t < 0.5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2;
        this.dots.forEach((dot, index) => {
          const [x, y] = goal(index / total);
          dot.x = from[index][0] + (x - from[index][0]) * ease;
          dot.y = from[index][1] + (y - from[index][1]) * ease - Math.sin(ease * Math.PI) * 10;
          dot.r = RADIUS - 2 * ease;
        });
        this.draw();
        if (t < 1) return requestAnimationFrame(fly);
        check.classList.add("is-drawn");
        setTimeout(then, 600);
      };
      this.wake();
      requestAnimationFrame(fly);
    }
  }

  function mount() {
    const root = document.querySelector("[data-rope]");
    if (!root || root.classList.contains("rope-on")) return;
    rope = new Rope(root);
    if (root.dataset.failed === "1" && memory.count) {
      for (let index = 0; index < memory.count; index++) rope.addDot();
      rope.dots.forEach((dot) => (dot.r = RADIUS));
      rope.place(1);
      rope.drop();
    } else if (memory.value) { // xato boshqa maydonda: parol yo'qolmasin
      rope.input.value = memory.value;
      rope.sync();
    }
    memory.value = ""; memory.count = 0;
  }

  document.addEventListener("submit", (event) => {
    if (!event.target.matches("#auth-form") || !rope) return;
    if (rope.mode !== "type" || (rope.judge && missing(rope.input.value).length)) {
      event.preventDefault();
      event.stopImmediatePropagation(); // HTMX so'rov yubormasin
      if (rope.mode === "type") rope.drop();
      return;
    }
    memory.value = rope.input.value; memory.count = Math.min(memory.value.length, 40);
  }, true);

  document.addEventListener("auth:success", (event) => {
    const go = () => location.assign(event.detail.url);
    memory.value = "";
    rope.input.blur();
    rope.succeed(go);
  });
  document.addEventListener("htmx:afterSwap", mount);
  document.addEventListener("htmx:sendError", () => { rope.hint.textContent = "Server bilan aloqa yo‘q. Qayta urinib ko‘ring."; });
  document.addEventListener("DOMContentLoaded", mount);
})();

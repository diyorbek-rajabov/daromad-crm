// Bitim kartasini sudrash (sichqoncha va sensorli ekran). Yangi joyni server saqlaydi va doskani qaytaradi.
(() => {
  let drag = null;

  const columnAt = (x, y) => document.elementFromPoint(x, y)?.closest(".column");

  function begin(state) {
    const box = state.card.getBoundingClientRect();
    const ghost = state.card.cloneNode(true);
    ghost.classList.add("deal-ghost");
    ghost.removeAttribute("id");
    ghost.style.width = box.width + "px";
    const slot = document.createElement("div");
    slot.className = "deal-slot";
    slot.style.height = box.height + "px";
    state.card.after(slot);
    state.card.classList.add("deal-source");
    document.body.append(ghost);
    document.body.classList.add("is-dragging");
    Object.assign(state, { active: true, ghost, slot, dx: state.x - box.left, dy: state.y - box.top });
    follow(state, state.x, state.y);
  }

  function follow(state, x, y) {
    state.ghost.style.transform = `translate(${x - state.dx}px, ${y - state.dy}px) rotate(2deg)`;
    const column = columnAt(x, y);
    document.querySelectorAll(".column.is-over").forEach((c) => c !== column && c.classList.remove("is-over"));
    if (column) {
      column.classList.add("is-over");
      const list = column.querySelector(".column-list");
      const next = [...list.querySelectorAll(".deal:not(.deal-source)")].find((card) => {
        const box = card.getBoundingClientRect();
        return y < box.top + box.height / 2;
      });
      if (next) next.before(state.slot); else list.append(state.slot);
    }
    const board = document.querySelector("#board");
    const edge = board.getBoundingClientRect();
    if (x > edge.right - 60) board.scrollLeft += 14;
    if (x < edge.left + 60) board.scrollLeft -= 14;
  }

  function finish(save) {
    const state = drag;
    drag = null;
    if (!state) return;
    clearTimeout(state.timer);
    if (!state.active) return;
    const { slot, ghost, card } = state;
    const column = slot.closest(".column");
    let next = slot.nextElementSibling;
    while (next && !next.matches(".deal:not(.deal-source)")) next = next.nextElementSibling;
    if (save) slot.replaceWith(card); else slot.remove();
    card.classList.remove("deal-source");
    ghost.remove();
    document.body.classList.remove("is-dragging");
    document.querySelectorAll(".column.is-over").forEach((c) => c.classList.remove("is-over"));
    if (!save) return;
    addEventListener("click", swallow, { capture: true, once: true });
    setTimeout(() => removeEventListener("click", swallow, { capture: true }), 60);
    const form = document.querySelector("#deal-filters");
    htmx.ajax("POST", card.dataset.move, {
      target: "#board", swap: "innerHTML",
      values: { stage: column.dataset.stage, before: next?.dataset.id ?? "", q: form.q.value, assignee: form.assignee.value },
    });
  }
  const swallow = (event) => { event.preventDefault(); event.stopPropagation(); };

  document.addEventListener("pointerdown", (event) => {
    const card = event.target.closest(".deal");
    if (!card || event.button !== 0 || drag) return;
    drag = { card, x: event.clientX, y: event.clientY, touch: event.pointerType === "touch" };
    if (drag.touch) drag.timer = setTimeout(() => drag && begin(drag), 260); // uzoq bosish, aks holda aylantirish
  });
  document.addEventListener("pointermove", (event) => {
    if (!drag) return;
    if (drag.active) return follow(drag, event.clientX, event.clientY);
    if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
    if (drag.touch) finish(false); else begin(drag);
  });
  document.addEventListener("pointerup", () => finish(true));
  document.addEventListener("pointercancel", () => finish(false));
  document.addEventListener("keydown", (event) => event.key === "Escape" && finish(false));
  document.addEventListener("touchmove", (event) => { if (drag?.active) event.preventDefault(); }, { passive: false });
  document.addEventListener("dragstart", (event) => { if (event.target.closest?.(".deal")) event.preventDefault(); });
  document.addEventListener("contextmenu", (event) => { if (drag?.touch) event.preventDefault(); });
})();

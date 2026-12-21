// HTMX bilan interfeysni bog'laydi: modal, xabarlar, sahifani yangilash. Ma'lumot mantig'i serverda.
(() => {
  const $ = (selector) => document.querySelector(selector);
  const root = document.documentElement;
  const modal = () => $("#modal");

  function toast(text, isError = false) {
    const box = $("#toasts");
    if ([...box.children].some((item) => item.textContent === text)) return;
    const item = document.createElement("div");
    item.className = "toast" + (isError ? " toast-error" : "");
    item.setAttribute("role", isError ? "alert" : "status");
    item.textContent = text;
    box.append(item);
    setTimeout(() => item.remove(), isError ? 6000 : 3000);
  }

  function openPage(url, quiet = false) {
    if (quiet) root.classList.add("quiet");
    if (!quiet) history.pushState({ htmx: true }, "", url);
    return htmx.ajax("GET", url, { target: "#page", swap: "innerHTML" });
  }
  const refresh = () => openPage(location.pathname + location.search, true);

  const chatToEnd = () => { const log = $("#chat-log"); if (log) log.scrollTop = log.scrollHeight; };
  const closeMenus = (except) => document.querySelectorAll("details.menu[open]").forEach((d) => d !== except && (d.open = false));
  const clearSearch = () => { const box = $("#search-results"); if (box) box.innerHTML = ""; };

  // --- Server yuborgan hodisalar (HX-Trigger) ---
  document.addEventListener("crm:saved", (event) => { modal()?.close(); toast(event.detail.message); refresh(); });
  document.addEventListener("crm:error", (event) => toast(event.detail.message, true));
  document.addEventListener("crm:open", (event) => { modal()?.close(); openPage(event.detail.url); });

  document.addEventListener("htmx:afterSwap", (event) => {
    const id = event.detail.target?.id; // tarixdan tiklashda target bo'lmaydi
    if (id === "modal-body" && !modal().open) modal().showModal();
    if (id === "page") {
      closeMenus();
      clearSearch();
      crmMotion.moveIndicator();
      crmMotion.countUp($("#page"));
      if (!root.classList.contains("quiet")) scrollTo(0, 0);
      setTimeout(() => root.classList.remove("quiet"), 50);
      htmx.trigger(document.body, "crm:badges");
      chatToEnd();
    }
  });
  document.addEventListener("htmx:historyRestore", () => { crmMotion.moveIndicator(); chatToEnd(); });

  let atEnd = true;
  document.addEventListener("htmx:beforeSwap", (event) => {
    const log = $("#chat-log");
    if (log) atEnd = log.scrollHeight - log.scrollTop - log.clientHeight < 80 || event.detail.elt.id === "chat-form";
  });
  document.addEventListener("htmx:afterSettle", (event) => { if (event.target.closest?.("#chat-log") && atEnd) chatToEnd(); });

  document.addEventListener("htmx:afterRequest", (event) => {
    const { elt, successful } = event.detail;
    // Fayl formasi har doim, xabar formasi esa faqat muvaffaqiyatli yuborilganda tozalanadi.
    if (elt.dataset?.reset === "always" || (successful && elt.dataset?.reset === "success")) elt.reset();
  });
  document.addEventListener("htmx:responseError", (event) => {
    const { status, responseText } = event.detail.xhr;
    toast(status === 400 && responseText.length < 200 ? responseText : status === 404 ? "Yozuv topilmadi." : "Xatolik yuz berdi. Qayta urinib ko‘ring.", true);
    if (event.detail.target?.id === "board") refresh(); // karta bazadagi joyiga qaytsin
  });
  document.addEventListener("htmx:sendError", () => toast("Server bilan aloqa yo‘q.", true));

  // --- Bosishlar ---
  document.addEventListener("click", (event) => {
    if (event.target.closest("[data-close]") || event.target === modal()) {
      if (modal()?.open) { event.preventDefault(); modal().close(); }
    }
    closeMenus(event.target.closest("details.menu"));
    if (!event.target.closest("#search")) clearSearch();

    const key = event.target.closest("[data-dial]");
    if (key) {
      const screen = $("#dial-screen");
      if (key.dataset.dial === "back") screen.value = screen.value.slice(0, -1);
      else if (key.dataset.dial === "call") toast("Bu namoyish: haqiqiy qo‘ng‘iroq amalga oshirilmaydi.");
      else if (screen.value.length < 18) screen.value += key.dataset.dial;
    }
  });
  document.addEventListener("keydown", (event) => { if (event.key === "Escape") { closeMenus(); clearSearch(); } });

  // --- Faylni sudrab tashlash ---
  for (const type of ["dragover", "dragleave", "drop"]) {
    document.addEventListener(type, (event) => {
      const zone = event.target.closest?.(".dropzone");
      if (!zone) return;
      event.preventDefault();
      zone.classList.toggle("is-over", type === "dragover");
      if (type === "drop" && event.dataTransfer.files.length) {
        const input = zone.querySelector("input[type=file]");
        input.files = event.dataTransfer.files;
        input.dispatchEvent(new Event("change", { bubbles: true }));
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    chatToEnd();
    document.querySelectorAll("#toasts [data-flash]").forEach((item) => setTimeout(() => item.remove(), 4000));
  });
})();

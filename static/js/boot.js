// <head> ichida, chizishdan oldin ishlaydi: yuklash ekrani har sessiyada bir marta ko'rinadi.
(() => {
  const key = "booted:" + (document.currentScript.dataset.area || "app");
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  try {
    if (calm || sessionStorage.getItem(key)) return;
    sessionStorage.setItem(key, "1");
  } catch { return; }
  const root = document.documentElement;
  root.classList.add("booting");
  const finish = () => root.classList.remove("booting", "revealing");
  addEventListener("DOMContentLoaded", () => {
    setTimeout(() => {
      root.classList.add("revealing");
      dispatchEvent(new Event("crm:reveal"));
      setTimeout(finish, 1000);
    }, 750);
  });
  setTimeout(finish, 5000); // biror narsa xato ketsa ham sahifa yopiq qolmasin
})();

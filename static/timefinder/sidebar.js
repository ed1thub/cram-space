(() => {
  const button = document.getElementById("menu-toggle");
  const menu = document.getElementById("app-sidebar-nav");
  if (!button || !menu) return;
  const mobile = window.matchMedia("(max-width: 800px)");
  function setExpanded(expanded) {
    button.setAttribute("aria-expanded", String(expanded));
    menu.hidden = !expanded;
  }
  function sync() { setExpanded(!mobile.matches); }
  button.addEventListener("click", () => setExpanded(menu.hidden));
  menu.addEventListener("keydown", event => {
    if (mobile.matches && event.key === "Escape") {
      setExpanded(false);
      button.focus();
    }
  });
  mobile.addEventListener("change", sync);
  sync();
})();

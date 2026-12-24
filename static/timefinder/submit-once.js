// A second click must not send the form again. The page works without this file.
document.querySelectorAll("form[data-submit-once]").forEach(form => {
  const button = form.querySelector("[type=submit]");
  // The browser only fires submit once its own validation has passed.
  form.addEventListener("submit", () => { button.disabled = true; });
  // A page restored by the Back button must be usable again.
  window.addEventListener("pageshow", () => { button.disabled = false; });
});

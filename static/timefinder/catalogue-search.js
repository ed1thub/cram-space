(() => {
  const form = document.querySelector("[data-catalogue-suggestions]");
  if (!form) return;
  const input = form.querySelector("#id_q");
  const campus = form.querySelector("#id_campus");
  const list = form.querySelector("#catalogue-options");
  const status = form.querySelector("#catalogue-suggestion-status");
  let items = [], active = -1, timeout, controller, generation = 0;
  function hide() {
    clearTimeout(timeout);
    controller?.abort();
    generation++;
    items = [];
    active = -1;
    list.replaceChildren();
    list.hidden = true;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    status.textContent = "";
  }
  function choose(index) {
    if (!items[index]) return;
    input.value = items[index].title;
    hide();
    form.requestSubmit();
  }
  function highlight(index) {
    active = index;
    for (const [i, option] of [...list.children].entries()) {
      option.setAttribute("aria-selected", String(i === active));
    }
    const current = list.children[active];
    if (current) {
      input.setAttribute("aria-activedescendant", current.id);
      current.scrollIntoView({block: "nearest"});
    }
  }
  function search() {
    hide();
    const query = input.value.trim();
    if (!query) return;
    const currentGeneration = generation;
    timeout = setTimeout(async () => {
      controller = new AbortController();
      try {
        const url = new URL(form.dataset.catalogueSuggestions, location.origin);
        url.searchParams.set("q", query);
        url.searchParams.set("campus", campus.value);
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) return;
        const data = await response.json();
        if (currentGeneration !== generation || document.activeElement !== input) return;
        items = data.suggestions;
        if (!items.length) { status.textContent = "No title suggestions."; return; }
        items.forEach((item, index) => {
          const option = document.createElement("li");
          option.id = `catalogue-option-${index}`;
          option.setAttribute("role", "option");
          option.setAttribute("aria-selected", "false");
          const label = document.createElement("strong");
          label.textContent = item.title;
          const details = document.createElement("span");
          details.textContent = [item.author, item.subject].filter(Boolean).join(" · ");
          option.append(label, details);
          option.addEventListener("pointerdown", event => event.preventDefault());
          option.addEventListener("click", () => choose(index));
          list.append(option);
        });
        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
        status.textContent = `${items.length} suggestions available. Use arrow keys to choose.`;
      } catch (error) {
        if (error.name !== "AbortError") status.textContent = "";
      }
    }, 160);
  }
  input.addEventListener("input", search);
  input.addEventListener("focus", search);
  input.addEventListener("blur", hide);
  campus.addEventListener("change", hide);
  input.addEventListener("keydown", event => {
    if (event.key === "Escape" && !list.hidden) { event.preventDefault(); hide(); }
    else if (items.length && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      event.preventDefault();
      const next = active === -1
        ? (event.key === "ArrowDown" ? 0 : items.length - 1)
        : (active + (event.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
      highlight(next);
    } else if (event.key === "Enter" && active !== -1) { event.preventDefault(); choose(active); }
  });
})();

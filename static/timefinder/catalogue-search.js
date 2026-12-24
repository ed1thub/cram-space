(() => {
  const form = document.querySelector("[data-catalogue-suggestions]");
  if (!form) return;
  const input = form.elements.q;
  const list = form.querySelector("#catalogue-options");
  const status = form.querySelector("#catalogue-suggestion-status");
  let items = [], active = -1, timeout, controller, generation = 0, typed = "";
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
  // Like a web search box: moving through predictions fills the input, and -1 is the typed text.
  function highlight(index) {
    active = index;
    input.value = items[index]?.title ?? typed;
    for (const [i, option] of [...list.children].entries()) {
      option.setAttribute("aria-selected", String(i === active));
    }
    const current = list.children[active];
    if (current) {
      input.setAttribute("aria-activedescendant", current.id);
      current.scrollIntoView({block: "nearest"});
    } else input.removeAttribute("aria-activedescendant");
  }
  // Bold the predicted part and leave the typed part regular.
  function prediction(text, query) {
    const label = document.createElement("div");
    const start = text.toLowerCase().indexOf(query.toLowerCase());
    const end = start < 0 ? 0 : start + query.length;
    const bold = part => Object.assign(document.createElement("strong"), {textContent: part});
    label.append(bold(text.slice(0, Math.max(start, 0))), text.slice(Math.max(start, 0), end), bold(text.slice(end)));
    return label;
  }
  function search() {
    hide();
    typed = input.value;
    const query = typed.trim();
    if (!query) return;
    const currentGeneration = generation;
    timeout = setTimeout(async () => {
      controller = new AbortController();
      try {
        const url = new URL(form.dataset.catalogueSuggestions, location.origin);
        url.search = new URLSearchParams(new FormData(form));
        const response = await fetch(url, {signal: controller.signal});
        if (!response.ok) return;
        const data = await response.json();
        if (currentGeneration !== generation || document.activeElement !== input) return;
        items = data.suggestions;
        if (!items.length) { status.textContent = "No suggestions."; return; }
        items.forEach((item, index) => {
          const option = document.createElement("li");
          option.id = `catalogue-option-${index}`;
          option.setAttribute("role", "option");
          option.setAttribute("aria-selected", "false");
          const details = document.createElement("span");
          details.textContent = [item.detail, item.author, item.subject].filter(Boolean).join(", ");
          option.append(prediction(item.title, query), details);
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
  form.addEventListener("change", event => { if (event.target !== input) hide(); });
  input.addEventListener("keydown", event => {
    if (event.key === "Escape" && !list.hidden) { event.preventDefault(); input.value = typed; hide(); }
    else if (items.length && (event.key === "ArrowDown" || event.key === "ArrowUp")) {
      event.preventDefault();
      const stops = items.length + 1;
      highlight((active + 1 + (event.key === "ArrowDown" ? 1 : -1) + stops) % stops - 1);
    } else if (event.key === "Enter" && active !== -1) { event.preventDefault(); choose(active); }
  });
})();

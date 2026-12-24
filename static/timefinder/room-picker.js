// Without this script each time goes straight to the confirmation page.
(() => {
  const card = document.getElementById("reserve-card");
  if (!card) return;
  const form = card.querySelector("form");
  const show = (name, text) => { card.querySelector(`[data-pick=${name}]`).textContent = text; };
  const chips = [...document.querySelectorAll(".time-chip:enabled")];
  const selected = chip => ["room_type", "action"].every(name => chip.form.elements[name].value === form.elements[name].value)
    && chip.value === form.elements.start_hour.value;

  chips.forEach(chip => {
    chip.type = "button";
    chip.setAttribute("aria-label", chip.getAttribute("aria-label").replace(/^Book/, "Choose"));
    chip.setAttribute("aria-pressed", String(selected(chip)));
    chip.addEventListener("click", () => {
      const { room_type: type, action } = chip.form.elements;
      form.elements.room_type.value = type.value;
      form.elements.action.value = action.value;
      form.elements.start_hour.value = chip.value;
      chips.forEach(other => other.setAttribute("aria-pressed", String(other === chip)));
      const room = type.value[0].toUpperCase() + type.value.slice(1);
      const count = chip.dataset.count;
      show("room", room);
      show("time", chip.dataset.time);
      show("count", count);
      show("rooms", count === "1" ? "room" : "rooms");
      show("action", action.value === "claim" ? "Claim" : "Reserve");
      show("status", `${room}, ${chip.dataset.time}, ${count} available`);
      card.querySelector("img").src = `${card.dataset.photos}${type.value}.webp`;
    });
  });
})();

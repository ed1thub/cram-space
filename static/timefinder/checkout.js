// Typing help only. The server checks every value, and the page works without this file.
const checkout = document.querySelector("[data-checkout]");
if (checkout) {
  const number = checkout.elements.card_number;
  const expiry = checkout.elements.expiry;
  const pay = checkout.querySelector("[type=submit]");
  // Set here: without the script a number pad has no way to type the slash.
  expiry.inputMode = "numeric";

  number.addEventListener("input", () => {
    // Leave mid-string edits and unexpected characters alone, so the caret never jumps.
    if (number.selectionStart !== number.value.length || /[^0-9 ]/.test(number.value)) return;
    number.value = number.value.replace(/ /g, "").replace(/(.{4})(?=.)/g, "$1 ");
  });

  expiry.addEventListener("input", event => {
    if (event.inputType?.startsWith("delete")) return;
    // Wait for the third digit, so a slash typed by hand is not doubled.
    expiry.value = expiry.value.replace(/^([0-9]{2})([0-9]{1,2})$/, "$1/$2");
  });

  checkout.addEventListener("submit", () => { pay.disabled = true; });
  // A page restored by the Back button must be payable again; the token stops a second charge.
  window.addEventListener("pageshow", () => { pay.disabled = false; });
}

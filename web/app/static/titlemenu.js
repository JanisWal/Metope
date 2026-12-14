/* The project's name (a button since 22.11.2026, the pencil is gone) opens a drop-down with name and description.
   It closes with a click elsewhere, with Escape, with "Cancel" and after saving (the page loads again under the new name). */
(function () {
  "use strict";
  var button = document.getElementById("title-edit");
  var menu = document.getElementById("title-menu");
  if (!button || !menu) return;

  function setOpen(open) {
    menu.hidden = !open;
    button.setAttribute("aria-expanded", String(open));
    if (open) {
      menu.classList.remove("appear");
      void menu.offsetWidth;
      menu.classList.add("appear");
      var first = menu.querySelector("input");
      if (first) first.focus();
    }
  }

  button.addEventListener("click", function () { setOpen(menu.hidden); });
  // Saved by fetch: the answer names the new address (it follows the name), the view (#manager) stays.
  menu.addEventListener("submit", function (event) {
    if (event.target !== menu) return;
    event.preventDefault();
    if (!Metope.validate(menu)) return;
    Metope.send(menu.getAttribute("action"), new FormData(menu)).then(function (data) {
      if (data.ok) Metope.reload(data.address + location.hash);
    }, function () {});
  });
  menu.querySelector("[data-close]").addEventListener("click", function () { setOpen(false); button.focus(); });
  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !menu.hidden) { setOpen(false); button.focus(); }
  });
  document.addEventListener("click", function (event) {
    if (!menu.hidden && !menu.contains(event.target) && !button.contains(event.target)) setOpen(false);
  });
})();

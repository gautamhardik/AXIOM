// Apply the saved colour theme before first paint (kept tiny and external for the CSP).
(function () {
  try {
    var t = localStorage.getItem("axiom.theme");
    if (t !== "light" && t !== "dark") t = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", t);
  } catch (e) { /* storage unavailable: keep default */ }
  // The start screen stays hidden until the app knows whether to show it or a saved chat (no flash on reload).
  document.documentElement.classList.add("booting");
  setTimeout(function () { document.documentElement.classList.remove("booting"); }, 4000);
})();

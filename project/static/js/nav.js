//coded with help by Gemini
// Einklappen / Ausklappen der Navigationsleiste
const navToggleBtn = document.getElementById("nav-toggle-btn");
const navLinksEl = document.getElementById("nav-links-panel");

if (navToggleBtn && navLinksEl) {
  navToggleBtn.addEventListener("click", () => {
    const isCollapsed = navLinksEl.classList.toggle("collapsed");
    navToggleBtn.textContent = isCollapsed ? "Ausklappen" : "Einklappen";
  });
}

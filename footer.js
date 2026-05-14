// Sets the copyright year dynamically (Requirements 6.3, 7.5)
const yearEl = document.getElementById('footer-year');
if (yearEl) {
  yearEl.textContent = new Date().getFullYear();
}

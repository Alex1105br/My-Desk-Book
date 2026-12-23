document.querySelectorAll("[data-progress]").forEach((bar) => {
  const progress = Number(bar.dataset.progress);
  if (Number.isFinite(progress)) {
    bar.style.width = `${Math.max(0, Math.min(progress, 100))}%`;
  }
});

const chart = document.querySelector("[data-chart-gradient]");
if (chart instanceof HTMLElement) {
  chart.style.background = chart.dataset.chartGradient;
}

function pressChip(button, selector) {
  document.querySelectorAll(selector).forEach((item) => {
    item.classList.toggle("active", item === button);
    item.setAttribute("aria-pressed", String(item === button));
  });
}

document.querySelectorAll("[data-view]").forEach((button) => {
  button.addEventListener("click", () => {
    pressChip(button, "[data-view]");
    document.querySelector(".book-grid")?.classList.toggle("as-list", button.dataset.view === "list");
  });
});

document.querySelectorAll("[data-format]").forEach((button) => {
  button.addEventListener("click", () => {
    pressChip(button, "[data-format]");
    document.querySelectorAll("[data-book-format]").forEach((card) => {
      card.hidden = Boolean(button.dataset.format) && card.dataset.bookFormat !== button.dataset.format;
    });
  });
});

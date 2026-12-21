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

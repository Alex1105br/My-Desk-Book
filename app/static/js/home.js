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

// Anotações: lista à esquerda, anotação selecionada à direita.
const noteList = document.querySelector(".note-list");
const notes = noteList ? [...noteList.querySelectorAll(".note-card")] : [];
if (notes.length) {
  const index = document.createElement("nav");
  index.className = "note-index";
  index.setAttribute("aria-label", "Lista de anotações");
  const select = (note) => notes.forEach((item, i) => {
    item.hidden = item !== note;
    index.children[i].setAttribute("aria-current", String(item === note));
  });
  notes.forEach((note) => {
    const button = document.createElement("button");
    button.type = "button";
    const title = document.createElement("strong");
    title.textContent = note.querySelector("h2")?.textContent.trim() || "Anotação";
    const excerpt = document.createElement("span");
    excerpt.textContent = note.querySelector(".note-content")?.textContent.trim() || "";
    button.append(title, excerpt);
    button.addEventListener("click", () => select(note));
    index.append(button);
  });
  noteList.prepend(index);
  noteList.classList.add("split");
  select(notes.find((note) => `#${note.id}` === location.hash) || notes[0]);
}

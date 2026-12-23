const modeOptions = document.querySelectorAll('input[name="theme_mode"]');

modeOptions.forEach((option) => {
  option.addEventListener("change", () => {
    if (!option.checked) {
      return;
    }

    document.querySelectorAll(".palette-preview").forEach((preview) => {
      preview.dataset.themeMode = option.value;
    });

    document.querySelectorAll(".palette-swatch i").forEach((swatch) => {
      const color = swatch.dataset[`${option.value}Color`];
      if (!color) {
        return;
      }

      swatch.style.setProperty("--swatch-color", color);
      swatch.nextElementSibling.textContent = color;
    });
  });
});

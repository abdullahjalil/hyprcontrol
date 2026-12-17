// Applies system-derived (GTK) theme colours over the built-in palette, or
// clears them when "match system" is off so the stylesheet defaults show.
const THEME_VARS = [
  "bg", "surface", "overlay", "overlay2",
  "accent", "accent-dim", "accent-glow",
  "terra", "mauve", "sky",
  "accent-fg",
  "text", "muted", "faint", "success",
];

async function applySystemTheme() {
  const root = document.documentElement;
  try {
    const t = await fetch("/api/theme").then(r => r.json());
    const colors = (t && t.colors) || {};
    if (Object.keys(colors).length) {
      for (const k of THEME_VARS) {
        if (colors[k]) root.style.setProperty("--" + k, colors[k]);
      }
      root.dataset.themeSource = t.source || "gtk";
    } else {
      // builtin / match-off — strip overrides so :root defaults apply
      for (const k of THEME_VARS) root.style.removeProperty("--" + k);
      root.dataset.themeSource = "builtin";
    }
  } catch (e) {
    for (const k of THEME_VARS) root.style.removeProperty("--" + k);
  } finally {
    root.classList.remove("theming");
  }
}

// Never leave the UI hidden if the request stalls.
setTimeout(() => document.documentElement.classList.remove("theming"), 800);
applySystemTheme();

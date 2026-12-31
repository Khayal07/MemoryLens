export type Theme = "dark" | "light";

export function currentTheme(): Theme {
  return document.documentElement.dataset.theme === "light" ? "light" : "dark";
}

/** public/theme.js reads the saved choice on the next visit. */
export function applyTheme(theme: Theme): void {
  document.documentElement.dataset.theme = theme;
  const background = getComputedStyle(document.documentElement).getPropertyValue("--bg").trim();
  document.querySelector("meta[name=theme-color]")?.setAttribute("content", background);
  try {
    localStorage.setItem("memorylens.theme", theme);
  } catch {
    // Storage can be blocked. The theme then lasts until the page is closed.
  }
}

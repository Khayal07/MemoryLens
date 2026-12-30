// Loaded before the page is drawn, so a saved light theme doesn't flash dark first.
// A file of its own because the content security policy allows no inline scripts.
try {
  if (localStorage.getItem("memorylens.theme") === "light") {
    document.documentElement.dataset.theme = "light";
    document.querySelector("meta[name=theme-color]").content = "#e6e4e1";
  }
} catch {
  // Storage can be blocked. The dark theme is the default.
}

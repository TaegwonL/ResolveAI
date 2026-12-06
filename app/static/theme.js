(() => {
  const query = matchMedia("(prefers-color-scheme: dark)");
  const key = "resolveai.theme";
  let preference = "system";
  try {
    const stored = localStorage.getItem(key);
    if (["light", "dark"].includes(stored)) preference = stored;
  } catch {}
  function apply() {
    const dark = preference === "dark" || (preference === "system" && query.matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    const toggle = document.querySelector("#theme-toggle");
    if (!toggle) return;
    toggle.setAttribute("aria-pressed", String(dark));
    toggle.querySelector("use").setAttribute("href", `/static/icons.svg#${dark ? "sun" : "moon"}`);
    document.querySelector("#theme-preference").value = preference;
  }
  function set(value) {
    preference = value;
    try { localStorage.setItem(key, value); } catch {}
    apply();
  }
  apply();
  query.addEventListener("change", apply);
  document.addEventListener("DOMContentLoaded", () => {
    apply();
    document.querySelector("#theme-toggle").addEventListener("click", () => {
      set(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    });
    document.querySelector("#theme-preference").addEventListener("change", (event) => set(event.target.value));
  });
})();

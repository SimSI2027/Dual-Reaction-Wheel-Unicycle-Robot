// Copyright (c) 2026 ED. MIT licence, see LICENSE.
// Before the first paint: dark or light, as chosen here before, else as the system asks.
(() => {
  const system = matchMedia('(prefers-color-scheme: light)');
  const apply = () => {
    let choice = 'system';
    try { choice = localStorage.getItem('theme') ?? 'system'; } catch { /* a browser that keeps nothing: the system's */ }
    document.documentElement.dataset.theme = choice === 'system' ? (system.matches ? 'light' : 'dark') : choice;
    document.documentElement.dataset.choice = choice;
    dispatchEvent(new Event('themechange'));
  };
  system.addEventListener('change', apply);
  window.setTheme = choice => { try { localStorage.setItem('theme', choice); } catch { /* not kept */ } apply(); };
  apply();
})();

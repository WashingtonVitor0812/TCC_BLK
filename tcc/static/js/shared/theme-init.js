/* Aplica o tema previamente salvo antes da renderização para evitar clarões. */
(function () {
  try {
    if (localStorage.getItem("tema") !== "escuro") return;
    document.documentElement.classList.add("dark");

    const aplicarNoBody = () => document.body?.classList.add("dark-mode");
    aplicarNoBody();
    if (!document.body) {
      new MutationObserver((_, observer) => {
        aplicarNoBody();
        if (document.body) observer.disconnect();
      }).observe(document.documentElement, { childList: true });
    }
  } catch (_) {}
}());

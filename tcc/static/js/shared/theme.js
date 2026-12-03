/* Persistência e aplicação do tema visual selecionado pelo usuário. */
(function () {
  async function carregarTema() {
    try {
      const resposta = await fetch("/api/configuracoes/tema");
      const dados = await resposta.json();
      const escuro = dados.tema === "escuro";
      document.body.classList.toggle("dark-mode", escuro);
      document.documentElement.classList.toggle("dark", escuro);
      localStorage.setItem("tema", escuro ? "escuro" : "claro");
      document.querySelectorAll(".theme-switch").forEach(input => input.checked = escuro);
    } catch (_) {}
  }
  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll(".settings-menu").forEach(menu => {
      const botao = menu.querySelector(".settings-trigger");
      const painel = menu.querySelector(".settings-popover");
      botao.addEventListener("click", () => {
        painel.hidden = !painel.hidden;
        botao.setAttribute("aria-expanded", String(!painel.hidden));
      });
      menu.querySelector(".theme-switch").addEventListener("change", async event => {
        const tema = event.target.checked ? "escuro" : "claro";
        document.body.classList.toggle("dark-mode", tema === "escuro");
        document.documentElement.classList.toggle("dark", tema === "escuro");
        localStorage.setItem("tema", tema);
        try { await fetch("/api/configuracoes/tema", { method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ tema }) }); } catch (_) {}
      });
    });
    document.addEventListener("click", event => document.querySelectorAll(".settings-menu").forEach(menu => { if (!menu.contains(event.target)) menu.querySelector(".settings-popover").hidden = true; }));
    document.addEventListener("keydown", event => {
      if (event.key !== "Escape") return;
      document.querySelectorAll(".settings-menu .settings-popover").forEach(painel => painel.hidden = true);
      document.querySelectorAll(".settings-trigger").forEach(botao => botao.setAttribute("aria-expanded", "false"));
    });
    carregarTema();
  });
}());

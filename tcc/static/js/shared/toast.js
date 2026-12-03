/* Componente global para toasts e confirmação de encerramento de sessão. */
(function () {
    let ultimaMensagem = "";
    let ultimoToastEm = 0;

    function removerToast(toast) {
        if (!toast || toast.classList.contains("toast-out")) return;
        window.clearTimeout(toast._timer);
        toast.classList.add("toast-out");
        toast.addEventListener("animationend", event => {
            if (event.target === toast && event.animationName === "toast-out") {
                toast.remove();
            }
        });
    }

    function mostrarToast(mensagem, categoria) {
        if (!mensagem) return;
        const agora = Date.now();
        const toastExistente = [...document.querySelectorAll(".toast-card")].find(toast =>
            toast.querySelector(".toast-card__message")?.textContent === mensagem &&
            !toast.classList.contains("toast-out")
        );
        if (toastExistente) {
            window.clearTimeout(toastExistente._timer);
            toastExistente.classList.remove("toast-out");
            toastExistente.classList.remove("toast-reiniciado");
            toastExistente.classList.add("toast-timer-pausado");
            void toastExistente.offsetWidth;
            toastExistente.classList.remove("toast-timer-pausado");
            toastExistente.classList.add("toast-reiniciado");
            toastExistente._timer = window.setTimeout(() => removerToast(toastExistente), 5500);
            return;
        }
        if (mensagem === ultimaMensagem && agora - ultimoToastEm < 750) return;
        ultimaMensagem = mensagem;
        ultimoToastEm = agora;
        let container = document.getElementById("toast-container");
        if (!container) {
            container = document.createElement("div");
            container.id = "toast-container";
            document.body.appendChild(container);
        }

        const toast = document.createElement("div");
        toast.className = `toast-card ${categoria === "error" ? "error" : ""}`;
        toast.innerHTML = `<span>${categoria === "error" ? "⚠" : "✓"}</span><span class="toast-card__message"></span><button class="toast-card__close" type="button" aria-label="Fechar">&times;</button>`;
        toast.querySelector(".toast-card__message").textContent = mensagem;
        toast.querySelector("button").addEventListener("click", () => removerToast(toast));
        container.appendChild(toast);
        toast._timer = window.setTimeout(() => removerToast(toast), 5500);
    }

    window.mostrarToast = mostrarToast;
    window.alert = mensagem => mostrarToast(mensagem, "error");

    document.addEventListener("click", event => {
        if (event.target.closest(".toast-card__close")) {
            removerToast(event.target.closest(".toast-card"));
        }
    });

    document.addEventListener("DOMContentLoaded", () => {
        const adicionarTooltips = raiz => raiz.querySelectorAll?.("button[aria-label]").forEach(botao => {
            const possuiApenasIcone = !botao.textContent.trim() || botao.querySelector("i") || botao.classList.contains("close-btn");
            if (possuiApenasIcone && !botao.title) botao.title = botao.getAttribute("aria-label");
        });
        adicionarTooltips(document);
        new MutationObserver(registros => registros.forEach(registro =>
            registro.addedNodes.forEach(no => { if (no.nodeType === Node.ELEMENT_NODE) adicionarTooltips(no); })
        )).observe(document.body, { childList: true, subtree: true });

        document.querySelectorAll(".toast-card").forEach(toast => {
            toast._timer = window.setTimeout(() => removerToast(toast), 5500);
        });

        document.addEventListener("input", event => {
            const campo = event.target;
            if (!(campo instanceof HTMLInputElement || campo instanceof HTMLTextAreaElement)) return;
            const limite = Number(campo.maxLength);
            if (limite > 0 && campo.value.length >= limite) {
                mostrarToast("Limite máximo de caracteres atingido!", "error");
            }
        });

        document.addEventListener("keydown", event => {
            const campo = event.target;
            if (!(campo instanceof HTMLInputElement || campo instanceof HTMLTextAreaElement)) return;
            const limite = Number(campo.maxLength);
            const teclaDeTexto = event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey;
            if (limite > 0 && teclaDeTexto && campo.value.length >= limite && campo.selectionStart === campo.selectionEnd) {
                mostrarToast("Limite máximo de caracteres atingido!", "error");
            }
        });

        document.querySelectorAll(".logout-form").forEach(form => {
            form.addEventListener("submit", event => {
                if (form.dataset.confirmado === "true") return;
                event.preventDefault();
                const modal = document.createElement("div");
                modal.className = "logout-confirm-overlay";
                modal.innerHTML = `<div class="logout-confirm-modal" role="dialog" aria-modal="true" aria-labelledby="logoutConfirmTitle"><button class="logout-confirm-close" type="button" aria-label="Fechar">&times;</button><h2 id="logoutConfirmTitle">ENCERRAR SESSÃO?</h2><p>Deseja realmente sair do sistema?</p><div><button class="logout-cancel" type="button">Cancelar</button><button class="logout-accept" type="button">Logout</button></div></div>`;
                const fechar = () => modal.remove();
                modal.querySelector(".logout-confirm-close").addEventListener("click", fechar);
                modal.querySelector(".logout-cancel").addEventListener("click", fechar);
                modal.querySelector(".logout-accept").addEventListener("click", () => {
                    form.dataset.confirmado = "true";
                    form.requestSubmit();
                });
                modal.addEventListener("click", clique => { if (clique.target === modal) fechar(); });
                document.body.appendChild(modal);
                modal.querySelector(".logout-cancel").focus();
            });
        });

        document.addEventListener("mouseover", event => {
            const botao = event.target.closest("button");
            const possuiApenasIcone = !botao?.textContent.trim() || botao?.querySelector("i") || botao?.classList.contains("close-btn");
            if (botao && possuiApenasIcone && !botao.title && botao.getAttribute("aria-label")) {
                botao.title = botao.getAttribute("aria-label");
            }
        });

        document.addEventListener("click", event => {
            const sobreposicao = event.target.classList?.contains("modal-overlay") ? event.target : null;
            if (sobreposicao?.querySelector("form")) event.stopPropagation();
        }, true);
    });

    const fetchOriginal = window.fetch.bind(window);
    window.fetch = async function (...args) {
        const response = await fetchOriginal(...args);
        const tipo = response.headers.get("content-type") || "";
        if (tipo.includes("application/json")) {
            response.clone().json().then(dados => {
                if (dados && dados._toast) mostrarToast(dados._toast.message, dados._toast.category);
            }).catch(() => {});
        }
        return response;
    };
}());

/* Controlador do CRUD de serviços e da exportação de sua listagem. */
let servicos = [];
let tagsDisponiveis = [];
let tagParaExcluir = null;
let tagsEmAtualizacao = false;

function definirTagsOcupadas(ocupado) {
    tagsEmAtualizacao = ocupado;
    document.querySelectorAll(".service-tags-fieldset").forEach(fieldset => { fieldset.disabled = ocupado; });
    ["create", "edit"].forEach(prefixo => {
        document.querySelector(`#${prefixo}Form button[type=submit]`).disabled = ocupado;
    });
}

function cancelarExclusaoTag() {
    if (tagsEmAtualizacao) return;
    tagParaExcluir = null;
    ["create", "edit"].forEach(prefixo => { document.getElementById(`${prefixo}ExcluirTag`).hidden = true; });
}

function confirmarExclusaoTag(tag, prefixo) {
    if (tagsEmAtualizacao) return;
    cancelarExclusaoTag();
    tagParaExcluir = { tag, prefixo };
    document.getElementById(`${prefixo}ExcluirTagNome`).textContent = tag.nome;
    document.getElementById(`${prefixo}ExcluirTag`).hidden = false;
    document.querySelector(`[data-cancel-tag="${prefixo}"]`).focus();
}

async function excluirTagPersonalizada(prefixo) {
    if (tagsEmAtualizacao || !tagParaExcluir || tagParaExcluir.prefixo !== prefixo) return;
    const { tag } = tagParaExcluir;
    definirTagsOcupadas(true);
    try {
        await respostaJson(await fetch(`/api/tags/${encodeURIComponent(tag.id)}`, { method: "DELETE" }));
        tagsDisponiveis = tagsDisponiveis.filter(item => item.id !== tag.id);
        ["create", "edit"].forEach(form => renderizarTags(form, tagsSelecionadas(form)));
        servicos = servicos.map(servico => ({ ...servico, tags: (servico.tags || []).filter(item => item.id !== tag.id) }));
        filtrarServicos();
        document.getElementById(`${prefixo}TagFeedback`).textContent = `Tag “${tag.nome}” excluída de todos os serviços.`;
        definirTagsOcupadas(false);
        cancelarExclusaoTag();
        document.getElementById(`${prefixo}NovaTag`).focus();
    } catch (erro) {
        alert(erro.message || "Não foi possível excluir a tag.");
    } finally {
        definirTagsOcupadas(false);
    }
}

document.querySelectorAll("[data-cancel-tag]").forEach(botao => {
    botao.addEventListener("click", cancelarExclusaoTag);
});
document.querySelectorAll("[data-confirm-tag]").forEach(botao => {
    botao.addEventListener("click", () => excluirTagPersonalizada(botao.dataset.confirmTag));
});

function tagsSelecionadas(prefixo) {
    return [...document.querySelectorAll(`#${prefixo}Tags input:checked`)].map(input => Number(input.value));
}

function renderizarTags(prefixo, selecionadas = []) {
    const container = document.getElementById(`${prefixo}Tags`);
    container.replaceChildren();
    tagsDisponiveis.forEach(tag => {
        const label = document.createElement("label");
        label.className = "service-tag-option";
        const input = document.createElement("input");
        input.type = "checkbox";
        input.value = tag.id;
        input.checked = selecionadas.includes(tag.id);
        const nome = document.createElement("span");
        nome.textContent = tag.nome;
        label.append(input, nome);
        const item = document.createElement("div");
        item.className = "service-tag-item";
        item.appendChild(label);
        if (tag.personalizada) {
            const excluir = criarBotao("remove-tag-btn", "fa-trash", `Excluir tag ${tag.nome}`, () => confirmarExclusaoTag(tag, prefixo));
            item.appendChild(excluir);
        }
        container.appendChild(item);
    });
}

async function carregarTags() {
    const resposta = await fetch("/api/tags");
    if (!resposta.ok) throw new Error("Não foi possível carregar as tags. Tente novamente.");
    const dados = await resposta.json();
    if (!Array.isArray(dados)) throw new Error("Não foi possível carregar as tags.");
    tagsDisponiveis = dados;
}

async function criarTagPersonalizada(prefixo, botao) {
    if (tagsEmAtualizacao) return;
    cancelarExclusaoTag();
    const input = document.getElementById(`${prefixo}NovaTag`);
    const feedback = document.getElementById(`${prefixo}TagFeedback`);
    const nome = input.value.trim();
    if (!nome) { input.focus(); return alert("Informe o nome da tag."); }
    definirTagsOcupadas(true);
    feedback.textContent = "Criando tag…";
    try {
        const retorno = await respostaJson(await fetch("/api/tags", {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ nome })
        }));
        if (!tagsDisponiveis.some(tag => tag.id === retorno.tag.id)) tagsDisponiveis.push(retorno.tag);
        tagsDisponiveis.sort((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
        ["create", "edit"].forEach(form => {
            const selecionadas = tagsSelecionadas(form);
            if (form === prefixo) selecionadas.push(retorno.tag.id);
            renderizarTags(form, selecionadas);
        });
        input.value = "";
        feedback.textContent = `Tag “${retorno.tag.nome}” selecionada. Salve o serviço para vinculá-la.`;
        input.focus();
    } catch (erro) {
        feedback.textContent = "Não foi possível criar a tag.";
        alert(erro.message || "Não foi possível criar a tag.");
    } finally {
        definirTagsOcupadas(false);
        input.focus();
    }
}

document.querySelectorAll("[data-tag-prefix]").forEach(botao => {
    const prefixo = botao.dataset.tagPrefix;
    botao.addEventListener("click", () => criarTagPersonalizada(prefixo, botao));
    document.getElementById(`${prefixo}NovaTag`).addEventListener("keydown", evento => {
        if (evento.key === "Enter") { evento.preventDefault(); botao.click(); }
    });
});

const createModal = document.getElementById("createModal");
const editModal = document.getElementById("editModal");
const tabelaServicos = document.getElementById("servicosTableBody");
const searchInput = document.getElementById("searchInput");
const filterType = document.getElementById("filterType");
const sortOrder = document.getElementById("sortOrder");
const deleteConfirmModal = document.getElementById("deleteConfirmModal");
const deleteConfirmName = document.getElementById("deleteConfirmName");
const attendanceLinkModal = document.getElementById("attendanceLinkModal");
const attendanceLinkName = document.getElementById("attendanceLinkName");
let servicoParaExcluir = null;
let atendimentoVinculado = null;

function abrirModalAtendimentoVinculado(atendimento) {
    atendimentoVinculado = atendimento;
    attendanceLinkName.textContent = atendimento.atendimento_nome || `Atendimento #${atendimento.atendimento_id}`;
    attendanceLinkModal.classList.add("active");
}

function fecharModalAtendimentoVinculado() {
    attendanceLinkModal.classList.remove("active");
    atendimentoVinculado = null;
}

function irParaAtendimentoVinculado() {
    if (!atendimentoVinculado?.atendimento_id) return fecharModalAtendimentoVinculado();
    window.location.href = `/atendimentos?highlight=${encodeURIComponent(atendimentoVinculado.atendimento_id)}`;
}

function formatarMoeda(valor) {
    return Number(valor).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function closeCreateModal() { cancelarExclusaoTag(); createModal.classList.remove("active"); }
function closeEditModal() { cancelarExclusaoTag(); editModal.classList.remove("active"); }

function criarBotao(classe, icone, rotulo, aoClicar) {
    const botao = document.createElement("button");
    botao.type = "button";
    botao.className = classe;
    botao.setAttribute("aria-label", rotulo);
    botao.innerHTML = `<i class="fa-solid ${icone}"></i>`;
    botao.addEventListener("click", aoClicar);
    return botao;
}

function renderServicos(lista = servicos) {
    tabelaServicos.innerHTML = "";
    if (lista.length === 0) {
        const linha = tabelaServicos.insertRow();
        const celula = linha.insertCell();
        celula.colSpan = 5;
        celula.textContent = "Nenhum serviço encontrado.";
        return;
    }

    lista.forEach((servico) => {
        const linha = tabelaServicos.insertRow();
        linha.insertCell().textContent = servico.nome;
        linha.insertCell().textContent = formatarMoeda(servico.valorBase);
        linha.insertCell().textContent = servico.descricao || "";
        const tags = linha.insertCell();
        const listaTags = document.createElement("div");
        listaTags.className = "service-tag-list";
        (servico.tags || []).forEach(tag => {
            const badge = document.createElement("span");
            badge.className = "service-tag-badge";
            badge.textContent = tag.nome;
            listaTags.appendChild(badge);
        });
        if (!listaTags.childElementCount) listaTags.textContent = "Sem tags";
        tags.appendChild(listaTags);
        const acoes = linha.insertCell();
        acoes.append(
            criarBotao("edit-btn", "fa-pen", "Editar serviço", () => openEditModal(servico.id)),
            criarBotao("delete-btn", "fa-trash", "Excluir serviço", () => deleteServico(servico.id))
        );
    });
}

async function respostaJson(resposta) {
    const retorno = await resposta.json();
    if (!resposta.ok || !retorno.success) {
        throw new Error(retorno.erro || "Não foi possível concluir a operação.");
    }
    return retorno;
}

async function carregarServicos() {
    try {
        const resposta = await fetch("/api/servicos");
        if (!resposta.ok) throw new Error("Não foi possível carregar os serviços.");
        const dados = await resposta.json();
        if (!Array.isArray(dados)) throw new Error("A resposta do servidor é inválida.");
        servicos = dados;
        filtrarServicos();
    } catch (erro) {
        console.error("Erro ao carregar serviços:", erro);
        alert(erro.message);
    }
}

function filtrarServicos() {
    renderServicos(obterServicosFiltrados());
}

function obterServicosFiltrados() {
    const termo = searchInput.value.trim().toLowerCase();
    const filtro = filterType.value;

    return servicos.filter((servico) => {
        const nome = servico.nome.toLowerCase();
        const descricao = (servico.descricao || "").toLowerCase();
        const valorBase = formatarMoeda(servico.valorBase).toLowerCase();
        const id = String(servico.id);
        const tags = (servico.tags || []).map(tag => tag.nome.toLowerCase()).join(" ");

        if (filtro === "nome") return nome.includes(termo);
        if (filtro === "descricao") return descricao.includes(termo);
        if (filtro === "valorBase") return valorBase.includes(termo);
        if (filtro === "tags") return tags.includes(termo);
        return nome.includes(termo) || descricao.includes(termo) ||
            valorBase.includes(termo) || id.includes(termo) || tags.includes(termo);
    }).sort((primeiro, segundo) => {
        const [campo, direcao] = (sortOrder.value || "criado-desc").split("-");
        const chave = campo === "nome" ? "nome" : campo === "editado" ? "editadoEm" : "criadoEm";
        const resultado = String(primeiro[chave] || "").localeCompare(String(segundo[chave] || ""), "pt-BR");
        return direcao === "asc" ? resultado : -resultado;
    });
}

function dadosFormulario(prefixo) {
    return {
        nome: document.getElementById(`${prefixo}Nome`).value.trim(),
        valorBase: Number(document.getElementById(`${prefixo}Valor`).value),
        descricao: document.getElementById(`${prefixo}Descricao`).value.trim(),
        tag_ids: tagsSelecionadas(prefixo)
    };
}

function validarServico(servico) {
    if (!servico.nome || !Number.isFinite(servico.valorBase) || servico.valorBase < 0) {
        alert("Informe o nome e um valor base válido.");
        return false;
    }
    return true;
}

document.getElementById("btnNovoServico").addEventListener("click", async () => {
    try { await carregarTags(); } catch (erro) { return alert(erro.message); }
    document.getElementById("createForm").reset();
    document.getElementById("createTagFeedback").textContent = "";
    renderizarTags("create");
    createModal.classList.add("active");
    document.getElementById("createNome").focus();
});

document.getElementById("createForm").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const servico = dadosFormulario("create");
    if (!validarServico(servico)) return;
    try {
        await respostaJson(await fetch("/pegar_servico", {
            method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(servico)
        }));
        closeCreateModal();
        evento.target.reset();
        await carregarServicos();
    } catch (erro) {
        console.error("Erro ao cadastrar serviço:", erro);
        alert(erro.message);
    }
});

async function openEditModal(id) {
    const servico = servicos.find((item) => Number(item.id) === Number(id));
    if (!servico) return alert("Serviço não encontrado.");
    try { await carregarTags(); } catch (erro) { return alert(erro.message); }
    document.getElementById("editNovaTag").value = "";
    document.getElementById("editTagFeedback").textContent = "";
    renderizarTags("edit", (servico.tags || []).map(tag => tag.id));
    document.getElementById("editId").value = servico.id;
    document.getElementById("editNome").value = servico.nome;
    document.getElementById("editValor").value = servico.valorBase;
    document.getElementById("editDescricao").value = servico.descricao || "";
    editModal.classList.add("active");
    document.getElementById("editNome").focus();
}

document.getElementById("editForm").addEventListener("submit", async (evento) => {
    evento.preventDefault();
    const servico = { id: Number(document.getElementById("editId").value), ...dadosFormulario("edit") };
    if (!validarServico(servico)) return;
    try {
        await respostaJson(await fetch("/pegar_servico", {
            method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(servico)
        }));
        closeEditModal();
        await carregarServicos();
    } catch (erro) {
        console.error("Erro ao atualizar serviço:", erro);
        alert(erro.message);
    }
});

async function deleteServico(id) {
    const servico = servicos.find((item) => Number(item.id) === Number(id));
    if (!servico) return;
    servicoParaExcluir = servico;
    deleteConfirmName.textContent = servico.nome;
    deleteConfirmModal.classList.add("active");
}

async function executarExclusaoServico() {
    if (!servicoParaExcluir) return;
    const id = servicoParaExcluir.id;
    try {
        const resposta = await fetch("/pegar_servico", {
            method: "DELETE", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id })
        });
        const retorno = await resposta.json();
        if (!resposta.ok || !retorno.success) {
            if (retorno.atendimento_id) {
                fecharConfirmacaoExclusao();
                abrirModalAtendimentoVinculado(retorno);
                return;
            }
            throw new Error(retorno.erro || "Não foi possível excluir o serviço.");
        }
        fecharConfirmacaoExclusao();
        await carregarServicos();
    } catch (erro) {
        console.error("Erro ao excluir serviço:", erro);
        alert(erro.message);
    }
}

function fecharConfirmacaoExclusao() {
    deleteConfirmModal.classList.remove("active");
    servicoParaExcluir = null;
}

createModal.addEventListener("click", (evento) => {
    if (evento.target === createModal) closeCreateModal();
});
editModal.addEventListener("click", (evento) => {
    if (evento.target === editModal) closeEditModal();
});
deleteConfirmModal.addEventListener("click", (evento) => {
    if (evento.target === deleteConfirmModal) fecharConfirmacaoExclusao();
});
document.getElementById("closeDeleteConfirm").addEventListener("click", fecharConfirmacaoExclusao);
document.getElementById("cancelDeleteConfirm").addEventListener("click", fecharConfirmacaoExclusao);
document.getElementById("confirmDeleteAction").addEventListener("click", executarExclusaoServico);
attendanceLinkModal.addEventListener("click", (evento) => {
    if (evento.target === attendanceLinkModal) fecharModalAtendimentoVinculado();
});
document.getElementById("closeAttendanceLink").addEventListener("click", fecharModalAtendimentoVinculado);
document.getElementById("cancelAttendanceLink").addEventListener("click", fecharModalAtendimentoVinculado);
document.getElementById("goToAttendanceLink").addEventListener("click", irParaAtendimentoVinculado);
document.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") {
        closeCreateModal();
        closeEditModal();
        fecharConfirmacaoExclusao();
        fecharModalAtendimentoVinculado();
    }
});

function opcoesPdfServicos() {
    return {
        titulo: "Lista de serviços",
        subtitulo: `Total de serviços exibidos: ${obterServicosFiltrados().length}`,
        nomeArquivo: "lista_servicos.pdf",
        colunas: [
            { titulo: "Nome", chave: "nome", largura: 70 },
            { titulo: "Valor base", chave: "valorBase", largura: 35 },
            { titulo: "Descrição", chave: "descricao", largura: 164 }
        ],
        linhas: obterServicosFiltrados().map(servico => ({
            nome: servico.nome,
            valorBase: formatarMoeda(servico.valorBase),
            descricao: servico.descricao
        }))
    };
}

document.getElementById("btnGerarPDF").addEventListener("click", () => {
    try {
        window.BLKPDF.baixar(opcoesPdfServicos());
    } catch (erro) {
        alert(erro.message);
    }
});

document.getElementById("btnCompartilharPDF").addEventListener("click", async () => {
    try {
        await window.BLKPDF.compartilhar(opcoesPdfServicos());
    } catch (erro) {
        alert(erro.message);
    }
});

searchInput.addEventListener("input", filtrarServicos);
filterType.addEventListener("change", filtrarServicos);
sortOrder.addEventListener("change", filtrarServicos);

carregarServicos();

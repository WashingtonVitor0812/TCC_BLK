// ============================================================
// DADOS
// ============================================================

// Esta variável representa os clientes atualmente
// carregados do banco de dados através do Flask.

/* Controlador do CRUD de clientes, incluindo máscara de telefone. */
let clientes = [];


// ============================================================
// ELEMENTOS DA PÁGINA
// ============================================================

const searchInput =
    document.getElementById("searchInput");

const filterType =
    document.getElementById("filterType");
const sortOrder = document.getElementById("sortOrder");

const createModal =
    document.getElementById("createModal");

const editModal =
    document.getElementById("editModal");

const clientesTableBody =
    document.getElementById("clientesTableBody");

const deleteConfirmModal = document.getElementById("deleteConfirmModal");
const deleteConfirmName = document.getElementById("deleteConfirmName");
const attendanceLinkModal = document.getElementById("attendanceLinkModal");
const attendanceLinkName = document.getElementById("attendanceLinkName");
let clienteParaExcluir = null;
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


// ============================================================
// TELEFONE
// ============================================================

function formatarTelefone(valor) {
    const numeros = String(valor || "").replace(/\D/g, "").slice(0, 11);

    if (numeros.length <= 2) return numeros ? `(${numeros}` : "";
    if (numeros.length <= 6) return `(${numeros.slice(0, 2)}) ${numeros.slice(2)}`;
    if (numeros.length <= 10) {
        return `(${numeros.slice(0, 2)}) ${numeros.slice(2, 6)}-${numeros.slice(6)}`;
    }
    return `(${numeros.slice(0, 2)}) ${numeros.slice(2, 3)} ${numeros.slice(3, 7)}-${numeros.slice(7)}`;
}

function configurarMascaraTelefone(id) {
    const input = document.getElementById(id);
    if (!input) return;

    input.addEventListener("input", () => {
        input.value = formatarTelefone(input.value);
    });
}

configurarMascaraTelefone("createTelefone");
configurarMascaraTelefone("editTelefone");


// ============================================================
// RENDERIZAÇÃO DOS CLIENTES
// ============================================================

function renderClientes(lista = clientes) {

    clientesTableBody.innerHTML = "";


    // Caso não existam clientes

    if (lista.length === 0) {

        const tr =
            document.createElement("tr");

        const td =
            document.createElement("td");

        td.colSpan = 6;

        td.textContent =
            "Nenhum cliente encontrado.";

        tr.appendChild(td);

        clientesTableBody.appendChild(tr);

        return;
    }


    // Cria cada linha da tabela

    lista.forEach(cliente => {

        const tr =
            document.createElement("tr");


        // ----------------------------------------
        // Nome
        // ----------------------------------------

        const tdNome =
            document.createElement("td");

        tdNome.textContent =
            cliente.nome || "";

        tr.appendChild(tdNome);


        // ----------------------------------------
        // Telefone
        // ----------------------------------------

        const tdTelefone =
            document.createElement("td");

        tdTelefone.textContent =
            cliente.telefone || "";

        tr.appendChild(tdTelefone);


        // ----------------------------------------
        // Data de cadastro
        // ----------------------------------------

        const tdData =
            document.createElement("td");

        tdData.textContent =
            formatarData(cliente.dataCadastro);

        tr.appendChild(tdData);


        // ----------------------------------------
        // Endereço
        // ----------------------------------------

        const tdEndereco =
            document.createElement("td");

        tdEndereco.textContent =
            cliente.endereco || "";

        tr.appendChild(tdEndereco);


        // ----------------------------------------
        // ID
        // ----------------------------------------

        const tdId =
            document.createElement("td");

        tdId.textContent =
            cliente.id;

        tr.appendChild(tdId);


        // ----------------------------------------
        // Ações
        // ----------------------------------------

        const tdAcoes =
            document.createElement("td");


        // Botão editar

        const botaoEditar =
            document.createElement("button");

        botaoEditar.type = "button";

        botaoEditar.className =
            "edit-btn";

        botaoEditar.setAttribute(
            "aria-label",
            "Editar cliente"
        );


        const iconeEditar =
            document.createElement("i");

        iconeEditar.className =
            "fa-solid fa-pen";


        botaoEditar.appendChild(
            iconeEditar
        );


        botaoEditar.addEventListener(
            "click",
            () => {

                openEditModal(
                    cliente.id
                );

            }
        );


        // Botão excluir

        const botaoExcluir =
            document.createElement("button");

        botaoExcluir.type = "button";

        botaoExcluir.className =
            "delete-btn";

        botaoExcluir.setAttribute(
            "aria-label",
            "Excluir cliente"
        );


        const iconeExcluir =
            document.createElement("i");

        iconeExcluir.className =
            "fa-solid fa-trash";


        botaoExcluir.appendChild(
            iconeExcluir
        );


        botaoExcluir.addEventListener(
            "click",
            () => {

                deleteClient(
                    cliente.id
                );

            }
        );


        tdAcoes.appendChild(
            botaoEditar
        );

        tdAcoes.appendChild(
            botaoExcluir
        );


        tr.appendChild(tdAcoes);


        // Adiciona a linha à tabela

        clientesTableBody.appendChild(tr);

    });

}


// ============================================================
// FORMATAÇÃO DA DATA
// ============================================================

function formatarData(data) {

    if (!data) {
        return "";
    }


    /*
        O Flask envia a data como:

        YYYY-MM-DD

        Exemplo:

        2026-07-30

        A função transforma para:

        30/07/2026
    */

    const partes =
        data.split("-");


    if (partes.length !== 3) {

        return data;

    }


    return (
        partes[2] +
        "/" +
        partes[1] +
        "/" +
        partes[0]
    );

}


// ============================================================
// CARREGAR CLIENTES
// ============================================================

async function carregarClientes() {

    try {

        const resposta =
            await fetch(
                "/api/clientes"
            );


        if (!resposta.ok) {

            throw new Error(
                "Erro ao carregar clientes."
            );

        }


        clientes =
            await resposta.json();


        filtrarClientes();

    }

    catch (erro) {

        console.error(
            "Erro:",
            erro
        );


        alert(
            "Não foi possível carregar os clientes."
        );

    }

}


// ============================================================
// PESQUISA
// ============================================================

function obterClientesFiltrados() {
    const termo = searchInput.value.trim().toLowerCase();
    const filtro = filterType.value;

    return clientes.filter(cliente => {

                    const nome =
                        (
                            cliente.nome || ""
                        ).toLowerCase();


                    const telefone =
                        (
                            cliente.telefone || ""
                        ).toLowerCase();


                    const endereco =
                        (
                            cliente.endereco || ""
                        ).toLowerCase();


                    const id =
                        String(
                            cliente.id || ""
                        );


                    if (filtro === "nome") {
                        return nome.includes(termo);
                    }

                    if (filtro === "telefone") {
                        return telefone.includes(termo);
                    }

                    if (filtro === "dataCadastro") {
                        return formatarData(cliente.dataCadastro)
                            .toLowerCase()
                            .includes(termo);
                    }

                    if (filtro === "endereco") {
                        return endereco.includes(termo);
                    }

                    if (filtro === "id") {
                        return id.includes(termo);
                    }

                    return nome.includes(termo) ||
                        telefone.includes(termo) ||
                        endereco.includes(termo) ||
                        id.includes(termo) ||
                        formatarData(cliente.dataCadastro)
                            .toLowerCase()
                            .includes(termo);

    }).sort((primeiro, segundo) => {
        const [campo, direcao] = (sortOrder.value || "criado-desc").split("-");
        const chave = campo === "nome" ? "nome" : campo === "editado" ? "editadoEm" : "criadoEm";
        const resultado = String(primeiro[chave] || "").localeCompare(String(segundo[chave] || ""), "pt-BR");
        return direcao === "asc" ? resultado : -resultado;
    });
}

function filtrarClientes() {
    renderClientes(obterClientesFiltrados());
}

searchInput.addEventListener("input", filtrarClientes);

filterType.addEventListener(
    "change",
    filtrarClientes
);
sortOrder.addEventListener("change", filtrarClientes);


// ============================================================
// ABRIR MODAL DE CRIAÇÃO
// ============================================================

document
    .getElementById("btnNovoCliente")
    .addEventListener(
        "click",
        () => {

            document
                .getElementById("createForm")
                .reset();


            createModal.classList.add(
                "active"
            );


            document
                .getElementById("createNome")
                .focus();

        }
    );


// ============================================================
// CREATE — CADASTRAR CLIENTE
// ============================================================

document
    .getElementById("createForm")
    .addEventListener(
        "submit",
        async (e) => {

            e.preventDefault();


            // ----------------------------------------
            // Coleta os dados
            // ----------------------------------------

            const dados = {

                nome:
                    document
                        .getElementById("createNome")
                        .value
                        .trim(),

                telefone:
                    document
                        .getElementById("createTelefone")
                        .value
                        .trim(),

                endereco:
                    document
                        .getElementById("createEndereco")
                        .value
                        .trim()

            };


            // ----------------------------------------
            // Validação básica
            // ----------------------------------------

            if (
                !dados.nome ||
                !dados.telefone ||
                !dados.endereco
            ) {

                alert(
                    "Preencha todos os campos."
                );

                return;

            }


            try {

                // ------------------------------------
                // Envia para o Flask
                // ------------------------------------

                const resposta =
                    await fetch(
                        "/pegar_cliente",
                        {

                            method: "POST",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body:
                                JSON.stringify(
                                    dados
                                )

                        }
                    );


                // ------------------------------------
                // Lê resposta
                // ------------------------------------

                const retorno =
                    await resposta.json();


                // ------------------------------------
                // Verifica erro
                // ------------------------------------

                if (
                    !resposta.ok ||
                    !retorno.success
                ) {

                    alert(
                        retorno.erro ||
                        "Erro ao cadastrar cliente."
                    );

                    return;

                }


                // ------------------------------------
                // Sucesso
                // ------------------------------------

                closeCreateModal();


                document
                    .getElementById("createForm")
                    .reset();


                // Recarrega os dados do banco

                await carregarClientes();

            }

            catch (erro) {

                console.error(
                    "Erro ao cadastrar:",
                    erro
                );


                alert(
                    "Erro de comunicação com o servidor."
                );

            }

        }
    );


// ============================================================
// ABRIR MODAL DE EDIÇÃO
// ============================================================

function openEditModal(id) {

    const cliente =
        clientes.find(
            c => Number(c.id) === Number(id)
        );


    if (!cliente) {

        alert(
            "Cliente não encontrado."
        );

        return;

    }


    // ----------------------------------------
    // Preenche os campos
    // ----------------------------------------

    document
        .getElementById("editId")
        .value =
            cliente.id;


    document
        .getElementById("editNome")
        .value =
            cliente.nome || "";


    document
        .getElementById("editTelefone")
        .value =
            formatarTelefone(cliente.telefone || "");


    document
        .getElementById("editEndereco")
        .value =
            cliente.endereco || "";


    // ----------------------------------------
    // Abre modal
    // ----------------------------------------

    editModal.classList.add(
        "active"
    );


    document
        .getElementById("editNome")
        .focus();

}


// ============================================================
// UPDATE — EDITAR CLIENTE
// ============================================================

document
    .getElementById("editForm")
    .addEventListener(
        "submit",
        async (e) => {

            e.preventDefault();


            // ----------------------------------------
            // ID
            // ----------------------------------------

            const id =
                Number(
                    document
                        .getElementById("editId")
                        .value
                );


            // ----------------------------------------
            // Dados
            // ----------------------------------------

            const dados = {

                id: id,

                nome:
                    document
                        .getElementById("editNome")
                        .value
                        .trim(),

                telefone:
                    document
                        .getElementById("editTelefone")
                        .value
                        .trim(),

                endereco:
                    document
                        .getElementById("editEndereco")
                        .value
                        .trim()

            };


            // ----------------------------------------
            // Validação
            // ----------------------------------------

            if (
                !dados.nome ||
                !dados.telefone ||
                !dados.endereco
            ) {

                alert(
                    "Preencha todos os campos."
                );

                return;

            }


            try {

                // ------------------------------------
                // Envia para o Flask
                // ------------------------------------

                const resposta =
                    await fetch(
                        "/pegar_cliente",
                        {

                            method: "PUT",

                            headers: {
                                "Content-Type":
                                    "application/json"
                            },

                            body:
                                JSON.stringify(
                                    dados
                                )

                        }
                    );


                // ------------------------------------
                // Resposta
                // ------------------------------------

                const retorno =
                    await resposta.json();


                // ------------------------------------
                // Erro
                // ------------------------------------

                if (
                    !resposta.ok ||
                    !retorno.success
                ) {

                    alert(
                        retorno.erro ||
                        "Erro ao atualizar cliente."
                    );

                    return;

                }


                // ------------------------------------
                // Sucesso
                // ------------------------------------

                closeEditModal();


                // Recarrega diretamente do banco

                await carregarClientes();

            }

            catch (erro) {

                console.error(
                    "Erro ao atualizar:",
                    erro
                );


                alert(
                    "Erro de comunicação com o servidor."
                );

            }

        }
    );


// ============================================================
// DELETE — EXCLUIR CLIENTE
// ============================================================

async function deleteClient(id) {

    const cliente = clientes.find(item => Number(item.id) === Number(id));
    if (!cliente) return;

    clienteParaExcluir = cliente;
    deleteConfirmName.textContent = cliente.nome || "este cliente";
    deleteConfirmModal.classList.add("active");
}

async function executarExclusaoCliente() {

    if (!clienteParaExcluir) return;
    const id = clienteParaExcluir.id;

    // ----------------------------------------
    // Confirmação
    // ----------------------------------------

    try {

        // ------------------------------------
        // Envia DELETE para o Flask
        // ------------------------------------

        const resposta =
            await fetch(
                "/pegar_cliente",
                {

                    method: "DELETE",

                    headers: {
                        "Content-Type":
                            "application/json"
                    },

                    body:
                        JSON.stringify({
                            id: id
                        })

                }
            );


        // ------------------------------------
        // Resposta
        // ------------------------------------

        const retorno =
            await resposta.json();


        // ------------------------------------
        // Erro
        // ------------------------------------

        if (
            !resposta.ok ||
            !retorno.success
        ) {

            if (retorno.atendimento_id) {
                fecharConfirmacaoExclusao();
                abrirModalAtendimentoVinculado(retorno);
                return;
            }

            alert(
                retorno.erro ||
                "Erro ao excluir cliente."
            );

            return;

        }


        // ------------------------------------
        // Sucesso
        // ------------------------------------

        await carregarClientes();
        fecharConfirmacaoExclusao();

    }

    catch (erro) {

        console.error(
            "Erro ao excluir:",
            erro
        );


        alert(
            "Erro de comunicação com o servidor."
        );

    }

}

function fecharConfirmacaoExclusao() {
    deleteConfirmModal.classList.remove("active");
    clienteParaExcluir = null;
}

deleteConfirmModal.addEventListener("click", event => {
    if (event.target === deleteConfirmModal) fecharConfirmacaoExclusao();
});
document.getElementById("closeDeleteConfirm").addEventListener("click", fecharConfirmacaoExclusao);
document.getElementById("cancelDeleteConfirm").addEventListener("click", fecharConfirmacaoExclusao);
document.getElementById("confirmDeleteAction").addEventListener("click", executarExclusaoCliente);
attendanceLinkModal.addEventListener("click", event => {
    if (event.target === attendanceLinkModal) fecharModalAtendimentoVinculado();
});
document.getElementById("closeAttendanceLink").addEventListener("click", fecharModalAtendimentoVinculado);
document.getElementById("cancelAttendanceLink").addEventListener("click", fecharModalAtendimentoVinculado);
document.getElementById("goToAttendanceLink").addEventListener("click", irParaAtendimentoVinculado);


// ============================================================
// FECHAR MODAL DE CRIAÇÃO
// ============================================================

function closeCreateModal() {

    createModal.classList.remove(
        "active"
    );

}


// ============================================================
// FECHAR MODAL DE EDIÇÃO
// ============================================================

function closeEditModal() {

    editModal.classList.remove(
        "active"
    );

}


// ============================================================
// FECHAR TODOS OS MODAIS
// ============================================================

function closeAllModals() {

    closeCreateModal();

    closeEditModal();

    fecharConfirmacaoExclusao();

    fecharModalAtendimentoVinculado();

}


// ============================================================
// CLICAR FORA DO MODAL
// ============================================================

createModal.addEventListener(
    "click",
    (e) => {

        if (
            e.target === createModal
        ) {

            closeCreateModal();

        }

    }
);


editModal.addEventListener(
    "click",
    (e) => {

        if (
            e.target === editModal
        ) {

            closeEditModal();

        }

    }
);


// ============================================================
// TECLA ESC
// ============================================================

document.addEventListener(
    "keydown",
    (e) => {

        if (e.key === "Escape") {

            closeAllModals();

        }

    }
);


// ============================================================
// INICIALIZAÇÃO
// ============================================================

function opcoesPdfClientes() {
    return {
        titulo: "Lista de clientes",
        subtitulo: `Total de clientes exibidos: ${obterClientesFiltrados().length}`,
        nomeArquivo: "lista_clientes.pdf",
        colunas: [
            { titulo: "Nome", chave: "nome", largura: 62 },
            { titulo: "Telefone", chave: "telefone", largura: 42 },
            { titulo: "Data de cadastro", chave: "dataCadastro", largura: 38 },
            { titulo: "Endereço", chave: "endereco", largura: 111 },
            { titulo: "ID", chave: "id", largura: 16 }
        ],
        linhas: obterClientesFiltrados().map(cliente => ({
            nome: cliente.nome,
            telefone: cliente.telefone,
            dataCadastro: formatarData(cliente.dataCadastro),
            endereco: cliente.endereco,
            id: cliente.id
        }))
    };
}

document.getElementById("btnGerarPDF").addEventListener("click", () => {
    try {
        window.BLKPDF.baixar(opcoesPdfClientes());
    } catch (erro) {
        alert(erro.message);
    }
});

document.getElementById("btnCompartilharPDF").addEventListener("click", async () => {
    try {
        await window.BLKPDF.compartilhar(opcoesPdfClientes());
    } catch (erro) {
        alert(erro.message);
    }
});

carregarClientes();

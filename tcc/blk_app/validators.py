"""Validação dos dados de clientes, atendimentos e lembretes."""

from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from .constants import LIMITES, STATUS
from .extensions import db
from .models import Atendimento, Cliente, Servico
from .clock import hoje
from .recurrence import validar_recorrencia


def validar_tamanho(valor, limite, campo):
    if valor is not None and len(str(valor)) > limite:
        raise ValueError(f"{campo} deve ter no maximo {limite} caracteres.")


def endereco_do_atendimento(dados, cliente, existente=None):
    """Preenche a partir do cliente, sem sobrescrever o local já registrado."""
    origem = existente if existente and existente.cliente_id == cliente.id else cliente
    valores = []
    for campo, rotulo in (
        ("endereco", "Endereço do atendimento"),
        ("link_endereco", "Link de localização"),
    ):
        valor = dados[campo] if campo in dados else getattr(origem, campo)
        if valor is not None and not isinstance(valor, str):
            raise ValueError(f"{rotulo} deve ser um texto.")
        valor = valor.strip() if valor else None
        valor = valor or None
        validar_tamanho(valor, 255, rotulo)
        valores.append(valor)
    endereco, link = valores
    if link:
        try:
            url = urlsplit(link)
            valido = (
                url.scheme.lower() in {"http", "https"}
                and bool(url.hostname)
                and not any(c.isspace() for c in link)
            )
        except ValueError:
            valido = False
        if not valido:
            raise ValueError(
                "Informe um link de localização válido, começando com http:// ou https://."
            )
    return endereco, link


def parse_atendimento(dados, existente=None):
    """Valida o payload de atendimento e retorna objetos prontos para persistência."""
    if not isinstance(dados, dict):
        raise ValueError("Formato inválido.")
    nome = str(dados.get("nome", "")).strip()
    if not nome:
        raise ValueError("Nome do atendimento não informado.")
    validar_tamanho(nome, LIMITES["atendimento_nome"], "Nome do atendimento")
    try:
        cliente_id = int(dados.get("id_cliente", dados.get("cliente_id")))
    except (TypeError, ValueError):
        raise ValueError("Cliente não informado.")
    cliente = db.session.get(Cliente, cliente_id)
    if not cliente:
        raise LookupError("Cliente não encontrado.")
    status = (
        str(dados.get("status", existente.status if existente else "PENDENTE"))
        .strip()
        .upper()
        .replace(" ", "_")
    )
    if status not in STATUS:
        raise ValueError("Status inválido.")
    try:
        data_atendimento = date.fromisoformat(
            dados.get("data_atendimento")
            or str(existente.data_atendimento if existente else hoje())
        )
    except ValueError:
        raise ValueError("Data do atendimento inválida.")
    data_conclusao = dados.get(
        "data_conclusao",
        (
            str(existente.data_conclusao)
            if existente and existente.data_conclusao
            else None
        ),
    )
    try:
        data_conclusao = date.fromisoformat(data_conclusao) if data_conclusao else None
    except ValueError:
        raise ValueError("Data de conclusão inválida.")
    itens = dados.get("servicos")
    if not isinstance(itens, list) or not itens:
        raise ValueError("Adicione pelo menos um serviço ao atendimento.")
    selecionados, ids = [], set()
    for item in itens:
        try:
            servico_id, quantidade = int(item.get("servico_id")), int(
                item.get("quantidade")
            )
        except (AttributeError, TypeError, ValueError):
            raise ValueError("Serviços do atendimento inválidos.")
        if quantidade < 1 or servico_id in ids:
            raise ValueError("Serviços do atendimento inválidos.")
        servico = db.session.get(Servico, servico_id)
        if not servico:
            raise LookupError("Um ou mais serviços não foram encontrados.")
        ids.add(servico_id)
        selecionados.append((servico, quantidade))
    try:
        desconto = Decimal(str(dados.get("desconto", 0)))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Desconto inválido.")
    if desconto < 0:
        raise ValueError("O desconto não pode ser negativo.")
    descricao = dados.get("descricao")
    validar_tamanho(descricao, LIMITES["texto"], "Descricao")
    endereco, link_endereco = endereco_do_atendimento(dados, cliente, existente)
    return (
        nome,
        cliente,
        status,
        data_atendimento,
        data_conclusao,
        descricao,
        desconto,
        selecionados,
        validar_recorrencia(
            dados.get("recorrencia", existente.recorrencia if existente else None)
        ),
        endereco,
        link_endereco,
    )


def dados_lembrete(dados, existente=None):
    """Valida o atendimento, a data permitida e a descrição de um lembrete."""
    if not isinstance(dados, dict):
        raise ValueError("Informe os dados do lembrete em um formato válido.")
    dia_inteiro = dados.get(
        "dia_inteiro", bool(existente.dia_inteiro) if existente else False
    )
    if type(dia_inteiro) is not bool:
        raise ValueError(
            "Informe se o lembrete leva o dia inteiro usando verdadeiro ou falso."
        )
    try:
        atendimento = db.session.get(Atendimento, int(dados.get("id_atendimento")))
        data_lembrete = date.fromisoformat(dados.get("data"))
    except (TypeError, ValueError):
        raise ValueError("Atendimento ou data inválidos.")
    if not atendimento:
        raise LookupError("Atendimento não encontrado.")
    if data_lembrete < hoje() - timedelta(days=365):
        raise ValueError("Lembretes em datas passadas podem ter, no máximo, um ano.")
    descricao = str(dados.get("descricao") or "").strip()
    validar_tamanho(descricao, LIMITES["texto"], "Descricao")
    return atendimento, data_lembrete, descricao, dia_inteiro

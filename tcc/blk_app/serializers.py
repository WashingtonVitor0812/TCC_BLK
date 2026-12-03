"""Conversão dos modelos para os dados consumidos pela interface."""

from .tagging import TAGS_PADRAO
from .recurrence import RECORRENCIAS, proxima_recorrencia


def cliente_json(cliente):
    return {
        "id": cliente.id,
        "nome": cliente.nome,
        "telefone": cliente.telefone,
        "endereco": cliente.endereco,
        "dataCadastro": str(cliente.data_cadastro),
        "linkEndereco": cliente.link_endereco,
        "criadoEm": cliente.criado_em.isoformat() if cliente.criado_em else None,
        "editadoEm": (
            cliente.atualizado_em.isoformat() if cliente.atualizado_em else None
        ),
    }


def tag_json(tag):
    return {
        "id": tag.id,
        "nome": tag.nome,
        "personalizada": tag.nome_normalizado not in TAGS_PADRAO,
    }


def servico_json(servico):
    return {
        "id": servico.id,
        "nome": servico.nome,
        "valorBase": float(servico.valor_base),
        "tags": [tag_json(tag) for tag in servico.tags],
        "descricao": servico.descricao,
        "criadoEm": servico.criado_em.isoformat() if servico.criado_em else None,
        "editadoEm": (
            servico.atualizado_em.isoformat() if servico.atualizado_em else None
        ),
    }


def lembrete_json(lembrete):
    return {
        "id": lembrete.id,
        "id_atendimento": lembrete.atendimento_id,
        "data": lembrete.data.isoformat(),
        "descricao": lembrete.descricao or "",
        "dia_inteiro": bool(lembrete.dia_inteiro),
        "atendimento": (
            (lembrete.atendimento.nome or f"Atendimento #{lembrete.atendimento_id}")
            if lembrete.atendimento
            else "Atendimento não encontrado"
        ),
    }


def atendimento_json(atendimento, detalhado=False):
    proxima = proxima_recorrencia(atendimento)
    dados = {
        "id": atendimento.id,
        "id_cliente": atendimento.cliente_id,
        "cliente": atendimento.cliente.nome,
        "nome": atendimento.nome,
        "descricao": atendimento.descricao or "",
        "endereco": atendimento.endereco,
        "link_endereco": atendimento.link_endereco,
        "data_encerramento": (
            atendimento.data_encerramento.isoformat()
            if atendimento.data_encerramento
            else None
        ),
        "arquivado_em": (
            atendimento.arquivado_em.isoformat() if atendimento.arquivado_em else None
        ),
        "status": atendimento.status or "PENDENTE",
        "recorrencia": atendimento.recorrencia,
        "recorrencia_rotulo": RECORRENCIAS.get(atendimento.recorrencia),
        "proxima_recorrencia": proxima.isoformat() if proxima else None,
        "origem_recorrencia_id": atendimento.origem_recorrencia_id,
        "data_atendimento": str(atendimento.data_atendimento),
        "data_conclusao": (
            str(atendimento.data_conclusao) if atendimento.data_conclusao else None
        ),
        "desconto": float(atendimento.desconto or 0),
        "valor_total": float(atendimento.valor_total or 0),
        "criadoEm": (
            atendimento.criado_em.isoformat() if atendimento.criado_em else None
        ),
        "editadoEm": (
            atendimento.atualizado_em.isoformat() if atendimento.atualizado_em else None
        ),
    }
    lembrete = max(atendimento.lembretes, key=lambda item: item.id, default=None)
    dados["data_lembrete"] = str(lembrete.data) if lembrete else None
    if detalhado:
        dados["servicos"] = [
            {
                "id": item.servico_id,
                "nome": item.servico.nome,
                "quantidade": item.quantidade,
                "valorUnitario": (
                    float(item.valor / item.quantidade)
                    if item.valor is not None
                    else float(item.servico.valor_base)
                ),
                "valor": float(
                    item.valor
                    if item.valor is not None
                    else item.servico.valor_base * item.quantidade
                ),
            }
            for item in atendimento.itens
        ]
        dados["lembrete"] = {"id": lembrete.id} if lembrete else None
    else:
        dados["servicos"] = (
            ", ".join(item.servico.nome for item in atendimento.itens)
            or "Sem serviço informado"
        )
        dados["titulo"] = f"{dados['cliente']} — {dados['servicos']}"
    return dados

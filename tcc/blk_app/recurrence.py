"""Intervalos, vencimentos e seleção de atendimentos recorrentes."""

from datetime import timedelta

from sqlalchemy.orm import aliased, joinedload

from .clock import adicionar_meses, hoje
from .models import Atendimento, AtendimentoServico

RECORRENCIAS = {
    "30_DIAS": "30 dias",
    "60_DIAS": "60 dias",
    "90_DIAS": "90 dias",
    "6_MESES": "6 meses",
}


def copiar_atendimento(original):
    """Copia os dados praticados, sem datas de encerramento nem lembretes."""
    copia = Atendimento(
        cliente_id=original.cliente_id,
        nome=original.nome,
        descricao=original.descricao,
        endereco=original.endereco,
        link_endereco=original.link_endereco,
        desconto=original.desconto,
        valor_total=original.valor_total,
        status="PENDENTE",
        data_atendimento=hoje(),
        recorrencia=original.recorrencia,
        # O vínculo único também identifica a recriação manual pelo histórico.
        origem_recorrencia_id=original.id,
    )
    for item in original.itens:
        copia.itens.append(
            AtendimentoServico(
                servico_id=item.servico_id,
                quantidade=item.quantidade,
                valor=item.valor,
            )
        )
    return copia


def validar_recorrencia(valor):
    if valor is None or valor == "":
        return None
    if not isinstance(valor, str) or valor not in RECORRENCIAS:
        raise ValueError("Selecione uma recorrência de 30, 60, 90 dias ou 6 meses.")
    return valor


def proxima_recorrencia(atendimento):
    if (
        atendimento.status != "CONCLUIDO"
        or not atendimento.data_conclusao
        or not atendimento.recorrencia
    ):
        return None
    if atendimento.recorrencia == "6_MESES":
        return adicionar_meses(atendimento.data_conclusao, 6)
    return atendimento.data_conclusao + timedelta(
        days=int(atendimento.recorrencia.split("_")[0])
    )


def recorrencias_pendentes():
    copia = aliased(Atendimento)
    candidatos = (
        Atendimento.query.options(joinedload(Atendimento.cliente))
        .outerjoin(copia, copia.origem_recorrencia_id == Atendimento.id)
        .filter(
            Atendimento.status == "CONCLUIDO",
            Atendimento.recorrencia.isnot(None),
            Atendimento.data_conclusao.isnot(None),
            copia.id.is_(None),
        )
        .all()
    )
    pendentes = [(a, proxima_recorrencia(a)) for a in candidatos]
    return sorted(
        [(a, data) for a, data in pendentes if data and data <= hoje()],
        key=lambda item: (item[1], item[0].id),
    )

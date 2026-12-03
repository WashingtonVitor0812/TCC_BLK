"""Indicadores de atendimentos concluídos e distribuição do faturamento bruto."""

from decimal import Decimal

from sqlalchemy import func

from .extensions import db
from .models import Atendimento, AtendimentoServico, Servico, Tag


def gerar_relatorio(inicio, fim):
    filtros = (
        Atendimento.status == "CONCLUIDO",
        Atendimento.data_conclusao >= inicio,
        Atendimento.data_conclusao <= fim,
    )
    atendimentos, clientes = (
        db.session.query(
            func.count(Atendimento.id),
            func.count(func.distinct(Atendimento.cliente_id)),
        )
        .filter(*filtros)
        .one()
    )
    # O item guarda o valor base multiplicado pela quantidade na gravação.
    # Somá-lo preserva os preços praticados e mantém o bruto anterior ao desconto.
    subtotais = dict(
        db.session.query(
            AtendimentoServico.servico_id, func.sum(AtendimentoServico.valor)
        )
        .join(Atendimento, Atendimento.id == AtendimentoServico.atendimento_id)
        .filter(*filtros)
        .group_by(AtendimentoServico.servico_id)
        .all()
    )
    tags = Tag.query.order_by(Tag.nome).all()
    por_tag = {
        tag.id: {"id": tag.id, "nome": tag.nome, "valor_centavos": 0} for tag in tags
    }
    total = sem_tags = 0
    servicos = (
        Servico.query.filter(Servico.id.in_(subtotais)).all() if subtotais else []
    )
    for servico in servicos:
        centavos = int((Decimal(subtotais[servico.id]) * 100).quantize(Decimal("1")))
        total += centavos
        ids = sorted(tag.id for tag in servico.tags)
        if not ids:
            sem_tags += centavos
            continue
        # Ratear em centavos evita perdas de arredondamento. A sobra é atribuída
        # por ID para que o mesmo relatório sempre produza os mesmos valores.
        parcela, sobra = divmod(centavos, len(ids))
        for indice, tag_id in enumerate(ids):
            por_tag[tag_id]["valor_centavos"] += parcela + (indice < sobra)
    distribuicao = list(por_tag.values())
    if sem_tags:
        distribuicao.append(
            {"id": None, "nome": "Sem tags", "valor_centavos": sem_tags}
        )
    serie = (
        db.session.query(Atendimento.data_conclusao, func.sum(AtendimentoServico.valor))
        .join(AtendimentoServico, AtendimentoServico.atendimento_id == Atendimento.id)
        .filter(*filtros)
        .group_by(Atendimento.data_conclusao)
        .order_by(Atendimento.data_conclusao)
        .all()
    )
    return {
        "periodo": {"inicio": inicio.isoformat(), "fim": fim.isoformat()},
        "atendimentos": atendimentos,
        "clientes": clientes,
        "total_bruto_centavos": total,
        "tags": distribuicao,
        "serie_diaria": [
            {"data": dia.isoformat(), "valor_centavos": int(valor * 100)}
            for dia, valor in serie
        ],
    }

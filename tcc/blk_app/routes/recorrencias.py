"""Avisos e recriação explícita dos atendimentos com recorrência vencida."""

from flask import jsonify
from sqlalchemy.exc import IntegrityError

from . import web
from ..auth import login_required
from ..clock import estado_relogio, hoje
from ..extensions import db
from ..models import Atendimento
from ..recurrence import (
    RECORRENCIAS,
    copiar_atendimento,
    proxima_recorrencia,
    recorrencias_pendentes,
)


@web.get("/api/recorrencias")
@login_required
def api_recorrencias():
    return jsonify(
        relogio=estado_relogio(),
        historico_total=Atendimento.query.filter(
            Atendimento.arquivado_em.isnot(None)
        ).count(),
        recorrencias=[
            {
                "id": a.id,
                "nome": a.nome,
                "cliente": a.cliente.nome,
                "recorrencia": RECORRENCIAS[a.recorrencia],
                "data": data.isoformat(),
            }
            for a, data in recorrencias_pendentes()
        ],
    )


def resposta_copia(copia, criada=False):
    return jsonify(
        success=True,
        id=copia.id,
        mensagem=(
            "Atendimento recriado como pendente. Revise os dados e agende o serviço."
            if criada
            else "Este atendimento já foi recriado."
        ),
    ), (201 if criada else 200)


@web.post("/api/atendimentos/<int:atendimento_id>/recriar-recorrencia")
@login_required
def recriar_recorrencia(atendimento_id):
    from ..responses import erro

    try:
        original = (
            Atendimento.query.filter_by(id=atendimento_id).with_for_update().first()
        )
        if not original:
            return erro("Atendimento não encontrado.", 404)
        copia = (
            Atendimento.query.filter_by(origem_recorrencia_id=original.id)
            .with_for_update()
            .first()
        )
        if copia:
            return resposta_copia(copia)
        vencimento = proxima_recorrencia(original)
        if not vencimento or vencimento > hoje():
            return erro("Este atendimento não possui uma recorrência vencida.")
        copia = copiar_atendimento(original)
        db.session.add(copia)
        db.session.commit()
        return resposta_copia(copia, True)
    except IntegrityError:
        db.session.rollback()
        copia = Atendimento.query.filter_by(
            origem_recorrencia_id=atendimento_id
        ).first()
        if copia:
            return resposta_copia(copia)
        return erro("Não foi possível recriar o atendimento.", 500)
    except Exception:
        db.session.rollback()
        return erro("Não foi possível recriar o atendimento.", 500)

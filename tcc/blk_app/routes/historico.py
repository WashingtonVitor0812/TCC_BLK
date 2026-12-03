"""Consulta, exclusão e recriação dos atendimentos arquivados."""

from flask import jsonify, render_template
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from . import web
from .recorrencias import resposta_copia
from ..auth import login_required
from ..extensions import db
from ..models import Atendimento
from ..recurrence import copiar_atendimento
from ..responses import erro
from ..serializers import atendimento_json


@web.get("/historico")
@login_required
def historico():
    return render_template("atendimentos.html", historico=True)


@web.get("/api/historico")
@login_required
def api_historico():
    registros = (
        Atendimento.query.options(joinedload(Atendimento.recorrencia_gerada))
        .filter(Atendimento.arquivado_em.isnot(None))
        .order_by(Atendimento.data_encerramento.desc(), Atendimento.id.desc())
        .all()
    )
    return jsonify(
        [
            {
                **atendimento_json(a),
                "recriado_id": (
                    a.recorrencia_gerada.id if a.recorrencia_gerada else None
                ),
                "recriado_no_historico": bool(
                    a.recorrencia_gerada and a.recorrencia_gerada.arquivado_em
                ),
            }
            for a in registros
        ]
    )


@web.delete("/api/historico/<int:atendimento_id>")
@login_required
def excluir_historico(atendimento_id):
    atendimento = db.session.get(Atendimento, atendimento_id)
    if not atendimento or not atendimento.arquivado_em:
        return erro("Atendimento não encontrado no histórico.", 404)
    try:
        db.session.delete(atendimento)
        db.session.commit()
        return jsonify(success=True, mensagem="Atendimento excluído do histórico.")
    except Exception:
        db.session.rollback()
        return erro("Não foi possível excluir o atendimento do histórico.", 500)


@web.post("/api/historico/<int:atendimento_id>/recriar")
@login_required
def recriar_historico(atendimento_id):
    try:
        original = (
            Atendimento.query.filter_by(id=atendimento_id).with_for_update().first()
        )
        if not original or not original.arquivado_em:
            return erro("Atendimento não encontrado no histórico.", 404)
        copia = Atendimento.query.filter_by(origem_recorrencia_id=original.id).first()
        if copia:
            return resposta_copia(copia)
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

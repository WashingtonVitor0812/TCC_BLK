"""Rotas de lembretes com os endpoints originais."""

from flask import jsonify, request

from . import web
from ..auth import login_required
from ..extensions import db
from ..models import Lembrete
from ..responses import erro
from ..validators import dados_lembrete
from ..scheduling import (
    ConflitoAgenda,
    bloquear_gravacao_agenda,
    validar_disponibilidade,
)
from ..serializers import lembrete_json


def id_lembrete(dados):
    valor = dados.get("id") if isinstance(dados, dict) else None
    if type(valor) is not int and not (isinstance(valor, str) and valor.isdecimal()):
        raise ValueError("Informe um lembrete válido.")
    if int(valor) < 1:
        raise ValueError("Informe um lembrete válido.")
    return int(valor)


@web.get("/api/lembretes/atendimento/<int:id_atendimento>")
@login_required
def lembrete_por_atendimento(id_atendimento):
    lembrete = (
        Lembrete.query.filter_by(atendimento_id=id_atendimento)
        .order_by(Lembrete.id.desc())
        .first()
    )
    if not lembrete:
        return erro("Lembrete nao encontrado.", 404)
    return jsonify(success=True, lembrete=lembrete_json(lembrete))


@web.post("/pegar_dados")
@login_required
def criar_lembrete():
    try:
        atendimento, data_lembrete, descricao, dia_inteiro = dados_lembrete(
            request.get_json(silent=True)
        )
        bloquear_gravacao_agenda()
        validar_disponibilidade(data_lembrete, dia_inteiro)
        lembrete = Lembrete(
            atendimento=atendimento,
            data=data_lembrete,
            descricao=descricao,
            dia_inteiro=dia_inteiro,
        )
        db.session.add(lembrete)
        db.session.commit()
        return jsonify(
            success=True,
            id=lembrete.id,
            lembrete=lembrete_json(lembrete),
            mensagem="Lembrete cadastrado com sucesso!",
        )
    except ConflitoAgenda as exc:
        db.session.rollback()
        return erro(str(exc), 409)
    except (ValueError, LookupError) as exc:
        db.session.rollback()
        return erro(str(exc), 400)
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)


@web.put("/editar_lembrete")
@login_required
def editar_lembrete():
    try:
        dados = request.get_json(silent=True)
        record_id = id_lembrete(dados)
        bloquear_gravacao_agenda()
        lembrete = (
            Lembrete.query.filter_by(id=record_id)
            .with_for_update()
            .populate_existing()
            .first()
        )
        if not lembrete:
            db.session.rollback()
            return erro("Lembrete não encontrado.", 404)
        atendimento, data_lembrete, descricao, dia_inteiro = dados_lembrete(
            dados, lembrete
        )
        validar_disponibilidade(data_lembrete, dia_inteiro, lembrete)
        lembrete.atendimento = atendimento
        lembrete.data = data_lembrete
        lembrete.descricao = descricao
        lembrete.dia_inteiro = dia_inteiro
        db.session.commit()
        return jsonify(
            success=True,
            lembrete=lembrete_json(lembrete),
            mensagem="Lembrete atualizado com sucesso!",
        )
    except ConflitoAgenda as exc:
        db.session.rollback()
        return erro(str(exc), 409)
    except (ValueError, LookupError) as exc:
        db.session.rollback()
        return erro(str(exc), 400)
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)


@web.delete("/excluir_lembrete")
@login_required
def excluir_lembrete():
    try:
        record_id = id_lembrete(request.get_json(silent=True))
        bloquear_gravacao_agenda()
        lembrete = Lembrete.query.filter_by(id=record_id).with_for_update().first()
        if not lembrete:
            db.session.rollback()
            return erro("Lembrete não encontrado.", 404)
        db.session.delete(lembrete)
        db.session.commit()
        return jsonify(success=True, mensagem="Lembrete excluído com sucesso!")
    except ValueError as exc:
        db.session.rollback()
        return erro(str(exc), 400)
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)

"""Rotas de atendimentos com os endpoints originais."""

from decimal import Decimal

from flask import jsonify, request

from . import web
from ..auth import login_required
from ..constants import STATUS
from ..extensions import db
from ..models import Atendimento, AtendimentoServico
from ..responses import erro
from ..serializers import atendimento_json
from ..validators import parse_atendimento
from ..clock import hoje
from ..history import registrar_encerramento


@web.get("/api/atendimentos")
@login_required
def api_atendimentos():
    return jsonify(
        [
            atendimento_json(a)
            for a in Atendimento.query.filter(Atendimento.arquivado_em.is_(None))
            .order_by(Atendimento.data_atendimento.desc())
            .all()
        ]
    )


@web.route("/api/atendimentos", methods=["POST"])
@login_required
def criar_atendimento_api():
    try:
        (
            nome,
            cliente,
            status,
            data_atendimento,
            data_conclusao,
            descricao,
            desconto,
            itens,
            recorrencia,
            endereco,
            link_endereco,
        ) = parse_atendimento(request.get_json(silent=True))
        atendimento = Atendimento(
            cliente=cliente,
            nome=nome,
            descricao=descricao.strip() if isinstance(descricao, str) else None,
            desconto=desconto,
            status=status,
            data_atendimento=data_atendimento,
            data_conclusao=(
                (data_conclusao or hoje()) if status == "CONCLUIDO" else None
            ),
            recorrencia=recorrencia,
            endereco=endereco,
            link_endereco=link_endereco,
        )
        registrar_encerramento(atendimento)
        db.session.add(atendimento)
        db.session.flush()
        total = Decimal("0")
        for servico, quantidade in itens:
            valor = servico.valor_base * quantidade
            total += valor
            db.session.add(
                AtendimentoServico(
                    atendimento=atendimento,
                    servico=servico,
                    quantidade=quantidade,
                    valor=valor,
                )
            )
        if desconto > total:
            return erro("O desconto não pode ser maior que o subtotal.")
        atendimento.valor_total = total - desconto
        db.session.commit()
        return (
            jsonify(
                success=True,
                id=atendimento.id,
                desconto=float(desconto),
                valor_total=float(atendimento.valor_total),
                mensagem="Atendimento cadastrado com sucesso!",
            ),
            201,
        )
    except (ValueError, LookupError) as exc:
        return erro(str(exc), 400)
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)


@web.post("/api/atendimentos/<int:id_atendimento>/concluir")
@login_required
def concluir_atendimento(id_atendimento):
    atendimento = db.session.get(Atendimento, id_atendimento)
    if not atendimento:
        return erro("Atendimento não encontrado.", 404)
    try:
        status_anterior = atendimento.status
        if atendimento.status != "CONCLUIDO" or not atendimento.data_conclusao:
            atendimento.data_conclusao = hoje()
        atendimento.status = "CONCLUIDO"
        registrar_encerramento(atendimento, status_anterior)
        db.session.commit()
        return jsonify(
            success=True,
            atendimento=atendimento_json(atendimento),
            mensagem="Atendimento concluído com sucesso!",
        )
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)


@web.patch("/api/atendimentos/<int:id_atendimento>/status")
@login_required
def atualizar_status_atendimento(id_atendimento):
    atendimento = db.session.get(Atendimento, id_atendimento)
    if not atendimento:
        return erro("Atendimento nao encontrado.", 404)
    status = (
        str((request.get_json(silent=True) or {}).get("status", "")).strip().upper()
    )
    if status not in STATUS:
        return erro("Status invalido.")
    try:
        status_anterior = atendimento.status
        atendimento.data_conclusao = (
            (
                (
                    atendimento.data_conclusao
                    if atendimento.status == "CONCLUIDO"
                    else None
                )
                or hoje()
            )
            if status == "CONCLUIDO"
            else None
        )
        atendimento.status = status
        registrar_encerramento(atendimento, status_anterior)
        db.session.commit()
        return jsonify(
            success=True,
            atendimento=atendimento_json(atendimento),
            mensagem="Status atualizado com sucesso!",
        )
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)


@web.route("/api/atendimentos/<int:id_atendimento>", methods=["GET", "PUT", "DELETE"])
@login_required
def atendimento_por_id(id_atendimento):
    atendimento = db.session.get(Atendimento, id_atendimento)
    if not atendimento:
        return erro("Atendimento não encontrado.", 404)
    if request.method == "GET":
        return jsonify(success=True, atendimento=atendimento_json(atendimento, True))
    try:
        if request.method == "DELETE":
            db.session.delete(atendimento)
            db.session.commit()
            return jsonify(success=True, mensagem="Atendimento excluído com sucesso!")
        (
            nome,
            cliente,
            status,
            data_atendimento,
            data_conclusao,
            descricao,
            desconto,
            itens,
            recorrencia,
            endereco,
            link_endereco,
        ) = parse_atendimento(request.get_json(silent=True), atendimento)
        status_anterior = atendimento.status
        atendimento.nome, atendimento.cliente, atendimento.status = (
            nome,
            cliente,
            status,
        )
        atendimento.data_atendimento, atendimento.data_conclusao = (
            data_atendimento,
            data_conclusao,
        )
        atendimento.descricao = (
            descricao.strip() if isinstance(descricao, str) else None
        )
        atendimento.data_conclusao = (
            (data_conclusao or hoje()) if status == "CONCLUIDO" else None
        )
        registrar_encerramento(atendimento, status_anterior)
        atendimento.recorrencia = recorrencia
        atendimento.endereco = endereco
        atendimento.link_endereco = link_endereco
        atendimento.desconto = desconto
        atendimento.itens.clear()
        total = Decimal("0")
        for servico, quantidade in itens:
            valor = servico.valor_base * quantidade
            total += valor
            atendimento.itens.append(
                AtendimentoServico(servico=servico, quantidade=quantidade, valor=valor)
            )
        if desconto > total:
            return erro("O desconto não pode ser maior que o subtotal.")
        atendimento.valor_total = total - desconto
        db.session.commit()
        return jsonify(
            success=True,
            id=atendimento.id,
            desconto=float(desconto),
            valor_total=float(atendimento.valor_total),
            mensagem="Atendimento atualizado com sucesso!",
        )
    except (ValueError, LookupError) as exc:
        return erro(str(exc), 400)
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)

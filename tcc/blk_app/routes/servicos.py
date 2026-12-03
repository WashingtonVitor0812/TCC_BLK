"""Rotas de servicos com os endpoints originais."""

from decimal import Decimal, InvalidOperation

from flask import jsonify, request

from . import web
from ..auth import login_required
from ..constants import LIMITES
from ..extensions import db
from ..models import Atendimento, AtendimentoServico, Servico
from ..responses import erro, erro_vinculo_atendimento
from ..serializers import servico_json
from ..tagging import tags_do_servico
from ..validators import validar_tamanho


@web.get("/api/servicos")
@login_required
def api_servicos():
    return jsonify(
        [servico_json(s) for s in Servico.query.order_by(Servico.nome).all()]
    )


@web.route("/pegar_servico", methods=["POST", "PUT", "DELETE"])
@login_required
def pegar_servico():
    dados = request.get_json(silent=True) or {}
    try:
        if not isinstance(dados, dict):
            raise ValueError("Dados do serviço inválidos.")
        # Validar antes de adicionar/alterar modelos evita autoflush de dados incompletos.
        tags = (
            tags_do_servico(dados["tag_ids"])
            if "tag_ids" in dados and request.method != "DELETE"
            else None
        )
        if request.method == "POST":
            servico = Servico()
            db.session.add(servico)
            mensagem = "Serviço cadastrado com sucesso!"
        else:
            servico = db.session.get(Servico, dados.get("id"))
            if not servico:
                return erro("Serviço não encontrado.", 404)
            if request.method == "DELETE":
                atendimento_vinculado = (
                    Atendimento.query.join(AtendimentoServico)
                    .filter(AtendimentoServico.servico_id == servico.id)
                    .order_by(Atendimento.id)
                    .first()
                )
                if atendimento_vinculado:
                    return erro_vinculo_atendimento(atendimento_vinculado, "serviço")
                db.session.delete(servico)
                db.session.commit()
                return jsonify(success=True, mensagem="Serviço excluído com sucesso!")
            mensagem = "Serviço atualizado com sucesso!"
        servico.nome = str(dados.get("nome", "")).strip()
        servico.descricao = dados.get("descricao")
        try:
            servico.valor_base = Decimal(str(dados.get("valorBase")))
        except (InvalidOperation, ValueError):
            return erro("Valor base inválido.")
        if not servico.nome or servico.valor_base < 0:
            return erro("Nome ou valor base inválido.")
        validar_tamanho(servico.nome, LIMITES["servico_nome"], "Nome do servico")
        validar_tamanho(servico.descricao, LIMITES["texto"], "Descricao")
        if tags is not None:
            servico.tags = tags
        db.session.commit()
        return jsonify(success=True, mensagem=mensagem)
    except ValueError as exc:
        db.session.rollback()
        return erro(str(exc))
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)

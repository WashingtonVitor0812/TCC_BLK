"""Rotas de clientes com os endpoints originais."""

from ..clock import hoje

from flask import jsonify, request

from . import web
from ..auth import login_required
from ..constants import LIMITES
from ..extensions import db
from ..models import Atendimento, Cliente
from ..responses import erro, erro_vinculo_atendimento
from ..serializers import cliente_json
from ..validators import validar_tamanho


@web.get("/api/clientes")
@login_required
def api_clientes():
    return jsonify(
        [cliente_json(c) for c in Cliente.query.order_by(Cliente.nome).all()]
    )


@web.route("/pegar_cliente", methods=["POST", "PUT", "DELETE"])
@login_required
def pegar_cliente():
    dados = request.get_json(silent=True) or {}
    try:
        if request.method == "POST":
            cliente = Cliente(
                nome=str(dados.get("nome", "")).strip(),
                telefone=dados.get("telefone"),
                endereco=dados.get("endereco"),
                link_endereco=dados.get("linkEndereco"),
                data_cadastro=hoje(),
            )
            if not cliente.nome:
                return erro("Nome do cliente não informado.")
            db.session.add(cliente)
            mensagem = "Cliente cadastrado com sucesso!"
        else:
            cliente = db.session.get(Cliente, dados.get("id"))
            if not cliente:
                return erro("Cliente não encontrado.", 404)
            if request.method == "DELETE":
                atendimento_vinculado = (
                    Atendimento.query.filter_by(cliente_id=cliente.id)
                    .order_by(Atendimento.id)
                    .first()
                )
                if atendimento_vinculado:
                    return erro_vinculo_atendimento(atendimento_vinculado, "cliente")
                db.session.delete(cliente)
                mensagem = "Cliente excluído com sucesso!"
            else:
                cliente.nome = str(dados.get("nome", "")).strip()
                cliente.telefone = dados.get("telefone")
                cliente.endereco = dados.get("endereco")
                cliente.link_endereco = dados.get("linkEndereco")
                if not cliente.nome:
                    return erro("Nome do cliente não informado.")
                mensagem = "Cliente atualizado com sucesso!"
        validar_tamanho(cliente.nome, LIMITES["cliente_nome"], "Nome do cliente")
        validar_tamanho(cliente.telefone, LIMITES["cliente_telefone"], "Telefone")
        validar_tamanho(cliente.endereco, LIMITES["cliente_endereco"], "Endereco")
        validar_tamanho(
            cliente.link_endereco, LIMITES["cliente_link_endereco"], "Link do endereco"
        )
        db.session.commit()
        return jsonify(success=True, mensagem=mensagem)
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)

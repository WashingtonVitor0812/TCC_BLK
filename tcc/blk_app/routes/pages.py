"""Rotas de pages com os endpoints originais."""

from flask import render_template

from . import web
from ..auth import login_required
from ..models import Cliente, Lembrete, Servico
from ..serializers import cliente_json, servico_json


@web.get("/agenda")
@login_required
def agenda():
    dados = [
        {
            "id": l.id,
            "id_atendimento": l.atendimento_id,
            "data": str(l.data),
            "atendimento": (
                f"{l.atendimento.cliente.nome} — {', '.join(i.servico.nome for i in l.atendimento.itens)}"
                if l.atendimento
                else "Atendimento não encontrado"
            ),
            "descricao": l.descricao or "",
            "dia_inteiro": bool(l.dia_inteiro),
        }
        for l in Lembrete.query.order_by(Lembrete.data).all()
    ]
    return render_template("agenda.html", dados=dados)


@web.get("/clientes")
@login_required
def clientes():
    return render_template(
        "clientes.html", clientes=[cliente_json(c) for c in Cliente.query.all()]
    )


@web.get("/servico")
@login_required
def servicos():
    return render_template(
        "servicos.html", servicos=[servico_json(s) for s in Servico.query.all()]
    )


@web.get("/atendimentos")
@login_required
def atendimentos():
    return render_template("atendimentos.html")


@web.get("/criar_atendimentos")
@login_required
def criar_atendimento():
    return render_template(
        "criar_atendimentos.html",
        clientes=[cliente_json(c) for c in Cliente.query.all()],
        servicos=[servico_json(s) for s in Servico.query.all()],
    )

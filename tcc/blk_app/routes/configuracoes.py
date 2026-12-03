"""Rotas de configuracoes com os endpoints originais."""

from flask import jsonify, request, session

from . import web
from ..extensions import db
from ..models import ConfiguracaoSistema
from ..responses import erro


@web.route("/api/configuracoes/tema", methods=["GET", "PUT"])
def configuracao_tema():
    configuracao = db.session.get(ConfiguracaoSistema, "tema")
    if request.method == "GET":
        return jsonify(tema=configuracao.valor if configuracao else "claro")
    if not session.get("logado"):
        return erro("Sessao invalida.", 401)
    tema = str((request.get_json(silent=True) or {}).get("tema", "")).lower()
    if tema not in {"claro", "escuro"}:
        return erro("Tema invalido.")
    try:
        if configuracao:
            configuracao.valor = tema
        else:
            db.session.add(ConfiguracaoSistema(chave="tema", valor=tema))
        db.session.commit()
        return jsonify(success=True, tema=tema, mensagem="Tema atualizado.")
    except Exception as exc:
        db.session.rollback()
        return erro(str(exc), 500)

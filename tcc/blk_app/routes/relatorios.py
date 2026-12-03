"""Tela e consulta dos relatórios por período."""

from datetime import date
import re

from flask import current_app, jsonify, render_template, request

from . import web
from ..auth import login_required
from ..reporting import gerar_relatorio
from ..responses import erro


@web.get("/relatorios")
@login_required
def relatorios():
    return render_template("relatorios.html")


@web.get("/api/relatorios")
@login_required
def api_relatorios():
    try:
        datas = []
        for campo in ("inicio", "fim"):
            valor = request.args.get(campo, "")
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
                return erro("Informe as datas inicial e final no formato AAAA-MM-DD.")
            datas.append(date.fromisoformat(valor))
        inicio, fim = datas
        if inicio > fim:
            return erro("A data inicial não pode ser posterior à data final.")
    except ValueError:
        return erro("Informe um período com datas válidas.")
    try:
        return jsonify(success=True, **gerar_relatorio(inicio, fim))
    except Exception:
        current_app.logger.exception("Falha ao gerar relatório de atendimentos")
        return erro("Não foi possível gerar o relatório.", 500)

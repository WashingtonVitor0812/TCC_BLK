"""Relógio de negócio da aplicação; nunca altera o relógio do computador."""

from calendar import monthrange
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from flask import g, has_request_context

FUSO = ZoneInfo("America/Sao_Paulo")
CHAVE_DESLOCAMENTO = "debug_relogio_dias"


def adicionar_meses(dia, meses):
    indice = dia.year * 12 + dia.month - 1 + meses
    ano, mes = divmod(indice, 12)
    mes += 1
    return dia.replace(year=ano, month=mes, day=min(dia.day, monthrange(ano, mes)[1]))


def agora_real():
    return datetime.now(FUSO)


def deslocamento_dias():
    from .extensions import db
    from .models import ConfiguracaoSistema

    registro = db.session.get(ConfiguracaoSistema, CHAVE_DESLOCAMENTO)
    return int(registro.valor) if registro else 0


def agora():
    if has_request_context() and "blk_agora" in g:
        return g.blk_agora
    valor = agora_real() + timedelta(days=deslocamento_dias())
    if has_request_context():
        g.blk_agora = valor
    return valor


def hoje():
    return agora().date()


def estado_relogio():
    real = agora_real()
    dias = deslocamento_dias()
    return {
        "agora": (real + timedelta(days=dias)).isoformat(),
        "real": real.isoformat(),
        "hoje": (real + timedelta(days=dias)).date().isoformat(),
        "deslocamento_dias": dias,
        "simulado": dias != 0,
    }

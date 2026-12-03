"""Ferramentas autenticadas para simular a passagem de tempo da aplicação."""

from datetime import date, timedelta

from flask import g, jsonify, request

from . import web
from ..auth import login_required
from ..clock import CHAVE_DESLOCAMENTO, adicionar_meses, estado_relogio
from .. import clock
from ..extensions import db
from ..models import Atendimento, Cliente, ConfiguracaoSistema, Lembrete, Servico
from ..recurrence import recorrencias_pendentes
from ..responses import erro
from ..history import arquivar_encerrados


@web.get("/api/debug/estado")
@login_required
def debug_estado():
    return jsonify(
        relogio=estado_relogio(),
        diagnostico={
            "clientes": Cliente.query.count(),
            "servicos": Servico.query.count(),
            "atendimentos": Atendimento.query.count(),
            "historico": Atendimento.query.filter(
                Atendimento.arquivado_em.isnot(None)
            ).count(),
            "lembretes": Lembrete.query.count(),
            "recorrencias_vencidas": len(recorrencias_pendentes()),
        },
    )


@web.post("/api/debug/relogio")
@login_required
def debug_relogio():
    dados = request.get_json(silent=True)
    if not isinstance(dados, dict):
        return erro("Informe uma operação de relógio válida.")
    try:
        registro = (
            ConfiguracaoSistema.query.filter_by(chave=CHAVE_DESLOCAMENTO)
            .with_for_update()
            .first()
        )
        dias = int(registro.valor) if registro else 0
        real = clock.agora_real().date()
        atual = real + timedelta(days=dias)
        acao = dados.get("acao")
        if acao == "restaurar":
            alvo = real
        elif acao == "definir_data":
            alvo = date.fromisoformat(dados.get("data", ""))
        elif acao == "avancar":
            quantidade = dados.get("quantidade")
            unidade = dados.get("unidade", "dias")
            limite = 1200 if unidade == "meses" else 36500
            if (
                type(quantidade) is not int
                or not 1 <= quantidade <= limite
                or unidade not in {"dias", "meses"}
            ):
                raise ValueError(
                    "Informe uma quantidade positiva de dias ou meses dentro do limite permitido."
                )
            alvo = (
                adicionar_meses(atual, quantidade)
                if unidade == "meses"
                else atual + timedelta(days=quantidade)
            )
        elif acao == "proximo_mes":
            alvo = adicionar_meses(atual.replace(day=1), 1)
        else:
            raise ValueError("Operação de relógio inválida.")
        if not date(1900, 1, 1) <= alvo <= date(9990, 12, 31):
            raise ValueError("Escolha uma data entre 1900 e 9990.")
        novo_deslocamento = (alvo - real).days
        if registro:
            registro.valor = str(novo_deslocamento)
        else:
            db.session.add(
                ConfiguracaoSistema(
                    chave=CHAVE_DESLOCAMENTO, valor=str(novo_deslocamento)
                )
            )
        db.session.commit()
        g.pop("blk_agora", None)
        arquivados = arquivar_encerrados()
        return jsonify(
            success=True,
            relogio=estado_relogio(),
            mensagem=(
                f"Relógio atualizado. {arquivados} atendimento(s) transferido(s) para o histórico."
                if arquivados
                else "Relógio da aplicação atualizado."
            ),
        )
    except (ValueError, TypeError, OverflowError) as exc:
        db.session.rollback()
        return erro(
            str(exc) if isinstance(exc, ValueError) else "Data ou quantidade inválida."
        )
    except Exception:
        db.session.rollback()
        return erro("Não foi possível atualizar o relógio.", 500)

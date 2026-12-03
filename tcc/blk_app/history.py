"""Encerramento e transferência mensal dos atendimentos para o histórico."""

from .clock import hoje
from .extensions import db
from .models import Atendimento

STATUS_ENCERRADOS = ("CONCLUIDO", "CANCELADO")


def registrar_encerramento(atendimento, status_anterior=None):
    if atendimento.status == "CONCLUIDO":
        atendimento.data_encerramento = atendimento.data_conclusao or hoje()
    elif atendimento.status == "CANCELADO":
        if status_anterior != "CANCELADO" or not atendimento.data_encerramento:
            atendimento.data_encerramento = hoje()
    else:
        atendimento.data_encerramento = None
        atendimento.arquivado_em = None


def arquivar_encerrados():
    """Executa também a virada perdida quando o aplicativo estava fechado."""
    dia = hoje()
    candidatos = Atendimento.query.filter(
        Atendimento.arquivado_em.is_(None),
        Atendimento.status.in_(STATUS_ENCERRADOS),
        Atendimento.data_encerramento < dia.replace(day=1),
    )
    if not candidatos.with_entities(Atendimento.id).first():
        return 0
    quantidade = candidatos.update(
        {
            Atendimento.arquivado_em: dia,
            # Arquivar não é uma edição dos dados do atendimento.
            Atendimento.atualizado_em: Atendimento.atualizado_em,
        },
        synchronize_session="fetch",
    )
    db.session.commit()
    return quantidade

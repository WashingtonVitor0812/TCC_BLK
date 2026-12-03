"""Reserva exclusiva de datas para lembretes que ocupam o dia inteiro."""

from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .extensions import db
from .models import ConfiguracaoSistema, Lembrete

CHAVE_BLOQUEIO_AGENDA = "agenda_bloqueio_gravacao"


class ConflitoAgenda(ValueError):
    pass


def bloquear_gravacao_agenda():
    """Serializa gravações até commit/rollback, inclusive em datas ainda vazias.

    Trancar apenas lembretes existentes deixaria duas requisições reservarem
    simultaneamente uma data vazia. O upsert da mesma chave trava uma linha
    compartilhada no MySQL e a gravação no SQLite usado nos testes.
    """
    insert = mysql_insert if db.engine.dialect.name == "mysql" else sqlite_insert
    comando = insert(ConfiguracaoSistema).values(chave=CHAVE_BLOQUEIO_AGENDA, valor="1")
    if db.engine.dialect.name == "mysql":
        comando = comando.on_duplicate_key_update(valor="1")
    else:
        comando = comando.on_conflict_do_update(
            index_elements=["chave"], set_={"valor": "1"}
        )
    db.session.execute(comando)


def validar_disponibilidade(data, dia_inteiro, existente=None):
    consulta = Lembrete.query.filter(Lembrete.data == data)
    if existente is not None:
        consulta = consulta.filter(Lembrete.id != existente.id)
    # No MySQL, a leitura com bloqueio enxerga o último commit, mesmo se uma
    # consulta anterior desta requisição iniciou um snapshot de leitura.
    outros = consulta.with_for_update().all()
    dia = data.strftime("%d/%m/%Y")
    if any(item.dia_inteiro for item in outros):
        raise ConflitoAgenda(
            f"O dia {dia} já possui um lembrete que leva o dia inteiro. Escolha outra data."
        )
    if dia_inteiro and outros:
        raise ConflitoAgenda(
            f"O dia {dia} já possui outros lembretes. Um lembrete que leva o dia inteiro precisa de um dia livre."
        )

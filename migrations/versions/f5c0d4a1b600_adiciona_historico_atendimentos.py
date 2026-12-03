"""Registra o encerramento e o arquivamento mensal dos atendimentos.

Revision ID: f5c0d4a1b600
Revises: e4b9c3f0a500
"""

from alembic import op
import sqlalchemy as sa

revision = "f5c0d4a1b600"
down_revision = "e4b9c3f0a500"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("atendimento") as batch:
        batch.add_column(sa.Column("data_encerramento", sa.Date(), nullable=True))
        batch.add_column(sa.Column("arquivado_em", sa.Date(), nullable=True))
        batch.create_index("ix_atendimento_arquivado_em", ["arquivado_em"])
    atendimento = sa.table(
        "atendimento",
        sa.column("status", sa.String),
        sa.column("data_conclusao", sa.Date),
        sa.column("data_atendimento", sa.Date),
        sa.column("criado_em", sa.DateTime),
        sa.column("atualizado_em", sa.DateTime),
        sa.column("data_encerramento", sa.Date),
    )
    # Cancelamentos antigos não tinham uma data própria; usa a última edição
    # registrada, sem alterar os campos de auditoria ou os valores financeiros.
    data_legada = sa.func.date(
        sa.func.coalesce(
            atendimento.c.atualizado_em,
            atendimento.c.criado_em,
            atendimento.c.data_atendimento,
        )
    )
    op.execute(
        atendimento.update()
        .where(atendimento.c.status.in_(["CONCLUIDO", "CANCELADO"]))
        .values(
            atualizado_em=atendimento.c.atualizado_em,
            data_encerramento=sa.case(
                (
                    atendimento.c.status == "CONCLUIDO",
                    sa.func.coalesce(atendimento.c.data_conclusao, data_legada),
                ),
                else_=data_legada,
            ),
        )
    )


def downgrade():
    with op.batch_alter_table("atendimento") as batch:
        batch.drop_index("ix_atendimento_arquivado_em")
        batch.drop_column("arquivado_em")
        batch.drop_column("data_encerramento")

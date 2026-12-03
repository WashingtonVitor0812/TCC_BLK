"""Adiciona recorrência e origem única da recriação de um atendimento.

Revision ID: d3a8b2e9f400
Revises: c2f7a1d8e300
"""

from alembic import op
import sqlalchemy as sa

revision = "d3a8b2e9f400"
down_revision = "c2f7a1d8e300"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("atendimento") as batch:
        batch.add_column(sa.Column("recorrencia", sa.String(10), nullable=True))
        batch.add_column(
            sa.Column("origem_recorrencia_id", sa.Integer(), nullable=True)
        )
        batch.create_unique_constraint(
            "uq_atendimento_origem_recorrencia", ["origem_recorrencia_id"]
        )
        batch.create_foreign_key(
            "fk_atendimento_origem_recorrencia",
            "atendimento",
            ["origem_recorrencia_id"],
            ["ID_atendimento"],
            ondelete="SET NULL",
        )


def downgrade():
    with op.batch_alter_table("atendimento") as batch:
        batch.drop_constraint("fk_atendimento_origem_recorrencia", type_="foreignkey")
        batch.drop_constraint("uq_atendimento_origem_recorrencia", type_="unique")
        batch.drop_column("origem_recorrencia_id")
        batch.drop_column("recorrencia")

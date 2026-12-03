"""Permite reservar um dia inteiro na agenda de lembretes.

Revision ID: a6d1e5b2c700
Revises: f5c0d4a1b600
"""

from alembic import op
import sqlalchemy as sa

revision = "a6d1e5b2c700"
down_revision = "f5c0d4a1b600"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("lembrete") as batch:
        batch.add_column(
            sa.Column(
                "dia_inteiro", sa.Boolean(), nullable=False, server_default=sa.false()
            )
        )
        batch.create_index("ix_lembrete_data_lembrete", ["data_lembrete"])


def downgrade():
    with op.batch_alter_table("lembrete") as batch:
        batch.drop_index("ix_lembrete_data_lembrete")
        batch.drop_column("dia_inteiro")

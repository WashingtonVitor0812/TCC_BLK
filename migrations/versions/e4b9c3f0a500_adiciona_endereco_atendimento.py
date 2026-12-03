"""Guarda o endereço e a localização de cada atendimento.

Revision ID: e4b9c3f0a500
Revises: d3a8b2e9f400
"""

from alembic import op
import sqlalchemy as sa

revision = "e4b9c3f0a500"
down_revision = "d3a8b2e9f400"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("atendimento") as batch:
        batch.add_column(sa.Column("endereco", sa.String(255), nullable=True))
        batch.add_column(sa.Column("link_endereco", sa.String(255), nullable=True))
    atendimento = sa.table(
        "atendimento",
        sa.column("ID_cliente", sa.Integer),
        sa.column("endereco", sa.String),
        sa.column("link_endereco", sa.String),
    )
    cliente = sa.table(
        "cliente",
        sa.column("ID_cliente", sa.Integer),
        sa.column("endereco", sa.String),
        sa.column("link_endereco", sa.String),
    )
    op.execute(
        atendimento.update().values(
            endereco=sa.select(cliente.c.endereco)
            .where(cliente.c.ID_cliente == atendimento.c.ID_cliente)
            .scalar_subquery(),
            link_endereco=sa.select(cliente.c.link_endereco)
            .where(cliente.c.ID_cliente == atendimento.c.ID_cliente)
            .scalar_subquery(),
        )
    )


def downgrade():
    with op.batch_alter_table("atendimento") as batch:
        batch.drop_column("link_endereco")
        batch.drop_column("endereco")

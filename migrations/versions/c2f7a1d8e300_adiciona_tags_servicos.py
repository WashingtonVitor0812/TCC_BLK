"""Adiciona tags reutilizáveis e seus vínculos com serviços.

Revision ID: c2f7a1d8e300
Revises: b1e9c4d7f200
"""

from alembic import op
import sqlalchemy as sa

revision = "c2f7a1d8e300"
down_revision = "b1e9c4d7f200"
branch_labels = None
depends_on = None


def upgrade():
    tags = op.create_table(
        "tag",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(80), nullable=False),
        sa.Column("nome_normalizado", sa.String(80), nullable=False),
        sa.UniqueConstraint("nome_normalizado", name="uq_tag_nome_normalizado"),
    )
    op.create_table(
        "servico_tag",
        sa.Column(
            "servico_id",
            sa.Integer(),
            sa.ForeignKey("servico.ID_servico"),
            primary_key=True,
        ),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tag.id"), primary_key=True),
    )
    op.bulk_insert(
        tags,
        [
            {"nome": "Higienização", "nome_normalizado": "higienizacao"},
            {"nome": "Limpeza de vidro", "nome_normalizado": "limpeza de vidro"},
            {"nome": "Limpeza de piso", "nome_normalizado": "limpeza de piso"},
        ],
    )


def downgrade():
    op.drop_table("servico_tag")
    op.drop_table("tag")

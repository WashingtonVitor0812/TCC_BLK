"""migra credenciais de login para o banco

Revision ID: b1e9c4d7f200
Revises: 8c4d2e1a9b00
"""
import os

from alembic import op
import sqlalchemy as sa


revision = "b1e9c4d7f200"
down_revision = "8c4d2e1a9b00"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "usuario_acesso",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email_hash", sa.String(length=255), nullable=False),
        sa.Column("senha_hash", sa.String(length=255), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    email_hash = os.getenv("LOGIN_EMAIL_HASH")
    senha_hash = os.getenv("LOGIN_PASSWORD_HASH")
    if not email_hash or not senha_hash:
        raise RuntimeError("Defina os hashes de login atuais para concluir a migração de credenciais.")

    usuarios = sa.table(
        "usuario_acesso",
        sa.column("id", sa.Integer),
        sa.column("email_hash", sa.String),
        sa.column("senha_hash", sa.String),
        sa.column("ativo", sa.Boolean),
    )
    op.bulk_insert(usuarios, [{"id": 1, "email_hash": email_hash, "senha_hash": senha_hash, "ativo": True}])


def downgrade():
    op.drop_table("usuario_acesso")

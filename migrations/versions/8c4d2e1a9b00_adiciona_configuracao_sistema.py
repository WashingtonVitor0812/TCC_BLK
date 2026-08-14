"""adiciona configuracao do sistema

Revision ID: 8c4d2e1a9b00
Revises: 6f8d9b7c2a10
"""
from alembic import op
import sqlalchemy as sa

revision = "8c4d2e1a9b00"
down_revision = "6f8d9b7c2a10"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("configuracao_sistema", sa.Column("chave", sa.String(length=80), primary_key=True), sa.Column("valor", sa.String(length=255), nullable=False))

def downgrade():
    op.drop_table("configuracao_sistema")

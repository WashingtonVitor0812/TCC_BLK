"""Blueprint web compartilhado; os módulos registram as rotas por área."""

from flask import Blueprint

web = Blueprint("web", __name__)

# Importar após criar o blueprint evita dependências circulares no registro.
from . import (
    auth,
    configuracoes,
    pages,
    clientes,
    servicos,
    atendimentos,
    lembretes,
    tags,
    relatorios,
    recorrencias,
    debug,
    historico,
)  # noqa: E402, F401

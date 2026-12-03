"""Respostas de erro compartilhadas pela API."""

from flask import jsonify


def erro(message, status=400):
    """Padroniza respostas de erro sem expor detalhes internos em falhas 5xx."""
    if status >= 500:
        message = "Ocorreu um erro interno. Tente novamente mais tarde."
    return jsonify(success=False, erro=message), status


def erro_vinculo_atendimento(atendimento, tipo):
    return (
        jsonify(
            success=False,
            erro=f"Não é possível excluir este {tipo} porque ele está vinculado a um atendimento.",
            atendimento_id=atendimento.id,
            atendimento_nome=atendimento.nome or f"Atendimento #{atendimento.id}",
        ),
        409,
    )

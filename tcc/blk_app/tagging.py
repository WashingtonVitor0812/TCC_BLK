"""Validação de tags e seleção dos vínculos de um serviço."""

import unicodedata

from .models import Tag

TAGS_PADRAO = frozenset({"higienizacao", "limpeza de vidro", "limpeza de piso"})


def nome_tag(valor):
    if not isinstance(valor, str):
        raise ValueError("Informe o nome da tag.")
    nome = " ".join(unicodedata.normalize("NFKC", valor).split())
    if not nome:
        raise ValueError("Informe o nome da tag.")
    if len(nome) > 80:
        raise ValueError("O nome da tag deve ter no máximo 80 caracteres.")
    chave = "".join(
        letra
        for letra in unicodedata.normalize("NFKD", nome.casefold())
        if not unicodedata.combining(letra)
    )
    if len(chave) > 80:
        raise ValueError("O nome da tag deve ter no máximo 80 caracteres.")
    return nome, chave


def tags_do_servico(ids):
    if not isinstance(ids, list) or any(
        type(item) is not int or item < 1 for item in ids
    ):
        raise ValueError("Selecione tags válidas para o serviço.")
    ids = set(ids)
    tags = Tag.query.filter(Tag.id.in_(ids)).order_by(Tag.nome).all() if ids else []
    if len(tags) != len(ids):
        raise ValueError("Uma ou mais tags selecionadas não foram encontradas.")
    return tags

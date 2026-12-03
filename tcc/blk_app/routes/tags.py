"""Consulta e criação de tags reutilizáveis para serviços."""

from flask import jsonify, request
from sqlalchemy.exc import IntegrityError

from . import web
from ..auth import login_required
from ..extensions import db
from ..models import Tag, servico_tag
from ..responses import erro
from ..serializers import tag_json
from ..tagging import TAGS_PADRAO, nome_tag


@web.get("/api/tags")
@login_required
def api_tags():
    return jsonify([tag_json(tag) for tag in Tag.query.order_by(Tag.nome).all()])


@web.delete("/api/tags/<int:tag_id>")
@login_required
def excluir_tag(tag_id):
    tag = db.session.get(Tag, tag_id)
    if not tag:
        return erro("Tag não encontrada.", 404)
    if tag.nome_normalizado in TAGS_PADRAO:
        return erro("As tags iniciais do sistema não podem ser excluídas.", 403)
    try:
        # Remover os vínculos e a tag na mesma transação, preservando os serviços.
        db.session.execute(servico_tag.delete().where(servico_tag.c.tag_id == tag.id))
        db.session.delete(tag)
        db.session.commit()
        return jsonify(
            success=True, mensagem="Tag excluída e removida dos serviços vinculados."
        )
    except Exception:
        db.session.rollback()
        return erro("Não foi possível excluir a tag.", 500)


@web.post("/api/tags")
@login_required
def criar_tag():
    dados = request.get_json(silent=True)
    try:
        if not isinstance(dados, dict):
            raise ValueError("Informe o nome da tag.")
        nome, chave = nome_tag(dados.get("nome"))
        existente = Tag.query.filter_by(nome_normalizado=chave).first()
        if existente:
            return jsonify(
                success=True,
                tag=tag_json(existente),
                mensagem="Tag já disponível para seleção.",
            )
        tag = Tag(nome=nome, nome_normalizado=chave)
        db.session.add(tag)
        db.session.commit()
        return (
            jsonify(
                success=True, tag=tag_json(tag), mensagem="Tag criada com sucesso!"
            ),
            201,
        )
    except ValueError as exc:
        db.session.rollback()
        return erro(str(exc))
    except IntegrityError:
        # Outra requisição pode ter criado o mesmo nome durante o salvamento.
        db.session.rollback()
        existente = Tag.query.filter_by(nome_normalizado=chave).first()
        if existente:
            return jsonify(
                success=True,
                tag=tag_json(existente),
                mensagem="Tag já disponível para seleção.",
            )
        return erro("Não foi possível criar a tag. Tente novamente.", 500)
    except Exception:
        db.session.rollback()
        return erro("Não foi possível criar a tag.", 500)

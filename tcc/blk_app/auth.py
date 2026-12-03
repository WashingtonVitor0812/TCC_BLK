"""Autenticação e proteção das rotas por sessão."""

from functools import wraps

from flask import redirect, session, url_for
from werkzeug.security import check_password_hash

from .models import UsuarioAcesso


def login_required(view):
    """Impede o acesso às telas e APIs protegidas sem uma sessão autenticada."""

    @wraps(view)
    def wrapped(*args, **kwargs):
        return (
            view(*args, **kwargs)
            if session.get("logado")
            else redirect(url_for("web.login"))
        )

    return wrapped


def credenciais_login_validas(email, senha):
    """Compara as credenciais recebidas com os hashes armazenados no banco."""
    usuario = (
        UsuarioAcesso.query.filter_by(ativo=True).order_by(UsuarioAcesso.id).first()
    )
    if not usuario:
        return False
    try:
        return check_password_hash(
            usuario.email_hash, str(email or "").strip().lower()
        ) and check_password_hash(usuario.senha_hash, str(senha or ""))
    except (ValueError, TypeError):
        return False

"""Rotas de auth com os endpoints originais."""

from flask import flash, redirect, render_template, request, session, url_for

from . import web
from ..auth import credenciais_login_validas, login_required


@web.get("/")
def login():
    return render_template("login.html")


@web.post("/")
def verificar_login():
    if credenciais_login_validas(request.form.get("email"), request.form.get("senha")):
        session.clear()
        session["logado"] = True
        flash("Login realizado com sucesso!", "success")
        return redirect(url_for("web.agenda"))
    flash("E-mail ou senha inválidos.", "error")
    return redirect(url_for("web.login"))


@web.post("/logout")
@login_required
def logout():
    session.clear()
    flash("Sessao encerrada com sucesso.", "success")
    return redirect(url_for("web.login"))

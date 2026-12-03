"""Integração dos fluxos existentes, sem acessar o banco real do projeto."""

import re
import unittest
from pathlib import Path

from werkzeug.security import generate_password_hash

from tcc.blk_app.extensions import db
from tcc.blk_app.models import Atendimento, AtendimentoServico, Lembrete, UsuarioAcesso


from support import DatabaseTestCase


class ApplicationTest(DatabaseTestCase):
    def test_login_session_and_logout(self):
        self.assertEqual(self.client.get("/api/atendimentos").status_code, 302)
        db.session.add(
            UsuarioAcesso(
                email_hash=generate_password_hash("teste@example.com"),
                senha_hash=generate_password_hash("senha-de-teste"),
            )
        )
        db.session.commit()
        response = self.client.post(
            "/",
            data={
                "email": " TESTE@example.com ",
                "senha": "senha-de-teste",
            },
        )
        self.assertEqual(response.location, "/agenda")
        self.assertEqual(self.client.get("/api/atendimentos").status_code, 200)
        self.assertEqual(self.client.post("/logout").location, "/")
        self.assertEqual(self.client.get("/agenda").status_code, 302)

    def test_pages_assets_and_theme(self):
        self.authenticate()
        for url in (
            "/",
            "/agenda",
            "/clientes",
            "/servico",
            "/atendimentos",
            "/criar_atendimentos",
            "/relatorios",
        ):
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                for asset in re.findall(
                    r'(?:src|href)="(/static/[^"?]+)', response.get_data(as_text=True)
                ):
                    with self.client.get(asset) as resource:
                        self.assertEqual(resource.status_code, 200, asset)
        for css in Path(self.app.static_folder).rglob("*.css"):
            for relative in re.findall(
                r'url\([\'"]?([^\)\'"\s]+)', css.read_text(encoding="utf-8")
            ):
                self.assertTrue((css.parent / relative).is_file(), relative)
        self.assertEqual(
            self.client.get("/api/configuracoes/tema").json["tema"], "claro"
        )
        self.assertEqual(
            self.client.put(
                "/api/configuracoes/tema", json={"tema": "escuro"}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/api/configuracoes/tema").json["tema"], "escuro"
        )

    def test_customer_service_appointment_and_reminder_lifecycle(self):
        self.authenticate()
        self.assertEqual(
            self.client.post(
                "/pegar_cliente",
                json={
                    "nome": "Cliente de teste",
                    "endereco": "Rua de teste, 10",
                },
            ).status_code,
            200,
        )
        customer = self.client.get("/api/clientes").json[0]
        self.assertEqual(
            self.client.post(
                "/pegar_servico",
                json={
                    "nome": "Limpeza",
                    "valorBase": 100,
                    "descricao": "Descrição",
                },
            ).status_code,
            200,
        )
        service = self.client.get("/api/servicos").json[0]
        payload = {
            "nome": "Atendimento de teste",
            "id_cliente": customer["id"],
            "data_atendimento": "2026-11-21",
            "desconto": 10,
            "servicos": [{"servico_id": service["id"], "quantidade": 2}],
        }
        response = self.client.post("/api/atendimentos", json=payload)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json["valor_total"], 190)
        self.assertIn("_toast", response.json)
        appointment_id = response.json["id"]
        url = f"/api/atendimentos/{appointment_id}"
        self.assertEqual(
            self.client.get(url).json["atendimento"]["servicos"][0]["quantidade"], 2
        )
        reminder = self.client.post(
            "/pegar_dados",
            json={
                "id_atendimento": appointment_id,
                "data": "2099-01-02",
                "descricao": "Lembrete",
            },
        )
        self.assertEqual(reminder.status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/lembretes/atendimento/{appointment_id}").json[
                "lembrete"
            ]["id"],
            reminder.json["id"],
        )
        self.assertEqual(
            self.client.put(
                "/editar_lembrete",
                json={
                    "id": reminder.json["id"],
                    "id_atendimento": appointment_id,
                    "data": "2099-01-03",
                    "descricao": "Atualizado",
                },
            ).status_code,
            200,
        )
        for endpoint, record in (
            ("/pegar_cliente", customer),
            ("/pegar_servico", service),
        ):
            self.assertEqual(
                self.client.delete(endpoint, json={"id": record["id"]}).status_code, 409
            )
        payload["servicos"][0]["quantidade"] = 3
        self.assertEqual(self.client.put(url, json=payload).json["valor_total"], 290)
        self.assertEqual(
            self.client.patch(url + "/status", json={"status": "EM_ANDAMENTO"}).json[
                "atendimento"
            ]["status"],
            "EM_ANDAMENTO",
        )
        self.assertEqual(
            self.client.post(url + "/concluir").json["atendimento"]["status"],
            "CONCLUIDO",
        )
        self.assertEqual(self.client.delete(url).status_code, 200)
        for model in (Atendimento, AtendimentoServico, Lembrete):
            self.assertEqual(model.query.count(), 0)
        self.assertEqual(
            self.client.delete(
                "/pegar_cliente", json={"id": customer["id"]}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.delete(
                "/pegar_servico", json={"id": service["id"]}
            ).status_code,
            200,
        )

    def test_validation_responses(self):
        self.authenticate()
        response = self.client.post("/api/atendimentos", json={})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json["erro"], "Nome do atendimento não informado.")
        self.assertEqual(response.json["_toast"]["category"], "error")
        self.assertEqual(self.client.get("/api/atendimentos/999").status_code, 404)
        self.assertEqual(self.client.post("/pegar_dados", json={}).status_code, 400)


if __name__ == "__main__":
    unittest.main()

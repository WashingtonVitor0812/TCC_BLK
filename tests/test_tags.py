"""Tags reutilizáveis, vínculos e migração sem perda dos serviços existentes."""

import importlib.util
from pathlib import Path
from unittest.mock import patch

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from support import DatabaseTestCase
from tcc.blk_app.extensions import db
from tcc.blk_app.models import Servico, Tag, servico_tag


class TagTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.authenticate()

    def create_tag(self, nome):
        response = self.client.post("/api/tags", json={"nome": nome})
        self.assertEqual(response.status_code, 201)
        return response.json["tag"]

    def test_tag_names_are_validated_and_duplicates_are_reused(self):
        tag = self.create_tag("  Higienização  ")
        duplicate = self.client.post("/api/tags", json={"nome": "HIGIENIZACAO"})
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json["tag"], tag)
        for name in ("", "  ", None, 123, "A" * 81):
            with self.subTest(name=name):
                self.assertEqual(
                    self.client.post("/api/tags", json={"nome": name}).status_code, 400
                )
        self.assertEqual(self.client.get("/api/tags").json, [tag])

    def test_multiple_shared_tags_can_be_changed_or_removed(self):
        first = self.create_tag("Limpeza de vidro")
        second = self.create_tag("Pós-obra")
        payload = {
            "nome": "Serviço",
            "valorBase": 100,
            "tag_ids": [first["id"], second["id"], first["id"]],
        }
        for name in ("Serviço A", "Serviço B"):
            payload["nome"] = name
            self.assertEqual(
                self.client.post("/pegar_servico", json=payload).status_code, 200
            )
        services = self.client.get("/api/servicos").json
        self.assertEqual(len(services), 2)
        self.assertEqual(len(services[0]["tags"]), 2)
        self.assertEqual(
            db.session.execute(
                sa.select(sa.func.count()).select_from(servico_tag)
            ).scalar(),
            4,
        )
        payload.update(id=services[0]["id"], tag_ids=[second["id"]])
        self.assertEqual(
            self.client.put("/pegar_servico", json=payload).status_code, 200
        )
        del payload["tag_ids"]
        self.assertEqual(
            self.client.put("/pegar_servico", json=payload).status_code, 200
        )
        updated = next(
            s
            for s in self.client.get("/api/servicos").json
            if s["id"] == services[0]["id"]
        )
        self.assertEqual(updated["tags"], [second])
        payload["tag_ids"] = []
        self.assertEqual(
            self.client.put("/pegar_servico", json=payload).status_code, 200
        )
        updated = next(
            s
            for s in self.client.get("/api/servicos").json
            if s["id"] == services[0]["id"]
        )
        self.assertEqual(updated["tags"], [])
        self.assertEqual(
            self.client.delete(
                "/pegar_servico", json={"id": services[0]["id"]}
            ).status_code,
            200,
        )
        remaining = self.client.get("/api/servicos").json
        self.assertEqual(len(remaining[0]["tags"]), 2)
        self.assertEqual(Tag.query.count(), 2)

    def test_invalid_tag_ids_do_not_create_or_mutate_a_service(self):
        tag = self.create_tag("Personalizada")
        payload = {"nome": "Original", "valorBase": 10, "tag_ids": [tag["id"]]}
        self.client.post("/pegar_servico", json=payload)
        service = self.client.get("/api/servicos").json[0]
        for ids in ([999], [True], ["1"], None, "1", [-1], {}):
            with self.subTest(ids=ids):
                invalid = {**payload, "nome": "Alterado", "tag_ids": ids}
                self.assertEqual(
                    self.client.post("/pegar_servico", json=invalid).status_code, 400
                )
                self.assertEqual(
                    self.client.put(
                        "/pegar_servico", json={**invalid, "id": service["id"]}
                    ).status_code,
                    400,
                )
                self.assertEqual(self.client.get("/api/servicos").json, [service])

    def test_tag_endpoints_require_login(self):
        tag = self.create_tag("Não excluir sem login")
        with self.client.session_transaction() as session:
            session.clear()
        self.assertEqual(self.client.get("/api/tags").status_code, 302)
        self.assertEqual(
            self.client.post("/api/tags", json={"nome": "Teste"}).status_code, 302
        )
        self.assertEqual(self.client.delete(f"/api/tags/{tag['id']}").status_code, 302)
        self.assertEqual(Tag.query.count(), 1)

    def test_deleting_a_custom_tag_preserves_services_and_other_tags(self):
        custom = self.create_tag("Pós-obra")
        standard = self.create_tag("Limpeza de vidro")
        self.assertTrue(custom["personalizada"])
        self.assertFalse(standard["personalizada"])
        for name in ("Serviço A", "Serviço B"):
            self.client.post(
                "/pegar_servico",
                json={
                    "nome": name,
                    "valorBase": 150,
                    "tag_ids": [custom["id"], standard["id"]],
                },
            )
        response = self.client.delete(f"/api/tags/{custom['id']}")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json["success"])
        self.assertEqual(self.client.get("/api/tags").json, [standard])
        services = self.client.get("/api/servicos").json
        self.assertEqual(len(services), 2)
        for service in services:
            self.assertEqual(service["tags"], [standard])
            self.assertEqual(service["valorBase"], 150)
        self.assertEqual(
            self.client.delete(f"/api/tags/{custom['id']}").status_code, 404
        )
        recreated = self.create_tag("Pós-obra")
        self.assertTrue(recreated["personalizada"])

    def test_initial_tags_cannot_be_deleted_even_through_the_api(self):
        for name in ("Higienização", "Limpeza de vidro", "Limpeza de piso"):
            tag = self.create_tag(name)
            self.assertEqual(
                self.client.delete(f"/api/tags/{tag['id']}").status_code, 403
            )
        self.assertEqual(Tag.query.count(), 3)

    def test_unlinked_tag_can_be_deleted(self):
        tag = self.create_tag("Sem vínculos")
        self.assertEqual(self.client.delete(f"/api/tags/{tag['id']}").status_code, 200)
        self.assertEqual(self.client.get("/api/tags").json, [])

    def test_failed_deletion_rolls_back_the_tag_and_its_links(self):
        tag = self.create_tag("Preservar")
        self.client.post(
            "/pegar_servico",
            json={
                "nome": "Serviço",
                "valorBase": 10,
                "tag_ids": [tag["id"]],
            },
        )
        before = self.client.get("/api/servicos").json
        with patch.object(
            db.session, "commit", side_effect=RuntimeError("Falha simulada")
        ):
            self.assertEqual(
                self.client.delete(f"/api/tags/{tag['id']}").status_code, 500
            )
        self.assertEqual(self.client.get("/api/tags").json, [tag])
        self.assertEqual(self.client.get("/api/servicos").json, before)

    def test_migration_seeds_defaults_and_preserves_existing_services(self):
        db.drop_all()
        Servico.__table__.create(db.engine)
        migration_path = (
            Path(__file__).resolve().parents[1]
            / "migrations/versions/c2f7a1d8e300_adiciona_tags_servicos.py"
        )
        spec = importlib.util.spec_from_file_location("tag_migration", migration_path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with db.engine.begin() as connection:
            connection.execute(
                Servico.__table__.insert().values(
                    nome_servico="Existente", valor_base=10
                )
            )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.upgrade()
            names = set(connection.execute(sa.select(Tag.nome)).scalars())
            self.assertEqual(
                names, {"Higienização", "Limpeza de vidro", "Limpeza de piso"}
            )
            self.assertEqual(
                connection.execute(sa.select(Servico.nome)).scalar(), "Existente"
            )
            self.assertEqual(
                connection.execute(
                    sa.select(sa.func.count()).select_from(servico_tag)
                ).scalar(),
                0,
            )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.downgrade()
            self.assertNotIn("tag", sa.inspect(connection).get_table_names())
            self.assertEqual(
                connection.execute(sa.select(Servico.nome)).scalar(), "Existente"
            )

"""Endereço por atendimento: preenchimento, edição, histórico e recorrência."""

import importlib.util
from datetime import date
from pathlib import Path
from unittest.mock import patch

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from support import DatabaseTestCase
from tcc.blk_app.extensions import db
from tcc.blk_app.models import Atendimento, Cliente, Servico


class AppointmentAddressTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.authenticate()
        self.customer = Cliente(
            nome="Cliente A",
            data_cadastro=date(2026, 1, 1),
            endereco="Rua Original, 100",
            link_endereco="https://example.com/local-a",
        )
        self.other = Cliente(
            nome="Cliente B",
            data_cadastro=date(2026, 1, 1),
            endereco="Rua B, 200",
            link_endereco="https://example.com/local-b",
        )
        self.service = Servico(nome="Limpeza", valor_base=100)
        db.session.add_all([self.customer, self.other, self.service])
        db.session.commit()
        self.payload = {
            "nome": "Atendimento",
            "id_cliente": self.customer.id,
            "servicos": [{"servico_id": self.service.id, "quantidade": 1}],
        }

    def create(self, **fields):
        response = self.client.post(
            "/api/atendimentos", json={**self.payload, **fields}
        )
        self.assertEqual(response.status_code, 201)
        return response.json["id"]

    def get(self, record_id):
        return self.client.get(f"/api/atendimentos/{record_id}").json["atendimento"]

    def test_defaults_from_client_are_snapshots_not_live_references(self):
        record_id = self.create()
        self.customer.endereco = "Cadastro alterado"
        self.customer.link_endereco = "https://example.com/novo-cadastro"
        db.session.commit()
        for record in (
            self.get(record_id),
            self.client.get("/api/atendimentos").json[0],
        ):
            self.assertEqual(record["endereco"], "Rua Original, 100")
            self.assertEqual(record["link_endereco"], "https://example.com/local-a")
        self.assertEqual(
            self.client.put(
                f"/api/atendimentos/{record_id}", json=self.payload
            ).status_code,
            200,
        )
        self.assertEqual(self.get(record_id)["endereco"], "Rua Original, 100")

    def test_custom_address_edit_and_explicit_removal_do_not_modify_client(self):
        record_id = self.create(
            endereco="  Local específico do serviço  ",
            link_endereco="https://example.com/servico",
        )
        self.assertEqual(self.get(record_id)["endereco"], "Local específico do serviço")
        url = f"/api/atendimentos/{record_id}"
        response = self.client.put(
            url,
            json={
                **self.payload,
                "endereco": "Outro local",
                "link_endereco": "https://example.com/outro",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.get(record_id)["endereco"], "Outro local")
        self.assertEqual(self.customer.endereco, "Rua Original, 100")
        self.assertEqual(self.customer.link_endereco, "https://example.com/local-a")
        self.assertEqual(
            self.client.put(
                url, json={**self.payload, "endereco": "", "link_endereco": None}
            ).status_code,
            200,
        )
        self.assertIsNone(self.get(record_id)["endereco"])
        self.assertIsNone(self.get(record_id)["link_endereco"])
        self.client.put(url, json=self.payload)
        self.assertIsNone(self.get(record_id)["endereco"])

    def test_changing_client_inherits_new_address_unless_explicitly_overridden(self):
        record_id = self.create()
        url = f"/api/atendimentos/{record_id}"
        self.assertEqual(
            self.client.put(
                url, json={**self.payload, "id_cliente": self.other.id}
            ).status_code,
            200,
        )
        self.assertEqual(self.get(record_id)["endereco"], "Rua B, 200")
        self.assertEqual(
            self.get(record_id)["link_endereco"], "https://example.com/local-b"
        )
        self.client.put(
            url,
            json={**self.payload, "endereco": "Local manual", "link_endereco": None},
        )
        self.assertEqual(self.get(record_id)["endereco"], "Local manual")
        self.assertIsNone(self.get(record_id)["link_endereco"])

    def test_client_without_address_is_supported(self):
        self.customer.endereco = None
        self.customer.link_endereco = None
        db.session.commit()
        record_id = self.create()
        self.assertIsNone(self.get(record_id)["endereco"])
        self.assertIsNone(self.get(record_id)["link_endereco"])
        custom_id = self.create(endereco="Endereço informado manualmente")
        self.assertEqual(
            self.get(custom_id)["endereco"], "Endereço informado manualmente"
        )

    def test_invalid_address_and_unsafe_links_are_rejected_before_persistence(self):
        record_id = self.create()
        for fields in (
            {"endereco": "a" * 256},
            {"endereco": 123},
            {"endereco": {}},
            {"link_endereco": []},
            {"link_endereco": "https://example.com/" + "x" * 256},
            {"link_endereco": "javascript:alert(1)"},
            {"link_endereco": "data:text/html,x"},
            {"link_endereco": "file:///teste"},
            {"link_endereco": "https://["},
            {"link_endereco": "https://example.com/a b"},
        ):
            with self.subTest(fields=fields):
                self.assertEqual(
                    self.client.post(
                        "/api/atendimentos", json={**self.payload, **fields}
                    ).status_code,
                    400,
                )
                self.assertEqual(
                    self.client.put(
                        f"/api/atendimentos/{record_id}",
                        json={**self.payload, **fields},
                    ).status_code,
                    400,
                )
                self.assertEqual(Atendimento.query.count(), 1)
                self.assertEqual(self.get(record_id)["endereco"], "Rua Original, 100")

    def test_recurring_copy_keeps_the_original_service_location(self):
        record_id = self.create(
            recorrencia="30_DIAS",
            status="CONCLUIDO",
            data_conclusao="2026-01-01",
            data_atendimento="2026-01-01",
            endereco="Local do atendimento original",
            link_endereco="https://example.com/original",
        )
        self.customer.endereco = "Novo cadastro do cliente"
        db.session.commit()
        response = self.client.post(
            f"/api/atendimentos/{record_id}/recriar-recorrencia"
        )
        self.assertEqual(response.status_code, 201)
        copy = self.get(response.json["id"])
        self.assertEqual(copy["endereco"], "Local do atendimento original")
        self.assertEqual(copy["link_endereco"], "https://example.com/original")

    def test_migration_backfills_from_existing_clients_without_changing_old_columns(
        self,
    ):
        db.session.remove()
        db.drop_all()
        metadata = sa.MetaData()
        clients = sa.Table(
            "cliente",
            metadata,
            sa.Column("ID_cliente", sa.Integer, primary_key=True),
            sa.Column("endereco", sa.String(255)),
            sa.Column("link_endereco", sa.String(255)),
        )
        appointments = sa.Table(
            "atendimento",
            metadata,
            sa.Column("ID_atendimento", sa.Integer, primary_key=True),
            sa.Column("ID_cliente", sa.Integer),
            sa.Column("nome_atendimento", sa.String(150)),
        )
        metadata.create_all(db.engine)
        path = (
            Path(__file__).resolve().parents[1]
            / "migrations/versions/e4b9c3f0a500_adiciona_endereco_atendimento.py"
        )
        spec = importlib.util.spec_from_file_location("address_migration", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with db.engine.begin() as connection:
            connection.execute(
                clients.insert(),
                [
                    {
                        "ID_cliente": 1,
                        "endereco": "Local existente",
                        "link_endereco": "https://example.com/local",
                    },
                    {"ID_cliente": 2, "endereco": None, "link_endereco": None},
                ],
            )
            connection.execute(
                appointments.insert(),
                [
                    {
                        "ID_atendimento": 1,
                        "ID_cliente": 1,
                        "nome_atendimento": "Original",
                    },
                    {
                        "ID_atendimento": 2,
                        "ID_cliente": 2,
                        "nome_atendimento": "Sem endereço",
                    },
                ],
            )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.upgrade()
            rows = connection.execute(
                sa.text(
                    "SELECT nome_atendimento,endereco,link_endereco FROM atendimento ORDER BY ID_atendimento"
                )
            ).all()
            self.assertEqual(
                [tuple(row) for row in rows],
                [
                    ("Original", "Local existente", "https://example.com/local"),
                    ("Sem endereço", None, None),
                ],
            )
            connection.execute(
                clients.update()
                .where(clients.c.ID_cliente == 1)
                .values(endereco="Novo cadastro")
            )
            self.assertEqual(
                connection.execute(
                    sa.text("SELECT endereco FROM atendimento WHERE ID_atendimento=1")
                ).scalar(),
                "Local existente",
            )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.downgrade()
            self.assertEqual(
                connection.execute(
                    sa.select(sa.func.count()).select_from(appointments)
                ).scalar(),
                2,
            )

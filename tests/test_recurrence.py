"""Recorrência, recriação idempotente e relógio virtual integrado ao negócio."""

import importlib.util
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations

from support import DatabaseTestCase
from tcc.blk_app.clock import adicionar_meses
from tcc.blk_app.extensions import db
from tcc.blk_app.models import Atendimento, Cliente, Servico


class RecurrenceTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.authenticate()
        self.fixed = datetime(2026, 11, 21, 12, tzinfo=ZoneInfo("America/Sao_Paulo"))
        self.clock_patch = patch(
            "tcc.blk_app.clock.agora_real", return_value=self.fixed
        )
        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)
        client = Cliente(nome="Cliente recorrente", data_cadastro=self.fixed.date())
        service = Servico(nome="Limpeza", valor_base=100)
        db.session.add_all([client, service])
        db.session.commit()
        self.client_id, self.service_id = client.id, service.id
        self.payload = {
            "nome": "Recorrente",
            "id_cliente": client.id,
            "servicos": [{"servico_id": service.id, "quantidade": 2}],
            "desconto": 10,
        }

    def create(self, interval="30_DIAS"):
        response = self.client.post(
            "/api/atendimentos", json={**self.payload, "recorrencia": interval}
        )
        self.assertEqual(response.status_code, 201)
        return response.json["id"]

    def advance(self, count, unit="dias"):
        response = self.client.post(
            "/api/debug/relogio",
            json={"acao": "avancar", "quantidade": count, "unidade": unit},
        )
        self.assertEqual(response.status_code, 200)
        return response.json["relogio"]

    def pending(self):
        response = self.client.get("/api/recorrencias")
        self.assertEqual(response.status_code, 200)
        return response.json["recorrencias"]

    def test_day_intervals_only_notify_after_completion_and_at_the_due_date(self):
        for interval, days in (("30_DIAS", 30), ("60_DIAS", 60), ("90_DIAS", 90)):
            with self.subTest(interval=interval):
                self.client.post("/api/debug/relogio", json={"acao": "restaurar"})
                record_id = self.create(interval)
                self.assertNotIn(record_id, [row["id"] for row in self.pending()])
                self.client.post(f"/api/atendimentos/{record_id}/concluir")
                self.advance(days - 1)
                self.assertNotIn(record_id, [row["id"] for row in self.pending()])
                self.advance(1)
                self.assertIn(record_id, [row["id"] for row in self.pending()])

    def test_six_months_uses_calendar_months_and_leap_years(self):
        self.assertEqual(adicionar_meses(date(2026, 8, 31), 6), date(2027, 2, 28))
        self.assertEqual(adicionar_meses(date(2023, 8, 31), 6), date(2024, 2, 29))
        self.client.post(
            "/api/debug/relogio", json={"acao": "definir_data", "data": "2026-08-31"}
        )
        record_id = self.create("6_MESES")
        self.client.post(f"/api/atendimentos/{record_id}/concluir")
        self.client.post(
            "/api/debug/relogio", json={"acao": "definir_data", "data": "2027-02-27"}
        )
        self.assertEqual(self.pending(), [])
        self.advance(1)
        self.assertEqual(self.pending()[0]["data"], "2027-02-28")

    def test_recreation_preserves_original_values_and_is_idempotent(self):
        record_id = self.create()
        self.client.post(f"/api/atendimentos/{record_id}/concluir")
        self.assertEqual(
            self.client.post(
                f"/api/atendimentos/{record_id}/recriar-recorrencia"
            ).status_code,
            400,
        )
        self.advance(30)
        service = db.session.get(Servico, self.service_id)
        service.valor_base = 999
        db.session.commit()
        response = self.client.post(
            f"/api/atendimentos/{record_id}/recriar-recorrencia"
        )
        self.assertEqual(response.status_code, 201)
        copy_id = response.json["id"]
        copy = db.session.get(Atendimento, copy_id)
        self.assertEqual(copy.origem_recorrencia_id, record_id)
        self.assertEqual(copy.status, "PENDENTE")
        self.assertIsNone(copy.data_conclusao)
        self.assertEqual(copy.data_atendimento, date(2026, 12, 21))
        self.assertEqual(copy.cliente_id, self.client_id)
        self.assertEqual(
            (
                copy.itens[0].quantidade,
                copy.itens[0].valor,
                copy.desconto,
                copy.valor_total,
            ),
            (2, 200, 10, 190),
        )
        self.assertEqual(copy.recorrencia, "30_DIAS")
        self.assertEqual(copy.lembretes, [])
        again = self.client.post(f"/api/atendimentos/{record_id}/recriar-recorrencia")
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json["id"], copy_id)
        self.assertEqual(Atendimento.query.count(), 2)
        self.assertEqual(self.pending(), [])
        self.client.post(f"/api/atendimentos/{copy_id}/concluir")
        self.advance(30)
        self.assertEqual([row["id"] for row in self.pending()], [copy_id])

    def test_editing_or_completing_again_does_not_restart_the_due_date(self):
        record_id = self.create()
        url = f"/api/atendimentos/{record_id}"
        first = self.client.post(url + "/concluir").json["atendimento"]
        self.advance(30)
        self.client.post(url + "/concluir")
        self.client.patch(url + "/status", json={"status": "CONCLUIDO"})
        response = self.client.put(url, json={**self.payload, "status": "CONCLUIDO"})
        self.assertEqual(response.status_code, 200)
        updated = self.client.get(url).json["atendimento"]
        self.assertEqual(updated["data_conclusao"], first["data_conclusao"])
        self.assertEqual(updated["proxima_recorrencia"], "2026-12-21")
        self.assertEqual(updated["recorrencia"], "30_DIAS")

    def test_invalid_intervals_cancelled_and_disabled_recurrence(self):
        for interval in ("15_DIAS", 30, True, {}, []):
            self.assertEqual(
                self.client.post(
                    "/api/atendimentos", json={**self.payload, "recorrencia": interval}
                ).status_code,
                400,
            )
        record_id = self.create()
        self.client.post(f"/api/atendimentos/{record_id}/concluir")
        self.advance(30)
        self.client.patch(
            f"/api/atendimentos/{record_id}/status", json={"status": "CANCELADO"}
        )
        self.assertEqual(self.pending(), [])

    def test_deleting_the_original_does_not_delete_the_recreated_appointment(self):
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        record_id = self.create()
        self.client.post(f"/api/atendimentos/{record_id}/concluir")
        self.advance(30)
        response = self.client.post(
            f"/api/atendimentos/{record_id}/recriar-recorrencia"
        )
        copy_id = response.json["id"]
        self.assertEqual(
            self.client.delete(f"/api/atendimentos/{record_id}").status_code, 200
        )
        db.session.expire_all()
        copy = db.session.get(Atendimento, copy_id)
        self.assertIsNotNone(copy)
        self.assertIsNone(copy.origem_recorrencia_id)
        self.assertEqual(copy.status, "PENDENTE")
        record_id = self.create()
        self.client.post(f"/api/atendimentos/{record_id}/concluir")
        self.advance(30)
        self.client.put(
            f"/api/atendimentos/{record_id}",
            json={**self.payload, "status": "CONCLUIDO", "recorrencia": None},
        )
        self.assertEqual(self.pending(), [])

    def test_debug_clock_changes_business_dates_in_all_sessions_and_reset_keeps_records(
        self,
    ):
        self.advance(7)
        record_id = self.create()
        self.assertEqual(
            db.session.get(Atendimento, record_id).data_atendimento, date(2026, 11, 28)
        )
        second = self.app.test_client()
        with second.session_transaction() as session:
            session["logado"] = True
        self.assertEqual(
            second.get("/api/debug/estado").json["relogio"]["hoje"], "2026-11-28"
        )
        self.client.post(f"/api/atendimentos/{record_id}/concluir")
        self.assertEqual(
            db.session.get(Atendimento, record_id).data_conclusao, date(2026, 11, 28)
        )
        self.client.post(
            "/pegar_dados", json={"id_atendimento": record_id, "data": "2026-11-28"}
        )
        report = self.client.get(
            "/api/relatorios?inicio=2026-11-28&fim=2026-11-28"
        ).json
        self.assertEqual(report["atendimentos"], 1)
        self.assertEqual(report["total_bruto_centavos"], 20000)
        page = self.client.get("/agenda").get_data(as_text=True)
        self.assertIn('"hoje": "2026-11-28"', page)
        self.assertIn("js/shared/runtime.js", page)
        self.client.post("/api/debug/relogio", json={"acao": "restaurar"})
        self.assertEqual(
            self.client.get("/api/debug/estado").json["relogio"]["hoje"], "2026-11-21"
        )
        self.assertEqual(Atendimento.query.count(), 1)

    def test_debug_inputs_and_authenticated_access(self):
        for data in (
            {"acao": "avancar", "quantidade": True},
            {"acao": "avancar", "quantidade": -2},
            {"acao": "avancar", "quantidade": 999999},
            {"acao": "definir_data", "data": "2026-02-30"},
            {"acao": "definir_data", "data": "1000-01-01"},
            {"acao": "inexistente"},
        ):
            self.assertEqual(
                self.client.post("/api/debug/relogio", json=data).status_code, 400
            )
        self.client.post("/api/debug/relogio", json={"acao": "proximo_mes"})
        self.assertEqual(
            self.client.get("/api/debug/estado").json["relogio"]["hoje"], "2026-12-01"
        )
        with self.client.session_transaction() as session:
            session.clear()
        for url in ("/api/recorrencias", "/api/debug/estado"):
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(
            self.client.post(
                "/api/debug/relogio", json={"acao": "restaurar"}
            ).status_code,
            302,
        )
        self.assertEqual(
            self.client.post("/api/atendimentos/1/recriar-recorrencia").status_code, 302
        )

    def test_recurrence_migration_preserves_records_and_can_be_reversed(self):
        db.session.remove()
        db.drop_all()
        legacy = sa.Table(
            "atendimento",
            sa.MetaData(),
            sa.Column("ID_atendimento", sa.Integer, primary_key=True),
            sa.Column("nome_atendimento", sa.String(150)),
        )
        legacy.create(db.engine)
        path = (
            Path(__file__).resolve().parents[1]
            / "migrations/versions/d3a8b2e9f400_adiciona_recorrencia.py"
        )
        spec = importlib.util.spec_from_file_location("recurrence_migration", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with db.engine.begin() as connection:
            connection.execute(
                legacy.insert().values(ID_atendimento=1, nome_atendimento="Existente")
            )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.upgrade()
            row = connection.execute(
                sa.text(
                    "SELECT nome_atendimento, recorrencia, origem_recorrencia_id FROM atendimento"
                )
            ).one()
            self.assertEqual(tuple(row), ("Existente", None, None))
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.downgrade()
            self.assertEqual(
                connection.execute(sa.select(legacy.c.nome_atendimento)).scalar(),
                "Existente",
            )

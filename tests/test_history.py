"""Virada mensal, histórico, recriação e exclusão em banco isolado."""

import importlib.util
from datetime import date, datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from flask import g
from alembic.migration import MigrationContext
from alembic.operations import Operations

from support import DatabaseTestCase
from tcc.blk_app.extensions import db
from tcc.blk_app.models import (
    Atendimento,
    AtendimentoServico,
    Cliente,
    Lembrete,
    Servico,
)


class HistoryTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.authenticate()
        self.fixed = datetime(2026, 11, 30, 12, tzinfo=ZoneInfo("America/Sao_Paulo"))
        self.clock_patch = patch(
            "tcc.blk_app.clock.agora_real", return_value=self.fixed
        )
        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)
        self.customer = Cliente(
            nome="Cliente histórico",
            data_cadastro=date(2026, 1, 1),
            endereco="Local original",
            link_endereco="https://example.com/local",
        )
        self.service = Servico(nome="Limpeza", valor_base=100)
        db.session.add_all([self.customer, self.service])
        db.session.commit()
        self.payload = {
            "nome": "Atendimento histórico",
            "id_cliente": self.customer.id,
            "servicos": [{"servico_id": self.service.id, "quantidade": 2}],
            "desconto": 10,
        }

    def create(self, **fields):
        response = self.client.post(
            "/api/atendimentos", json={**self.payload, **fields}
        )
        self.assertEqual(response.status_code, 201, response.json)
        return response.json["id"]

    def set_date(self, value):
        response = self.client.post(
            "/api/debug/relogio", json={"acao": "definir_data", "data": value}
        )
        self.assertEqual(response.status_code, 200)

    def history(self):
        response = self.client.get("/api/historico")
        self.assertEqual(response.status_code, 200)
        return response.json

    def test_first_day_moves_only_previously_closed_records_and_keeps_reports(self):
        done = self.create(status="CONCLUIDO")
        canceled = self.create(status="CANCELADO", data_atendimento="2020-01-01")
        pending = self.create(data_atendimento="2020-01-01")
        scheduled = self.create(status="EM_ANDAMENTO", data_atendimento="2020-01-01")
        report_url = "/api/relatorios?inicio=2026-11-01&fim=2026-11-30"
        before = self.client.get(report_url).json
        self.assertEqual(self.history(), [])
        self.assertEqual(len(self.client.get("/api/atendimentos").json), 4)
        self.client.post("/api/debug/relogio", json={"acao": "proximo_mes"})
        records = self.history()
        self.assertEqual({r["id"] for r in records}, {done, canceled})
        self.assertEqual({r["status"] for r in records}, {"CONCLUIDO", "CANCELADO"})
        for record in records:
            self.assertEqual(record["data_encerramento"], "2026-11-30")
            self.assertEqual(record["arquivado_em"], "2026-12-01")
        self.assertEqual(
            {r["id"] for r in self.client.get("/api/atendimentos").json},
            {pending, scheduled},
        )
        self.assertEqual(self.client.get(report_url).json, before)
        self.assertEqual(before["total_bruto_centavos"], 20000)
        fresh = self.create(status="CONCLUIDO")
        self.assertNotIn(fresh, {r["id"] for r in self.history()})
        self.set_date("2027-01-01")
        self.assertIn(fresh, {r["id"] for r in self.history()})

    def test_catches_up_after_offline_months_without_changing_audit_or_unarchiving(
        self,
    ):
        record_id = self.create(status="CONCLUIDO")
        record = db.session.get(Atendimento, record_id)
        audit = record.atualizado_em
        with patch(
            "tcc.blk_app.clock.agora_real",
            return_value=self.fixed.replace(year=2027, month=2, day=5),
        ):
            g.pop("blk_agora", None)
            self.assertEqual(self.history()[0]["id"], record_id)
            self.assertEqual(record.arquivado_em, date(2027, 2, 5))
            self.assertEqual(record.atualizado_em, audit)
        self.assertEqual(self.history()[0]["id"], record_id)
        self.assertEqual(record.arquivado_em, date(2027, 2, 5))

    def test_cancellation_date_is_stable_and_reopening_waits_for_new_closure(self):
        record_id = self.create(status="CANCELADO")
        url = f"/api/atendimentos/{record_id}/status"
        self.set_date("2026-12-01")
        self.client.patch(url, json={"status": "CANCELADO"})
        record = db.session.get(Atendimento, record_id)
        self.assertEqual(record.data_encerramento, date(2026, 11, 30))
        self.client.patch(url, json={"status": "PENDENTE"})
        self.assertIsNone(record.data_encerramento)
        self.assertIsNone(record.arquivado_em)
        self.assertEqual(self.history(), [])
        self.client.patch(url, json={"status": "CANCELADO"})
        self.assertEqual(record.data_encerramento, date(2026, 12, 1))
        self.assertEqual(self.history(), [])
        self.set_date("2027-01-01")
        self.assertEqual(self.history()[0]["id"], record_id)

    def test_recreation_of_canceled_record_preserves_values_and_is_idempotent(self):
        record_id = self.create(status="CANCELADO", descricao="Descrição preservada")
        db.session.add(
            Lembrete(
                atendimento_id=record_id, data=date(2026, 11, 30), descricao="Antigo"
            )
        )
        db.session.commit()
        self.set_date("2026-12-01")
        self.service.valor_base = 999
        self.customer.endereco = "Cadastro alterado"
        db.session.commit()
        url = f"/api/historico/{record_id}/recriar"
        response = self.client.post(url)
        self.assertEqual(response.status_code, 201)
        copy_id = response.json["id"]
        copy = db.session.get(Atendimento, copy_id)
        self.assertEqual(
            (copy.status, copy.data_atendimento), ("PENDENTE", date(2026, 12, 1))
        )
        self.assertEqual(
            (copy.cliente_id, copy.descricao, copy.endereco, copy.link_endereco),
            (
                self.customer.id,
                "Descrição preservada",
                "Local original",
                "https://example.com/local",
            ),
        )
        self.assertEqual(
            (
                copy.itens[0].valor,
                copy.itens[0].quantidade,
                copy.desconto,
                copy.valor_total,
            ),
            (200, 2, 10, 190),
        )
        self.assertIsNone(copy.arquivado_em)
        self.assertIsNone(copy.data_encerramento)
        self.assertIsNone(copy.data_conclusao)
        self.assertEqual(copy.lembretes, [])
        again = self.client.post(url)
        self.assertEqual(again.status_code, 200)
        self.assertEqual(again.json["id"], copy_id)
        self.assertEqual(Atendimento.query.count(), 2)
        self.assertEqual(self.history()[0]["recriado_id"], copy_id)
        self.assertFalse(self.history()[0]["recriado_no_historico"])
        detail = self.client.get(f"/api/atendimentos/{record_id}").json["atendimento"]
        self.assertEqual(detail["servicos"][0]["valorUnitario"], 100)
        self.client.post(f"/api/atendimentos/{copy_id}/concluir")
        self.set_date("2027-01-01")
        original = next(r for r in self.history() if r["id"] == record_id)
        self.assertTrue(original["recriado_no_historico"])

    def test_recurring_notifications_survive_archive_and_share_the_same_copy(self):
        record_id = self.create(status="CONCLUIDO", recorrencia="30_DIAS")
        self.set_date("2026-12-29")
        self.assertEqual(self.client.get("/api/recorrencias").json["recorrencias"], [])
        self.set_date("2026-12-30")
        notice = self.client.get("/api/recorrencias").json
        self.assertEqual(notice["historico_total"], 1)
        self.assertEqual(notice["recorrencias"][0]["id"], record_id)
        self.assertEqual(self.history()[0]["recorrencia_rotulo"], "30 dias")
        response = self.client.post(f"/api/historico/{record_id}/recriar")
        copy_id = response.json["id"]
        again = self.client.post(f"/api/atendimentos/{record_id}/recriar-recorrencia")
        self.assertEqual(again.json["id"], copy_id)
        self.assertEqual(self.client.get("/api/recorrencias").json["recorrencias"], [])
        self.assertEqual(db.session.get(Atendimento, copy_id).recorrencia, "30_DIAS")

    def test_manual_recreation_before_due_date_consumes_that_occurrence(self):
        record_id = self.create(status="CONCLUIDO", recorrencia="90_DIAS")
        self.set_date("2026-12-01")
        response = self.client.post(f"/api/historico/{record_id}/recriar")
        self.assertEqual(response.status_code, 201)
        self.set_date("2027-03-01")
        self.assertEqual(self.client.get("/api/recorrencias").json["recorrencias"], [])

    def test_history_deletion_removes_only_original_and_its_dependents(self):
        db.session.execute(sa.text("PRAGMA foreign_keys=ON"))
        record_id = self.create(status="CONCLUIDO")
        db.session.add(Lembrete(atendimento_id=record_id, data=date(2026, 11, 30)))
        db.session.commit()
        self.set_date("2026-12-01")
        copy_id = self.client.post(f"/api/historico/{record_id}/recriar").json["id"]
        response = self.client.delete(f"/api/historico/{record_id}")
        self.assertEqual(response.status_code, 200)
        db.session.expire_all()
        self.assertEqual(self.history(), [])
        self.assertIsNone(db.session.get(Atendimento, record_id))
        self.assertIsNotNone(db.session.get(Atendimento, copy_id))
        self.assertIsNone(db.session.get(Atendimento, copy_id).origem_recorrencia_id)
        self.assertEqual(
            (
                Cliente.query.count(),
                Servico.query.count(),
                Lembrete.query.count(),
                AtendimentoServico.query.count(),
            ),
            (1, 1, 0, 1),
        )
        report = self.client.get(
            "/api/relatorios?inicio=2026-11-01&fim=2026-11-30"
        ).json
        self.assertEqual(report["total_bruto_centavos"], 0)

    def test_history_endpoints_reject_active_or_missing_records_and_require_login(self):
        record_id = self.create()
        for record in (record_id, 99999):
            self.assertEqual(
                self.client.post(f"/api/historico/{record}/recriar").status_code, 404
            )
            self.assertEqual(
                self.client.delete(f"/api/historico/{record}").status_code, 404
            )
        with self.client.session_transaction() as session:
            session.clear()
        for url in ("/historico", "/api/historico"):
            self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(
            self.client.post(f"/api/historico/{record_id}/recriar").status_code, 302
        )
        self.assertEqual(
            self.client.delete(f"/api/historico/{record_id}").status_code, 302
        )
        self.assertIsNotNone(db.session.get(Atendimento, record_id))

    def test_page_navigation_filters_and_confirmation_text(self):
        page = self.client.get("/historico").get_data(as_text=True)
        for expected in (
            'data-historico="true"',
            "Encerramento: mais recente",
            "Somente recorrentes",
            "RECRIAR ATENDIMENTO?",
            "Valores",
            "listStatus",
        ):
            self.assertIn(expected.lower(), page.lower())
        for url in ("/agenda", "/atendimentos", "/clientes", "/servico", "/relatorios"):
            self.assertIn(
                'href="/historico"', self.client.get(url).get_data(as_text=True)
            )

    def test_migration_backfills_closure_dates_and_preserves_records_on_downgrade(self):
        db.session.remove()
        db.drop_all()
        legacy = sa.Table(
            "atendimento",
            sa.MetaData(),
            sa.Column("ID_atendimento", sa.Integer, primary_key=True),
            sa.Column("status", sa.String(20)),
            sa.Column("data_conclusao", sa.Date),
            sa.Column("data_atendimento", sa.Date),
            sa.Column("criado_em", sa.DateTime),
            sa.Column("atualizado_em", sa.DateTime),
        )
        legacy.create(db.engine)
        path = (
            Path(__file__).resolve().parents[1]
            / "migrations/versions/f5c0d4a1b600_adiciona_historico_atendimentos.py"
        )
        spec = importlib.util.spec_from_file_location("history_migration", path)
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with db.engine.begin() as connection:
            for index, status in enumerate(
                ("CONCLUIDO", "CANCELADO", "PENDENTE", "EM_ANDAMENTO"), 1
            ):
                connection.execute(
                    legacy.insert().values(
                        ID_atendimento=index,
                        status=status,
                        data_conclusao=(
                            date(2026, 10, 25) if status == "CONCLUIDO" else None
                        ),
                        data_atendimento=date(2026, 9, 1),
                        criado_em=datetime(2026, 9, 1),
                        atualizado_em=datetime(2026, 11, 20, 12),
                    )
                )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.upgrade()
            rows = connection.execute(
                sa.text(
                    "SELECT data_encerramento,arquivado_em FROM atendimento ORDER BY ID_atendimento"
                )
            ).all()
            self.assertEqual(
                [tuple(row) for row in rows],
                [
                    ("2026-10-25", None),
                    ("2026-11-20", None),
                    (None, None),
                    (None, None),
                ],
            )
            with patch.object(
                migration, "op", Operations(MigrationContext.configure(connection))
            ):
                migration.downgrade()
            self.assertEqual(
                connection.execute(
                    sa.select(sa.func.count()).select_from(legacy)
                ).scalar(),
                4,
            )

"""Regras de período, clientes únicos, valores históricos e rateio de tags."""

from datetime import date
from decimal import Decimal

from support import DatabaseTestCase
from tcc.blk_app.extensions import db
from tcc.blk_app.models import Atendimento, AtendimentoServico, Cliente, Servico, Tag


class ReportTest(DatabaseTestCase):
    def setUp(self):
        super().setUp()
        self.authenticate()
        self.customer = Cliente(nome="Cliente A", data_cadastro=date(2026, 1, 1))
        self.other_customer = Cliente(nome="Cliente B", data_cadastro=date(2026, 1, 1))
        self.tags = [
            Tag(nome=nome, nome_normalizado=nome.lower())
            for nome in ("Vidro", "Piso", "Extra")
        ]
        self.service = Servico(
            nome="Serviço", valor_base=Decimal("999.00"), tags=self.tags[:2]
        )
        self.untagged = Servico(nome="Sem classificação", valor_base=Decimal("999.00"))
        db.session.add_all(
            [
                self.customer,
                self.other_customer,
                self.service,
                self.untagged,
                *self.tags,
            ]
        )
        db.session.commit()

    def appointment(
        self,
        customer=None,
        status="CONCLUIDO",
        completed=date(2026, 11, 10),
        value="100.00",
        service=None,
    ):
        record = Atendimento(
            cliente=customer or self.customer,
            nome="Atendimento",
            data_atendimento=date(2026, 1, 1),
            data_conclusao=completed,
            status=status,
            desconto=Decimal("10.00"),
            valor_total=Decimal(value) - 10,
        )
        record.itens.append(
            AtendimentoServico(
                servico=service or self.service, quantidade=2, valor=Decimal(value)
            )
        )
        db.session.add(record)
        db.session.commit()
        return record

    def report(self, inicio="2026-11-01", fim="2026-11-30"):
        response = self.client.get(
            "/api/relatorios", query_string={"inicio": inicio, "fim": fim}
        )
        self.assertEqual(response.status_code, 200)
        return response.json

    def test_only_completed_inclusive_dates_and_unique_customers(self):
        self.appointment(completed=date(2026, 11, 1))
        self.appointment(completed=date(2026, 11, 30))
        self.appointment(customer=self.other_customer)
        for status in ("PENDENTE", "EM_ANDAMENTO", "CANCELADO"):
            self.appointment(status=status)
        for completed in (None, date(2026, 10, 31), date(2026, 12, 1)):
            self.appointment(completed=completed)
        report = self.report()
        self.assertEqual(report["atendimentos"], 3)
        self.assertEqual(report["clientes"], 2)
        self.assertEqual(report["total_bruto_centavos"], 30000)
        self.assertEqual(self.report("2026-11-30", "2026-11-30")["atendimentos"], 1)

    def test_saved_service_amounts_before_discounts_and_untagged_group(self):
        self.appointment(value="100.01")
        self.appointment(value="25.00", service=self.untagged)
        # Alterar o preço de catálogo não deve mudar os valores já registrados.
        self.service.valor_base = Decimal("5000.00")
        db.session.commit()
        report = self.report()
        self.assertEqual(report["total_bruto_centavos"], 12501)
        by_name = {tag["nome"]: tag["valor_centavos"] for tag in report["tags"]}
        self.assertEqual(
            by_name, {"Vidro": 5001, "Piso": 5000, "Extra": 0, "Sem tags": 2500}
        )
        self.assertEqual(sum(by_name.values()), report["total_bruto_centavos"])

    def test_three_tags_split_cents_without_losing_or_duplicating_money(self):
        self.service.tags = self.tags
        db.session.commit()
        self.appointment(value="100.00")
        report = self.report()
        self.assertEqual(
            sorted(tag["valor_centavos"] for tag in report["tags"]), [3333, 3333, 3334]
        )
        self.assertEqual(sum(tag["valor_centavos"] for tag in report["tags"]), 10000)

    def test_zero_value_and_empty_period_are_not_replaced_with_current_price(self):
        self.appointment(value="0.00")
        report = self.report()
        self.assertEqual(report["atendimentos"], 1)
        self.assertEqual(report["total_bruto_centavos"], 0)
        empty = self.report("2027-01-01", "2027-01-31")
        self.assertEqual(
            (empty["atendimentos"], empty["clientes"], empty["total_bruto_centavos"]),
            (0, 0, 0),
        )
        self.assertEqual(len(empty["tags"]), 3)
        self.assertTrue(all(tag["valor_centavos"] == 0 for tag in empty["tags"]))

    def test_removing_custom_tag_reclassifies_the_service_without_losing_revenue(self):
        self.appointment()
        for tag in self.tags[:2]:
            self.assertEqual(self.client.delete(f"/api/tags/{tag.id}").status_code, 200)
        report = self.report()
        self.assertEqual(report["total_bruto_centavos"], 10000)
        self.assertEqual(
            next(tag for tag in report["tags"] if tag["id"] is None)["valor_centavos"],
            10000,
        )

    def test_invalid_dates_and_inverted_period(self):
        for query in (
            {},
            {"inicio": "2026-11-01"},
            {"inicio": "2026-02-30", "fim": "2026-11-01"},
            {"inicio": "20261101", "fim": "2026-11-30"},
            {"inicio": "2026-11-30", "fim": "2026-11-01"},
        ):
            with self.subTest(query=query):
                response = self.client.get("/api/relatorios", query_string=query)
                self.assertEqual(response.status_code, 400)
                self.assertFalse(response.json["success"])

    def test_daily_series_includes_all_items_and_only_completed_dates(self):
        record = self.appointment(completed=date(2026, 11, 2), value="100.01")
        record.itens.append(
            AtendimentoServico(
                servico=self.untagged, quantidade=1, valor=Decimal("20.00")
            )
        )
        db.session.commit()
        self.appointment(completed=date(2026, 11, 2), value="10.00")
        self.appointment(completed=date(2026, 11, 5), value="200.00")
        self.appointment(
            status="CANCELADO", completed=date(2026, 11, 5), value="900.00"
        )
        self.appointment(completed=date(2026, 10, 31), value="888.00")
        report = self.report()
        self.assertEqual(
            report["serie_diaria"],
            [
                {"data": "2026-11-02", "valor_centavos": 13001},
                {"data": "2026-11-05", "valor_centavos": 20000},
            ],
        )
        self.assertEqual(
            sum(point["valor_centavos"] for point in report["serie_diaria"]),
            report["total_bruto_centavos"],
        )
        self.assertEqual(
            sum(tag["valor_centavos"] for tag in report["tags"]),
            report["total_bruto_centavos"],
        )
        self.assertEqual(self.report("2027-01-01", "2027-01-31")["serie_diaria"], [])

    def test_page_and_api_require_login_and_navigation_has_link(self):
        for url in ("/agenda", "/clientes", "/servico", "/atendimentos"):
            self.assertIn(
                'href="/relatorios"', self.client.get(url).get_data(as_text=True)
            )
        self.assertEqual(self.client.get("/relatorios").status_code, 200)
        with self.client.session_transaction() as session:
            session.clear()
        self.assertEqual(self.client.get("/relatorios").status_code, 302)
        self.assertEqual(self.client.get("/api/relatorios").status_code, 302)

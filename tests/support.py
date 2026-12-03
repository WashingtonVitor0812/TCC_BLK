"""Base de testes isolada das configurações e dados reais."""

import os
import unittest
from unittest.mock import patch

from tcc.blk_app import create_app
from tcc.blk_app.extensions import db


class DatabaseTestCase(unittest.TestCase):
    def setUp(self):
        with patch.dict(
            os.environ,
            {
                "DATABASE_URL": "sqlite:///:memory:",
                "FLASK_SECRET_KEY": "test-only-secret",
            },
        ):
            self.app = create_app()
        self.app.config["TESTING"] = True
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def authenticate(self):
        with self.client.session_transaction() as session:
            session["logado"] = True

"""Extensões compartilhadas, inicializadas pela fábrica da aplicação."""

from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

db = SQLAlchemy()
migrate = Migrate()

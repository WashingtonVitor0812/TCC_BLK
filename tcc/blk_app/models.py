"""Modelos SQLAlchemy do domínio: clientes, serviços, atendimentos e lembretes."""

from datetime import datetime
from .extensions import db


class Cliente(db.Model):
    __tablename__ = "cliente"
    id = db.Column("ID_cliente", db.Integer, primary_key=True)
    nome = db.Column("nome_cliente", db.String(100), nullable=False)
    telefone = db.Column(db.String(20))
    data_cadastro = db.Column(db.Date, nullable=False)
    endereco = db.Column(db.String(255))
    link_endereco = db.Column("link_endereco", db.String(255))
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    atualizado_em = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    atendimentos = db.relationship("Atendimento", back_populates="cliente")


servico_tag = db.Table(
    "servico_tag",
    db.Column(
        "servico_id", db.Integer, db.ForeignKey("servico.ID_servico"), primary_key=True
    ),
    db.Column("tag_id", db.Integer, db.ForeignKey("tag.id"), primary_key=True),
)


class Tag(db.Model):
    __tablename__ = "tag"
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(80), nullable=False)
    nome_normalizado = db.Column(db.String(80), nullable=False, unique=True)


class Servico(db.Model):
    __tablename__ = "servico"
    id = db.Column("ID_servico", db.Integer, primary_key=True)
    nome = db.Column("nome_servico", db.String(100), nullable=False)
    valor_base = db.Column(db.Numeric(10, 2), nullable=False)
    descricao = db.Column(db.Text)
    tags = db.relationship(
        "Tag", secondary=servico_tag, lazy="selectin", order_by="Tag.nome"
    )
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    atualizado_em = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )


class Atendimento(db.Model):
    __tablename__ = "atendimento"
    id = db.Column("ID_atendimento", db.Integer, primary_key=True)
    cliente_id = db.Column(
        "ID_cliente", db.Integer, db.ForeignKey("cliente.ID_cliente"), nullable=False
    )
    nome = db.Column("nome_atendimento", db.String(150))
    descricao = db.Column(db.Text)
    endereco = db.Column(db.String(255))
    link_endereco = db.Column(db.String(255))
    desconto = db.Column(db.Numeric(10, 2), nullable=False, server_default=db.text("0"))
    valor_total = db.Column(db.Numeric(10, 2))
    status = db.Column(db.Enum("PENDENTE", "EM_ANDAMENTO", "CONCLUIDO", "CANCELADO"))
    data_conclusao = db.Column(db.Date)
    data_encerramento = db.Column(db.Date)
    arquivado_em = db.Column(db.Date, index=True)
    data_atendimento = db.Column(db.Date, nullable=False)
    recorrencia = db.Column(db.String(10))
    origem_recorrencia_id = db.Column(
        db.Integer,
        db.ForeignKey("atendimento.ID_atendimento", ondelete="SET NULL"),
        unique=True,
    )
    origem_recorrencia = db.relationship(
        "Atendimento", remote_side=[id], back_populates="recorrencia_gerada"
    )
    recorrencia_gerada = db.relationship(
        "Atendimento",
        uselist=False,
        back_populates="origem_recorrencia",
        passive_deletes=True,
    )
    criado_em = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    atualizado_em = db.Column(
        db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )
    cliente = db.relationship("Cliente", back_populates="atendimentos")
    itens = db.relationship(
        "AtendimentoServico", cascade="all, delete-orphan", back_populates="atendimento"
    )
    lembretes = db.relationship(
        "Lembrete", cascade="all, delete-orphan", back_populates="atendimento"
    )


class AtendimentoServico(db.Model):
    __tablename__ = "atendimento_servico"
    atendimento_id = db.Column(
        "ID_atendimento",
        db.Integer,
        db.ForeignKey("atendimento.ID_atendimento"),
        primary_key=True,
    )
    servico_id = db.Column(
        "ID_servico", db.Integer, db.ForeignKey("servico.ID_servico"), primary_key=True
    )
    quantidade = db.Column(db.Integer, nullable=False, server_default=db.text("1"))
    valor = db.Column(db.Numeric(10, 2), nullable=False, server_default=db.text("0"))
    atendimento = db.relationship("Atendimento", back_populates="itens")
    servico = db.relationship("Servico")


class Lembrete(db.Model):
    __tablename__ = "lembrete"
    id = db.Column("ID_lembrete", db.Integer, primary_key=True)
    atendimento_id = db.Column(
        "ID_atendimento", db.Integer, db.ForeignKey("atendimento.ID_atendimento")
    )
    data = db.Column("data_lembrete", db.Date, nullable=False, index=True)
    dia_inteiro = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )
    descricao = db.Column(db.Text)
    atendimento = db.relationship("Atendimento", back_populates="lembretes")


class ConfiguracaoSistema(db.Model):
    __tablename__ = "configuracao_sistema"
    chave = db.Column(db.String(80), primary_key=True)
    valor = db.Column(db.String(255), nullable=False)


class UsuarioAcesso(db.Model):
    __tablename__ = "usuario_acesso"
    id = db.Column(db.Integer, primary_key=True)
    email_hash = db.Column(db.String(255), nullable=False)
    senha_hash = db.Column(db.String(255), nullable=False)
    ativo = db.Column(db.Boolean, nullable=False, default=True)

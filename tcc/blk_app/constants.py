"""Valores e limites compartilhados pelas regras atuais do sistema."""

STATUS = {"PENDENTE", "EM_ANDAMENTO", "CONCLUIDO", "CANCELADO"}
LIMITES = {
    "cliente_nome": 100,
    "cliente_telefone": 20,
    "cliente_endereco": 255,
    "cliente_link_endereco": 255,
    "servico_nome": 100,
    "atendimento_nome": 150,
    "texto": 65535,
}

# TCC_BLK

Sistema de gestão da BLK Higienização, com clientes, serviços, atendimentos,
agenda de lembretes e geração de PDFs. A aplicação atual usa Flask,
Flask-SQLAlchemy e MySQL.

## Estrutura do projeto

```text
database/                  Scripts SQL de referência e backup
Iniciar BLK.bat            Inicialização com dois cliques no Windows
migrations/                Revisões do banco (Alembic/Flask-Migrate)
tests/                     Verificações de integração com banco em memória
tcc/
  run.py                   Ponto de entrada da aplicação atual
  launcher.py              Inicia o servidor e abre o navegador quando estiver pronto
  integrado.py             Implementação legada, mantida para consulta
  blk_app/
    app.py                 Fábrica Flask, configuração e mensagens globais
    extensions.py          Instâncias compartilhadas do banco e migrações
    models.py              Modelos e relacionamentos do banco
    auth.py                Verificação de credenciais e proteção de sessão
    constants.py           Status e limites de campos
    responses.py           Respostas de erro compartilhadas
    serializers.py         Conversão dos modelos para JSON
    tagging.py             Validação de nomes de tags e vínculos com serviços
    reporting.py           Indicadores e rateio do faturamento bruto por tag
    clock.py               Relógio de negócio e simulação de datas
    recurrence.py          Intervalos e vencimentos de atendimentos recorrentes
    history.py             Encerramento e transferência mensal para o histórico
    validators.py          Validação dos dados recebidos
    routes/
      __init__.py          Blueprint web e registro dos módulos
      auth.py              Login e logout
      configuracoes.py     Preferência de tema
      pages.py             Renderização das telas
      clientes.py          API de clientes
      servicos.py          API de serviços
      tags.py              Consulta e criação de tags de serviços
      relatorios.py        Tela e API de relatórios por período
      recorrencias.py      Avisos e recriação explícita dos atendimentos
      historico.py         Consulta, recriação e exclusão do histórico
      debug.py             Controle autenticado do relógio e diagnóstico
      atendimentos.py      API de atendimentos e mudanças de status
      lembretes.py          API de lembretes
  templates/
    partials/              Componentes HTML compartilhados
    *.html                 Telas da aplicação
  static/
    js/pages/              Interações específicas de cada tela
    js/shared/             Tema, avisos, carregamento e PDFs de listagens
    css/pages/             Estilos específicos de cada tela
    css/shared/            Estilos compartilhados
    css/fonts/             Fontes locais e licenças
```

Os módulos de rotas compartilham o blueprint `web`; as URLs e os nomes usados
por `url_for` permanecem os mesmos. As regras de persistência estão nas rotas,
com validações e serialização em módulos próprios. Os modelos continuam em
`tcc/blk_app/models.py`, usados também pelas migrações.

O PDF de orçamento está em `tcc/static/js/pages/criar_atendimentos.js`.
O gerador reutilizável de PDFs de listagens está em `tcc/static/js/shared/pdf.js`.

## Execução local

Com o ambiente já configurado e o MySQL em execução, dê dois cliques em
`Iniciar BLK.bat`, na raiz do projeto. Ele inicia o sistema e abre o navegador
padrão em `http://127.0.0.1:5000/` assim que a página estiver disponível.
Mantenha a janela aberta durante o uso; feche-a ou pressione Ctrl+C para encerrar.
Se a BLK já estiver rodando nessa porta, o arquivo apenas abre sua página.

Você também pode criar um atalho do arquivo `.bat` na Área de Trabalho.
Mantenha o arquivo original na pasta do projeto: ele encontra o ambiente e o
código usando essa localização, independentemente da pasta de onde foi aberto.
O inicializador utiliza o Python do projeto e não substitui a instalação das
dependências nem inicia o serviço do MySQL.

Na raiz do projeto, crie o ambiente virtual e instale as dependências:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Configure um arquivo `.env` na raiz com `DATABASE_URL` (URL SQLAlchemy para
MySQL, usando o driver `mysqlconnector`) e `FLASK_SECRET_KEY` (chave secreta
aleatória). O arquivo é carregado automaticamente e permanece fora do Git.
Use URL encoding para caracteres especiais da senha na URL do banco.

```powershell
.\.venv\Scripts\python.exe -m tcc.run
```

O login usa os hashes armazenados na tabela `usuario_acesso`. A migração de
credenciais exige `LOGIN_EMAIL_HASH` e `LOGIN_PASSWORD_HASH` no ambiente.
Para gerar cada hash:

```powershell
.\.venv\Scripts\python.exe -c "from werkzeug.security import generate_password_hash; print(generate_password_hash('valor'))"
```

## Migrações do banco

O esquema existente foi registrado por uma migração de linha de base, que não
cria as tabelas originais. Os arquivos em `database/` são referências históricas;
as alterações posteriores são versionadas em `migrations/`.

Para aplicar as revisões pendentes a um banco já preparado:

```powershell
.\.venv\Scripts\python.exe -m flask --app tcc.run db upgrade
```

Após alterar os modelos, gere uma nova revisão e confira o arquivo antes de
aplicá-lo, especialmente em um banco compartilhado ou de produção:

```powershell
.\.venv\Scripts\python.exe -m flask --app tcc.run db migrate -m "descricao da alteracao"
```

## Tags de serviços

A migração `c2f7a1d8e300` cria as tags Higienização, Limpeza de vidro e Limpeza
de piso, sem atribuí-las automaticamente aos serviços existentes. Aplique as
migrações antes de iniciar a versão atualizada da aplicação.

Na tela Serviços, abra Novo Serviço ou Editar, selecione as tags e salve o
serviço. É possível selecionar várias tags ou deixar o serviço sem tags.
O botão Criar tag disponibiliza uma tag personalizada para reutilização e já
a seleciona no formulário; o vínculo só é gravado ao salvar o serviço.
Desmarcar uma tag remove apenas o vínculo, sem excluir a tag dos outros serviços.
O botão de lixeira ao lado de uma tag personalizada permite excluí-la após
confirmar a ação. Essa exclusão é imediata, remove os vínculos de todos os
serviços e preserva os serviços e as demais tags. As três tags iniciais não
podem ser excluídas. Cancelar a confirmação não altera os dados.
Nomes equivalentes, desconsiderando maiúsculas, acentos e espaços excedentes,
reutilizam a mesma tag. Os nomes podem ter até 80 caracteres.

A API `GET /api/tags` lista as tags; `POST /api/tags` recebe `{"nome": "Pós-obra"}`.
As duas rotas exigem login. Os serviços retornam `tags` como uma lista de objetos
com `id`, `nome` e `personalizada`. A rota autenticada `DELETE /api/tags/<id>`
exclui apenas tags personalizadas e seus vínculos, na mesma transação.
O campo opcional `tag_ids` no cadastro/edição de serviços recebe
uma lista de IDs: `[]` remove todos os vínculos, e omitir o campo na edição
preserva os vínculos atuais.

## Relatórios

Acesse Relatórios no menu principal, selecione as datas inicial e final e clique
em Gerar relatório. A tela abre com o mês atual até hoje. O período inclui as
duas datas e considera somente atendimentos `CONCLUIDO`, pela `data_conclusao`.
Atendimentos sem data de conclusão ficam fora desse cálculo. Clientes são
contados uma única vez, mesmo quando possuem vários atendimentos no período.

Ative Comparar com outro período para escolher um segundo intervalo. Por padrão,
a tela sugere o período imediatamente anterior, com a mesma quantidade de dias.
O botão Usar período anterior recalcula essas datas a partir do período atual;
clique em Gerar relatório para aplicar os filtros. É possível desativar a
comparação para consultar apenas um período.

As opções de visualização são:

- Barras: valores por tag, lado a lado quando há comparação, na mesma escala.
- Setores: participação percentual das tags em cada período, com cores iguais
  para a mesma tag nos dois gráficos e valores disponíveis na tabela.
- Linhas: faturamento bruto acumulado, alinhado pelo dia desde o início de cada
  período. Períodos de tamanhos diferentes terminam em seus respectivos últimos
  dias; o período mais curto não é prolongado artificialmente. Em períodos longos,
  o gráfico limita a quantidade de pontos, preservando os valores acumulados e
  as datas finais. Os pontos exibidos também estão em uma tabela expansível.

A comparação exibe ainda a diferença de faturamento em reais e percentual.
Quando o período comparado tem total zero, o sistema informa que não há base
para uma variação percentual. Gráficos e tabelas são gerados localmente, sem
depender de uma biblioteca externa de gráficos.

O faturamento bruto soma `atendimento_servico.valor`, que registra o valor base
multiplicado pela quantidade ao salvar o atendimento. Não são abatidos descontos
nem são usados preços atuais do catálogo para recalcular atendimentos antigos.
O sistema não possui registro de pagamentos; o indicador segue os atendimentos
concluídos, conforme a regra do relatório.

No gráfico, o valor de um serviço com várias tags é dividido igualmente entre
elas, com eventuais centavos restantes distribuídos por ID. A soma das barras
coincide com o total bruto. Todas as tags cadastradas aparecem, mesmo com valor
zero, e serviços sem classificação entram em Sem tags. A classificação usa as
tags atuais: alterar ou excluir uma tag pode redistribuir os valores no gráfico,
sem alterar o total bruto.

A API autenticada `GET /api/relatorios?inicio=2026-11-01&fim=2026-11-30` retorna
contagens, período, total e valores por tag em centavos inteiros. Datas ausentes,
inválidas ou invertidas retornam uma mensagem de validação. Não há alteração de
esquema nem migração de banco para esta tela.
A resposta inclui `serie_diaria`, com a soma bruta dos serviços por data de
conclusão. Dias sem faturamento são preenchidos com zero na visualização.

## Endereço do atendimento

Ao selecionar um cliente na criação ou edição, os campos de endereço e link de
localização são preenchidos com seu cadastro. É possível ajustar esse local
apenas para o atendimento, ou restaurá-lo com Usar endereço do cliente. Os dois
campos são opcionais e aceitam até 255 caracteres; links devem começar com
`http://` ou `https://`. A visualização mostra o endereço e permite abrir a
localização em outra aba.

O local é salvo no próprio atendimento: alterações futuras no cadastro do
cliente não modificam os atendimentos anteriores. A edição recupera o local
salvo, e a recriação por recorrência preserva o local do atendimento original.
A migração `e4b9c3f0a500` preenche os atendimentos existentes com o endereço e
link atualmente cadastrados nos respectivos clientes.

Na API de criação e edição, os campos são `endereco` e `link_endereco`.
Omiti-los na criação usa o cadastro do cliente; omiti-los na edição preserva
o local salvo, exceto ao trocar de cliente, quando usa o novo cadastro.
Enviar uma string vazia ou `null` limpa o campo. As consultas retornam ambos.

## Recorrência de atendimentos

Na criação ou edição, escolha Sem recorrência, 30 dias, 60 dias, 90 dias ou
6 meses. O prazo começa na data de conclusão. Os intervalos em dias são exatos;
6 meses usa meses de calendário, ajustando ao último dia quando o mês não tem
o dia correspondente (31/08 + 6 meses = 28/02, ou 29/02 em ano bissexto).
Editar um atendimento concluído ou marcá-lo novamente como concluído preserva
a data original e não reinicia o prazo. Cancelados não geram avisos.

Ao vencer o prazo, um aviso aparece nas telas autenticadas. A verificação ocorre
ao abrir a página, retornar à aba e a cada 30 segundos enquanto ela estiver ativa.
Clique no aviso e em Recriar atendimento para confirmar. A cópia começa como
PENDENTE, com data atual, e mantém cliente, descrição, serviços, quantidades,
valores registrados, endereço, link de localização, desconto e recorrência.
Lembretes antigos não são copiados.
O link Revisar e agendar abre a edição da cópia. Um vínculo único impede duas
cópias da mesma ocorrência, inclusive em requisições simultâneas. Ao concluir
a cópia, começa seu próximo ciclo. Excluir a cópia permite recriar o original
novamente; excluir o original preserva a cópia.

As rotas autenticadas são `GET /api/recorrencias` e
`POST /api/atendimentos/<id>/recriar-recorrencia`. A migração `d3a8b2e9f400`
adiciona os campos opcionais e mantém os registros existentes sem recorrência.

## Histórico de atendimentos

Acesse Histórico no menu principal. Na virada do mês, atendimentos concluídos
e cancelados com encerramento anterior ao dia 1 saem da lista de Atendimentos
e passam ao histórico. Pendentes, agendados e encerrados no mês atual continuam
na lista principal. A verificação acontece nos acessos autenticados; se o
aplicativo estiver fechado no dia 1, a transferência ocorre no próximo acesso.
A tela aberta acompanha as mudanças pela verificação periódica de recorrências.

O histórico permite pesquisar por nome, cliente e serviço, filtrar status ou
somente recorrentes, ordenar pelo encerramento e exportar a lista em PDF.
Visualizar exibe os dados registrados, incluindo endereço e valores praticados.
Os recorrentes possuem uma marcação própria e a data do próximo vencimento;
os avisos continuam funcionando após o arquivamento. Cancelados não geram avisos.

Recriar atendimento pede confirmação e cria uma cópia pendente com a data atual,
mantendo cliente, descrição, endereço, serviços, quantidades, valores, desconto
e recorrência. O original permanece no histórico e os lembretes não são copiados.
A lista principal abre com a cópia em destaque. Cada registro pode gerar uma
cópia vinculada: novos cliques levam à mesma cópia, inclusive quando a recriação
foi feita pelo aviso de recorrência. O botão passa a Ver recriação. Excluir a
cópia permite recriar o original novamente. Recriar manualmente um recorrente
antes do vencimento também atende àquela ocorrência.

Arquivar não altera o faturamento nem remove dados dos relatórios. Excluir do
histórico pede confirmação e remove definitivamente o atendimento e seus vínculos
e lembretes; os valores desse atendimento deixam de compor os relatórios.
Clientes, serviços do catálogo e cópias já recriadas são preservados.

A migração `f5c0d4a1b600` adiciona `data_encerramento` e `arquivado_em`. Para os
registros antigos, usa a data de conclusão quando disponível; nos cancelados e
concluídos sem essa data, usa a última edição registrada (com fallback para a
criação/data do atendimento), pois não havia uma data de cancelamento própria.
Novos cancelamentos registram o dia do relógio da aplicação. Repetir o mesmo
status preserva a data; reabrir um atendimento pela API limpa seu encerramento
e arquivamento. Voltar o relógio de debug não desfaz uma transferência já feita.

As rotas autenticadas são `GET /historico`, `GET /api/historico`,
`POST /api/historico/<id>/recriar` e `DELETE /api/historico/<id>`.
`GET /api/atendimentos` passa a retornar somente os registros fora do histórico;
a consulta individual continua disponível para os dois grupos.

Para testar sem aguardar o mês seguinte: conclua ou cancele um atendimento,
abra Ctrl + Alt + F8 e use Próximo dia 1. O diagnóstico mostra quantos registros
estão no histórico. Restaurar o relógio não restaura os registros arquivados.

## Menu de debug e testes de tempo

Pressione **Ctrl + Alt + F8** em qualquer tela autenticada para abrir ou fechar
o menu. Ele fica oculto no uso normal. O atalho é uma conveniência de interface;
as APIs de debug exigem login, assim como as demais ferramentas do sistema.

O menu permite avançar 1, 7, 30, 60 ou 90 dias, avançar 6 meses de calendário,
ir ao próximo dia 1, definir uma data, restaurar o relógio real, recarregar a
página e consultar o diagnóstico de clientes, serviços, atendimentos, lembretes
e recorrências vencidas. As mudanças de tempo recarregam a tela para manter
calendário, filtros e avisos sincronizados.

A simulação altera somente o relógio de negócio da aplicação, no fuso
America/Sao_Paulo. Ela não modifica o Windows nem a data dos registros anteriores.
O deslocamento em dias fica persistido em `configuracao_sistema`, na chave
`debug_relogio_dias`, e afeta todas as sessões; o tempo continua correndo
normalmente a partir desse deslocamento. Um indicador permanece visível enquanto
a simulação estiver ativa. Outras abas avisam quando precisam ser recarregadas.

Novos atendimentos, conclusões, datas de cadastro, validações de lembretes,
calendário, PDFs e período inicial dos relatórios usam esse relógio. Os campos
de auditoria `criado_em` e `atualizado_em` continuam registrando o instante real
em UTC. Restaurar o relógio **não desfaz** os registros ou as edições feitos
durante a simulação. Para futuras regras temporais, use `clock.hoje()` ou
`clock.agora()`, e `BLKClock` no navegador, em vez de consultar diretamente o
relógio do computador.

Para testar: crie um atendimento recorrente de 30 dias, conclua-o, abra o debug,
avance 30 dias, feche o menu e confirme a recriação pelo aviso. Ao terminar,
restaure o relógio real. As rotas são `GET /api/debug/estado` e
`POST /api/debug/relogio` (ações `avancar`, `definir_data`, `proximo_mes`, `restaurar`).

## Verificações

Os testes usam SQLite em memória e não acessam o banco configurado no `.env`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --test tests/test_clock.cjs tests/test_report_data.cjs
```

## Código legado

`tcc/integrado.py` não faz parte da aplicação atual. Caso seja executado para
consulta, suas configurações devem ser fornecidas por `MYSQL_HOST`,
`MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` e `MYSQL_DATABASE` no ambiente.
Nenhuma credencial deve ser gravada no código.

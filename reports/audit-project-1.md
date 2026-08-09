```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.14.6
Framework:     Flask 3.1.1
Dependencies:  flask-cors 5.0.1
Domain:        E-commerce API (produtos, usuários, pedidos, itens de pedido)
Architecture:  Monolítica — 4 arquivos, sem separação real de camadas
Source files:  4 files analyzed (~784 linhas)
DB tables:     produtos, usuarios, pedidos, itens_pedido
Entry point:   app.py
Routes:        19 endpoints mapped
================================
```

```
================================
ARCHITECTURE AUDIT REPORT
================================
Project: code-smells-project
Stack:   Python 3.14.6 + Flask 3.1.1 + SQLite (sqlite3 stdlib)
Files:   4 analyzed | ~784 lines of code
Date:    2026-08-08
```

## Summary

**CRITICAL: 8 | HIGH: 7 | MEDIUM: 4 | LOW: 4 — Total: 23 findings**

## Arquitetura atual

| Arquivo | Linhas | Responsabilidades acumuladas |
|---|---|---|
| `app.py` | 89 | configuração, roteamento (2 convenções), **acesso a dados**, bootstrap |
| `controllers.py` | 293 | validação, orquestração, formatação, **acesso a dados**, notificações |
| `models.py` | 315 | acesso a dados, regra de negócio, formatação de resposta |
| `database.py` | 87 | conexão global, DDL, seed de dados |

Não existe camada de configuração, nem de views, nem de middlewares. `models.py`
é a única camada com nome correto — e ainda assim acumula regra de negócio e
formatação.

## Findings

### [CRITICAL] Configuração e segredos hardcoded
File: `app.py:7-8`
Rule: SEC-001
Description: `SECRET_KEY = "minha-chave-super-secreta-123"` e `DEBUG = True` são
literais no código. `database.py:5` fixa `db_path = "loja.db"` e `app.py:88`
fixa `host="0.0.0.0", port=5000, debug=True`. Nenhum valor vem do ambiente.
Impact: o segredo está versionado — qualquer pessoa com acesso ao repositório
assina sessões válidas, e removê-lo do código não o revoga (o histórico do Git
guarda). `debug=True` com `host="0.0.0.0"` expõe o console interativo do
Werkzeug na rede, que executa Python arbitrário. O mesmo artefato não pode ser
promovido entre ambientes.
Recommendation: extrair para `src/config/settings.py` lendo variáveis de
ambiente, com `.env.example` versionado e `.env` no `.gitignore` (playbook P1).
Rotacionar a `SECRET_KEY` — ela deve ser considerada comprometida.
Occurrences: `app.py:7`, `app.py:8`, `app.py:88`, `database.py:5`,
`controllers.py:287-289`

### [CRITICAL] SQL Injection por concatenação de string
File: `models.py:28`
Rule: SEC-002
Description: `get_produto_por_id()` monta a query com
`"SELECT * FROM produtos WHERE id = " + str(id)`. O padrão se repete em todas as
funções de escrita e na busca — em `models.py:291`, `termo` vem direto de
`request.args.get("q")` para dentro de um `LIKE '%...%'`, e em `models.py:110`
`email` e `senha` entram crus na cláusula `WHERE` do login.
Impact: `GET /produtos/busca?q=%' OR '1'='1` devolve a tabela inteira;
`POST /login` com `{"email": "a' OR '1'='1' --", "senha": "x"}` autentica como o
primeiro usuário da tabela sem saber a senha; `'; DROP TABLE produtos; --` apaga
os dados. Não existe nenhuma camada que impeça isso.
Recommendation: substituir toda concatenação por query parametrizada com `?`
(playbook P2). Nenhum valor de entrada pode entrar na string SQL.
Occurrences: `models.py:28, 47-50, 57-61, 68, 92, 109-111, 126-129, 140,
148-151, 155, 157-161, 163-166, 174, 188, 192, 206, 220, 224, 280, 289-297`

### [CRITICAL] Senhas armazenadas em texto puro
File: `models.py:126-129`
Rule: SEC-003
Description: `criar_usuario()` grava a senha recebida diretamente na coluna
`usuarios.senha`. `login_usuario()` (`models.py:109-111`) autentica comparando a
senha em texto dentro do `WHERE`. O seed em `database.py:75-79` planta
`admin123`, `123456` e `senha123` também em texto puro.
Impact: qualquer leitura do banco (dump, backup, SQL Injection acima, ou o
próprio `GET /usuarios`) entrega todas as contas. Como usuários reciclam senhas,
o dano vaza para outros sistemas.
Recommendation: `werkzeug.security.generate_password_hash` na escrita e
`check_password_hash` na verificação, com detecção de formato legado para
migração no primeiro login (playbook P3).
Occurrences: `models.py:126-129`, `models.py:109-111`, `database.py:75-83`

### [CRITICAL] Senha e segredo vazando na resposta HTTP
File: `controllers.py:287-289`
Rule: SEC-004
Description: `GET /health` devolve `"secret_key": "minha-chave-super-secreta-123"`,
`"db_path"` e `"debug"` no corpo da resposta. Em `models.py:84` e `models.py:99`,
a serialização de usuário inclui o campo `senha`, que sai por `GET /usuarios` e
`GET /usuarios/<id>`.
Impact: vaza credencial sem precisar de invasão nenhuma — basta chamar dois
endpoints públicos. O `/health` costuma ser o endpoint mais exposto de todos,
porque load balancers e monitores o consultam de fora.
Recommendation: serialização por allowlist, sem campos de credencial (playbook
P4). `/health` responde apenas `status`, `database` e contagens.
Occurrences: `controllers.py:287-289`, `models.py:84`, `models.py:99`

### [CRITICAL] Endpoint de execução de SQL arbitrário sem autenticação
File: `app.py:59-78`
Rule: SEC-005
Description: `POST /admin/query` recebe uma string SQL no corpo da requisição e a
executa direto no banco (`cursor.execute(query)`), devolvendo o resultado. Não há
autenticação, autorização nem restrição de ambiente.
Impact: é execução remota sobre os dados, aberta a qualquer requisição anônima.
Um `POST` com `{"sql": "DROP TABLE usuarios"}` destrói a base; um `SELECT` lê
qualquer coisa, inclusive as senhas em texto puro do finding acima.
Recommendation: remover a rota (playbook P5). Administração de banco se faz com
um cliente SQL e credenciais próprias, não por endpoint HTTP público.

### [CRITICAL] Endpoint destrutivo sem autenticação
File: `app.py:47-57`
Rule: SEC-005
Description: `POST /admin/reset-db` apaga todas as linhas das 4 tabelas. Sem
autenticação e sem verificação de ambiente.
Impact: perda total de dados por uma requisição anônima.
Recommendation: manter apenas para desenvolvimento, atrás de token de
administração **e** de verificação explícita de `APP_ENV != production`
(playbook P5).

### [CRITICAL] Rotas fora da arquitetura de roteamento
File: `app.py:32-78`
Rule: ARC-002
Description: o projeto usa duas convenções ao mesmo tempo. 16 rotas são
registradas via `app.add_url_rule(...)` apontando para `controllers` (linhas
11-30), mas `/`, `/admin/reset-db` e `/admin/query` são declaradas com
`@app.route` e implementadas como funções soltas dentro de `app.py` — sem passar
por controller nenhum.
Impact: duas convenções competindo. Quem lê o bloco de `add_url_rule` conclui
que conhece o mapa de rotas e não encontra as três soltas — que são justamente
as duas mais perigosas do sistema (os dois findings de SEC-005 acima estão
exatamente aí). A arquitetura esconde o risco em vez de expô-lo.
Recommendation: um único caminho de registro, via blueprints por domínio
(playbook P7).

### [CRITICAL] Camada de roteamento acessando o banco diretamente
File: `app.py:49-55`
Rule: ARC-003
Description: `reset_database()` e `executar_query()` obtêm a conexão com
`get_db()` e executam SQL dentro do próprio arquivo de rotas.
`controllers.py:266-274` faz o mesmo em `health_check()`: 4 `cursor.execute`
dentro do controller.
Impact: a query fica presa ao ciclo da requisição — não dá para reusar nem
testar sem subir um servidor HTTP. E cada camada que aprende a falar com o banco
passa a inventar a sua própria versão das mesmas consultas.
Recommendation: mover todo acesso a dados para models injetados (playbook P8).
Occurrences: `app.py:49-55`, `app.py:66-76`, `controllers.py:266-274`

### [HIGH] Conexão global de banco compartilhada entre requisições
File: `database.py:4-10`
Rule: ARC-005
Description: `db_connection = None` em escopo de módulo, preenchido na primeira
chamada de `get_db()` e reusado para sempre. A conexão é aberta com
`check_same_thread=False` para silenciar a proteção do SQLite.
Impact: `check_same_thread=False` não resolve o problema, apenas cala o aviso —
o servidor Flask atende requisições em threads e todas compartilham a mesma
conexão e a mesma transação implícita. Duas escritas concorrentes podem se
misturar no mesmo commit. Nenhum teste consegue isolar o estado.
Recommendation: encapsular em uma classe `Database` que entrega conexões por
escopo com context manager (playbook P10).

### [HIGH] Conexão nunca fechada
File: `database.py:10`
Rule: ARC-010
Description: a conexão é criada uma vez e nunca recebe `close()`. Não há `with`,
`try/finally` nem hook de teardown do Flask. Cursores também são criados a cada
função sem fechamento.
Impact: o arquivo SQLite fica travado durante toda a vida do processo e
transações pendentes ficam abertas indefinidamente — em `models.py:148-168`, uma
falha no meio do laço deixa escritas não commitadas presas na conexão global,
visíveis para a próxima requisição que a reutilizar.
Recommendation: context manager que fecha no `finally`, cobrindo também o
caminho de exceção (playbook P15).

### [HIGH] Ausência de injeção de dependência
File: `models.py:1`
Rule: ARC-006
Description: todas as 15 funções de `models.py` chamam `get_db()` internamente;
`controllers.py:3` importa `get_db` diretamente; `app.py:4` também. A dependência
é resolvida por import de singleton, não recebida.
Impact: não existe ponto de substituição — testar exige o arquivo `loja.db` real
no disco, e trocar SQLite por outro banco exige editar todos os arquivos. É esse
acoplamento que torna o projeto inteiro impossível de testar em isolamento.
Recommendation: models como classes recebendo `Database` no construtor,
montados no composition root (playbook P11).
Occurrences: `models.py:1`, `controllers.py:3`, `app.py:4`

### [HIGH] Bootstrap com múltiplas responsabilidades
File: `database.py:7-86`
Rule: ARC-008
Description: `get_db()` faz três coisas em um único caminho de execução: abre a
conexão, executa 4 `CREATE TABLE` e insere 13 registros de exemplo (10 produtos
e 3 usuários). Tudo disparado pela primeira chamada, seja ela de onde for.
Impact: impossível conectar sem criar schema; impossível criar schema sem semear
dados de demonstração — que assim chegam em produção, incluindo um usuário
`admin@loja.com` com senha `admin123`. O custo da primeira requisição também
fica imprevisível.
Recommendation: separar em `config/database.py` (só conecta),
`scripts/init_db.py` (só schema) e `scripts/seed_db.py` (só dados de dev)
(playbook P13).

### [HIGH] Regra de negócio dentro da camada errada
File: `models.py:256-262`
Rule: ARC-004 / ARC-007
Description: `relatorio_vendas()` calcula faixas de desconto (10%/5%/2%) e ticket
médio dentro da função que também executa 5 consultas. Na direção oposta,
`controllers.py:208-210` e `controllers.py:247-250` disparam "notificações"
(e-mail, SMS, push) de dentro do controller, e `models.py:12-21` monta o
dicionário de resposta — formatação de apresentação dentro do model.
Impact: a regra de desconto não pode ser reusada por um relatório em lote nem
testada sem banco; a notificação não pode ser reusada por nenhum outro fluxo; e
mudar o formato do JSON obriga a mexer na camada de dados.
Recommendation: regra de negócio para o model, notificação para um service,
formatação para o controller (playbook P9 e P12).
Occurrences: `models.py:256-262`, `models.py:12-21`, `controllers.py:208-210`,
`controllers.py:247-250`

### [HIGH] Escritas relacionadas sem transação
File: `models.py:148-168`
Rule: ARC-012
Description: `criar_pedido()` insere o pedido, depois insere cada item e baixa o
estoque de cada produto, e só chama `db.commit()` no fim. Não há `BEGIN`
explícito nem `rollback` no caminho de erro.
Impact: no modo autocommit do driver `sqlite3`, cada `execute` de escrita já é
sua própria transação — o `commit()` final não retroage sobre as anteriores. Uma
falha no terceiro item deixa pedido criado, dois itens gravados e estoque
parcialmente baixado, permanentemente.
Recommendation: `BEGIN` explícito, `commit` no sucesso, `rollback` no `except`
(playbook P17).

### [HIGH] Validação de estoque sem efeito sob concorrência
File: `models.py:139-146`
Rule: ARC-012
Description: o estoque é validado em um laço e só é decrementado em um segundo
laço, sem transação cobrindo os dois e sem cláusula de guarda no `UPDATE`.
Impact: duas requisições simultâneas para o último item passam ambas na
validação e ambas baixam o estoque — que fica negativo. Combinado com a conexão
global compartilhada, é uma condição de corrida real, não teórica.
Recommendation: fazer a verificação e a baixa na mesma transação, com
`UPDATE ... SET estoque = estoque - ? WHERE id = ? AND estoque >= ?` e conferir
`rowcount` (playbook P17).

### [MEDIUM] Query N+1 na listagem de pedidos
File: `models.py:187-199`
Rule: PERF-001
Description: `get_pedidos_usuario()` busca os pedidos e, para cada pedido, abre
`cursor2` para buscar os itens; para cada item, abre `cursor3` para buscar o nome
do produto. `get_todos_pedidos()` (`models.py:219-231`) repete o mesmo padrão.
Impact: 100 pedidos com 5 itens cada = 1 + 100 + 500 = 601 consultas onde 2
bastariam. É o tipo de endpoint que passa em desenvolvimento com 3 registros e
derruba produção.
Recommendation: duas consultas — pedidos e itens com `LEFT JOIN produtos` — e
agrupamento em memória por `pedido_id` (playbook P18).
Occurrences: `models.py:187-199`, `models.py:219-231`

### [MEDIUM] Trabalho redundante em `criar_pedido`
File: `models.py:139-161`
Rule: PERF-002
Description: o primeiro laço faz `SELECT * FROM produtos` por item para validar
estoque e somar o total; o segundo laço refaz `SELECT preco FROM produtos` para
os mesmos produtos, para gravar `preco_unitario`.
Impact: dobra as consultas e abre uma janela em que o preço usado no total pode
diferir do gravado no item — o pedido fecha com um valor que a soma dos itens não
reproduz.
Recommendation: uma consulta com `IN (...)` carregando os produtos em um
dicionário indexado por id, usado nas duas etapas (playbook P18).

### [MEDIUM] Tratamento de erro repetido em vez de centralizado
File: `controllers.py:10-12`
Rule: ARC-009
Description: o bloco `except Exception as e: return jsonify({"erro": str(e)}), 500`
aparece em 17 dos 18 handlers de `controllers.py`, sem nenhum middleware de erro.
Impact: além das 17 cópias, `str(e)` de uma exceção do `sqlite3` devolve ao
cliente o texto do erro do banco — nome de tabela, nome de coluna e trecho da
query. É vazamento de estrutura interna pela porta do erro. O formato do erro
também não é garantido por nada: alguns handlers devolvem `{"erro": ...}` e
outros `{"erro": ..., "sucesso": False}`.
Recommendation: exceções de domínio (`NotFoundError`, `ValidationError`) e um
error handler registrado no app (playbook P14).
Occurrences: `controllers.py:10, 21, 60, 95, 108, 125, 133, 143, 164, 185, 218,
226, 234, 254, 261, 291`

### [MEDIUM] Validação duplicada entre criação e atualização
File: `controllers.py:28-54`
Rule: QLT-007
Description: `criar_produto()` e `atualizar_produto()` (`controllers.py:72-90`)
repetem as mesmas checagens de nome, preço e estoque — mas já divergiram:
`criar_produto` valida tamanho do nome e lista de categorias válidas,
`atualizar_produto` não valida nenhum dos dois.
Impact: `PUT /produtos/<id>` aceita nome de 1 caractere e categoria inexistente,
que `POST /produtos` rejeita. O dado inválido entra pelo caminho não validado.
Recommendation: regra única no model, chamada pelos dois controllers
(playbook P20).

### [LOW] Funções longas com responsabilidades misturadas
File: `controllers.py:24-62`
Rule: QLT-002
Description: `criar_produto()` tem 39 linhas cobrindo validação de presença,
extração, validação de domínio, validação de categoria, chamada ao model, log e
resposta. `atualizar_produto()` (33 linhas) e `criar_pedido` de `models.py`
(37 linhas) seguem o mesmo formato.
Impact: a função inteira não cabe na cabeça de quem lê, e cada nova regra é
inserida no meio de um bloco já longo.
Recommendation: cláusulas de guarda e extração das fases validar → montar →
persistir → responder (playbook P21).
Occurrences: `controllers.py:24-62`, `controllers.py:64-96`, `models.py:133-169`

### [LOW] Nomes de variável não descritivos
File: `models.py:187-193`
Rule: QLT-003
Description: `cursor2` e `cursor3` em `get_pedidos_usuario()` e
`get_todos_pedidos()`; o parâmetro `id` sombreia o builtin `id()` em 6 funções.
Impact: o número no nome indica ordem de criação, não propósito — é preciso ler
a query para saber o que cada cursor busca.
Recommendation: nomes por propósito (`cursor_itens`, `cursor_produtos`) ou, no
caso destas funções, eliminar os cursores extras junto com o N+1 (playbook P22).
Occurrences: `models.py:187, 191, 219, 223`

### [LOW] Magic numbers em regra de negócio
File: `models.py:256-262`
Rule: QLT-005
Description: as faixas de desconto usam `10000`, `0.1`, `5000`, `0.05`, `1000`,
`0.02` soltos. `controllers.py:49-50` usa `2` e `200` como limites de tamanho de
nome, e `controllers.py:52` embute a lista de categorias válidas inline.
Impact: a regra de negócio fica escondida em números sem nome, e alterações
tendem a ser aplicadas em parte das ocorrências.
Recommendation: constantes nomeadas no model dono da regra (playbook P23).
Occurrences: `models.py:256-262`, `controllers.py:47-54`

### [LOW] `print()` usado como logging
File: `controllers.py:8`
Rule: QLT-008
Description: 12 chamadas de `print()` no caminho de requisição, incluindo
`print("Login bem-sucedido: " + email)` e as três "notificações" simuladas.
`database.py` e `app.py:56, 83-86` também imprimem no bootstrap.
Impact: sem nível, sem timestamp, sem destino configurável. O log de login
registra o e-mail do usuário em stdout sem nenhum controle de retenção.
Recommendation: `logging` da stdlib, com nível vindo da config.
Occurrences: `controllers.py:8, 11, 57, 61, 106, 157, 179, 182, 208-210, 219,
248, 251`

## Deprecated APIs

Camada 1 (catálogo estático) e Camada 2 (runtime) executadas.
Camada 3 não foi necessária.

```
python -W always::DeprecationWarning -c "import app"  →  0 DeprecationWarning
```

| Regra | Resultado |
|---|---|
| PY-001 `datetime.utcnow()` | não ocorre |
| PY-003 `distutils` / PY-004 `imp` / PY-005 `cgi` | não ocorrem |
| FL-001 `before_first_request` | não ocorre |
| FL-002 `Markup`/`escape` do `flask` | não ocorre |
| FL-003 `JSONEncoder` | não ocorre |
| FL-004 `flask.__version__` | não ocorre no projeto |
| **FL-005 `app.run(debug=True)` como servidor** | **CONFIRMADO — `app.py:88`** |
| **CR-001/CR-002 hash de senha** | **CONFIRMADO — nenhum hash é usado (ver SEC-003)** |
| PY-002 adaptadores de data do `sqlite3` | não aplicável: nenhum `datetime` é passado ao driver |

### [HIGH] Deprecated/desaconselhado — `app.run(debug=True)` como servidor
File: `app.py:88`
Rule: FL-005
Evidence: catalog
Description: `app.run(host="0.0.0.0", port=5000, debug=True)` usa o servidor de
desenvolvimento do Werkzeug como servidor da aplicação, com o debugger ligado e
escutando em todas as interfaces. Flask 3.1.1 documenta explicitamente que
`app.run()` não deve ser usado em produção.
Impact: o debugger do Werkzeug expõe um console que executa Python arbitrário no
processo. Com `host="0.0.0.0"`, isso é alcançável pela rede.
Recommendation: `debug` e `host` vindos da config (nunca literais), default
`127.0.0.1`, e `waitress`/`gunicorn` como servidor real.

## Fora do escopo do catálogo

Nenhum item `UNVERIFIED`.

## Estrutura alvo proposta

```
code-smells-project/
├── src/
│   ├── config/
│   │   ├── settings.py            # lê env vars; sem literais de segredo
│   │   └── database.py            # classe Database, conexão por escopo
│   ├── models/
│   │   ├── produto_model.py
│   │   ├── usuario_model.py
│   │   ├── pedido_model.py
│   │   └── relatorio_model.py
│   ├── controllers/
│   │   ├── produto_controller.py
│   │   ├── usuario_controller.py
│   │   ├── pedido_controller.py
│   │   ├── relatorio_controller.py
│   │   └── health_controller.py
│   ├── views/
│   │   ├── produto_routes.py
│   │   ├── usuario_routes.py
│   │   ├── pedido_routes.py
│   │   ├── relatorio_routes.py
│   │   ├── health_routes.py
│   │   └── admin_routes.py        # reset-db protegido; /admin/query removido
│   ├── services/
│   │   └── notification_service.py
│   ├── middlewares/
│   │   ├── errors.py              # AppError + handlers centralizados
│   │   └── logging.py
│   └── app.py                     # create_app() = composition root
├── scripts/
│   ├── init_db.py                 # só schema
│   └── seed_db.py                 # só dados de dev, com senha hasheada
├── app.py                         # entry point fino: delega para src/app.py
├── .env.example
└── requirements.txt
```

O `app.py` da raiz é mantido como entry point fino para que `python app.py`
continue funcionando — o comando documentado no README do projeto não deve mudar.

## Breaking changes previstos

1. **`POST /admin/query` deixa de existir** (404). Executava SQL arbitrário sem
   autenticação; não há como manter isso de forma segura.
2. **`POST /admin/reset-db` passa a exigir** o header `X-Admin-Token` e a recusar
   execução quando `APP_ENV=production`.
3. **`GET /health` deixa de devolver** `secret_key`, `db_path`, `debug`,
   `versao` e `ambiente`. Passa a devolver `status`, `database` e `counts`.
4. **`GET /usuarios` e `GET /usuarios/<id>` deixam de devolver** o campo `senha`.
5. **Senhas passam a ser hasheadas.** As senhas do seed antigo (texto puro) não
   validam mais; o banco precisa ser recriado com `scripts/seed_db.py`, ou os
   usuários existentes migram no primeiro login bem-sucedido (a verificação
   detecta o formato legado, valida e regrava com hash).

```
================================
Total: 23 findings
================================

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
> y
```

---

```
================================
PHASE 3: REFACTORING COMPLETE
================================
```

## New Project Structure

```
code-smells-project/            29 arquivos .py | 969 linhas (antes: 4 | ~784)
├── app.py                      entry point (44 linhas)
├── .env.example
├── scripts/
│   ├── init_db.py              só schema
│   └── seed_db.py              só dados de dev, com senha hasheada
└── src/
    ├── app.py                  create_app() — composition root
    ├── config/
    │   ├── settings.py         env vars, segredo obrigatório em produção
    │   └── database.py         Database.connection() e Database.transaction()
    ├── models/
    │   ├── produto_model.py
    │   ├── usuario_model.py    hash + migração de senha legada
    │   ├── pedido_model.py     transação + fim do N+1
    │   ├── relatorio_model.py  regra de desconto + agregação em SQL
    │   └── admin_model.py
    ├── controllers/            produto, usuario, pedido, relatorio, health, admin
    ├── views/routes.py         6 blueprints, registro único
    ├── middlewares/
    │   ├── errors.py           AppError + handlers centralizados
    │   └── logging_config.py
    └── services/notification_service.py
```

## Findings Resolved

| Severidade | Resolvidos | Observação |
|---|---|---|
| CRITICAL | 8/8 | — |
| HIGH | 7/7 | — |
| MEDIUM | 4/4 | — |
| LOW | 3/4 | QLT-003 parcial (ver abaixo) |

**Não resolvido integralmente**

- `QLT-003` — `cursor2`/`cursor3` deixaram de existir junto com o N+1, mas o
  parâmetro `id` (que sombreia o builtin) foi mantido nas assinaturas dos
  controllers, porque ele é o nome da variável de rota do Flask
  (`/produtos/<int:id>`) e renomeá-lo mudaria o nome do argumento nos handlers.
  Custo alto, ganho baixo.

**Recomendação registrada e não executada**

- O envelope de erro é inconsistente entre rotas (`{"erro": ...}` em umas,
  `{"erro": ..., "sucesso": false}` em outras). O comportamento foi preservado
  exatamente como estava, porque padronizar é mudança de contrato com clientes
  existentes — a decisão é do dono do produto, não da refatoração.

## Breaking Changes

1. `POST /admin/query` removido → responde 404.
2. `POST /admin/reset-db` exige `X-Admin-Token` e recusa `APP_ENV=production`.
3. `GET /health` devolve `{status, database, counts}`; não devolve mais
   `secret_key`, `db_path`, `debug`, `versao`, `ambiente`.
4. `GET /usuarios` e `GET /usuarios/<id>` não devolvem mais o campo `senha`.
5. Senhas passam a ser hasheadas. Bases antigas migram no primeiro login
   bem-sucedido (o modelo detecta o formato em texto puro, valida e regrava).
6. `PUT /produtos/<id>` passou a aplicar as mesmas validações do `POST`
   (tamanho do nome e lista de categorias). Antes aceitava o que o `POST`
   rejeitava — era o finding QLT-007.

## Validation

Executado de verdade, com servidor real em `http://127.0.0.1:5000`.

```
✓ Application boots without errors
✓ 24/24 casos de requisição respondem — 23 com corpo idêntico ao baseline,
  1 alterado deliberadamente (/health, breaking change #3)
✓ Todos os status codes idênticos ao baseline, incluindo os de erro
  (400, 401, 404)
✓ Deprecation warnings no boot: 0 → 0
```

Verificação dos findings CRITICAL, com o servidor no ar:

```
PASS  SEC-002 login imune a SQL Injection                  status=401
PASS  SEC-002 busca imune a SQL Injection                  status=200 total=0
PASS  SEC-004 /usuarios sem campo senha                    campos=[criado_em, email, id, nome, tipo]
PASS  SEC-004 /health sem secret_key/db_path/debug         chaves=[counts, database, status]
PASS  SEC-005 POST /admin/query removido (404)             status=404
PASS  SEC-005 /admin/reset-db exige token                  status=401
PASS  SEC-003 login funciona com senha hasheada            criar=201 ok=200 errada=401
PASS  ARC-012 estoque insuficiente é recusado              status=400

8/8 verificações passaram
```

Varredura residual do catálogo sobre o código refatorado:

```
SEC-002  concatenação em execute()/query()   0 ocorrências
SEC-001  segredo literal em src/             0 ocorrências
QLT-008  print() no caminho de requisição    0 ocorrências
```

> **Bug encontrado durante a validação.** A primeira versão do error handler
> registrava `@app.errorhandler(Exception)` sem tratar `HTTPException` antes —
> com isso, um 404 de rota inexistente era capturado como erro inesperado e
> devolvia 500. Foi a verificação de `POST /admin/query` que expôs o problema
> (esperado 404, recebido 500). Corrigido com um handler dedicado a
> `HTTPException` registrado antes do genérico.

```
================================
```

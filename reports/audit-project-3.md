```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.14.6
Framework:     Flask 3.0.0 + Flask-SQLAlchemy 3.1.1 (SQLAlchemy 2.0.51)
Dependencies:  flask-cors 4.0.0, marshmallow 3.20.1, requests 2.31.0,
               python-dotenv 1.0.0 (as três últimas declaradas e não usadas)
Domain:        Task Manager API (tasks, users, categories) com relatórios
               de produtividade
Architecture:  Parcialmente em camadas — existem models/, routes/, services/ e
               utils/, mas routes/ acumula orquestração, regra de negócio e
               acesso a dados; não há camada de controllers nem de config
Source files:  15 files analyzed (~969 linhas)
DB tables:     users, tasks, categories (SQLite via SQLAlchemy)
Entry point:   app.py
Routes:        21 endpoints mapped
================================
```

| Arquivo | Linhas | Responsabilidades acumuladas |
|---|---|---|
| `app.py` | 35 | config, registro de blueprints, DDL no import, 2 rotas soltas |
| `database.py` | 4 | instância do SQLAlchemy |
| `models/task.py` | 61 | schema, serialização, validações (nunca chamadas) |
| `models/user.py` | 39 | schema, serialização (vazando senha), hash de senha |
| `models/category.py` | 22 | schema, serialização |
| `routes/task_routes.py` | 300 | roteamento, validação, **regra de negócio**, **acesso a dados**, formatação |
| `routes/user_routes.py` | 212 | roteamento, validação, **acesso a dados**, autenticação |
| `routes/report_routes.py` | 224 | roteamento, **agregação**, **acesso a dados**, **CRUD de categorias** |
| `services/notification_service.py` | 49 | SMTP com credenciais fixas — nunca é importado por ninguém |
| `utils/helpers.py` | 117 | validações e constantes que as rotas ignoram e reimplementam |

Este é o caso mais traiçoeiro dos três: as pastas têm os nomes certos, o que dá a
impressão de que o código está no lugar certo. `routes/` não é uma camada de
roteamento — é onde o sistema inteiro acontece.

```
================================
ARCHITECTURE AUDIT REPORT
================================
Project: task-manager-api
Stack:   Python 3.14.6 + Flask 3.0.0 + Flask-SQLAlchemy 3.1.1 + SQLAlchemy 2.0.51
Files:   15 analyzed | ~969 lines of code
Date:    2026-08-08
```

## Summary

**CRITICAL: 5 | HIGH: 5 | MEDIUM: 7 | LOW: 6 — Total: 23 findings**

## Findings

### [CRITICAL] Segredo e credenciais de SMTP hardcoded
File: `app.py:13`
Rule: SEC-001
Description: `app.config['SECRET_KEY'] = 'super-secret-key-123'` é literal. Em
`services/notification_service.py:7-10`, o host, o usuário
(`taskmanager@gmail.com`) e a senha (`senha123`) do SMTP também são literais. A
URI do banco (`app.py:11`) e `host='0.0.0.0'`/`debug=True` (`app.py:34`) idem.
`python-dotenv` está declarado em `requirements.txt` e nunca é usado.
Impact: os segredos estão versionados e continuam válidos depois de removidos do
código — o histórico do Git guarda. `debug=True` com `host='0.0.0.0'` expõe o
console do Werkzeug, que executa Python arbitrário, na rede.
Recommendation: módulo de config lendo variáveis de ambiente, com `.env.example`
versionado (playbook P1). Rotacionar a senha do SMTP.
Occurrences: `app.py:11, 13, 34`, `services/notification_service.py:7-10`

### [CRITICAL] Senhas com MD5
File: `models/user.py:29`
Rule: SEC-003 / CR-001
Description: `set_password()` usa `hashlib.md5(pwd.encode()).hexdigest()` e
`check_password()` (`:32`) compara o digest. Sem salt e sem custo computacional.
O seed (`seed.py:19, 26, 33`) planta as senhas `1234`, `abcd` e `pass`, e a
validação mínima aceita 4 caracteres (`routes/user_routes.py:64`).
Impact: MD5 é reversível por rainbow table para qualquer senha comum; sem salt,
senhas iguais geram digests iguais e uma única tabela quebra a base toda. Uma GPU
percorre todo o espaço de 4 caracteres instantaneamente.
Recommendation: `werkzeug.security.generate_password_hash`/`check_password_hash`,
com detecção do formato MD5 legado para migrar no primeiro login (playbook P3).

### [CRITICAL] Hash da senha na resposta HTTP
File: `models/user.py:21`
Rule: SEC-004
Description: `User.to_dict()` inclui `'password': self.password`. O método é
usado em `POST /users` (`user_routes.py:85`), `GET /users/<id>` (`:33`),
`PUT /users/<id>` (`:129`) e no corpo do `POST /login` (`:209`). Confirmado na
baseline: `GET /users/1` devolve o campo `password`.
Impact: o hash MD5 de todos os usuários é obtido chamando um endpoint — e, sendo
MD5 sem salt, o hash é praticamente a senha. Fazer login já devolve o hash da
própria conta; `GET /users/<id>` devolve o de qualquer outra.
Recommendation: serialização por allowlist, sem o campo (playbook P4).
Occurrences: `models/user.py:21`, `routes/user_routes.py:33, 85, 129, 209`

### [CRITICAL] Camada de rotas acessando o banco diretamente
File: `routes/task_routes.py:14`
Rule: ARC-003
Description: não existe camada de controllers. Os três arquivos de `routes/`
executam consultas diretamente: 16 chamadas em `task_routes.py`, 11 em
`user_routes.py` e 23 em `report_routes.py`, além de `db.session.add/commit/
rollback` espalhados pelos handlers.
Impact: a lógica de dados só existe dentro de um handler HTTP — não pode ser
reusada por um job, uma CLI ou um teste. E cada rota escreve a sua própria versão
das mesmas consultas, que já divergiram entre si.
Recommendation: extrair controllers e mover toda consulta para os models
(playbook P8). `routes/` fica só com o mapa.
Occurrences: `routes/task_routes.py` (16), `routes/user_routes.py` (11),
`routes/report_routes.py` (23)

### [CRITICAL] Regra de negócio dentro da camada de rotas
File: `routes/task_routes.py:30-39`
Rule: ARC-004
Description: a definição de "tarefa atrasada" está escrita à mão, com três níveis
de `if` aninhados, em quatro lugares: `task_routes.py:30-39`, `:71-80`, `:284-287`
e `user_routes.py:171-180` e `report_routes.py:33-43`. O model `Task` já tem o
método `is_overdue()` (`models/task.py:50-60`) — e ele **nunca é chamado**.
`completion_rate` é recalculado em três lugares distintos
(`task_routes.py:296`, `report_routes.py:67`, `:151`).
Impact: a mesma regra de negócio em cinco cópias, fora da entidade a que
pertence. Mudar a definição de "atrasado" (por exemplo, para respeitar fuso
horário) exigiria encontrar as cinco — e as cópias já diferem: `/tasks` marca
`overdue` no payload, `/tasks/search` não marca.
Recommendation: usar `Task.is_overdue()` e mover `completion_rate` para o model
(playbook P9 e P20).

### [HIGH] Rotas não passam por controllers
File: `routes/task_routes.py:11`
Rule: ARC-002 / ARC-007
Description: os blueprints registram funções que fazem tudo. Além disso, `/` e
`/health` são declaradas soltas dentro de `app.py:22-28`, fora de qualquer
blueprint — uma segunda convenção de roteamento.
Impact: `routes/` tem o nome de camada de apresentação sem ser uma: um arquivo de
300 linhas que valida, consulta, calcula e formata. O nome da pasta esconde o
problema em vez de expô-lo.
Recommendation: criar `controllers/` e reduzir `routes/` ao mapeamento
caminho → controller (playbook P7 e P8).

### [HIGH] CRUD de categorias dentro do módulo de relatórios
File: `routes/report_routes.py:157-223`
Rule: ARC-007
Description: `GET/POST/PUT/DELETE /categories` estão implementados em
`report_routes.py`, um arquivo cujo nome e cujo blueprint (`reports`) dizem
respeito a relatórios.
Impact: ninguém procurando o CRUD de categorias vai abrir o arquivo de
relatórios. É o tipo de organização que faz o próximo desenvolvedor colocar o
código dele em qualquer lugar também, porque a convenção visivelmente não vale.
Recommendation: `category_controller.py` + `category_routes.py` próprios
(playbook P12).

### [HIGH] Bootstrap executando DDL no import
File: `app.py:30-31`
Rule: ARC-008
Description: `with app.app_context(): db.create_all()` roda no nível do módulo —
ou seja, no import. Qualquer `import app` (inclusive o do `seed.py:2` e o de um
teste) cria o banco como efeito colateral.
Impact: impossível importar a aplicação sem tocar o disco; um teste que quisesse
usar outro banco já teria criado o de produção antes de conseguir configurá-lo.
Também não há caminho de migração — `create_all()` não altera tabelas existentes.
Recommendation: factory `create_app()` e um script `scripts/init_db.py` explícito
(playbook P13).

### [HIGH] Autenticação simulada
File: `routes/user_routes.py:210`
Rule: SEC-007
Description: o login devolve `'token': 'fake-jwt-token-' + str(user.id)`. Esse
token não é assinado, não expira e não é verificado em nenhum outro endpoint —
todas as 20 rotas restantes são anônimas.
Impact: dá a aparência de autenticação sem entregar nenhuma, o que é pior do que
não ter: desencoraja quem viria colocar autenticação de verdade. Qualquer pessoa
lê, edita e apaga tasks e usuários de qualquer um.
Recommendation: implementar autenticação real está fora do escopo de uma
refatoração arquitetural. O finding fica registrado e o ponto de extensão fica
isolado em um controller de autenticação, para que a implementação tenha um lugar
óbvio.

### [HIGH] Exclusão de usuário sem transação nem cascata declarada
File: `routes/user_routes.py:140-147`
Rule: ARC-012 / PERF-001
Description: `delete_user()` carrega todas as tasks do usuário e as apaga uma a
uma em um laço, antes de apagar o usuário — tudo fora de um bloco transacional
explícito, e sem `ON DELETE CASCADE` declarado no relacionamento
(`models/task.py:20`).
Impact: uma falha no meio deixa parte das tasks apagadas e o usuário intacto. E o
custo cresce com o número de tasks, quando um `DELETE ... WHERE user_id = ?`
resolveria em uma operação.
Recommendation: `cascade="all, delete-orphan"` no relacionamento e exclusão em
uma transação (playbook P17).

### [MEDIUM] Query N+1 na listagem de tasks
File: `routes/task_routes.py:42-51`
Rule: PERF-001
Description: `get_tasks()` carrega todas as tasks e, para cada uma, faz
`User.query.get(t.user_id)` e `Category.query.get(t.category_id)`.
Impact: 100 tasks = 1 + 200 consultas para montar uma listagem. O relacionamento
`Task.user`/`Task.category` já existe (`models/task.py:20-21`) e resolveria com
eager loading.
Recommendation: `selectinload(Task.user, Task.category)` na consulta (playbook
P18).

### [MEDIUM] Query N+1 no relatório de produtividade
File: `routes/report_routes.py:53-68`
Rule: PERF-001
Description: `summary_report()` carrega todos os usuários e, para cada um, executa
`Task.query.filter_by(user_id=u.id).all()` para contar concluídas. Em
`user_routes.py:22`, `len(u.tasks)` dispara um lazy load por usuário na listagem.
Impact: o relatório faz 1 + N consultas e traz todas as colunas de todas as tasks
para produzir dois inteiros por usuário.
Recommendation: um `GROUP BY user_id` resolve os dois números em uma consulta
(playbook P18 e P19).
Occurrences: `routes/report_routes.py:53-68`, `routes/user_routes.py:22`

### [MEDIUM] Agregação em memória do que o banco faria
File: `routes/report_routes.py:15-51`
Rule: PERF-003
Description: `summary_report()` dispara 12 `count()` separados (4 de status, 5 de
prioridade, 3 de totais) e depois carrega **todas** as tasks (`:30`) só para
contar as atrasadas. `task_stats()` (`task_routes.py:273-287`) repete o padrão
com 5 `count()` e um `Task.query.all()`.
Impact: a tabela inteira é serializada em objetos Python para produzir um número.
O custo cresce com o banco, não com a resposta — endpoint que passa em dev e cai
em produção.
Recommendation: `GROUP BY` para os status e prioridades, e um `count()` com
filtro para as atrasadas (playbook P19).

### [MEDIUM] Validação duplicada e divergente
File: `routes/task_routes.py:96-124`
Rule: QLT-007 / QLT-001
Description: as regras de título (3-200), status válidos e prioridade (1-5) estão
escritas em `create_task` (`:96-124`) e de novo em `update_task` (`:166-198`).
As mesmas regras existem uma terceira vez em `utils/helpers.py:57-108`
(`process_task_data`) e como constantes em `helpers.py:110-116` — e nenhuma das
duas é usada. O regex de e-mail aparece em `user_routes.py:61`, `:106` e
`helpers.py:21`.
Impact: quatro cópias da mesma regra. `Task.validate_status()` e
`validate_priority()` existem no model (`models/task.py:38-48`) e também nunca
são chamados. Mudar um limite exigiria encontrar todas — e algumas já divergem.
Recommendation: regra única no model, consumida pelos controllers (playbook P20).

### [MEDIUM] Exceções silenciadas
File: `routes/task_routes.py:62`
Rule: QLT-006
Description: 12 ocorrências de `except:` nu, que capturam qualquer coisa —
inclusive `KeyboardInterrupt` e `SystemExit` — e devolvem uma mensagem genérica
sem log.
Impact: em `get_tasks` (`:62`), qualquer erro vira `{'error': 'Erro interno'}`
sem rastro nenhum: durante um incidente, não há como saber o que aconteceu.
Recommendation: capturar o tipo específico, logar com contexto e deixar o
middleware central decidir a resposta (playbook P14).
Occurrences: `routes/task_routes.py:62, 137, 204, 236`,
`routes/user_routes.py:130, 149`, `routes/report_routes.py:186, 207, 221`,
`utils/helpers.py:46, 49, 88`

### [MEDIUM] Tratamento de erro repetido em vez de centralizado
File: `routes/task_routes.py:151-154`
Rule: ARC-009
Description: o par `db.session.rollback()` + `return jsonify({'error': ...}), 500`
se repete em 9 handlers. Não há error handler registrado na aplicação.
Impact: cada handler decide o formato do erro por conta própria, então não existe
contrato de erro. Um erro fora de um `try` explícito devolve o HTML de erro
padrão do Flask para um cliente que espera JSON.
Recommendation: exceções de domínio + `@app.errorhandler` (playbook P14).

### [MEDIUM] Deprecated — `datetime.utcnow()`
File: `models/task.py:52`
Rule: PY-001 · Evidence: runtime-warning
Description: 18 ocorrências de `datetime.utcnow()` no projeto. Confirmado em
runtime com Python 3.14.6:
`DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for
removal in a future version.`
Impact: além do aviso, devolve um datetime *naive* — é a origem clássica de bug
de fuso, e aqui o valor é comparado com `due_date` para decidir se a tarefa está
atrasada.
Recommendation: `datetime.now(timezone.utc)`, com os defaults de coluna ajustados
junto.
Occurrences: `seed.py` (5), `routes/report_routes.py` (5),
`routes/task_routes.py` (4), `models/task.py` (1), `routes/user_routes.py` (1),
`services/notification_service.py` (1), `utils/helpers.py` (1)

### [LOW] Deprecated — `Query.get()` legado do SQLAlchemy 2.x
File: `routes/task_routes.py:42`
Rule: SA-002 · Evidence: runtime-warning
Description: 16 ocorrências de `Model.query.get(pk)`. Confirmado em runtime com
SQLAlchemy 2.0.51:
`LegacyAPIWarning: The Query.get() method is considered legacy as of the 1.x
series of SQLAlchemy and becomes a legacy construct in 2.0.`
Impact: funciona hoje, mas é API em fim de vida; o substituto
`db.session.get(Model, pk)` é mais explícito quanto ao cache de identidade.
Recommendation: `db.session.get(Model, pk)`.
Occurrences: `routes/task_routes.py:42, 51, 67, 117, 122, 158, 188, 195, 227`,
`routes/user_routes.py:29, 94, 136, 155`, `routes/report_routes.py:105, 192, 213`

### [LOW] Imports não utilizados
File: `routes/task_routes.py:7`
Rule: QLT-004
Description: `import json, os, sys, time` — nenhum é usado. O mesmo em `app.py:7`
(`os, sys, json`), `user_routes.py:6` (`hashlib, json`), `report_routes.py:8`
(`json`, além de `format_date` e `calculate_percentage` importados e não usados),
`models/task.py:3` (`json`), e `utils/helpers.py:1-7` (`os, json, sys, math,
hashlib`).
Impact: sugere dependências que não existem e faz o leitor procurar usos que não
há.
Recommendation: remover.

### [LOW] Código morto
File: `services/notification_service.py:1-49`
Rule: QLT-004
Description: `NotificationService` não é importado por nenhum arquivo do projeto.
`utils/helpers.py` define 9 funções e 6 constantes das quais apenas duas
(`format_date`, `calculate_percentage`) chegam a ser importadas — e nem essas são
usadas. `Task.validate_status`, `Task.validate_priority` e `Task.is_overdue`
nunca são chamados. `totalRevenue`-style: `marshmallow` e `requests` estão em
`requirements.txt` sem nenhum uso.
Impact: ~200 linhas de código que ninguém executa, incluindo a classe que carrega
a senha de SMTP hardcoded. Pior: as validações mortas do model são a versão
"certa" das regras que as rotas reimplementaram errado.
Recommendation: remover o que não serve e **passar a usar** o que deveria ser
usado (as validações do model).

### [LOW] Métodos e blocos desnecessariamente complexos
File: `models/user.py:34-38`
Rule: QLT-002
Description: `is_admin()` usa `if self.role == 'admin': return True else: return
False` em vez de retornar a expressão. `Task.validate_priority` (`task.py:45-48`)
e `is_overdue` (`:50-60`) repetem o padrão. A checagem de `overdue` nas rotas tem
três níveis de `if/else` para produzir um booleano.
Impact: 11 linhas para o que cabe em 1, e o aninhamento esconde a condição real.
Recommendation: retornar a expressão booleana diretamente (playbook P21).

### [LOW] Funções longas
File: `routes/task_routes.py:85-154`
Rule: QLT-002
Description: `create_task` tem 70 linhas; `update_task` (`:156-223`) tem 68;
`summary_report` (`report_routes.py:12-101`) tem 90; `get_tasks` (`:11-63`)
tem 53.
Impact: nenhuma cabe na tela; validação, montagem, persistência e formatação se
entrelaçam.
Recommendation: separar por fase — validar → montar → persistir → responder
(playbook P21).

### [LOW] Legibilidade e idiomas não-Python
File: `routes/task_routes.py:141`
Rule: QLT-003
Description: `type(tags) == list` em vez de `isinstance(tags, list)` (também em
`:210`, `helpers.py:103`); variáveis de uma letra (`t`, `u`, `c`) em laços
longos; `import uuid` dentro do corpo de `generate_id()` (`helpers.py:33`).
Impact: `type(x) == list` rejeita subclasses de `list` silenciosamente; nomes de
uma letra em laços de 40 linhas obrigam a rolar para cima para lembrar o tipo.
Recommendation: `isinstance`, nomes por propósito, imports no topo.

### [LOW] `print()` como logging
File: `routes/task_routes.py:149`
Rule: QLT-008
Description: 15 chamadas de `print()` no caminho de requisição, incluindo
`print(f"Erro ao criar task: {str(e)}")` — a única forma de registro de erro que
existe no projeto.
Impact: sem nível, sem timestamp, sem destino configurável. Em produção,
mensagens de erro se perdem no stdout do processo.
Recommendation: `logging` da stdlib com nível vindo da config.

## Deprecated APIs

Camadas 1 e 2 executadas. Camada 3 não foi necessária.

```
python -W always::DeprecationWarning -c "import app"       →  0 no import
exercitando Query.get() e utcnow() em runtime              →  confirmados
```

| Regra | Resultado |
|---|---|
| **PY-001 `datetime.utcnow()`** | **CONFIRMADO — 18 ocorrências (Python 3.14.6)** |
| **SA-002 `Query.get()`** | **CONFIRMADO — 16 ocorrências (SQLAlchemy 2.0.51)** |
| SA-001 Query API legada (`.query.filter_by`) | presente, mas mantida: é a API padrão do Flask-SQLAlchemy 3.1 e migrar tudo para `select()` 2.0 é escopo próprio |
| SA-003 `SQLALCHEMY_TRACK_MODIFICATIONS` | já definido como `False` em `app.py:12` — não é finding |
| FL-001 `before_first_request` | não ocorre |
| FL-002 `Markup`/`escape` / FL-003 `JSONEncoder` | não ocorrem |
| **FL-005 `app.run(debug=True)`** | **CONFIRMADO — `app.py:34` (ver SEC-001)** |
| **CR-001 MD5 para senha** | **CONFIRMADO — `models/user.py:29` (ver SEC-003)** |
| PY-002 adaptadores de data do `sqlite3` | não aplicável: o SQLAlchemy faz a conversão |

## Fora do escopo do catálogo

Nenhum item `UNVERIFIED`.

## Estrutura alvo proposta

Este projeto **já tem** camadas parciais. A reestruturação é cirúrgica: extrair o
que está em `routes/` e não é roteamento, e preservar nomes de arquivo, de
blueprint e de rota. Diff menor é diff revisável.

```
task-manager-api/
├── app.py                      create_app() — composition root
├── config/
│   └── settings.py             env vars
├── database.py                 (mantido) instância do SQLAlchemy
├── models/
│   ├── task.py                 + is_overdue, validações usadas de verdade
│   ├── user.py                 + hash seguro, to_dict sem senha
│   ├── category.py
│   └── queries/                consultas agregadas (stats, relatórios)
├── controllers/                ← NOVO
│   ├── task_controller.py
│   ├── user_controller.py
│   ├── category_controller.py
│   └── report_controller.py
├── routes/                     reduzidas ao mapa
│   ├── task_routes.py
│   ├── user_routes.py
│   ├── category_routes.py      ← extraído de report_routes
│   ├── report_routes.py
│   └── health_routes.py        ← extraído de app.py
├── middlewares/
│   ├── errors.py
│   └── logging_config.py
├── scripts/
│   └── init_db.py              DDL explícito, fora do import
├── seed.py                     (mantido) com senha hasheada
└── .env.example
```

`services/notification_service.py` e `utils/helpers.py` serão removidos: são
código morto, e o primeiro carrega credenciais hardcoded.

## Breaking changes previstos

1. **`password` sai de todas as respostas** — `GET /users/<id>`, `POST /users`,
   `PUT /users/<id>` e o objeto `user` do `POST /login`.
2. **Senhas passam de MD5 para hash com salt.** Usuários existentes migram no
   primeiro login bem-sucedido; o `seed.py` já grava no formato novo.
3. **`DELETE /users/<id>` passa a apagar as tasks por cascata declarada**, em uma
   transação. O resultado observável é o mesmo; o caminho é atômico.
4. **`db.create_all()` deixa de rodar no import.** Quem sobe o projeto passa a
   rodar `python -m scripts.init_db` (ou `python seed.py`, que já o faz).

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
task-manager-api/               28 arquivos .py | 1048 linhas (antes: 15 | ~969)
├── app.py                      create_app() — composition root (61 linhas)
├── database.py                 inalterado
├── seed.py                     senhas via set_password (hash com salt)
├── .env.example
├── config/settings.py
├── models/
│   ├── task.py                 is_overdue + validações + agregações GROUP BY
│   ├── user.py                 hash com salt + migração do MD5 legado
│   └── category.py
├── controllers/                ← camada nova
│   ├── task_controller.py
│   ├── user_controller.py
│   ├── category_controller.py
│   ├── report_controller.py
│   └── health_controller.py
├── routes/                     só o mapa
│   ├── task_routes.py          300 → 24 linhas
│   ├── user_routes.py          212 → 17 linhas
│   ├── category_routes.py      ← extraído de report_routes.py
│   ├── report_routes.py        224 → 11 linhas
│   └── health_routes.py        ← extraído de app.py
├── middlewares/                errors.py, logging_config.py
├── utils/datetime_utils.py
└── scripts/init_db.py
```

Removidos: `services/notification_service.py` (49 linhas de código morto com
credenciais de SMTP hardcoded) e `utils/helpers.py` (117 linhas de validações
duplicadas que nenhuma rota chamava).

O total de linhas subiu 8% enquanto `routes/` caiu de 736 para 52 linhas — o
código não cresceu, ele saiu de onde estava concentrado.

## Findings Resolved

| Severidade | Resolvidos | Observação |
|---|---|---|
| CRITICAL | 5/5 | — |
| HIGH | 4/5 | SEC-007 (auth simulada) permanece — ver abaixo |
| MEDIUM | 7/7 | — |
| LOW | 5/6 | dependências não usadas mantidas |

**Não resolvidos, por decisão explícita**

- **SEC-007 — token de autenticação falso.** Implementar autenticação real
  (emissão e verificação de JWT, proteção das 20 rotas restantes) é uma
  funcionalidade, não uma refatoração — e o escopo desta fase é o que está no
  relatório. O `POST /login` continua devolvendo o mesmo token para não quebrar o
  contrato, agora com um comentário no código apontando este finding e deixando
  claro que é o único ponto que precisará mudar.
- **`marshmallow`, `requests` e `python-dotenv` continuam em `requirements.txt`
  sem uso.** Removê-los é decisão do dono do projeto: podem estar ali para uma
  feature planejada. Diferente de `services/` e `utils/helpers.py`, que foram
  removidos porque eram código morto **e** carregavam credenciais hardcoded.
- **SA-001 (`Model.query.filter_by`) permanece em `seed.py`.** É a API padrão do
  Flask-SQLAlchemy 3.1 e não emite warning; migrar tudo para `select()` 2.0 é
  escopo próprio. As 16 ocorrências de `Query.get()`, que **emitiam**
  `LegacyAPIWarning`, foram todas trocadas por `db.session.get()`.

## Breaking Changes

1. O campo `password` saiu de `GET /users/<id>`, `POST /users`,
   `PUT /users/<id>` e do objeto `user` em `POST /login`.
2. Senhas passaram de MD5 para `scrypt` com salt. Usuários existentes migram no
   primeiro login bem-sucedido.
3. `DELETE /users/<id>` apaga as tasks por cascata declarada, em transação. O
   resultado observável é o mesmo; o caminho passou a ser atômico.
4. `db.create_all()` deixou de rodar no import de `app.py`. Subir o projeto exige
   `python -m scripts.init_db` (ou `python seed.py`, que também cria o schema).
5. A mensagem de erro de data inválida no `PUT /tasks/<id>` passou de
   `'Formato de data inválido'` para `'Formato de data inválido. Use YYYY-MM-DD'`,
   igual à do `POST`. As duas rotas tinham cópias divergentes da mesma validação.

## Validation

Executado de verdade, com servidor real em `http://127.0.0.1:5000`.

```
✓ Application boots without errors
✓ 33/33 casos de requisição respondem com o mesmo status do baseline
✓ 30/33 com corpo idêntico; 3 alterados deliberadamente
  (remoção do campo password, breaking change #1)
✓ Deprecation warnings no boot: 0 → 0
✓ Deprecation/Legacy warnings durante a suíte completa: 0
  (antes: LegacyAPIWarning em cada Query.get e DeprecationWarning em cada utcnow)
```

Verificação dos findings, com contagem real de SQL via evento do SQLAlchemy:

```
PASS  SEC-004 nenhuma resposta contém o campo password       vazamentos=nenhum
PASS  SEC-003 login com senha correta funciona               status=200
PASS  SEC-003 senha errada é recusada                        status=401
PASS  SEC-003 hash não é MD5 (tem salt e esquema)            scrypt:32768:8:1$D2wbwQu...
PASS  SEC-003 hash MD5 legado valida e migra no login        status=200 migrou=True
PASS  PERF-001 GET /tasks não escala com o nº de tasks       3 queries p/ 10 tasks (antes: 1+2N)
PASS  PERF-001 GET /users não escala com o nº de usuários    2 queries p/ 4 usuários (antes: 1+N)
PASS  PERF-001/003 /reports/summary com nº fixo de queries   10 queries (antes: 12 counts
                                                             + tabela inteira + 1 por usuário)
PASS  PERF-003 /tasks/stats agrega no banco                  2 queries (antes: 5 counts
                                                             + Task.query.all())
PASS  PERF-001 /categories não faz count por categoria       2 queries (antes: 1+N)
PASS  ARC-012 exclusão de usuário remove tasks em cascata    tasks 10 -> 7, órfãs=0
PASS  ARC-009 rota inexistente devolve 404 em JSON           status=404 json=True
PASS  ARC-004 'atrasada' tem uma definição só                model=2 listagem=2 stats=2

13/13 verificações passaram
```

A contagem de queries é a evidência que mais importa aqui: ela mede o N+1 em vez
de afirmar que ele sumiu, e continuaria válida se alguém reintroduzisse o
problema.

Varredura residual do catálogo sobre o código refatorado:

```
PY-001  datetime.utcnow()          0 em código (1 hit é comentário explicativo)
SA-002  .query.get(                0 em código (1 hit é comentário explicativo)
QLT-006 except: nu                 0 ocorrências (antes: 12)
ARC-003 consulta em routes/        0 ocorrências (antes: 50)
QLT-008 print() em rota            0 ocorrências (antes: 15; os 6 restantes
                                   estão em seed.py e scripts/init_db.py, que
                                   são CLIs)
CR-001  hashlib.md5                1 — no caminho de migração do hash legado,
                                   intencional e documentado
```

```
================================
```

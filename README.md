# refactor-arch — Refatoração Arquitetural Automatizada

Skill do Claude Code que audita uma codebase e a refatora para MVC em três fases:
análise da stack, relatório de auditoria com severidade e `arquivo:linha`, e
refatoração validada contra o comportamento original.

Executada nos três projetos deste repositório — dois Python/Flask e um
Node.js/Express — sem alterar uma linha da skill entre eles.

> O enunciado original do desafio está em [`DESAFIO.md`](DESAFIO.md).

| | Projeto 1 | Projeto 2 | Projeto 3 |
|---|---|---|---|
| | `code-smells-project` | `ecommerce-api-legacy` | `task-manager-api` |
| Stack | Python 3.14 / Flask 3.1.1 | Node 22 / Express 4.22 | Python 3.14 / Flask 3.0 + SQLAlchemy 2.0 |
| Ponto de partida | monolito, 4 arquivos | God Class, 3 arquivos | camadas parciais, 15 arquivos |
| Findings | 8C 7H 4M 4L = **23** | 5C 9H 5M 4L = **23** | 5C 5H 7M 6L = **23** |
| Endpoints preservados | 24/24 | 8/8 | 33/33 |
| Verificações pós-refactor | 8/8 | 9/9 | 13/13 |
| Relatório | [audit-project-1](reports/audit-project-1.md) | [audit-project-2](reports/audit-project-2.md) | [audit-project-3](reports/audit-project-3.md) |

---

## A) Análise Manual

Antes de escrever a skill, li os três projetos e catalogei os problemas. É essa
lista que definiu o que a skill precisa detectar — e o critério de sucesso: se a
Fase 2 não reencontrasse esses achados sozinha, o catálogo estaria incompleto.

### Projeto 1 — `code-smells-project` (Python/Flask, API de E-commerce)

| Severidade | Problema | Por que importa | Regra da skill |
|---|---|---|---|
| CRITICAL | Variáveis de ambiente hardcoded (`db_path`, `secret_key`, `debug`, `port`) | Segredo versionado continua válido depois de removido do código — o histórico do Git guarda. `debug=True` com `host=0.0.0.0` expõe o console do Werkzeug, que executa Python arbitrário, na rede | SEC-001 |
| CRITICAL | Parte das rotas passa por controller, mas várias estão soltas como funções em `app.py` | Duas convenções competindo. Quem lê o bloco de `add_url_rule` acha que conhece o mapa e não encontra as soltas — que são justamente `/admin/reset-db` e `/admin/query` | ARC-002 |
| CRITICAL | Funções de rota usando a conexão do banco diretamente | A lógica de dados fica presa ao ciclo da requisição: não dá para reusar em job ou CLI, nem testar sem servidor HTTP | ARC-003 |
| CRITICAL | Credenciais do banco hardcoded | Mesmo raciocínio de SEC-001, agravado por `/health` devolver `secret_key` e `db_path` no corpo da resposta | SEC-001 / SEC-004 |
| CRITICAL | Senhas armazenadas sem hash | Qualquer leitura do banco entrega todas as contas. Como usuários reciclam senhas, o dano vaza para outros sistemas | SEC-003 |
| HIGH | Conexão com o banco nunca é fechada | O arquivo SQLite fica travado durante toda a vida do processo, e transações pendentes ficam abertas — falha só sob carga, que é o pior momento | ARC-010 |
| HIGH | Conexão global de banco | `check_same_thread=False` não resolve, apenas cala o aviso: o Flask atende em threads e todas compartilham a mesma conexão e a mesma transação implícita | ARC-005 |
| HIGH | Ausência de injeção de dependência | Não existe ponto de substituição: testar exige o `loja.db` real no disco, e trocar de banco exige editar todos os arquivos | ARC-006 |
| HIGH | Seed, criação de conexão e DDL misturados em um método | Impossível conectar sem criar schema, impossível criar schema sem semear — e assim `admin@loja.com` / `admin123` chega em produção | ARC-008 |
| HIGH | Funções na camada errada | A fronteira das camadas deixa de significar algo e o próximo desenvolvedor também coloca o código dele em qualquer lugar | ARC-007 |
| MEDIUM | Chamadas desnecessárias ao banco: um `SELECT` por produto em vez de um `IN`, e as consultas refeitas para gravar itens do pedido | 100 pedidos × 5 itens = 601 consultas onde 2 bastam. Pior, o preço lido na validação pode diferir do gravado no item | PERF-001 / PERF-002 |
| LOW | Funções desnecessariamente longas | A função inteira não cabe na cabeça de quem lê, e cada regra nova entra no meio de um bloco já longo | QLT-002 |
| LOW | Nomes ruins (`cursor1`, `cursor2`, `cursor3`) | O número indica ordem de criação, não propósito — é preciso ler a query para saber o que cada um busca | QLT-003 |

A skill acrescentou o que a leitura manual não tinha isolado: **SQL Injection por
concatenação** em 21 pontos (incluindo o `WHERE` do login, que permite autenticar
sem senha) e o **endpoint `POST /admin/query`**, que executa SQL arbitrário vindo
do corpo da requisição sem autenticação nenhuma.

### Projeto 2 — `ecommerce-api-legacy` (Node.js/Express, LMS com checkout)

| Severidade | Problema | Por que importa | Regra da skill |
|---|---|---|---|
| CRITICAL | Credenciais hardcoded (banco, `pk_live_` do gateway, SMTP) | O prefixo `pk_live_` indica chave de **produção**. Está versionada e não é revogada ao apagar o arquivo | SEC-001 |
| CRITICAL | Senha protegida por hash customizado inseguro | O loop de 10 000 iterações do `badCrypto` parece custo computacional, mas o resultado é determinado pelos 2 primeiros caracteres do base64 da senha; truncar em 10 caracteres reduz ainda mais o espaço. Sem salt. Na prática, equivale a texto puro | SEC-003 / CR-002 |
| HIGH | `AppManager` com múltiplas responsabilidades | Abre a conexão, cria 5 tabelas, semeia dados, declara 3 rotas, decide a aprovação do pagamento e executa 11 queries. Nada é testável em isolamento | ARC-001 |
| LOW | Funções enormes, com muitos níveis de aninhamento | Aqui a leitura manual subestimou: **não é questão de estilo**. Os contadores manuais (`pending--; if (pending === 0)`) são uma máquina de estados escrita à mão, e ela tem bugs reais — curso sem matrículas trava a resposta, erro em um ramo faz `res.json` ser chamado duas vezes | ARC-011 (HIGH) |

A skill acrescentou: **número de cartão e chave do gateway impressos no log** a
cada checkout (violação de PCI-DSS, confirmada na execução), **checkout sem
transação** (matrícula gravada sem pagamento), **exclusão de usuário deixando
matrículas e pagamentos órfãos** — a própria resposta admitia isso —, **senha
nunca verificada** para usuário existente, e **relatório financeiro sem
autenticação** expondo receita e nomes de alunos.

### Projeto 3 — `task-manager-api` (Python/Flask, camadas parciais)

| Severidade | Problema | Por que importa | Regra da skill |
|---|---|---|---|
| CRITICAL | Regras de negócio na camada de rotas | "Tarefa atrasada" está escrita à mão em **cinco** lugares, com três níveis de `if` aninhados em cada — e o model já tem `is_overdue()`, que nunca é chamado. As cópias já divergem | ARC-004 |
| CRITICAL | Rotas acessando o banco diretamente | 50 consultas dentro de `routes/`. A lógica de dados só existe dentro de um handler HTTP | ARC-003 |
| HIGH | Routes não passam por controllers | `routes/` tem o nome de camada de apresentação sem ser uma: 300 linhas que validam, consultam, calculam e formatam. O nome da pasta esconde o problema em vez de expô-lo | ARC-002 / ARC-007 |
| MEDIUM | Queries N+1 | `GET /tasks` faz 1 + 2N consultas; o relatório faz uma consulta por usuário dentro de um laço. Endpoint que passa com 10 registros e cai com 10 000 | PERF-001 |
| MEDIUM | Código duplicado | As mesmas validações existem em `create`, em `update`, em `utils/helpers.py` e no model — quatro cópias, duas delas nunca executadas | QLT-001 / QLT-007 |
| LOW | Imports não utilizados | Sugere dependências que não existem e faz o leitor procurar usos que não há | QLT-004 |
| LOW | Métodos desnecessariamente complexos | `is_admin()` usa `if role == 'admin': return True else: return False` — 5 linhas para o que cabe em 1 | QLT-002 |
| LOW | Funções enormes com muito aninhamento | `create_task` tem 70 linhas; `summary_report`, 90 | QLT-002 |
| LOW | Problemas de legibilidade | `type(x) == list` rejeita subclasses silenciosamente; variáveis de uma letra em laços de 40 linhas | QLT-003 |

A skill acrescentou: **MD5 sem salt** para senha, **o hash saindo na resposta** de
quatro endpoints (fazer login devolve o hash da própria conta; `GET /users/<id>`
devolve o de qualquer outra), **`db.create_all()` rodando no import**,
**autenticação simulada** (`fake-jwt-token-`) e as duas deprecations confirmadas
em runtime: `datetime.utcnow()` (18 ocorrências) e `Query.get()` (16).

---

## B) Construção da Skill

### Estrutura

```
.claude/skills/refactor-arch/
├── SKILL.md                          o processo: 3 fases, ordem, critérios de parada
└── references/
    ├── project-analysis.md           Fase 1 — heurísticas de detecção e baseline
    ├── antipattern-catalog.md        Fase 2 — 26 anti-patterns com sinais e severidade
    ├── deprecated-apis.md            Fase 2 — 30 APIs deprecated, detecção em 3 camadas
    ├── report-template.md            Fase 2 — formato do relatório
    ├── mvc-guidelines.md             Fase 3 — responsabilidades por camada
    └── refactoring-playbook.md       Fase 3 — 23 transformações antes/depois
```

**`SKILL.md` é o processo; os `references/` são o conhecimento.** O SKILL.md cabe
em uma leitura e diz o que fazer, em que ordem e quando parar. Os arquivos de
referência são carregados sob demanda — o catálogo de anti-patterns só entra em
contexto na Fase 2, o playbook só na Fase 3. Carregar os seis de uma vez
queimaria contexto que a auditoria precisa para ler o código de verdade.

### Decisões que mais afetaram o resultado

**Três fases, com parada obrigatória entre a 2 e a 3.** As três erram de formas
diferentes: a análise erra por suposição, a auditoria por alucinação, a
refatoração por escopo. Separá-las dá ao humano um ponto de intervenção antes de
qualquer arquivo ser tocado — e o relatório da Fase 2 tem valor mesmo que a
Fase 3 nunca rode.

**Baseline de comportamento na Fase 1.** Antes de qualquer alteração, a skill
captura a lista de rotas e as respostas reais. Sem isso, "a aplicação continua
funcionando" é uma frase sem lastro. Foi essa baseline que permitiu afirmar
"23/24 respostas idênticas" em vez de "parece que está tudo certo".

**Regra dura: finding sem `arquivo:linha` não entra no relatório.** É o que
separa auditoria de opinião. Se o modelo "sabe" que o problema existe mas não
achou onde, o que ele tem é uma suspeita — e o lugar dela é a seção "Fora do
escopo do catálogo", não a lista de findings.

**Deduplicação por causa raiz.** Dez `try/except` idênticos são **um** finding com
dez ocorrências. Inflar a contagem esconde o que importa e faz o relatório perder
credibilidade justamente com quem sabe ler código.

**Explicar o porquê, não só o quê.** Cada regra do catálogo tem um campo de
impacto concreto, e o playbook explica a razão da transformação. Isso importa
porque a skill precisa **decidir**, não seguir receita: no projeto 2 ela
identificou corretamente que o padrão "conexão por escopo" não se aplica a um
banco `:memory:` (cada conexão nova seria um banco vazio) e corrigiu o que estava
de fato errado — a conexão criada dentro da God Class e nunca fechada.

### Catálogo: por que estes anti-patterns

26 regras em quatro famílias, todas ancoradas em algo observado nos três
projetos — nada de regra teórica que nunca dispara.

- **SEC (7)** — segredos hardcoded, SQL Injection, senha sem hash, dado sensível
  na resposta, endpoint admin aberto, RNG fraco, auth simulada. Segurança lidera
  porque é o único tipo de problema em que o custo do erro não é do time, é do
  usuário final.
- **ARC (12)** — God Class, rota fora do roteamento, apresentação acessando
  dados, regra no controller, estado global, ausência de DI, camada errada,
  bootstrap acumulado, erro não centralizado, recurso não liberado, callback
  hell, escrita sem transação. É o núcleo do MVC.
- **PERF (3)** — N+1, trabalho redundante, agregação em memória. Três padrões que
  cobriram todos os gargalos reais encontrados.
- **QLT (8)** — duplicação, função longa, nomes, código morto, magic numbers,
  exceção silenciada, validação inconsistente, `print` como log.

Mais a família **DEP**, em arquivo próprio, com uma regra que vale por si: *nenhum
finding de deprecation sem versão confirmada no lockfile*. Reportar deprecation
de memória é a forma mais rápida de o relatório inteiro perder credibilidade — e
o modelo tem exatamente essa tendência. Por isso o procedimento é em três
camadas, sendo a segunda (warning de runtime) a que vence em caso de conflito.

### Como garanti o agnosticismo de tecnologia

Quatro escolhas concretas, testadas nos três projetos:

1. **O anti-pattern é definido pelo sinal estrutural, não pela sintaxe.**
   "Controller acessando o banco" é *SQL ou ORM dentro de um arquivo que registra
   rotas* — vale para `cursor.execute` em `@app.route`, `this.db.get` em
   `app.post`, ou `session.createQuery` em `@RestController`. Os regexes do
   catálogo são atalhos por ecossistema, e a skill é instruída a traduzi-los
   quando a stack não estiver coberta.
2. **Detecção por manifesto, não por contagem de extensões.** `requirements.txt`,
   `package.json`, `pom.xml`, `go.mod`, `Cargo.toml` — a presença do arquivo é o
   sinal, e o lockfile é a autoridade sobre a versão.
3. **O playbook mostra a transformação em duas linguagens.** P3 (hash de senha) e
   P16 (callback hell) trazem Python e JavaScript lado a lado, para que o modelo
   generalize o movimento em vez de decorar a sintaxe.
4. **As guidelines impõem responsabilidades, não uma árvore de pastas.** O
   critério que resolve a maioria dos casos é uma pergunta —
   *"isso sobrevive à troca de HTTP por CLI ou fila?"* — e não uma tabela de
   diretórios. `src/` é natural em Node e opcional em Python; a regra "model
   nunca conhece `request`" vale nas duas.

### Desafios encontrados

**O projeto 3 era o mais perigoso, não o mais fácil.** A intuição diz que um
projeto com `models/` e `routes/` já está meio caminho andado. É o contrário: as
pastas certas dão a impressão de que o código está no lugar certo, e a auditoria
superficial passa batido. Resolvi colocando isso explicitamente na Fase 1
("verifique o conteúdo, não o nome do diretório") e classificando o ponto de
partida em três níveis, cada um com uma Fase 3 diferente. Em projeto parcialmente
organizado a instrução é preservar nomes de arquivo, de blueprint e de rota:
diff menor é diff revisável.

**Refatoração honesta quebra contrato — e isso precisa ser dito.** Remover
`password` da resposta, exigir token no endpoint administrativo e apagar
registros em cascata são mudanças observáveis. A tentação é ou não fazer, ou
fazer e não mencionar. A skill exige uma seção "Breaking changes" no relatório e,
quando existe caminho suave, exige implementá-lo: por isso os três projetos
migram hash de senha no primeiro login em vez de invalidar a base.

**Um bug de refatoração escapou e foi pego pela validação.** No projeto 1, o
`@app.errorhandler(Exception)` capturava também as `HTTPException` do Werkzeug —
um 404 de rota inexistente virava 500. Só apareceu porque a verificação testava
`POST /admin/query` esperando 404. Isso mudou a skill: a Fase 3 passou a exigir
pelo menos um caso de erro na validação, e o playbook P14 ganhou o alerta sobre
a ordem de registro dos handlers. Foi a evidência mais útil de que validar de
verdade — e não declarar sucesso — muda o resultado.

**Escopo é a falha mais fácil de cometer.** A tentação de "já que estou aqui"
(adicionar JWT, paginação, testes) é forte e produz um diff impossível de
revisar. O SKILL.md declara isso como regra e o relatório final lista o que foi
deixado de fora **com justificativa** — como as 13 vulnerabilidades de dependência
do projeto 2, que exigiriam `npm audit fix --force` e devem ser uma tarefa com a
sua própria validação.

---

## C) Resultados

### Findings por severidade

| Projeto | CRITICAL | HIGH | MEDIUM | LOW | Total |
|---|---|---|---|---|---|
| 1 — code-smells-project | 8 | 7 | 4 | 4 | 23 |
| 2 — ecommerce-api-legacy | 5 | 9 | 5 | 4 | 23 |
| 3 — task-manager-api | 5 | 5 | 7 | 6 | 23 |
| **Total** | **18** | **21** | **16** | **14** | **69** |

Resolvidos: 18/18 CRITICAL, 20/21 HIGH, 15/16 MEDIUM, 12/14 LOW. Os cinco não
resolvidos estão justificados nos relatórios — o principal é a autenticação real
no projeto 3, que é funcionalidade nova e não refatoração.

### Antes e depois

**Projeto 1** — 4 arquivos / ~784 linhas → 29 arquivos / 969 linhas

```
antes                              depois
app.py         config + rotas +    app.py          entry point (44 linhas)
               banco + bootstrap   src/config/     settings.py, database.py
controllers.py validação + dados   src/models/     produto, usuario, pedido,
models.py      dados + regra +                     relatorio, admin
               formatação          src/controllers/ 6 controllers
database.py    conexão global +    src/views/      routes.py (6 blueprints)
               DDL + seed          src/middlewares/ errors.py, logging_config.py
                                   src/services/   notification_service.py
                                   scripts/        init_db.py, seed_db.py
```

**Projeto 2** — 3 arquivos / ~180 linhas → 18 arquivos / 655 linhas

```
antes                              depois
app.js         bootstrap           src/app.js       composition root + shutdown
AppManager.js  TUDO (141 linhas)   src/config/      settings.js, database.js
utils.js       config + cache +    src/models/      user, course, enrollment, report
               cripto caseira      src/controllers/ checkout, report, user
                                   src/views/       routes.js
                                   src/services/    paymentGateway.js
                                   src/middlewares/ errorHandler, adminAuth, logger
                                   src/utils/       password.js (scrypt)
                                   src/schema.js    src/seed.js
```

**Projeto 3** — 15 arquivos / ~969 linhas → 28 arquivos / 1048 linhas

```
antes                              depois
routes/  736 linhas fazendo tudo   routes/       52 linhas (só o mapa)
models/  schema + código morto     models/       schema + invariantes + consultas
services/ código morto com senha   controllers/  ← camada nova
utils/   validações não usadas     middlewares/  errors, logging
app.py   config + DDL no import    config/       settings.py
                                   scripts/      init_db.py
                                   (services/ e utils/helpers.py removidos)
```

O total de linhas do projeto 3 subiu 8% enquanto `routes/` caiu 93%. O código não
cresceu — ele saiu de onde estava concentrado.

### Checklist de validação

| Item | P1 | P2 | P3 |
|---|:--:|:--:|:--:|
| **Fase 1** | | | |
| Linguagem detectada corretamente | ✅ | ✅ | ✅ |
| Framework detectado corretamente | ✅ | ✅ | ✅ |
| Domínio descrito corretamente | ✅ | ✅ | ✅ |
| Nº de arquivos analisados condiz | ✅ | ✅ | ✅ |
| **Fase 2** | | | |
| Relatório segue o template | ✅ | ✅ | ✅ |
| Cada finding com arquivo e linhas | ✅ | ✅ | ✅ |
| Ordenado por severidade | ✅ | ✅ | ✅ |
| Mínimo de 5 findings | ✅ 23 | ✅ 23 | ✅ 23 |
| Detecção de APIs deprecated | ✅ | ✅ | ✅ |
| Pausa e pede confirmação | ✅ | ✅ | ✅ |
| **Fase 3** | | | |
| Estrutura de diretórios MVC | ✅ | ✅ | ✅ |
| Config extraída, sem hardcoded | ✅ | ✅ | ✅ |
| Models abstraindo dados | ✅ | ✅ | ✅ |
| Views/Routes separadas | ✅ | ✅ | ✅ |
| Controllers concentram o fluxo | ✅ | ✅ | ✅ |
| Error handling centralizado | ✅ | ✅ | ✅ |
| Entry point claro | ✅ | ✅ | ✅ |
| Aplicação inicia sem erros | ✅ | ✅ | ✅ |
| Endpoints originais respondem | ✅ 24/24 | ✅ 8/8 | ✅ 33/33 |

### Execução real

Todos os números abaixo vêm de servidores HTTP de verdade, com as respostas
comparadas contra a baseline capturada antes de qualquer alteração.

**Projeto 1** — 24 casos, 23 com corpo idêntico. A única diferença é o `/health`,
que era o breaking change previsto:

```
=== DIFF baseline vs refatorado ===
- 200 GET /health {ambiente, counts, database, db_path, debug, secret_key, status, versao}
+ 200 GET /health {counts, database, status}
```

```
PASS  SEC-002 login imune a SQL Injection             status=401
PASS  SEC-002 busca imune a SQL Injection             status=200 total=0
PASS  SEC-004 /usuarios sem campo senha               campos=[criado_em,email,id,nome,tipo]
PASS  SEC-004 /health sem secret_key/db_path/debug    chaves=[counts,database,status]
PASS  SEC-005 POST /admin/query removido (404)        status=404
PASS  SEC-005 /admin/reset-db exige token             status=401
PASS  SEC-003 login funciona com senha hasheada       criar=201 ok=200 errada=401
PASS  ARC-012 estoque insuficiente é recusado         status=400
8/8 verificações passaram
```

Antes da refatoração, `POST /login` com
`{"email": "a' OR '1'='1' --", "senha": "x"}` autenticava como o primeiro usuário
da tabela. Depois, 401.

**Projeto 2** — 8 casos, todos com o mesmo status; 7 com corpo idêntico (o
`DELETE` mudou a mensagem, breaking change previsto):

```
PASS  SEC-005 relatório sem token é recusado          status=401
PASS  SEC-005 relatório com token errado é recusado   status=401
PASS  SEC-005 relatório com token correto responde    status=200
PASS  SEC-003 checkout cria usuário com senha hasheada status=200
PASS  QLT-007 usuário novo sem senha é recusado       status=400
PASS  ARC-012 exclusão remove matrículas junto        alunos 3 -> 2
PASS  ARC-012 relatório sem registros órfãos          unknown=false
PASS  ARC-012 DELETE de usuário inexistente → 404     status=404
PASS  ARC-009 rota inexistente devolve 404 (não 500)  status=404
9/9 verificações passaram
```

Log antes: `Processando cartão 4111222233334444 na chave pk_live_1234567890abcdef`.
Log depois: `Processando pagamento de 497 no cartão final 4444`.

**Projeto 3** — 33 casos, todos com o mesmo status; 30 com corpo idêntico (os 3
restantes perderam o campo `password`). Aqui a validação usou contagem real de
SQL, via evento do SQLAlchemy:

```
PASS  SEC-004 nenhuma resposta contém password        vazamentos=nenhum
PASS  SEC-003 hash não é MD5 (tem salt e esquema)     scrypt:32768:8:1$D2wbwQu...
PASS  SEC-003 hash MD5 legado valida e migra no login status=200 migrou=True
PASS  PERF-001 GET /tasks não escala com nº de tasks  3 queries p/ 10 tasks (antes 1+2N)
PASS  PERF-001 GET /users não escala com nº de users  2 queries p/ 4 users (antes 1+N)
PASS  PERF-001/003 /reports/summary com nº fixo       10 queries (antes 12 counts +
                                                      tabela inteira + 1 por usuário)
PASS  PERF-003 /tasks/stats agrega no banco           2 queries (antes 5 counts + all())
PASS  ARC-012 exclusão remove tasks em cascata        tasks 10 -> 7, órfãs=0
PASS  ARC-004 'atrasada' tem uma definição só         model=2 listagem=2 stats=2
13/13 verificações passaram

Deprecation/Legacy warnings durante toda a execução: 0
```

A contagem de queries é a evidência que mais vale: ela **mede** o N+1 em vez de
afirmar que ele sumiu, e continuaria válida se alguém o reintroduzisse.

### Como a skill se comportou em stacks diferentes

**O que funcionou igual nas três.** A Fase 1 acertou linguagem, framework, versão
e domínio nos três projetos sem ajuda. A Fase 2 reencontrou sozinha todos os
problemas da análise manual e acrescentou, em cada projeto, ao menos um CRITICAL
que a leitura humana não tinha isolado. A separação de camadas foi idêntica no
conceito, apesar de Python e JavaScript.

**O que mudou por stack.** Em Python, o trabalho pesado foi tirar SQL das camadas
erradas e dar ciclo de vida à conexão. Em Node, foi transformar controle manual
de concorrência em `async/await` — e essa conversão, sozinha, apagou o N+1 do
relatório financeiro, porque a query com `JOIN` só ficou natural depois que o
código deixou de ser aninhado. Foi o caso mais claro de um problema estrutural
escondendo um problema de performance.

**Onde a skill precisou julgar em vez de seguir a receita.** No projeto 2, o
playbook pedia conexão por escopo; com banco `:memory:`, isso quebraria a
aplicação (cada conexão nova é um banco vazio). A skill aplicou a intenção da
regra — tirar a conexão de dentro da God Class, injetá-la e fechá-la no
encerramento — e registrou o desvio no relatório. Um catálogo de regras rígidas
teria produzido código quebrado com aparência de correto.

**Onde o resultado surpreendeu.** O projeto 3, que parecia o mais organizado, foi
o que rendeu mais achados de MEDIUM/LOW e o que teve o maior efeito de
reestruturação: `routes/` caiu 93%. Pastas com nome certo escondem melhor do que
um monolito assumido.

---

## D) Como Executar

### Pré-requisitos

- [Claude Code](https://claude.com/claude-code) instalado e autenticado
- Python 3.11+ (projetos 1 e 3) e Node.js 18+ (projeto 2)

A skill já está em `.claude/skills/refactor-arch/` dentro dos três projetos. Para
usá-la em outro projeto, copie essa pasta para a raiz dele.

### Rodar a skill

```bash
cd code-smells-project     # ou ecommerce-api-legacy, ou task-manager-api
claude "/refactor-arch"
```

A Fase 2 pausa e pede confirmação antes de modificar qualquer arquivo. Responda
`n` para ficar só com o relatório de auditoria.

### Subir os projetos refatorados

```bash
# Projeto 1 — http://127.0.0.1:5000
cd code-smells-project
python -m venv .venv && .venv/Scripts/activate     # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m scripts.init_db && python -m scripts.seed_db
python app.py

# Projeto 2 — http://127.0.0.1:3000
cd ecommerce-api-legacy
npm install
cp .env.example .env
npm start

# Projeto 3 — http://127.0.0.1:5000
cd task-manager-api
python -m venv .venv && .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
python -m scripts.init_db && python seed.py
python app.py
```

### Validar que a refatoração funcionou

```bash
# Projeto 1 — deve responder 200 com {status, database, counts} e SEM secret_key
curl -s http://127.0.0.1:5000/health

# Projeto 1 — SQL Injection no login deve devolver 401 (antes devolvia 200)
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:5000/login \
  -H "Content-Type: application/json" \
  -d '{"email": "a'"'"' OR '"'"'1'"'"'='"'"'1'"'"' --", "senha": "x"}'

# Projeto 1 — endpoint de SQL arbitrário deve ter sumido (404)
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://127.0.0.1:5000/admin/query \
  -H "Content-Type: application/json" -d '{"sql": "SELECT 1"}'

# Projeto 2 — relatório financeiro deve exigir token (401 sem, 200 com)
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3000/api/admin/financial-report
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:3000/api/admin/financial-report \
  -H "X-Admin-Token: dev-only-insecure-admin_token"

# Projeto 3 — nenhuma resposta pode conter o campo password
curl -s http://127.0.0.1:5000/users/1 | grep -c password    # deve imprimir 0

# Projeto 3 — login continua funcionando com as senhas do seed
curl -s -X POST http://127.0.0.1:5000/login -H "Content-Type: application/json" \
  -d '{"email": "joao@email.com", "password": "1234"}'
```

Cada relatório em `reports/` traz, na seção **Validation**, a saída completa da
execução real: o diff endpoint a endpoint contra a baseline, as verificações de
finding e a varredura residual do catálogo sobre o código refatorado.

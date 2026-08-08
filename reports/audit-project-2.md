```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      JavaScript (Node.js 22.23.2, CommonJS)
Framework:     Express 4.22.1 (declarado ^4.18.2)
Dependencies:  sqlite3 5.1.7
Domain:        LMS / plataforma de cursos (users, courses, enrollments,
               payments, audit_logs) com fluxo de checkout
Architecture:  Monolítica — 1 classe "AppManager" concentra banco, schema,
               seed, rotas, regra de negócio e resposta HTTP
Source files:  3 files analyzed (~180 linhas)
DB tables:     users, courses, enrollments, payments, audit_logs (SQLite :memory:)
Entry point:   src/app.js
Routes:        3 endpoints mapped
================================
```

**Baseline de comportamento capturada antes de qualquer alteração:**

| Método | Rota | Cenário | Status | Corpo |
|---|---|---|---|---|
| POST | `/api/checkout` | cartão `4…`, curso ativo | 200 | `{msg, enrollment_id}` |
| POST | `/api/checkout` | cartão `5…` | 400 | texto `Pagamento recusado` |
| POST | `/api/checkout` | curso inexistente | 404 | texto `Curso não encontrado` |
| POST | `/api/checkout` | campos faltando | 400 | texto `Bad Request` |
| GET | `/api/admin/financial-report` | — | 200 | `[{course, revenue, students[]}]` |
| DELETE | `/api/users/:id` | — | 200 | texto |

```
================================
ARCHITECTURE AUDIT REPORT
================================
Project: ecommerce-api-legacy
Stack:   Node.js 22 + Express 4.22.1 + sqlite3 5.1.7 (:memory:)
Files:   3 analyzed | ~180 lines of code
Date:    2026-08-08
```

## Summary

**CRITICAL: 5 | HIGH: 9 | MEDIUM: 5 | LOW: 4 — Total: 23 findings**

## Arquitetura atual

| Arquivo | Linhas | Responsabilidades acumuladas |
|---|---|---|
| `src/app.js` | 14 | bootstrap, registro de middleware, listen |
| `src/AppManager.js` | 141 | conexão, DDL, seed, roteamento, validação, regra de negócio, acesso a dados, formatação |
| `src/utils.js` | 25 | configuração, cache global, criptografia, estado mutável exportado |

Não existe camada de models, controllers, views, config ou middlewares. O nome
`AppManager` é literal: ele gerencia o app inteiro.

## Findings

### [CRITICAL] Credenciais de produção hardcoded
File: `src/utils.js:1-7`
Rule: SEC-001
Description: o objeto `config` traz `dbUser: "admin_master"`,
`dbPass: "senha_super_secreta_prod_123"`,
`paymentGatewayKey: "pk_live_1234567890abcdef"`, `smtpUser` e `port` como
literais. O prefixo `pk_live_` indica chave de gateway de **produção**.
Impact: as credenciais estão versionadas — qualquer pessoa com acesso ao
repositório (ou ao histórico, mesmo depois de removidas) tem a chave do gateway
de pagamento e a senha do banco de produção. Nada disso é revogado ao apagar o
arquivo.
Recommendation: mover tudo para variáveis de ambiente com `.env.example`
versionado (playbook P1) e **rotacionar a chave do gateway imediatamente** —
ela deve ser tratada como comprometida.

### [CRITICAL] Hash de senha caseiro e inseguro
File: `src/utils.js:17-23`
Rule: SEC-003 / CR-002
Description: `badCrypto()` concatena 10 000 vezes os 2 primeiros caracteres do
base64 da senha e devolve os 10 primeiros caracteres do resultado. Sem salt, sem
função de derivação, sem custo real.
Impact: o loop *parece* custo computacional, mas o resultado é totalmente
determinado pelos 2 primeiros caracteres do base64 da senha — o espaço de saída
tem poucos milhares de valores possíveis, e truncar em 10 caracteres o reduz
ainda mais. Como não há salt, senhas iguais geram hashes iguais. Uma GPU inverte
a base inteira em segundos; na prática é equivalente a guardar a senha em texto
puro com um passo a mais.
Recommendation: `crypto.scryptSync` da stdlib com salt aleatório por senha e
comparação com `timingSafeEqual` (playbook P3). Nunca criptografia artesanal.

### [CRITICAL] Número de cartão e chave do gateway impressos no log
File: `src/AppManager.js:45`
Rule: SEC-004
Description: `console.log(\`Processando cartão ${cc} na chave ${config.paymentGatewayKey}\`)`
grava o número completo do cartão e a chave `pk_live_` em stdout a cada checkout.
Confirmado na execução da baseline:
`Processando cartão 4111222233334444 na chave pk_live_1234567890abcdef`.
Impact: dado de cartão em log é violação direta de PCI-DSS. E qualquer sistema de
agregação de logs passa a ser um depósito de números de cartão e da chave de
produção, sem controle de retenção nem de acesso.
Recommendation: nunca logar o PAN completo nem segredo. No máximo os 4 últimos
dígitos, e a chave jamais (playbook P4 + QLT-008).

### [CRITICAL] God Class
File: `src/AppManager.js:4-139`
Rule: ARC-001
Description: a classe `AppManager` abre a conexão no construtor (`:7`), cria as
5 tabelas e insere os dados de exemplo em `initDb()` (`:10-23`) e, em
`setupRoutes()` (`:25-138`), declara as 3 rotas, valida entrada, decide a
aprovação do pagamento, executa 11 queries e monta as respostas.
Impact: não há nada testável em isolamento — exercitar a regra de aprovação de
pagamento exige subir Express e SQLite. Qualquer mudança em qualquer parte do
sistema toca este mesmo arquivo.
Recommendation: separar em config, models por entidade, controllers, views e
services (playbook P6).

### [CRITICAL] Roteamento acessando o banco diretamente
File: `src/AppManager.js:37-137`
Rule: ARC-003
Description: os três handlers montam e executam SQL dentro do próprio callback da
rota: `this.db.get`/`this.db.all`/`this.db.run` aparecem 11 vezes entre as linhas
37 e 137.
Impact: a lógica de dados fica presa ao ciclo da requisição — não pode ser reusada
por um job, uma CLI ou um teste. E cada rota reinventa as suas próprias consultas
sobre as mesmas tabelas.
Recommendation: mover todo acesso a dados para models injetados (playbook P8).
Occurrences: `src/AppManager.js:37, 40, 50, 54, 57, 69, 83, 92, 104, 106, 133`

### [HIGH] Bootstrap com múltiplas responsabilidades
File: `src/AppManager.js:10-23`
Rule: ARC-008
Description: `initDb()` executa os 5 `CREATE TABLE` e, na sequência, os 4
`INSERT` de dados de demonstração, no mesmo método e no mesmo caminho de
execução.
Impact: impossível criar o schema sem plantar dados de exemplo — incluindo o
usuário `leonan@fullcycle.com.br` com a senha `'123'` gravada sem hash algum
(`:18`). Em um banco persistente, esses dados chegariam a produção.
Recommendation: separar em `scripts/initDb.js` (schema) e `scripts/seedDb.js`
(dados de dev, com senha hasheada) (playbook P13).

### [HIGH] Callback hell com orquestração manual de concorrência
File: `src/AppManager.js:80-129`
Rule: ARC-011
Description: o relatório financeiro aninha 5 níveis de callbacks e controla o
término com dois contadores manuais (`coursesPending`, `enrPending`),
decrementados dentro dos callbacks mais internos. O checkout (`:28-78`) tem
estrutura equivalente, com 6 níveis.
Impact: não é questão de estilo, são bugs de concorrência reais. Se um curso não
tiver matrículas, `enrollments.length` é 0 e o bloco de decremento correto não é
alcançado pelo caminho esperado; se qualquer query falhar, os outros ramos
continuam e `res.json` pode ser chamado duas vezes — o que derruba a requisição
com `ERR_HTTP_HEADERS_SENT`. A ordem dos itens no relatório também é
indeterminada.
Recommendation: prometificar o driver uma vez e reescrever linear com
`async/await` (playbook P16).

### [HIGH] Checkout sem transação
File: `src/AppManager.js:50-63`
Rule: ARC-012
Description: matrícula, pagamento e log de auditoria são três `INSERT`
independentes, aninhados por callback, sem `BEGIN`/`COMMIT`/`ROLLBACK`.
Impact: falha no `INSERT` de `payments` deixa a matrícula gravada sem pagamento —
o aluno fica matriculado de graça e o relatório financeiro nunca fecha. Não há
caminho de compensação.
Recommendation: envolver o fluxo em uma transação explícita (playbook P17).

### [HIGH] Exclusão de usuário deixa registros órfãos
File: `src/AppManager.js:131-137`
Rule: ARC-012
Description: `DELETE /api/users/:id` apaga apenas a linha de `users`. Matrículas e
pagamentos que a referenciam permanecem. A própria resposta admite o problema:
`"Usuário deletado, mas as matrículas e pagamentos ficaram sujos no banco."`
Impact: o relatório financeiro passa a exibir `student: 'Unknown'` para receita
real, e a base acumula registros que não podem mais ser atribuídos a ninguém —
corrupção silenciosa que só aparece quando o número não bate.
Recommendation: apagar em cascata dentro de uma transação, ou recusar a exclusão
enquanto houver dependentes. Escolher é obrigatório (playbook P17).

### [HIGH] Senha nunca é verificada no checkout
File: `src/AppManager.js:66-75`
Rule: SEC-007
Description: quando o e-mail já existe, o fluxo chama `processPaymentAndEnroll`
direto (`:74`), sem comparar a senha recebida com a armazenada. O parâmetro `p`
só é usado na criação de um usuário novo (`:68`).
Impact: qualquer pessoa que saiba o e-mail de um aluno cria matrículas e
pagamentos em nome dele. O campo de senha na API dá aparência de autenticação
onde não existe nenhuma.
Recommendation: verificar a senha do usuário existente antes de prosseguir, ou
retirar o campo do contrato e assumir o fluxo como anônimo — o meio-termo atual
é o pior dos dois.

### [HIGH] Endpoint administrativo sem autenticação
File: `src/AppManager.js:80`
Rule: SEC-005
Description: `GET /api/admin/financial-report` expõe receita por curso e a lista
nominal de alunos pagantes, sem qualquer verificação de identidade.
Impact: dado financeiro e pessoal (nome do aluno e valor pago) acessível a
qualquer requisição anônima que conheça a URL.
Recommendation: exigir token administrativo em middleware (playbook P5).

### [HIGH] Regra de aprovação de pagamento dentro do handler
File: `src/AppManager.js:46`
Rule: ARC-004
Description: `let status = cc.startsWith("4") ? "PAID" : "DENIED"` decide a
aprovação do pagamento dentro do callback da rota.
Impact: a regra que define se há receita ou não está a três níveis de callback de
distância, impossível de testar sem HTTP e sem ponto de substituição por um
gateway real. Trocar de provedor exigiria editar o handler.
Recommendation: extrair para um service `PaymentGateway` com interface própria,
injetado no controller (playbook P9 e P12).

### [HIGH] Estado global mutável
File: `src/utils.js:9-10`
Rule: ARC-005
Description: `let globalCache = {}` e `let totalRevenue = 0` são módulo-globais
exportados. `logAndCache()` (`:12-15`) escreve em `globalCache` sem TTL, sem
limite de tamanho e sem invalidação.
Impact: o cache cresce indefinidamente enquanto o processo viver — vazamento de
memória proporcional ao número de checkouts. O estado é compartilhado por todas
as requisições e sobrevive entre testes, contaminando-os.
Recommendation: cache como dependência injetada com política explícita, ou
remoção (playbook P10).

### [HIGH] Ausência de injeção de dependência
File: `src/AppManager.js:7`
Rule: ARC-006
Description: `this.db = new sqlite3.Database(':memory:')` instancia a dependência
dentro do construtor, com o caminho do banco fixo no código. `utils.js` é
importado diretamente por quem precisa de config e cripto.
Impact: não existe ponto de substituição — testar exige o banco real, e apontar
para outro arquivo/instância exige editar a classe. A conexão também nunca é
fechada.
Recommendation: receber `Database` e `Settings` por construtor, montados no
composition root (playbook P11).

### [MEDIUM] Query N+1 no relatório financeiro
File: `src/AppManager.js:83-106`
Rule: PERF-001
Description: uma consulta lista os cursos; para cada curso, uma consulta lista as
matrículas; para cada matrícula, duas consultas buscam o usuário e o pagamento.
Impact: com 20 cursos e 50 matrículas cada, são 1 + 20 + 2000 = 2021 consultas
para montar um relatório que cabe em uma query com `JOIN`.
Recommendation: uma consulta com `LEFT JOIN` entre `enrollments`, `users` e
`payments`, agrupada em memória (playbook P18).

### [MEDIUM] Erros de banco ignorados nos callbacks
File: `src/AppManager.js:92`
Rule: QLT-006
Description: vários callbacks recebem `err` e nunca o consultam:
`(err, enrollments) =>` em `:92`, `(err, user) =>` em `:104`,
`(err, payment) =>` em `:106`, `(err) =>` em `:57` e `:133`.
Impact: uma falha de banco vira silenciosamente um resultado vazio ou uma resposta
200 mentirosa. Em `:92`, se `enrollments` vier `undefined`, o acesso a
`.length` derruba o processo.
Recommendation: propagar o erro para o middleware central de erro.
Occurrences: `src/AppManager.js:57, 92, 104, 106, 133`

### [MEDIUM] Tratamento de erro ad-hoc, sem middleware
File: `src/AppManager.js:41`
Rule: ARC-009
Description: cada callback decide sozinho o formato da falha:
`res.status(500).send("Erro DB")`, `"Erro Matrícula"`, `"Erro Pagamento"`,
`"Erro ao criar usuário"`. Não existe middleware de erro no Express.
Impact: não há contrato de erro — o cliente recebe ora JSON, ora texto puro, com
mensagens que não permitem distinguir causa. Uma exceção síncrona não capturada
derruba a resposta sem nenhum tratamento.
Recommendation: middleware de erro `(err, req, res, next)` registrado por último
(playbook P14).
Occurrences: `src/AppManager.js:38, 41, 51, 55, 70, 84`

### [MEDIUM] Validação de entrada incompleta
File: `src/AppManager.js:35`
Rule: QLT-007
Description: `if (!u || !e || !cid || !cc)` checa apenas presença. Não há
validação de formato de e-mail, de tipo de `c_id`, nem do formato do cartão — e
`p` (senha) não é validado nem exigido, embora seja usado para criar o usuário.
Impact: `c_id` como string ou objeto chega direto ao SQL; usuários são criados com
a senha literal `"123456"` quando `p` vem vazio (`:68`), plantando uma
credencial conhecida.
Recommendation: validação explícita no controller, antes de qualquer acesso a
dados (playbook P20/P23).

### [MEDIUM] Dependências com vulnerabilidades conhecidas
File: `package.json:9-12`
Rule: DEP / npm audit
Evidence: tooling (`npm audit`)
Description: `npm audit` reporta **13 vulnerabilidades (1 critical, 7 high,
3 moderate, 2 low)** na árvore instalada.
Impact: `tar` (critical) e `node-gyp`/`cacache`/`make-fetch-happen`/`ip-address`
(high) entram pela cadeia de build do `sqlite3`; `path-to-regexp` (high, ReDoS) e
`qs` (moderate, DoS) entram por `express`.
Recommendation: `npm audit fix` como tarefa separada. Não foi executado nesta
refatoração de propósito: misturar bump de dependência com reestruturação faria
a validação final deixar de isolar a causa de qualquer quebra.

```
tar                   critical   node-gyp → cacache → tar
node-gyp              high       sqlite3
cacache               high       make-fetch-happen
ip-address            high       socks-proxy-agent
brace-expansion       high       minimatch
path-to-regexp        high       express (ReDoS)
qs                    moderate   express (DoS)
body-parser           moderate   qs
```

### [LOW] Nomes de variável e de campo não descritivos
File: `src/AppManager.js:29-33`
Rule: QLT-003
Description: `u`, `e`, `p`, `cid`, `cc` como variáveis do fluxo de checkout, e
`usr`, `eml`, `pwd`, `c_id`, `card` como nomes dos campos da API. `const self = this`
(`:26`) convive com arrow functions que já preservam `this`.
Impact: é preciso ler a implementação inteira para saber o que cada letra guarda.
Os nomes de campo, porém, são **contrato público**: renomeá-los quebraria todo
cliente existente (o próprio `api.http` do repositório os usa).
Recommendation: desestruturar com renomeação na entrada do controller, mantendo
os nomes originais na fronteira da API (playbook P22). Não alterar o contrato.

### [LOW] Código morto
File: `src/utils.js:10`
Rule: QLT-004
Description: `totalRevenue` é declarado, exportado (`:25`) e nunca recebe
atribuição em lugar nenhum — sempre vale 0. `smtpUser` está em `config` mas não
há envio de e-mail no projeto.
Impact: sugere uma funcionalidade de acumulação de receita que não existe; quem
importar o valor recebe 0 achando que é um total real.
Recommendation: remover.

### [LOW] Funções longas com aninhamento excessivo
File: `src/AppManager.js:28-78`
Rule: QLT-002
Description: o handler de checkout tem 51 linhas e 6 níveis de indentação; o de
relatório tem 50 linhas e 5 níveis. `setupRoutes()` tem 114 linhas.
Impact: nenhuma das duas cabe na tela nem na cabeça de quem lê; o fluxo de
sucesso e os 6 caminhos de erro se entrelaçam.
Recommendation: `async/await` e extração por fase (playbook P16 e P21).

### [LOW] `console.log` como logging
File: `src/utils.js:13`
Rule: QLT-008
Description: `console.log` em `logAndCache` e em `AppManager.js:45`, sem nível,
timestamp ou destino configurável.
Impact: além de não ser controlável, é por esse caminho que o número do cartão
vaza (ver SEC-004).
Recommendation: logger com nível vindo da config.

## Deprecated APIs

Camadas 1 e 2 executadas. Camada 3 não foi necessária.

```
node --pending-deprecation --trace-deprecation  →  0 DeprecationWarning
```

| Regra | Resultado |
|---|---|
| ND-001 `new Buffer()` | não ocorre — o código usa `Buffer.from` (`utils.js:20`) |
| ND-002 `url.parse()` | não ocorre |
| ND-003 `crypto.createCipher()` | não ocorre |
| ND-004 `fs.exists()` / ND-005 `util.isArray` | não ocorrem |
| EX-001 `body-parser` avulso | não é finding: o código usa `express.json()`; `body-parser` só aparece como dependência transitiva do Express |
| EX-002/EX-003 `res.send(status, body)` | não ocorrem — Express 4.22.1 |
| EX-004 `req.param()` / EX-005 `app.del()` | não ocorrem |
| **CR-002 hash caseiro** | **CONFIRMADO — `utils.js:17-23` (ver SEC-003)** |
| **npm audit** | **CONFIRMADO — 13 vulnerabilidades (ver finding MEDIUM)** |

## Fora do escopo do catálogo

Nenhum item `UNVERIFIED`.

## Estrutura alvo proposta

```
ecommerce-api-legacy/
├── src/
│   ├── config/
│   │   ├── settings.js         # env vars; sem literais de segredo
│   │   └── database.js         # driver prometificado + transação + close()
│   ├── models/
│   │   ├── userModel.js
│   │   ├── courseModel.js
│   │   ├── enrollmentModel.js
│   │   └── reportModel.js      # relatório em 2 queries, sem N+1
│   ├── controllers/
│   │   ├── checkoutController.js
│   │   ├── reportController.js
│   │   └── userController.js
│   ├── views/
│   │   └── routes.js           # mapa de rotas
│   ├── services/
│   │   └── paymentGateway.js   # regra de aprovação, isolada e substituível
│   ├── middlewares/
│   │   ├── errorHandler.js
│   │   └── adminAuth.js
│   ├── utils/
│   │   └── password.js         # scrypt com salt
│   ├── schema.js               # DDL
│   ├── seed.js                 # dados de dev, com senha hasheada
│   └── app.js                  # composition root
├── .env.example
└── api.http
```

## Breaking changes previstos

1. **`GET /api/admin/financial-report` passa a exigir** o header `X-Admin-Token`.
   Sem ele, 401. O corpo de sucesso é idêntico ao atual.
2. **`DELETE /api/users/:id` muda a mensagem** de resposta: passa a apagar
   matrículas e pagamentos na mesma transação, então a frase que admitia deixar
   registros sujos deixa de ser verdadeira. Continua 200 e texto.
3. **Senhas passam a ser hasheadas com scrypt.** Como o banco é `:memory:` e é
   recriado a cada boot, não há base legada para migrar.
4. **O log deixa de conter** o número do cartão e a chave do gateway. Passa a
   registrar apenas os 4 últimos dígitos.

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
ecommerce-api-legacy/           18 arquivos .js | 655 linhas (antes: 3 | ~180)
├── .env.example
└── src/
    ├── app.js                  composition root + shutdown com close()
    ├── schema.js               DDL, com FK ON DELETE CASCADE
    ├── seed.js                 dados de dev, senha hasheada
    ├── config/
    │   ├── settings.js         env vars; segredo obrigatório em produção
    │   └── database.js         all/get/run/exec prometificados + transaction()
    ├── models/
    │   ├── userModel.js        create com hash, delete em cascata transacional
    │   ├── courseModel.js
    │   ├── enrollmentModel.js  matrícula + pagamento + auditoria em 1 transação
    │   └── reportModel.js      relatório em 2 queries (era 1 + N + 2M)
    ├── controllers/            checkout, report, user
    ├── views/routes.js         3 rotas, registro único
    ├── services/
    │   └── paymentGateway.js   regra de aprovação isolada; log sem PAN nem chave
    ├── middlewares/
    │   ├── errorHandler.js     AppError + asyncRoute + middleware de 4 args
    │   ├── adminAuth.js        token com comparação de tempo constante
    │   └── logger.js
    └── utils/password.js       scrypt com salt + timingSafeEqual
```

## Findings Resolved

| Severidade | Resolvidos | Observação |
|---|---|---|
| CRITICAL | 5/5 | — |
| HIGH | 9/9 | — |
| MEDIUM | 4/5 | vulnerabilidades de dependência não corrigidas (ver abaixo) |
| LOW | 4/4 | — |

**Não resolvido, por decisão explícita**

- **Dependências vulneráveis (13 pelo `npm audit`).** Não executei `npm audit fix`
  nesta etapa: `express` e `sqlite3` exigiriam `--force`, e misturar bump de
  dependência com reestruturação faria a validação deixar de isolar a causa de
  qualquer quebra. É uma tarefa própria, com a sua própria validação.

**Ajuste ao playbook durante a execução**

- O playbook (P10/P15) pede conexão por escopo, criada e fechada por requisição.
  Aqui isso **não** se aplica: o banco padrão é `:memory:`, onde cada conexão
  nova seria um banco vazio diferente. O que foi corrigido é o que realmente
  estava errado — a conexão deixou de ser criada dentro do construtor da God
  Class (passou a ser injetada pelo composition root) e passou a ser fechada no
  `SIGINT`/`SIGTERM`. É o tipo de caso em que seguir o padrão ao pé da letra
  quebraria a aplicação.

## Breaking Changes

1. `GET /api/admin/financial-report` exige o header `X-Admin-Token`. Sem ele,
   401. O corpo de sucesso é idêntico ao anterior.
2. `DELETE /api/users/:id` apaga matrículas e pagamentos na mesma transação; a
   mensagem deixou de dizer que os registros ficaram sujos no banco.
3. `DELETE /api/users/:id` com id inexistente devolve 404 (antes: 200).
4. `POST /api/checkout` sem `pwd` para um usuário novo devolve 400. Antes, a
   senha ausente virava silenciosamente a literal `"123456"`.
5. Senhas passam a usar `scrypt` com salt.
6. Os logs deixaram de conter o PAN completo e a chave do gateway.

## Validation

Executado de verdade, com servidor real em `http://127.0.0.1:3000`.

```
✓ Application boots without errors
✓ 8/8 casos de requisição respondem com o mesmo status do baseline
✓ 7/8 com corpo idêntico; 1 alterado deliberadamente
  (mensagem do DELETE, breaking change #2)
✓ Deprecation warnings no boot: 0 → 0
```

Verificação dos findings, com o servidor no ar:

```
PASS  SEC-005 relatório sem token é recusado               status=401
PASS  SEC-005 relatório com token errado é recusado        status=401
PASS  SEC-005 relatório com token correto responde         status=200
PASS  SEC-003 checkout cria usuário com senha hasheada     status=200
PASS  QLT-007 usuário novo sem senha é recusado            status=400
PASS  ARC-012 exclusão remove matrículas junto             alunos 3 -> 2
PASS  ARC-012 relatório sem registros órfãos (Unknown)     unknown=false
PASS  ARC-012 DELETE de usuário inexistente devolve 404    status=404
PASS  ARC-009 rota inexistente devolve 404 (não 500)       status=404

9/9 verificações passaram
```

Varredura residual do catálogo sobre o código refatorado:

```
SEC-001  literais pk_live_ / senha_super_secreta / admin_master   0 no fonte
         (1 hit em paymentGateway.js:22 é o comentário que explica o finding)
SEC-004  PAN completo ou chave do gateway nos logs da execução    0 ocorrências
ARC-005  `let x = {}` / `let x = 0` em escopo de módulo           0 ocorrências
QLT-008  console.log fora do logger                               1 — app.js:85,
         no catch de falha de boot, antes de o logger existir
```

> **Observação sobre o `asyncRoute`.** O Express 4 não captura rejeições de
> handlers `async`: sem um wrapper, um `await` que falha vira uma promise
> rejeitada que nunca chega ao middleware de erro e a requisição fica pendurada
> até o timeout do cliente. Foi por isso que o wrapper entrou junto com a
> migração para `async/await` — a conversão sozinha teria trocado um bug de
> concorrência por outro.

```
================================
```

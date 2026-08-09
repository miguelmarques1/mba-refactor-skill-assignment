# Catálogo de Anti-Patterns (Fase 2)

> 26 regras organizadas por família. Cada entrada traz **sinal de detecção**
> (o atalho de busca), **confirmação** (o que você precisa ver com os olhos
> para o finding ser real) e **severidade**.

## Índice

- [Como usar](#como-usar)
- [Escala de severidade](#escala-de-severidade)
- [SEC — Segurança](#sec--segurança) · 7 regras
- [ARC — Arquitetura](#arc--arquitetura) · 12 regras
- [PERF — Performance](#perf--performance) · 3 regras
- [QLT — Qualidade](#qlt--qualidade) · 8 regras
- [DEP — APIs deprecated](#dep--apis-deprecated) → `deprecated-apis.md`
- [Tabela de decisão rápida](#tabela-de-decisão-rápida)

---

## Como usar

Regex acha candidatos; leitura confirma findings. Os sinais abaixo estão em
sintaxe `grep -rnE` e cobrem Python e JS/TS porque são os ecossistemas dos
projetos-alvo — mas **o anti-pattern é definido pela descrição, não pelo
regex**. Em Java, `session.createQuery` dentro de um `@RestController` é o
mesmo `ARC-003` que `cursor.execute` dentro de um `@app.route`. Quando estiver
em uma stack não coberta, traduza o sinal: pergunte "qual é a construção desta
linguagem que faz esta mesma coisa?".

Sempre exclua dependências da varredura:

```bash
grep -rnE "SINAL" --include="*.py" . | grep -vE "(\.venv|venv|site-packages|__pycache__)"
grep -rnE "SINAL" --include="*.js" --include="*.ts" . | grep -v node_modules
```

**Deduplique por causa raiz.** Se dez handlers repetem o mesmo `try/except`
genérico, isso é um finding (`ARC-009`) com dez ocorrências — não dez findings.
Contagem inflada esconde o que importa e faz o relatório perder credibilidade.

## Escala de severidade

| Nível | Critério |
|---|---|
| **CRITICAL** | Expõe dado sensível, permite execução/injeção arbitrária, impede o funcionamento correto, ou viola completamente a separação de responsabilidades (God Class com banco + roteamento + regra no mesmo lugar). |
| **HIGH** | Violação forte de MVC/SOLID que trava manutenção e testes: regra de negócio pesada dentro do controller, acoplamento sem injeção de dependência, estado global mutável, recurso não liberado. |
| **MEDIUM** | Padronização, duplicação, gargalo de performance moderado: N+1, validação ausente, middleware mal usado, erro silenciado. |
| **LOW** | Legibilidade: nomes ruins, função longa, magic number, import morto. |

Quando um achado couber em duas famílias, **classifique pela consequência
pior**. Hash caseiro de senha é qualidade de código *e* falha de segurança —
entra como CRITICAL de segurança, porque é assim que ele vai machucar.

---

## SEC — Segurança

### SEC-001 | Configuração e segredos hardcoded — CRITICAL
- **Sinal:** `(SECRET_KEY|SECRET|API_KEY|PASSWORD|PASS|TOKEN|DEBUG|PORT|HOST|db_path|DATABASE_URL|dbUser|dbPass)\s*[:=]\s*["'][^"']`
- **Confirmação:** o valor é um literal, não uma leitura de ambiente. Inclui
  credenciais de banco, chaves de gateway de pagamento, SMTP, `debug=True`,
  porta e caminho de arquivo de banco.
- **Impacto:** segredo versionado vaza para todo mundo com acesso ao repositório
  e continua válido depois de removido do código — o histórico do Git guarda.
  Config fixa também impede promover o mesmo artefato entre ambientes.
- **Correção:** `refactoring-playbook.md` → P1.

### SEC-002 | SQL Injection por concatenação — CRITICAL
- **Sinal:** `(execute|query|run|raw)\s*\(\s*["'].*["']\s*\+` · `f["']SELECT|INSERT|UPDATE|DELETE` · template literal com `${}` dentro de SQL
- **Confirmação:** parte da string vem de entrada do usuário (parâmetro de rota,
  query string, corpo). Concatenação com constante interna é feia, não é SEC-002.
- **Impacto:** atacante lê, altera ou apaga qualquer dado. Em SQLite, um
  `'; DROP TABLE` no campo de busca basta.
- **Correção:** P2.

### SEC-003 | Senha em texto puro ou hash inadequado — CRITICAL
- **Sinal:** `INSERT INTO users.*pass` com valor cru · `hashlib\.(md5|sha1)` ·
  `createHash\(['"](md5|sha1)` · função própria com `charCodeAt`, `ord(`, XOR,
  `reverse()`, base64 ou loop de concatenação
- **Confirmação:** o valor gravado na coluna de senha não veio de bcrypt/argon2/
  scrypt/PBKDF2.
- **Impacto:** vazamento do banco entrega as contas. MD5/SHA-1 caem em rainbow
  table; hash caseiro é pior ainda, porque também não tem custo computacional
  ajustável — GPU testa bilhões por segundo.
- **Correção:** P3. Repare que corrigir invalida hashes existentes: implemente
  rehash no login e anuncie em "Breaking changes".

### SEC-004 | Dado sensível na resposta — CRITICAL
- **Sinal:** `["'](senha|password|pass|secret|token|secret_key)["']\s*:` dentro
  de um dicionário/objeto de serialização · `SELECT \*` seguido de serialização
  campo a campo de tabela de usuários
- **Confirmação:** o campo chega ao corpo da resposta HTTP. Casos comuns:
  `to_dict()` incluindo `password`, `/health` devolvendo `secret_key`, listagem
  de usuários trazendo a coluna de senha.
- **Impacto:** vaza credencial sem precisar de invasão — basta chamar o endpoint.
- **Correção:** P4.

### SEC-005 | Endpoint administrativo sem proteção — CRITICAL
- **Sinal:** rota contendo `admin|reset|debug|internal|query|exec` sem
  verificação de identidade no handler · handler que executa SQL recebido do
  corpo da requisição
- **Confirmação:** não há autenticação, autorização nem restrição de ambiente no
  caminho de execução.
- **Impacto:** apagar o banco ou executar SQL arbitrário vira uma requisição
  anônima. Isto é execução remota sobre os dados.
- **Correção:** P5 — remover, ou exigir autenticação **e** flag de ambiente.
  Reorganizar em um controller não resolve nada aqui.

### SEC-006 | Aleatoriedade não criptográfica para segredo — HIGH
- **Sinal:** `random\.(random|randint|choice)` · `Math\.random\(\)` no mesmo
  escopo de `token|session|reset|api_key|senha`
- **Confirmação:** o valor gerado é usado como credencial ou identificador
  imprevisível.
- **Impacto:** PRNG previsível permite forjar token de sessão ou de reset.
- **Correção:** `secrets.token_urlsafe()` / `crypto.randomBytes()`.

### SEC-007 | Autenticação simulada ou ausente — HIGH
- **Sinal:** `token.*fake|dummy|test-token` · login que devolve string fixa ·
  rotas de escrita sem qualquer verificação
- **Confirmação:** o "token" não é verificado em lugar nenhum.
- **Impacto:** dá impressão de segurança sem entregar nenhuma. Pior que não ter,
  porque desencoraja quem viria colocar autenticação de verdade.
- **Correção:** fora do escopo de uma refatoração arquitetural implementar auth
  completa — reporte, isole o ponto de extensão, e recomende explicitamente.

---

## ARC — Arquitetura

### ARC-001 | God Class / God Module — CRITICAL
- **Sinal:** arquivo/classe muito acima da mediana do projeto **e** acumulando
  3+ responsabilidades da lista da Fase 1
- **Confirmação:** o mesmo arquivo faz roteamento, acessa banco e contém regra
  de negócio. Tamanho sozinho não basta — um model grande com 40 queries é
  ARC-003/QLT-002, não God Class.
- **Impacto:** nada é testável em isolamento; qualquer mudança arrisca tudo.
- **Correção:** P6.

### ARC-002 | Rota fora da arquitetura de roteamento — CRITICAL
- **Sinal:** `@app\.(route|get|post|put|delete)` ou `app\.(get|post|use)\(` no
  entry point, **coexistindo** com registro centralizado (`add_url_rule`,
  blueprint, router)
- **Confirmação:** existem dois caminhos de registro de rota no mesmo projeto e
  parte dos handlers está solta no arquivo principal, sem passar por controller.
- **Impacto:** duas convenções competindo. O leitor confia na convenção que
  achou primeiro e não descobre as rotas soltas — que costumam ser justamente as
  perigosas (`/admin/reset-db`, `/admin/query`).
- **Correção:** P7.

### ARC-003 | Camada de apresentação acessando dados diretamente — CRITICAL
- **Sinal:** no mesmo arquivo que registra rotas: `cursor\.execute|db\.(get|all|run)\(|\.query\.|session\.(query|execute)|findOne|SELECT `
- **Confirmação:** o handler HTTP monta e executa a consulta ele mesmo.
- **Impacto:** a regra de acesso a dados fica presa ao ciclo de requisição:
  impossível reusar, impossível testar sem servidor HTTP, e cada rota inventa a
  sua própria versão da mesma query.
- **Correção:** P8.

### ARC-004 | Regra de negócio dentro do controller — CRITICAL
- **Sinal:** no handler: cálculo de total/desconto/faturamento, decisão de
  aprovação de pagamento, cálculo de "atrasado", agregação estatística
- **Confirmação:** a regra sobreviveria a uma troca de HTTP por CLI ou fila —
  esse é o teste. Se sobrevive, ela não pertence ao controller.
- **Impacto:** a regra não pode ser reusada nem testada sem simular uma
  requisição, e tende a ser duplicada em cada endpoint que precisa dela.
- **Correção:** P9.

### ARC-005 | Estado global mutável — HIGH
- **Sinal:** `^\s*(global|let|var)\s+\w+\s*=` em escopo de módulo para conexão,
  cache, contador ou acumulador · `global <nome>` dentro de função
- **Confirmação:** o valor é escrito depois da inicialização e compartilhado
  entre requisições.
- **Impacto:** requisições concorrentes disputam o mesmo objeto; o estado sobrevive
  entre testes e os contamina; nunca dá para instanciar duas configurações.
- **Correção:** P10.

### ARC-006 | Ausência de injeção de dependência — HIGH
- **Sinal:** módulo que importa e chama diretamente sua dependência concreta
  (`from database import get_db` dentro de cada model; `new Database()` dentro
  da classe que usa)
- **Confirmação:** não existe ponto onde a dependência possa ser substituída —
  nem parâmetro, nem construtor, nem factory.
- **Impacto:** testar exige um banco de verdade; trocar SQLite por Postgres
  exige editar todos os arquivos.
- **Correção:** P11.

### ARC-007 | Responsabilidade na camada errada — HIGH
- **Sinal:** validação de entrada HTTP dentro do model; formatação de resposta
  dentro do model; envio de e-mail/SMS dentro do controller; DDL no entry point
- **Confirmação:** compare com a tabela de responsabilidades de
  `mvc-guidelines.md`.
- **Impacto:** a fronteira das camadas deixa de significar alguma coisa e o
  próximo desenvolvedor coloca o código dele em qualquer lugar também.
- **Correção:** P12.

### ARC-008 | Bootstrap com múltiplas responsabilidades — HIGH
- **Sinal:** função de obter conexão que também executa `CREATE TABLE` e
  `INSERT` de dados de exemplo
- **Confirmação:** conexão, DDL e seed no mesmo caminho de execução, disparados
  pela primeira chamada.
- **Impacto:** impossível conectar sem criar schema, impossível criar schema sem
  semear. Dados de teste chegam em produção; o custo do primeiro request é
  imprevisível.
- **Correção:** P13.

### ARC-009 | Tratamento de erro repetido em vez de centralizado — MEDIUM
- **Sinal:** `except Exception as e:\s*\n\s*return jsonify` repetido em muitos
  handlers · `if (err) return res.status(500)` repetido
- **Confirmação:** o mesmo bloco aparece em 3+ handlers, sem middleware de erro.
- **Impacto:** cada handler decide sozinho o formato do erro, então o contrato
  de erro da API não existe. Frequentemente devolve `str(e)` ao cliente, vazando
  estrutura interna do banco.
- **Correção:** P14.

### ARC-010 | Recurso não liberado — HIGH
- **Sinal:** `connect\(|createConnection|open\(` sem `close()`, `with`,
  `try/finally`, `defer` ou `using` correspondente
- **Confirmação:** existe caminho de execução em que o recurso não é devolvido —
  em especial no caminho de exceção.
- **Impacto:** conexões e cursores acumulam até estourar o pool; em SQLite,
  arquivo travado e transação pendente. Falha só sob carga, que é o pior momento.
- **Correção:** P15.

### ARC-011 | Aninhamento profundo / callback hell com controle manual — HIGH
- **Sinal:** 4+ níveis de indentação de callbacks · contadores manuais tipo
  `pending--; if (pending === 0) res.json(...)`
- **Confirmação:** a orquestração de assincronismo é feita à mão.
- **Impacto:** a resposta pode ser enviada duas vezes ou nunca; erro em um ramo
  não interrompe os outros; ordem indeterminada. São bugs de concorrência, não
  questão de estilo — por isso HIGH e não LOW.
- **Correção:** P16.

### ARC-012 | Operação multi-passo sem transação — HIGH
- **Sinal:** 2+ escritas relacionadas (`INSERT`/`UPDATE`/`DELETE`) sem
  `BEGIN`/`commit`/`rollback` cobrindo o conjunto · `DELETE` em tabela pai sem
  cuidar dos filhos
- **Confirmação:** falha no meio deixa o banco inconsistente — pedido sem itens,
  estoque baixado sem pedido, matrícula sem pagamento, órfãos.
- **Impacto:** corrupção silenciosa de dados que ninguém percebe até o relatório
  não fechar.
- **Correção:** P17.

---

## PERF — Performance

### PERF-001 | Query N+1 — MEDIUM
- **Sinal:** `execute|query|\.get\(|find` dentro de `for`/`forEach`/`map`
- **Confirmação:** o número de idas ao banco cresce com o tamanho do resultado.
- **Impacto:** 100 pedidos com 5 itens = 600 consultas onde 2 bastariam. É a
  causa mais comum de endpoint que "funciona em dev e cai em produção".
- **Correção:** P18.

### PERF-002 | Trabalho redundante — MEDIUM
- **Sinal:** a mesma linha buscada duas vezes no mesmo fluxo; laço de validação
  seguido de laço de escrita repetindo as mesmas consultas
- **Confirmação:** o dado já estava em memória quando foi buscado de novo.
- **Impacto:** dobra o custo e abre janela de inconsistência — o preço lido na
  validação pode não ser o gravado no item.
- **Correção:** P18 (mesma técnica: buscar uma vez, indexar por chave).

### PERF-003 | Agregação em memória do que o banco faria — MEDIUM
- **Sinal:** `.all()` / `SELECT *` seguido de laço que só conta ou soma ·
  sequência de `count()` que poderiam ser um `GROUP BY`
- **Confirmação:** o resultado final é um escalar ou um pequeno agrupamento.
- **Impacto:** carrega a tabela inteira para produzir um número. Custo de memória
  e rede proporcional ao banco, não à resposta.
- **Correção:** P19.

---

## QLT — Qualidade

### QLT-001 | Código duplicado — MEDIUM
- **Sinal:** blocos quase idênticos em 3+ lugares (serialização manual do mesmo
  objeto, mesma regra de validação, mesmo cálculo)
- **Confirmação:** mudar a regra exigiria editar todos os lugares.
- **Impacto:** correções aplicadas parcialmente; as cópias divergem em silêncio.
- **Correção:** P20.

### QLT-002 | Função longa / aninhamento excessivo — LOW
- **Sinal:** função com mais de ~50 linhas ou 4+ níveis de indentação
- **Confirmação:** dá para nomear blocos internos — é a prova de que fazem
  coisas distintas.
- **Impacto:** ninguém segura a função inteira na cabeça, então o bug se esconde
  no meio. Sobe para HIGH se o aninhamento for de callbacks assíncronos
  (`ARC-011`).
- **Correção:** P21.

### QLT-003 | Nomes não descritivos — LOW
- **Sinal:** `\b(cursor[0-9]|c[0-9]|data[0-9]|tmp|res[0-9]|u|e|p|cc|cid)\b` como
  variável de vida longa; parâmetros de API como `usr`, `eml`, `pwd`, `c_id`
- **Confirmação:** é preciso ler a implementação para saber o que a variável
  guarda.
- **Impacto:** custo de leitura em toda manutenção futura. Em nome de campo de
  API, também polui o contrato público — e aí renomear passa a ser breaking
  change (então **não renomeie**: reporte e mantenha).
- **Correção:** P22.

### QLT-004 | Código morto — LOW
- **Sinal:** import não referenciado no arquivo; função nunca chamada; variável
  atribuída e nunca lida (`totalRevenue` exportado e sempre 0)
- **Confirmação:** busque o identificador no projeto inteiro antes de declarar
  morto — exportação pública pode ter uso externo.
- **Impacto:** ruído que faz o leitor supor dependências que não existem.
- **Correção:** remover.

### QLT-005 | Magic numbers e literais repetidos — LOW
- **Sinal:** limiares numéricos soltos (`10000`, `0.1`, `< 4`); listas de
  valores válidos repetidas em vários arquivos
- **Confirmação:** o mesmo literal aparece em mais de um lugar, ou seu
  significado não é óbvio no ponto de uso.
- **Impacto:** regra de negócio escondida em número solto; alterações
  incompletas.
- **Correção:** P23.

### QLT-006 | Exceção silenciada — MEDIUM
- **Sinal:** `except:\s*$` · `except Exception:\s*pass` · `catch\s*\(\w*\)\s*\{\s*\}` ·
  callback que ignora o parâmetro `err`
- **Confirmação:** o erro é descartado ou vira uma mensagem genérica sem log.
- **Impacto:** falha vira 200 ou 500 mudo; a causa some. É MEDIUM e não LOW
  porque o custo aparece justamente durante o incidente.
- **Correção:** capturar o tipo específico, logar com contexto, deixar o
  middleware de erro decidir a resposta.

### QLT-007 | Validação ausente, duplicada ou inconsistente — MEDIUM
- **Sinal:** a mesma regra (`len(title) < 3`, lista de status válidos) repetida
  em criação e atualização; endpoint de escrita sem nenhuma validação
- **Confirmação:** as cópias já divergem, ou uma rota aceita o que a outra
  rejeita.
- **Impacto:** dado inválido entra pelo caminho não validado e quebra o outro.
- **Correção:** P20 + P23 — regra única, no model ou em um validador dedicado.

### QLT-008 | `print`/`console.log` como logging — LOW
- **Sinal:** `print\(|console\.log\(` em caminho de requisição
- **Confirmação:** não há logger configurado.
- **Impacto:** sem nível, sem timestamp, sem destino configurável; e o pior:
  costuma imprimir dado sensível (número de cartão, chave de gateway).
- **Correção:** logger do ecossistema, com nível vindo da config. Se o print
  contiver dado sensível, isso é `SEC-004` — reclassifique.

---

## DEP — APIs deprecated

Estão em `references/deprecated-apis.md`, com procedimento próprio de detecção
em camadas e a regra que mais importa: **deprecation só vira finding com versão
confirmada no manifesto**. Reportar deprecation de memória é a forma mais rápida
de o relatório inteiro perder credibilidade.

---

## Tabela de decisão rápida

| O que você viu | Regra | Severidade |
|---|---|---|
| Segredo/porta/debug como literal | SEC-001 | CRITICAL |
| SQL montado com `+` ou f-string | SEC-002 | CRITICAL |
| Senha sem hash, ou MD5/SHA-1/caseiro | SEC-003 | CRITICAL |
| Senha ou secret no corpo da resposta | SEC-004 | CRITICAL |
| Rota admin/query sem auth | SEC-005 | CRITICAL |
| `Math.random()` para token | SEC-006 | HIGH |
| Token falso / auth simulada | SEC-007 | HIGH |
| Um arquivo faz tudo | ARC-001 | CRITICAL |
| Handler solto no entry point | ARC-002 | CRITICAL |
| Rota/controller com SQL | ARC-003 | CRITICAL |
| Cálculo de negócio no handler | ARC-004 | CRITICAL |
| Conexão/cache global | ARC-005 | HIGH |
| Dependência instanciada internamente | ARC-006 | HIGH |
| Função na camada errada | ARC-007 | HIGH |
| `get_db()` que cria schema e semeia | ARC-008 | HIGH |
| `try/except` copiado por handler | ARC-009 | MEDIUM |
| Conexão nunca fechada | ARC-010 | HIGH |
| Callbacks 4+ níveis com contador manual | ARC-011 | HIGH |
| Escritas relacionadas sem transação | ARC-012 | HIGH |
| Query dentro de laço | PERF-001 | MEDIUM |
| Mesmo dado buscado duas vezes | PERF-002 | MEDIUM |
| `SELECT *` para contar em memória | PERF-003 | MEDIUM |
| Bloco idêntico em 3+ lugares | QLT-001 | MEDIUM |
| Função de 80 linhas | QLT-002 | LOW |
| `cursor2`, `cursor3`, `usr`, `eml` | QLT-003 | LOW |
| Import não usado | QLT-004 | LOW |
| `if faturamento > 10000` | QLT-005 | LOW |
| `except:` nu | QLT-006 | MEDIUM |
| Mesma validação em 2 rotas | QLT-007 | MEDIUM |
| `print()` no handler | QLT-008 | LOW |

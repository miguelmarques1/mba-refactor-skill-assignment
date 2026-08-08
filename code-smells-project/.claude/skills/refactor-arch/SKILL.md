---
name: refactor-arch
description: >-
  Audita e refatora uma codebase inteira para o padrão MVC em 3 fases (análise
  de stack → relatório de auditoria com severidade e arquivo:linha → refatoração
  validada), de forma agnóstica de linguagem e framework. Use sempre que o
  usuário pedir para auditar arquitetura, encontrar code smells ou anti-patterns,
  avaliar dívida técnica, reorganizar um projeto em camadas, separar
  responsabilidades, "arrumar"/"limpar"/"modernizar" um projeto legado, extrair
  credenciais hardcoded, ou migrar código para MVC — mesmo que ele não use a
  palavra "MVC", não cite "auditoria" e apenas diga algo como "esse projeto está
  uma bagunça, dá um jeito" ou "revisa a arquitetura disso aqui".
---

# refactor-arch — Refatoração Arquitetural Automatizada

Esta skill transforma um projeto legado em um projeto MVC, sem quebrá-lo. Ela é
deliberadamente dividida em três fases porque as três têm falhas diferentes: a
análise erra por suposição, a auditoria erra por alucinação e a refatoração erra
por escopo. Separá-las permite que um humano intervenha antes que qualquer
arquivo seja tocado.

**Execute as fases em ordem. Nunca modifique um arquivo antes de a Fase 2 ter
sido aprovada pelo usuário.**

## Princípios que valem nas três fases

1. **Leia antes de afirmar.** Toda conclusão — stack, versão, finding,
   dependência — vem de um arquivo que você abriu nesta sessão. Se você não
   conseguiu ler, diga "não verificado"; não preencha com o que costuma ser
   verdade em projetos parecidos.
2. **Todo achado carrega `arquivo:linha`.** É o que separa uma auditoria de uma
   opinião. Um finding sem localização não entra no relatório.
3. **Comportamento observável é contrato.** Rotas, métodos HTTP, formato do JSON
   de resposta e códigos de status existentes são intocáveis, a menos que o
   próprio finding seja sobre eles (ex.: senha vazando na resposta) — e nesse
   caso a mudança é anunciada explicitamente no relatório.
4. **Adapte-se ao ponto de partida.** Um monolito de 4 arquivos e um projeto que
   já tem `models/` e `routes/` não recebem a mesma Fase 3. A skill não impõe
   uma estrutura de pastas fixa; ela impõe *responsabilidades por camada*
   (`references/mvc-guidelines.md`).
5. **Agnosticismo vem dos sinais, não da linguagem.** Você detecta "controller
   acessando o banco" procurando por SQL/ORM dentro de um arquivo que também
   registra rotas — isso vale em Python, JS, Java ou PHP. Os regexes do catálogo
   são atalhos por ecossistema, não a definição do problema.

## Arquivos de referência

Carregue sob demanda — não leia todos de uma vez, isso queima contexto à toa.

| Arquivo | Quando ler |
|---|---|
| `references/project-analysis.md` | Início da Fase 1 |
| `references/antipattern-catalog.md` | Início da Fase 2 (é o catálogo principal) |
| `references/deprecated-apis.md` | Fase 2, depois de saber ecossistema e versões |
| `references/report-template.md` | Ao escrever o relatório da Fase 2 |
| `references/mvc-guidelines.md` | Ao desenhar a estrutura alvo (fim da Fase 2 / início da Fase 3) |
| `references/refactoring-playbook.md` | Durante a Fase 3, um padrão por vez |

---

## FASE 1 — Análise

**Objetivo:** saber onde você está antes de julgar qualquer coisa.

Leia `references/project-analysis.md` e siga o procedimento. Em resumo:

1. Detecte linguagem e gerenciador de pacotes pelo arquivo de manifesto.
2. Leia o manifesto e o lockfile para framework e **versões exatas** — versões
   importam para deprecations e você vai precisar delas na Fase 2.
3. Liste os arquivos de código-fonte, excluindo dependências e artefatos
   (`node_modules`, `.venv`, `__pycache__`, `dist`, `build`).
4. **Leia todos os arquivos de fonte, na íntegra.** Em projeto pequeno isso é
   viável e é o que torna a auditoria confiável. Se o projeto for grande demais,
   priorize entry point, roteamento, acesso a dados e models, e registre no
   relatório o que ficou de fora.
5. Identifique o domínio pelas entidades e endpoints reais, não pelo nome da
   pasta.
6. Mapeie a arquitetura atual: quantas camadas existem de fato e onde cada
   responsabilidade mora hoje.
7. Estabeleça a **baseline de comportamento**: a lista de rotas
   (método + caminho + handler) e, se der para subir a aplicação, um snapshot
   das respostas. Essa lista é o que a Fase 3 vai ter que preservar. Sem ela,
   "a aplicação continua funcionando" vira opinião.

Imprima exatamente neste formato:

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      <linguagem + versão do runtime detectada>
Framework:     <framework + versão exata do manifesto>
Dependencies:  <demais dependências relevantes>
Domain:        <domínio em uma linha, com as entidades principais>
Architecture:  <arquitetura atual em uma linha, honesta>
Source files:  <N> files analyzed
DB tables:     <tabelas/models encontrados>
Entry point:   <arquivo>
Routes:        <N> endpoints mapped
================================
```

---

## FASE 2 — Auditoria

**Objetivo:** produzir um relatório que um humano possa revisar e aprovar.

1. Leia `references/antipattern-catalog.md` e rode os sinais de detecção contra
   o código. Os regexes aceleram a varredura, mas **o que confirma um finding é
   você ter lido o trecho** — regex acha candidato, leitura confirma.
2. Leia `references/deprecated-apis.md` e execute o procedimento de detecção em
   camadas. Deprecation só vira finding com versão confirmada no manifesto.
3. Para cada finding, registre: regra, severidade, `arquivo:linha(s)`, descrição
   do que está errado, **impacto concreto** (o que quebra, o que vaza, o que
   fica caro) e recomendação acionável.
4. Deduplique por causa raiz. Dez rotas com o mesmo `try/except` copiado são
   **um** finding com dez ocorrências listadas, não dez findings — inflar
   contagem esconde o que importa.
5. Ordene por severidade (CRITICAL → HIGH → MEDIUM → LOW) e, dentro da mesma
   severidade, por impacto.
6. Escreva o relatório no formato de `references/report-template.md` e salve em
   `reports/audit-<nome-do-projeto>.md` (crie `reports/` se não existir).
7. Esboce a estrutura alvo consultando `references/mvc-guidelines.md` e mostre-a
   junto do relatório — o usuário precisa aprovar *o destino*, não só o
   diagnóstico.

**Pare aqui.** Imprima o relatório, a estrutura alvo proposta e pergunte:

```
Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
```

Não escreva, mova ou apague nenhum arquivo do projeto até receber a confirmação.
O único arquivo que a Fase 2 cria é o relatório. Se a resposta for não, encerre
deixando o relatório salvo — ele tem valor sozinho.

---

## FASE 3 — Refatoração

**Objetivo:** eliminar os findings preservando o comportamento observável.

Leia `references/refactoring-playbook.md` e aplique um padrão por vez.

### Ordem de execução

A ordem não é estética; ela existe para que, quando algo quebrar, a causa seja
óbvia.

1. **Deprecations que quebram o boot.** Se a aplicação não sobe hoje, conserte
   isso primeiro — senão você não tem como distinguir uma quebra pré-existente
   de uma quebra que você causou.
2. **Configuração.** Extraia tudo que é ambiente/segredo para um módulo de
   config lendo variáveis de ambiente, com `.env.example` versionado e `.env`
   no `.gitignore`. Vem cedo porque quase todas as outras camadas dependem dela.
3. **Infraestrutura de dados.** Conexão/sessão com ciclo de vida explícito,
   injetada — nunca uma global criada na importação do módulo.
4. **Models.** Toda query e toda regra de persistência migram para cá. É aqui
   que N+1 morre.
5. **Controllers.** Orquestração: validar entrada, chamar model/serviço, montar
   resposta. Nenhuma linha de SQL/ORM.
6. **Views / Routes.** Só mapeamento caminho → controller. Zero lógica.
7. **Middlewares.** Error handler centralizado, CORS, logging.
8. **Composition root.** O entry point monta as peças e injeta dependências;
   ele não contém regra de negócio nem DDL nem seed.

Trabalhe em passos pequenos e verificáveis. Depois de cada passo grande, tente
importar/subir a aplicação — descobrir a quebra três passos depois custa muito
mais caro do que descobri-la na hora.

### Regras de escopo

- **Não misture upgrade de dependência com reestruturação.** Corrija no nível do
  código, compatível com a versão já pinada. Se o major precisa subir, isso é
  outra tarefa, e você diz isso no relatório.
- **Mudanças de comportamento inevitáveis são anunciadas, não escondidas.**
  Passar de senha em texto puro para hash invalida as senhas existentes; remover
  `senha` do JSON de resposta muda o payload. Ambas são corretas e ambas vão
  para a seção "Breaking changes" do relatório final. Quando der, ofereça o
  caminho suave (ex.: no login, detectar o formato legado, validar e regravar
  com o algoritmo novo).
- **Endpoint perigoso não é "refatorado", é resolvido.** Uma rota que executa SQL
  arbitrário vinda do corpo da requisição não fica melhor organizada em um
  controller — ela é removida, ou fica atrás de autenticação e de uma flag de
  ambiente. Diga qual das duas você fez e por quê.
- **Não invente funcionalidade.** Não adicione autenticação JWT, paginação ou
  testes que ninguém pediu. Escopo é o que está no relatório.

### Validação (obrigatória)

Refatoração sem validação é aposta. Execute de verdade e cole a saída real; se
um comando falhar, conserte e rode de novo — não relate um passo que não rodou.

1. **Boot:** suba a aplicação e confirme que ela sobe sem erro.
2. **Endpoints:** exercite *todas* as rotas da baseline da Fase 1 com `curl` (ou
   o cliente HTTP do ecossistema), incluindo pelo menos um caso de erro
   (404/400). Compare status e formato com a baseline.
3. **Findings:** rode de novo os sinais de detecção do catálogo. Todo finding
   CRITICAL/HIGH deve ter sumido ou ter justificativa escrita.
4. **Deprecations:** compare a contagem de warnings no boot antes e depois. Se
   subiu, você introduziu um problema novo — resolva antes de encerrar.

Imprima o resultado neste formato:

```
================================
PHASE 3: REFACTORING COMPLETE
================================
## New Project Structure
<árvore da estrutura final>

## Findings Resolved
CRITICAL: x/x | HIGH: x/x | MEDIUM: x/x | LOW: x/x

## Breaking Changes
<lista, ou "nenhuma">

## Validation
  ✓ Application boots without errors
  ✓ <N>/<N> endpoints respond as before
  ✓ <N> anti-patterns remaining (justificados)
  ✓ Deprecation warnings: <antes> → <depois>
================================
```

Se algum item da validação falhar, reporte o `✗` com a saída real do comando.
Um relatório honesto de falha parcial é útil; um `✓` inventado destrói a
confiança na skill inteira.

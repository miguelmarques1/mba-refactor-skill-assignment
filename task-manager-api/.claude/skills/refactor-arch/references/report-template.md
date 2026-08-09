# Template do Relatório de Auditoria (Fase 2)

> O relatório é o artefato que o humano revisa antes de autorizar qualquer
> modificação. Ele precisa ser **verificável**: quem lê deve conseguir abrir o
> arquivo na linha citada e ver o problema com os próprios olhos, sem confiar
> na sua palavra.

Salve em `reports/audit-<nome-do-projeto>.md` e imprima o mesmo conteúdo no
terminal.

---

## Estrutura obrigatória

````markdown
================================
ARCHITECTURE AUDIT REPORT
================================
Project: <nome do diretório>
Stack:   <linguagem + framework + versões>
Files:   <N> analyzed | ~<N> lines of code
Date:    <YYYY-MM-DD>

## Summary
CRITICAL: <n> | HIGH: <n> | MEDIUM: <n> | LOW: <n>

## Arquitetura atual

| Arquivo | Linhas | Responsabilidades acumuladas |
|---|---|---|
| ... | ... | ... |

## Findings

### [CRITICAL] <Título curto do anti-pattern>
File: <caminho>:<linha ou faixa>
Rule: <ID do catálogo>
Description: <o que está errado, concretamente, citando o que o código faz>
Impact: <o que quebra, vaza ou fica caro — consequência, não adjetivo>
Recommendation: <ação concreta, referenciando o padrão do playbook>
Occurrences: <demais arquivo:linha do mesmo problema, se houver>

### [CRITICAL] <próximo>
...

### [HIGH] ...
### [MEDIUM] ...
### [LOW] ...

## Deprecated APIs
Warnings no boot (antes): <n | não executável>
<lista de findings DEP, ou "Nenhum aplicável às versões instaladas">

## Fora do escopo do catálogo
<itens UNVERIFIED, ou "nenhum">

## Estrutura alvo proposta
<árvore de diretórios que a Fase 3 vai criar>

## Breaking changes previstos
<mudanças de comportamento inevitáveis, ou "nenhuma">

================================
Total: <N> findings
================================

Phase 2 complete. Proceed with refactoring (Phase 3)? [y/n]
````

---

## Regras de preenchimento

**Ordenação.** CRITICAL → HIGH → MEDIUM → LOW; dentro da severidade, o de maior
impacto primeiro. Quem lê de cima para baixo e para no meio precisa ter visto o
que mais importa.

**`File:` sempre com linha.** Faixa (`models.py:133-169`) para problemas
estruturais, linha exata para pontuais. Um finding sem localização não entra —
sem exceção. Se você "sabe" que o problema existe mas não achou onde, o que você
tem é uma suspeita, e o lugar dela é a seção "Fora do escopo do catálogo".

**`Description` descreve o código, não o conceito.** Escreva o que este projeto
faz, com o identificador real. Compare:

- ✗ "Violação do princípio de responsabilidade única."
- ✓ "`get_db()` abre a conexão, executa 4 `CREATE TABLE` e insere 13 registros
  de exemplo — três responsabilidades disparadas pela primeira chamada."

**`Impact` responde "e daí?".** Consequência observável: o que um atacante
consegue, o que quebra sob carga, o que impede de testar. "Dificulta a
manutenção" não é impacto; é rótulo.

**`Recommendation` é executável.** Diga o que fazer e para onde mover, apontando
o padrão do playbook. "Melhorar a arquitetura" não é recomendação.

**`Occurrences` evita relatório inflado.** Mesmo problema, mesma causa → um
finding com as demais localizações listadas. Dez `try/except` idênticos são um
`ARC-009` com dez ocorrências. Contagem alta impressiona menos do que um
relatório em que cada linha aponta para uma decisão diferente.

**Escreva os findings na língua do usuário**, mas mantenha os cabeçalhos do
template (`File:`, `Rule:`, `Impact:`…) e os nomes de severidade em inglês —
eles são o que torna o relatório comparável entre projetos e parseável.

---

## Exemplo preenchido

````markdown
### [CRITICAL] SQL Injection por concatenação de string
File: models.py:28
Rule: SEC-002
Description: `get_produto_por_id()` monta a query com
  `"SELECT * FROM produtos WHERE id = " + str(id)`. O mesmo padrão aparece em
  todas as funções de escrita e na busca, onde `termo` vem direto da query
  string sem qualquer tratamento.
Impact: `GET /produtos/busca?q=%' OR '1'='1` devolve a tabela inteira; um
  `'; DROP TABLE produtos; --` apaga os dados. Não há camada que impeça isso.
Recommendation: substituir toda concatenação por query parametrizada com `?`
  (playbook P2). Nenhum valor de entrada deve entrar na string SQL.
Occurrences: models.py:47-50, 57-61, 68, 92, 109-111, 126-129, 140, 148-151,
  155, 157-161, 163-166, 174, 188, 192, 206, 220, 224, 280, 289-297
````

Repare no que esse exemplo faz e que um relatório ruim não faz: cita o
identificador real, mostra a string exata, dá um payload concreto de ataque, e
lista as 20 ocorrências como ocorrências — não como 20 findings.

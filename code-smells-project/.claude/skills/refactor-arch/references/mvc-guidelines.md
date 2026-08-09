# Guidelines de Arquitetura MVC (alvo da Fase 3)

> A skill não impõe uma árvore de diretórios universal. O que ela impõe é
> **quem pode fazer o quê**. Pasta certa com responsabilidade errada não
> resolveu nada — e é exatamente o estado em que projetos "parcialmente
> organizados" costumam estar.

## Índice

- [O critério que decide tudo](#o-critério-que-decide-tudo)
- [Responsabilidades por camada](#responsabilidades-por-camada)
- [Regras de dependência](#regras-de-dependência)
- [Estrutura de diretórios](#estrutura-de-diretórios)
- [Onde cada coisa vai (tabela de decisão)](#onde-cada-coisa-vai-tabela-de-decisão)
- [Composition root](#composition-root)
- [Adaptando ao ponto de partida](#adaptando-ao-ponto-de-partida)
- [Sobre a camada View em APIs](#sobre-a-camada-view-em-apis)

---

## O critério que decide tudo

Antes de colocar um código em uma camada, faça duas perguntas:

1. **"Isso sobrevive à troca de HTTP por CLI ou fila?"** Se sim, não pertence a
   Views nem a Controllers. Cálculo de total de pedido, regra de desconto,
   definição de "tarefa atrasada" — tudo isso continua valendo sem requisição.
2. **"Isso muda se eu trocar SQLite por Postgres?"** Se sim, pertence à camada
   de dados e a nada mais.

Essas duas perguntas resolvem a esmagadora maioria dos casos sem precisar
consultar tabela nenhuma. Use a tabela quando elas empatarem.

## Responsabilidades por camada

### Models — o que o sistema *é*

- Estrutura dos dados (entidade, schema, tipos)
- Persistência: todas as queries, sem exceção
- Regras de negócio e invariantes que valem para a entidade
- Validação de domínio ("preço não pode ser negativo")

**Nunca:** `request`/`response`, códigos de status HTTP, `jsonify`, `res.json`,
decisão de qual erro HTTP devolver.

Se um model precisa saber que existe uma requisição, ele deixou de ser model.

### Controllers — o que o sistema *faz* em resposta a um pedido

- Ler e validar a entrada da requisição (formato, presença, tipo)
- Orquestrar: chamar models/serviços na ordem certa
- Traduzir resultado ou erro de domínio em status HTTP + corpo
- Coordenar transações que cruzam mais de um model

**Nunca:** SQL, ORM, conexão com banco, cálculo de regra de negócio.

O controller é um tradutor entre dois mundos: o do protocolo e o do domínio.
Quando ele começa a calcular, virou model disfarçado.

### Views / Routes — o mapa

Em API, "View" é a camada de apresentação: o mapeamento
`método + caminho → controller`, mais a serialização quando ela merece um lugar
próprio.

- Declarar rotas e apontar para o controller
- Aplicar middlewares específicos daquele grupo de rotas

**Nunca:** lógica, validação de negócio, acesso a dados. Um arquivo de rotas
deve ser lido de cima a baixo como um índice: caminho, método, destino.

### Config — o que muda entre ambientes

Um módulo único que lê variáveis de ambiente com valores default seguros para
desenvolvimento. Segredo sem default: se faltar em produção, a aplicação deve
falhar no boot, não seguir com uma chave conhecida.

### Middlewares — o que vale para todas as requisições

Error handler centralizado, CORS, logging, autenticação. É aqui que o formato
de erro da API é definido **uma vez**.

### Services (opcional) — quando faz sentido

Só crie quando houver orquestração que não pertence a nenhuma entidade
específica: integração externa (gateway de pagamento, e-mail), fluxo que cruza
3+ models, job agendado. Criar `service` para cada model é cerimônia sem
retorno — vira um repasse de chamadas que só adiciona um arquivo para navegar.

## Regras de dependência

```
Routes/Views  →  Controllers  →  Models  →  Infra de dados
                      ↓
                  Services (quando existirem)
```

A seta significa "pode importar". As restrições que importam:

- **Nada volta.** Model não importa controller; controller não importa rota.
  Se você precisou disso, a responsabilidade está no lugar errado.
- **Nada pula para baixo.** Rota não importa model direto. Se o controller
  seria só repasse, ele ainda assim existe — é ele que garante que amanhã, ao
  precisar de uma validação, exista um lugar óbvio para colocá-la.
- **Config é folha.** Todo mundo pode importar; ela não importa ninguém.
- **Infra é injetada, não importada.** Model recebe a sessão/conexão; não
  chama um singleton global (`ARC-005`, `ARC-006`).

## Estrutura de diretórios

Ponto de partida — adapte à convenção do ecossistema (`src/` é natural em Node,
opcional em Python):

```
src/
├── config/
│   ├── settings.<ext>        # lê env vars, sem literais de segredo
│   └── database.<ext>        # factory de conexão/sessão, ciclo de vida explícito
├── models/
│   ├── <entidade>_model.<ext>
│   └── ...
├── controllers/
│   ├── <entidade>_controller.<ext>
│   └── ...
├── views/  (ou routes/)
│   ├── <entidade>_routes.<ext>
│   └── index.<ext>           # agrega e registra
├── middlewares/
│   ├── error_handler.<ext>
│   └── ...
├── services/                 # só se houver o que orquestrar
└── app.<ext>                 # composition root
.env.example                  # versionado, sem valores reais
.env                          # no .gitignore
```

Um arquivo por entidade em cada camada. Não é regra estética: é o que faz
`git log models/pedido_model.py` responder "o que mudou na regra de pedido?".

## Onde cada coisa vai (tabela de decisão)

| Código | Camada | Por quê |
|---|---|---|
| `CREATE TABLE`, migração, seed | script/CLI próprio | Não é caminho de requisição — roda sob demanda (`ARC-008`) |
| `SELECT`/`INSERT`/`UPDATE` | Model | Única camada que fala com o banco |
| `if preco < 0: erro` | Model | Invariante da entidade, vale fora do HTTP |
| `if "nome" not in body` | Controller | Formato do payload é assunto de protocolo |
| Cálculo de total do pedido | Model | Sobrevive à troca de HTTP por fila |
| Cálculo de desconto por faixa | Model | Regra de negócio pura |
| "Tarefa está atrasada?" | Model | Propriedade derivada da entidade |
| `jsonify({...}), 200` | Controller | Tradução domínio → protocolo |
| `@app.route("/produtos")` | Routes | Mapa |
| `SECRET_KEY`, porta, URL do banco | Config | Muda por ambiente |
| Envio de e-mail/SMS | Service | Integração externa |
| `try/except` genérico por handler | Middleware | Formato de erro é decisão única |
| Formatação de data para exibição | Controller ou serializer | Apresentação |
| Verificação de senha | Model | Regra da entidade usuário |

## Composition root

O entry point tem **um** trabalho: montar o grafo de objetos e ligar o servidor.

```
1. carregar config
2. criar conexão/sessão a partir da config
3. instanciar models com a conexão injetada
4. instanciar controllers com os models injetados
5. registrar rotas apontando para os controllers
6. registrar middlewares (error handler por último)
7. iniciar o servidor
```

Se o entry point contém uma query, uma regra de negócio ou um `CREATE TABLE`,
ele não é composition root — é o God Module de antes com nome novo.

É essa montagem explícita que resolve `ARC-006`: como quem constrói é o entry
point, um teste pode construir diferente (banco em memória, gateway falso) sem
que nenhum arquivo de model ou controller precise saber disso.

## Adaptando ao ponto de partida

**Monolito (tudo em poucos arquivos).** Reestruturação completa: criar todas as
camadas e distribuir o código. É o caso em que a árvore acima é seguida quase
literalmente.

**Parcialmente em camadas (tem `models/` e `routes/`, mas vazam).** Aqui a
tentação é reescrever tudo — resista. O trabalho é:
1. Extrair de `routes/` o que é orquestração → `controllers/`.
2. Extrair de `routes/` e `controllers/` o que é query → `models/`.
3. Extrair de `routes/` o que é regra de negócio → `models/`.
4. Deixar `routes/` só com o mapa.
5. Centralizar config e error handling.

Preserve os nomes de arquivo e de rota que já existem sempre que possível. Diff
menor é diff revisável — e o objetivo é o projeto funcionando, não a árvore mais
bonita.

**Em camadas com vazamentos pontuais.** Corrija os vazamentos, não a estrutura.
Mover pastas nesse caso gera um diff enorme com valor arquitetural quase nulo.

## Sobre a camada View em APIs

Uma API REST não renderiza HTML, então "View" aqui é o par
*roteamento + serialização*. Isso não é uma licença para ignorar a camada: o
mapa de rotas continua sendo o contrato público do sistema e merece um lugar
próprio, legível, separado de quem executa.

Se o projeto tiver templates, aí sim existe uma View clássica — e a regra é a
de sempre: template exibe dados que o controller já preparou, sem buscar nada
por conta própria.

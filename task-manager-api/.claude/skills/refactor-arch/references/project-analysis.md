# Análise de Projeto — Heurísticas de Detecção (Fase 1)

> Objetivo desta fase: chegar ao fim sabendo **em que projeto você está** e
> **qual comportamento não pode quebrar**. Tudo que a Fase 2 e a Fase 3 fazem
> depende de acertar isso.

## Índice

- [1. Linguagem e gerenciador de pacotes](#1-linguagem-e-gerenciador-de-pacotes)
- [2. Framework e versões exatas](#2-framework-e-versões-exatas)
- [3. Inventário de arquivos de fonte](#3-inventário-de-arquivos-de-fonte)
- [4. Banco de dados e persistência](#4-banco-de-dados-e-persistência)
- [5. Domínio da aplicação](#5-domínio-da-aplicação)
- [6. Mapeamento da arquitetura atual](#6-mapeamento-da-arquitetura-atual)
- [7. Baseline de comportamento](#7-baseline-de-comportamento)
- [8. Formato de saída](#8-formato-de-saída)

---

## 1. Linguagem e gerenciador de pacotes

A presença do arquivo de manifesto é o sinal mais confiável — mais do que contar
extensões de arquivo, porque um projeto Python pode ter mais `.sql` e `.md` do
que `.py`.

| Manifesto encontrado | Ecossistema | Gerenciador |
|---|---|---|
| `requirements.txt`, `pyproject.toml`, `Pipfile`, `setup.py` | Python | pip / poetry / pipenv |
| `package.json` | Node.js | npm / yarn / pnpm |
| `pom.xml`, `build.gradle` | Java/Kotlin | Maven / Gradle |
| `composer.json` | PHP | Composer |
| `Gemfile` | Ruby | Bundler |
| `go.mod` | Go | go modules |
| `*.csproj`, `*.sln` | C#/.NET | NuGet |
| `Cargo.toml` | Rust | Cargo |

Se houver mais de um manifesto, o projeto é poliglota: audite cada subprojeto
separadamente e diga isso no relatório.

Registre também a **versão do runtime** realmente instalada (`python --version`,
`node --version`), não a que o README promete. Deprecations dependem disso.

## 2. Framework e versões exatas

Leia o manifesto **e** o lockfile. O manifesto diz `^4.18.2`; o lockfile diz o
que está instalado de verdade. Quando divergirem, o lockfile vence.

Sinais de framework web:

| Sinal no código ou manifesto | Framework |
|---|---|
| `from flask import` / `Flask(__name__)` | Flask |
| `from fastapi import` / `FastAPI()` | FastAPI |
| `django` no manifesto, `settings.py`, `urls.py` | Django |
| `require('express')` / `express()` | Express |
| `@nestjs/core` | NestJS |
| `spring-boot-starter-web` | Spring Boot |
| `laravel/framework`, `artisan` | Laravel |
| `rails`, `config/routes.rb` | Rails |
| `gin-gonic/gin`, `net/http` | Gin / stdlib Go |

Comandos úteis, tolerantes a falha (se falharem, siga sem eles e registre):

```bash
python --version && pip list 2>/dev/null | head -30
node --version && npm ls --depth=0 2>/dev/null
```

## 3. Inventário de arquivos de fonte

Conte apenas código que a equipe escreveu. Incluir dependência no número de
"arquivos analisados" transforma a métrica em ruído.

```bash
# Excluir sempre: node_modules, .venv, venv, __pycache__, dist, build,
#                 .git, vendor, target, migrations geradas
find . -type f \( -name "*.py" -o -name "*.js" -o -name "*.ts" \) \
  -not -path "*/node_modules/*" -not -path "*/.venv/*" \
  -not -path "*/__pycache__/*" -not -path "*/.git/*"
```

Anote o total de linhas por arquivo — arquivos muito acima da mediana do projeto
são candidatos naturais a God Class (`ARC-001`).

**Leia os arquivos na íntegra.** Auditar por grep é como diagnosticar por
sintoma isolado: você acha o que procurou e perde o resto. Em projetos de até
alguns milhares de linhas, ler tudo é barato e muda a qualidade do relatório.

Se o projeto for grande demais, priorize nesta ordem e declare o recorte no
relatório: entry point → roteamento → acesso a dados → models → utilitários.

## 4. Banco de dados e persistência

| Sinal | Tecnologia |
|---|---|
| `sqlite3`, `*.db`, `sqlite:///` | SQLite |
| `psycopg2`, `pg`, `postgresql://` | PostgreSQL |
| `mysql`, `mysql2`, `pymysql` | MySQL/MariaDB |
| `mongoose`, `pymongo`, `mongodb://` | MongoDB |
| `SQLAlchemy`, `db.Model`, `declarative_base` | ORM SQLAlchemy |
| `sequelize`, `typeorm`, `prisma` | ORM Node |
| `CREATE TABLE` em string literal | DDL no código |

Extraia a lista de tabelas/collections de duas fontes e cruze:
- **DDL literal:** `grep -rn "CREATE TABLE" .`
- **Models de ORM:** classes que herdam de `db.Model`, `Base`, `Model` etc.

Note quem cria o schema. DDL executado dentro de uma função de obter conexão é
o sinal clássico de `ARC-008` e você vai reportá-lo na Fase 2.

## 5. Domínio da aplicação

Derive o domínio de evidência, não do nome do repositório. Um repo chamado
`api-legacy` pode ser um LMS.

Cruze três fontes:
1. **Tabelas/models** — `produtos, pedidos, itens_pedido` → e-commerce;
   `courses, enrollments, payments` → plataforma de cursos.
2. **Caminhos de rota** — `/api/checkout`, `/tasks`, `/reports/summary`.
3. **Termos do código** — nomes de função e mensagens ao usuário.

Descreva em uma linha: `E-commerce API (produtos, pedidos, usuários)`.

## 6. Mapeamento da arquitetura atual

Para cada arquivo, responda: **quais responsabilidades ele acumula?**

Marque as que se aplicam: `roteamento` · `validação de entrada` · `regra de
negócio` · `acesso a dados` · `formatação de resposta` · `configuração` ·
`bootstrap/DDL/seed` · `integração externa`.

Monte uma tabela — ela vira a seção "Arquitetura atual" do relatório e deixa a
violação visível sem argumentação:

| Arquivo | Linhas | Responsabilidades acumuladas |
|---|---|---|
| `app.py` | 89 | config, roteamento, acesso a dados, bootstrap |
| `models.py` | 315 | acesso a dados, regra de negócio, formatação |

Classifique o ponto de partida — isso decide o tamanho da Fase 3:

- **Monolítica:** tudo em poucos arquivos, sem camadas.
- **Parcialmente em camadas:** existem pastas (`models/`, `routes/`), mas as
  responsabilidades vazam entre elas.
- **Em camadas com vazamentos:** separação real, violações pontuais.

Um projeto "parcialmente em camadas" costuma ser mais perigoso de auditar do que
um monolito, porque a pasta certa dá a impressão de que o código está no lugar
certo. Verifique o conteúdo, não o nome do diretório: um `routes/` que faz query
continua sendo controller acessando o banco.

## 7. Baseline de comportamento

Este passo é o seguro da Fase 3. Sem ele, "os endpoints continuam respondendo"
é uma frase sem lastro.

1. **Extraia a lista de rotas** — método, caminho, handler, arquivo:linha.
   Procure decoradores (`@app.route`, `@bp.route`), registros explícitos
   (`app.add_url_rule`, `app.get/post/...`) e registro de blueprints/routers.
   Rotas registradas por caminhos diferentes no mesmo projeto já são um finding
   (`ARC-002`), e é comum que um dos caminhos passe despercebido — procure os
   dois.
2. **Anote a resposta esperada** de cada uma: código de status e forma do corpo.
3. **Se a aplicação subir**, capture as respostas reais antes de tocar em nada:

```bash
# suba a app em background, depois:
curl -s -o before_produtos.json -w "%{http_code}" http://localhost:5000/produtos
```

Guarde em `/tmp` ou no scratchpad, nunca dentro do repositório do usuário.

4. **Se não subir**, registre o erro. Uma aplicação que já estava quebrada é um
   finding CRITICAL por si só, e saber disso evita que a Fase 3 leve a culpa.

## 8. Formato de saída

```
================================
PHASE 1: PROJECT ANALYSIS
================================
Language:      Python 3.14
Framework:     Flask 3.1.1
Dependencies:  flask-cors 5.0.1
Domain:        E-commerce API (produtos, pedidos, usuários)
Architecture:  Monolítica — 4 arquivos, sem separação de camadas
Source files:  4 files analyzed (~800 linhas)
DB tables:     produtos, usuarios, pedidos, itens_pedido
Entry point:   app.py
Routes:        18 endpoints mapped
================================
```

Depois da caixa, imprima a tabela de responsabilidades por arquivo e a lista de
rotas da baseline. São elas que dão ao usuário condição de julgar se você
entendeu o projeto — e é mais barato ele te corrigir aqui do que na Fase 3.

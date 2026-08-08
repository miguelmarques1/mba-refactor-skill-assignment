# code-smells-project

API de E-commerce em Python/Flask. Este projeto foi refatorado para MVC pela
skill `refactor-arch` — o relatório da auditoria está em
[`reports/audit-project-1.md`](../reports/audit-project-1.md).

## Como rodar

```bash
pip install -r requirements.txt
cp .env.example .env        # ajuste SECRET_KEY e ADMIN_TOKEN

python -m scripts.init_db   # cria o schema
python -m scripts.seed_db   # popula dados de desenvolvimento
python app.py
```

A aplicação sobe em `http://127.0.0.1:5000`.

Criar o schema e popular dados deixaram de acontecer no primeiro boot: eram
efeitos colaterais de `get_db()`, o que tornava impossível conectar ao banco sem
plantar dados de demonstração — inclusive em produção.

## Estrutura

```
src/
├── config/          settings (env vars) e Database (conexão por escopo)
├── models/          persistência e regras de negócio
├── controllers/     validação de payload, orquestração e resposta HTTP
├── views/           mapa de rotas (blueprints)
├── middlewares/     error handler centralizado e logging
├── services/        integrações (notificações)
└── app.py           create_app() — composition root
scripts/             init_db.py e seed_db.py
app.py               entry point de desenvolvimento
```

## Mudanças de contrato

A refatoração preservou todas as rotas e respostas, com estas exceções
deliberadas (detalhadas no relatório de auditoria):

| Endpoint | Antes | Depois |
|---|---|---|
| `POST /admin/query` | executava SQL arbitrário do corpo, sem auth | removido (404) |
| `POST /admin/reset-db` | aberto | exige `X-Admin-Token`; bloqueado em produção |
| `GET /health` | devolvia `secret_key`, `db_path`, `debug` | devolve `status`, `database`, `counts` |
| `GET /usuarios` | incluía o campo `senha` | campo removido |
| `PUT /produtos/<id>` | não validava tamanho de nome nem categoria | mesma validação do `POST` |

Senhas passaram a ser armazenadas com hash. Bases antigas continuam
funcionando: o login detecta o formato em texto puro, valida uma última vez e
regrava com hash.

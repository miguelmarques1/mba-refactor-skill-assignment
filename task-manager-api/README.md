# task-manager-api

API de Task Manager em Python/Flask. Este projeto já tinha alguma separação de
camadas (`models/`, `routes/`, `services/`, `utils/`) e foi refatorado para MVC
de verdade pela skill `refactor-arch` — o relatório da auditoria está em
[`reports/audit-project-3.md`](../reports/audit-project-3.md).

## Como rodar

```bash
pip install -r requirements.txt
cp .env.example .env          # ajuste SECRET_KEY

python -m scripts.init_db     # cria o schema
python seed.py                # popula dados de desenvolvimento
python app.py
```

A aplicação sobe em `http://127.0.0.1:5000`.

O `db.create_all()` deixou de rodar no import de `app.py`: qualquer `import app`
— inclusive o de um teste — criava o banco como efeito colateral, antes de ter a
chance de apontar para outro.

## Estrutura

```
config/settings.py      env vars; SECRET_KEY obrigatório em produção
database.py             instância do SQLAlchemy (inalterado)
models/                 schema, invariantes e TODAS as consultas
├── task.py             is_overdue, validações e agregações com GROUP BY
├── user.py             hash com salt + migração do MD5 legado
└── category.py
controllers/            ← NOVO: validação de payload, orquestração, resposta
├── task_controller.py
├── user_controller.py
├── category_controller.py
├── report_controller.py
└── health_controller.py
routes/                 reduzidas ao mapa caminho → controller
├── task_routes.py      (era 300 linhas; agora 24)
├── user_routes.py
├── category_routes.py  ← extraído de report_routes.py
├── report_routes.py
└── health_routes.py    ← extraído de app.py
middlewares/            errors (handler central) e logging
utils/datetime_utils.py utcnow() sem a API deprecated
scripts/init_db.py      DDL explícito, fora do import
app.py                  create_app() — composition root
```

`services/notification_service.py` e `utils/helpers.py` foram removidos: eram
código morto (nenhum arquivo os importava), e o primeiro carregava usuário e
senha de SMTP hardcoded.

## Mudanças de contrato

| Endpoint | Antes | Depois |
|---|---|---|
| `GET /users/<id>` | devolvia o campo `password` | campo removido |
| `POST /users` | devolvia o campo `password` | campo removido |
| `PUT /users/<id>` | devolvia o campo `password` | campo removido |
| `POST /login` | `user` incluía `password` | campo removido |

Todos os demais endpoints — 30 dos 33 casos testados — respondem com status e
formato idênticos ao original.

Senhas passaram de MD5 sem salt para hash com salt. Usuários já cadastrados
continuam entrando: o login detecta o formato MD5 legado, valida uma última vez e
regrava com o algoritmo novo.

`DELETE /users/<id>` agora apaga as tasks por cascata declarada no
relacionamento, dentro de uma transação. Antes era um laço de `db.session.delete`
fora de qualquer bloco transacional.

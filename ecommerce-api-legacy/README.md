# ecommerce-api-legacy

LMS API (com fluxo de checkout) em Node.js/Express. Este projeto foi refatorado
para MVC pela skill `refactor-arch` — o relatório da auditoria está em
[`reports/audit-project-2.md`](../reports/audit-project-2.md).

## Como rodar

```bash
npm install
cp .env.example .env      # ajuste PAYMENT_GATEWAY_KEY e ADMIN_TOKEN
npm start
```

A aplicação sobe em `http://localhost:3000`. O banco SQLite continua em memória
(`DB_PATH=:memory:`) e o seed roda no boot fora de produção.

Exemplos de requisições estão em `api.http`.

## Estrutura

```
src/
├── config/          settings (env vars) e Database (driver prometificado + transação)
├── models/          user, course, enrollment, report — toda a persistência
├── controllers/     checkout, report, user — orquestração e resposta HTTP
├── views/routes.js  mapa de rotas
├── services/        paymentGateway — regra de aprovação, isolada e substituível
├── middlewares/     errorHandler, adminAuth, logger
├── utils/password   scrypt com salt
├── schema.js        DDL
├── seed.js          dados de desenvolvimento
└── app.js           composition root
```

## Mudanças de contrato

| Endpoint | Antes | Depois |
|---|---|---|
| `GET /api/admin/financial-report` | aberto | exige header `X-Admin-Token` |
| `DELETE /api/users/:id` | apagava só o usuário, deixando matrículas e pagamentos órfãos | apaga em cascata na mesma transação; mensagem atualizada |
| `DELETE /api/users/:id` (id inexistente) | 200 | 404 |
| `POST /api/checkout` sem `pwd` para usuário novo | criava o usuário com a senha literal `"123456"` | 400 `Senha é obrigatória para criar um novo usuário` |

Os demais status e corpos foram preservados: sucesso do checkout continua
`200 {msg, enrollment_id}`, pagamento recusado `400 Pagamento recusado`, curso
inexistente `404 Curso não encontrado`, campos faltando `400 Bad Request`.

Senhas passam a usar `scrypt` com salt. Como o banco padrão é `:memory:`, não há
base legada para migrar.

O log deixou de imprimir o número completo do cartão e a chave do gateway —
registra apenas os 4 últimos dígitos.

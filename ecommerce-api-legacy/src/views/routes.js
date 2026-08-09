/**
 * Mapa de rotas — caminho, método, middleware e destino. Nada além disso.
 *
 * Antes as três rotas eram declaradas dentro de `AppManager.setupRoutes()`,
 * misturadas com validação, regra de negócio e 11 queries. Aqui o arquivo pode
 * ser lido como um índice do contrato público da API.
 */
const express = require('express');
const { asyncRoute } = require('../middlewares/errorHandler');

function createRouter({ checkoutController, reportController, userController, requireAdmin }) {
    const router = express.Router();

    router.post('/api/checkout',
        asyncRoute((req, res) => checkoutController.checkout(req, res)));

    router.get('/api/admin/financial-report',
        requireAdmin,
        asyncRoute((req, res) => reportController.financial(req, res)));

    router.delete('/api/users/:id',
        asyncRoute((req, res) => userController.remove(req, res)));

    return router;
}

module.exports = { createRouter };

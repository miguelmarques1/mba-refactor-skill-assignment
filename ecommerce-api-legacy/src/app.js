/**
 * Composition root.
 *
 * Único trabalho deste arquivo: montar o grafo de objetos e ligar o servidor.
 * Como a montagem é explícita, um teste pode construir a aplicação com outro
 * `Database` ou com um gateway de pagamento falso sem que nenhum model ou
 * controller precise saber disso.
 */
const express = require('express');

const { loadSettings } = require('./config/settings');
const { Database } = require('./config/database');
const { createLogger } = require('./middlewares/logger');
const { errorHandler } = require('./middlewares/errorHandler');
const { requireAdmin } = require('./middlewares/adminAuth');
const { PaymentGateway } = require('./services/paymentGateway');
const { UserModel } = require('./models/userModel');
const { CourseModel } = require('./models/courseModel');
const { EnrollmentModel } = require('./models/enrollmentModel');
const { ReportModel } = require('./models/reportModel');
const { CheckoutController } = require('./controllers/checkoutController');
const { ReportController } = require('./controllers/reportController');
const { UserController } = require('./controllers/userController');
const { createRouter } = require('./views/routes');
const { createSchema } = require('./schema');
const { seed } = require('./seed');

function buildApp({ settings, database, logger }) {
    const app = express();
    app.use(express.json());

    const paymentGateway = new PaymentGateway(settings.paymentGatewayKey, logger);

    const userModel = new UserModel(database);
    const courseModel = new CourseModel(database);
    const enrollmentModel = new EnrollmentModel(database);
    const reportModel = new ReportModel(database);

    app.use(createRouter({
        checkoutController: new CheckoutController({
            userModel, courseModel, enrollmentModel, paymentGateway, logger,
        }),
        reportController: new ReportController({ reportModel }),
        userController: new UserController({ userModel, logger }),
        requireAdmin: requireAdmin(settings),
    }));

    // Registrado por último: no Express, a ordem é o que faz um middleware de
    // erro receber o que os anteriores rejeitaram.
    app.use(errorHandler(logger));
    return app;
}

async function start(env = process.env) {
    const settings = loadSettings(env);
    const logger = createLogger(settings.logLevel);
    const database = new Database(settings.dbPath);

    await createSchema(database);
    await database.run('PRAGMA foreign_keys = ON');
    if (!settings.isProduction) await seed(database, logger);

    const app = buildApp({ settings, database, logger });
    const server = app.listen(settings.port, () => {
        logger.info(`LMS API rodando na porta ${settings.port}`);
    });

    // Sem isto a conexão nunca era fechada — o processo saía deixando o handle
    // do banco aberto.
    const shutdown = async () => {
        server.close();
        await database.close().catch(() => {});
        process.exit(0);
    };
    process.once('SIGINT', shutdown);
    process.once('SIGTERM', shutdown);

    return { app, server, database, settings, logger };
}

module.exports = { buildApp, start };

if (require.main === module) {
    start().catch((err) => {
        console.error('Falha ao iniciar a aplicação:', err.message);
        process.exit(1);
    });
}

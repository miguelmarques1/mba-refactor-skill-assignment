/**
 * Erros de domínio e middleware central de erro.
 *
 * Antes, cada callback decidia o formato da falha por conta própria
 * ("Erro DB", "Erro Matrícula", "Erro Pagamento") e não havia middleware de
 * erro — uma exceção não capturada simplesmente derrubava a resposta.
 *
 * `asyncRoute` existe porque o Express 4 não captura rejeições de handlers
 * `async`: sem esse wrapper, um `await` que falha vira uma promise rejeitada que
 * nunca chega ao middleware de erro e a requisição fica pendurada.
 */
class AppError extends Error {
    constructor(message, status = 500) {
        super(message);
        this.name = 'AppError';
        this.status = status;
    }
}

class BadRequestError extends AppError {
    constructor(message) { super(message, 400); }
}

class NotFoundError extends AppError {
    constructor(message) { super(message, 404); }
}

class UnauthorizedError extends AppError {
    constructor(message) { super(message, 401); }
}

const asyncRoute = (handler) => (req, res, next) =>
    Promise.resolve(handler(req, res, next)).catch(next);

function errorHandler(logger) {
    // A assinatura de 4 argumentos é o que faz o Express reconhecer isto como
    // middleware de erro — mesmo que `next` não seja usado.
    return (err, req, res, _next) => {
        if (err instanceof AppError) {
            logger.info(`Erro de domínio: ${err.message}`);
            return res.status(err.status).send(err.message);
        }
        // Detalhe do erro vai para o log, não para o cliente: a mensagem de uma
        // exceção do sqlite3 revela nome de tabela e trecho da query.
        logger.error(`Erro não tratado: ${err.stack ?? err.message}`);
        return res.status(500).send('Erro interno');
    };
}

module.exports = {
    AppError, BadRequestError, NotFoundError, UnauthorizedError,
    asyncRoute, errorHandler,
};

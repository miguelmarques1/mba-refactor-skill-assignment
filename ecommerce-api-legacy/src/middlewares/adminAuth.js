/**
 * Proteção das rotas administrativas.
 *
 * O relatório financeiro expõe receita por curso e a lista nominal de alunos
 * pagantes. Estava aberto a qualquer requisição anônima que conhecesse a URL.
 */
const crypto = require('crypto');
const { UnauthorizedError } = require('./errorHandler');

function requireAdmin(settings) {
    return (req, _res, next) => {
        const provided = req.header('X-Admin-Token') ?? '';
        if (!seguroIgual(provided, settings.adminToken)) {
            return next(new UnauthorizedError('Não autorizado'));
        }
        return next();
    };
}

// Comparação de tempo constante: um `===` vazaria, pelo tempo de resposta,
// quantos caracteres do token o atacante já acertou.
function seguroIgual(a, b) {
    const bufA = Buffer.from(String(a));
    const bufB = Buffer.from(String(b));
    if (bufA.length !== bufB.length) return false;
    return crypto.timingSafeEqual(bufA, bufB);
}

module.exports = { requireAdmin };

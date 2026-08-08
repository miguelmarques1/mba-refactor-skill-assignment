/** Logger com nível, substituindo os `console.log` soltos. */
const NIVEIS = { error: 0, warn: 1, info: 2, debug: 3 };

function createLogger(level = 'info') {
    const limite = NIVEIS[level] ?? NIVEIS.info;
    const emitir = (nivel, mensagem) => {
        if (NIVEIS[nivel] <= limite) {
            console.log(`${new Date().toISOString()} ${nivel.toUpperCase().padEnd(5)} ${mensagem}`);
        }
    };
    return {
        error: (m) => emitir('error', m),
        warn: (m) => emitir('warn', m),
        info: (m) => emitir('info', m),
        debug: (m) => emitir('debug', m),
    };
}

module.exports = { createLogger };

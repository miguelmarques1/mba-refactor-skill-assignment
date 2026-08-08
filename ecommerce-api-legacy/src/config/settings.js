/**
 * Configuração da aplicação — única fonte de valores que mudam por ambiente.
 *
 * Recebe o mapa de ambiente por parâmetro (em vez de ler `process.env` direto)
 * para que um teste consiga construir `loadSettings({ PORT: '9999' })` sem
 * alterar o processo.
 */

function requireSecret(env, key) {
    // Um fallback silencioso em produção é o mesmo bug de segredo hardcoded com
    // um passo a mais: melhor a aplicação não subir do que subir com uma chave
    // que está no repositório.
    const value = env[key];
    if (value) return value;
    if (env.APP_ENV === 'production') {
        throw new Error(`${key} é obrigatório quando APP_ENV=production`);
    }
    return `dev-only-insecure-${key.toLowerCase()}`;
}

function loadSettings(env = process.env) {
    return {
        appEnv: env.APP_ENV ?? 'development',
        isProduction: env.APP_ENV === 'production',
        port: Number(env.PORT ?? 3000),
        dbPath: env.DB_PATH ?? ':memory:',
        logLevel: env.LOG_LEVEL ?? 'info',
        paymentGatewayKey: requireSecret(env, 'PAYMENT_GATEWAY_KEY'),
        adminToken: requireSecret(env, 'ADMIN_TOKEN'),
        smtpUser: env.SMTP_USER ?? '',
    };
}

module.exports = { loadSettings };

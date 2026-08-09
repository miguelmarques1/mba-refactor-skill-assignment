/**
 * Hash de senha com scrypt da stdlib.
 *
 * Substitui o `badCrypto()` anterior, que concatenava 10 000 vezes os 2
 * primeiros caracteres do base64 da senha e truncava em 10 caracteres. O loop
 * parecia custo computacional, mas o resultado era inteiramente determinado por
 * esses 2 caracteres — e sem salt, senhas iguais produziam hashes iguais.
 *
 * `scrypt` é lento por construção e parametrizável; `timingSafeEqual` evita que
 * o tempo de comparação revele quantos bytes conferiram.
 */
const crypto = require('crypto');

const KEY_LENGTH = 64;
const SCHEME = 'scrypt';

function hashPassword(plain) {
    const salt = crypto.randomBytes(16).toString('hex');
    const hash = crypto.scryptSync(plain, salt, KEY_LENGTH).toString('hex');
    return `${SCHEME}$${salt}$${hash}`;
}

function verifyPassword(plain, stored) {
    if (typeof stored !== 'string') return false;
    const [scheme, salt, hash] = stored.split('$');
    // Formato desconhecido (hash caseiro antigo ou senha em texto puro) nunca
    // confere: não há como validá-lo com segurança, e aceitá-lo manteria o
    // buraco aberto.
    if (scheme !== SCHEME || !salt || !hash) return false;

    const candidate = crypto.scryptSync(plain, salt, KEY_LENGTH);
    const expected = Buffer.from(hash, 'hex');
    if (expected.length !== candidate.length) return false;
    return crypto.timingSafeEqual(expected, candidate);
}

module.exports = { hashPassword, verifyPassword };

/**
 * Dados de demonstração. Só isso.
 *
 * A senha do usuário de exemplo era gravada como a literal `'123'`, sem hash
 * nenhum. Agora passa pelo mesmo `hashPassword` do fluxo real — semente insegura
 * é a origem silenciosa de credencial fraca.
 *
 * O banco padrão é `:memory:` e some a cada reinício, então o seed roda no
 * bootstrap em desenvolvimento. Com `DB_PATH` apontando para um arquivo, ele
 * respeita o que já existe e não duplica nada.
 */
const { hashPassword } = require('./utils/password');

const USUARIOS = [
    { name: 'Leonan', email: 'leonan@fullcycle.com.br', password: '123' },
];

const CURSOS = [
    { title: 'Clean Architecture', price: 997.0, active: 1 },
    { title: 'Docker', price: 497.0, active: 1 },
];

async function seed(database, logger) {
    const { total } = await database.get('SELECT COUNT(*) AS total FROM users');
    if (total > 0) {
        logger.info('Banco já populado; seed ignorado.');
        return;
    }

    await database.transaction(async (conn) => {
        for (const usuario of USUARIOS) {
            await conn.run('INSERT INTO users (name, email, pass) VALUES (?, ?, ?)',
                [usuario.name, usuario.email, hashPassword(usuario.password)]);
        }
        for (const curso of CURSOS) {
            await conn.run('INSERT INTO courses (title, price, active) VALUES (?, ?, ?)',
                [curso.title, curso.price, curso.active]);
        }
        await conn.run('INSERT INTO enrollments (user_id, course_id) VALUES (1, 1)');
        await conn.run(
            'INSERT INTO payments (enrollment_id, amount, status) VALUES (1, 997.00, ?)',
            ['PAID'],
        );
    });

    logger.info(`Seed concluído: ${USUARIOS.length} usuários, ${CURSOS.length} cursos.`);
}

module.exports = { seed };

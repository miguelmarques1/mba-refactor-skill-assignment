/** Usuário — persistência e verificação de senha. */
const { hashPassword, verifyPassword } = require('../utils/password');

const CAMPOS_PUBLICOS = 'id, name, email';

class UserModel {
    constructor(database) {
        this._db = database;
    }

    findByEmail(email) {
        return this._db.get('SELECT * FROM users WHERE email = ?', [email]);
    }

    findById(id) {
        return this._db.get(`SELECT ${CAMPOS_PUBLICOS} FROM users WHERE id = ?`, [id]);
    }

    async create({ name, email, password }, conn = this._db) {
        const { lastID } = await conn.run(
            'INSERT INTO users (name, email, pass) VALUES (?, ?, ?)',
            [name, email, hashPassword(password)],
        );
        return lastID;
    }

    checkPassword(plain, user) {
        return verifyPassword(plain, user.pass);
    }

    /**
     * Remove o usuário e tudo que depende dele, em uma transação.
     *
     * Antes, apenas a linha de `users` era apagada: matrículas e pagamentos
     * ficavam órfãos e o relatório financeiro passava a mostrar receita real
     * atribuída a `Unknown`.
     */
    async deleteWithDependencies(userId) {
        return this._db.transaction(async (conn) => {
            await conn.run(
                `DELETE FROM payments
                  WHERE enrollment_id IN (SELECT id FROM enrollments WHERE user_id = ?)`,
                [userId],
            );
            await conn.run('DELETE FROM enrollments WHERE user_id = ?', [userId]);
            const { changes } = await conn.run('DELETE FROM users WHERE id = ?', [userId]);
            return changes;
        });
    }
}

module.exports = { UserModel };

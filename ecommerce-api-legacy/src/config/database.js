/**
 * Acesso ao banco: driver prometificado, transação explícita e fechamento.
 *
 * Prometificar aqui, uma única vez, é o que permite que models e controllers
 * sejam escritos linearmente com `async/await` em vez de callbacks aninhados —
 * a orquestração passa a ser do runtime, não de contadores manuais.
 *
 * A conexão é uma só e vive enquanto o processo viver. Isso é intencional: o
 * banco padrão é `:memory:`, onde cada conexão nova seria um banco vazio
 * diferente. O que muda em relação à versão anterior é que ela agora é criada no
 * composition root, injetada em quem precisa, e fechada no encerramento.
 */
const sqlite3 = require('sqlite3').verbose();

class Database {
    constructor(dbPath) {
        this.dbPath = dbPath;
        this._db = new sqlite3.Database(dbPath);
    }

    all(sql, params = []) {
        return new Promise((resolve, reject) => {
            this._db.all(sql, params, (err, rows) => (err ? reject(err) : resolve(rows)));
        });
    }

    get(sql, params = []) {
        return new Promise((resolve, reject) => {
            this._db.get(sql, params, (err, row) => (err ? reject(err) : resolve(row)));
        });
    }

    run(sql, params = []) {
        return new Promise((resolve, reject) => {
            // `function` em vez de arrow: o driver expõe lastID/changes no `this`
            // do callback, e uma arrow function não teria acesso a eles.
            this._db.run(sql, params, function (err) {
                if (err) reject(err);
                else resolve({ lastID: this.lastID, changes: this.changes });
            });
        });
    }

    exec(sql) {
        return new Promise((resolve, reject) => {
            this._db.exec(sql, (err) => (err ? reject(err) : resolve()));
        });
    }

    /**
     * Escopo transacional: COMMIT no sucesso, ROLLBACK em qualquer exceção.
     * Sem isso, uma falha no meio do checkout deixa matrícula sem pagamento.
     */
    async transaction(work) {
        await this.run('BEGIN');
        try {
            const result = await work(this);
            await this.run('COMMIT');
            return result;
        } catch (err) {
            await this.run('ROLLBACK');
            throw err;
        }
    }

    close() {
        return new Promise((resolve, reject) => {
            this._db.close((err) => (err ? reject(err) : resolve()));
        });
    }
}

module.exports = { Database };

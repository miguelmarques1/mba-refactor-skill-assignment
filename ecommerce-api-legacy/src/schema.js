/**
 * DDL do banco. Só isso.
 *
 * Antes, o schema era criado dentro do mesmo método que plantava os dados de
 * demonstração — não havia como ter um sem o outro.
 *
 * As foreign keys com ON DELETE CASCADE foram declaradas para que a integridade
 * seja garantida pelo banco, e não apenas pelo cuidado de quem escreve o DELETE.
 */
const SCHEMA = `
CREATE TABLE IF NOT EXISTS users (
    id    INTEGER PRIMARY KEY,
    name  TEXT,
    email TEXT UNIQUE,
    pass  TEXT
);

CREATE TABLE IF NOT EXISTS courses (
    id     INTEGER PRIMARY KEY,
    title  TEXT,
    price  REAL,
    active INTEGER
);

CREATE TABLE IF NOT EXISTS enrollments (
    id        INTEGER PRIMARY KEY,
    user_id   INTEGER REFERENCES users(id)   ON DELETE CASCADE,
    course_id INTEGER REFERENCES courses(id)
);

CREATE TABLE IF NOT EXISTS payments (
    id            INTEGER PRIMARY KEY,
    enrollment_id INTEGER REFERENCES enrollments(id) ON DELETE CASCADE,
    amount        REAL,
    status        TEXT
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id         INTEGER PRIMARY KEY,
    action     TEXT,
    created_at DATETIME
);
`;

async function createSchema(database) {
    await database.exec(SCHEMA);
}

module.exports = { createSchema, SCHEMA };

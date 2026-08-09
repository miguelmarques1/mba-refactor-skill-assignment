/**
 * Matrícula — o passo transacional do checkout.
 *
 * Matrícula, pagamento e log de auditoria eram três INSERTs independentes
 * aninhados por callback: uma falha no segundo deixava o aluno matriculado sem
 * pagamento registrado, sem nenhum caminho de compensação. Agora ou os três
 * acontecem, ou nenhum.
 */
class EnrollmentModel {
    constructor(database) {
        this._db = database;
    }

    async enrollWithPayment({ userId, courseId, amount, paymentStatus }) {
        return this._db.transaction(async (conn) => {
            const { lastID: enrollmentId } = await conn.run(
                'INSERT INTO enrollments (user_id, course_id) VALUES (?, ?)',
                [userId, courseId],
            );
            await conn.run(
                'INSERT INTO payments (enrollment_id, amount, status) VALUES (?, ?, ?)',
                [enrollmentId, amount, paymentStatus],
            );
            await conn.run(
                "INSERT INTO audit_logs (action, created_at) VALUES (?, datetime('now'))",
                [`Checkout curso ${courseId} por ${userId}`],
            );
            return enrollmentId;
        });
    }
}

module.exports = { EnrollmentModel };

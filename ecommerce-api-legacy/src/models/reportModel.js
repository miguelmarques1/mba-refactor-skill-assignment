/**
 * Relatório financeiro.
 *
 * A versão anterior fazia 1 + N + 2×M consultas (uma por curso, e duas por
 * matrícula) e controlava o término com contadores manuais decrementados dentro
 * dos callbacks — o que, além de caro, tinha bugs reais: curso sem matrículas
 * podia travar a resposta, e um erro em um ramo podia disparar `res.json` duas
 * vezes.
 *
 * Agora são duas consultas fixas e o agrupamento acontece em memória.
 */
class ReportModel {
    constructor(database) {
        this._db = database;
    }

    async financial() {
        const courses = await this._db.all('SELECT id, title FROM courses ORDER BY id');
        if (courses.length === 0) return [];

        const rows = await this._db.all(`
            SELECT e.course_id,
                   u.name    AS student,
                   p.amount  AS amount,
                   p.status  AS status
              FROM enrollments e
              LEFT JOIN users    u ON u.id = e.user_id
              LEFT JOIN payments p ON p.enrollment_id = e.id
             ORDER BY e.id
        `);

        const porCurso = new Map(courses.map((c) => [c.id, []]));
        for (const row of rows) {
            if (porCurso.has(row.course_id)) porCurso.get(row.course_id).push(row);
        }

        return courses.map((course) => {
            const matriculas = porCurso.get(course.id);
            return {
                course: course.title,
                revenue: matriculas
                    .filter((m) => m.status === 'PAID')
                    .reduce((soma, m) => soma + m.amount, 0),
                students: matriculas.map((m) => ({
                    student: m.student ?? 'Unknown',
                    paid: m.amount ?? 0,
                })),
            };
        });
    }
}

module.exports = { ReportModel };

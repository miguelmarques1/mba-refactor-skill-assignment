/** Curso — persistência. */
class CourseModel {
    constructor(database) {
        this._db = database;
    }

    findActiveById(courseId) {
        return this._db.get('SELECT * FROM courses WHERE id = ? AND active = 1', [courseId]);
    }

    findAll() {
        return this._db.all('SELECT * FROM courses ORDER BY id');
    }
}

module.exports = { CourseModel };

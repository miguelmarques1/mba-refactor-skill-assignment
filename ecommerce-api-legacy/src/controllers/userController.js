const { NotFoundError } = require('../middlewares/errorHandler');

class UserController {
    constructor({ userModel, logger }) {
        this._users = userModel;
        this._logger = logger;
    }

    async remove(req, res) {
        const id = Number(req.params.id);
        const removidos = await this._users.deleteWithDependencies(id);
        if (removidos === 0) throw new NotFoundError('Usuário não encontrado');

        this._logger.info(`Usuário ${id} removido com matrículas e pagamentos`);
        return res.status(200).send('Usuário deletado, com matrículas e pagamentos associados.');
    }
}

module.exports = { UserController };

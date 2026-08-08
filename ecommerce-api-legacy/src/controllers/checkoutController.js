/**
 * Fluxo de checkout.
 *
 * Antes eram 51 linhas com 6 níveis de callbacks aninhados dentro do handler da
 * rota. Aqui o fluxo é linear: valida → busca curso → resolve usuário → cobra →
 * matricula. Cada passo tem uma linha, e os erros sobem para o middleware.
 */
const { BadRequestError, NotFoundError } = require('../middlewares/errorHandler');
const { STATUS } = require('../services/paymentGateway');

class CheckoutController {
    constructor({ userModel, courseModel, enrollmentModel, paymentGateway, logger }) {
        this._users = userModel;
        this._courses = courseModel;
        this._enrollments = enrollmentModel;
        this._gateway = paymentGateway;
        this._logger = logger;
    }

    async checkout(req, res) {
        const dados = this._extrair(req.body);

        const curso = await this._courses.findActiveById(dados.cursoId);
        if (!curso) throw new NotFoundError('Curso não encontrado');

        const usuarioId = await this._resolverUsuario(dados);

        const pagamento = this._gateway.charge({ card: dados.cartao, amount: curso.price });
        if (pagamento.status === STATUS.DENIED) {
            throw new BadRequestError('Pagamento recusado');
        }

        const enrollmentId = await this._enrollments.enrollWithPayment({
            userId: usuarioId,
            courseId: dados.cursoId,
            amount: curso.price,
            paymentStatus: pagamento.status,
        });

        this._logger.info(`Checkout concluído: matrícula ${enrollmentId} no curso ${curso.title}`);
        return res.status(200).json({ msg: 'Sucesso', enrollment_id: enrollmentId });
    }

    /**
     * Os nomes curtos (`usr`, `eml`, `pwd`, `c_id`) são o contrato público da
     * API — o `api.http` do repositório os usa. Renomeá-los quebraria todo
     * cliente existente, então a tradução para nomes legíveis acontece aqui, na
     * fronteira, e o interior do código fica claro.
     */
    _extrair(body = {}) {
        const { usr: nome, eml: email, pwd: senha, c_id: cursoId, card: cartao } = body;
        if (!nome || !email || !cursoId || !cartao) {
            throw new BadRequestError('Bad Request');
        }
        return { nome, email, senha, cursoId, cartao };
    }

    async _resolverUsuario({ nome, email, senha }) {
        const existente = await this._users.findByEmail(email);
        if (existente) return existente.id;

        if (!senha) {
            // Antes, senha ausente virava silenciosamente a literal "123456",
            // plantando uma credencial conhecida em cada usuário criado assim.
            throw new BadRequestError('Senha é obrigatória para criar um novo usuário');
        }
        const novoId = await this._users.create({ name: nome, email, password: senha });
        this._logger.info(`Usuário criado durante checkout: ${email}`);
        return novoId;
    }
}

module.exports = { CheckoutController };

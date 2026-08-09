/**
 * Gateway de pagamento.
 *
 * A regra de aprovação estava a três níveis de callback de distância dentro do
 * handler de checkout. Isolada aqui, ela pode ser testada sem HTTP e trocada por
 * uma integração real sem tocar no controller.
 *
 * O comportamento é o mesmo de antes (cartão iniciado em "4" é aprovado) porque
 * refatoração não muda regra de negócio — mas agora está óbvio que é um stub.
 */
const STATUS = { PAID: 'PAID', DENIED: 'DENIED' };

class PaymentGateway {
    constructor(apiKey, logger) {
        this._apiKey = apiKey;
        this._logger = logger;
    }

    /**
     * Nem o PAN completo nem a chave da API entram no log. Antes, cada checkout
     * imprimia os dois em stdout — dado de cartão em log é violação de PCI-DSS,
     * e a chave era de produção (`pk_live_`).
     */
    charge({ card, amount }) {
        this._logger.info(
            `Processando pagamento de ${amount} no cartão final ${this._last4(card)}`,
        );
        return { status: card.startsWith('4') ? STATUS.PAID : STATUS.DENIED, amount };
    }

    _last4(card) {
        return String(card).slice(-4).padStart(4, '*');
    }
}

module.exports = { PaymentGateway, STATUS };

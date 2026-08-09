/** Relatório financeiro — o controller só entrega o que o model calculou. */
class ReportController {
    constructor({ reportModel }) {
        this._reports = reportModel;
    }

    async financial(req, res) {
        return res.status(200).json(await this._reports.financial());
    }
}

module.exports = { ReportController };

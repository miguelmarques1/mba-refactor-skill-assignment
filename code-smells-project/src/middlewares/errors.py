"""Tratamento de erro centralizado.

Antes, o bloco `except Exception as e: return jsonify({"erro": str(e)}), 500`
estava copiado em 17 handlers — e devolvia ao cliente o texto do erro do
`sqlite3`, com nome de tabela e trecho da query. Agora o detalhe vai para o log
e o cliente recebe uma mensagem genérica.

`with_success` existe porque a API original é inconsistente: algumas respostas de
erro trazem `"sucesso": False` e outras não. Padronizar seria mudar o contrato
com clientes existentes, então o formato de cada rota é preservado como estava.
"""
from flask import jsonify
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    """Erro de domínio traduzível para uma resposta HTTP."""

    status = 500

    def __init__(self, message: str, status: int | None = None, with_success: bool = False):
        super().__init__(message)
        self.message = message
        self.with_success = with_success
        if status is not None:
            self.status = status

    def to_payload(self) -> dict:
        payload = {"erro": self.message}
        if self.with_success:
            payload["sucesso"] = False
        return payload


class ValidationError(AppError):
    status = 400


class NotFoundError(AppError):
    status = 404


class UnauthorizedError(AppError):
    status = 401


class ForbiddenError(AppError):
    status = 403


def register_error_handlers(app, logger):
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        logger.info("Erro de domínio: %s", err.message)
        return jsonify(err.to_payload()), err.status

    @app.errorhandler(HTTPException)
    def handle_http_error(err: HTTPException):
        """Rota inexistente, método não permitido, payload malformado.

        Precisa vir antes do handler genérico: sem isso, um 404 de URL
        desconhecida seria capturado como `Exception` e viraria 500.
        """
        return jsonify({"erro": err.description}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        logger.exception("Erro não tratado")
        return jsonify({"erro": "Erro interno"}), 500

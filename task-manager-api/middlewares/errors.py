"""Tratamento de erro centralizado.

O par `db.session.rollback()` + `return jsonify({'error': ...}), 500` estava
copiado em 9 handlers, e 12 `except:` nus descartavam a causa sem log. Agora o
formato do erro é decidido em um lugar só, e a exceção real vai para o log.
"""
from flask import jsonify
from werkzeug.exceptions import HTTPException


class AppError(Exception):
    status = 500

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.message = message
        if status is not None:
            self.status = status


class ValidationError(AppError):
    status = 400


class NotFoundError(AppError):
    status = 404


class ConflictError(AppError):
    status = 409


class ForbiddenError(AppError):
    status = 403


class UnauthorizedError(AppError):
    status = 401


def register_error_handlers(app, db, logger):
    @app.errorhandler(AppError)
    def handle_app_error(err: AppError):
        logger.info("Erro de domínio: %s", err.message)
        return jsonify({'error': err.message}), err.status

    @app.errorhandler(HTTPException)
    def handle_http_error(err: HTTPException):
        """Rota inexistente ou método não permitido.

        Precisa vir antes do handler genérico: sem isto, um 404 de URL
        desconhecida seria capturado como `Exception` e viraria 500.
        """
        return jsonify({'error': err.description}), err.code

    @app.errorhandler(Exception)
    def handle_unexpected(err: Exception):
        # A sessão pode ter ficado em estado inválido; sem o rollback, a próxima
        # requisição herda a transação quebrada.
        db.session.rollback()
        logger.exception("Erro não tratado")
        return jsonify({'error': 'Erro interno'}), 500

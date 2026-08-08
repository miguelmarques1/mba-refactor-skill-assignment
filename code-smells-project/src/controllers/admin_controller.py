"""Operações administrativas.

A rota que executava SQL arbitrário do corpo da requisição foi removida — não há
forma segura de mantê-la. O reset continua existindo porque é útil em
desenvolvimento, mas agora exige token e recusa execução em produção.
"""
from flask import jsonify, request

from src.config.settings import Settings
from src.middlewares.errors import ForbiddenError, UnauthorizedError
from src.models.admin_model import AdminModel


class AdminController:
    def __init__(self, model: AdminModel, settings: Settings, logger):
        self._model = model
        self._settings = settings
        self._logger = logger

    def reset(self):
        self._autorizar()
        self._model.reset()
        self._logger.warning("Banco de dados resetado via /admin/reset-db")
        return jsonify({"mensagem": "Banco de dados resetado", "sucesso": True}), 200

    def _autorizar(self) -> None:
        if self._settings.is_production:
            raise ForbiddenError("Operação não permitida em produção")
        if request.headers.get("X-Admin-Token") != self._settings.admin_token:
            raise UnauthorizedError("Token administrativo inválido")

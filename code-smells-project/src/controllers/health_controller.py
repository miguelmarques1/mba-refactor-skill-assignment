"""Health check e índice da API.

O `/health` não devolve mais `secret_key`, `db_path` nem `debug`: é o endpoint
mais exposto do sistema, consultado de fora por monitores e load balancers.
"""
from flask import jsonify

from src.models.admin_model import AdminModel

ENDPOINTS = {
    "produtos": "/produtos",
    "usuarios": "/usuarios",
    "pedidos": "/pedidos",
    "login": "/login",
    "relatorios": "/relatorios/vendas",
    "health": "/health",
}


class HealthController:
    def __init__(self, model: AdminModel, versao: str = "1.0.0"):
        self._model = model
        self._versao = versao

    def index(self):
        return jsonify({
            "mensagem": "Bem-vindo à API da Loja",
            "versao": self._versao,
            "endpoints": ENDPOINTS,
        }), 200

    def check(self):
        return jsonify({
            "status": "ok",
            "database": "connected",
            "counts": self._model.contagens(),
        }), 200

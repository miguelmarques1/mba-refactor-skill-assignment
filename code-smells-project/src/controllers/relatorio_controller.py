"""Relatórios — o controller só entrega o que o model calculou."""
from flask import jsonify

from src.models.relatorio_model import RelatorioModel


class RelatorioController:
    def __init__(self, model: RelatorioModel):
        self._model = model

    def vendas(self):
        return jsonify({"dados": self._model.vendas(), "sucesso": True}), 200
